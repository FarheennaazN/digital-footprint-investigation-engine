import io
from typing import Any, Dict
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def _p(text: Any, style: ParagraphStyle) -> Paragraph:
    return Paragraph(escape(str(text or "")), style)


def generate_investigation_pdf(detail: Dict[str, Any]) -> io.BytesIO:
    """Generate a structured PDF report for a stored investigation."""
    inv = detail["investigation"]
    entities = detail.get("entities", [])
    relationships = detail.get("relationships", [])
    claims = detail.get("claims", [])
    evidence = detail.get("evidence", [])
    ai_assessment = inv.get("ai_assessment") or {}
    verified_facts = inv.get("verified_facts") or []

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=0.65 * inch,
        leftMargin=0.65 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
        title=f"DFIE Report - {inv['title']}",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "DFIETitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.HexColor("#1e1b4b"),
        spaceAfter=6,
    )
    subtitle_style = ParagraphStyle(
        "DFIESub",
        parent=styles["Normal"],
        fontSize=10,
        textColor=colors.HexColor("#475569"),
        spaceAfter=12,
    )
    h2_style = ParagraphStyle(
        "DFIEH2",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=colors.HexColor("#4c1d95"),
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "DFIEBody",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor("#0f172a"),
    )
    disclaimer_style = ParagraphStyle(
        "DFIEDisclaimer",
        parent=styles["Normal"],
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor("#312e81"),
    )

    story = []
    story.append(_p("Digital Footprint Investigation Engine", title_style))
    story.append(_p(f"Investigation Report #{inv['id']} — Generated from Publicly Accessible Sources", subtitle_style))

    # Ethics & Epistemic Disclaimer Box
    disclaimer_text = (
        "EPISTEMIC & ETHICS NOTICE: This report distinguishes Verified Facts (observed public metadata & records), "
        "Allegations (unverified claims extracted from public text), and AI-Generated Assessments (automated NLP/timing "
        "risk indicators). Risk scores are investigative leads only and NEVER constitute proof of misinformation or malice."
    )
    disc_table = Table([[_p(disclaimer_text, disclaimer_style)]], colWidths=[7.2 * inch])
    disc_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#eef2ff")),
                ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#6366f1")),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(disc_table)
    story.append(Spacer(1, 10))

    # Case Summary Table
    story.append(_p("1. Case Overview", h2_style))
    overview_rows = [
        ["Investigation Title", _p(inv["title"], body_style)],
        ["Target Public URL", _p(inv.get("target_url") or "N/A", body_style)],
        ["Source Type / Status", _p(f"{inv['source_type'].title()} / {inv['status']}", body_style)],
        ["Created Timestamp (UTC)", _p(inv["created_at"], body_style)],
        ["AI Risk Indicator", _p(f"{inv['risk_score']}/100 ({inv['risk_level']} Indicator — Requires Verification)", body_style)],
        ["Executive Summary", _p(inv["summary"], body_style)],
    ]
    ov_table = Table(overview_rows, colWidths=[1.8 * inch, 5.4 * inch])
    ov_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f1f5f9")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(ov_table)

    # Verified Facts
    story.append(_p("2. Verified Facts (Directly Observed Public Metadata)", h2_style))
    if verified_facts:
        for fact in verified_facts:
            story.append(_p(f"• {fact}", body_style))
    else:
        story.append(_p("• No separate verified metadata notes recorded.", body_style))

    # Extracted Claims (Allegations)
    story.append(_p("3. Extracted Claims (Unverified Allegations)", h2_style))
    if claims:
        claim_data = [["Claim Statement", "Keywords", "Status"]]
        for c in claims:
            claim_data.append(
                [
                    _p(c["claim_text"], body_style),
                    _p(c.get("keywords", ""), body_style),
                    _p(c.get("epistemic_status", "Allegation"), body_style),
                ]
            )
        cl_table = Table(claim_data, colWidths=[3.6 * inch, 1.8 * inch, 1.8 * inch])
        cl_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(cl_table)
    else:
        story.append(_p("No extracted claims recorded for this investigation.", body_style))

    # AI-Generated Risk Signals
    story.append(_p("4. AI-Generated Assessment & Explainable Signals", h2_style))
    signals = ai_assessment.get("signals", [])
    if signals:
        sig_data = [["Signal Factor", "Score", "Explanation"]]
        for s in signals:
            sig_data.append(
                [
                    _p(s.get("factor", ""), body_style),
                    _p(f"{s.get('score', 0)}/100", body_style),
                    _p(s.get("detail", ""), body_style),
                ]
            )
        sig_table = Table(sig_data, colWidths=[2.1 * inch, 0.9 * inch, 4.2 * inch])
        sig_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#312e81")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(sig_table)
    else:
        story.append(_p("No automated NLP signal breakdown stored.", body_style))

    # Mapped Entities & Relationships
    story.append(_p("5. Mapped Entities & Relationships", h2_style))
    if entities:
        ent_summary = ", ".join(f"{e['name']} [{e['entity_type']}]" for e in entities[:15])
        story.append(_p(f"Mapped Nodes ({len(entities)}): {ent_summary}", body_style))
        story.append(Spacer(1, 5))
    if relationships:
        rel_data = [["Source", "Relationship", "Target", "Context"]]
        for r in relationships[:20]:
            rel_data.append(
                [
                    _p(r["source_name"], body_style),
                    _p(r["relationship_type"], body_style),
                    _p(r["target_name"], body_style),
                    _p(r.get("description") or "", body_style),
                ]
            )
        rel_table = Table(rel_data, colWidths=[1.8 * inch, 1.4 * inch, 1.8 * inch, 2.2 * inch])
        rel_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(rel_table)

    # Evidence Ledger
    story.append(_p("6. Supporting & Contradicting Evidence", h2_style))
    if evidence:
        ev_data = [["Source & Date", "Stance / Category", "Excerpt & Notes"]]
        for ev in evidence:
            src_info = f"{ev['source_title']}\n{ev['source_url']}\nDate: {ev.get('published_at') or 'N/A'}"
            cat_info = f"{ev['stance']}\n({ev['epistemic_category']})"
            body_info = f"{ev['excerpt']}\nNote: {ev.get('notes') or '—'}"
            ev_data.append([_p(src_info, body_style), _p(cat_info, body_style), _p(body_info, body_style)])
        ev_table = Table(ev_data, colWidths=[2.3 * inch, 1.3 * inch, 3.6 * inch])
        ev_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4c1d95")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(ev_table)
    else:
        story.append(_p("No evidence items recorded yet.", body_style))

    doc.build(story)
    buffer.seek(0)
    return buffer
