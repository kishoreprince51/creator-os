"""PDF export utilities for CreatorOS AI using reportlab."""
from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, ListFlowable, ListItem

EXPORT_DIR = Path(os.getenv("EXPORT_DIR", "exports"))
EXPORT_DIR.mkdir(parents=True, exist_ok=True)


def generate_report_pdf(title: str, sections: List[Dict[str, Any]], filename: str | None = None) -> Path:
    if not filename:
        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        filename = f"report_{ts}.pdf"
    path = EXPORT_DIR / filename
    doc = SimpleDocTemplate(str(path), pagesize=letter)
    styles = getSampleStyleSheet()
    story = [Paragraph(title, styles["Title"]), Spacer(1, 12)]
    story.append(Paragraph(f"Generated: {datetime.now(timezone.utc).isoformat()}", styles["Normal"]))
    story.append(Spacer(1, 12))
    for sec in sections:
        heading = sec.get("heading", "")
        if heading:
            story.append(Paragraph(heading, styles["Heading2"]))
        for para in sec.get("paragraphs", []):
            story.append(Paragraph(str(para), styles["Normal"]))
            story.append(Spacer(1, 6))
        items = sec.get("items", [])
        if items:
            lf = ListFlowable([ListItem(Paragraph(str(i), styles["Normal"])) for i in items], bulletType="bullet")
            story.append(lf)
            story.append(Spacer(1, 6))
    doc.build(story)
    return path
