"""Build Nigeria 2025 operator flare and production seeds from NUPRC source tables."""
from __future__ import annotations

import csv
import re
from pathlib import Path

import pdfplumber

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
SEEDS = ROOT / "dbt" / "seeds"

NUPRC_ANNUAL_URL = "https://www.nuprc.gov.ng/upload/nuprc_reports/NUPRC_2025_Annual_Report__PDF__7a90cf5925a08f35d4a1b930.pdf"
NUPRC_LICENSING_URL = "https://br2025.nuprc.gov.ng/media/od0oa233/winning-reserve-bidders_22july_2026__.pdf"
RAINOIL_URL = "https://www.rainoil.com.ng/"

GAS_COMPANIES = {
    1: ("RENAISSANCE", "Renaissance Africa Energy Company Limited"),
    2: ("SNEPCO", "Shell Nigeria Exploration and Production Company Limited"),
    3: ("CHEVRON", "Chevron Nigeria Limited"),
    4: ("STAR DEEP", "Star Deep Water Petroleum Limited"),
    5: ("SEPNU", "Seplat Energy Producing Nigeria Unlimited"),
    6: ("EEPNL", "Esso Exploration and Production Nigeria Limited"),
    7: ("OANDO", "Oando Energy Resources"),
    8: ("TEPNG", "TotalEnergies EP Nigeria Limited"),
    9: ("TUPNI", "TotalEnergies Upstream Nigeria Limited"),
    10: ("NAE", "Nigerian Agip Exploration Limited"),
    11: ("ANTAN", "Antan Producing Limited"),
    12: ("PAN OCEAN", "Pan Ocean Oil Corporation (Nigeria) Limited"),
    13: ("NEPL", "NNPC Exploration and Production Limited"),
    14: ("ENAGEED", "Enageed Resource Limited"),
    15: ("AMNI", "Amni International Petroleum Development Company Limited"),
    16: ("MONI PULO", "Moni Pulo Limited"),
    17: ("ARADEL", "Aradel Petroleum Development Company Limited"),
    18: ("CONOG", "Continental Oil and Gas Limited"),
    19: ("CONSOLIDATED", "Consolidated Oil Limited"),
    20: ("DUBI", "Dubi Oil Limited"),
    21: ("PLATFORM", "Platform Petroleum Limited"),
    22: ("WALTERSMITH", "Waltersmith Petroman Oil Limited"),
    23: ("MIDWESTERN", "Midwestern Oil and Gas Company Limited"),
    24: ("PILLAR", "Pillar Oil Limited"),
    25: ("GENERAL HYDRO", "General Hydrocarbons Limited"),
    26: ("ENERGIA", "Energia Limited"),
    27: ("BRITTANIA", "Brittania-U Nigeria Limited"),
    28: ("SEPLAT PLC", "Seplat Energy Plc"),
    29: ("ORIENTAL", "Oriental Energy Resources Limited"),
    30: ("SEEPCO", "Sterling Oil Exploration and Energy Production Company Limited"),
    31: ("FRONTIER", "Frontier Oil Limited"),
    32: ("NEWCROSS E&P", "Newcross Exploration and Production Limited"),
    33: ("NEOL", "NNPC EIGHTEEN LIMITED"),
    34: ("UNIVERSAL", "Universal Energy Resources Limited"),
    35: ("NEMBE", "Nembe Exploration and Production Limited"),
    36: ("NETWORK", "Network Exploration and Production Nigeria Limited"),
    37: ("BELEMA", "Belemaoil Producing Limited"),
    38: ("YINKA FOLAWIYO", "Yinka Folawiyo Petroleum Company Limited"),
    39: ("GREEN ENERGY", "Green Energy International Limited"),
    40: ("EXCEL", "Excel Exploration and Production Limited"),
    41: ("MILLENNIUM", "Millennium Oil and Gas Company Limited"),
    42: ("SGORL", "Sterling Global Oil Resources Limited"),
    43: ("CHORUS", "Chorus Energy Limited"),
    44: ("FIRST E&P", "First Exploration and Petroleum Development Company Limited"),
    45: ("ALL GRACE", "All Grace Energy Limited"),
    46: ("HEIRS", "Heirs Energies Limited"),
    47: ("NEWCROSS PETROLEUM", "Newcross Petroleum Limited"),
    48: ("AMALGAMATED", "Amalgamated Oil and Gas Limited"),
    49: ("SIGMUND", "Sigmund Oilfield Limited"),
    50: ("SGEPL", "Sterling Global Exploration and Production Limited"),
    51: ("ORIENT PETROLEUM", "Orient Petroleum Resources Plc"),
    52: ("MULTISUB", "MULTISUB ENERGY LIMITED"),
    53: ("INGENTIA", "Ingentia Energies Limited"),
    54: ("ANATOLIA", "Anatolia Integrated Services Limited"),
    55: ("HALKIN", "Halkin Exploration and Production Limited"),
    56: ("NAPHTHA RESOURCES", "Naphtha Resources Limited"),
    57: ("NUWAY", "Nuway Oaklane Limited"),
    58: ("WAEP", "WAEP"),
    59: ("PGM", "PGM"),
    60: ("EMADEB", "Emadeb Energy Exploration and Production Limited"),
    61: ("KARLMARINE", "Karlmarine Petroleum Services Limited"),
    62: ("EOP", "EOP Energy Limited"),
    63: ("SIRI", "Siri Global Limited"),
    64: ("BAP", "BAP Energy Limited"),
    65: ("PETRALON", "Petralon Energy Limited"),
    66: ("ASHGROVE", "Ashgrove Exploration and Production Limited"),
    67: ("ANOH JV", "Renaissance Africa Energy Company / Seplat Energy Joint Venture (Assa North-Ohaji South)"),
}

