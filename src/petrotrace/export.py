"""Export warehouse marts to CSV and the public dashboard JSON."""
from __future__ import annotations
import csv, json
from datetime import datetime, timezone
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "data" / "petrotrace.duckdb"
OUT = ROOT / "data" / "processed"
DASH = ROOT / "dashboard"
MANIFEST = ROOT / "data" / "source_manifest.json"

EXPORTS = {
    "reconciliation": "select * from main.mart_reconciliation_country_annual order by country, year",
    "flare_annual": "select * from main.mart_country_flare_annual order by country, year",
    "quality_issues": "select * from main.mart_data_quality_issues",
    "nigeria_operator_flares": "select * from main.mart_nigeria_operator_flares_2024 order by flared_mmscf desc",
    "nigeria_flare_states_latest": "select * from main.mart_nigeria_flare_state_latest",
    "nigeria_flare_state_ranking": "select * from main.mart_nigeria_flare_state_ranking order by rank_latest",
    "nigeria_flare_monthly": "select * from main.mart_nigeria_flare_monthly order by month",
    "nigeria_spills_monthly": "select * from main.mart_nigeria_spills_recent order by month",
    "nigeria_operator_spills_recent": "select * from main.mart_nigeria_operator_spills_recent order by year desc, estimated_quantity desc",
    "company_scorecard": "select * from main.mart_company_scorecard order by country, disclosure_score_pct desc, company",
    "context_metrics": "select * from main.mart_context_metrics",
    "operator_gap_2025": "select * from main.mart_nigeria_operator_gap_2025 order by flared_mmscf desc nulls last, operator",
    "monthly_2025": "select * from main.mart_nigeria_monthly_flare_2025 order by month",
}

