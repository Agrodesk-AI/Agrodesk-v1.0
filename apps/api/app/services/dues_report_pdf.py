"""Generate a PDF ageing report of all open dues for a dealer."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from io import BytesIO

from fpdf import FPDF

from app.services.stock_match_service import fmt_inr


def _inr(v: Decimal | int) -> str:
    return fmt_inr(Decimal(v)).replace("₹", "Rs.")


BUCKET_LABELS = {
    "not_due": "Not yet due",
    "0_30": "0-30 days",
    "31_60": "31-60 days",
    "61_90": "61-90 days",
    "90_plus": "90+ days",
}


class _ReportPDF(FPDF):
    """A4 landscape report with header/footer."""

    def header(self):
        pass

    def footer(self):
        self.set_y(-10)
        self.set_font("Helvetica", "", 7)
        self.set_text_color(120)
        self.cell(0, 4, f"Page {self.page_no()}/{{nb}}", align="C")


def generate(
    *,
    dealer_name: str,
    dealer_city: str | None,
    today: date,
    buckets: list[dict],
    dues: list[dict],
) -> bytes:
    """Build an A4 portrait dues ageing report and return raw bytes.

    Each due dict: customer_name, kind, description, amount, balance, due_on, bucket.
    """
    pdf = _ReportPDF("P", "mm", "A4")
    pdf.alias_nb_pages()
    pdf.add_page()
    pw = pdf.w - pdf.l_margin - pdf.r_margin

    # Dealer header
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(pw, 7, dealer_name, align="C", new_x="LMARGIN", new_y="NEXT")
    if dealer_city:
        pdf.set_font("Helvetica", "", 9)
        pdf.cell(pw, 5, dealer_city, align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    # Title
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(
        pw,
        6,
        f"Dues Ageing Report  -  {today.strftime('%d %b %Y')}",
        align="C",
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.ln(4)

    # Summary table
    pdf.set_font("Helvetica", "B", 9)
    col_w = pw / 5
    for b in buckets:
        pdf.cell(col_w, 5, BUCKET_LABELS.get(b["bucket"], b["bucket"]), border=1, align="C")
    pdf.ln()
    pdf.set_font("Helvetica", "", 9)
    for b in buckets:
        label = f"{b['count']}  |  {_inr(b['balance'])}"
        pdf.cell(col_w, 5, label, border=1, align="C")
    pdf.ln()

    total_balance = sum(Decimal(str(b["balance"])) for b in buckets)
    pdf.set_font("Helvetica", "B", 9)
    pdf.cell(col_w * 4, 5, "Total outstanding", border=1, align="R")
    pdf.cell(col_w, 5, _inr(total_balance), border=1, align="C")
    pdf.ln(8)

    # Detail table header
    cols = [
        ("Customer", pw * 0.22),
        ("Type", pw * 0.10),
        ("Description", pw * 0.22),
        ("Amount", pw * 0.12),
        ("Balance", pw * 0.12),
        ("Due on", pw * 0.10),
        ("Ageing", pw * 0.12),
    ]

    # Group dues by bucket
    for bk_key, bk_label in BUCKET_LABELS.items():
        bk_dues = [d for d in dues if d["bucket"] == bk_key]
        if not bk_dues:
            continue

        # Bucket header
        pdf.set_font("Helvetica", "B", 9)
        pdf.set_fill_color(230, 230, 230)
        bk_total = sum(Decimal(str(d["balance"])) for d in bk_dues)
        pdf.cell(
            pw,
            5,
            f"{bk_label}  ({len(bk_dues)} dues, {_inr(bk_total)})",
            border=1,
            fill=True,
            new_x="LMARGIN",
            new_y="NEXT",
        )

        # Column headers
        pdf.set_font("Helvetica", "B", 8)
        for label, w in cols:
            pdf.cell(w, 5, label, border=1, align="C")
        pdf.ln()

        # Rows
        pdf.set_font("Helvetica", "", 8)
        for d in bk_dues:
            pdf.cell(cols[0][1], 5, str(d["customer_name"])[:28], border=1)
            pdf.cell(cols[1][1], 5, str(d["kind"])[:12], border=1)
            pdf.cell(cols[2][1], 5, str(d.get("description") or "")[:30], border=1)
            pdf.cell(cols[3][1], 5, _inr(d["amount"]), border=1, align="R")
            pdf.cell(cols[4][1], 5, _inr(d["balance"]), border=1, align="R")
            pdf.cell(cols[5][1], 5, d["due_on"].strftime("%d/%m/%y"), border=1, align="C")
            pdf.cell(cols[6][1], 5, bk_label, border=1, align="C")
            pdf.ln()

        pdf.ln(2)

    buf = BytesIO()
    pdf.output(buf)
    return buf.getvalue()