OIL_COMPANIES = [
    ("AITEO", "Aiteo Eastern E&P Company Limited"),
    ("AMNI", "Amni International Petroleum Development Company Limited"),
    ("ANATOLIA", "Anatolia Energy Limited"),
    ("ANTAN", "Antan Producing Limited"),
    ("ARADEL", "Aradel Energy Limited"),
    ("ASHGROVE", "Ashgrove Exploration and Production Limited"),
    ("BAP", "BAP Energy Limited"),
    ("BELEMA", "Belemaoil Producing Limited"),
    ("BRITTANIA", "Brittania-U Nigeria Limited"),
    ("CHEVRON", "Chevron Nigeria Limited"),
    ("CHORUS", "Chorus Energy Limited"),
    ("CONOIL", "Conoil Producing Limited"),
    ("CONOG", "Continental Oil and Gas Limited"),
    ("DUBRI", "Dubri Oil Company (Nigeria) Limited"),
    ("ELCREST NAPHTHA JV", "Elcrest - Naphtha JV"),
    ("ELCREST E&P", "Elcrest E&P Nigeria Limited"),
    ("EMADEB", "Emadeb Energy Exploration and Production Limited"),
    ("ENAGEED", "Enageed Resource Limited"),
    ("ENERGIA", "Energia Limited"),
    ("EOP", "EOP Energy Limited"),
    ("EEPNL", "Esso Exploration and Production Nigeria Limited"),
    ("EXCEL", "Excel Exploration and Production Limited"),
    ("FIRST E&P", "First Exploration and Petroleum Development Company Limited"),
    ("FIRST HYDROCARBON", "First Hydrocarbon Nigeria Limited"),
    ("FRONTIER", "Frontier Oil Limited"),
    ("GENERAL HYDRO", "General Hydrocarbons Limited"),
    ("GREEN ENERGY", "Green Energy International Limited"),
    ("HALKIN", "Halkin Exploration and Production Limited"),
    ("HEIRS", "Heirs Energies Limited"),
    ("INGENTIA", "Ingentia Energies Limited"),
    ("MIDWESTERN", "Midwestern Oil and Gas Company Limited"),
    ("MILLENNIUM", "Millennium Oil and Gas Company Limited"),
    ("MONI PULO", "Moni Pulo Limited"),
    ("MULTISUB", "Multisub Energy Limited"),
    ("ND WESTERN", "ND Western Limited"),
    ("NECONDE", "Neconde Energy Limited"),
    ("NETWORK", "Network Exploration and Production Nigeria Limited"),
    ("NEWCROSS E&P", "Newcross Exploration and Production Nigeria Limited"),
    ("NEWCROSS PETROLEUM", "Newcross Petroleum Nigeria Limited"),
    ("NAE", "Nigerian Agip Exploration Limited"),
    ("NEPL", "NNPC Exploration and Production Limited"),
    ("NEOL", "NNPC Eighteen Operating Limited"),
    ("NUWAY", "Nuway Oaklane Limited"),
    ("OANDO", "Oando Energy Resources Limited"),
    ("ORIENTAL", "Oriental Energy Resources Limited"),
    ("PAN OCEAN", "Pan Ocean Oil Corporation (Nigeria) Limited"),
    ("PETRALON", "Petralon Energy Limited"),
    ("PILLAR", "Pillar Oil Limited"),
    ("PLATFORM", "Platform Petroleum Limited"),
    ("RENAISSANCE", "Renaissance Africa Energy Company Limited"),
    ("SEPLAT PLC", "Seplat Energy Plc"),
    ("SEPNU", "Seplat Producing Nigeria Unlimited"),
    ("SNEPCO", "Shell Nigeria Exploration and Production Company Limited"),
    ("SHORELINE", "Shoreline Natural Resources Limited"),
    ("SIGMUND", "Sigmund Oilfield Limited"),
    ("SIRI", "Siri Global Limited"),
    ("STAR DEEP", "Star Deep Water Petroleum Limited"),
    ("SGEPL", "Sterling Global Exploration and Production Limited"),
    ("SGORL", "Sterling Global Oil Resources Limited"),
    ("SEEPCO", "Sterling Oil Exploration and Production Company Limited"),
    ("TEPNG", "TotalEnergies EP Nigeria Limited"),
    ("TUPNI", "TotalEnergies Upstream Nigeria Limited"),
    ("UNIVERSAL", "Universal Energy Limited"),
    ("WALTERSMITH", "Waltersmith Petroman Limited"),
]

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
NUM_RE = re.compile(r"-?[\d,]+(?:\.\d+)?")


