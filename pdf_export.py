"""ReportLab PDF engine for student scorecards and class summary reports."""

import io
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import pandas as pd
import qrcode
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from config import COLLEGE_LOGO_PATH, COLLEGE_NAME, PDF_DIR
from logging_config import get_logger

logger = get_logger(__name__)

PDF_DIR.mkdir(parents=True, exist_ok=True)

PRIMARY_COLOR = colors.HexColor("#6c5ce7")
DARK_BG = colors.HexColor("#2d3436")
LIGHT_TEXT = colors.HexColor("#dfe6e9")


class NumberedCanvas:
    """Mixin-style footer helper for page X of Y."""

    @staticmethod
    def add_page_number(canvas, doc):  # noqa: ANN001
        """Draw running footer with page numbers."""
        canvas.saveState()
        canvas.setFont("Helvetica", 9)
        canvas.setFillColor(colors.grey)
        page_num = canvas.getPageNumber()
        text = f"Page {page_num}"
        canvas.drawCentredString(A4[0] / 2, 0.5 * inch, text)
        canvas.drawString(inch, 0.5 * inch, COLLEGE_NAME)
        canvas.drawRightString(A4[0] - inch, 0.5 * inch, datetime.now().strftime("%Y-%m-%d"))
        canvas.restoreState()


def _get_styles() -> dict[str, ParagraphStyle]:
    """Build custom paragraph styles."""
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "CustomTitle",
            parent=base["Title"],
            fontSize=22,
            textColor=PRIMARY_COLOR,
            alignment=TA_CENTER,
            spaceAfter=12,
        ),
        "heading": ParagraphStyle(
            "CustomHeading",
            parent=base["Heading2"],
            fontSize=14,
            textColor=PRIMARY_COLOR,
            spaceAfter=8,
        ),
        "body": ParagraphStyle(
            "CustomBody",
            parent=base["Normal"],
            fontSize=11,
            spaceAfter=6,
        ),
        "small": ParagraphStyle(
            "CustomSmall",
            parent=base["Normal"],
            fontSize=9,
            textColor=colors.grey,
        ),
    }


def _generate_qr(data: str, size: int = 120) -> io.BytesIO:
    """Generate QR code image buffer."""
    qr = qrcode.QRCode(version=1, box_size=8, border=2)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


def _table_style() -> TableStyle:
    """Standard table styling."""
    return TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), PRIMARY_COLOR),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 11),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 10),
        ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#f8f9fa")),
        ("TEXTCOLOR", (0, 1), (-1, -1), colors.black),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 1), (-1, -1), 10),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f0f0f0")]),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ])


def generate_student_scorecard(
    student: dict[str, Any],
    output_path: Optional[Path] = None,
) -> bytes:
    """Generate individual student PDF scorecard.

    Args:
        student: Student record dict.
        output_path: Optional file path to save PDF.

    Returns:
        PDF content as bytes.
    """
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
    )
    styles = _get_styles()
    story = []

    if COLLEGE_LOGO_PATH and Path(COLLEGE_LOGO_PATH).exists():
        logo = Image(COLLEGE_LOGO_PATH, width=1.2 * inch, height=1.2 * inch)
        logo.hAlign = "CENTER"
        story.append(logo)
        story.append(Spacer(1, 8))

    story.append(Paragraph(COLLEGE_NAME, styles["title"]))
    story.append(Paragraph("Student LeetCode Scorecard", styles["heading"]))
    story.append(Spacer(1, 12))

    meta_data = [
        ["Field", "Value"],
        ["Name", student.get("student_name", "")],
        ["Roll Number", student.get("roll_number", "")],
        ["Department", student.get("department", "")],
        ["Year / Section", f"{student.get('year', '')} / {student.get('section', '')}"],
        ["Class", student.get("class_id", "")],
        ["LeetCode", student.get("leetcode_username", "")],
        ["Last Sync", student.get("last_sync", "Never")],
    ]
    meta_table = Table(meta_data, colWidths=[2.5 * inch, 3.5 * inch])
    meta_table.setStyle(_table_style())
    story.append(meta_table)
    story.append(Spacer(1, 20))

    story.append(Paragraph("Problem Solving Statistics", styles["heading"]))
    stats_data = [
        ["Difficulty", "Solved"],
        ["Easy", str(student.get("easy_solved", 0))],
        ["Medium", str(student.get("medium_solved", 0))],
        ["Hard", str(student.get("hard_solved", 0))],
        ["Total", str(student.get("total_solved", 0))],
    ]
    stats_table = Table(stats_data, colWidths=[2.5 * inch, 2 * inch])
    stats_table.setStyle(_table_style())
    story.append(stats_table)
    story.append(Spacer(1, 16))

    summary = (
        f"Global Ranking: {student.get('global_ranking', 'N/A')} | "
        f"Contest Rating: {student.get('contest_rating', 'N/A')}"
    )
    story.append(Paragraph(summary, styles["body"]))
    story.append(Spacer(1, 20))

    profile_url = student.get("profile_url", "")
    if profile_url:
        qr_buf = _generate_qr(profile_url)
        qr_img = Image(qr_buf, width=1.2 * inch, height=1.2 * inch)
        qr_img.hAlign = "CENTER"
        story.append(qr_img)
        story.append(Paragraph("Scan to verify LeetCode profile", styles["small"]))

    story.append(Spacer(1, 30))
    story.append(Paragraph(
        f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        styles["small"],
    ))

    doc.build(story, onFirstPage=NumberedCanvas.add_page_number, onLaterPages=NumberedCanvas.add_page_number)
    pdf_bytes = buffer.getvalue()
    buffer.close()

    if output_path:
        output_path.write_bytes(pdf_bytes)
        logger.info("Student scorecard saved: %s", output_path)

    return pdf_bytes


