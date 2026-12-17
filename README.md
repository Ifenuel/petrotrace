# PetroTrace

Live dashboard: [petrotrace.vercel.app](https://petrotrace.vercel.app)

I built PetroTrace because I got tired of seeing oil and gas numbers quoted as if they describe the same thing.

## The problem I am solving

A country can report one production number. A satellite can estimate another. An operator can report its own flaring. A regulator can publish spills by state. Each record answers a different question, uses a different boundary and arrives on a different month. When they disagree, most charts show one line and hide the argument.

I wanted a public ledger that shows the published numbers side by side, keeps missing values visible, and sends every gap back to the exact source file. I started with four countries: the United States, Russia, China and Nigeria. The first build covers 2024 and 2025 for country records, plus Nigeria spill and flare records from 2024 to 2026.

This is a data engineering project with a public interface. I download the source files, build a DuckDB warehouse with dbt, test the output, serve it through FastAPI and show it on a static dashboard.

## What the first build shows

These numbers come from the build on 17 December 2026. Each one has a source link on the dashboard and a row in `dashboard/data.json`.

- **Nigeria 2024 flaring gap:** The World Bank satellite estimate is 6.11 bcm. NEITI operators reported 5.40 bcm. The satellite estimate is 13.2% higher. I show both numbers. I do not call it under-reporting without checking operator boundaries and routine classification first.
- **Russia missing months:** JODI has 0 usable crude oil production months for Russia in both 2024 and 2025. I keep both years in the ledger with `HOLD` status. World Bank oil production is shown in a separate column because it includes condensate.
- **Nigeria crude gap:** JODI reports 492.04 million barrels of crude oil for 2024. NUPRC reconciled crude oil is 479.58 million barrels, a 2.6% gap. For 2025, JODI is 530.40 million barrels and NUPRC is 538.70 million barrels, a -1.54% gap. Part of the difference across sources comes from crude versus crude plus condensate.
- **Operator shares:** The top five operators in the NEITI 2024 report account for 53.6% of reported flaring. NEPL leads with 31,115 MMscf, or 0.881 bcm.
- **Disclosure scores:** ExxonMobil and ConocoPhillips publish all three fields I score: total flaring, routine split and methane. Seven companies publish one of three. Novatek publishes none of the three in a form I can compare directly. This score measures disclosure, not emissions performance.
- **Spill records:** The NOSDRA file has 1,907 reported spills in the 2024 to 2026 window. 21 records lack coordinates and 822 lack an estimated quantity. I count those gaps instead of dropping them.
- **Context:** The IEA reports that 54 of 113 assessed companies reported flaring in 2025, covering 25.9 bcm. That is 15.5% of the 167 bcm global gas flaring estimate for 2025.

## What is inside

```text
api/                  FastAPI JSON service
dashboard/            Static dashboard and generated data.json
data/processed/       Exported marts as CSV
data/source_manifest.json
dbt/models/staging/   Source cleanup views
dbt/models/marts/     Reconciliation and quality tables
dbt/seeds/            Reproducible seed CSVs built from raw files
dbt/tests/            Singular dbt tests
docs/                 Method and source notes
src/petrotrace/       Download, seed builder and export script
tests/                API tests
```

The raw downloads are not committed. Some are over 10 MB, and the JODI files change by year. `data/source_manifest.json` records every source URL, file name, size and SHA-256 hash. Run the download step to fetch the exact files again.

## Run it locally

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt

# 1. Download the source files and build the seed CSVs
PYTHONPATH=src python3 -m petrotrace.pipeline --download

# 2. Build and test the DuckDB warehouse
dbt build --profiles-dir . --project-dir .

# 3. Export processed CSVs and dashboard/data.json
PYTHONPATH=src python3 -m petrotrace.export

# 4. Run the API
uvicorn api.main:app --host 127.0.0.1 --port 8000

# 5. Serve the dashboard in another terminal
python3 -m http.server 8080 --directory dashboard
```

Open `http://127.0.0.1:8080` for the dashboard and `http://127.0.0.1:8000/docs` for the API. The dashboard loads `dashboard/data.json` directly, so it also works as a static folder.

`make all` runs the download, seed build, dbt build, export and API tests in order. `make test` runs the API tests. The dbt build runs 45 checks: 10 seeds, 10 staging views, 12 marts and 13 data tests. All 45 passed in the 17 December 2026 build.

## API

The API reads the same `dashboard/data.json` that the dashboard loads. Every endpoint returns JSON with the build time.

| Endpoint | What it returns |
| --- | --- |
| `GET /api/health` | Build status and build time |
| `GET /api/summary` | Row counts, quality counts and context metrics |
| `GET /api/reconciliation?country=Nigeria&year=2024` | Country-year production and flaring comparison |
| `GET /api/quality?severity=HIGH` | Open quality issues, filterable by severity or type |
| `GET /api/company-scorecard?country=Nigeria` | Company disclosure scores |
| `GET /api/nigeria/operators` | NEITI 2024 operator flaring table |
| `GET /api/nigeria/flare-latest` | Latest state flare records |
| `GET /api/nigeria/spills` | Monthly spill counts and recent operator records |
| `GET /api/sources` | Source file manifest with URLs and hashes |

## Method in short

- I keep each source at its published unit and convert only in the staging layer.
- JODI monthly production values marked invalid or blank are not used. If a country has no usable month for a year, the year is `HOLD`.
- The country status is `CHECK` when JODI crude differs from NUPRC crude by more than 1%, or when JODI crude differs from World Bank oil production by more than 5%. Otherwise it is `OK`.
- World Bank oil production is shown separately because it includes condensate. NUPRC crude and JODI crude are compared as crude only.
- A missing value stays `null` in the data and `Not published` on the page. It never becomes zero.
- Every quality issue has a source and a next step.

The full definitions, tolerances and conversion factors are in [docs/method.md](docs/method.md). The source list and hash notes are in [docs/sources.md](docs/sources.md).

## Tests I ran

On 17 December 2026:

- `dbt build --profiles-dir . --project-dir .`: 45 of 45 checks passed. This includes unique keys for JODI and World Bank rows, no negative flaring values, accepted disclosure scores and a test that Russia stays `HOLD`.
- `PYTHONPATH=src:. python3 -m pytest -q`: API tests passed for health, Russia `HOLD`, the Nigeria flare variance issue and the source count.
- Dashboard checks in Chromium at 360, 390, 768, 1024 and 1440 px: no horizontal overflow, no console errors, all interactive targets at least 44 px. I tested the mobile menu, ledger filters, Nigeria tabs, quality filters, the trend chart keyboard controls and the copy-link toast.
- axe-core WCAG 2.0 and 2.1 A/AA scan at 390 and 1440 px: 0 violations. Automated colour contrast checks on gradients need a manual pass, so I checked the main text and status colours against the dark panels separately.

I did not deploy the API yet. I have not had an outside reviewer check the data model.

## Limits

- This is the first version. Four countries are not a global picture.
- The disclosure score measures whether three fields are published. It does not judge whether a company is clean or whether its numbers are true.
- NEITI operator boundaries can differ from the World Bank satellite estimate. The 13.2% gap for Nigeria 2024 needs a conversation with both publishers before it becomes a claim about under-reporting.
- The Gas Flare Tracker state file only lists states with a record. I do not treat missing states as zero.
- Raw files are not stored in Git. The manifest records the hash of each file I downloaded.

## What I want to add next

1. More producer countries and more years, using the same source contract.
2. A scheduled refresh that compares new file hashes with the last build and opens a quality issue when a source changes quietly.
3. A source-by-source PDF parser test set so the NEITI and NUPRC extraction can be checked without opening the files by hand.
4. An outside review of the boundary choices with someone who works in upstream reporting.

## Contact

I am Awoyo Emmanuel Ifeoluwa. I built this to make public oil and gas records easier to check.

- GitHub: [@Ifenuel](https://github.com/Ifenuel)
- LinkedIn: [awoyo-emmanuel-04096b190](https://www.linkedin.com/in/awoyo-emmanuel-04096b190)
