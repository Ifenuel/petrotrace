# PetroTrace

Live dashboard: [petrotrace.vercel.app](https://petrotrace.vercel.app)  
MeterGuard page: [petrotrace.vercel.app/meterguard.html](https://petrotrace.vercel.app/meterguard.html)  
Try MeterGuard live: [petrotrace.vercel.app/meterguard-try.html](https://petrotrace.vercel.app/meterguard-try.html)

PetroTrace has two parts. The first is the public-data view I built for gas flaring by upstream oil and gas operators in Nigeria. The second is MeterGuard, a metering watch that reads Modbus TCP traffic on a facility network and signs a record of every meter change.

## MeterGuard: metering watch for oil facilities

MeterGuard copies the Modbus TCP traffic that already runs between a flow computer and the control room. It reads every poll, raises an alert when a metering value changes or a write appears on the wire, and signs the record so an auditor can check it later. It never opens a connection to a meter and never sends a packet to the facility network.

**The problem it solves.** Nigeria lost 9.95 million barrels of crude in 2024. Of that loss, 5.76 million barrels (57.91%) came from measurement error, not theft, per the NEITI 2024 Oil and Gas Audit published on 15 December 2026. In 2023, measurement error was 2.91 million barrels. The NUPRC petroleum measurement rules set a penalty of up to $100,000 for upstream meter tampering and up to $2 million for downstream tampering. A wrong meter factor, a reset totalizer, a frozen reading or a moved clock can turn real volume into a loss that nobody sees in time.

**How it is different.** Cloud measurement platforms check the readings that flow computers push to them. If a record is edited before it leaves the site, the cloud sees the edited value. MeterGuard sits on the wire instead. It needs no agent on the flow computer, works with the flow computers already in service, and flags a write at the moment it crosses the link. It covers upstream and downstream in one balance, and the evidence pack is signed with the site key so a NUPRC or NEITI examiner can verify it without the vendor.

**What it does.**

- **Passive capture:** copies frames from a span port, a network tap or a saved `.pcap` file. It sends nothing to the meter.
- **Modbus TCP decoder:** reads function 3, 4, 6, 16, 22 and 23 frames, MBAP framing and TCP streams that arrive in pieces or out of order. It decodes flow, pressure, temperature, meter factor, totalizer, alarm word, meter clock and configuration checksum from a register map. A site with a different flow computer gets its own small register map.
- **13 rules:** meter factor write, totalizer write, totalizer reset, totalizer drop, configuration write, meter factor change, source alarm, reverse flow, meter offline, meter exception, frozen reading, flow spike and clock drift. Each alert carries a level, a plain sentence and the values behind it.
- **Signed log:** every reading and every alert goes into a hash-chain. The pack is signed with HMAC-SHA256 and carries the SHA-256 hash of the capture file. A changed entry breaks the chain; a changed pack breaks the signature.
- **Chain balance:** compares opening and closing totals across flow station, pipeline, terminal, tank and dispenser, finds the first pair that does not match, and converts the gap to naira at a price you pass in.
- **Evidence pack:** a branded PDF and a JSON pack with the summary, alerts, first and last reading, register map, integrity values and the steps to verify the file.
- **Live trial page:** a company can run the sample captures or upload its own classic `.pcap` capture in the browser. The page runs the same decoder, rules and report builder, shows the alerts and totalizer chart, gives the PDF and JSON downloads, and checks the signature and log chain. An uploaded file is held in memory for one request, up to 3 MB and 1,200 Modbus exchanges, and is not saved or logged. Trial packs use a public trial key and say so on the pack.

**Run it.**

```bash
git clone https://github.com/Ifenuel/petrotrace.git
cd petrotrace
pip install -r requirements.txt
export PYTHONPATH=src

# Modbus TCP test rig: flow computer, poller and read-only tap on loopback
python -m meterguard rig --out out/rig-capture.pcap

# Analyse a capture: signed pack, PDF and dashboard data
python -m meterguard replay out/rig-capture.pcap --meter FLOW-01 --out out

# Verify a pack with the site key
python -m meterguard verify out/meterguard-evidence-FLOW-01.json --key-file out/site.key
```

The code lives in `src/meterguard/`. The overview page is `dashboard/meterguard.html`. The trial page is `dashboard/meterguard-try.html`. Its two POST actions run in `dashboard/api/health.py`, with the runtime copy of the core modules in `dashboard/mgcore/`. The sample captures are `dashboard/meterguard-sample-tampered.pcap` and `dashboard/meterguard-sample-clean.pcap`. The sample pack from the test rig is `dashboard/meterguard-evidence-sample.pdf`, and the dashboard data file is `dashboard/meterguard-data.json`.

**Status.** The decoder, passive capture, rules, signed log, chain balance and PDF are tested on a real Modbus TCP test rig on loopback. The live feed on the page is a test rig capture, not field data. The trial page runs the sample captures and an uploaded classic pcap file held in memory, and it checks the trial pack signature and chain. A live facility span port, a site with its own register map and a pilot with an operator are not tested yet. A free pilot at one flow station or depot is the next step.

## The 2025 flare view

PetroTrace is the public-data view I built for gas flaring by upstream oil and gas operators in Nigeria. I turn the published government tables into one clear operator-level record: how much gas a company produced, how much it flared, how hard it flared per barrel of oil, and how far it sits above the national average. Every figure links to the source table.

I started with a country-level checker. It could show where two published totals disagreed. It could not tell a company where it stands or who flares hardest per barrel. This version starts from the operator. I use the NUPRC 2025 Annual Report, the NEITI 2024 Oil and Gas Audit, the NOSDRA Gas Flare Tracker and the other files in my source list.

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

## What the dashboard gives you

- **Findings:** four patterns a company can act on, each with its source tables.
- **Operator gap:** rank by gas flared, share of national flaring, flare intensity, share of own gas flared, or excess above the national average. Filter by top 15 flarers, all flaring gas operators, matched gas and oil companies, all oil producers, or zero-flaring gas operators.
- **Company profile:** choose an operator and open its 2025 record with eight figures, the gap calculation and the source tables. A company selector jumps straight to any of the 76 records.
- **Register:** all 76 records with search, filter, six sort options and pagination across 8 pages.
- **Monthly trend:** NUPRC monthly gas production, flaring and flared share for 2025, plus the separate NOSDRA state-level tracker through May 2026. Charts work with pointer, touch and keyboard and show a readout for each month.
- **State flare ranking:** the Gas Flare Tracker state file ranked for the latest month (May 2026) and for the last 12 months. Each state shows flared volume, share of tracked flaring and change against the previous period.
- **Compare operators:** line up two or three operators across nine 2025 measures side by side: gas produced, gas flared, share of national flaring, flared share of own gas, flare intensity, excess above the national average, oil and condensate, and both ranks.
- **Method and sources:** the method and data notes shown on the page, and the full source list with the URL, byte size and SHA-256 hash of each of the 11 source files.
- **Downloads:** the operator records PDF (`petrotrace-operator-records-2025.pdf`, 3 pages with the PetroTrace logo, summary strip, all 76 records, notes and sources), the branded Excel workbook (`petrotrace-operator-records-2025.xlsx`, logo header, styled table with filters and a notes sheet), and a raw CSV of the 76 records.

## How I built the 2025 view

I start from the published tables. I keep each value and each blank as the source prints it, match companies with a stable key, check the totals against the report, and publish one clean dataset to the page and the API.

1. **Collect and fingerprint each source file.** I download each official file: the NUPRC 2025 Annual Report (Nov 2026), the NEITI 2024 Oil and Gas Audit (published 15 Dec 2026), the NOSDRA Gas Flare Tracker, and the other files in my source list. I record a SHA-256 hash for every file, so anyone can confirm I worked from the same copy.
2. **Read the published operator tables.** Table 19 gives gas produced, gas used and gas flared for 67 operators. Table 12 gives oil and condensate production for 64 operators. I read both tables from the PDF line by line, then check the row counts and totals against the published report.
3. **Match the operators and measure the gap.** I give each operator one stable key and match the two tables. 55 operators appear in both. For each matched operator I calculate flare intensity, share of national flaring, and excess above the national average intensity. An operator that appears in only one table stays visible, with the missing fields left blank.
4. **Check the totals, then publish.** Before release I check the data against the published report: total gas produced, total gas flared, non-negative flaring, and one unique record for each operator. The page, the downloads and the API all read the same checked dataset.

### Operator matching

The union of the two tables has 76 operator keys: 67 in the gas table, 64 in the oil table and 55 matched across both. Twelve gas reporters have no 2025 oil figure in Table 12. Nine oil producers have no 2025 gas row in Table 19. Those fields stay blank and show as `Not published`. I do not fill a missing value with zero.

### Calculations

- Flare intensity = flared gas in m³ / oil plus condensate in barrels.
- Share of national flaring = company flaring / sum of the 67 rounded gas rows.
- Excess above national average = max(0, company flaring − company oil volume × national average intensity).

### Rounding

The 67 rounded gas rows add to 216,256 MMscf. The published total in Table 19 is 216,257.7 MMscf, a rounding difference of 1.7 MMscf. The national headline uses the published monthly total. Operator shares use the sum of the rounded rows.

### Reading the numbers

- The newest NEITI audit is 2024. NEITI published it on 15 December 2026 and it covers 1 January to 31 December 2024. There is no NEITI 2025 audit yet. Current operator-level 2025 figures come from the NUPRC 2025 Annual Report. I use NEITI 2024 for the audited 2024 benchmark and for year-on-year change, and I do not relabel 2024 data as 2025.
- The World Bank satellite tracker estimates 6.60 bcm of flaring for Nigeria in 2025, up from 6.11 bcm in 2024. That estimate uses a different measurement boundary from operator filings, so I show it as context and do not treat the difference as under-reporting.
- Company names differ across tables. Matching uses operator keys and manual checks. A name that did not match stays as a one-sided row instead of being forced together.
- The state Gas Flare Tracker only lists states with a record. Missing states are not treated as zero.

## API

The public API runs at `https://petrotrace.vercel.app`. The data endpoints read the same files that the dashboard loads. They return JSON, send `Access-Control-Allow-Origin: *`, and need no key. The MeterGuard trial endpoints take a POST request, answer same-origin only, and keep no uploaded file.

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
| `POST /api/meterguard/analyze` | Runs MeterGuard on a raw classic pcap request body (up to 3 MB). Optional `X-Meter-Id` and `X-Source-Label` headers name the run. Returns the trial evidence pack, PDF as base64 and its byte size |
| `POST /api/meterguard/verify` | Checks the signature and log chain of a MeterGuard trial pack sent as JSON |
| `GET /api/sources` | Source file manifest with URLs and hashes |

## Contact

I am Awoyo Emmanuel Ifeoluwa. I built PetroTrace to make public oil and gas records easier to check.

- GitHub: [@Ifenuel](https://github.com/Ifenuel)
- LinkedIn: [awoyo-emmanuel-04096b190](https://www.linkedin.com/in/awoyo-emmanuel-04096b190)
