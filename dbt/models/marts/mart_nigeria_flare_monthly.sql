select
    month,
    try_cast(substr(month, 1, 4) as integer) as year,
    count(*) as reporting_states,
    sum(mscf) as mscf,
    round(sum(mscf) * 2.83168466e-8, 6) as bcm
from {{ ref('stg_nigeria_flare_state') }}
group by 1, 2
order by month
