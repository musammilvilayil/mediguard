"""Expert reviews from request to answer. A request goes straight to a clinician, without an admin
in between. Every change of status goes through `_move`, which also writes the activity log. The
caller commits.
"""

import statistics
from datetime import UTC, datetime

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.errors import ApiError
from app.models import (
    ApprovalStatus,
    ExpertReviewActivity,
    ExpertReviewRequest,
    ExpertReviewResponse,
    ExpertReviewStatus,
    Role,
    User,
    Verification,
    VerificationDetail,
    VerificationStatus,
)
from app.notifications.messages import notify
from app.services.audit import Event, record

Status = ExpertReviewStatus
FIRST_NUMBER = 1000  # the first request is MR-1001
IN_PROGRESS = (Status.ASSIGNED, Status.IN_REVIEW)
COMPLETED = (Status.RESPONSE_SENT, Status.CLOSED)
# An answer without these two would not help anybody.
NEEDED = {
    "package_observations": "package observations",
    "professional_assessment": "professional assessment",
}


def now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None, microsecond=0)


def submit(
    db: Session, user: User, verification: Verification, report: dict, message: str | None
) -> ExpertReviewRequest:
    """`verification` is one that this person may see. A check made without an account becomes
    theirs here, on the server, so the photo is not sent again."""
    if user.role is not Role.CONSUMER:
        raise ApiError(403, "role_not_allowed", "Only consumer accounts can ask for a review.")
    known = db.scalar(
        select(ExpertReviewRequest).where(
            ExpertReviewRequest.verification_id == verification.verification_id
        )
    )
    if known:  # asked twice, for example after going back in the browser
        return known
    if verification.verification_status is not VerificationStatus.SUSPICIOUS:
        raise ApiError(
            409, "not_suspicious", "An expert review is only possible for a suspicious result."
        )
    if not verification.image_path:
        raise ApiError(410, "check_cleared", "The photo of this check was deleted. Check it again.")
    if verification.user_id is None:
        verification.user_id = user.user_id
    request = ExpertReviewRequest(
        verification_id=verification.verification_id,
        consumer_id=user.user_id,
        ai_report=report,
        consumer_message=message or None,
    )
    db.add(request)
    db.flush()
    request.review_number = f"MR-{FIRST_NUMBER + request.request_id}"
    _log(db, request, user, "submitted", None, Status.PENDING)
    record(db, user, Event.REVIEW_REQUESTED, request_id=request.request_id)
    hand_out(db)
    if request.status is Status.PENDING:
        _tell(db, request, "review_received", "Your request was received",
              "No clinician is available now. It goes to the next one who is.")  # fmt: skip
    return request


def hand_out(db: Session) -> int:
    """Gives every waiting request to the clinician who has the fewest open ones. Without a
    clinician it waits, so this also runs when one is approved or comes back, and at each start."""
    waiting = db.scalars(
        select(ExpertReviewRequest)
        .where(ExpertReviewRequest.status == Status.PENDING)
        .order_by(ExpertReviewRequest.request_id)
    ).all()
    if not waiting:
        return 0
    clinicians = db.scalars(
        select(User)
        .where(
            User.role == Role.HEALTHCARE_PROFESSIONAL,
            User.is_active.is_(True),
            User.approval_status == ApprovalStatus.APPROVED,
        )
        .order_by(User.user_id)
    ).all()
    has_open = dict(
        db.execute(
            select(ExpertReviewRequest.professional_id, func.count())
            .where(ExpertReviewRequest.status.in_(IN_PROGRESS))
            .group_by(ExpertReviewRequest.professional_id)
        ).all()
    )
    given = 0
    for request in waiting:
        # Nobody answers a request of their own.
        others = [person for person in clinicians if person.user_id != request.consumer_id]
        if others:
            person = min(others, key=lambda person: has_open.get(person.user_id, 0))
            has_open[person.user_id] = has_open.get(person.user_id, 0) + 1
            _give(db, None, request, person)
            given += 1
    return given


