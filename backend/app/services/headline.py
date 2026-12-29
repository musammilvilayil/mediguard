"""Says in one sentence what a check found, and what to do about it.

There are only three answers, and "Unable to verify" covers a blurry photo as well as a batch that
nobody recorded. This sentence tells them apart. It never changes the answer. It is made from the
stored analysis, so checks from before it existed have one too.
"""

from app.services.decision import FIELD_NAMES
from app.services.matching import Match

ANOTHER_SIDE = (
    "Take a photo of the side with the batch number and the expiry date, or type them in."
)
ASK = "Ask a pharmacist or the manufacturer about it."

# What is always said for a reason, whatever was read.
FIXED = {
    "dates_contradict": (
        "The package says that it expires before it was made",
        "Compare both dates with the package. If they are right, ask for an expert review.",
    ),
    "qr_mismatch": (
        "The QR code and the print name different batches",
        "Look at both on the package, and ask for an expert review.",
    ),
    "image_unusable": (
        "This photo cannot be read",
        "Take it again in good light, straight from above and without moving.",
    ),
    "no_package": (
        "No medicine package was found in this photo",
        "Fill the photo with one package, with its name and batch number.",
    ),
    "photo_unclear": (
        "The photo is too blurry to be sure",
        "Take it again without moving, so that every character is sharp.",
    ),
    "edited": (
        "A detail was changed, and the photo shows something else",
        "Compare the changed detail with the package once more.",
    ),
    "ai_only": (
        "Only Gemini could read this package",
        "Take a sharper photo, so that the app can read it too.",
    ),
    "in_doubt": (
        "One detail is close to the record, but not the same",
        "Compare it with the package, character by character.",
    ),
    "visual_check": (
        "The print matches, but the package looks unusual",
        "Ask a pharmacist to look at it.",
    ),
}


def headline(analysis: dict) -> dict[str, str]:
    """The title and the next step."""
    reason = analysis.get("reason", "")
    if reason in FIXED:
        title, next_step = FIXED[reason]
    elif reason == "record_match":
        title, next_step = _matched(analysis.get("expired", False))
    elif reason == "record_conflict":
        title, next_step = _different(analysis)
    elif reason == "evidence_missing":
        title, next_step = _missing(analysis)
    else:
        title, next_step = _not_confirmed(analysis)
    return {"title": title, "next_step": next_step}


def _matched(expired: bool) -> tuple[str, str]:
    if expired:
        return (
            "The print agrees with the record, but the package has expired",
            "Compare the expiry date with the package once more.",
        )
    return (
        "The print agrees with the record",
        "Look at the seal and the package yourself too. A good copy carries the same print.",
    )


def _different(analysis: dict) -> tuple[str, str]:
    names = [FIELD_NAMES[name] for name in _with(analysis, Match.CONFLICTING)]
    if not names:
        return "The print does not agree with the record", ASK
    verb = "does" if len(names) == 1 else "do"
    return (
        f"The {' and the '.join(names)} {verb} not agree with the record",
        "Compare the marked print with the package, and ask for an expert review.",
    )


def _missing(analysis: dict) -> tuple[str, str]:
    """The name or the batch number was not read."""
    if any(issue.get("code") == "blurry" for issue in analysis["quality"].get("issues", [])):
        return "The print is too blurry to read", FIXED["photo_unclear"][1]
    if not analysis["fields"]:
        return "No medicine details were found in this photo", FIXED["no_package"][1]
    name, batch = _field(analysis, "medicine_name"), _field(analysis, "batch_number")
    if _known(analysis) and not batch.get("readable"):
        return "No batch number was found on this side", ANOTHER_SIDE
    if batch.get("readable") and not name.get("readable"):
        return "The medicine name could not be read", "Type the name in as it is printed."
    return "No medicine details were found in this photo", FIXED["no_package"][1]


def _not_confirmed(analysis: dict) -> tuple[str, str]:
    exact = _with(analysis, Match.EXACT)
    if "medicine_name" in exact and "batch_number" in exact:
        return (
            "Name and batch number match, but the expiry date could not be read",
            "Take a photo of the expiry date, or type it in as it is printed.",
        )
    if "medicine_name" in exact:
        return (
            "The medicine is in the records, but this batch is not",
            f"Compare the batch number with the package. If it is right: {ASK[0].lower()}{ASK[1:]}",
        )
    if _known(analysis):
        return "The medicine was recognised, but there is no record of this package", ASK
    return "This product is not in the records", ASK


def _known(analysis: dict) -> bool:
    """The name was found in the records, or an active ingredient was read on the package."""
    return "medicine_name" in _with(analysis, Match.EXACT) or bool(analysis.get("ingredients"))


def _with(analysis: dict, status: Match) -> list[str]:
    rows = [*analysis["fields"], *analysis.get("other_fields", [])]
    return [row["field"] for row in rows if row["status"] == status.value]


def _field(analysis: dict, name: str) -> dict:
    return next((row for row in analysis["fields"] if row["field"] == name), {})
