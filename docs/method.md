# Method

I wrote this note so another person can check my numbers without reading the code first.

## Scope

The country ledger covers four countries for 2024 and 2025: the United States, Russia, China and Nigeria. The Nigeria section also uses spill records from 2024 to 2026, state flare records from the Gas Flare Tracker, and the NEITI 2024 operator table. The company scorecard uses 10 company-year records.

## Source files

I download each file named in `data/source_manifest.json`. The manifest stores the URL, local file name, byte size and SHA-256 hash. The raw files are not committed to Git. Running `PYTHONPATH=src python3 -m petrotrace.pipeline --download` fetches them again and rebuilds the seed CSVs.

## Country ledger definitions

| Field | Definition | Source |
| --- | --- | --- |
| JODI crude | Sum of valid monthly `INDPROD` values for `CRUDEOIL`, in thousand barrels, converted to million barrels for the year | JODI Oil annual primary CSV |
| World Bank oil | World Bank oil production in thousand barrels per day, multiplied by 366 days for 2024 and 365 days for 2025, then divided by 1,000 | World Bank Global Gas Flaring Tracker |
| NUPRC crude oil | Reconciled crude oil produced in barrels, divided by 1,000,000 | NUPRC 2025 Annual Report, Table 11 |
| NUPRC total | Reconciled crude oil plus condensate, divided by 1,000,000 | NUPRC 2025 Annual Report, Table 11 |
| Flaring | Gas flared in billion cubic metres | World Bank Global Gas Flaring Tracker |
| Flaring intensity | Cubic metres of gas flared per barrel of oil produced | World Bank Global Gas Flaring Tracker |

I keep the World Bank oil production column separate because it includes crude oil and condensate. NUPRC reports crude oil and condensate as separate rows, so only the crude oil row is compared with JODI crude oil. The NUPRC total column is kept in the warehouse for boundary checks.

## Status rules

The country ledger uses three statuses.

- `HOLD`: JODI has no usable crude oil months for the year. In this build that applies to Russia in 2024 and 2025, with 12 missing months each.
- `CHECK`: JODI crude differs from NUPRC crude oil by more than 1%, or JODI crude differs from World Bank oil production by more than 5%.
- `OK`: all comparisons are inside those tolerances.

The percentages are calculated before rounding. A blank JODI value counts as a missing month and is not treated as zero.

## Flaring comparisons

For Nigeria 2024, the World Bank satellite estimate is 6.110 bcm. NEITI's operator report total is 190.55 Bscf. I convert Bscf to bcm by multiplying by 0.0283168466, which gives 5.397 bcm. The satellite estimate is higher by `(6.110 - 5.397) / 5.397 * 100 = 13.2%`.

Operator shares in the NEITI table divide each operator's MMscf by the total reported 190.55 Bscf. They are shares of reported flaring, not shares of all flaring. Conversions use 1 bcm = 35,314.6667 MMscf.

## Company disclosure score

Each company-year gets 1 point for each field it publishes in a comparable form:

1. A total flaring volume.
2. A routine versus non-routine flaring split.
3. Methane data.

The score is out of 3. It measures what is published. It does not measure emissions performance, data quality or legal compliance. A company with a score of 3 can still have high emissions. A company with a low score may report the information somewhere outside the documents I checked.

## Spill records

I filter the NOSDRA spill file to incident dates from 2006 to 2026, then the dashboard shows the 2024 to 2026 months. A record with no estimated quantity is counted in `missing_quantity` and does not add to the quantity total. A record with no latitude or longitude is counted in `missing_coordinates`. The half-year bars in the dashboard add monthly counts. The 2026 H2 bar includes records dated December 2026 and may be incomplete.

## Data quality issues

The `mart_data_quality_issues` model builds the issue list from the data itself. It adds:

- A `MISSING_DATA` issue for every country-year with fewer than 12 usable JODI months.
- A `SOURCE_CONFLICT` issue when JODI and NUPRC crude differ by more than 1% for Nigeria.
- A `SOURCE_CONFLICT` issue for the Nigeria 2024 satellite versus operator flaring gap.
- A `DATA_QUALITY` issue for missing spill coordinates and quantities.
- A `DISCLOSURE_GAP` issue for every company-year with a score below 3.
- A `COVERAGE` issue for the latest Gas Flare Tracker state month.

Each issue keeps the source name and URL. The action field says what I would ask the publisher or operator next.

## Warehouse checks

`dbt build` runs model tests and singular tests. In the 17 December 2026 build, all 45 checks passed:

- 10 seeds loaded.
- 10 staging views built.
- 12 mart tables built.
- 13 data tests passed, including unique keys for JODI and World Bank rows, no negative flaring values, accepted disclosure scores and a test that Russia stays `HOLD`.
