"""Branded MeterGuard evidence pack, built in the PetroTrace design."""
from __future__ import annotations

from datetime import datetime
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from .modbus import DEFAULT_PROFILE

DARK = colors.HexColor("#0b1112")
INK = colors.HexColor("#eef3ef")
BODY = colors.HexColor("#283733")
PAPER = colors.HexColor("#fbf8f2")
PAPER_ALT = colors.HexColor("#f4efe5")
LINE = colors.HexColor("#ddd6c8")
MUTED = colors.HexColor("#5d6f68")
DIM = colors.HexColor("#91a49d")
AMBER = colors.HexColor("#ffb36b")
AMBER_INK = colors.HexColor("#a64d08")
RED = colors.HexColor("#a3231c")
GREEN = colors.HexColor("#2c6e49")

MARGIN = 15 * mm
WIDTH, HEIGHT = A4
HEADER_H = 24 * mm
FOOTER_Y = 13 * mm

NIGERIA_FACTS = [
    ("9.95 million barrels", "crude oil lost in 2024, per the NEITI 2024 Oil and Gas Audit published 15 December 2026."),
    ("5.76 million barrels", "of that loss (57.91%) came from measurement error, not theft. In 2023 the figure was 2.91 million barrels."),
    ("Up to $100,000", "penalty for upstream meter tampering under the NUPRC petroleum measurement regulations, with a daily charge while it continues."),
    ("Up to $2 million", "penalty for downstream and midstream meter tampering under the same rules."),
]


def draw_logo(c, x, y, size, color):
    c.saveState()
    c.translate(x, y)
    s = size / 34.0
    c.setStrokeColor(color)
    c.setLineWidth(1.4 * s)
    c.circle(17 * s, 17 * s, 14 * s, stroke=1, fill=0)
    path = c.beginPath()
    path.moveTo(4 * s, 20.5 * s)
    pts = [(8.2, 19.4), (9.8, 13.6), (13.7, 13.6), (18.0, 13.6), (18.8, 19.7),
           (22.8, 19.7), (25.7, 19.7), (27.5, 17.4), (30.0, 16.3)]
    for i in range(0, len(pts), 3):
        path.curveTo(pts[i][0] * s, pts[i][1] * s, pts[i + 1][0] * s, pts[i + 1][1] * s, pts[i + 2][0] * s, pts[i + 2][1] * s)
    c.setLineWidth(2.1 * s)
    c.setLineCap(1)
    c.setLineJoin(1)
    c.drawPath(path, stroke=1, fill=0)
    c.setFillColor(color)
    c.circle(17 * s, 17 * s, 2.3 * s, stroke=0, fill=1)
    c.restoreState()


def _p(text) -> str:
    return escape(str(text if text is not None else ""))


def _day(value) -> str:
    if not value:
        return "Not recorded"
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return str(value)
    return parsed.strftime("%d %b %Y, %H:%M UTC")


def _care(value) -> str:
    text = str(value or "")
    return " ".join(text[i : i + 4] for i in range(0, len(text), 4))


def _styles() -> dict[str, ParagraphStyle]:
    return {
        "eyebrow": ParagraphStyle("eyebrow", fontName="Courier-Bold", fontSize=7, leading=10, textColor=AMBER_INK),
        "title": ParagraphStyle("title", fontName="Helvetica-Bold", fontSize=23, leading=27, textColor=DARK, spaceAfter=4),
        "subtitle": ParagraphStyle("subtitle", fontName="Helvetica", fontSize=9.6, leading=14, textColor=MUTED, spaceAfter=8),
        "h2": ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=12, leading=15, textColor=DARK, spaceBefore=12, spaceAfter=6),
        "body": ParagraphStyle("body", fontName="Helvetica", fontSize=9.2, leading=13.8, textColor=BODY, spaceAfter=6),
        "note": ParagraphStyle("note", fontName="Helvetica", fontSize=8.0, leading=11.8, textColor=MUTED, spaceAfter=4),
        "cell": ParagraphStyle("cell", fontName="Helvetica", fontSize=8.2, leading=11, textColor=DARK),
        "cell_head": ParagraphStyle("cell_head", fontName="Courier-Bold", fontSize=6.8, leading=9, textColor=MUTED),
        "cell_right": ParagraphStyle("cell_right", fontName="Courier", fontSize=7.8, leading=10.5, textColor=DARK, alignment=2),
        "cell_right_head": ParagraphStyle("cell_right_head", fontName="Courier-Bold", fontSize=6.8, leading=9, textColor=MUTED, alignment=2),
        "mono": ParagraphStyle("mono", fontName="Courier", fontSize=7.2, leading=10, textColor=DARK, wordWrap="CJK"),
        "big": ParagraphStyle("big", fontName="Helvetica-Bold", fontSize=16.5, leading=19, textColor=DARK),
        "label": ParagraphStyle("label", fontName="Courier-Bold", fontSize=6.6, leading=8.8, textColor=MUTED),
        "step": ParagraphStyle("step", fontName="Helvetica", fontSize=8.8, leading=13.2, textColor=BODY, leftIndent=15, spaceAfter=3),
    }