def take_back(db: Session, person: User) -> None:
    """The open requests of a clinician who cannot answer any more go to somebody else."""
    own = db.scalars(
        select(ExpertReviewRequest).where(
            ExpertReviewRequest.professional_id == person.user_id,
            ExpertReviewRequest.status.in_(IN_PROGRESS),
        )
    ).all()
    for request in own:
        _drop_draft(db, request)
        request.professional = request.assigned_at = request.started_at = None
        _move(db, request, None, "taken_back", Status.PENDING, person.full_name)
    db.flush()
    hand_out(db)


def assign(
    db: Session, admin: User, request: ExpertReviewRequest, professional_id: int, note: str | None
) -> None:
    """An admin gives it to another clinician, as long as no answer was sent."""
    if request.status in COMPLETED:
        raise ApiError(409, "already_answered", "This request already has an answer.")
    person = db.get(User, professional_id)
    if (
        person is None
        or person.role is not Role.HEALTHCARE_PROFESSIONAL
        or not person.is_active
        or not person.is_approved
    ):
        raise ApiError(409, "not_available", "Choose an approved and active clinician.")
    before = request.professional
    if before is person:
        raise ApiError(409, "same_person", f"{person.full_name} already has this request.")
    _drop_draft(db, request)
    _give(db, admin, request, person, note)
    if before:
        notify(
            db,
            before.user_id,
            "review_taken",
            f"{request.review_number} was given to somebody else",
            "You do not have to do anything.",
        )


def _drop_draft(db: Session, request: ExpertReviewRequest) -> None:
    """A draft holds the words of the person before."""
    if request.response:
        db.delete(request.response)
        request.response = None


def _give(
    db: Session,
    admin: User | None,
    request: ExpertReviewRequest,
    person: User,
    note: str | None = None,
) -> None:
    """`admin` is empty when the application chose the clinician."""
    before = request.professional
    request.professional = person
    request.assigned_at, request.started_at = now(), None
    said = f"{before.full_name} → {person.full_name}" if before else person.full_name
    if note:
        said = f"{said}: {note}"
    _move(db, request, admin, "reassigned" if before else "assigned", Status.ASSIGNED, said)
    record(db, admin, Event.REVIEW_ASSIGNED, request_id=request.request_id, user_id=person.user_id)
    notify(
        db,
        person.user_id,
        "review_for_you",
        f"{request.review_number} is for you",
        "A package is waiting for your review.",
        f"/reviews/{request.review_number}",
    )
    if not before:
        _tell(db, request, "review_assigned", "Your request is with a clinician",
              "You get a message when the review begins and when there is an answer.")  # fmt: skip


def start(db: Session, user: User, request: ExpertReviewRequest) -> None:
    if request.status is not Status.ASSIGNED:
        return
    request.started_at = now()
    _move(db, request, user, "started", Status.IN_REVIEW)
    record(db, user, Event.REVIEW_STARTED, request_id=request.request_id)
    _tell(db, request, "review_started", "The review has begun",
          "A clinician is looking at your package.")  # fmt: skip


def save_draft(
    db: Session, user: User, request: ExpertReviewRequest, words: dict[str, str | None]
) -> ExpertReviewResponse:
    if request.status in COMPLETED:
        raise ApiError(409, "already_answered", "The answer was already sent and stays as it is.")
    start(db, user, request)
    response = request.response
    if response is None:
        response = ExpertReviewResponse(
            request=request,
            professional_id=user.user_id,
            professional_name=user.full_name,
            professional_designation=user.designation,
        )
        db.add(response)
    for name, value in words.items():
        setattr(response, name, value or None)
    return response


def send(
    db: Session, user: User, request: ExpertReviewRequest, words: dict[str, str | None]
) -> None:
    missing = [label for name, label in NEEDED.items() if not words.get(name)]
    if missing:
        raise ApiError(422, "incomplete_answer", f"Fill in the {' and the '.join(missing)}.")
    response = save_draft(db, user, request, words)
    response.professional_name, response.professional_designation = user.full_name, user.designation
    response.sent_at = request.responded_at = now()
    _move(db, request, user, "answered", Status.RESPONSE_SENT)
    record(db, user, Event.REVIEW_ANSWERED, request_id=request.request_id)
    _tell(db, request, "review_answered", "Your expert review is ready",
          "Read what the clinician wrote about your package.")  # fmt: skip


