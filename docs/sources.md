# Sources

These are the source files I downloaded for the first build on 17 December 2026. The raw files are not committed. `data/source_manifest.json` keeps the full SHA-256 hash and byte size of each file.

| Publisher | File | URL | SHA-256 (first 16) |
| --- | --- | --- | --- |
| JODI Oil | JODI Oil World Database annual primary file 2024 | [https://jodidata.org/_resources/files/downloads/oil-data/annual-csv/primary/2024.csv](https://jodidata.org/_resources/files/downloads/oil-data/annual-csv/primary/2024.csv) | `99ffe47ceee11220` |
| JODI Oil | JODI Oil World Database annual primary file 2025 | [https://jodidata.org/_resources/files/downloads/oil-data/annual-csv/primary/2025.csv](https://jodidata.org/_resources/files/downloads/oil-data/annual-csv/primary/2025.csv) | `b3dafb7d17f7333c` |
| World Bank / NOAA / Payne Institute | Global Gas Flaring Tracker 2012-2025 | [https://thedocs.worldbank.org/en/doc/b34e0c054bb3fe3695e70154c28eef3f-0400072026/related/Flare-volume-and-intensity-estimates-2012-2025.xlsx](https://thedocs.worldbank.org/en/doc/b34e0c054bb3fe3695e70154c28eef3f-0400072026/related/Flare-volume-and-intensity-estimates-2012-2025.xlsx) | `dae0c289b3539d29` |
| NUPRC | NUPRC 2025 Annual Report | [https://www.nuprc.gov.ng/upload/nuprc_reports/NUPRC_2025_Annual_Report__PDF__7a90cf5925a08f35d4a1b930.pdf](https://www.nuprc.gov.ng/upload/nuprc_reports/NUPRC_2025_Annual_Report__PDF__7a90cf5925a08f35d4a1b930.pdf) | `a0b8b0175bbc3293` |
| NEITI | NEITI 2024 Oil and Gas Industry Audit Report | [https://www.neiti.gov.ng/AUDIT%20REPORTS/OIL-AND-GAS/2024/NEITI%202024%20OGA%20Report%20-%2015DEC26.pdf](https://www.neiti.gov.ng/AUDIT%20REPORTS/OIL-AND-GAS/2024/NEITI%202024%20OGA%20Report%20-%2015DEC26.pdf) | `ddc257a49125c85c` |
| NOSDRA / Nigerian Oil Spill Monitor | Complete Nigerian oil spill record | [https://oilspillmonitor.ng/api/spill-data.php?dataset=nosdra&fileNameTag=complete&format=csv](https://oilspillmonitor.ng/api/spill-data.php?dataset=nosdra&fileNameTag=complete&format=csv) | `341573b34f7a9a52` |
| NOSDRA Gas Flare Tracker / VIIRS Nightfire | Nigeria gas flared by state and month | [https://gasflaretracker.ng/api/mscf.php?area=state](https://gasflaretracker.ng/api/mscf.php?area=state) | `80055a6a25a9237b` |
| NOSDRA Gas Flare Tracker / VIIRS Nightfire | Nigeria gas flared by LGA and month | [https://gasflaretracker.ng/api/mscf.php?area=lga](https://gasflaretracker.ng/api/mscf.php?area=lga) | `df9787dfca078a39` |
| PetroChina Company Limited | PetroChina 2025 ESG Report | [https://www.petrochina.com.cn/ptr/xhtml/images/shyhj/2025esgen.pdf](https://www.petrochina.com.cn/ptr/xhtml/images/shyhj/2025esgen.pdf) | `42f24e8478273bba` |
| ConocoPhillips | Performance metrics by year | [https://www.conocophillips.com/sustainability/performance-metrics/our-performance/performance-metrics-by-year/](https://www.conocophillips.com/sustainability/performance-metrics/our-performance/performance-metrics-by-year/) | `18f74565009831ca` |
| Center for Global Development | Nigeria's Super-Emitter Flares 2026 | [https://www.cgdev.org/sites/default/files/nigerias-super-emitter-flares-updated-evaluation-trends-and-causes-natural-gas-wastage.pdf](https://www.cgdev.org/sites/default/files/nigerias-super-emitter-flares-updated-evaluation-trends-and-causes-natural-gas-wastage.pdf) | `97f41f6d56aa525d` |

## Additional references used for context

- IEA, Pledges to Progress 2026: https://www.iea.org/files/7751d74e-dcc3-4610-9f5b-f7dd156a986a/PledgestoProgress2026.pdf
- Oxford Institute for Energy Studies, ET46 (2025): https://www.oxfordenergy.org/wpcms/wp-content/uploads/2025/04/ET46-Measurement-Reporting-and-Verification-of-Methane-Emissions.pdf
- ExxonMobil Metrics and Data: https://corporate.exxonmobil.com/sustainability-and-reports/metrics-and-data

## Source notes

- JODI Oil annual primary files are filtered to `CRUDEOIL`, `INDPROD` and `KBBL` for the United States, Russia, China and Nigeria. Each row keeps its assessment code.
- World Bank Global Gas Flaring Tracker provides flare volume, flaring intensity and oil production for 2012 to 2025. I use 2024 and 2025 for the country ledger and 2012 to 2025 in the flare annual mart.
- NUPRC values are parsed from the 2025 Annual Report, Table 11. I keep the page reference in the staging seed.
- NEITI values are parsed from the 2024 Oil and Gas Industry Audit Report. I keep the page reference in the seed and the dashboard links to the report.
- NOSDRA spill records come from the Nigerian Oil Spill Monitor complete CSV export. Dates are filtered to 2006 to 2026 in the seed builder.
- Gas Flare Tracker state and LGA files come from the gasflaretracker.ng API. The state file is shown in the dashboard; the LGA file is modelled in the warehouse.
- Company disclosures are checked against company reports and the Oxford Institute for Energy Studies ET46 review. The note column on each company card records the boundary used.

## 2025 rebuild sources

The 17 December 2026 rebuild adds the NUPRC 2025 Annual Report and the NUPRC 2025 licensing round bidders list. Both are recorded in `data/source_manifest.json` with SHA-256 hashes.

- NUPRC 2025 Annual Report: Tables 12 (oil and condensate, p.21), 19 (gas, p.30), 20 (monthly gas) and 23 (monthly flaring, p.34).
- NEITI 2024 Oil and Gas Industry Audit Report, published 15 December 2026. This is the latest NEITI audit; there is no 2025 NEITI audit.
- NUPRC 2025 licensing round: winning and reserve bidders list. Page 3 records Rainoil as reserve bidder for PPL 2A50 and PPL 2A51.
- Rainoil Limited company website: company profile for retail outlets, storage and LPG.
