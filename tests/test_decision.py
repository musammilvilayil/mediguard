"""The rules themselves, away from photos and the database."""

from datetime import date
from types import SimpleNamespace

import pytest
from app.config import Settings
from app.services.classifier import UNAVAILABLE, ClassifierResult
from app.services.decision import decide
from app.services.detection import Box, DetectionResult
from app.services.matching import FieldMatch, Match, MatchResult
from app.services.quality import QualityIssue, QualityReport

SETTINGS = Settings(_env_file=None, jwt_secret="x" * 32)
TODAY = date(2026, 12, 19)
BOX = DetectionResult("custom", Box(0, 0, 10, 10), 0.9, "package")
NO_BOX = DetectionResult("custom", None)
GLARE = QualityIssue("glare", "warning", "Reflection.", "Tilt.")
BLUR = QualityIssue("blurry", "blocking", "The photo is blurry.", "Hold still.")

E, P, C, U = Match.EXACT, Match.PARTIAL, Match.CONFLICTING, Match.UNAVAILABLE
UNREAD = "unread"


def _quality(*issues) -> QualityReport:
    return QualityReport(1600, 1200, 0.2, 120, 40, 0.0, issues)


def _match(name=E, batch=E, made=E, expires=E, expiry=date(2028, 2, 29)) -> MatchResult:
    names = ("medicine_name", "batch_number", "manufacturing_date", "expiry_date")
    fields = tuple(
        FieldMatch(field, U, None, None, "", False)
        if status == UNREAD
        else FieldMatch(field, status, "read", "record", "")
        for field, status in zip(names, (name, batch, made, expires), strict=True)
    )
    record = SimpleNamespace(expiry_date=expiry) if batch is E else None
    return MatchResult(fields, record, None, "read")


def _decide(match, *, quality=None, detection=BOX, cnn=UNAVAILABLE):
    return decide(quality or _quality(), detection, match, cnn, SETTINGS, TODAY)


@pytest.mark.parametrize(
    ("fields", "status", "reason"),
    [
        ((E, E, E, E), "APPEARS_GENUINE", "record_match"),
        ((E, E, UNREAD, E), "APPEARS_GENUINE", "record_match"),
        ((E, E, U, E), "APPEARS_GENUINE", "record_match"),
        # Conflicts
        ((E, E, E, C), "SUSPICIOUS", "record_conflict"),
        ((E, E, C, E), "SUSPICIOUS", "record_conflict"),
        ((E, C, U, U), "SUSPICIOUS", "record_conflict"),
        ((E, C, UNREAD, UNREAD), "SUSPICIOUS", "record_conflict"),
        ((P, E, E, C), "SUSPICIOUS", "record_conflict"),
        # Not enough to say either way
        ((E, U, U, U), "UNABLE_TO_VERIFY", "not_confirmed"),
        ((U, U, U, U), "UNABLE_TO_VERIFY", "not_confirmed"),
        ((P, E, E, E), "UNABLE_TO_VERIFY", "not_confirmed"),
        ((E, P, U, U), "UNABLE_TO_VERIFY", "not_confirmed"),
        ((E, E, E, UNREAD), "UNABLE_TO_VERIFY", "not_confirmed"),
        ((E, E, E, U), "UNABLE_TO_VERIFY", "not_confirmed"),
        # Needed evidence missing: this comes before any conflict
        ((UNREAD, E, E, C), "UNABLE_TO_VERIFY", "evidence_missing"),
        ((E, UNREAD, U, U), "UNABLE_TO_VERIFY", "evidence_missing"),
        ((UNREAD, UNREAD, UNREAD, UNREAD), "UNABLE_TO_VERIFY", "evidence_missing"),
    ],
)
def test_policy_table(fields, status, reason):
    decision = _decide(_match(*fields))
    assert (decision.status, decision.reason) == (status, reason)


def test_unusable_photo_comes_before_everything():
    decision = _decide(_match(expires=C), quality=_quality(BLUR))
    assert (decision.status, decision.reason) == ("UNABLE_TO_VERIFY", "image_unusable")
    assert "blurry" in decision.explanation


def test_no_package():
    assert _decide(None, detection=NO_BOX).reason == "no_package"


@pytest.mark.parametrize(
    ("score", "status"),
    [(0.49, "APPEARS_GENUINE"), (0.50, "UNABLE_TO_VERIFY"), (1.0, "UNABLE_TO_VERIFY")],
)
def test_visual_score_can_block_genuine_but_never_means_suspicious(score, status):
    decision = _decide(_match(), cnn=ClassifierResult(True, score, "efficientnet_b0", "1"))
    assert decision.status == status
    assert not any("visual model is not available" in text for text in decision.warnings)


def test_missing_visual_model_is_said_openly():
    assert any("visual model is not available" in text for text in _decide(_match()).warnings)


def test_expired_batch_is_warned_about_first_even_when_it_matches():
    decision = _decide(_match(expiry=date(2026, 12, 18)), quality=_quality(GLARE))
    assert decision.status == "APPEARS_GENUINE"
    assert "past its expiry date" in decision.warnings[0]
    assert "Reflection." in decision.warnings
    on_the_day = _decide(_match(expiry=TODAY))
    assert not any("expiry" in text for text in on_the_day.warnings)


def test_explanation_lists_every_field():
    text = _decide(_match(P, E, UNREAD, C)).explanation
    assert "Close but not the same: medicine name." in text
    assert "Matched: batch number." in text
    assert "Different: expiry date." in text
    assert "Not compared: manufacturing date." in text
