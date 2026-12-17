select
    country,
    year,
    flare_bcm,
    flaring_intensity_m3_per_bbl,
    oil_production_kbd,
    lag(flare_bcm) over (partition by country order by year) as prev_flare_bcm,
    round((flare_bcm - lag(flare_bcm) over (partition by country order by year)) / nullif(lag(flare_bcm) over (partition by country order by year), 0) * 100, 2) as flare_yoy_pct,
    source_name,
    source_url
from {{ ref('stg_wb_flare') }}
order by country, year
