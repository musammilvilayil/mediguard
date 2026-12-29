"""Medicine QR Scanner: decodes a code and compares what it says with the central records.

A match means that the code agrees with the records, never that the medicine is genuine: a printed
code can be copied.
"""

import logging
import re
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime

import numpy as np
import zxingcpp
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.database.models import (
    Medicine,
    MedicineBatch,
    MedicineQrCode,
    QrScan,
    ScanReview,
    ScanStatus,
    User,
)
from app.services import codes
from app.services.codes import Decoded
from app.services.formulation import strength_value
from app.services.matching import normalize_name
from app.services.parsing import normalize_batch

logger = logging.getLogger("mediguard")
MAX_CONTENT = 2000
NOTE = (
    "A code can be copied onto another package. A match only says that the code agrees with the "
    "records. It does not prove that the medicine is genuine."
)
_FORMATS = (zxingcpp.BarcodeFormat.QRCode, zxingcpp.BarcodeFormat.DataMatrix)
_WORDS = re.compile(r"\b(?:pvt|private|ltd|limited|inc|llp|co|company|laboratories|labs)\b\.?")


@dataclass
class Scan:
    decoded: Decoded
    status: ScanStatus
    reasons: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    code: MedicineQrCode | None = None
    medicine: Medicine | None = None
    batch: MedicineBatch | None = None


def read_codes(pixels: np.ndarray) -> list[str]:
    """The text of every QR and data matrix code in the photo."""
    found = zxingcpp.read_barcodes(pixels[:, :, ::-1].copy(), formats=_FORMATS)
    texts = []
    for item in found:
        # For GS1 codes the library writes the parts as (01)…(17)…, which codes.decode reads.
        text = item.text if item.content_type == zxingcpp.ContentType.GS1 else _plain(item)
        if text.strip():
            texts.append(text.strip()[:MAX_CONTENT])
    return texts


def _plain(item) -> str:
    """The library shows control characters as names such as <GS>. Here they are needed."""
    try:
        return item.bytes.decode("utf-8")
    except UnicodeDecodeError:
        return item.text


def best(contents: list[str]) -> Decoded:
    """Packages also carry codes for advertising. The one about the medicine counts."""
    read = [codes.decode(text) for text in contents]
    return next((item for item in read if item.about_a_medicine), read[0])


# --- Comparing -------------------------------------------------------------------------


def compare(db: Session, decoded: Decoded, today: date | None = None) -> Scan:
    today = today or datetime.now(UTC).date()
    scan = _compare(db, decoded)
    scan.warnings += decoded.problems
    expiry = decoded.expiry_date or (scan.batch.expiry_date if scan.batch else None)
    if expiry and expiry < today:
        scan.warnings.append(f"This package expired on {expiry:%d %B %Y}.")
    return scan


def _compare(db: Session, decoded: Decoded) -> Scan:
    registered = _registered(db, decoded)
    if registered:
        return _with_code(db, decoded, registered)
    if decoded.gtin:
        return Scan(
            decoded,
            ScanStatus.UNREGISTERED_CODE,
            ["The product number in this code is not in the records. They may be incomplete."],
        )
    if decoded.medicine_name or decoded.brand_name or decoded.generic_name:
        return _by_name(db, decoded)
    if decoded.about_a_medicine:
        return Scan(
            decoded,
            ScanStatus.UNABLE_TO_VERIFY,
            ["The code names neither a product number nor a medicine to compare with."],
        )
    return Scan(
        decoded,
        ScanStatus.UNABLE_TO_VERIFY,
        ["This code holds no medicine details that can be compared with the records."],
    )


def _registered(db: Session, decoded: Decoded) -> list[MedicineQrCode]:
    query = select(MedicineQrCode).options(
        joinedload(MedicineQrCode.medicine).joinedload(Medicine.maker),
        joinedload(MedicineQrCode.batch),
    )
    if decoded.gtin:
        return list(db.scalars(query.where(MedicineQrCode.gtin == decoded.gtin)))
    key = codes.code_key(None, None, None, decoded.content)
    return list(db.scalars(query.where(MedicineQrCode.code_key == key)))


def _with_code(db: Session, decoded: Decoded, known: list[MedicineQrCode]) -> Scan:
    """`known` are all registered codes with this product number, or the one with this text."""
    batch = decoded.batch_number and normalize_batch(decoded.batch_number)
    serial = (decoded.serial_number or "").upper()

    def fits(code: MedicineQrCode) -> int:
        """How exactly a registered code is the one that was scanned."""
        own_batch = code.batch and normalize_batch(code.batch.batch_number)
        same_batch = bool(batch and own_batch == batch)
        same_serial = bool(serial and (code.serial_number or "").upper() == serial)
        return 4 * (same_serial and same_batch) + 2 * same_batch + (code.batch is None)

    code = max(known, key=lambda c: (fits(c), -c.qr_id))
    scan = Scan(decoded, ScanStatus.VERIFIED_INFORMATION, code=code, medicine=code.medicine)
    scan.batch = code.batch if decoded.gtin is None else _batch(db, code.medicine_id, batch)
    if not code.is_active:
        scan.status = ScanStatus.INFORMATION_MISMATCH
        scan.reasons.append("This code was withdrawn from the records.")
        return scan
    serials = {
        (c.serial_number or "").upper()
        for c in known
        if c.serial_number and (c.batch_id == (scan.batch.batch_id if scan.batch else None))
    }
    if batch and scan.batch is None:
        scan.status = ScanStatus.UNREGISTERED_CODE
        scan.reasons.append(
            f"The product number belongs to {code.medicine.medicine_name}, but batch "
            f"{decoded.batch_number} is not in the records."
        )
    elif serial and serials and serial not in serials:
        scan.status = ScanStatus.UNREGISTERED_CODE
        scan.reasons.append(
            f"The serial number {decoded.serial_number} is not among the registered packages of "
            "this batch."
        )
    return _with_differences(scan)