def close(db: Session, user: User, request: ExpertReviewRequest, note: str | None) -> None:
    """The person who asked can close it once it is answered, and an admin at any time."""
    if request.status is Status.CLOSED:
        raise ApiError(409, "already_closed", "This request is already closed.")
    if user.role is not Role.ADMIN and request.status is not Status.RESPONSE_SENT:
        raise ApiError(409, "not_answered", "This request has no answer yet.")
    if request.status is not Status.RESPONSE_SENT and not note:
        raise ApiError(422, "reason_needed", "Say why it is closed without an answer.")
    request.closed_at = now()
    _move(db, request, user, "closed", Status.CLOSED, note)
    record(db, user, Event.REVIEW_CLOSED, request_id=request.request_id)
    if request.response and not request.response.sent_at:
        db.delete(request.response)  # a draft that nobody will send
        request.response = None
    _tell(db, request, "review_closed", "Your request is closed",
          note or "You can still read the answer.")  # fmt: skip


def _move(
    db: Session,
    request: ExpertReviewRequest,
    user: User | None,
    action: str,
    to: Status,
    note: str | None = None,
) -> None:
    before, request.status = request.status, to
    _log(db, request, user, action, before, to, note)


def _log(db: Session, request, user: User | None, action: str, before, to, note: str | None = None):
    db.add(
        ExpertReviewActivity(
            request_id=request.request_id,
            actor_id=user.user_id if user else None,
            action=action,
            from_status=before.value if before else None,
            to_status=to.value,
            note=note[:500] if note else None,
        )
    )


def _tell(db: Session, request: ExpertReviewRequest, kind: str, title: str, message: str) -> None:
    link = f"/my-reviews/{request.review_number}"
    title = f"{request.review_number}: {title[0].lower()}{title[1:]}"
    notify(db, request.consumer_id, kind, title, message, link)


# --- Reading ------------------------------------------------------------------------------


def find(db: Session, user: User, number: str) -> ExpertReviewRequest:
    """Only for the person who asked, the clinician who has it, and admins. Everybody
    else gets the same answer as for a number that does not exist."""
    request = db.scalar(
        select(ExpertReviewRequest).where(ExpertReviewRequest.review_number == number.upper())
    )
    if request is None or not (
        user.role is Role.ADMIN
        or request.consumer_id == user.user_id
        or (
            user.role is Role.HEALTHCARE_PROFESSIONAL
            and user.is_approved
            and request.professional_id == user.user_id
        )
    ):
        raise ApiError(404, "review_not_found", "There is no such review request in your account.")
    return request


def requests(
    status: Status | None = None, group: str | None = None, q: str | None = None
) -> Select[tuple[ExpertReviewRequest]]:
    """`group` is one of the counts on the dashboards."""
    query = (
        select(ExpertReviewRequest)
        .join(ExpertReviewRequest.verification)
        .join(Verification.details)
        .join(User, User.user_id == ExpertReviewRequest.consumer_id)
        .options(
            joinedload(ExpertReviewRequest.verification).joinedload(Verification.details),
            joinedload(ExpertReviewRequest.consumer),
            joinedload(ExpertReviewRequest.professional),
        )
        .order_by(ExpertReviewRequest.request_id.desc())
    )
    if status:
        query = query.where(ExpertReviewRequest.status == status)
    if group:
        inside = {"pending": (Status.PENDING,), "in_progress": IN_PROGRESS, "completed": COMPLETED}
        query = query.where(ExpertReviewRequest.status.in_(inside[group]))
    if q and q.strip():
        text = q.strip()
        query = query.where(
            or_(
                ExpertReviewRequest.review_number.icontains(text, autoescape=True),
                VerificationDetail.ocr_medicine_name.icontains(text, autoescape=True),
                User.full_name.icontains(text, autoescape=True),
            )
        )
    return query


def row(request: ExpertReviewRequest, viewer: User) -> dict:
    is_consumer = request.consumer_id == viewer.user_id
    person = request.professional
    return {
        "review_number": request.review_number,
        "verification_id": request.verification_id,
        "medicine_name": request.verification.details.ocr_medicine_name,
        "ai_status": request.verification.verification_status,
        "status": request.status,
        "submitted_at": request.submitted_at,
        "responded_at": request.responded_at,
        "consumer_name": None if is_consumer else request.consumer.full_name,
        # Consumers learn the name together with the answer.
        "professional_name": person.full_name
        if person and (not is_consumer or request.responded_at)
        else None,
    }


