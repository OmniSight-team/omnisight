"""A report as a PDF (OMNI-1403, D-75), made on the server from the data the Report page reads.

ReportLab (pinned in `pyproject.toml`) lays out: the headline, the opening line, the timeline with times and the
footage each line cites, the evidence thumbnails with their citation ids, the alert's details, the model with its
revision and when it was generated, "not cited" on a sentence the grounding check flagged, and "edited by" /
"finalised by" when so. An edited report prints the edited text and says the model's original is kept. Nothing is
stored: the PDF is made again on each download.
"""

from __future__ import annotations

import io
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape
from zoneinfo import ZoneInfo

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.models import Alert

PAGE_W, PAGE_H = A4
MARGIN = 16 * mm
FLAG = "#b45309"  # the "not cited" mark, amber as on the page
MUTED = colors.HexColor("#555555")
THUMBS_PER_ROW = 4

_base = getSampleStyleSheet()
STYLES = {
    "title": ParagraphStyle("title", parent=_base["Title"], alignment=TA_LEFT, fontSize=17, spaceAfter=2),
    "sub": ParagraphStyle("sub", parent=_base["Normal"], textColor=MUTED, fontSize=9),
    "label": ParagraphStyle("label", parent=_base["Normal"], textColor=MUTED, fontSize=8.5, spaceBefore=6),
    "headline": ParagraphStyle("headline", parent=_base["Heading2"], fontSize=14, leading=18, spaceAfter=4),
    "h2": ParagraphStyle("h2", parent=_base["Heading3"], fontSize=12, spaceBefore=10, spaceAfter=4),
    "body": ParagraphStyle("body", parent=_base["Normal"], fontSize=9.5, leading=13),
    "small": ParagraphStyle("small", parent=_base["Normal"], fontSize=8, leading=10, textColor=MUTED),
    "cell": ParagraphStyle("cell", parent=_base["Normal"], fontSize=9, leading=12),
}


def moment(seconds: float, on_video: bool, tz: ZoneInfo) -> str:
    """A moment of the footage, as the page writes it: a video's m:ss.s, a camera frame's wall-clock time."""
    if on_video:
        tenths = round(seconds * 10)
        return f"{tenths // 600}:{(tenths % 600) / 10:04.1f}"
    return datetime.fromtimestamp(seconds, tz).strftime("%H:%M:%S")


def when(value: datetime | None, tz: ZoneInfo) -> str:
    return value.astimezone(tz).strftime("%d %b %Y, %H:%M") if value else "-"


def sentences_markup(sentences: list) -> str:
    """Checked sentences as Paragraph markup, a flagged one marked "not cited" and set in italics."""
    parts = []
    for s in sentences:
        text = escape(s.text)
        parts.append(text if s.grounded else f'<font color="{FLAG}"><b>[not cited]</b></font> <i>{text}</i>')
    return " ".join(parts)


def _thumb(path: str | None, root: str, width: float):
    """The evidence thumbnail at `width`, keeping its shape; None when the file is gone."""
    if not path or not Path(path).is_relative_to(root) or not Path(path).is_file():
        return None
    image = Image(path)
    image.drawHeight = width * image.imageHeight / image.imageWidth
    image.drawWidth = width
    return image


