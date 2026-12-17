select state
from {{ ref('mart_nigeria_flare_state_ranking') }}
group by state
having count(*) > 1
