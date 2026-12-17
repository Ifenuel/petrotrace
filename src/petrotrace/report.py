"""Build the branded PetroTrace operator records PDF from dashboard data.

This is a data record sheet: it opens with the 2025 operator table, not a
website-style cover, and carries only the records, field notes and sources.
"""
from __future__ import annotations
import json
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (
    BaseDocTemplate, Frame, LongTable, PageTemplate, Paragraph, Spacer, Table, TableStyle,
)

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA = ROOT / "dashboard" / "data.json"
DEFAULT_OUT = ROOT / "dashboard" / "petrotrace-operator-records-2025.pdf"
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
HEADER_H = 74
FOOTER_Y = 40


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


def page_frame(c, doc):
    c.saveState()
    c.setFillColor(PAPER)
    c.rect(0, 0, WIDTH, HEIGHT, stroke=0, fill=1)

    c.setFillColor(DARK)
    c.rect(0, HEIGHT - HEADER_H, WIDTH, HEADER_H, stroke=0, fill=1)
    draw_logo(c, MARGIN, HEIGHT - 54, 30, AMBER)
    c.setFillColor(INK)
    c.setFont("Helvetica-Bold", 15)
    c.drawString(MARGIN + 40, HEIGHT - 41, "PetroTrace")
    c.setFillColor(DIM)
    c.setFont("Courier", 6.3)
    c.drawString(MARGIN + 40, HEIGHT - 54, "NIGERIA UPSTREAM FLARE GAP")
    c.setFillColor(AMBER)
    c.setFont("Courier-Bold", 6.6)
    label = "OPERATOR RECORDS / 2025"
    c.drawRightString(WIDTH - MARGIN, HEIGHT - 43, label)

    c.setStrokeColor(LINE)
    c.setLineWidth(0.55)
    c.line(MARGIN, FOOTER_Y, WIDTH - MARGIN, FOOTER_Y)
    c.setFillColor(MUTED)
    c.setFont("Courier", 6.0)
    c.drawString(MARGIN, 25, "SOURCE: NUPRC 2025 ANNUAL REPORT, TABLES 12, 19 AND 23")
    c.setFillColor(AMBER_INK)
    c.drawRightString(WIDTH - MARGIN, 25, f"PAGE {c.getPageNumber()}")
    c.setFillColor(MUTED)
    c.drawCentredString(WIDTH / 2, 25, "petrotrace.vercel.app")
    c.restoreState()


def make_styles():
    return {
        "label": ParagraphStyle("label", fontName="Courier-Bold", fontSize=6.8, leading=9, textColor=AMBER_INK, spaceAfter=4),
        "title": ParagraphStyle("title", fontName="Times-Roman", fontSize=27, leading=28, textColor=DARK, spaceAfter=5),
        "intro": ParagraphStyle("intro", fontName="Helvetica", fontSize=8.8, leading=13.2, textColor=BODY),
        "small": ParagraphStyle("small", fontName="Helvetica", fontSize=7.2, leading=10.8, textColor=MUTED),
        "caption": ParagraphStyle("caption", fontName="Courier", fontSize=6.3, leading=9, textColor=MUTED),
        "th": ParagraphStyle("th", fontName="Helvetica-Bold", fontSize=6.0, leading=7.2, textColor=INK, alignment=1),
        "th_left": ParagraphStyle("th_left", fontName="Helvetica-Bold", fontSize=6.0, leading=7.2, textColor=INK, alignment=0),
        "td": ParagraphStyle("td", fontName="Helvetica", fontSize=7.0, leading=8.3, textColor=BODY, alignment=2),
        "td_company": ParagraphStyle("td_company", fontName="Helvetica-Bold", fontSize=7.0, leading=8.5, textColor=DARK, alignment=0),
        "td_key": ParagraphStyle("td_key", fontName="Courier", fontSize=5.2, leading=6.4, textColor=MUTED, alignment=0),
    }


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


def table_style(n_rows):
    base = [
        ("BACKGROUND", (0, 0), (-1, 0), DARK), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("VALIGN", (1, 1), (1, -1), "TOP"), ("ALIGN", (0, 0), (-1, 0), "CENTER"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, 0), 6.5), ("BOTTOMPADDING", (0, 0), (-1, 0), 6.5),
        ("TOPPADDING", (0, 1), (-1, -1), 2.7), ("BOTTOMPADDING", (0, 1), (-1, -1), 2.7),
        ("LINEBELOW", (0, 1), (-1, -1), 0.35, LINE), ("LINEBELOW", (0, 0), (-1, 0), 0.8, DARK),
        ("LINEBELOW", (0, 1), (-1, 1), 0.9, AMBER),
    ]
    for row in range(1, n_rows + 1):
        if row % 2 == 0:
            base.append(("BACKGROUND", (0, row), (-1, row), PAPER_ALT))
    return TableStyle(base)


def register_table(styles, rows):
    cols = [26, 166, 30, 44, 40, 40, 45, 47, 41, 32]
    data = [header_cells(styles)] + [operator_row(styles, r) for r in rows]
    t = LongTable(data, colWidths=cols, repeatRows=1)
    t.setStyle(table_style(len(rows)))
    return t


