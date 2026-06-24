import json
from datetime import datetime
from io import BytesIO

from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas


def build_report_pdf(*,
                     report_id: str,
                     created_at: datetime,
                     language: str,
                     source_url: str | None,
                     score: dict,
                     findings: list[dict]) -> bytes:
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    width, height = letter

    x = 0.75 * inch
    y = height - 0.9 * inch

    c.setFont("Helvetica-Bold", 16)
    c.drawString(x, y, "VibeScan Security Report")
    y -= 0.3 * inch

    c.setFont("Helvetica", 10)
    c.drawString(x, y, f"Report ID: {report_id}")
    y -= 0.18 * inch
    c.drawString(x, y, f"Created: {created_at.isoformat()}Z")
    y -= 0.18 * inch
    c.drawString(x, y, f"Language: {language}")
    y -= 0.18 * inch
    if source_url:
        c.drawString(x, y, f"Source: {source_url[:120]}")
        y -= 0.18 * inch

    y -= 0.15 * inch
    c.setFont("Helvetica-Bold", 12)
    c.drawString(x, y, f"Security Score: {score.get('score', 0)} / 100")
    y -= 0.22 * inch
    c.setFont("Helvetica", 10)
    c.drawString(x, y, f"Grade: {score.get('grade', '')}  —  {score.get('label', '')}")
    y -= 0.3 * inch

    c.setFont("Helvetica-Bold", 12)
    c.drawString(x, y, "Findings")
    y -= 0.25 * inch

    c.setFont("Helvetica", 9)
    for i, f in enumerate(findings[:200], start=1):
        if y < 1.2 * inch:
            c.showPage()
            y = height - 0.9 * inch
            c.setFont("Helvetica", 9)

        sev = f.get("severity_label") or f.get("severity")
        rule = f.get("rule_id", "")
        line = f.get("line_start", 0)
        msg = f.get("message", "")
        plain = f.get("plain_english", "")

        c.setFont("Helvetica-Bold", 9)
        c.drawString(x, y, f"{i}. [{sev}] {rule} (line {line})")
        y -= 0.14 * inch
        c.setFont("Helvetica", 9)
        for text in (msg, plain):
            if not text:
                continue
            wrapped = _wrap(text, 105)
            for w in wrapped:
                if y < 1.2 * inch:
                    c.showPage()
                    y = height - 0.9 * inch
                    c.setFont("Helvetica", 9)
                c.drawString(x, y, w)
                y -= 0.13 * inch
        y -= 0.12 * inch

    c.showPage()
    c.save()
    return buf.getvalue()


def _wrap(text: str, width: int) -> list[str]:
    # very small/simple wrapper to avoid extra deps
    words = (text or "").replace("\n", " ").split(" ")
    lines: list[str] = []
    cur: list[str] = []
    cur_len = 0
    for w in words:
        if not w:
            continue
        if cur_len + len(w) + (1 if cur else 0) > width:
            lines.append(" ".join(cur))
            cur = [w]
            cur_len = len(w)
        else:
            cur.append(w)
            cur_len += len(w) + (1 if len(cur) > 1 else 0)
    if cur:
        lines.append(" ".join(cur))
    return lines
