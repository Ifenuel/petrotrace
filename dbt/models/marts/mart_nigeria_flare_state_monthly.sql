select
    state,
    month,
    try_cast(substr(month, 1, 4) as integer) as year,
    mscf,
    round(mscf * 2.83168466e-8, 6) as bcm,
    latitude,
    longitude
from {{ ref('stg_nigeria_flare_state') }}
order by month, mscf desc
