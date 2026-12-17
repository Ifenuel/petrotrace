# Method

I wrote this note so another person can check my numbers without reading the code first.

## 2025 Nigeria operator gap view

The public dashboard starts from company filings in the 2025 NUPRC Annual Report, not from country totals.

### Source tables

- **Gas:** NUPRC 2025 Annual Report, Table 19 (p. 30). It lists 67 gas companies with gas produced, gas used, gas flared, gas shrinkage and reported flared share. Gas flared is in MMscf.
- **Oil:** NUPRC 2025 Annual Report, Table 12 (p. 21). It lists 64 producing companies with oil and condensate in barrels per day. Annual oil and condensate volumes are the daily rate multiplied by 365.
- **Monthly gas:** NUPRC 2025 Annual Report, Table 20. **Monthly flaring:** Table 23 (p. 34). Both cover January to December 2025 for all companies.
- **2024 benchmark:** NEITI 2024 Oil and Gas Industry Audit Report, published 15 December 2026. It reports 190.55 Bscf (5.40 bcm) flared from 2,505,533.45 MMscf of gas produced. NEITI has not published a 2025 audit.
- **Latest tracker:** NOSDRA Gas Flare Tracker state file through May 2026. This is state-level satellite data. It does not name a company, so I show it in a separate monthly chart.

### Operator matching

I match companies across the gas and oil tables with a stable operator key. The union has 76 keys: 67 gas rows, 64 oil rows and 55 matched keys. Twelve gas reporters have no oil row. Nine oil producers have no gas row. Missing values stay `null` and show as `Not published`. I do not replace a missing value with zero.

### Calculations

- **Flare intensity:** `flared_mmscf * 28,316.8466 / oil_plus_condensate_bbl`, in cubic metres per barrel.
- **Share of national flaring:** `company flared_mmscf / 216,256 * 100`. The denominator is the sum of the 67 rounded company rows. The published Table 19 total is 216,257.7 MMscf; the 1.7 MMscf difference is rounding. The national headline uses the published monthly total.
- **Excess above national average:** `max(0, company flared_mmscf - oil_plus_condensate_bbl * 10.39 / 28,316.8466)`.
- **National headline:** 2,727,130.8 MMscf (2,727.1 Bscf) gas produced, 216,257 MMscf (216.26 Bscf) flared, 7.93% flared, 589,600,526 barrels oil plus condensate, 10.39 m³/bbl national intensity.

### Current year boundary

The newest NEITI audit is 2024. NEITI published it on 15 December 2026, and it covers 1 January to 31 December 2024. No NEITI 2025 audit exists. The dashboard uses the NUPRC 2025 Annual Report for current company-level 2025 figures and NEITI 2024 for the audited 2024 comparison. I do not relabel 2024 NEITI data as 2025.

### State flare ranking

The state ranking uses the NOSDRA Gas Flare Tracker state file through May 2026. The tracker is satellite state-level data and does not name an operator.

- **Latest month:** state flared gas for May 2026, share of the sum of reporting states, and change from April 2026.
- **Last 12 months:** state flared gas from June 2025 to May 2026, share of the tracked total, and change from June 2024 to May 2025.
- **Shares:** company shares use the sum of rounded state rows. The May 2026 total across 9 reporting states is 0.633 bcm after rounding, against a 0.632 bcm national tracker figure.
- **Missing states:** a state with no record in a month is not treated as zero.

The ranking table is built by `mart_nigeria_flare_state_ranking.sql` and exported in `dashboard/data.json` as `nigeria_flare_state_ranking`. The live API serves it at `/api/nigeria/state-ranking`.

## The wider warehouse

### Scope

The country ledger covers four countries for 2024 and 2025: the United States, Russia, China and Nigeria. The Nigeria section also uses spill records from 2024 to 2026, state flare records from the Gas Flare Tracker, and the NEITI 2024 operator table. The company scorecard uses 10 company-year records.

### Source files

I download each file named in `data/source_manifest.json`. The manifest stores the URL, local file name, byte size and SHA-256 hash. The raw files are not committed to Git. Running `PYTHONPATH=src python3 -m petrotrace.pipeline --download` fetches them again and rebuilds the seed CSVs.

### Country ledger definitions

