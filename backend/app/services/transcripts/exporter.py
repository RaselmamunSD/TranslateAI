"""Export meeting transcripts as TXT, Markdown, PDF, and DOCX."""

from __future__ import annotations

import io
import json

from app.models import MeetingSession, TranscriptEntry


def _final_translation(entry: TranscriptEntry) -> str:
    return entry.corrected_text or entry.translated_text


def export_txt(meeting: MeetingSession, entries: list[TranscriptEntry]) -> bytes:
    lines = [
        "LinguaBridge AI — Meeting Transcript",
        f"Title: {meeting.title}",
        f"Platform: {meeting.platform}",
        f"Started: {meeting.started_at.isoformat()}",
        f"Duration: {meeting.duration_seconds}s",
        "=" * 60,
        "",
    ]
    if meeting.summary_text:
        lines.extend(["SUMMARY", meeting.summary_text, "", "-" * 60, ""])
    for e in entries:
        ts = e.created_at.strftime("%H:%M:%S")
        speaker = "You (BN→EN)" if e.speaker == "user" else "Client (EN→BN)"
        lines.append(f"[{ts}] {speaker}")
        lines.append(f"  Original:   {e.source_text}")
        lines.append(f"  Translated: {_final_translation(e)}")
        lines.append("")
    return "\n".join(lines).encode("utf-8")


def export_markdown(meeting: MeetingSession, entries: list[TranscriptEntry]) -> bytes:
    lines = [
        f"# {meeting.title}",
        "",
        f"- **Platform:** {meeting.platform}",
        f"- **Mode:** {meeting.mode}",
        f"- **Started:** {meeting.started_at.isoformat()}",
        f"- **Duration:** {meeting.duration_seconds}s",
        "",
    ]
    if meeting.summary_text:
        lines.extend(["## Summary", "", meeting.summary_text, ""])
    if meeting.action_items_json:
        try:
            items = json.loads(meeting.action_items_json)
            if items:
                lines.extend(["## Action Items", ""])
                lines.extend([f"- [ ] {item}" for item in items])
                lines.append("")
        except json.JSONDecodeError:
            pass
    lines.extend(["## Bilingual Transcript", ""])
    for e in entries:
        ts = e.created_at.strftime("%H:%M:%S")
        role = "You (BN → EN)" if e.speaker == "user" else "Client (EN → BN)"
        lines.append(f"### `{ts}` — {role}")
        lines.append(f"> **Original:** {e.source_text}")
        lines.append("")
        lines.append(f"**Translated:** {_final_translation(e)}")
        lines.append("")
    return "\n".join(lines).encode("utf-8")


def export_pdf(meeting: MeetingSession, entries: list[TranscriptEntry]) -> bytes:
    """Generate a clean downloadable PDF transcript using ReportLab."""
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import inch
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=letter,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
        title=f"LinguaBridge AI — {meeting.title}",
    )
    styles = getSampleStyleSheet()
    meta_style = ParagraphStyle("Meta", parent=styles["Normal"], fontSize=9, textColor="#4b5563")
    entry_header = ParagraphStyle(
        "EntryHeader", parent=styles["Heading4"], spaceBefore=8, spaceAfter=2
    )
    body_style = ParagraphStyle("Body", parent=styles["Normal"], fontSize=10, leading=14)

    def _esc(text: str) -> str:
        return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    story = [
        Paragraph(_esc(f"LinguaBridge AI — {meeting.title}"), styles["Title"]),
        Paragraph(
            _esc(
                f"Platform: {meeting.platform} | Mode: {meeting.mode} | "
                f"Started: {meeting.started_at.strftime('%Y-%m-%d %H:%M UTC')} | "
                f"Duration: {meeting.duration_seconds}s"
            ),
            meta_style,
        ),
        Spacer(1, 14),
    ]
    if meeting.summary_text:
        story.append(Paragraph("Summary", styles["Heading2"]))
        story.append(Paragraph(_esc(meeting.summary_text), body_style))
        story.append(Spacer(1, 12))

    story.append(Paragraph("Bilingual Transcript", styles["Heading2"]))
    for e in entries:
        ts = e.created_at.strftime("%H:%M:%S")
        role = "You (BN → EN)" if e.speaker == "user" else "Client (EN → BN)"
        story.append(Paragraph(_esc(f"[{ts}] {role}"), entry_header))
        story.append(Paragraph(_esc(f"Original: {e.source_text}"), meta_style))
        story.append(Paragraph(_esc(f"Translated: {_final_translation(e)}"), body_style))
        story.append(Spacer(1, 6))

    doc.build(story)
    return buf.getvalue()


def export_docx(meeting: MeetingSession, entries: list[TranscriptEntry]) -> bytes:
    """Generate a clean downloadable Word (.docx) transcript using python-docx."""
    from docx import Document

    doc = Document()
    doc.add_heading(f"LinguaBridge AI — {meeting.title}", level=1)
    doc.add_paragraph(
        f"Platform: {meeting.platform} | Mode: {meeting.mode} | "
        f"Started: {meeting.started_at.strftime('%Y-%m-%d %H:%M UTC')} | "
        f"Duration: {meeting.duration_seconds}s"
    )
    if meeting.summary_text:
        doc.add_heading("Summary", level=2)
        doc.add_paragraph(meeting.summary_text)

    doc.add_heading("Bilingual Transcript", level=2)
    for e in entries:
        ts = e.created_at.strftime("%H:%M:%S")
        role = "You (BN → EN)" if e.speaker == "user" else "Client (EN → BN)"
        p = doc.add_paragraph()
        run = p.add_run(f"[{ts}] {role}")
        run.bold = True
        doc.add_paragraph(f"Original: {e.source_text}")
        doc.add_paragraph(f"Translated: {_final_translation(e)}")

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def export_meeting(
    meeting: MeetingSession,
    entries: list[TranscriptEntry],
    fmt: str,
) -> tuple[bytes, str, str]:
    """Return (content_bytes, media_type, file_extension)."""
    fmt_low = fmt.lower().strip()
    if fmt_low == "txt":
        return export_txt(meeting, entries), "text/plain; charset=utf-8", "txt"
    if fmt_low in ("md", "markdown"):
        return export_markdown(meeting, entries), "text/markdown; charset=utf-8", "md"
    if fmt_low == "pdf":
        return export_pdf(meeting, entries), "application/pdf", "pdf"
    if fmt_low == "docx":
        return (
            export_docx(meeting, entries),
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "docx",
        )
    raise ValueError(f"Unsupported export format: {fmt}")
