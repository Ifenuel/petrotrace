"""Build the branded PetroTrace operator gap PDF report from dashboard data."""
from __future__ import annotations
import json
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.platypus import (
    BaseDocTemplate, Frame, LongTable, NextPageTemplate, PageBreak,
    PageTemplate, Paragraph, Spacer, Table, TableStyle,
)
from reportlab.platypus.flowables import Flowable

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA = ROOT / "dashboard" / "data.json"
DEFAULT_OUT = ROOT / "dashboard" / "petrotrace-operator-gap-2025.pdf"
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
MARGIN = 42
WIDTH, HEIGHT = A4
USABLE = WIDTH - MARGIN * 2


def draw_logo(c, x, y, size, color):
    c.saveState()
    c.translate(x, y)
    s = size / 34.0
    def p(sx, sy):
        return sx * s, sy * s
    c.setStrokeColor(color)
    c.setLineWidth(1.4 * s)
    c.circle(17 * s, 17 * s, 14 * s, stroke=1, fill=0)
    path = c.beginPath()
    px, py = p(4, 20.5)
    path.moveTo(px, py)
    pts = [(8.2, 19.4), (9.8, 13.6), (13.7, 13.6), (18.0, 13.6), (18.8, 19.7),
           (22.8, 19.7), (25.7, 19.7), (27.5, 17.4), (30.0, 16.3)]
    for i in range(0, len(pts), 3):
        a = p(pts[i][0], pts[i][1])
        b = p(pts[i + 1][0], pts[i + 1][1])
        d = p(pts[i + 2][0], pts[i + 2][1])
        path.curveTo(a[0], a[1], b[0], b[1], d[0], d[1])
    c.setLineWidth(2.1 * s)
    c.setLineCap(1)
    c.setLineJoin(1)
    c.drawPath(path, stroke=1, fill=0)
    c.setFillColor(color)
    c.circle(17 * s, 17 * s, 2.3 * s, stroke=0, fill=1)
    c.restoreState()


def fmt(value, digits=2, dash="-"):
    if value is None:
        return dash
    try:
        return f"{float(value):,.{digits}f}"
    except (TypeError, ValueError):
        return dash


def fmt_scale(value, divisor, digits=2, dash="-"):
    if value is None:
        return dash
    try:
        return f"{float(value) / divisor:,.{digits}f}"
    except (TypeError, ValueError):
        return dash