| Field | Definition | Source |
| --- | --- | --- |
| JODI crude | Sum of valid monthly `INDPROD` values for `CRUDEOIL`, in thousand barrels, converted to million barrels for the year | JODI Oil annual primary CSV |
| World Bank oil | World Bank oil production in thousand barrels per day, multiplied by 366 days for 2024 and 365 days for 2025, then divided by 1,000 | World Bank Global Gas Flaring Tracker |
| NUPRC crude oil | Reconciled crude oil produced in barrels, divided by 1,000,000 | NUPRC 2025 Annual Report, Table 11 |
| NUPRC total | Reconciled crude oil plus condensate, divided by 1,000,000 | NUPRC 2025 Annual Report, Table 11 |
| Flaring | Gas flared in billion cubic metres | World Bank Global Gas Flaring Tracker |
| Flaring intensity | Cubic metres of gas flared per barrel of oil produced | World Bank Global Gas Flaring Tracker |

I keep the World Bank oil production column separate because it includes crude oil and condensate. NUPRC reports crude oil and condensate as separate rows, so only the crude oil row is compared with JODI crude oil. The NUPRC total column stays in the warehouse for boundary checks.

### Status rules

The country ledger uses three statuses.

- `HOLD`: JODI has no usable crude oil months for the year. In this build that applies to Russia in 2024 and 2025, with 12 missing months each.
- `CHECK`: JODI crude differs from NUPRC crude oil by more than 1%, or JODI crude differs from World Bank oil production by more than 5%.
- `OK`: all comparisons are inside those tolerances.

I calculate the percentages before rounding. A blank JODI value counts as a missing month and is not treated as zero.

### Flaring comparisons

For Nigeria 2024, the World Bank satellite estimate is 6.110 bcm. NEITI's operator report total is 190.55 Bscf. I convert Bscf to bcm by multiplying by 0.0283168466, which gives 5.397 bcm. The satellite estimate is higher by `(6.110 - 5.397) / 5.397 * 100 = 13.2%`.

Operator shares in the NEITI table divide each operator's MMscf by the total reported 190.55 Bscf. They are shares of reported flaring, not shares of all flaring. Conversions use 1 bcm = 35,314.6667 MMscf.

### Company disclosure score

Each company-year gets 1 point for each field it publishes in a comparable form:

1. A total flaring volume.
2. A routine versus non-routine flaring split.
3. Methane data.

The score is out of 3. It measures what is published. It does not measure emissions performance, data quality or legal compliance. A company with a score of 3 can still have high emissions. A company with a low score may report the information somewhere outside the documents I checked.

### Spill records

I filter the NOSDRA spill file to incident dates from 2006 to 2026. The warehouse and exported data keep the 2024 to 2026 months. A record with no estimated quantity is counted in `missing_quantity` and does not add to the quantity total. A record with no latitude or longitude is counted in `missing_coordinates`. The half-year totals add monthly counts. The 2026 H2 total includes records dated December 2026 and may be incomplete.

### Data quality issues

The `mart_data_quality_issues` model builds the issue list from the data itself. It adds:

- A `MISSING_DATA` issue for every country-year with fewer than 12 usable JODI months.
- A `SOURCE_CONFLICT` issue when JODI and NUPRC crude differ by more than 1% for Nigeria.
- A `SOURCE_CONFLICT` issue for the Nigeria 2024 satellite versus operator flaring gap.
- A `DATA_QUALITY` issue for missing spill coordinates and quantities.
- A `DISCLOSURE_GAP` issue for every company-year with a score below 3.
- A `COVERAGE` issue for the latest Gas Flare Tracker state month.

Each issue keeps the source name and URL. The action field says what I would ask the publisher or operator next.

### Warehouse checks

`dbt build` runs model tests and singular tests. In the 17 December 2026 build, all 59 checks passed:

- 14 seeds loaded.
- 29 models built across staging and marts.
- 16 data tests passed, including unique keys for JODI and World Bank rows, no negative flaring values, accepted disclosure scores, exact totals for the 2025 NUPRC gas and oil tables, one row per state in the state ranking and a test that Russia stays `HOLD`.

## Exports

`PYTHONPATH=src python3 -m petrotrace.export` writes:

- `dashboard/data.json` for the dashboard and the API, including the state flare ranking.
- `data/processed/*.csv` for the marts.
- `dashboard/petrotrace-operator-records-2025.pdf`, a 3-page operator records sheet with the PetroTrace logo, summary strip, all 76 records, and notes and sources.
- `dashboard/petrotrace-operator-records-2025.xlsx`, a branded workbook with the logo header, a styled table with filters and a notes sheet.