def number(token: str):
    if token.strip() in ("", "-", "/-"):
        return None
    value = float(token.replace(",", ""))
    return int(value) if value.is_integer() else value


def write_csv(path: Path, fields: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows({k: row.get(k, "") for k in fields} for row in rows)
    print("wrote", path.relative_to(ROOT), path.stat().st_size)


def build_operator_gas() -> None:
    rows = []
    with pdfplumber.open(RAW / "nuprc_annual_2025.pdf") as pdf:
        for page_no in (29, 30, 31, 32):
            text = pdf.pages[page_no - 1].extract_text() or ""
            for line in text.splitlines():
                match = re.match(r"^\s*(\d{1,2})\s+.*?\b(JV|PSC|MF|SR)\b\s+(.*)$", line)
                if not match:
                    continue
                sn = int(match.group(1))
                contract_type = match.group(2)
                nums = NUM_RE.findall(match.group(3))
                if len(nums) != 7:
                    raise ValueError(f"Gas row {sn} parsed {len(nums)} numbers: {line}")
                if sn not in GAS_COMPANIES:
                    raise ValueError(f"Unknown gas S/N {sn}")
                key, name = GAS_COMPANIES[sn]
                ag, nag, total, utilised, flared, shrinkage, pct = [float(x.replace(",", "")) for x in nums]
                rows.append({
                    "operator_key": key,
                    "operator": name,
                    "contract_type": contract_type,
                    "gas_ag_mmscf": ag,
                    "gas_nag_mmscf": nag,
                    "gas_produced_mmscf": total,
                    "gas_utilised_mmscf": utilised,
                    "flared_mmscf": flared,
                    "shrinkage_mmscf": shrinkage,
                    "pct_flared_reported": pct,
                    "year": 2025,
                    "source_name": "NUPRC 2025 Annual Report",
                    "source_url": NUPRC_ANNUAL_URL,
                    "source_page": f"Table 19 / p.{page_no}",
                })
    rows.sort(key=lambda r: r["operator_key"])
    if len(rows) != 67:
        raise ValueError(f"Expected 67 gas rows, got {len(rows)}")
    write_csv(SEEDS / "nuprc_operator_gas_2025.csv", [
        "operator_key", "operator", "contract_type", "gas_ag_mmscf", "gas_nag_mmscf",
        "gas_produced_mmscf", "gas_utilised_mmscf", "flared_mmscf", "shrinkage_mmscf",
        "pct_flared_reported", "year", "source_name", "source_url", "source_page",
    ], rows)


def build_operator_oil() -> None:
    rows = []
    with pdfplumber.open(RAW / "nuprc_annual_2025.pdf") as pdf:
        for page_no in (20, 21, 22):
            text = pdf.pages[page_no - 1].extract_text() or ""
            for line in text.splitlines():
                match = re.match(r"^(.*?)\b(JV/SR|PSC/SR|JV|PSC|SR)\b\s+(.*)$", line)
                if not match:
                    continue
                tokens = match.group(3).split()
                if not re.search(r"\d", match.group(3)):
                    continue
                if len(tokens) != 6:
                    raise ValueError(f"Oil row parsed {len(tokens)} tokens: {line}")
                index = len(rows)
                if index >= len(OIL_COMPANIES):
                    raise ValueError("More oil rows than expected names")
                key, name = OIL_COMPANIES[index]
                avg_oil, avg_cond, avg_total, cum_oil, cum_cond, cum_total = [number(t) or 0 for t in tokens]
                rows.append({
                    "operator_key": key,
                    "operator": name,
                    "contract_type": match.group(2).strip(),
                    "oil_bpd": avg_oil,
                    "condensate_bpd": avg_cond,
                    "oil_plus_condensate_bpd": avg_total,
                    "oil_bbl": cum_oil,
                    "condensate_bbl": cum_cond,
                    "oil_plus_condensate_bbl": cum_total,
                    "year": 2025,
                    "source_name": "NUPRC 2025 Annual Report",
                    "source_url": NUPRC_ANNUAL_URL,
                    "source_page": f"Table 12 / p.{page_no}",
                })
    if len(rows) != 64:
        raise ValueError(f"Expected 64 oil rows, got {len(rows)}")
    total = sum(r["oil_plus_condensate_bbl"] for r in rows)
    if abs(total - 589_600_527) > 2:
        raise ValueError(f"Oil total mismatch: {total}")
    write_csv(SEEDS / "nuprc_operator_oil_2025.csv", [
        "operator_key", "operator", "contract_type", "oil_bpd", "condensate_bpd",
        "oil_plus_condensate_bpd", "oil_bbl", "condensate_bbl", "oil_plus_condensate_bbl",
        "year", "source_name", "source_url", "source_page",
    ], rows)


def build_monthly_2025() -> None:
    gas_rows = []
    flare_rows = []
    with pdfplumber.open(RAW / "nuprc_annual_2025.pdf") as pdf:
        gas_text = pdf.pages[31].extract_text() or ""
        flare_text = pdf.pages[33].extract_text() or ""
    for line in gas_text.splitlines():
        match = re.match(r"^(January|February|March|April|May|June|July|August|September|October|November|December)\s+([\d,.]+)\s+([\d,.]+)\s+([\d,.]+)\s+([\d,.]+)$", line.strip())
        if not match:
            continue
        month_name, ag, nag, total, daily = match.groups()
        gas_rows.append({
            "month": f"2025-{MONTHS.index(month_name) + 1:02d}",
            "year": 2025,
            "month_name": month_name,
            "gas_ag_mmscf": float(ag.replace(",", "")),
            "gas_nag_mmscf": float(nag.replace(",", "")),
            "gas_produced_mmscf": float(total.replace(",", "")),
            "avg_daily_mmscfd": float(daily.replace(",", "")),
            "source_name": "NUPRC 2025 Annual Report",
            "source_url": NUPRC_ANNUAL_URL,
            "source_page": "Table 20 / p.32",
        })
    for line in flare_text.splitlines():
        match = re.match(r"^(January|February|March|April|May|June|July|August|September|October|November|December)\s+([\d,.]+)\s+([\d,.]+)\s+([\d,.]+)$", line.strip())
        if not match:
            continue
        month_name, total, flared, pct = match.groups()
        flare_rows.append({
            "month": f"2025-{MONTHS.index(month_name) + 1:02d}",
            "year": 2025,
            "month_name": month_name,
            "gas_produced_mmscf": float(total.replace(",", "")),
            "flared_mmscf": float(flared.replace(",", "")),
            "pct_flared": float(pct.replace(",", "")),
            "source_name": "NUPRC 2025 Annual Report",
            "source_url": NUPRC_ANNUAL_URL,
            "source_page": "Table 23 / p.34",
        })
    if len(gas_rows) != 12 or len(flare_rows) != 12:
        raise ValueError(f"Monthly rows: gas={len(gas_rows)} flare={len(flare_rows)}")
    write_csv(SEEDS / "nuprc_gas_monthly_2025.csv", [
        "month", "year", "month_name", "gas_ag_mmscf", "gas_nag_mmscf",
        "gas_produced_mmscf", "avg_daily_mmscfd", "source_name", "source_url", "source_page",
    ], gas_rows)
    write_csv(SEEDS / "nuprc_flare_monthly_2025.csv", [
        "month", "year", "month_name", "gas_produced_mmscf", "flared_mmscf", "pct_flared",
        "source_name", "source_url", "source_page",
    ], flare_rows)


def build_watchlist() -> None:
    rows = [{
        "company": "Rainoil Limited",
        "operator_key": "RAINOIL",
        "segment": "Downstream oil and gas: retail, bulk storage, logistics and LPG",
        "upstream_gas_2025": "Not listed in NUPRC 2025 Table 19 (67 gas companies)",
        "upstream_oil_2025": "Not listed in NUPRC 2025 Table 12 (producing companies)",
        "neiti_2024_record": "No Rainoil record in the NEITI 2024 audit",
        "licensing_2025_status": "Reserve bidder for PPL 2A50 (rank 3) and PPL 2A51 (rank 4), NUPRC 2025 licensing round",
        "public_profile": "Over 200 retail outlets; 150 million litres of storage across Oghara, Calabar and Ijegun; 8,000 MT LPG storage; 10 new LPG retail outlets in H1 2025.",
        "source_name": "NUPRC 2025 licensing round: winning and reserve bidders",
        "source_url": NUPRC_LICENSING_URL,
        "secondary_source_name": "Rainoil Limited company website",
        "secondary_source_url": RAINOIL_URL,
        "source_page": "p.3",
    }]
    write_csv(SEEDS / "nigeria_company_watchlist.csv", [
        "company", "operator_key", "segment", "upstream_gas_2025", "upstream_oil_2025",
        "neiti_2024_record", "licensing_2025_status", "public_profile", "source_name",
        "source_url", "secondary_source_name", "secondary_source_url", "source_page",
    ], rows)


def build_nigeria_2025_seeds() -> None:
    build_operator_gas()
    build_operator_oil()
    build_monthly_2025()
    build_watchlist()


if __name__ == "__main__":
    build_nigeria_2025_seeds()