def cover_page(c, doc):
    c.saveState()
    c.setFillColor(DARK)
    c.rect(0, 0, WIDTH, HEIGHT, stroke=0, fill=1)
    draw_logo(c, MARGIN, HEIGHT - 76, 31, AMBER)
    c.setFillColor(INK)
    c.setFont("Helvetica-Bold", 16)
    c.drawString(MARGIN + 42, HEIGHT - 57, "PetroTrace")
    c.setFillColor(DIM)
    c.setFont("Courier", 6.8)
    c.drawString(MARGIN + 42, HEIGHT - 69, "NIGERIA UPSTREAM FLARE GAP")
    c.setFillColor(AMBER)
    c.setFont("Courier", 6.8)
    label = "OPERATOR REPORT / 2025 DATA"
    c.drawString(WIDTH - MARGIN - stringWidth(label, "Courier", 6.8), HEIGHT - 61, label)
    c.setStrokeColor(AMBER)
    c.setLineWidth(1.3)
    c.line(MARGIN, HEIGHT - 112, MARGIN + 62, HEIGHT - 112)
    title_style = ParagraphStyle("cover-title", fontName="Times-Roman", fontSize=47, leading=48.5, textColor=INK)
    title = Paragraph("Who flares Nigeria's gas, and <i><font color='#ffb36b'>where the gap sits.</font></i>", title_style)
    tw, th = title.wrap(USABLE - 12, 250)
    title.drawOn(c, MARGIN, HEIGHT - 150 - th)
    lede_style = ParagraphStyle("cover-lede", fontName="Helvetica", fontSize=10.7, leading=16.2, textColor=colors.HexColor("#b5c4be"))
    lede = Paragraph(
        "In 2025, 67 upstream operators reported gas production. Together they flared "
        "<b><font color='#eef3ef'>216.26 Bscf</font></b>, or <b><font color='#eef3ef'>7.93%</font></b> "
        "of all gas produced. I matched each operator's flaring to its oil and condensate production, "
        "so the gap is visible company by company.", lede_style)
    lw, lh = lede.wrap(USABLE * 0.69, 120)
    lede.drawOn(c, MARGIN, HEIGHT - 150 - th - 28 - lh)
    inside_y = HEIGHT - 150 - th - 28 - lh - 54
    c.setStrokeColor(colors.HexColor("#243332"))
    c.setLineWidth(0.5)
    c.line(MARGIN, inside_y + 16, WIDTH - MARGIN, inside_y + 16)
    c.setFillColor(AMBER)
    c.setFont("Courier-Bold", 6.4)
    c.drawString(MARGIN, inside_y, "INSIDE")
    c.setFillColor(DIM)
    c.setFont("Courier", 6.4)
    c.drawString(MARGIN + 50, inside_y, "01 FINDINGS    02 METHOD    03 TOP 15    04 FULL REGISTER    05 SOURCES")
    stats = [
        ("216.26 Bscf", "gas flared in 2025"),
        ("7.93%", "of gas produced was flared"),
        ("55 / 76", "operators matched across both tables"),
        ("86.7 Bscf", "excess above the national intensity average"),
    ]
    band_top, band_bottom = 350, 238
    c.setStrokeColor(colors.HexColor("#2c3e3d"))
    c.setLineWidth(0.6)
    c.line(MARGIN, band_top, WIDTH - MARGIN, band_top)
    c.line(MARGIN, band_bottom, WIDTH - MARGIN, band_bottom)
    col_w = USABLE / 4.0
    for i, (value, caption) in enumerate(stats):
        x = MARGIN + i * col_w
        if i:
            c.line(x - 8, band_top - 14, x - 8, band_bottom + 14)
        c.setFillColor(AMBER)
        c.setFont("Times-Roman", 24)
        c.drawString(x, band_top - 48, value)
        c.setFillColor(colors.HexColor("#b5c4be"))
        c.setFont("Helvetica", 7.7)
        words = caption.split()
        line, y = "", band_top - 68
        for word in words:
            trial = (line + " " + word).strip()
            if stringWidth(trial, "Helvetica", 7.7) > col_w - 24 and line:
                c.drawString(x, y, line)
                line, y = word, y - 11
            else:
                line = trial
        if line:
            c.drawString(x, y, line)
    c.setFillColor(DIM)
    c.setFont("Courier", 6.5)
    c.drawString(MARGIN, 108, "Sources: NUPRC 2025 Annual Report (Nov 2026) and NEITI 2024 Oil and Gas Audit (15 Dec 2026).")
    c.setStrokeColor(colors.HexColor("#243332"))
    c.setLineWidth(0.6)
    c.line(MARGIN, 84, WIDTH - MARGIN, 84)
    c.setFillColor(colors.HexColor("#b5c4be"))
    c.setFont("Helvetica", 7.4)
    c.drawString(MARGIN, 64, "Awoyo Emmanuel Ifeoluwa")
    c.setFillColor(AMBER)
    c.drawRightString(WIDTH - MARGIN, 64, "petrotrace.vercel.app")
    c.setFillColor(DIM)
    c.setFont("Courier", 6.2)
    c.drawCentredString(WIDTH / 2, 64, "BUILT " + getattr(doc, "report_built", "17 DEC 2026"))
    c.restoreState()


def body_page(c, doc):
    c.saveState()
    c.setFillColor(PAPER)
    c.rect(0, 0, WIDTH, HEIGHT, stroke=0, fill=1)
    draw_logo(c, MARGIN, HEIGHT - 42, 17, AMBER_INK)
    c.setFillColor(DARK)
    c.setFont("Helvetica-Bold", 9)
    c.drawString(MARGIN + 23, HEIGHT - 31, "PetroTrace")
    c.setFillColor(MUTED)
    c.setFont("Courier", 6.2)
    c.drawString(MARGIN + 23, HEIGHT - 40, "NIGERIA UPSTREAM FLARE GAP")
    c.drawRightString(WIDTH - MARGIN, HEIGHT - 32, "OPERATOR GAP REPORT / 2025")
    c.setStrokeColor(LINE)
    c.setLineWidth(0.55)
    c.line(MARGIN, HEIGHT - 51, WIDTH - MARGIN, HEIGHT - 51)
    c.line(MARGIN, 39, WIDTH - MARGIN, 39)
    c.setFillColor(MUTED)
    c.setFont("Courier", 6.1)
    c.drawString(MARGIN, 25, "SOURCES: NUPRC 2025 ANNUAL REPORT / NEITI 2024 AUDIT / NOSDRA TRACKER")
    c.setFillColor(AMBER_INK)
    c.drawRightString(WIDTH - MARGIN, 25, f"PAGE {c.getPageNumber()}")
    c.restoreState()