def listed(
    db: Session, viewer: User, query: Select[tuple[ExpertReviewRequest]], limit: int, offset: int
) -> dict:
    total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    found = db.scalars(query.limit(limit).offset(offset)).all()
    return {"total": total, "items": [row(request, viewer) for request in found]}


def full(db: Session, request: ExpertReviewRequest, viewer: User) -> dict:
    is_consumer = request.consumer_id == viewer.user_id
    is_reviewer = request.professional_id == viewer.user_id
    is_admin = viewer.role is Role.ADMIN
    response = request.response
    if response and not response.sent_at and not is_reviewer:
        response = None  # nobody else reads a draft
    consumer = request.consumer
    return {
        **row(request, viewer),
        "image_url": f"/api/verifications/{request.verification_id}/image",
        "consumer_message": request.consumer_message,
        # The lines read and the timings are for people who know what they mean.
        "ai_report": {k: v for k, v in request.ai_report.items() if k != "analysis"}
        if is_consumer
        else request.ai_report,
        "consumer": None
        if is_consumer
        else {"full_name": consumer.full_name, "email": consumer.email, "phone": consumer.phone},
        "assigned_at": request.assigned_at,
        "started_at": request.started_at,
        "closed_at": request.closed_at,
        "response": response,
        "activity": _activity(db, request) if is_admin else [],
        "can_answer": is_reviewer and request.status in IN_PROGRESS,
        "can_close": (is_admin and request.status is not Status.CLOSED)
        or (is_consumer and request.status is Status.RESPONSE_SENT),
    }


def _activity(db: Session, request: ExpertReviewRequest) -> list[dict]:
    rows = db.scalars(
        select(ExpertReviewActivity)
        .options(joinedload(ExpertReviewActivity.actor))
        .where(ExpertReviewActivity.request_id == request.request_id)
        .order_by(ExpertReviewActivity.activity_id)
    )
    return [
        {
            "action": item.action,
            "by": item.actor.full_name if item.actor else None,
            "from_status": item.from_status,
            "to_status": item.to_status,
            "note": item.note,
            "at": item.created_at,
        }
        for item in rows
    ]


def counts(db: Session, *conditions) -> dict[str, int]:
    rows = db.execute(
        select(ExpertReviewRequest.status, func.count())
        .where(*conditions)
        .group_by(ExpertReviewRequest.status)
    )
    by = {status: number for status, number in rows}
    return {
        "total": sum(by.values()),
        "pending": by.get(Status.PENDING, 0),
        "in_progress": sum(by.get(status, 0) for status in IN_PROGRESS),
        "completed": sum(by.get(status, 0) for status in COMPLETED),
    }


def workloads(db: Session) -> list[dict]:
    """Every clinician with their open and finished requests."""
    people = db.scalars(
        select(User).where(User.role == Role.HEALTHCARE_PROFESSIONAL).order_by(User.full_name)
    ).all()
    numbers = [person.user_id for person in people]
    theirs: dict[int, list[ExpertReviewRequest]] = {}
    query = select(ExpertReviewRequest).where(ExpertReviewRequest.professional_id.in_(numbers))
    for request in db.scalars(query):
        theirs.setdefault(request.professional_id, []).append(request)
    latest = dict(
        db.execute(
            select(ExpertReviewActivity.actor_id, func.max(ExpertReviewActivity.created_at))
            .where(ExpertReviewActivity.actor_id.in_(numbers))
            .group_by(ExpertReviewActivity.actor_id)
        ).all()
    )
    found = []
    for person in people:
        own = theirs.get(person.user_id, [])
        hours = [
            (r.responded_at - r.assigned_at).total_seconds() / 3600
            for r in own
            if r.responded_at and r.assigned_at
        ]
        found.append(
            {
                "user_id": person.user_id,
                "full_name": person.full_name,
                "designation": person.designation,
                "organisation": person.organisation,
                "is_active": person.is_active,
                "approval_status": person.approval_status,
                "open": sum(r.status in IN_PROGRESS for r in own),
                "completed": sum(r.status in COMPLETED for r in own),
                "median_hours": round(statistics.median(hours), 1) if hours else None,
                "last_activity": latest.get(person.user_id),
            }
        )
    return found
