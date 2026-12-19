"""Verification history as a CSV or PDF file."""

import csv
import io
from collections.abc import Iterable
from datetime import UTC, datetime

from app.database.models import Verification, VerificationStatus
from app.database.schemas import DISCLAIMER

COLUMNS = ("Check", "Date (UTC)", "Result", "Medicine name", "Batch", "Made", "Expires")
STATUS_TEXT = {
    VerificationStatus.APPEARS_GENUINE: "Appears genuine",
    VerificationStatus.SUSPICIOUS: "Suspicious",
    VerificationStatus.UNABLE_TO_VERIFY: "Unable to verify",
}


def _row(item: Verification) -> tuple[str, ...]:
    details = item.details
    return (
        str(item.verification_id),
        item.verification_date.strftime("%Y-%m-%d %H:%M"),
        STATUS_TEXT[item.verification_status],
        details.ocr_medicine_name or "",
        details.ocr_batch_number or "",
        str(details.ocr_manufacturing_date or ""),
        str(details.ocr_expiry_date or ""),
    )


def to_csv(items: Iterable[Verification]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(COLUMNS)
    for item in items:
        writer.writerow([_plain_text(value) for value in _row(item)])
    writer.writerow([])
    writer.writerow([DISCLAIMER])
    return buffer.getvalue().encode("utf-8-sig")  # the mark Excel needs to show accents


def _plain_text(value: str) -> str:
    """Text read from a photo must not run as a formula when the file is opened in Excel."""
    return f"'{value}" if value.lstrip().startswith(("=", "+", "-", "@", "\t", "\r")) else value


def to_pdf(items: Iterable[Verification]) -> bytes:
    from fpdf import FPDF
    from fpdf.fonts import FontFace

    def safe(text: str) -> str:
        # The built-in PDF fonts cover Western European letters only.
        return text.encode("latin-1", "replace").decode("latin-1")

    class Document(FPDF):
        def footer(self) -> None:
            self.set_y(-18)
            self.set_font("Helvetica", size=8)
            self.multi_cell(0, 4, safe(DISCLAIMER), align="L", new_x="LMARGIN", new_y="NEXT")
            self.cell(0, 4, f"Page {self.page_no()} of {{nb}}", align="R")

    pdf = Document(orientation="landscape", format="A4")
    pdf.set_auto_page_break(True, margin=22)
    pdf.set_title("MediGuard verification history")
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, "MediGuard verification history", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=9)
    created = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    pdf.cell(0, 6, f"Created {created}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)
    heading = FontFace(emphasis="BOLD", fill_color=(226, 236, 232))
    with pdf.table(col_widths=(12, 26, 28, 62, 32, 20, 20), headings_style=heading) as table:
        table.row(COLUMNS)
        for item in items:
            table.row([safe(value) for value in _row(item)])
    return bytes(pdf.output())