def make_styles():
    return {
        "label": ParagraphStyle("label", fontName="Courier-Bold", fontSize=6.6, leading=9, textColor=AMBER_INK, spaceAfter=5),
        "h2": ParagraphStyle("h2", fontName="Times-Roman", fontSize=24, leading=25.5, textColor=DARK, spaceAfter=8),
        "h3": ParagraphStyle("h3", fontName="Times-Roman", fontSize=13.3, leading=15.5, textColor=DARK, spaceAfter=3),
        "body": ParagraphStyle("body", fontName="Helvetica", fontSize=8.7, leading=13.2, textColor=BODY, spaceAfter=7),
        "intro": ParagraphStyle("intro", fontName="Helvetica", fontSize=9.0, leading=14, textColor=BODY, spaceAfter=12),
        "small": ParagraphStyle("small", fontName="Helvetica", fontSize=7.1, leading=10.6, textColor=MUTED),
        "caption": ParagraphStyle("caption", fontName="Courier", fontSize=6.3, leading=9, textColor=MUTED),
        "finding_title": ParagraphStyle("finding_title", fontName="Times-Roman", fontSize=12.6, leading=14.5, textColor=DARK, spaceAfter=3),
        "finding_body": ParagraphStyle("finding_body", fontName="Helvetica", fontSize=8.3, leading=12.4, textColor=colors.HexColor("#3d4b47")),
        "finding_num": ParagraphStyle("finding_num", fontName="Times-Roman", fontSize=16, leading=17, textColor=AMBER_INK),
        "th": ParagraphStyle("th", fontName="Helvetica-Bold", fontSize=6.0, leading=7.2, textColor=INK, alignment=1),
        "th_left": ParagraphStyle("th_left", fontName="Helvetica-Bold", fontSize=6.0, leading=7.2, textColor=INK, alignment=0),
        "td": ParagraphStyle("td", fontName="Helvetica", fontSize=7.0, leading=8.3, textColor=BODY, alignment=2),
        "td_company": ParagraphStyle("td_company", fontName="Helvetica-Bold", fontSize=7.0, leading=8.5, textColor=DARK, alignment=0),
        "td_key": ParagraphStyle("td_key", fontName="Courier", fontSize=5.2, leading=6.4, textColor=MUTED, alignment=0),
    }


def section_title(styles, number, name, title, intro):
    return [
        Paragraph(f"{number} / {escape(name.upper())}", styles["label"]),
        Paragraph(escape(title), styles["h2"]),
        Paragraph(intro, styles["intro"]),
    ]


