select *
from {{ ref('mart_nigeria_flare_state_monthly') }}
where month = (select max(month) from {{ ref('mart_nigeria_flare_state_monthly') }})
order by mscf desc