def _batch(db: Session, medicine_id: int, wanted: str | None) -> MedicineBatch | None:
    if not wanted:
        return None
    query = select(MedicineBatch).where(MedicineBatch.medicine_id == medicine_id)
    return next((b for b in db.scalars(query) if normalize_batch(b.batch_number) == wanted), None)


def _by_name(db: Session, decoded: Decoded) -> Scan:
    """A code without a product number, such as the text codes on many Indian packages."""
    names = {normalize_name(n) for n in (decoded.medicine_name, decoded.brand_name) if n}
    if not names and decoded.generic_name:
        names = {normalize_name(decoded.generic_name)}
    dose = strength_value(decoded.strength)
    found = []
    for medicine in db.scalars(select(Medicine).options(joinedload(Medicine.maker))):
        own = {normalize_name(n) for n in (medicine.medicine_name, medicine.brand_name) if n}
        if own & names and (not dose or strength_value(medicine.strength) in (dose, None)):
            found.append(medicine)
    if not found:
        return Scan(
            decoded,
            ScanStatus.UNREGISTERED_CODE,
            ["The medicine named in this code is not in the records. They may be incomplete."],
        )
    number = decoded.batch_number and normalize_batch(decoded.batch_number)
    batches = [(medicine, _batch(db, medicine.medicine_id, number)) for medicine in found]
    medicine, batch = next(((m, b) for m, b in batches if b), (found[0], None))
    if batch is None and len(found) > 1:
        return Scan(
            decoded,
            ScanStatus.UNABLE_TO_VERIFY,
            ["Several recorded medicines have this name, and the code does not say which one."],
        )
    scan = Scan(decoded, ScanStatus.VERIFIED_INFORMATION, medicine=medicine, batch=batch)
    if batch is None:
        scan.status = ScanStatus.UNREGISTERED_CODE
        scan.reasons.append(
            f"{medicine.medicine_name} is in the records, but batch {decoded.batch_number} is not."
            if decoded.batch_number
            else f"{medicine.medicine_name} is in the records, but this code is not registered."
        )
    return _with_differences(scan)


def _with_differences(scan: Scan) -> Scan:
    differences = list(_differences(scan.decoded, scan.medicine, scan.batch))
    if differences:
        scan.status = ScanStatus.INFORMATION_MISMATCH
        scan.reasons = differences + scan.reasons
    elif scan.status is ScanStatus.VERIFIED_INFORMATION:
        what = "product and batch" if scan.batch else "product"
        scan.reasons.append(f"The {what} in this code agree with the records.")
        if not scan.batch:
            scan.reasons[-1] = "The product in this code agrees with the records."
            scan.warnings.append("The code names no batch, so only the product was compared.")
    return scan


def _differences(decoded: Decoded, medicine: Medicine, batch: MedicineBatch | None):
    names = {normalize_name(n) for n in (medicine.medicine_name, medicine.brand_name) if n}
    for name in (decoded.medicine_name, decoded.brand_name):
        if name and normalize_name(name) not in names:
            yield f"The code says {name}. The records say {medicine.medicine_name}."
    # Codes often hold the whole address, which begins with the company.
    if decoded.manufacturer and not _company(decoded.manufacturer).startswith(
        _company(medicine.manufacturer)
    ):
        yield (
            f"The code names {decoded.manufacturer} as the manufacturer. The records name "
            f"{medicine.manufacturer}."
        )
    own, recorded = strength_value(decoded.strength), strength_value(medicine.strength)
    if own and recorded and own != recorded:
        yield f"The code says {decoded.strength}. The records say {medicine.strength}."
    if batch is None:
        return
    for name, label in (("manufacturing_date", "manufacturing"), ("expiry_date", "expiry")):
        coded, known = getattr(decoded, name), getattr(batch, name)
        if coded and known and (coded.year, coded.month) != (known.year, known.month):
            yield (
                f"The {label} date in the code is {coded:%m/%Y}. The records of batch "
                f"{batch.batch_number} say {known:%m/%Y}."
            )


def _company(name: str) -> str:
    return " ".join(_WORDS.sub(" ", re.sub(r"[^a-z0-9 ]", " ", name.lower())).split())


# --- Saving --------------------------------------------------------------------------------


def save(db: Session, user: User | None, scan: Scan) -> QrScan:
    """The content is only kept when it is about a medicine. The caller commits."""
    decoded, kept = scan.decoded, scan.decoded.about_a_medicine or scan.code is not None
    doubtful = scan.status in (ScanStatus.UNREGISTERED_CODE, ScanStatus.INFORMATION_MISMATCH)

    def cut(text: str | None, length: int) -> str | None:
        return text[:length] if text else None

    row = QrScan(
        user_id=user.user_id if user else None,
        qr_id=scan.code.qr_id if scan.code else None,
        medicine_id=scan.medicine.medicine_id if scan.medicine else None,
        content=cut(decoded.content, 500) if kept else None,
        content_format=decoded.format,
        gtin=decoded.gtin,
        batch_number=cut(decoded.batch_number, 100),
        serial_number=cut(decoded.serial_number, 50),
        expiry_date=decoded.expiry_date,
        scan_status=scan.status,
        reasons=scan.reasons or None,
        review_status=ScanReview.PENDING if doubtful else ScanReview.NOT_NEEDED,
    )
    db.add(row)
    db.flush()
    return row


def visible(content: str) -> str:
    """Without control characters, for showing."""
    return "".join(c if c.isprintable() or c == "\n" else " " for c in content).strip()


def shown(decoded: Decoded) -> Decoded:
    return replace(decoded, content=visible(decoded.content))
