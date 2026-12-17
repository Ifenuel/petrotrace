with jodi as (
    select country, year,
        count(*) filter (where is_valid) as jodi_valid_months,
        count(*) filter (where not is_valid) as jodi_missing_months,
        sum(production_kbbl) filter (where is_valid) as jodi_kbbl
    from {{ ref('stg_jodi_oil') }}
    group by 1, 2
),
wb as (
    select country, year, oil_production_kbd, flare_bcm, flaring_intensity_m3_per_bbl
    from {{ ref('stg_wb_flare') }}
    where year between 2024 and 2025
),
nuprc as (
    select country, year, oil_bbl, condensate_bbl, oil_plus_condensate_bbl
    from {{ ref('stg_nuprc_production') }}
),
countries as (select distinct country from wb),
years as (select unnest([2024, 2025]) as year)
select
    c.country,
    y.year,
    coalesce(j.jodi_valid_months, 0) as jodi_valid_months,
    12 - coalesce(j.jodi_valid_months, 0) as jodi_missing_months,
    round(j.jodi_kbbl / 1000.0, 3) as jodi_oil_million_bbl,
    round(wb.oil_production_kbd, 2) as wb_oil_production_kbd,
    round(wb.oil_production_kbd * (case when y.year = 2024 then 366 else 365 end) / 1000.0, 3) as wb_oil_million_bbl,
    round(n.oil_bbl / 1000000.0, 3) as nuprc_oil_million_bbl,
    round(n.oil_plus_condensate_bbl / 1000000.0, 3) as nuprc_total_million_bbl,
    round((j.jodi_kbbl / 1000.0 - wb.oil_production_kbd * (case when y.year = 2024 then 366 else 365 end) / 1000.0) / nullif(wb.oil_production_kbd * (case when y.year = 2024 then 366 else 365 end) / 1000.0, 0) * 100, 2) as jodi_vs_wb_pct,
    round((j.jodi_kbbl / 1000.0 - n.oil_bbl / 1000000.0) / nullif(n.oil_bbl / 1000000.0, 0) * 100, 2) as jodi_vs_nuprc_oil_pct,
    wb.flare_bcm,
    wb.flaring_intensity_m3_per_bbl
from countries c
cross join years y
left join jodi j on j.country = c.country and j.year = y.year
left join wb on wb.country = c.country and wb.year = y.year
left join nuprc n on n.country = c.country and n.year = y.year
order by c.country, y.year
