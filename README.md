# PetroTrace

Live dashboard: [petrotrace.vercel.app](https://petrotrace.vercel.app)

I built PetroTrace to turn Nigeria's public oil and gas records into a clear operator-level view of gas flaring. The public demo shows the newest published 2025 company data, matches each company's flaring to its oil and condensate production, and keeps every missing value visible. The paid version is free for now as a pilot so oil and gas companies can use it first.

## Why I rebuilt it

The first version was a country-level checker. It could tell you that two published totals disagreed. It could not tell a company where it stands, who flares hardest per barrel, or where the next reduction would matter most.

This rebuild starts from the operator. I parse the current NUPRC 2025 Annual Report, the NEITI 2024 audit, the NOSDRA Gas Flare Tracker and the other files in the source manifest. I match 67 gas-reporting companies to 64 oil-producing companies with stable operator keys. Then I test the totals and publish a dashboard that a company can actually use.

## What the public demo shows

These numbers come from the 17 December 2026 build. Every figure has a source row in the dashboard and a matching value in the exported data.

- **Current year:** The newest NEITI audit is 2024. NEITI published it on 15 December 2026. There is no NEITI 2025 audit yet. Current company-level 2025 figures come from the NUPRC 2025 Annual Report. I use NEITI 2024 as the audited 2024 benchmark and for year-on-year change. The dashboard states this boundary plainly.
- **National picture, 2025:** 67 gas companies produced 2,727,130.8 MMscf (2,727.1 Bscf) of gas. They flared 216,257 MMscf (216.26 Bscf), or 7.93% of gas produced. Oil and condensate production was 589,600,526 barrels. National flare intensity is 10.39 m³ per barrel.
- **NEPL leads:** NEPL flared 56.94 Bscf, or 26.33% of national flaring. It flared 19.49% of its own gas. Its intensity is 35.98 m³/bbl, or 3.5 times the national average. That is 40.5 Bscf above what its oil volume would flare at the national average.
- **Concentration:** The top five companies account for 62.8% of national flaring: NEPL, SEPNU, Renaissance, Chevron and Antan. SEPNU is second with 32.92 Bscf. Renaissance flared 19.82 Bscf, Chevron 13.76 Bscf and Antan 12.36 Bscf.
- **Intensity gap:** Producers above the national intensity average flared 86.7 Bscf more than they would at 10.39 m³/bbl. Antan flared 64.47% of its own gas at 98.81 m³/bbl. General Hydrocarbons flared 99.69% of its gas at 252.67 m³/bbl. SEPNU flared at 15.98 m³/bbl.
- **Direction of travel:** From NEITI 2024 to NUPRC 2025, gas production rose 8.8%, from 2,505,533.45 MMscf to 2,727,130.8 MMscf. Flaring rose 13.5%, from 190.55 Bscf to 216.26 Bscf. The share of gas flared rose from 7.61% to 7.93%.
- **Monthly trend:** The NUPRC 2025 report gives monthly gas production and flaring for January to December 2025. The NOSDRA Gas Flare Tracker gives state-level monthly flared gas through May 2026. The latest tracker month is May 2026 with 0.632 bcm across 9 reporting states. The tracker is separate from the company table.
- **External context:** The World Bank satellite tracker estimates 6.60 bcm of flaring for Nigeria in 2025, up from 6.11 bcm in 2024. That is a different measurement boundary from operator filings.

## What is inside the dashboard

- Four findings a company can act on.
- Operator ranking with five measures: gas flared, share of national flaring, flare intensity, flared percentage of own gas, and excess above the national average. Filter by top 15, all flaring gas companies, matched gas and oil companies, oil producers or zero-flaring gas companies.
- Ranking rows are direct links. Selecting a company opens its 2025 profile with eight figures, the gap calculation and the source tables. A company selector also lets you jump straight to any of the 76 records.
- Full 76-record operator register with search, filter, six sort options and pagination. Selecting a company in the register updates the same profile. The operator table can be downloaded as a clean CSV file, and the full analysis can be downloaded as a branded PDF report.
- Interactive monthly charts for 2025 gas production, flaring and flared share, plus the latest state-level tracker trend. Charts respond to pointer, touch and keyboard and show a readout for each month.
- Method notes and a source list with the SHA-256 hash and file size of each of the 11 source files.
- The page is a flat analyst view. It shows no raw JSON link. It loads the generated data file behind the scenes. The register has a PDF report download and a CSV data download.

## Data engineering

I download the raw files, build reproducible seed tables from the published PDFs and data files, load a DuckDB warehouse with dbt, test exact totals, and export the result to `dashboard/data.json`, the branded operator records PDF `dashboard/petrotrace-operator-records-2025.pdf` and the branded Excel workbook `dashboard/petrotrace-operator-records-2025.xlsx`.

The 2025 operator gap build covers 76 unique operator keys: 67 in the gas table, 64 in the oil table and 55 matched across both. Twelve gas reporters have no 2025 oil figure in NUPRC Table 12. Nine oil producers have no 2025 gas row in Table 19. Those fields stay blank.

For each matched company I calculate:

- flare intensity = flared gas in m³ / oil plus condensate in barrels
- share of national flaring = company flaring / sum of the 67 rounded gas rows
- excess above national average = max(0, company flaring - company oil volume × national average intensity)

The 67 rounded gas rows add to 216,256 MMscf against a published Table 19 total of 216,257.7 MMscf. The 1.7 MMscf difference is a rounding gap. The national headline uses the published monthly total. Operator shares use the rounded company sum. Missing values stay `null` and show as `Not published`; they never become zero.

## What is inside the repo

```text
api/                  FastAPI JSON service
dashboard/            Static dashboard, script, styles, logo, data.json and the generated PDF report
data/processed/       Exported marts as CSV
data/source_manifest.json
dbt/models/staging/   Source cleanup views
dbt/models/marts/     Reconciliation, operator gap and related marts
dbt/seeds/            Reproducible seed CSVs built from raw files
dbt/tests/            Singular dbt tests
docs/                 Method and source notes
src/petrotrace/       Download, parser, seed builder and export script
tests/                API tests
```

The raw downloads are not committed. `data/source_manifest.json` records every source URL, file name, size and SHA-256 hash. Run the download step to fetch the exact files again.

## Run it locally

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt

# 1. Download the source files and build the seed CSVs
PYTHONPATH=src python3 -m petrotrace.pipeline --download

# 2. Build and test the DuckDB warehouse
dbt build --profiles-dir . --project-dir .

# 3. Export processed CSVs, dashboard/data.json and the PDF report
PYTHONPATH=src python3 -m petrotrace.export

# 4. Run the API
uvicorn api.main:app --host 127.0.0.1 --port 8000

# 5. Serve the dashboard in another terminal
python3 -m http.server 8080 --directory dashboard
```

Open `http://127.0.0.1:8080` for the dashboard and `http://127.0.0.1:8000/docs` for the API. The dashboard loads `dashboard/data.json` directly, so it also works as a static folder.

`make all` runs the download, seed build, dbt build, export and API tests in order. `make test` runs the API tests.

## API

The API reads the same `dashboard/data.json` that the dashboard loads. Every endpoint returns JSON with the build time.

| Endpoint | What it returns |
| --- | --- |
| `GET /api/health` | Build status and build time |
| `GET /api/summary` | Row counts, 2025 totals and context metrics |
| `GET /api/reconciliation?country=Nigeria&year=2024` | Country-year production and flaring comparison |
| `GET /api/quality?severity=HIGH` | Open quality issues, filterable by severity or type |
| `GET /api/company-scorecard?country=Nigeria` | Company disclosure scores |
| `GET /api/nigeria/operators` | NEITI 2024 operator flaring table |
| `GET /api/nigeria/operator-gap` | 2025 operator gas, oil, flaring and gap calculations |
| `GET /api/nigeria/monthly` | 2025 monthly gas production and flaring |
| `GET /api/nigeria/flare-latest` | Latest state flare records |
| `GET /api/nigeria/spills` | Monthly spill counts and recent operator records |
| `GET /api/sources` | Source file manifest with URLs and hashes |

## Tests I ran

On 17 December 2026:

- `dbt build --profiles-dir . --project-dir .`: 57 of 57 checks passed. That includes 14 seeds, 28 models and 15 data tests. The build checks exact totals for the 2025 NUPRC gas and oil tables, unique operator keys, non-negative flaring, accepted disclosure scores and that Russia stays `HOLD`.
- `PYTHONPATH=src:. python3 -m pytest -q`: 4 API tests passed.
- Dashboard checks in Chromium: all five ranking measures, all five operator sets, ranking-row selection, company selector on matched, gas-only, oil-only and zero-flaring profiles, all three trend measures, pointer hover and keyboard arrows on the charts, register search, filter, six sorts, pagination across 8 pages, table-row selection, CSV download, PDF report download, mobile menu and mobile selection. The CSV had 77 lines (header plus 76 records) and readable column names. The PDF report downloaded on desktop and mobile. It has 7 pages, the PetroTrace logo, findings, method, top 15, all 76 records and sources. No console errors.
- Width checks at 360, 390, 768, 1024 and 1440 px: no page overflow and no table overflow. No console errors.
- axe-core WCAG 2.0 and 2.1 A/AA scan at 390 and 1440 px: 0 violations.

I did not deploy the API yet. I have not had an outside reviewer check the data model.

## Limits

- NEITI has not published a 2025 audit. The 2025 operator numbers are from NUPRC and are not independently audited in the same way as NEITI's 2024 report.
- The public export covers upstream operators. Downstream refineries, depots and retailers need separate sources and are not in this build.
- Company names differ across tables. Matching uses operator keys and manual checks. A name that did not match stays as a one-sided row instead of being forced together.
- The state Gas Flare Tracker only lists states with a record. I do not treat missing states as zero.
- World Bank satellite estimates use a different boundary from operator filings. I show both and do not label the difference as under-reporting without checking boundaries first.
- Raw files are not stored in Git. The manifest records the hash of each file I downloaded.
- The public demo stops at the 2025 operator baseline. It does not model field-level assets, flare capture costs or operator-supplied production data. That is the work of a paid pilot.

## What I want to add next

1. A scheduled refresh that compares new file hashes with the last build and opens a quality issue when a source changes quietly.
2. A paid workspace for companies to track their own assets, compare against the national benchmark, and model flare capture options.
3. A source-by-source PDF parser test set so the NUPRC and NEITI extraction can be checked without opening files by hand.
4. An outside review of the operator matching and boundary choices with someone who works in upstream reporting.

## Contact

I am Awoyo Emmanuel Ifeoluwa. I built this to make public oil and gas records easier to check.

- GitHub: [@Ifenuel](https://github.com/Ifenuel)
- LinkedIn: [awoyo-emmanuel-04096b190](https://www.linkedin.com/in/awoyo-emmanuel-04096b190)
