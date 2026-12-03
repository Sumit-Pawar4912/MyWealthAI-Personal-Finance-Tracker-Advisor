"""
FinSage AI — Branded PDF Financial Report Generator using ReportLab
"""

from __future__ import annotations

import io
from datetime import datetime, timezone
from typing import Any, Dict, List

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def generate_financial_report_pdf(
    user_name: str,
    user_email: str,
    period_label: str,
    summary: Dict[str, Any],
    category_breakdown: Dict[str, float],
    transactions: List[Dict[str, Any]],
) -> bytes:
    """Generate a FinSage AI branded PDF report and return raw PDF bytes."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=f"FinSage AI Financial Report - {period_label}",
        author="FinSage AI",
    )

    styles = getSampleStyleSheet()
    navy = colors.HexColor("#0F172A")
    indigo = colors.HexColor("#2563EB")
    slate = colors.HexColor("#475569")
    light_bg = colors.HexColor("#F8FAFC")
    border = colors.HexColor("#CBD5E1")

    title_style = ParagraphStyle(
        "FinSageTitle", parent=styles["Heading1"], fontSize=20, textColor=navy, spaceAfter=4
    )
    subtitle_style = ParagraphStyle(
        "FinSageSub", parent=styles["Normal"], fontSize=10, textColor=indigo, spaceAfter=12
    )
    section_style = ParagraphStyle(
        "FinSageSection", parent=styles["Heading2"], fontSize=13, textColor=navy, spaceBefore=10, spaceAfter=6
    )
    body_style = ParagraphStyle(
        "FinSageBody", parent=styles["Normal"], fontSize=9.5, textColor=slate
    )

    elements = [
        Paragraph("FinSage AI", title_style),
        Paragraph(
            "FinSage AI – Intelligent Personal Finance & Wealth Management Platform | Smarter Money. Better Decisions.",
            subtitle_style,
        ),
        Paragraph(
            f"<b>Account Holder:</b> {user_name} ({user_email})<br/>"
            f"<b>Report Period:</b> {period_label}<br/>"
            f"<b>Generated At:</b> {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
            body_style,
        ),
        Spacer(1, 10),
        Paragraph("Executive Financial Summary", section_style),
    ]

    summary_rows = [
        ["Metric", "Value (INR)"],
        ["Total Income", f"INR {summary.get('income', 0):,.2f}"],
        ["Total Expenses", f"INR {summary.get('expense', 0):,.2f}"],
        ["Net Savings", f"INR {summary.get('savings', 0):,.2f}"],
        ["Savings Rate", f"{summary.get('savings_rate', 0):.1f}%"],
        ["Transaction Count", str(summary.get("transaction_count", len(transactions)))],
    ]
    summary_table = Table(summary_rows, colWidths=[90 * mm, 80 * mm])
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), navy),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                ("BACKGROUND", (0, 1), (-1, -1), light_bg),
                ("GRID", (0, 0), (-1, -1), 0.5, border),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(summary_table)
    elements.append(Spacer(1, 10))

    if category_breakdown:
        elements.append(Paragraph("Category-Wise Expense Breakdown", section_style))
        total_exp = sum(category_breakdown.values()) or 1.0
        cat_rows = [["Category", "Amount (INR)", "Share (%)"]]
        for cat, amt in sorted(category_breakdown.items(), key=lambda x: x[1], reverse=True):
            cat_rows.append([cat, f"INR {amt:,.2f}", f"{(amt / total_exp) * 100:.1f}%"])
        cat_table = Table(cat_rows, colWidths=[80 * mm, 50 * mm, 40 * mm])
        cat_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), indigo),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 0.5, border),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        elements.append(cat_table)
        elements.append(Spacer(1, 10))

    if transactions:
        elements.append(Paragraph("Transactions Ledger (up to 60 most recent)", section_style))
        tx_rows = [["Date", "Type", "Category", "Description", "Amount (INR)"]]
        for tx in transactions[:60]:
            tx_rows.append(
                [
                    str(tx.get("date", ""))[:10],
                    str(tx.get("type", "")).capitalize(),
                    str(tx.get("category", ""))[:22],
                    str(tx.get("description", ""))[:32],
                    f"INR {float(tx.get('amount', 0)):,.2f}",
                ]
            )
        tx_table = Table(tx_rows, colWidths=[26 * mm, 22 * mm, 36 * mm, 54 * mm, 32 * mm])
        tx_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), navy),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.4, border),
                    ("PADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        elements.append(tx_table)

    elements.append(Spacer(1, 12))
    elements.append(
        Paragraph(
            "Generated by FinSage AI. Figures represent user-recorded financial ledger calculations.",
            body_style,
        )
    )

    doc.build(elements)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes
