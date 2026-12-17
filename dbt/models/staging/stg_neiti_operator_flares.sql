select
    country,
    year,
    operator,
    parent,
    try_cast(flared_mmscf as double) as flared_mmscf,
    reports_routine_split,
    source_name,
    source_url,
    source_page
from {{ ref('neiti_operator_flares_2024') }}
