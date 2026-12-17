select
    country_code,
    country,
    period,
    year,
    month,
    try_cast(production_kbbl as double) as production_kbbl,
    case when is_valid = 'true' then true else false end as is_valid,
    assessment_code,
    source_name,
    source_url
from {{ ref('jodi_oil_monthly') }}
