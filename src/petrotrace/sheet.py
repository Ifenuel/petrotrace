"""Build the branded PetroTrace operator records workbook (Excel .xlsx).

A CSV file is plain text: it cannot hold a logo, colours or styled headings.
This workbook is the designed download, with the PetroTrace logo, a styled
header block, a filterable table and a notes sheet. The plain CSV stays as a
raw import file.
"""
from __future__ import annotations
import json
from datetime import datetime
from pathlib import Path
from openpyxl import Workbook
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.properties import PageSetupProperties

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA = ROOT / "dashboard" / "data.json"
DEFAULT_OUT = ROOT / "dashboard" / "petrotrace-operator-records-2025.xlsx"
LOGO = ROOT / "dashboard" / "logo.png"

DARK = "0B1112"
INK = "EEF3EF"
BODY = "283733"
PAPER = "FBF8F2"
PAPER_ALT = "F4EFE5"
LINE = "DDD6C8"
MUTED = "5D6F68"
AMBER = "FFB36B"
AMBER_INK = "A64D08"
FONT = "Arial"

HEADERS = [
    ("Rank", "rank_by_flared", 7, "int"),
    ("Company", "operator", 40, "text"),
    ("Key", "operator_key", 12, "text"),
    ("Type", "contract_type", 7, "text"),
    ("Oil + condensate (Mbbl)", "oil_plus_condensate_bbl", 15, "oil"),
    ("Gas produced (Bscf)", "gas_produced_mmscf", 15, "gas"),
    ("Gas flared (Bscf)", "flared_mmscf", 15, "gas"),
    ("Flared % of own gas", "pct_of_own_gas_flared", 14, "num"),
    ("Intensity (m3/bbl)", "flare_intensity_m3_per_bbl", 14, "num"),
    ("Excess vs avg (Bscf)", "excess_mmscf_above_national_avg", 15, "gas"),
    ("Share of national flaring (%)", "share_of_national_flared_pct", 15, "num"),
]

THIN = Side(style="thin", color=LINE)
BORDER = Border(bottom=THIN)


def val(r, key, kind):
    v = r.get(key)
    if kind == "oil":
        return None if v is None else round(float(v) / 1_000_000, 2)
    if kind == "gas":
        if not r.get("in_gas_table") and key in ("gas_produced_mmscf", "flared_mmscf"):
            return None
        return None if v is None else round(float(v) / 1000, 2)
    if kind == "num":
        if key in ("pct_of_own_gas_flared", "share_of_national_flared_pct") and not r.get("in_gas_table"):
            return None
        return None if v is None else round(float(v), 2)
    if kind == "int":
        return None if v is None else int(v)
    return v if v is not None else ""


def brand_header(ws, merged_to, sheet_title):
    ws.sheet_view.showGridLines = False
    ws.merge_cells(f"A1:B2")
    logo = XLImage(str(LOGO))
    logo.width = 46
    logo.height = 46
    ws.add_image(logo, "A1")
    ws.merge_cells("C1:G1")
    ws["C1"] = "PetroTrace"
    ws["C1"].font = Font(name=FONT, size=16, bold=True, color=DARK)
    ws["C1"].alignment = Alignment(vertical="center")
    ws.merge_cells("C2:G2")
    ws["C2"] = "NIGERIA UPSTREAM FLARE GAP"
    ws["C2"].font = Font(name=FONT, size=8, bold=True, color=MUTED)
    ws["C2"].alignment = Alignment(vertical="center")
    ws.merge_cells(f"H1:{merged_to}1")
    ws["H1"] = sheet_title
    ws["H1"].font = Font(name=FONT, size=8, bold=True, color=AMBER_INK)
    ws["H1"].alignment = Alignment(horizontal="right", vertical="center")
    ws.row_dimensions[1].height = 26
    ws.row_dimensions[2].height = 20


