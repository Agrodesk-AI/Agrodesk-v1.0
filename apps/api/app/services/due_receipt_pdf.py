"""Generate a downloadable PDF receipt for a dues payment."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from io import BytesIO

from fpdf import FPDF

from app.services.stock_match_service import fmt_inr


def _inr(v: str | Decimal | int | None) -> str:
    if v is None:
        return ""
    return fmt_inr(Decimal(v)).replace("₹", "Rs.")


class _ReceiptPDF(FPDF):
    def header(self):
        pass

    def footer(self):
        self.set_y(-10)
        self.set_font("Helvetica", "", 7)
        self.set_text_color(120)
        self.cell(0, 4, "This is not a GST tax invoice.", align="C")


def generate(
    *,
    dealer_name: str,
    dealer_city: str | None,
    dealer_phone: str | None,
    customer_name: str,
    customer_phone: str,
    due_kind: str,
    due_description: str | None,
    due_amount: Decimal,
    due_balance: Decimal,
    payment_amount: Decimal,
    payment_mode: str,
    payment_reference: str | None,
    received_on: date,
    recorded_by_name: str | None,
    created_at: datetime,
) -> bytes:
    """Build an A4 payment receipt PDF and return raw bytes."""
    pdf = _ReceiptPDF("P", "mm", "A4")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    w = pdf.w - 20

    # ---- dealer header ----
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(w / 2, 7, dealer_name)
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(w / 2, 7, "PAYMENT RECEIPT", align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    city_phone = " | ".join(filter(None, [dealer_city, dealer_phone]))
    pdf.cell(w / 2, 5, city_phone)
    pdf.cell(w / 2, 5, str(received_on), align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.line(10, pdf.get_y(), 10 + w, pdf.get_y())
    pdf.ln(4)

    # ---- customer info ----
    pdf.set_font("Helvetica", "", 7)
    pdf.set_text_color(100)
    pdf.cell(w, 4, "RECEIVED FROM", new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(w, 6, customer_name, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    pdf.cell(w, 5, customer_phone, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    # ---- due context ----
    pdf.set_font("Helvetica", "", 7)
    pdf.set_text_color(100)
    pdf.cell(w, 4, "FOR", new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0)
    pdf.set_font("Helvetica", "", 9)
    kind_label = due_kind.replace("_", " ").title()
    desc = f"{kind_label}: {due_description}" if due_description else kind_label
    pdf.cell(w, 5, desc[:80], new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    # ---- payment details table ----
    pdf.set_draw_color(180)
    pdf.line(10, pdf.get_y(), 10 + w, pdf.get_y())
    col_l = w * 0.5
    col_r = w * 0.5

    rows = [
        ("Amount Paid", _inr(payment_amount), True),
        ("Mode", payment_mode.upper(), False),
    ]
    if payment_reference:
        rows.append(("Reference", payment_reference, False))
    rows.append(("Date", str(received_on), False))
    if recorded_by_name:
        rows.append(("Recorded By", recorded_by_name, False))

    for label, value, bold in rows:
        pdf.set_font("Helvetica", "B" if bold else "", 10 if bold else 9)
        pdf.cell(col_l, 6, label)
        pdf.cell(col_r, 6, value, align="R", new_x="LMARGIN", new_y="NEXT")

    pdf.line(10, pdf.get_y(), 10 + w, pdf.get_y())
    pdf.ln(4)

    # ---- balance summary ----
    pdf.set_fill_color(245)
    pdf.set_font("Helvetica", "", 9)
    pdf.cell(w / 3, 6, "Total Due", fill=True)
    pdf.cell(w / 3, 6, "This Payment", align="C", fill=True)
    pdf.cell(w / 3, 6, "Balance", align="R", fill=True, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(w / 3, 7, _inr(due_amount))
    pdf.cell(w / 3, 7, _inr(payment_amount), align="C")
    pdf.cell(w / 3, 7, _inr(due_balance), align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)

    if due_balance == 0:
        pdf.set_font("Helvetica", "B", 12)
        pdf.set_text_color(0, 128, 0)
        pdf.cell(w, 8, "PAID IN FULL", align="C", new_x="LMARGIN", new_y="NEXT")
        pdf.set_text_color(0)

    # ---- signature lines ----
    y = pdf.get_y() + 20
    if y > pdf.h - 25:
        pdf.add_page()
        y = pdf.get_y() + 20
    pdf.set_draw_color(150)
    pdf.line(10, y, 10 + w / 2 - 10, y)
    pdf.line(10 + w / 2 + 10, y, 10 + w, y)
    pdf.set_y(y + 1)
    pdf.set_font("Helvetica", "", 7)
    pdf.set_text_color(100)
    pdf.cell(w / 2, 4, "Customer signature")
    pdf.cell(w / 2, 4, "Dealer signature", align="R")

    buf = BytesIO()
    pdf.output(buf)
    return buf.getvalue()
