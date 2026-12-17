# PetroTrace

Live dashboard: [petrotrace.vercel.app](https://petrotrace.vercel.app)

PetroTrace is a public-data view of gas flaring by upstream oil and gas operators in Nigeria. I built it to turn the published government tables into one clear operator-level record: how much gas a company produced, how much it flared, how hard it flared per barrel of oil, and how far it sits above the national average. Every figure links to its source table.

The first version was a country-level checker. It could show where two published totals disagreed, but it could not tell a company where it stands or who flares hardest per barrel. This build starts from the operator. It uses the NUPRC 2025 Annual Report, the NEITI 2024 Oil and Gas Audit, the NOSDRA Gas Flare Tracker and the other files in the source list. The paid version is free for now as a pilot for oil and gas companies.

## 2025 at a glance

| Measure | 2025 value | Source |
| --- | --- | --- |
| Gas produced, 67 operators | 2,727.1 Bscf | NUPRC 2025 Annual Report, Table 19 |
| Gas flared | 216.26 Bscf | NUPRC 2025 Annual Report, Table 19 |
| Share of gas flared | 7.93% | NUPRC 2025 Annual Report, Tables 19 and 20 |
| Oil and condensate produced, 64 operators | 589.6 million barrels | NUPRC 2025 Annual Report, Table 12 |
| National flare intensity | 10.39 m³ per barrel | Calculated from Tables 12 and 19 |
| Excess flaring above the national average | 86.7 Bscf | Calculated from Tables 12 and 19 |

## What the data shows

- **NEPL leads.** NEPL flared 56.94 Bscf, or 26.33% of national flaring. It flared 19.49% of its own gas. Its intensity is 35.98 m³/bbl, or 3.5 times the national average. That is 40.5 Bscf above what its oil volume would flare at the national average.
- **Flaring is concentrated.** The top five operators account for 62.8% of national flaring: NEPL, SEPNU, Renaissance, Chevron and Antan. SEPNU is second with 32.92 Bscf. Renaissance flared 19.82 Bscf, Chevron 13.76 Bscf and Antan 12.36 Bscf.
- **Some smaller producers flare most of their gas.** Antan flared 64.47% of its gas at 98.81 m³/bbl. General Hydrocarbons flared 99.69% of its gas at 252.67 m³/bbl. SEPNU flared at 15.98 m³/bbl.
- **Flaring grew faster than production.** From 2024 to 2025, gas production rose 8.8%, from 2,505,533.45 MMscf to 2,727,130.8 MMscf. Flaring rose 13.5%, from 190.55 Bscf to 216.26 Bscf. The share of gas flared rose from 7.61% to 7.93%.
- **The latest tracker month is May 2026.** The NOSDRA Gas Flare Tracker reports 0.632 bcm flared across 9 states for that month. It is state-level data and does not name a company. I show it as a separate monthly trend and keep it out of the operator table.
- **States flare in three places.** In May 2026, Rivers (0.241 bcm, 38.1%), Delta (0.214 bcm, 33.9%) and Bayelsa (0.096 bcm, 15.2%) account for 87.2% of tracked flaring across 9 reporting states. Over the last 12 months, Delta leads with 1.878 bcm (32.25%), just ahead of Rivers at 1.726 bcm (29.65%).

## How I built the 2025 view

I start from the published tables. I keep each value and each blank as the source prints it, match companies with a stable key, check the totals against the report, and publish one clean dataset to the page and the API.

1. **Collect and fingerprint each source file.** I download each official file: the NUPRC 2025 Annual Report (Nov 2026), the NEITI 2024 Oil and Gas Audit (published 15 Dec 2026), the NOSDRA Gas Flare Tracker, and the other files in the source list. I record a SHA-256 hash for every file, so anyone can confirm I worked from the same copy.
2. **Read the published operator tables.** Table 19 gives gas produced, gas used and gas flared for 67 operators. Table 12 gives oil and condensate production for 64 operators. I read both tables from the PDF line by line, then check the row counts and totals against the published report.
3. **Match the operators and measure the gap.** I give each operator one stable key and match the two tables. 55 operators appear in both. For each matched operator I calculate flare intensity, share of national flaring, and excess above the national average intensity. An operator that appears in only one table stays visible, with the missing fields left blank.
4. **Check the totals, then publish.** Before release I check the data against the published report: total gas produced, total gas flared, non-negative flaring, and one unique record for each operator. The page, the downloads and the API all read the same verified dataset.

### Operator matching

The union of the two tables has 76 operator keys: 67 in the gas table, 64 in the oil table and 55 matched across both. Twelve gas reporters have no 2025 oil figure in Table 12. Nine oil producers have no 2025 gas row in Table 19. Those fields stay blank and show as `Not published`. I do not fill a missing value with zero.

### Calculations

- Flare intensity = flared gas in m³ / oil plus condensate in barrels.
- Share of national flaring = company flaring / sum of the 67 rounded gas rows.
- Excess above national average = max(0, company flaring − company oil volume × national average intensity).

### Rounding

The 67 rounded gas rows add to 216,256 MMscf. The published total in Table 19 is 216,257.7 MMscf, a rounding difference of 1.7 MMscf. The national headline uses the published monthly total. Operator shares use the sum of the rounded rows.

### Current year boundary

The newest NEITI audit is 2024. NEITI published it on 15 December 2026 and it covers 1 January to 31 December 2024. There is no NEITI 2025 audit yet. Current operator-level 2025 figures come from the NUPRC 2025 Annual Report. I use NEITI 2024 for the audited 2024 benchmark and for year-on-year change, and I do not relabel 2024 data as 2025.

### External context

The World Bank satellite tracker estimates 6.60 bcm of flaring for Nigeria in 2025, up from 6.11 bcm in 2024. That estimate uses a different measurement boundary from operator filings, so I show it as context and do not treat the difference as under-reporting.

## Dashboard and downloads

- **Findings:** four patterns a company can act on, each with its source tables.
- **Operator gap:** ranking by gas flared, share of national flaring, flare intensity, share of own gas flared, or excess above the national average. Filter by top 15 flarers, all flaring gas operators, matched gas and oil companies, all oil producers, or zero-flaring gas operators.
- **Company profile:** choosing an operator opens its 2025 record with eight figures, the gap calculation and the source tables. A company selector jumps straight to any of the 76 records.
- **Register:** all 76 records with search, filter, six sort options and pagination across 8 pages.
- **Monthly trend:** NUPRC monthly gas production, flaring and flared share for 2025, plus the separate NOSDRA state-level tracker through May 2026. Charts work with pointer, touch and keyboard and show a readout for each month.
- **State flare ranking:** the Gas Flare Tracker state file ranked for the latest month (May 2026) and for the last 12 months. Each state shows flared volume, share of tracked flaring, and change against the previous period.
- **Compare operators:** pick two or three operators and line up nine 2025 measures side by side: gas produced, gas flared, share of national flaring, flared share of own gas, flare intensity, excess above the national average, oil and condensate, and both ranks.
- **Method and sources:** the method and data notes shown on the page, and the full source list with the URL, byte size and SHA-256 hash of each of the 11 source files.
- **Downloads:** the operator records PDF (`petrotrace-operator-records-2025.pdf`, 3 pages with the PetroTrace logo, summary strip, all 76 records, notes and sources), the branded Excel workbook (`petrotrace-operator-records-2025.xlsx`, logo header, styled table with filters and a notes sheet), and a raw CSV of the 76 records.

The page is a static dashboard. It shows no raw JSON link and loads the generated data file behind the scenes.

## Inside the repo

```text
api/                  FastAPI JSON service
dashboard/            Static dashboard, script, styles, logo, data.json, operator records PDF and Excel workbook
dashboard/api/        Public JSON API as Vercel Python functions (standard library only)
data/processed/       Exported marts as CSV
data/source_manifest.json
dbt/models/staging/   Source cleanup views
dbt/models/marts/     Reconciliation, operator gap and related marts
dbt/seeds/            Reproducible seed CSVs built from raw files
dbt/tests/            Singular dbt tests
docs/                 Method and source notes
src/petrotrace/       Download, parser, seed builder, report, workbook and export scripts
tests/                API tests
```

Raw downloads are not committed. `data/source_manifest.json` records every source URL, file name, byte size and SHA-256 hash. The download step fetches the exact files again.

## Run it locally

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt

# 1. Download the source files and build the seed CSVs
PYTHONPATH=src python3 -m petrotrace.pipeline --download

# 2. Build and test the DuckDB warehouse
dbt build --profiles-dir . --project-dir .

# 3. Export processed CSVs, dashboard/data.json, the PDF report and the Excel workbook
PYTHONPATH=src python3 -m petrotrace.export

# 4. Run the API
uvicorn api.main:app --host 127.0.0.1 --port 8000

# 5. Serve the dashboard in another terminal
python3 -m http.server 8080 --directory dashboard
```

Open `http://127.0.0.1:8080` for the dashboard and `http://127.0.0.1:8000/docs` for the API. The dashboard loads `dashboard/data.json` directly, so it also works as a static folder.

`make all` runs the download, seed build, dbt build, export and API tests in order. `make test` runs the API tests.

## API

The public API runs at `https://petrotrace.vercel.app`. It reads the same `dashboard/data.json` that the dashboard loads. Every endpoint returns JSON with the build time, sends `Access-Control-Allow-Origin: *`, and needs no key.

| Endpoint | What it returns |
| --- | --- |
| `GET /api` | Health status and the endpoint list |
| `GET /api/health` | Build status and build time |
| `GET /api/summary` | Row counts, 2025 totals and context metrics |
| `GET /api/reconciliation?country=Nigeria&year=2024` | Country-year production and flaring comparison |
| `GET /api/quality?severity=HIGH` | Open quality issues, filterable by severity or type |
| `GET /api/company-scorecard?country=Nigeria` | Company disclosure scores |
| `GET /api/nigeria/operators` | NEITI 2024 operator flaring table |
| `GET /api/nigeria/operator-gap` | 2025 operator gas, oil, flaring and gap calculations |
| `GET /api/nigeria/monthly` | 2025 monthly gas production and flaring |
| `GET /api/nigeria/flare-latest` | Latest state flare records |
| `GET /api/nigeria/state-ranking` | State flare ranking for the latest month and the last 12 months |
| `GET /api/nigeria/spills` | Monthly spill counts and recent operator records |
| `GET /api/sources` | Source file manifest with URLs and hashes |

The live API is a set of Vercel Python functions in `dashboard/api/`. They use only the Python standard library and read `dashboard/data.json` at runtime. The local FastAPI service in `api/main.py` serves the same endpoints from the same file.

## Checks I ran

On 17 December 2026:

- `dbt build --profiles-dir . --project-dir .`: 59 of 59 checks passed. That includes 14 seeds, 29 models and 16 data tests. The build checks exact totals for the 2025 NUPRC gas and oil tables, unique operator keys, non-negative flaring, accepted disclosure scores, one row per state in the state ranking and that Russia stays `HOLD`.
- `PYTHONPATH=src:. python3 -m pytest -q`: 5 API tests passed.
- Dashboard checks in Chromium: all five ranking measures, all five operator sets, ranking-row selection, company selector on matched, gas-only, oil-only and zero-flaring profiles, all three trend measures, pointer hover and keyboard arrows on the charts, register search, filter, six sorts, pagination across 8 pages, table-row selection, downloads and mobile menu. The state ranking switches between the latest month and the last 12 months. The comparison table lines up three operators, swaps a repeated pick, and drops to two columns when Operator C is set to None. The raw CSV has 77 lines (header plus 76 records). The PDF and Excel workbook download on desktop and mobile. No console errors.
- Width checks at 360, 390, 768, 1024 and 1440 px: no page overflow. The comparison table scrolls inside its own shell at 390 px. No console errors.
- axe-core WCAG 2.0 and 2.1 A/AA scan at 390 and 1440 px: 0 violations.
- Live API checks on `https://petrotrace.vercel.app`: all 12 endpoints returned 200 with JSON and `Access-Control-Allow-Origin: *`. `/api/nigeria/state-ranking` returned 9 states and `/api/nigeria/operator-gap` returned 76 records.

I have not had an outside reviewer check the data model.

## Limits

- NEITI has not published a 2025 audit. The 2025 operator numbers come from NUPRC and are not independently audited in the same way as NEITI's 2024 report.
- The public export covers upstream operators. Downstream refineries, depots and retailers need separate sources and sit outside this build.
- Company names differ across tables. Matching uses operator keys and manual checks. A name that did not match stays as a one-sided row instead of being forced together.
- The state Gas Flare Tracker only lists states with a record. Missing states are not treated as zero.
- World Bank satellite estimates use a different boundary from operator filings. I show both and do not call the difference under-reporting without checking boundaries first.
- Raw files are not stored in Git. The manifest records the hash of each file I downloaded.
- The public demo stops at the 2025 operator baseline. It does not model field-level assets, flare capture costs or operator-supplied production data. That is the work of a paid pilot.

## What I want to add next

1. A one-page operator brief for outreach, built from a real operator row.
2. A multi-year operator history from earlier NEITI audits, so each company shows a trend.
3. A scheduled refresh that compares new file hashes with the last build and opens a quality issue when a source changes quietly.
4. A source-by-source PDF parser test set so the NUPRC and NEITI extraction can be checked without opening files by hand.
5. An outside review of the operator matching and boundary choices with someone who works in upstream reporting.

## Contact

I am Awoyo Emmanuel Ifeoluwa. I built this to make public oil and gas records easier to check.

- GitHub: [@Ifenuel](https://github.com/Ifenuel)
- LinkedIn: [awoyo-emmanuel-04096b190](https://www.linkedin.com/in/awoyo-emmanuel-04096b190)