def build_sheet(data, built):
    wb = Workbook()
    ws = wb.active
    ws.title = "Operator records"
    rows = data.get("operator_gap_2025") or []
    s = data.get("summary") or {}
    ordered = sorted(rows, key=lambda r: (r.get("rank_by_flared") is None, r.get("rank_by_flared") if r.get("rank_by_flared") is not None else 999, r.get("operator") or ""))
    ncols = len(HEADERS)
    last_col = get_column_letter(ncols)
    widths = [h[2] for h in HEADERS]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w

    brand_header(ws, last_col, "OPERATOR RECORDS / 2025")

    ws.row_dimensions[3].height = 6
    ws.merge_cells(f"A4:{last_col}4")
    ws["A4"] = "2025 operator records"
    ws["A4"].font = Font(name=FONT, size=20, bold=True, color=DARK)
    ws["A4"].alignment = Alignment(vertical="center")
    ws.row_dimensions[4].height = 30

    ws.merge_cells(f"A5:{last_col}5")
    ws["A5"] = (
        f"All {len(ordered)} operator records from the NUPRC 2025 Annual Report, matched across the gas and oil tables. "
        f"{s.get('gas_companies')} operators report gas, {s.get('oil_companies')} report oil, and {s.get('matched_operators')} appear in both. "
        "A blank cell means the source does not publish that value. A blank is not zero."
    )
    ws["A5"].font = Font(name=FONT, size=9, color=BODY)
    ws["A5"].alignment = Alignment(vertical="center", wrap_text=True)
    ws.row_dimensions[5].height = 28

    ws.merge_cells(f"A6:{last_col}6")
    ws["A6"] = (
        f"{s.get('flared_bscf', 0):,.2f} Bscf flared in 2025    |    "
        f"{s.get('pct_flared', 0):,.2f}% of gas produced was flared    |    "
        f"{s.get('matched_operators')} of {s.get('total_operators')} operators matched    |    "
        f"{s.get('excess_bscf_above_national_avg', 0):,.1f} Bscf above the national intensity average"
    )
    ws["A6"].font = Font(name=FONT, size=9, bold=True, color=AMBER_INK)
    ws["A6"].fill = PatternFill("solid", fgColor=PAPER_ALT)
    ws["A6"].alignment = Alignment(vertical="center", horizontal="left", indent=1)
    ws.row_dimensions[6].height = 24
    ws.row_dimensions[7].height = 6

    header_row = 8
    for i, (label, _key, _w, _kind) in enumerate(HEADERS, start=1):
        c = ws.cell(row=header_row, column=i, value=label)
        c.font = Font(name=FONT, size=9, bold=True, color=INK)
        c.fill = PatternFill("solid", fgColor=DARK)
        c.alignment = Alignment(horizontal="center" if i != 2 else "left", vertical="center", wrap_text=True)
        c.border = Border(bottom=Side(style="medium", color=AMBER))
    ws.row_dimensions[header_row].height = 32

    start = header_row + 1
    for ri, r in enumerate(ordered):
        row = start + ri
        banded = ri % 2 == 1
        for ci, (label, key, _w, kind) in enumerate(HEADERS, start=1):
            c = ws.cell(row=row, column=ci, value=val(r, key, kind))
            c.font = Font(name=FONT, size=9, bold=(ci == 2), color=DARK if ci == 2 else BODY)
            c.alignment = Alignment(
                horizontal="left" if ci in (2, 3) else ("center" if ci in (1, 4) else "right"),
                vertical="center",
                indent=0,
            )
            if kind in ("oil", "gas", "num"):
                c.number_format = "#,##0.00"
            if banded:
                c.fill = PatternFill("solid", fgColor=PAPER_ALT)
            c.border = BORDER
        ws.row_dimensions[row].height = 18
    end = start + len(ordered) - 1

    ws.freeze_panes = f"A{start}"
    ws.auto_filter.ref = f"A{header_row}:{last_col}{end}"

    note_row = end + 2
    ws.merge_cells(f"A{note_row}:{last_col}{note_row}")
    ws[f"A{note_row}"] = "Source: NUPRC 2025 Annual Report (November 2026), Tables 12, 19 and 23. NEITI 2024 audit is used for the audited benchmark."
    ws[f"A{note_row}"].font = Font(name=FONT, size=8, italic=True, color=MUTED)
    ws[f"A{note_row}"].alignment = Alignment(wrap_text=True, vertical="top")
    ws.row_dimensions[note_row].height = 24
    ws.merge_cells(f"A{note_row + 1}:{last_col}{note_row + 1}")
    ws[f"A{note_row + 1}"] = f"Prepared by Awoyo Emmanuel Ifeoluwa for PetroTrace. Built {built}. Data belongs to the cited publishers. See the Notes and sources sheet for field definitions."
    ws[f"A{note_row + 1}"].font = Font(name=FONT, size=8, color=MUTED)

    ws.page_setup.orientation = "landscape"
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    ws.print_title_rows = f"{header_row}:{header_row}"
    ws.print_options.horizontalCentered = True
    ws.page_margins.left = 0.3
    ws.page_margins.right = 0.3
    ws.page_margins.top = 0.4
    ws.page_margins.bottom = 0.4

    # Notes and sources sheet
    ns = wb.create_sheet("Notes and sources")
    ns.sheet_view.showGridLines = False
    ns.column_dimensions["A"].width = 30
    ns.column_dimensions["B"].width = 108
    logo2 = XLImage(str(LOGO))
    logo2.width = 46
    logo2.height = 46
    ns.add_image(logo2, "A1")
    ns["B1"] = "PetroTrace  /  Notes and sources"
    ns["B1"].font = Font(name=FONT, size=16, bold=True, color=DARK)
    ns["B1"].alignment = Alignment(vertical="center")
    ns.row_dimensions[1].height = 26
    ns.row_dimensions[2].height = 20

    ns.row_dimensions[3].height = 8
    ns.merge_cells("A4:B4")
    ns["A4"] = "How to read the operator records"
    ns["A4"].font = Font(name=FONT, size=13, bold=True, color=DARK)
    ns.row_dimensions[4].height = 22

    fields = [
        ("Rank", "The operator's place by gas flared in 2025, from 1 (highest) to 76."),
        ("Company", "The operator name as published in the NUPRC 2025 tables."),
        ("Key", "The stable short key used to match the gas and oil tables."),
        ("Type", "The contract type in the NUPRC table: SR, PSC, JP, JV and others."),
        ("Oil + condensate (Mbbl)", "Oil plus condensate production in million barrels, from NUPRC Table 12."),
        ("Gas produced (Bscf)", "Gas produced in billion standard cubic feet, from NUPRC Table 19."),
        ("Gas flared (Bscf)", "Gas flared in billion standard cubic feet, from NUPRC Table 19."),
        ("Flared % of own gas", "Gas flared divided by gas produced, as a percentage."),
        ("Intensity (m3/bbl)", "Cubic metres of gas flared per barrel of oil and condensate."),
        ("Excess vs avg (Bscf)", "Gas above what the same oil volume would flare at the 10.39 m3/bbl national average."),
        ("Share of national flaring (%)", "The operator's part of national flaring in 2025."),
    ]
    widths_notes = [30, 108]
    for i, w in enumerate(widths_notes, start=1):
        ns.column_dimensions[get_column_letter(i)].width = w
    r0 = 6
    for ci, label in enumerate(("Field", "What it means"), start=1):
        c = ns.cell(row=r0, column=ci, value=label)
        c.font = Font(name=FONT, size=9, bold=True, color=INK)
        c.fill = PatternFill("solid", fgColor=DARK)
        c.alignment = Alignment(vertical="center")
    ns.row_dimensions[r0].height = 22
    for j, (name, desc) in enumerate(fields, start=1):
        row = r0 + j
        a = ns.cell(row=row, column=1, value=name)
        b = ns.cell(row=row, column=2, value=desc)
        a.font = Font(name=FONT, size=9, bold=True, color=DARK)
        b.font = Font(name=FONT, size=9, color=BODY)
        a.alignment = Alignment(vertical="top", wrap_text=True)
        b.alignment = Alignment(vertical="top", wrap_text=True)
        a.border = BORDER
        b.border = BORDER
        ns.row_dimensions[row].height = 26
    r = r0 + len(fields) + 2

    blocks = [
        ("Missing values", "Twelve gas reporters have no 2025 oil figure in NUPRC Table 12, and nine oil producers have no 2025 gas row in Table 19. A blank cell means the source does not publish that value. A blank is not zero."),
        ("Scope and totals", "The table covers upstream operators that report gas flaring and oil production in the 2025 NUPRC tables. Refineries, depots and retail fuel networks sit outside this boundary. The 67 rounded gas rows add to 216,256 MMscf against the published Table 19 total of 216,257.7 MMscf. The national headline uses the monthly total. Shares use the rounded rows. The newest NEITI audit is 2024 and is used for the audited benchmark, not for 2025 operator rows."),
        ("Sources", "NUPRC 2025 Annual Report (November 2026), Tables 12, 19 and 23.\nhttps://www.nuprc.gov.ng/upload/nuprc_reports/NUPRC_2025_Annual_Report__PDF__7a90cf5925a08f35d4a1b930.pdf\nNEITI 2024 Oil and Gas Industry Audit Report (15 December 2026).\nhttps://www.neiti.gov.ng/AUDIT%20REPORTS/OIL-AND-GAS/2024/NEITI%202024%20OGA%20Report%20-%2015DEC26.pdf"),
    ]
    for heading, text in blocks:
        ns.cell(row=r, column=1, value=heading).font = Font(name=FONT, size=10, bold=True, color=AMBER_INK)
        c = ns.cell(row=r, column=2, value=text)
        c.font = Font(name=FONT, size=9, color=BODY)
        c.alignment = Alignment(vertical="top", wrap_text=True)
        ns.row_dimensions[r].height = 64 if heading == "Sources" else (44 if heading == "Scope and totals" else 30)
        r += 2

    ns.cell(row=r, column=1, value=f"Built {built} by Awoyo Emmanuel Ifeoluwa for PetroTrace.").font = Font(name=FONT, size=8, color=MUTED)
    ns.row_dimensions[r].height = 20
    ns.page_setup.orientation = "portrait"
    ns.page_setup.paperSize = ns.PAPERSIZE_A4
    ns.page_setup.fitToWidth = 1
    ns.page_setup.fitToHeight = 0
    ns.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)

    return wb


def build_sheet_workbook(data=None, out_path=None):
    out = Path(out_path) if out_path else DEFAULT_OUT
    if data is None:
        data = json.loads(DEFAULT_DATA.read_text(encoding="utf-8"))
    out.parent.mkdir(parents=True, exist_ok=True)
    generated = data.get("generated_at", "")
    try:
        built = datetime.fromisoformat(generated.replace("Z", "+00:00")).strftime("%d %B %Y")
    except ValueError:
        built = "17 Dec 2026"
    wb = build_sheet(data, built)
    wb.save(out)
    print("wrote", out.name, out.stat().st_size)
    return out


if __name__ == "__main__":
    build_sheet_workbook()
