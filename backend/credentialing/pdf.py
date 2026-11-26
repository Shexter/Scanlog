"""Pure-Python PDF POCUS training logbook generator using ReportLab (ADR-0010)."""

from __future__ import annotations

import io
from datetime import UTC, datetime

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from accounts.models import User
from scans.models import Clip

from .services import compute_learner_progress


def render_learner_logbook_pdf(learner: User) -> bytes:
    """Render a structured POCUS credentialing summary & confirmed-clip logbook PDF."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=letter,
        leftMargin=0.65 * inch,
        rightMargin=0.65 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
        title=f"ScanLog POCUS Logbook - {learner.username}",
    )
    styles = getSampleStyleSheet()
    story = []

    full_name = f"{learner.first_name} {learner.last_name}".strip() or learner.username
    generated_ts = datetime.now(tz=UTC).strftime("%Y-%m-%d %H:%M UTC")

    story.append(
        Paragraph("<b>ScanLog — Point-of-Care Ultrasound Training Logbook</b>", styles["Title"])
    )
    story.append(
        Paragraph(
            f"<b>Learner:</b> {full_name} ({learner.username}) &nbsp;&nbsp;|&nbsp;&nbsp; "
            f"<b>Generated:</b> {generated_ts}",
            styles["Normal"],
        )
    )
    story.append(Spacer(1, 6))
    story.append(
        Paragraph(
            "<i>Portfolio project. Synthetic and public data only. Not for clinical use. "
            "Target counts shown below are illustrative program examples, not official medical "
            "board credentialing requirements.</i>",
            styles["Italic"],
        )
    )
    story.append(Spacer(1, 14))

    story.append(Paragraph("<b>1. Credentialing Progress by Scan Type</b>", styles["Heading2"]))
    progress = compute_learner_progress(learner)
    summary_rows = [
        ["Scan Type", "Passed (Confirmed)", "Pending", "Needs Work", "Example Target", "Progress"]
    ]
    for item in progress:
        summary_rows.append(
            [
                str(item["scan_type_name"]),
                str(item["confirmed_passing_count"]),
                str(item["pending_count"]),
                str(item["needs_work_count"]),
                str(item["required_reviewed_scans"]),
                f"{item['progress_pct']:.1f}%",
            ]
        )
    if len(summary_rows) == 1:
        summary_rows.append(["No active scan types configured", "-", "-", "-", "-", "-"])

    summary_table = Table(summary_rows, hAlign="LEFT")
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#131b24")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(summary_table)
    story.append(Spacer(1, 16))

    story.append(Paragraph("<b>2. Confirmed &amp; Reviewed Scan Entries</b>", styles["Heading2"]))
    confirmed_clips = (
        Clip.objects.filter(learner=learner, redaction_status=Clip.RedactionStatus.CONFIRMED)
        .select_related("scan_type", "review", "review__reviewer")
        .order_by("-created_at")[:100]
    )
    clip_rows = [["Date", "Scan Type", "Clip Filename", "Avg Score", "Verdict", "Reviewer"]]
    for clip in confirmed_clips:
        rev = getattr(clip, "review", None)
        score_str = str(rev.average_score) if rev is not None else "Pending"
        verdict_str = (
            ("Passing" if rev.is_passing else "Needs Work") if rev is not None else "Unscored"
        )
        rev_user = rev.reviewer.username if rev is not None else "-"
        clip_rows.append(
            [
                clip.created_at.strftime("%Y-%m-%d"),
                clip.scan_type.name,
                clip.original_filename[:32],
                score_str,
                verdict_str,
                rev_user,
            ]
        )
    if len(clip_rows) == 1:
        clip_rows.append(["-", "-", "No confirmed scans yet", "-", "-", "-"])

    clips_table = Table(clip_rows, hAlign="LEFT")
    clips_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#131b24")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(clips_table)

    doc.build(story)
    return buf.getvalue()