def findings_flow(styles, s):
    items = [
        ("01", "LARGEST SOURCE", "NEPL is the single largest flarer.",
         f"<b>{fmt(s['nepl_flared_bscf'])} Bscf</b> flared in 2025, <b>{fmt(s['nepl_share_pct'])}%</b> of national flaring. "
         f"NEPL flared <b>{fmt(s['nepl_pct_own_gas_flared'])}%</b> of the gas it produced. Its intensity is "
         f"<b>{fmt(s['nepl_intensity_m3_per_bbl'])} m3/bbl</b> against the national average of "
         f"<b>{fmt(s['national_intensity_m3_per_bbl'])} m3/bbl</b>."),
        ("02", "DIRECTION OF TRAVEL", "Flaring grew faster than gas production.",
         f"From 2024 to 2025, gas production rose <b>{fmt(s['gas_production_growth_2024_2025_pct'], 1)}%</b> while flaring rose "
         f"<b>{fmt(s['flaring_growth_2024_2025_pct'], 1)}%</b>. The share of gas flared moved from <b>{fmt(s['pct_flared_2024'])}%</b> "
         f"to <b>{fmt(s.get('pct_flared_2025') or s.get('pct_flared'))}%</b>."),
        ("03", "INTENSITY GAP", "Some smaller producers flare most of their gas.",
         "Antan flared <b>64.47%</b> of its gas at <b>98.81 m3/bbl</b>. General Hydrocarbons flared <b>99.69%</b> of its gas at "
         "<b>252.67 m3/bbl</b>. SEPNU flared <b>32.92 Bscf</b>, the second largest volume, at <b>15.98 m3/bbl</b>."),
        ("04", "REPORTING GAP", "One in four operator records cannot be measured on both sides.",
         f"Only <b>{s['matched_operators']} of {s['total_operators']}</b> operator records appear in both the 2025 gas table and the "
         f"2025 oil table. <b>{s['gas_only_operators']}</b> gas reporters have no oil figure, and <b>{s['oil_only_operators']}</b> oil "
         "producers have no gas row. Flare intensity stays blank for them. A missing value never becomes zero."),
    ]
    flow = []
    for num, label, title, body in items:
        content = [Paragraph(label, styles["label"]), Paragraph(escape(title), styles["finding_title"]), Paragraph(body, styles["finding_body"])]
        row = Table([[Paragraph(num, styles["finding_num"]), content]], colWidths=[36, USABLE - 36])
        row.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 9), ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
            ("LINEBELOW", (0, 0), (-1, -1), 0.45, LINE), ("LINEABOVE", (0, 0), (-1, 0), 0.45, LINE),
        ]))
        flow.append(row)
    return flow


def method_boxes(styles):
    boxes = [
        ("INTENSITY", "m3/bbl", "Gas flared in cubic metres divided by oil plus condensate in barrels."),
        ("EXCESS", "Bscf", "Gas above what the same oil volume would flare at the 10.39 m3/bbl national average."),
        ("COVERAGE", "55 / 76", "Operators matched across both 2025 NUPRC tables. One-sided rows stay visible."),
    ]
    w = (USABLE - 16) / 3
    cells = []
    for label, big, desc in boxes:
        cells.append([
            Paragraph(label, styles["caption"]), Spacer(1, 4),
            Paragraph(escape(big), ParagraphStyle("box-big", fontName="Times-Roman", fontSize=17, leading=19, textColor=DARK)),
            Spacer(1, 4), Paragraph(desc, styles["small"]),
        ])
    t = Table([cells], colWidths=[w, w, w])
    t.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"), ("BACKGROUND", (0, 0), (-1, -1), PAPER_ALT),
        ("BOX", (0, 0), (-1, -1), 0.5, LINE), ("LINEBEFORE", (1, 0), (-1, -1), 0.5, LINE),
        ("LEFTPADDING", (0, 0), (-1, -1), 11), ("RIGHTPADDING", (0, 0), (-1, -1), 11),
        ("TOPPADDING", (0, 0), (-1, -1), 10), ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
    ]))
    return t


class BarPanel(Flowable):
    """Horizontal bars for the top 15 flarers, drawn in the site palette."""

    def __init__(self, rows, width, height=190):
        super().__init__()
        self.rows = rows
        self.width = width
        self.height = height

    def wrap(self, avail_width, avail_height):
        return self.width, self.height

    def draw(self):
        c = self.canv
        rows = self.rows[:15]
        if not rows:
            return
        c.setFont("Courier-Bold", 6.4)
        c.setFillColor(AMBER_INK)
        c.drawString(0, self.height - 8, "GAS FLARED / BSCF")
        c.setFillColor(MUTED)
        c.setFont("Courier", 6.0)
        c.drawRightString(self.width, self.height - 8, "TOP 15 / 2025")
        max_value = max((r.get("flared_mmscf") or 0) for r in rows) / 1000.0 or 1.0
        name_w, value_w = 150, 42
        bar_x = name_w + 8
        bar_w = self.width - name_w - value_w - 18
        top = self.height - 25
        row_h = (top - 8) / len(rows)
        for i, row in enumerate(rows):
            y = top - (i + 1) * row_h
            baseline = y + 2.0
            c.setFont("Helvetica-Bold", 6.3)
            c.setFillColor(DARK)
            key = str(row.get("operator_key") or row.get("operator") or "")
            if len(key) > 28:
                key = key[:27] + "..."
            c.drawString(0, baseline, key)
            c.setStrokeColor(LINE)
            c.setLineWidth(0.35)
            c.line(bar_x, baseline + 2, bar_x + bar_w, baseline + 2)
            value = (row.get("flared_mmscf") or 0) / 1000.0
            width = max(1.0, bar_w * value / max_value)
            c.setFillColor(AMBER if i == 0 else colors.HexColor("#6d8e87"))
            c.rect(bar_x, baseline + 0.2, width, row_h - 5.0, stroke=0, fill=1)
            c.setFillColor(DARK if i == 0 else BODY)
            c.setFont("Courier", 6.0)
            c.drawRightString(self.width, baseline, fmt(value, 2))