class _Doc(BaseDocTemplate):
    def __init__(self, buffer, meter_id: str, generated: str, **kw):
        super().__init__(
            buffer,
            pagesize=A4,
            leftMargin=MARGIN,
            rightMargin=MARGIN,
            topMargin=HEADER_H + 9 * mm,
            bottomMargin=FOOTER_Y + 9 * mm,
            title=f"MeterGuard evidence pack - {meter_id}",
            author="PetroTrace MeterGuard",
            subject="Signed meter alert evidence pack",
            **kw,
        )
        self.meter_id = meter_id
        self.generated = generated
        frame = Frame(self.leftMargin, self.bottomMargin, self.width, self.height, id="body", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
        self.addPageTemplates([PageTemplate(id="page", frames=[frame], onPage=self._decorate)])

    def _decorate(self, c, doc):
        c.saveState()
        c.setFillColor(PAPER)
        c.rect(0, 0, WIDTH, HEIGHT, stroke=0, fill=1)
        c.setFillColor(DARK)
        c.rect(0, HEIGHT - HEADER_H, WIDTH, HEADER_H, stroke=0, fill=1)
        draw_logo(c, MARGIN, HEIGHT - 19.5 * mm, 11 * mm, AMBER)
        c.setFillColor(INK)
        c.setFont("Helvetica-Bold", 14)
        c.drawString(MARGIN + 14 * mm, HEIGHT - 14.2 * mm, "MeterGuard")
        c.setFillColor(DIM)
        c.setFont("Courier", 6.2)
        c.drawString(MARGIN + 14 * mm, HEIGHT - 18.2 * mm, "BY PETROTRACE  /  METERING WATCH")
        c.setFillColor(AMBER)
        c.setFont("Courier-Bold", 6.6)
        c.drawRightString(WIDTH - MARGIN, HEIGHT - 14.2 * mm, "EVIDENCE PACK")
        c.setFillColor(DIM)
        c.setFont("Courier", 6.2)
        c.drawRightString(WIDTH - MARGIN, HEIGHT - 18.2 * mm, f"METER {self.meter_id}")
        c.setStrokeColor(LINE)
        c.setLineWidth(0.55)
        c.line(MARGIN, FOOTER_Y, WIDTH - MARGIN, FOOTER_Y)
        c.setFillColor(MUTED)
        c.setFont("Courier", 6.0)
        c.drawString(MARGIN, 8.2 * mm, "PETROTRACE METERGUARD  /  READ-ONLY WIRE TAP")
        c.drawRightString(WIDTH - MARGIN, 8.2 * mm, f"GENERATED {self.generated.upper()}  /  PAGE {doc.page}")
        c.restoreState()


def _facts(st, rows) -> Table:
    cells = []
    for label, value in rows:
        cells.append([Paragraph(_p(label.upper()), st["label"]), Spacer(1, 2), Paragraph(_p(value), st["big"])])
    grid = []
    row = []
    for index, cell in enumerate(cells):
        row.append(cell)
        if len(row) == 3 or index == len(cells) - 1:
            while len(row) < 3:
                row.append("")
            grid.append(row)
            row = []
    table = Table(grid, colWidths=[(WIDTH - 2 * MARGIN) / 3] * 3)
    table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LINEABOVE", (0, 0), (-1, 0), 0.6, DARK),
                ("LINEBELOW", (0, -1), (-1, -1), 0.4, LINE),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return table


def _table(st, header, rows, widths, right_cols=None, mono_cols=None) -> Table:
    right_cols = right_cols or set()
    mono_cols = mono_cols or set()
    head = [Paragraph(_p(text), st["cell_right_head"] if i in right_cols else st["cell_head"]) for i, text in enumerate(header)]
    body = [head]
    for row in rows:
        line = []
        for i, value in enumerate(row):
            text = str(value if value is not None else "")
            if i in right_cols:
                line.append(Paragraph(_p(text), st["cell_right"]))
            elif i in mono_cols or len(text) > 46:
                line.append(Paragraph(_p(text), st["mono"]))
            else:
                line.append(Paragraph(_p(text), st["cell"]))
        body.append(line)
    table = Table(body, colWidths=widths, repeatRows=1)
    style = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEABOVE", (0, 0), (-1, 0), 0.7, DARK),
        ("LINEBELOW", (0, 0), (-1, -1), 0.35, LINE),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
    ]
    for r in range(2, len(body), 2):
        style.append(("BACKGROUND", (0, r), (-1, r), PAPER_ALT))
    table.setStyle(TableStyle(style))
    return table