def summary_strip(styles, s):
    stats = [
        (f"{fmt(s.get('flared_bscf'))} Bscf", "gas flared in 2025"),
        (f"{fmt(s.get('pct_flared'))}%", "of gas produced was flared"),
        (f"{s.get('matched_operators')} / {s.get('total_operators')}", "operators matched across both tables"),
        (f"{fmt(s.get('excess_bscf_above_national_avg'), 1)} Bscf", "excess above the national intensity average"),
    ]
    w = USABLE / 4
    cells = []
    for value, caption in stats:
        cells.append([
            Paragraph(escape(value), ParagraphStyle("stat-v", fontName="Times-Roman", fontSize=17, leading=19, textColor=AMBER_INK)),
            Paragraph(escape(caption), ParagraphStyle("stat-c", fontName="Helvetica", fontSize=7.2, leading=9.6, textColor=MUTED)),
        ])
    t = Table([cells], colWidths=[w] * 4)
    t.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BACKGROUND", (0, 0), (-1, -1), PAPER_ALT),
        ("BOX", (0, 0), (-1, -1), 0.5, LINE),
        ("LINEBEFORE", (1, 0), (-1, -1), 0.5, LINE),
        ("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    return t


def notes_block(styles):
    notes = [
        ("HOW TO READ IT", "Rank is by gas flared in 2025. Oil + condensate is in million barrels. Gas produced, flared and excess are in billion standard cubic feet (Bscf). Intensity is cubic metres of gas flared per barrel of oil and condensate. Excess is flared gas above what the same oil volume would flare at the 10.39 m3/bbl national average. Share is the operator's part of national flaring."),
        ("MISSING VALUES", "Twelve gas reporters have no 2025 oil figure in NUPRC Table 12. Nine oil producers have no 2025 gas row in Table 19. A dash means the source does not publish that value. A blank is not zero."),
        ("SCOPE AND TOTALS", "The table covers upstream operators that report gas flaring and oil production in the 2025 NUPRC tables. Refineries, depots and retail fuel networks sit outside this boundary. The 67 rounded gas rows add to 216,256 MMscf against the published Table 19 total of 216,257.7 MMscf. The national headline uses the monthly total. Shares use the rounded rows. The newest NEITI audit is 2024 and is used for the audited benchmark, not for 2025 operator rows."),
        ("SOURCES", "NUPRC 2025 Annual Report (November 2026), Tables 12, 19 and 23. NEITI 2024 Oil and Gas Industry Audit Report (15 December 2026). Full URLs, file sizes and SHA-256 hashes are on the dashboard."),
    ]
    flow = []
    for label, body in notes:
        t = Table([[Paragraph(label, styles["label"]), Paragraph(escape(body), styles["small"])]], colWidths=[104, USABLE - 104])
        t.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5), ("LINEABOVE", (0, 0), (-1, 0), 0.4, LINE),
        ]))
        flow.append(t)
    return flow


def build_story(data, styles):
    s = data["summary"]
    rows = data.get("operator_gap_2025") or []
    ordered = sorted(rows, key=lambda r: (r.get("rank_by_flared") is None, r.get("rank_by_flared") if r.get("rank_by_flared") is not None else 999, r.get("operator") or ""))
    generated = data.get("generated_at", "")
    try:
        built = datetime.fromisoformat(generated.replace("Z", "+00:00")).strftime("%d %B %Y")
    except ValueError:
        built = "17 December 2026"
    story = [
        Paragraph("NIGERIA UPSTREAM FLARE GAP / 2025 DATA", styles["label"]),
        Paragraph("2025 operator records", styles["title"]),
        Paragraph(
            f"All {len(ordered)} operator records from the NUPRC 2025 Annual Report, matched across the gas and oil tables. "
            f"{s.get('gas_companies')} operators report gas, {s.get('oil_companies')} report oil, and {s.get('matched_operators')} appear in both. "
            "Blank cells stay blank and never become zero.", styles["intro"]),
        Spacer(1, 9),
        summary_strip(styles, s),
        Spacer(1, 10),
        register_table(styles, ordered),
        Spacer(1, 10),
    ]
    story += notes_block(styles)
    story.append(Spacer(1, 8))
    story.append(Paragraph(
        f"Prepared by Awoyo Emmanuel Ifeoluwa for PetroTrace. Built {built}. Public-record analysis of Nigerian upstream gas flaring. Data belongs to the cited publishers.",
        styles["caption"]))
    return story


def build_report(data=None, out_path=None):
    out = Path(out_path) if out_path else DEFAULT_OUT
    if data is None:
        data = json.loads(DEFAULT_DATA.read_text(encoding="utf-8"))
    out.parent.mkdir(parents=True, exist_ok=True)
    styles = make_styles()
    doc = BaseDocTemplate(
        str(out), pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN, topMargin=HEADER_H + 18, bottomMargin=52,
        title="PetroTrace 2025 Operator Records", author="Awoyo Emmanuel Ifeoluwa",
        subject="Nigeria upstream operator oil production, gas production and flaring records, 2025",
    )
    frame = Frame(MARGIN, 50, USABLE, HEIGHT - 50 - HEADER_H - 18, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0, id="body")
    doc.addPageTemplates([PageTemplate(id="records", frames=[frame], onPage=page_frame)])
    doc.build(build_story(data, styles))
    print("wrote", out.name, out.stat().st_size)
    return out


if __name__ == "__main__":
    build_report()