def header_cells(styles):
    labels = [
        ("RANK", "th"), ("COMPANY", "th_left"), ("TYPE", "th"), ("OIL+COND.<br/>Mbbl", "th"),
        ("GAS<br/>Bscf", "th"), ("FLARED<br/>Bscf", "th"), ("OWN GAS<br/>FLARED %", "th"),
        ("INTENSITY<br/>m3/bbl", "th"), ("EXCESS<br/>Bscf", "th"), ("SHARE<br/>%", "th"),
    ]
    return [Paragraph(txt, styles[st]) for txt, st in labels]


def operator_row(styles, r):
    company = escape(r.get("operator") or "")
    key = escape(r.get("operator_key") or "")
    company_cell = [Paragraph(company, styles["td_company"]), Paragraph(key, styles["td_key"])]
    vals = [
        str(r.get("rank_by_flared") or ""), company_cell, escape(r.get("contract_type") or "-"),
        fmt_scale(r.get("oil_plus_condensate_bbl"), 1_000_000, 2),
        fmt_scale(r.get("gas_produced_mmscf"), 1000, 2) if r.get("in_gas_table") else "-",
        fmt_scale(r.get("flared_mmscf"), 1000, 2) if r.get("in_gas_table") else "-",
        fmt(r.get("pct_of_own_gas_flared"), 2) if r.get("in_gas_table") else "-",
        fmt(r.get("flare_intensity_m3_per_bbl"), 2) if r.get("flare_intensity_m3_per_bbl") is not None else "-",
        fmt_scale(r.get("excess_mmscf_above_national_avg"), 1000, 2) if r.get("excess_mmscf_above_national_avg") is not None else "-",
        fmt(r.get("share_of_national_flared_pct"), 2) if r.get("in_gas_table") else "-",
    ]
    out = []
    for i, v in enumerate(vals):
        if i == 1:
            out.append(v)
        elif i == 2:
            out.append(Paragraph(v, ParagraphStyle("td_type", fontName="Courier", fontSize=6.2, leading=7.6, textColor=BODY, alignment=1)))
        else:
            out.append(Paragraph(v, styles["td"]))
    return out


def table_style(n_rows, compact=False):
    base = [
        ("BACKGROUND", (0, 0), (-1, 0), DARK), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("VALIGN", (1, 1), (1, -1), "TOP"), ("ALIGN", (0, 0), (-1, 0), "CENTER"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, 0), 7), ("BOTTOMPADDING", (0, 0), (-1, 0), 7),
        ("TOPPADDING", (0, 1), (-1, -1), 4.5 if not compact else 3.4),
        ("BOTTOMPADDING", (0, 1), (-1, -1), 4.5 if not compact else 3.4),
        ("LINEBELOW", (0, 1), (-1, -1), 0.35, LINE), ("LINEBELOW", (0, 0), (-1, 0), 0.8, DARK),
    ]
    for row in range(1, n_rows + 1):
        if row % 2 == 0:
            base.append(("BACKGROUND", (0, row), (-1, row), PAPER_ALT))
    return TableStyle(base)