def rows(con, sql):
    cur = con.execute(sql)
    cols = [d[0] for d in cur.description]
    data = []
    for r in cur.fetchall():
        row = {}
        for k, v in zip(cols, r):
            if hasattr(v, "isoformat"):
                v = v.isoformat()
            row[k] = v
        data.append(row)
    return data

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB), read_only=True)
    all_data = {}
    for name, sql in EXPORTS.items():
        data = rows(con, sql)
        all_data[name] = data
        path = OUT / f"{name}.csv"
        if data:
            with path.open("w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=list(data[0].keys()))
                w.writeheader(); w.writerows(data)
        print("exported", name, len(data))
    summary_row = rows(con, """
        select
          (select count(*) from main.mart_reconciliation_country_annual) as country_year_rows,
          (select count(distinct country) from main.mart_reconciliation_country_annual) as countries,
          (select count(*) from main.mart_data_quality_issues) as quality_issues,
          (select count(*) from main.mart_data_quality_issues where severity = 'HIGH') as high_issues,
          (select count(*) from main.mart_company_scorecard) as companies,
          (select max(month) from main.mart_nigeria_flare_state_latest) as latest_nigeria_flare_month,
          (select max(year) from main.mart_country_flare_annual) as latest_flare_year
    """)[0]
    n25 = rows(con, """
        select
          count(*) as total_operators,
          count(*) filter (where in_gas_table) as gas_companies,
          count(*) filter (where in_oil_table) as oil_companies,
          count(*) filter (where in_gas_table and in_oil_table) as matched_operators,
          count(*) filter (where in_gas_table and not in_oil_table) as gas_only_operators,
          count(*) filter (where in_oil_table and not in_gas_table) as oil_only_operators,
          count(*) filter (where in_gas_table and coalesce(flared_mmscf, 0) > 0) as flaring_companies,
          round(sum(gas_produced_mmscf), 1) as gas_produced_mmscf,
          round(sum(flared_mmscf), 1) as flared_mmscf,
          round(sum(oil_plus_condensate_bbl), 0) as oil_plus_condensate_bbl,
          round(max(national_avg_intensity_m3_per_bbl), 2) as national_intensity_m3_per_bbl,
          round(sum(excess_mmscf_above_national_avg), 0) as excess_mmscf_above_national_avg,
          (select round(sum(flared_mmscf) * 100.0 / (select sum(flared_mmscf) from main.mart_nigeria_operator_gap_2025 where in_gas_table), 1)
             from (select flared_mmscf from main.mart_nigeria_operator_gap_2025 where in_gas_table order by flared_mmscf desc limit 5)) as top5_share_pct
        from main.mart_nigeria_operator_gap_2025
    """)[0]
    monthly = rows(con, """
        select
          round(sum(gas_produced_mmscf), 1) as gas_produced_mmscf,
          sum(flared_mmscf) as flared_mmscf,
          round(sum(flared_mmscf) * 100.0 / sum(gas_produced_mmscf), 2) as pct_flared,
          max(month) as latest_month
        from main.mart_nigeria_monthly_flare_2025
    """)[0]
    nepl = rows(con, "select operator_key, round(flared_mmscf / 1000.0, 2) as flared_bscf, round(flared_mmscf * 100.0 / 216257.7, 2) as share_pct, pct_of_own_gas_flared, round(flare_intensity_m3_per_bbl, 2) as intensity, round(excess_mmscf_above_national_avg / 1000.0, 2) as excess_bscf from main.mart_nigeria_operator_gap_2025 where operator_key = 'NEPL'")[0]
    wb = rows(con, "select year, round(flare_bcm, 2) as flare_bcm, round(flaring_intensity_m3_per_bbl, 2) as intensity_m3_per_bbl, round(oil_production_kbd, 0) as oil_kbd from main.mart_country_flare_annual where country = 'Nigeria' and year in (2024, 2025) order by year")
    wb_by_year = {int(r["year"]): r for r in wb}
    context = {r["metric"]: r for r in all_data["context_metrics"]}
    iea_reported = context.get("iea_company_reported_flaring_bcm", {}).get("value")
    iea_assessed = context.get("iea_assessed_companies", {}).get("value")
    iea_reporting = context.get("iea_companies_reporting_flaring", {}).get("value")
    neiti_flared_2024 = context.get("neiti_gas_flared_bscf", {}).get("value")
    neiti_gas_2024 = context.get("neiti_gas_production_mmscf", {}).get("value")
    spill_row = rows(con, "select count(*) as spill_months, sum(spill_count) as spill_reports, sum(missing_quantity) as spill_missing_quantity, sum(missing_coordinates) as spill_missing_coordinates from main.mart_nigeria_spills_recent")[0]
    flaring_growth = round((monthly["flared_mmscf"] / (neiti_flared_2024 * 1000) - 1) * 100, 1) if neiti_flared_2024 else None
    gas_growth = round((monthly["gas_produced_mmscf"] / neiti_gas_2024 - 1) * 100, 1) if neiti_gas_2024 else None
    summary = {
        **summary_row,
        **spill_row,
        "operator_year": 2025,
        "total_operators": n25["total_operators"],
        "gas_companies": n25["gas_companies"],
        "oil_companies": n25["oil_companies"],
        "matched_operators": n25["matched_operators"],
        "gas_only_operators": n25["gas_only_operators"],
        "oil_only_operators": n25["oil_only_operators"],
        "flaring_companies": n25["flaring_companies"],
        "gas_produced_mmscf": monthly["gas_produced_mmscf"],
        "gas_produced_bscf": round(monthly["gas_produced_mmscf"] / 1000, 1),
        "flared_mmscf": monthly["flared_mmscf"],
        "flared_bscf": round(monthly["flared_mmscf"] / 1000, 2),
        "pct_flared": monthly["pct_flared"],
        "oil_plus_condensate_bbl": n25["oil_plus_condensate_bbl"],
        "national_intensity_m3_per_bbl": n25["national_intensity_m3_per_bbl"],
        "top5_share_pct": n25["top5_share_pct"],
        "excess_mmscf_above_national_avg": n25["excess_mmscf_above_national_avg"],
        "excess_bscf_above_national_avg": round((n25["excess_mmscf_above_national_avg"] or 0) / 1000, 1),
        "nepl_flared_bscf": nepl["flared_bscf"],
        "nepl_share_pct": nepl["share_pct"],
        "nepl_pct_own_gas_flared": nepl["pct_of_own_gas_flared"],
        "nepl_intensity_m3_per_bbl": nepl["intensity"],
        "nepl_excess_bscf": nepl["excess_bscf"],
        "neiti_audit_year": 2024,
        "neiti_published": "2026-12-15",
        "neiti_flared_bscf_2024": neiti_flared_2024,
        "neiti_gas_production_mmscf_2024": neiti_gas_2024,
        "pct_flared_2024": round(neiti_flared_2024 * 1000 / neiti_gas_2024 * 100, 2) if neiti_flared_2024 and neiti_gas_2024 else None,
        "flaring_growth_2024_2025_pct": flaring_growth,
        "gas_production_growth_2024_2025_pct": gas_growth,
        "world_bank_flare_2024_bcm": wb_by_year.get(2024, {}).get("flare_bcm"),
        "world_bank_flare_2025_bcm": wb_by_year.get(2025, {}).get("flare_bcm"),
        "world_bank_intensity_2025": wb_by_year.get(2025, {}).get("intensity_m3_per_bbl"),
        "latest_tracker_month": all_data["nigeria_flare_monthly"][-1]["month"] if all_data["nigeria_flare_monthly"] else None,
        "neiti_reported_flaring_bscf": neiti_flared_2024,
        "neiti_unresolved_revenue_usd_bn": context.get("neiti_unresolved_revenue_discrepancy_usd_bn", {}).get("value"),
        "iea_assessed_companies": iea_assessed,
        "iea_reporting_companies": iea_reporting,
        "iea_reported_share_of_global_flaring_pct": round(iea_reported / 167 * 100, 1) if iea_reported else None,
        "global_flaring_2025_bcm": 167,
    }
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    sources = [{"publisher": m["publisher"], "title": m["title"], "url": m["url"], "sha256": m["sha256"], "bytes": m["bytes"]} for m in manifest]
    dashboard = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "summary": summary,
        **all_data,
        "sources": sources,
    }
    (DASH / "data.json").write_text(json.dumps(dashboard, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print("wrote dashboard/data.json", (DASH / "data.json").stat().st_size)
    from .report import build_report
    from .sheet import build_sheet_workbook
    build_report(dashboard)
    build_sheet_workbook(dashboard)

if __name__ == "__main__":
    main()
