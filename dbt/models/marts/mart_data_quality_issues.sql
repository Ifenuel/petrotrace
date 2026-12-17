with jodi as (
    select country_code, country, year, count(*) filter (where is_valid) as valid_months, max(source_name) as source_name, max(source_url) as source_url
    from {{ ref('stg_jodi_oil') }}
    group by 1, 2, 3
),
ng_prod as (
    select year, jodi_oil_million_bbl, nuprc_oil_million_bbl, jodi_vs_nuprc_oil_pct
    from {{ ref('mart_reconciliation_country_annual') }}
    where country = 'Nigeria' and nuprc_oil_million_bbl is not null
),
ng_flare as (
    select wb.flare_bcm, cm.value * 0.0283168466 as reported_bcm
    from {{ ref('stg_wb_flare') }} wb
    cross join {{ ref('stg_context_metrics') }} cm
    where wb.country = 'Nigeria' and wb.year = 2024 and cm.metric = 'neiti_gas_flared_bscf'
),
spills as (
    select sum(spill_count) as spills, sum(missing_quantity) as missing_qty,
           sum(missing_coordinates) as missing_coord
    from {{ ref('mart_nigeria_spills_recent') }}
),
latest_flare as (
    select count(*) as states, max(month) as month
    from {{ ref('mart_nigeria_flare_state_latest') }}
)
select
    'JODI_GAP_' || country_code || '_' || year as issue_id,
    country,
    'country' as entity_type,
    country as entity,
    cast(year as varchar) as period,
    'MISSING_DATA' as issue_type,
    case when 12 - valid_months = 12 then 'HIGH' else 'MEDIUM' end as severity,
    'JODI has ' || valid_months || ' usable crude oil months for ' || year || '; ' || (12 - valid_months) || ' months are missing.' as description,
    'Keep the gap visible. Do not fill it with estimates.' as action,
    source_name,
    source_url
from jodi
where valid_months < 12
group by country_code, country, year, valid_months, source_name, source_url
union all
select
    'NG_PROD_VARIANCE_' || year,
    'Nigeria', 'country', 'Nigeria', cast(year as varchar), 'SOURCE_CONFLICT', 'MEDIUM',
    'JODI crude oil is ' || cast(round(jodi_oil_million_bbl, 2) as varchar) || ' million bbl; NUPRC reconciled oil is ' || cast(round(nuprc_oil_million_bbl, 2) as varchar) || ' million bbl; gap is ' || cast(jodi_vs_nuprc_oil_pct as varchar) || '%.',
    'Show both numbers and ask NUPRC and JODI to explain the boundary and revision.',
    'JODI Oil', 'https://jodidata.org/oil/database/data-downloads.aspx'
from ng_prod
where abs(jodi_vs_nuprc_oil_pct) > 1
union all
select
    'NG_FLARE_VARIANCE_2024',
    'Nigeria', 'country', 'Nigeria', '2024', 'SOURCE_CONFLICT', 'HIGH',
    'World Bank satellite estimate is ' || cast(round(flare_bcm, 2) as varchar) || ' bcm; NEITI operator report total is ' || cast(round(reported_bcm, 2) as varchar) || ' bcm; satellite is ' || cast(round((flare_bcm - reported_bcm) / reported_bcm * 100, 1) as varchar) || '% higher.',
    'Compare operator boundaries and routine versus non-routine classification before calling it under-reporting.',
    'World Bank / NEITI', 'https://www.worldbank.org/en/programs/gasflaringreduction/global-flaring-data'
from ng_flare
union all
select
    'NG_SPILLS_QUALITY_2024_2026',
    'Nigeria', 'dataset', 'NOSDRA spill records', '2024-2026', 'DATA_QUALITY',
    case when missing_coord > 0 or missing_qty > 0 then 'MEDIUM' else 'LOW' end,
    'Spill data has ' || spills || ' records; ' || missing_coord || ' lack coordinates and ' || missing_qty || ' lack an estimated quantity.',
    'Keep missing values counted. Use them in the quality score.',
    'NOSDRA / Nigerian Oil Spill Monitor', 'https://nosdra.oilspillmonitor.ng/'
from spills
union all
select
    'COMPANY_GAP_' || company || '_' || reporting_year,
    country, 'company', company, cast(reporting_year as varchar), 'DISCLOSURE_GAP',
    case when disclosure_score_pct <= 33 then 'HIGH' else 'MEDIUM' end,
    company || ' scores ' || disclosure_score || ' of ' || disclosure_max || ' on flaring volume, routine split and methane disclosure.',
    'Ask for separate routine and non-routine flaring plus methane data, or mark the fields as missing.',
    source_name, source_url
from {{ ref('mart_company_scorecard') }}
where disclosure_score < disclosure_max
union all
select
    'NG_FLARE_LATEST_COVERAGE',
    'Nigeria', 'dataset', 'Gas Flare Tracker state file', month, 'COVERAGE', 'LOW',
    'Latest state flare month ' || month || ' has ' || states || ' state records. States with no flare may be absent from the file.',
    'Show reporting states next to the map. Do not treat missing states as zero.',
    'NOSDRA Gas Flare Tracker', 'https://gasflaretracker.ng/'
from latest_flare
order by severity desc, issue_id