def top_table(styles, rows):
    cols = [26, 166, 30, 44, 40, 40, 45, 47, 41, 32]
    data = [header_cells(styles)] + [operator_row(styles, r) for r in rows]
    t = Table(data, colWidths=cols, repeatRows=1)
    t.setStyle(table_style(len(rows), compact=True))
    return t


def register_table(styles, rows):
    cols = [26, 166, 30, 44, 40, 40, 45, 47, 41, 32]
    data = [header_cells(styles)] + [operator_row(styles, r) for r in rows]
    t = LongTable(data, colWidths=cols, repeatRows=1)
    t.setStyle(table_style(len(rows), compact=True))
    return t


def build_story(data, styles):
    s = data["summary"]
    rows = data.get("operator_gap_2025") or []
    ordered = sorted(rows, key=lambda r: (r.get("rank_by_flared") is None, r.get("rank_by_flared") if r.get("rank_by_flared") is not None else 999, r.get("operator") or ""))
    top15 = ordered[:15]
    generated = data.get("generated_at", "")
    try:
        built = datetime.fromisoformat(generated.replace("Z", "+00:00")).strftime("%d %b %Y")
    except ValueError:
        built = "17 Dec 2026"
    story = [NextPageTemplate("body"), PageBreak()]
    story += section_title(styles, "01", "Findings", "What the 2025 tables show.",
        "These are the patterns after matching the NUPRC 2025 gas table with the 2025 oil production table. Every figure has a source note and a method note in this report.")
    story += findings_flow(styles, s)
    story.append(Spacer(1, 16))
    story += section_title(styles, "02", "Method", "How the gap is built.",
        "I parse the published tables, keep values and blanks as published, match operators with stable keys, test the totals, and publish one clean dataset to the page, API and this report. 57 dbt build checks pass, including exact 2025 gas and oil totals and unique operator keys.")
    story.append(method_boxes(styles))
    story.append(Spacer(1, 12))
    story.append(Paragraph(
        "Boundary: this report covers upstream operators that report gas flaring and oil production in the 2025 NUPRC tables. Refineries, depots and retail fuel networks sit outside this upstream reporting boundary. Rounding note: the 67 rounded gas rows add to 216,256 MMscf against the published Table 19 total of 216,257.7 MMscf. The national headline uses the monthly total; shares use the rounded rows.", styles["small"]))
    story.append(PageBreak())
    story += section_title(styles, "03", "Operator gap", "The top 15 flarers.",
        "Ranked by gas flared in 2025. Intensity is cubic metres of gas flared per barrel of oil and condensate. Excess is flared gas above what the same oil volume would flare at the 10.39 m3/bbl national average. A dash means the source does not publish that value for that company.")
    story.append(top_table(styles, top15))
    story.append(Spacer(1, 8))
    story.append(BarPanel(top15, USABLE, 158))
    story.append(Spacer(1, 6))
    story.append(Paragraph("Top five share: 62.8% of national flaring. NEPL alone accounts for 26.33%, or 56.94 Bscf. Source: NUPRC 2025 Annual Report, Tables 12, 19 and 23.", styles["caption"]))
    story.append(PageBreak())
    story += section_title(styles, "04", "Company register", "All 76 operator records.",
        "The union of the 67 gas-reporting operators and 64 oil-producing operators. 55 appear in both tables. 12 gas reporters have no 2025 oil figure, and 9 oil producers have no 2025 gas row. Blank cells stay blank and never become zero.")
    story.append(register_table(styles, ordered))
    story.append(PageBreak())
    story += section_title(styles, "05", "Method and sources", "What sits behind the numbers.",
        "Each source file has a URL, size and SHA-256 hash on the dashboard. The copyright in each source belongs to its publisher. The hash is for the file I downloaded.")
    notes = [
        ("CURRENT YEAR", "Why 2025, and where 2024 sits.",
         "The newest NEITI audit is 2024. NEITI published it on 15 Dec 2026, and it covers 1 Jan to 31 Dec 2024. There is no NEITI 2025 audit yet. The current operator-level 2025 numbers come from the NUPRC 2025 Annual Report. I use NEITI 2024 for the audited 2024 benchmark and year-on-year change."),
        ("MISSING DATA", "A blank cell is not zero.",
         "Twelve gas reporters have no 2025 oil figure in NUPRC Table 12. Nine oil producers have no 2025 gas row in Table 19. Flare intensity and excess stay blank for them."),
        ("2026 DATA", "The latest tracker month is May 2026.",
         "The NOSDRA Gas Flare Tracker state file has monthly flared gas through May 2026. It is state-level satellite data and does not name an operator. I show it as a separate trend and do not mix it into the 2025 operator table."),
        ("DATA ENGINEERING", "What the pipeline does.",
         "I download the raw files, build reproducible seed tables from the published PDFs and data files, load a DuckDB warehouse with dbt, test exact totals, then export the same tested dataset to the dashboard, API and this report. 57 of 57 dbt checks pass and 4 API tests pass."),
    ]
    for label, heading, body in notes:
        t = Table([[Paragraph(label, styles["label"]), [Paragraph(escape(heading), styles["h3"]), Paragraph(escape(body), styles["body"])]]], colWidths=[102, USABLE - 102])
        t.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8), ("LINEABOVE", (0, 0), (-1, 0), 0.4, LINE),
        ]))
        story.append(t)
    story.append(Spacer(1, 14))
    story.append(Paragraph("PRIMARY SOURCES", styles["label"]))
    sources = [
        ("NUPRC", "2025 Annual Report (November 2026). Tables 12, 19 and 23. https://www.nuprc.gov.ng/upload/nuprc_reports/NUPRC_2025_Annual_Report__PDF__7a90cf5925a08f35d4a1b930.pdf"),
        ("NEITI", "2024 Oil and Gas Industry Audit Report (15 December 2026). https://www.neiti.gov.ng/AUDIT%20REPORTS/OIL-AND-GAS/2024/NEITI%202024%20OGA%20Report%20-%2015DEC26.pdf"),
        ("NOSDRA", "Gas Flare Tracker state and LGA monthly files, through May 2026. https://gasflaretracker.ng/api/mscf.php?area=state"),
        ("WORLD BANK / NOAA", "Global Gas Flaring Tracker 2012-2025. https://thedocs.worldbank.org/en/doc/b34e0c054bb3fe3695e70154c28eef3f-0400072026/related/Flare-volume-and-intensity-estimates-2012-2025.xlsx"),
    ]
    src_rows = [[Paragraph(publisher, styles["caption"]), Paragraph(escape(text), styles["small"])] for publisher, text in sources]
    st = Table(src_rows, colWidths=[76, USABLE - 76])
    st.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5), ("LINEBELOW", (0, 0), (-1, -1), 0.35, LINE),
    ]))
    story.append(st)
    story.append(Spacer(1, 16))
    story.append(Paragraph(f"Prepared by Awoyo Emmanuel Ifeoluwa for PetroTrace. Built {built}. Public-record analysis of Nigerian upstream gas flaring. Data belongs to the cited publishers.", styles["small"]))
    return story