def generate_class_report(
    class_info: dict[str, Any],
    students: pd.DataFrame,
    output_path: Optional[Path] = None,
) -> bytes:
    """Generate multi-page class performance summary PDF (landscape).

    Args:
        class_info: Class metadata dict.
        students: DataFrame of class students.
        output_path: Optional save path.

    Returns:
        PDF content as bytes.
    """
    buffer = io.BytesIO()
    page_size = landscape(A4)
    doc = SimpleDocTemplate(
        buffer,
        pagesize=page_size,
        topMargin=0.6 * inch,
        bottomMargin=0.6 * inch,
    )
    styles = _get_styles()
    story = []

    story.append(Paragraph(COLLEGE_NAME, styles["title"]))
    story.append(Paragraph(
        f"Class Performance Summary — {class_info.get('class_name', '')}",
        styles["heading"],
    ))
    story.append(Spacer(1, 12))

    active = students[students["status"] == "Active"] if not students.empty else students
    total_students = len(active)
    avg_solved = round(active["total_solved"].mean(), 1) if not active.empty else 0
    max_solved = int(active["total_solved"].max()) if not active.empty else 0

    exec_data = [
        ["Metric", "Value"],
        ["Class ID", class_info.get("class_id", "")],
        ["Department", class_info.get("department", "")],
        ["Year / Section", f"{class_info.get('year', '')} / {class_info.get('section', '')}"],
        ["Active Students", str(total_students)],
        ["Avg Problems Solved", str(avg_solved)],
        ["Max Problems Solved", str(max_solved)],
        ["Report Date", datetime.now().strftime("%Y-%m-%d")],
    ]
    exec_table = Table(exec_data, colWidths=[3 * inch, 3 * inch])
    exec_table.setStyle(_table_style())
    story.append(Paragraph("Executive Summary", styles["heading"]))
    story.append(exec_table)
    story.append(Spacer(1, 20))

    story.append(Paragraph("Top 10 Performers", styles["heading"]))
    if not active.empty:
        top10 = active.nlargest(10, "total_solved")
        top_data = [["Rank", "Name", "Roll No.", "LeetCode", "Total Solved"]]
        for rank, (_, row) in enumerate(top10.iterrows(), 1):
            top_data.append([
                str(rank),
                str(row.get("student_name", "")),
                str(row.get("roll_number", "")),
                str(row.get("leetcode_username", "")),
                str(int(row.get("total_solved", 0))),
            ])
        top_table = Table(top_data, colWidths=[0.6 * inch, 2 * inch, 1.2 * inch, 1.5 * inch, 1 * inch])
        top_table.setStyle(_table_style())
        story.append(top_table)
    else:
        story.append(Paragraph("No active students.", styles["body"]))

    story.append(Spacer(1, 20))
    story.append(Paragraph("Difficulty Distribution (Class Total)", styles["heading"]))
    if not active.empty:
        diff_data = [
            ["Difficulty", "Total Solved"],
            ["Easy", str(int(active["easy_solved"].sum()))],
            ["Medium", str(int(active["medium_solved"].sum()))],
            ["Hard", str(int(active["hard_solved"].sum()))],
        ]
        diff_table = Table(diff_data, colWidths=[2 * inch, 2 * inch])
        diff_table.setStyle(_table_style())
        story.append(diff_table)

    story.append(PageBreak())
    story.append(Spacer(1, 40))
    story.append(Paragraph("Faculty Verification", styles["heading"]))
    story.append(Spacer(1, 60))
    sig_data = [
        ["Faculty Signature", "Date"],
        ["_" * 40, "_" * 20],
    ]
    sig_table = Table(sig_data, colWidths=[4 * inch, 2 * inch])
    sig_table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 11),
        ("ALIGN", (0, 0), (-1, -1), TA_LEFT),
        ("TOPPADDING", (0, 0), (-1, -1), 12),
    ]))
    story.append(sig_table)

    story.append(Spacer(1, 20))
    story.append(Paragraph(
        f"Generated by LeetTracker | {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        styles["small"],
    ))

    doc.build(story, onFirstPage=NumberedCanvas.add_page_number, onLaterPages=NumberedCanvas.add_page_number)
    pdf_bytes = buffer.getvalue()
    buffer.close()

    if output_path:
        output_path.write_bytes(pdf_bytes)
        logger.info("Class report saved: %s", output_path)

    return pdf_bytes