def build(report, alert: Alert | None, thumbs: dict[str, str | None], thumbs_root: str, tz: ZoneInfo) -> bytes:
    """The PDF of `report` (a `ReportOut`); `thumbs` maps each citation id to its thumbnail's path. `alert` is None
    on a report of a manual incident (OMNI-1405)."""
    g = report.generation or {}
    ev = g.get("evidence") or {}
    on_video = ev["footage"].startswith("video:") if ev.get("footage") else report.video_id is not None
    edited = report.edited
    headline = edited.headline if edited else _checked(g.get("headline"))
    opening = edited.opening if edited else _checked(g.get("opening"))
    timeline = edited.timeline if edited else report.timeline
    where = {c.id: c.video or c.camera or (f"Video {c.video_id}" if c.video_id else f"Camera {c.camera_id}")
             for c in report.citations}
    footage = report.video_name or report.camera_name or "-"

    out = io.BytesIO()
    doc = SimpleDocTemplate(out, pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN, topMargin=MARGIN,
                            bottomMargin=MARGIN, title=f"Incident report #{report.id}", author="OmniSight")
    width = PAGE_W - 2 * MARGIN
    story = [
        Paragraph(f"Incident report #{report.id}", STYLES["title"]),
        Paragraph(escape(" · ".join(x for x in (
            report.event_type, report.site_name and f"site {report.site_name}", footage,
            f"alert #{report.alert_id}" if report.alert_id is not None else None) if x)), STYLES["sub"]),
    ]

    status = []
    if report.finalised_at:
        status.append(f"Finalised by {report.finalised_by_email or 'a former user'} on {when(report.finalised_at, tz)}")
    if edited:
        status.append(f"Edited by {report.edited_by_email or 'a former user'} on {when(report.edited_at, tz)}: the "
                      "edited text is printed; the model's original is kept in the system")
    if report.model == "fake" or g.get("backend") == "fake":
        status.append("Not written by a vision-language model: the test backend describes no frame")
    for line in status:
        story.append(Paragraph(escape(line), STYLES["sub"]))

    if headline:
        story += [Paragraph("Headline", STYLES["label"]), Paragraph(sentences_markup(headline), STYLES["headline"])]
    story.append(Paragraph("What happened", STYLES["h2"]))
    if opening:
        story.append(Paragraph(sentences_markup(opening), STYLES["body"]))
    elif report.narrative:
        story.append(Paragraph(escape(report.narrative.split("\n")[0]), STYLES["body"]))

    rows = [[Paragraph("<b>Time</b>", STYLES["cell"]), Paragraph("<b>Footage</b>", STYLES["cell"]),
             Paragraph("<b>What the frames show</b>", STYLES["cell"])]]
    for item in timeline:
        if not item.text:
            continue  # a line the editor removed
        cams = list(dict.fromkeys(where[i] for i in item.citation_ids if i in where))
        text = sentences_markup(item.sentences) if item.sentences else escape(item.text)
        rows.append([Paragraph(moment(item.t, on_video, tz), STYLES["cell"]),
                     Paragraph(escape(", ".join(cams) or "-"), STYLES["cell"]), Paragraph(text, STYLES["cell"])])
    table = Table(rows, colWidths=[17 * mm, 48 * mm, width - 65 * mm], repeatRows=1)
    table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 0), (-1, 0), 0.6, colors.black),
        ("LINEBELOW", (0, 1), (-1, -1), 0.25, colors.HexColor("#cccccc")),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story += [Spacer(1, 6), table]

    story.append(Paragraph(f"Evidence ({len(report.citations)} frames, in time order)", STYLES["h2"]))
    cell_w = width / THUMBS_PER_ROW
    cells = []
    for c in report.citations:
        picture = _thumb(thumbs.get(c.id), thumbs_root, cell_w - 4 * mm)
        caption = Paragraph(f"<b>{escape(c.id)}</b><br/>{escape(where[c.id])} · "
                            f"{moment(c.timestamp_s, c.video_id is not None, tz)}", STYLES["small"])
        cells.append([picture or Paragraph("Footage not available", STYLES["small"]), caption])
    grid = [cells[i:i + THUMBS_PER_ROW] for i in range(0, len(cells), THUMBS_PER_ROW)]
    if grid:
        grid[-1] += [""] * (THUMBS_PER_ROW - len(grid[-1]))
        evidence = Table(grid, colWidths=[cell_w] * THUMBS_PER_ROW)
        evidence.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                                      ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
        story.append(evidence)

    if alert is not None:
        story.append(Paragraph("The alert", STYLES["h2"]))
        details = [
            ("Event", alert.event_type), ("Severity", str(alert.severity)), ("Source", str(alert.source)),
            ("Confidence", f"{alert.confidence:.2f}" if alert.confidence is not None else "-"),
            ("Raised", when(alert.raised_at, tz)), ("Status", str(alert.status)),
            ("Footage", footage),
        ]
    else:
        incident = report.incident or {}
        at = (moment(incident["at_s"], True, tz) if incident.get("at_s") is not None
              else when(datetime.fromisoformat(incident["at"]), tz) if incident.get("at") else "-")
        story.append(Paragraph("The incident", STYLES["h2"]))
        details = [
            ("Reported", f"by {report.generated_by_email or 'a former user'}, by hand (no alert)"),
            ("Description", incident.get("description") or "-"),
            ("Site", incident.get("site_name") or "-"),
            ("Seen from", f"camera {incident.get('position')} · {incident.get('footage_name') or footage}"),
            ("At", at),
        ]
    if ev.get("R_s") is not None and ev.get("alert_timestamp_s") is not None and not ev.get("site"):
        t, r = ev["alert_timestamp_s"], ev["R_s"]
        start = max(0.0, t - r) if on_video else t - r
        window = (f"{moment(start, on_video, tz)} to {moment(t + r, on_video, tz)}, "
                  f"{r:g} s either side of the alert at {moment(t, on_video, tz)}")
        details.append(("Window", window))
    story.append(_pairs(details, width))

    site = ev.get("site")
    if isinstance(site, dict):
        story.append(Paragraph(escape(f"The cameras of site {site.get('name')}"), STYLES["h2"]))
        story.append(_pairs([
            (f"camera {m['position']}", (f"{m['name']} · overlap {m['overlap']:g} · offset {m['offset_s']:g} s · "
                                        f"{m['kept']} frame(s) cited"))
            for m in site.get("members") or []
        ], width))

    story.append(Paragraph("How it was made", STYLES["h2"]))
    grounding = g.get("grounding") or {}
    made = [
        ("Model", f"{report.model or '-'}" + (f" (revision {g['revision'][:8]})" if g.get("revision") else "")),
        ("GPU", g.get("gpu") or "-"),
        ("Generated", (f"{when(report.finished_at, tz)}"
                       + (f", model call {g['model_seconds']} s" if g.get("model_seconds") is not None else ""))),
        ("Asked for by", report.generated_by_email or "-"),
        ("Grounding (model text)", f"{grounding.get('sentences', '-')} sentences, {grounding.get('flagged', '-')} not cited"),
        ("Evidence searched for", ev.get("q_text") or "-"),
    ]
    story.append(_pairs(made, width))
    story.append(Spacer(1, 8))
    story.append(Paragraph("Every sentence cites the evidence frames it describes, in brackets; a sentence marked "
                           "[not cited] cites none of them and is not to be read as fact.", STYLES["small"]))

    doc.build(story, onFirstPage=_footer(report.id, tz), onLaterPages=_footer(report.id, tz))
    return out.getvalue()


def _checked(raw) -> list:
    """Stored checked sentences (dicts) as objects with `.text` and `.grounded`, as an edit's are."""
    from app.reports import (
        CheckedSentence,  # the API's own model; imported here to avoid a cycle
    )

    return [CheckedSentence.model_validate(s) for s in raw or []]


def _pairs(rows: list[tuple[str, str]], width: float) -> Table:
    table = Table([[Paragraph(escape(k), STYLES["small"]), Paragraph(escape(v), STYLES["cell"])] for k, v in rows],
                  colWidths=[38 * mm, width - 38 * mm])
    table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 1),
                               ("BOTTOMPADDING", (0, 0), (-1, -1), 1)]))
    return table


def _footer(report_id: int, tz: ZoneInfo):
    printed = datetime.now(tz).strftime("%d %b %Y, %H:%M")

    def draw(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(MUTED)
        canvas.drawString(MARGIN, 9 * mm, f"OmniSight · incident report #{report_id} · downloaded {printed}")
        canvas.drawRightString(PAGE_W - MARGIN, 9 * mm, f"page {doc.page}")
        canvas.restoreState()

    return draw