def build_report(data=None, out_path=None):
    out = Path(out_path) if out_path else DEFAULT_OUT
    if data is None:
        data = json.loads(DEFAULT_DATA.read_text(encoding="utf-8"))
    out.parent.mkdir(parents=True, exist_ok=True)
    styles = make_styles()
    doc = BaseDocTemplate(
        str(out), pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN, topMargin=MARGIN, bottomMargin=MARGIN,
        title="PetroTrace Operator Gap Report 2025", author="Awoyo Emmanuel Ifeoluwa",
        subject="Nigeria upstream gas flaring and oil production gap, 2025",
    )
    cover_frame = Frame(0, 0, 1, 1, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0, id="cover")
    body_frame = Frame(MARGIN, 50, USABLE, HEIGHT - 50 - 62, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0, id="body")
    doc.addPageTemplates([
        PageTemplate(id="cover", frames=[cover_frame], onPage=cover_page),
        PageTemplate(id="body", frames=[body_frame], onPage=body_page),
    ])
    generated = data.get("generated_at", "")
    try:
        doc.report_built = datetime.fromisoformat(generated.replace("Z", "+00:00")).strftime("%d %b %Y").upper()
    except ValueError:
        doc.report_built = "17 DEC 2026"
    doc.build(build_story(data, styles))
    print("wrote", out.relative_to(ROOT), out.stat().st_size)
    return out


if __name__ == "__main__":
    build_report()
