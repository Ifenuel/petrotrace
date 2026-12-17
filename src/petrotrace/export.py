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
    "nigeria_flare_monthly": "select * from main.mart_nigeria_flare_monthly order by month",
    "nigeria_spills_monthly": "select * from main.mart_nigeria_spills_recent order by month",
    "nigeria_operator_spills_recent": "select * from main.mart_nigeria_operator_spills_recent order by year desc, estimated_quantity desc",
    "company_scorecard": "select * from main.mart_company_scorecard order by country, disclosure_score_pct desc, company",
    "context_metrics": "select * from main.mart_context_metrics",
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
    # Extra metrics and summaries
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
    context = {r["metric"]: r for r in all_data["context_metrics"]}
    iea_reported = context.get("iea_company_reported_flaring_bcm", {}).get("value")
    iea_assessed = context.get("iea_assessed_companies", {}).get("value")
    iea_reporting = context.get("iea_companies_reporting_flaring", {}).get("value")
    spill_row = rows(con, "select count(*) as spill_months, sum(spill_count) as spill_reports, sum(missing_quantity) as spill_missing_quantity, sum(missing_coordinates) as spill_missing_coordinates from main.mart_nigeria_spills_recent")[0]
    summary = {
        **summary_row,
        **spill_row,
        "neiti_reported_flaring_bscf": context.get("neiti_gas_flared_bscf", {}).get("value"),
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

if __name__ == "__main__":
    main()
