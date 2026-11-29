"""Generate a downloadable PDF job card / workshop bill."""

from __future__ import annotations

from decimal import Decimal
from io import BytesIO

from fpdf import FPDF

from app.services.stock_match_service import fmt_inr


def _inr(v: str | Decimal | int | None) -> str:
    if v is None:
        return ""
    return fmt_inr(Decimal(v)).replace("₹", "Rs.")


class _CardPDF(FPDF):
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
    job_no: int,
    job_type: str,
    customer_name: str,
    customer_phone: str,
    tractor_model: str,
    registration_no: str | None,
    hour_meter: int | None,
    complaint: str,
    work_done: str | None,
    lines: list[dict],
    subtotal: str | None,
    discount: str | None,
    total: str | None,
    final_amount: str | None,
    estimate_amount: str | None,
    amount_paid: str | None,
    next_service_due_on: str | None,
    next_service_due_hours: int | None,
    created_at: str,
    delivered_at: str | None,
) -> bytes:
    pdf = _CardPDF("P", "mm", "A4")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    w = pdf.w - 20  # usable width (10mm margins)

    # ---- header ----
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(w / 2, 7, dealer_name)
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(w / 2, 7, "JOB CARD", align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    city_phone = " | ".join(filter(None, [dealer_city, dealer_phone]))
    type_label = job_type.replace("_", " ").title()
    pdf.cell(w / 2, 5, city_phone)
    pdf.cell(w / 2, 5, f"#{job_no}  {type_label}", align="R", new_x="LMARGIN", new_y="NEXT")
    date_str = (delivered_at or created_at)[:10]
    pdf.cell(w, 5, date_str, align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.line(10, pdf.get_y(), 10 + w, pdf.get_y())
    pdf.ln(3)

    # ---- customer + tractor ----
    pdf.set_font("Helvetica", "", 7)
    pdf.set_text_color(100)
    pdf.cell(w / 2, 4, "CUSTOMER")
    pdf.cell(w / 2, 4, "TRACTOR", new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0)
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(w / 2, 5, customer_name)
    pdf.cell(w / 2, 5, tractor_model, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    pdf.cell(w / 2, 5, customer_phone)
    tractor_info = " | ".join(
        filter(None, [registration_no, f"{hour_meter} h" if hour_meter else None])
    )
    pdf.cell(w / 2, 5, tractor_info, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    # ---- complaint + work done ----
    pdf.set_font("Helvetica", "", 7)
    pdf.set_text_color(100)
    pdf.cell(w, 4, "COMPLAINT", new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0)
    pdf.set_font("Helvetica", "", 9)
    pdf.multi_cell(w, 5, complaint)
    if work_done:
        pdf.ln(2)
        pdf.set_font("Helvetica", "", 7)
        pdf.set_text_color(100)
        pdf.cell(w, 4, "WORK DONE", new_x="LMARGIN", new_y="NEXT")
        pdf.set_text_color(0)
        pdf.set_font("Helvetica", "", 9)
        pdf.multi_cell(w, 5, work_done)
    pdf.ln(3)

    # ---- line items table ----
    if lines:
        col_w = [w * 0.45, w * 0.1, w * 0.2, w * 0.25]
        pdf.set_font("Helvetica", "", 7)
        pdf.set_text_color(100)
        pdf.set_draw_color(180)
        pdf.line(10, pdf.get_y(), 10 + w, pdf.get_y())
        pdf.cell(col_w[0], 5, "ITEM")
        pdf.cell(col_w[1], 5, "QTY", align="R")
        pdf.cell(col_w[2], 5, "RATE", align="R")
        pdf.cell(col_w[3], 5, "AMOUNT", align="R", new_x="LMARGIN", new_y="NEXT")
        pdf.line(10, pdf.get_y(), 10 + w, pdf.get_y())
        pdf.set_text_color(0)
        pdf.set_font("Helvetica", "", 9)
        for ln in lines:
            desc = ln.get("description", "")
            kind = ln.get("kind", "")
            part_no = ln.get("part_no")
            sub = f"{kind}{' | ' + part_no if part_no else ''}"
            pdf.cell(col_w[0], 5, desc[:40])
            pdf.cell(col_w[1], 5, str(int(float(ln.get("qty", 1)))), align="R")
            pdf.cell(col_w[2], 5, _inr(ln.get("unit_price")), align="R")
            pdf.cell(col_w[3], 5, _inr(ln.get("amount")), align="R", new_x="LMARGIN", new_y="NEXT")
            if sub:
                pdf.set_font("Helvetica", "", 7)
                pdf.set_text_color(100)
                pdf.cell(col_w[0], 4, sub)
                pdf.ln()
                pdf.set_text_color(0)
                pdf.set_font("Helvetica", "", 9)
        pdf.line(10, pdf.get_y(), 10 + w, pdf.get_y())
        pdf.ln(2)

    # ---- totals ----
    tot_x = 10 + w * 0.55
    tot_w = w * 0.45
    if subtotal:
        pdf.set_x(tot_x)
        pdf.set_font("Helvetica", "", 9)
        pdf.cell(tot_w / 2, 5, "Subtotal")
        pdf.cell(tot_w / 2, 5, _inr(subtotal), align="R", new_x="LMARGIN", new_y="NEXT")
    if discount and Decimal(discount) > 0:
        pdf.set_x(tot_x)
        pdf.cell(tot_w / 2, 5, "Discount")
        pdf.cell(tot_w / 2, 5, f"- {_inr(discount)}", align="R", new_x="LMARGIN", new_y="NEXT")

    bill = total or final_amount or estimate_amount
    label = "Total" if final_amount else "Estimate"
    pdf.set_x(tot_x)
    pdf.line(tot_x, pdf.get_y(), tot_x + tot_w, pdf.get_y())
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(tot_w / 2, 6, label)
    pdf.cell(tot_w / 2, 6, _inr(bill), align="R", new_x="LMARGIN", new_y="NEXT")

    if final_amount:
        paid = amount_paid or "0"
        pdf.set_x(tot_x)
        pdf.set_font("Helvetica", "", 9)
        pdf.cell(tot_w / 2, 5, "Paid")
        pdf.cell(tot_w / 2, 5, _inr(paid), align="R", new_x="LMARGIN", new_y="NEXT")
        balance = Decimal(final_amount) - Decimal(paid)
        if balance > 0:
            pdf.set_x(tot_x)
            pdf.set_font("Helvetica", "B", 10)
            pdf.cell(tot_w / 2, 5, "Balance")
            pdf.cell(tot_w / 2, 5, _inr(balance), align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    # ---- next service ----
    if next_service_due_on:
        hrs = f" / {next_service_due_hours} h" if next_service_due_hours else ""
        pdf.set_font("Helvetica", "", 9)
        pdf.set_fill_color(240)
        pdf.cell(
            w,
            6,
            f"Next service due: {next_service_due_on}{hrs}",
            fill=True,
            new_x="LMARGIN",
            new_y="NEXT",
        )
        pdf.ln(4)

    # ---- signature lines ----
    y = pdf.get_y() + 15
    if y > pdf.h - 25:
        pdf.add_page()
        y = pdf.get_y() + 15
    pdf.set_draw_color(150)
    pdf.line(10, y, 10 + w / 2 - 10, y)
    pdf.line(10 + w / 2 + 10, y, 10 + w, y)
    pdf.set_y(y + 1)
    pdf.set_font("Helvetica", "", 7)
    pdf.set_text_color(100)
    pdf.cell(w / 2, 4, "Customer signature")
    pdf.cell(w / 2, 4, "Workshop signature", align="R")

    buf = BytesIO()
    pdf.output(buf)
    return buf.getvalue()
