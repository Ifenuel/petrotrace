"""PetroTrace raw data ingestion and seed builder."""
from __future__ import annotations
import argparse, csv, hashlib, json, re, urllib3
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable
import httpx, openpyxl, pdfplumber

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
SEEDS = ROOT / "dbt" / "seeds"
MANIFEST = ROOT / "data" / "source_manifest.json"
COUNTRIES = {"US": "United States", "RU": "Russia", "CN": "China", "NG": "Nigeria"}
SOURCES = {
 "jodi_2024": ("https://jodidata.org/_resources/files/downloads/oil-data/annual-csv/primary/2024.csv", "jodi_2024_primary.csv", "JODI Oil", "JODI Oil World Database annual primary file 2024"),
 "jodi_2025": ("https://jodidata.org/_resources/files/downloads/oil-data/annual-csv/primary/2025.csv", "jodi_2025_primary.csv", "JODI Oil", "JODI Oil World Database annual primary file 2025"),
 "wb_flare": ("https://thedocs.worldbank.org/en/doc/b34e0c054bb3fe3695e70154c28eef3f-0400072026/related/Flare-volume-and-intensity-estimates-2012-2025.xlsx", "wb_flare_by_economy_2012_2025.xlsx", "World Bank / NOAA / Payne Institute", "Global Gas Flaring Tracker 2012-2025"),
 "nuprc_annual": ("https://www.nuprc.gov.ng/upload/nuprc_reports/NUPRC_2025_Annual_Report__PDF__7a90cf5925a08f35d4a1b930.pdf", "nuprc_annual_2025.pdf", "NUPRC", "NUPRC 2025 Annual Report"),
 "nuprc_licensing_2025": ("https://br2025.nuprc.gov.ng/media/od0oa233/winning-reserve-bidders_22july_2026__.pdf", "nuprc_2025_licensing_round_bidders.pdf", "NUPRC", "Nigeria 2025 Licensing Round: winning and reserve bidders"),
 "neiti_2024": ("https://www.neiti.gov.ng/AUDIT%20REPORTS/OIL-AND-GAS/2024/NEITI%202024%20OGA%20Report%20-%2015DEC26.pdf", "neiti_oga_2024.pdf", "NEITI", "NEITI 2024 Oil and Gas Industry Audit Report"),
 "nosdra_spills": ("https://oilspillmonitor.ng/api/spill-data.php?dataset=nosdra&fileNameTag=complete&format=csv", "nosdra_spills.csv", "NOSDRA / Nigerian Oil Spill Monitor", "Complete Nigerian oil spill record"),
 "ng_flare_state": ("https://gasflaretracker.ng/api/mscf.php?area=state", "ng_flare_state.json", "NOSDRA Gas Flare Tracker / VIIRS Nightfire", "Nigeria gas flared by state and month"),
 "ng_flare_lga": ("https://gasflaretracker.ng/api/mscf.php?area=lga", "ng_flare_lga.json", "NOSDRA Gas Flare Tracker / VIIRS Nightfire", "Nigeria gas flared by LGA and month"),
 "petrochina_esg": ("https://www.petrochina.com.cn/ptr/xhtml/images/shyhj/2025esgen.pdf", "petrochina_esg_2025.pdf", "PetroChina Company Limited", "PetroChina 2025 ESG Report"),
 "conoco_metrics": ("https://www.conocophillips.com/sustainability/performance-metrics/our-performance/performance-metrics-by-year/", "conoco_metrics.html", "ConocoPhillips", "Performance metrics by year"),
 "cgdev_flares": ("https://www.cgdev.org/sites/default/files/nigerias-super-emitter-flares-updated-evaluation-trends-and-causes-natural-gas-wastage.pdf", "cgdev_nigeria_flares_2026.pdf", "Center for Global Development", "Nigeria's Super-Emitter Flares 2026"),
}
COMPANY_ROWS = [
 {"country":"United States","company":"ExxonMobil","parent":"ExxonMobil Corporation","reporting_year":2025,"flaring_value":150,"flaring_unit":"MMscf/day","routine_flaring_value":4,"routine_flaring_unit":"MMscf/day","methane_value":0.14,"methane_unit":"million metric tons CH4","reports_total_flaring":"yes","reports_routine_split":"yes","reports_methane":"yes","source_name":"ExxonMobil Metrics & Data","source_url":"https://corporate.exxonmobil.com/sustainability-and-reports/metrics-and-data","source_page":"Operated basis, 2025 column","note":"Hydrocarbon flaring and upstream routine hydrocarbon flaring; methane is total operated CH4."},
 {"country":"United States","company":"ConocoPhillips","parent":"ConocoPhillips","reporting_year":2025,"flaring_value":25656,"flaring_unit":"MMscf/year","routine_flaring_value":71,"routine_flaring_unit":"MMscf/year","methane_value":2.8,"methane_unit":"kg CO2e/BOE","reports_total_flaring":"yes","reports_routine_split":"yes","reports_methane":"yes","source_name":"ConocoPhillips Performance metrics by year","source_url":"https://www.conocophillips.com/sustainability/performance-metrics/our-performance/performance-metrics-by-year/","source_page":"Flaring and Methane tables, 2025 column","note":"Total and routine flaring in million cubic feet; 2025 methane intensity from the same table."},
 {"country":"China","company":"PetroChina","parent":"CNPC / PetroChina Company Limited","reporting_year":2025,"flaring_value":None,"flaring_unit":None,"routine_flaring_value":None,"routine_flaring_unit":None,"methane_value":277400,"methane_unit":"tonnes CH4","reports_total_flaring":"no","reports_routine_split":"no","reports_methane":"yes","source_name":"PetroChina 2025 ESG Report","source_url":"https://www.petrochina.com.cn/ptr/xhtml/images/shyhj/2025esgen.pdf","source_page":"Appendix I Key Performance Data, p.155","note":"Methane emission 27.74 ten-thousand tonnes; methane intensity 0.25%. No comparable total flaring volume in key data table."},
 {"country":"Russia","company":"Gazprom","parent":"Gazprom PJSC","reporting_year":2023,"flaring_value":1.6,"flaring_unit":"bcm","routine_flaring_value":None,"routine_flaring_unit":None,"methane_value":None,"methane_unit":None,"reports_total_flaring":"yes","reports_routine_split":"no","reports_methane":"no","source_name":"Oxford Institute for Energy Studies, ET46 (2025)","source_url":"https://www.oxfordenergy.org/wpcms/wp-content/uploads/2025/04/ET46-Measurement-Reporting-and-Verification-of-Methane-Emissions.pdf","source_page":"Russia case study","note":"Reported 1.6 bcm for fields serving Sakhalin LNG. World Bank East Siberia estimate is 10.1 bcm in 2023. Boundary differs."},
 {"country":"Russia","company":"Novatek","parent":"PAO Novatek","reporting_year":2023,"flaring_value":43.4,"flaring_unit":"Mt CO2e","routine_flaring_value":None,"routine_flaring_unit":None,"methane_value":None,"methane_unit":None,"reports_total_flaring":"partial","reports_routine_split":"no","reports_methane":"no","source_name":"Oxford Institute for Energy Studies, ET46 (2025)","source_url":"https://www.oxfordenergy.org/wpcms/wp-content/uploads/2025/04/ET46-Measurement-Reporting-and-Verification-of-Methane-Emissions.pdf","source_page":"Russia case study","note":"Reported 43.4 Mt CO2e for fields serving Yamal LNG, 98.4% gas utilisation. No comparable bcm volume extracted; World Bank Yamal estimate is 5.5 bcm in 2023."},
]
NIGERIA_OPERATORS = [("NEPL","NNPC E&P Limited",31115.03),("Mobil","Mobil Producing Nigeria Unlimited",23775.00),("Antan","Antan Producing Limited",17954.41),("Chevron","Chevron Nigeria Limited",15290.07),("Renaissance","Renaissance Africa Energy",14069.68)]

