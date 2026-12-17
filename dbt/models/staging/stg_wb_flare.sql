select
    country,
    year,
    try_cast(flare_bcm as double) as flare_bcm,
    try_cast(flare_intensity_m3_per_bbl as double) as flaring_intensity_m3_per_bbl,
    try_cast(oil_production_kbd as double) as oil_production_kbd,
    source_name,
    source_url
from {{ ref('wb_flare_annual') }}