def build_pdf(pack: dict) -> bytes:
    """Turn one sealed evidence pack into a readable PDF for people."""
    from io import BytesIO

    st = _styles()
    summary = pack.get("summary") or {}
    chain = pack.get("chain") or {}
    source = pack.get("source") or {}
    alerts = pack.get("alerts") or []
    readings = pack.get("readings") or []
    generated = _day(pack.get("generated_at"))
    meter_id = pack.get("meter_id") or "METER-01"
    trial = bool(pack.get("trial"))
    width = WIDTH - 2 * MARGIN

    buffer = BytesIO()
    doc = _Doc(buffer, meter_id=meter_id, generated=generated)
    story = [
        Paragraph("SIGNED EVIDENCE PACK  /  METERING WATCH", st["eyebrow"]),
        Spacer(1, 5),
        Paragraph("What the meter did, and what changed on the wire", st["title"]),
        Paragraph(
            f"Meter <b>{_p(meter_id)}</b>. Source: <b>{_p(source.get('label') or 'Saved capture file')}</b>. "
            f"Prepared {_p(generated)}. MeterGuard copies the traffic that already runs between the flow computer and the control room. "
            "It sends nothing to the meter and nothing to the internet."
            + (" This is a trial run on the public PetroTrace page. The pack is signed with the public trial key, so it shows how a signed pack works and is not a site evidence pack." if trial else ""),
            st["subtitle"],
        ),
    ]

    chain_ok = bool(chain.get("intact"))
    critical = int((summary.get("by_severity") or {}).get("CRITICAL", 0))
    high = int((summary.get("by_severity") or {}).get("HIGH", 0))
    medium = int((summary.get("by_severity") or {}).get("MEDIUM", 0))
    plain = (
        f"MeterGuard watched <b>{int(summary.get('polls', 0)):,} polls</b> and read <b>{int(summary.get('readings', 0)):,} meter readings</b> "
        f"between {_p(_day(summary.get('first_time')))} and {_p(_day(summary.get('last_time')))}. "
        f"It raised <b>{len(alerts):,} alert{'s' if len(alerts) != 1 else ''}</b>: {critical} critical, {high} high and {medium} medium. "
        f"The totalizer moved <b>{summary.get('totalizer', {}).get('delta_m3') if summary.get('totalizer', {}).get('delta_m3') is not None else 0} m3</b> in the window. "
    )
    if chain_ok:
        plain += f"The signed log is intact. All <b>{int(chain.get('rows', 0)):,} entries</b> match their fingerprints."
    else:
        plain += "The signed log has a break. Read the integrity section before you rely on this pack."
    story += [
        Paragraph("Summary in plain words", st["h2"]),
        Paragraph(plain, st["body"]),
        Spacer(1, 3),
        _facts(
            st,
            [
                ("Polls watched", f"{int(summary.get('polls', 0)):,}"),
                ("Meter readings", f"{int(summary.get('readings', 0)):,}"),
                ("Alerts raised", f"{len(alerts):,}"),
                ("Critical alerts", f"{critical:,}"),
                ("Totalizer moved", f"{summary.get('totalizer', {}).get('delta_m3') if summary.get('totalizer', {}).get('delta_m3') is not None else 0:,.2f} m3"),
                ("Log status", "Intact" if chain_ok else "Broken"),
            ],
        ),
        Spacer(1, 10),
        Paragraph("What MeterGuard watches", st["h2"]),
        Paragraph(
            "Each poll is a Modbus TCP request from the control room to the flow computer. MeterGuard copies that request and the answer, "
            "decodes the registers, and compares each value with the one before it. It also flags any write message that appears on the wire. "
            "The meter keeps answering the control room as before. No new software goes on the meter.",
            st["body"],
        ),
    ]

    field_rows = [
        [field.label, str(field.address) + (" to " + str(field.address + field.count - 1) if field.count > 1 else ""), field.unit or "-"]
        for field in DEFAULT_PROFILE
    ]
    story.append(_table(st, ["Field", "Register address", "Unit"], field_rows, [width - 84 * mm, 48 * mm, 36 * mm]))

    story.append(Paragraph("Alerts in time order", st["h2"]))
    if alerts:
        alert_rows = [
            [str(item.get("time", ""))[11:19], str(item.get("severity", "")), str(item.get("code", "")), str(item.get("message", ""))]
            for item in alerts
        ]
        story.append(_table(st, ["UTC time", "Level", "Rule", "What happened"], alert_rows, [17 * mm, 20 * mm, 44 * mm, width - 81 * mm], mono_cols={3}))
    else:
        story.append(Paragraph("No rule fired in this capture window. That means the meter values stayed inside the rules during the window. It does not prove the meter is correct; it proves no rule fired.", st["note"]))

    if readings:
        story.append(Paragraph("First and last reading", st["h2"]))
        first, last = readings[0], readings[-1]
        rows = [
            ["Flow rate (m3/h)", first.get("flow_rate"), last.get("flow_rate")],
            ["Totalizer (m3)", first.get("totalizer"), last.get("totalizer")],
            ["Meter factor", first.get("meter_factor"), last.get("meter_factor")],
            ["Pressure (kPa)", first.get("pressure"), last.get("pressure")],
            ["Temperature (degC)", first.get("temperature"), last.get("temperature")],
            ["Alarm word", first.get("alarm_word"), last.get("alarm_word")],
        ]
        story.append(_table(st, ["Measure", "First reading", "Last reading"], rows, [width - 96 * mm, 48 * mm, 48 * mm], right_cols={1, 2}))

    story.append(Paragraph("Why this matters in Nigeria", st["h2"]))
    story.append(
        Paragraph(
            "Nigeria already loses more crude to measurement error than to theft. The figures below come from public reports and rules, "
            "so a reader can check each one.",
            st["body"],
        )
    )
    facts_rows = [[value, meaning] for value, meaning in NIGERIA_FACTS]
    story.append(_table(st, ["Published figure", "What it says"], facts_rows, [38 * mm, width - 38 * mm]))
    story.append(
        Paragraph(
            "Sources: NEITI 2024 Oil and Gas Audit (published 15 Dec 2026); NUPRC Nigerian Upstream Petroleum Measurement Regulations 2023; "
            "NUPRC downstream measurement rules. MeterGuard keeps a signed record that a regulator, partner or auditor can check.",
            st["note"],
        )
    )

    story.append(Paragraph("Record integrity", st["h2"]))
    story.append(
        Paragraph(
            "Each log entry carries a fingerprint made from the entry and the fingerprint before it. A changed reading or alert breaks the chain. "
            "The pack signature covers every entry with this site's secret key.",
            st["note"],
        )
    )
    integrity_rows = [
        ["Chain", "Intact" if chain_ok else f"Broken at entry {chain.get('broken_at')}", "One hash links each entry to the one before"],
        ["Log entries", f"{int(chain.get('rows', 0)):,}", "Readings, alerts and session marks"],
        ["Chain head hash", _care(chain.get("head_hash")), "Fingerprint of the newest entry"],
        ["Capture file hash", _care(source.get("sha256")), "SHA-256 of the saved wire capture"],
        ["Pack signature", _care(pack.get("signature")), "HMAC-SHA256 with the trial key" if trial else "HMAC-SHA256 with the site key"],
        ["Sensor", str(source.get("sensor") or "MeterGuard passive tap"), "Read-only on the span port or tap"],
    ]
    story.append(_table(st, ["Item", "Value", "What it means"], integrity_rows, [32 * mm, width - 74 * mm, 42 * mm]))

    story.append(Paragraph("How to check this pack", st["h2"]))
    if trial:
        steps = [
            "This trial pack was signed with PetroTrace's public trial key. It shows how a signed pack works. A site install signs with its own private site key.",
            "Open petrotrace.vercel.app/meterguard-try and use the Verify a pack section to upload this pack's JSON file.",
            "Read PASS or FAIL. PASS means the signature holds and every log entry matches its fingerprint. FAIL means the file or a log entry changed after the capture.",
        ]
    else:
        steps = [
            "Keep the pack file and the site key safe. The key is set once when MeterGuard is installed.",
            "Run: python -m meterguard verify <pack.json> --key-file site.key",
            "Read the line that says PASS or FAIL. PASS means the signature holds and every log entry matches its fingerprint. FAIL means the file or a log entry changed after the capture.",
        ]
    for index, line in enumerate(steps, start=1):
        story.append(Paragraph(f"<b>{index}.</b>&nbsp;&nbsp;{_p(line)}", st["step"]))
    story += [
        Spacer(1, 8),
        Paragraph(
            "The dashboard copy and the JSON pack are built from the same facts as this PDF. The PDF is for people. The JSON is for machine checks and for the dashboard.",
            st["note"],
        ),
    ]
    doc.build(story)
    return buffer.getvalue()