def ensure_dirs():
    for d in (RAW, SEEDS, ROOT/"data"/"processed", ROOT/"dashboard"):
        d.mkdir(parents=True, exist_ok=True)

def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()

def build_manifest():
    records = []
    for key, (url, fname, publisher, title) in SOURCES.items():
        path = RAW / fname
        if not path.exists():
            continue
        records.append({"source_key": key, "publisher": publisher, "title": title, "url": url, "local_file": f"data/raw/{fname}", "bytes": path.stat().st_size, "sha256": sha256(path), "fetched_at": "2026-12-17"})
    MANIFEST.write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")
    print("manifest", len(records), "sources")

def download_sources(refresh=False):
    urllib3.disable_warnings()
    headers = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/120 Safari/537.36"}
    ensure_dirs()
    for key, (url, fname, _, _) in SOURCES.items():
        dest = RAW / fname
        if dest.exists() and not refresh:
            continue
        print("download", fname)
        with httpx.stream("GET", url, follow_redirects=True, timeout=120, headers=headers, verify=False) as r:
            r.raise_for_status()
            with dest.open("wb") as f:
                for chunk in r.iter_bytes():
                    f.write(chunk)
    build_manifest()

def write_csv(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for row in rows:
            w.writerow({k: row.get(k, "") for k in fields})
    print("wrote", path.relative_to(ROOT), path.stat().st_size)

def to_number(value):
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip().replace(",", "")
    if not re.fullmatch(r"-?\d+(?:\.\d+)?", s):
        return None
    return float(s)

def build_jodi_seed():
    out = []
    for year, key in ((2024, "jodi_2024"), (2025, "jodi_2025")):
        with (RAW / SOURCES[key][1]).open(encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                code = r["REF_AREA"]
                if code not in COUNTRIES or r["ENERGY_PRODUCT"] != "CRUDEOIL" or r["FLOW_BREAKDOWN"] != "INDPROD" or r["UNIT_MEASURE"] != "KBBL":
                    continue
                value = to_number(r["OBS_VALUE"])
                out.append({"country_code": code, "country": COUNTRIES[code], "period": r["TIME_PERIOD"], "year": year, "month": int(r["TIME_PERIOD"][-2:]), "production_kbbl": "" if value is None else value, "assessment_code": r["ASSESSMENT_CODE"], "is_valid": "false" if value is None else "true", "source_name": SOURCES[key][2], "source_url": SOURCES[key][0]})
    out.sort(key=lambda x: (x["country_code"], x["period"]))
    write_csv(SEEDS / "jodi_oil_monthly.csv", ["country_code","country","period","year","month","production_kbbl","assessment_code","is_valid","source_name","source_url"], out)

def build_wb_seed():
    wb = openpyxl.load_workbook(RAW / SOURCES["wb_flare"][1], read_only=True, data_only=True)
    data = defaultdict(lambda: defaultdict(dict))
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        years = [int(v) for v in rows[0][1:]]
        metric = {"Flare volume": "flare_bcm", "Flaring intensity": "flare_intensity_m3_per_bbl", "Oil production": "oil_production_kbd"}[ws.title]
        for row in rows[1:]:
            if row[0] not in COUNTRIES.values():
                continue
            for idx, year in enumerate(years, start=1):
                val = to_number(row[idx])
                if val is not None:
                    data[row[0]][year][metric] = val
    out = []
    for country in ("United States", "Russia", "China", "Nigeria"):
        for year in range(2012, 2026):
            vals = data[country].get(year, {})
            out.append({"country": country, "year": year, "flare_bcm": vals.get("flare_bcm", ""), "flare_intensity_m3_per_bbl": vals.get("flare_intensity_m3_per_bbl", ""), "oil_production_kbd": vals.get("oil_production_kbd", ""), "source_name": SOURCES["wb_flare"][2], "source_url": SOURCES["wb_flare"][0]})
    write_csv(SEEDS / "wb_flare_annual.csv", ["country","year","flare_bcm","flare_intensity_m3_per_bbl","oil_production_kbd","source_name","source_url"], out)

def find_pdf_pages(path, needles):
    out = {n: [] for n in needles}
    with pdfplumber.open(path) as pdf:
        for i, page in enumerate(pdf.pages, start=1):
            text = page.extract_text() or ""
            for n in needles:
                if n.lower() in text.lower():
                    out[n].append((i, text))
    return out

def build_nuprc_seed():
    pages = find_pdf_pages(RAW / SOURCES["nuprc_annual"][1], ["Reconciled crude produced for 2025 was"])
    page_no, text = pages["Reconciled crude produced for 2025 was"][0]
    compact = re.sub(r"\s+", " ", text)
    m = re.search(r"Reconciled crude produced for 2025 was ([\d,]+) barrels \(([\d,]+) barrels of oil and ([\d,]+) barrels of condensate\)", compact)
    if not m:
        raise ValueError("NUPRC totals not parsed")
    total_2025, oil_2025, cond_2025 = [int(x.replace(",", "")) for x in m.groups()]
    vals = {}
    for key, label in (("oil", r"Oil Cumulative \(Bbls\)"), ("cond", r"Condensate Cumulative \(Bbls\)"), ("total", r"Oil \+ Condensate \(Bbls\)")):
        match = re.search(label + r" ([\d,]+) ([\d,]+)", compact)
        if not match:
            raise ValueError("NUPRC table row not parsed: " + label)
        vals[key] = int(match.groups()[0].replace(",", ""))
    rows = [
        {"country":"Nigeria","year":2024,"oil_bbl":vals["oil"],"condensate_bbl":vals["cond"],"oil_plus_condensate_bbl":vals["total"],"source_name":SOURCES["nuprc_annual"][2],"source_url":SOURCES["nuprc_annual"][0],"source_page":f"Table 11, p.{page_no}"},
        {"country":"Nigeria","year":2025,"oil_bbl":oil_2025,"condensate_bbl":cond_2025,"oil_plus_condensate_bbl":total_2025,"source_name":SOURCES["nuprc_annual"][2],"source_url":SOURCES["nuprc_annual"][0],"source_page":f"Table 11, p.{page_no}"},
    ]
    write_csv(SEEDS / "nuprc_production_annual.csv", ["country","year","oil_bbl","condensate_bbl","oil_plus_condensate_bbl","source_name","source_url","source_page"], rows)

def build_neiti_seed():
    pages = find_pdf_pages(RAW / SOURCES["neiti_2024"][1], ["highest flare volumes were recorded"])
    page_no, raw = pages["highest flare volumes were recorded"][0]
    text = re.sub(r"\s+", " ", raw)
    m = re.search(r"highest flare volumes were recorded by NEPL \(([\d,.]+) MMscf\), Mobil \(([\d,.]+) MMscf\), Antan \(([\d,.]+) MMscf\), Chevron \(([\d,.]+) MMscf\) and Renaissance \(([\d,.]+) MMscf\)", text)
    if not m:
        raise ValueError("NEITI top flarers not parsed")
    vols = [float(x.replace(",", "")) for x in m.groups()]
    rows = []
    for (short, parent, _), vol in zip(NIGERIA_OPERATORS, vols):
        rows.append({"country":"Nigeria","year":2024,"operator":short,"parent":parent,"flared_mmscf":vol,"reports_routine_split":"no","source_name":SOURCES["neiti_2024"][2],"source_url":SOURCES["neiti_2024"][0],"source_page":f"Table 39 / p.{page_no}"})
    write_csv(SEEDS / "neiti_operator_flares_2024.csv", ["country","year","operator","parent","flared_mmscf","reports_routine_split","source_name","source_url","source_page"], rows)

def build_nigeria_flare_seed():
    for key, area in (("ng_flare_state", "state"), ("ng_flare_lga", "lga")):
        data = json.loads((RAW / SOURCES[key][1]).read_text(encoding="utf-8"))
        grouped = {}
        for row in data:
            month = row.get("month")
            if not isinstance(month, str) or not re.fullmatch(r"\d{4}-\d{2}", month):
                continue
            mscf = to_number(row.get("mscf"))
            name = str(row.get("name") or "").strip()
            if mscf is None or not name:
                continue
            k = (name, month)
            g = grouped.setdefault(k, {"name": name, "month": month, "mscf": 0.0, "x": to_number(row.get("x")), "y": to_number(row.get("y"))})
            g["mscf"] += mscf
        rows = sorted(grouped.values(), key=lambda x: (x["month"], -x["mscf"], x["name"]))
        write_csv(SEEDS / f"nigeria_flare_{area}_monthly.csv", ["name","month","mscf","x","y"], rows)

def build_nigeria_spills_seed():
    with (RAW / SOURCES["nosdra_spills"][1]).open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    monthly, operator = {}, {}
    for r in rows:
        date_s = (r.get("incidentdate") or "").strip()
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date_s):
            continue
        year, month = int(date_s[:4]), date_s[:7]
        if year < 2006 or year > 2026:
            continue
        qty = to_number(r.get("estimatedquantity")) or 0.0
        rec = to_number(r.get("quantityrecovered")) or 0.0
        m = monthly.setdefault(month, {"month":month,"year":year,"spill_count":0,"estimated_quantity":0.0,"recovered_quantity":0.0,"missing_quantity":0,"missing_coordinates":0})
        m["spill_count"] += 1; m["estimated_quantity"] += qty; m["recovered_quantity"] += rec
        if to_number(r.get("estimatedquantity")) is None: m["missing_quantity"] += 1
        if not (r.get("latitude") or "").strip() or not (r.get("longitude") or "").strip(): m["missing_coordinates"] += 1
        company = (r.get("company") or "UNKNOWN").strip().upper() or "UNKNOWN"
        key = (company, str(year))
        op = operator.setdefault(key, {"company":company,"year":year,"spill_count":0,"estimated_quantity":0.0,"recovered_quantity":0.0})
        op["spill_count"] += 1; op["estimated_quantity"] += qty; op["recovered_quantity"] += rec
    write_csv(SEEDS / "nigeria_spills_monthly.csv", ["month","year","spill_count","estimated_quantity","recovered_quantity","missing_quantity","missing_coordinates"], [monthly[k] for k in sorted(monthly)])
    operator_rows = sorted(operator.values(), key=lambda x: (-x["year"], -x["estimated_quantity"], x["company"]))
    write_csv(SEEDS / "nigeria_operator_spills.csv", ["company","year","spill_count","estimated_quantity","recovered_quantity"], operator_rows)

def build_company_scorecard_seed():
    rows = []
    for c in COMPANY_ROWS:
        val, unit = c["flaring_value"], c["flaring_unit"]
        bcm = None
        if val is not None:
            if unit == "bcm": bcm = val
            elif unit == "MMscf/year": bcm = val / 35314.6667
            elif unit == "MMscf/day": bcm = val * 365 / 35314.6667
        rv, ru = c["routine_flaring_value"], c["routine_flaring_unit"]
        rbcm = None
        if rv is not None:
            if ru == "bcm": rbcm = rv
            elif ru == "MMscf/year": rbcm = rv / 35314.6667
            elif ru == "MMscf/day": rbcm = rv * 365 / 35314.6667
        score = sum(1 for f in (c["reports_total_flaring"], c["reports_routine_split"], c["reports_methane"]) if f == "yes")
        rows.append({**c, "flaring_bcm": "" if bcm is None else round(bcm, 6), "routine_flaring_bcm": "" if rbcm is None else round(rbcm, 6), "disclosure_score": score, "disclosure_max": 3})
    for short, parent, vol in NIGERIA_OPERATORS:
        rows.append({"country":"Nigeria","company":short,"parent":parent,"reporting_year":2024,"flaring_value":vol,"flaring_unit":"MMscf/year","routine_flaring_value":None,"routine_flaring_unit":None,"methane_value":None,"methane_unit":None,"reports_total_flaring":"yes","reports_routine_split":"no","reports_methane":"no","source_name":SOURCES["neiti_2024"][2],"source_url":SOURCES["neiti_2024"][0],"source_page":"Table 39, p.68","note":"Company-level gas flared volume from NEITI 2024 audit. Routine split and methane by company not extracted here.","flaring_bcm":round(vol/35314.6667, 6),"routine_flaring_bcm":"","disclosure_score":1,"disclosure_max":3})
    cols = ["country","company","parent","reporting_year","flaring_value","flaring_unit","flaring_bcm","routine_flaring_value","routine_flaring_unit","routine_flaring_bcm","methane_value","methane_unit","reports_total_flaring","reports_routine_split","reports_methane","disclosure_score","disclosure_max","source_name","source_url","source_page","note"]
    write_csv(SEEDS / "company_disclosures.csv", cols, rows)

def build_reference_metrics():
    rows = [
        {"metric":"neiti_unresolved_revenue_discrepancy_usd_bn","year":2024,"value":3.67,"unit":"USD billion","source_name":SOURCES["neiti_2024"][2],"source_url":SOURCES["neiti_2024"][0],"source_page":"p.104"},
        {"metric":"neiti_crude_losses_mbbl","year":2024,"value":9.95,"unit":"million barrels","source_name":SOURCES["neiti_2024"][2],"source_url":SOURCES["neiti_2024"][0],"source_page":"p.56"},
        {"metric":"neiti_gas_flared_bscf","year":2024,"value":190.55,"unit":"Bscf","source_name":SOURCES["neiti_2024"][2],"source_url":SOURCES["neiti_2024"][0],"source_page":"p.167"},
        {"metric":"neiti_gas_production_mmscf","year":2024,"value":2505533.45,"unit":"MMscf","source_name":SOURCES["neiti_2024"][2],"source_url":SOURCES["neiti_2024"][0],"source_page":"p.167"},
        {"metric":"iea_assessed_companies","year":2026,"value":113,"unit":"companies","source_name":"IEA Pledges to Progress 2026","source_url":"https://www.iea.org/files/7751d74e-dcc3-4610-9f5b-f7dd156a986a/PledgestoProgress2026.pdf","source_page":"Summary of results"},
        {"metric":"iea_companies_reporting_flaring","year":2025,"value":54,"unit":"companies","source_name":"IEA Pledges to Progress 2026","source_url":"https://www.iea.org/files/7751d74e-dcc3-4610-9f5b-f7dd156a986a/PledgestoProgress2026.pdf","source_page":"p.26"},
        {"metric":"iea_company_reported_flaring_bcm","year":2025,"value":25.9,"unit":"bcm","source_name":"IEA Pledges to Progress 2026","source_url":"https://www.iea.org/files/7751d74e-dcc3-4610-9f5b-f7dd156a986a/PledgestoProgress2026.pdf","source_page":"p.26"},
    ]
    write_csv(SEEDS / "context_metrics.csv", ["metric","year","value","unit","source_name","source_url","source_page"], rows)

def build_all_seeds():
    ensure_dirs()
    build_manifest()
    build_jodi_seed()
    build_wb_seed()
    build_nuprc_seed()
    build_neiti_seed()
    build_nigeria_flare_seed()
    build_nigeria_spills_seed()
    build_company_scorecard_seed()
    build_reference_metrics()
    from .nigeria_2025 import build_nigeria_2025_seeds
    build_nigeria_2025_seeds()

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--refresh", action="store_true")
    args = parser.parse_args()
    if args.download or args.refresh:
        download_sources(refresh=args.refresh)
    build_all_seeds()
