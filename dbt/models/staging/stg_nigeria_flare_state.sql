select
    name as state,
    month,
    try_cast(mscf as double) as mscf,
    try_cast(x as double) as longitude,
    try_cast(y as double) as latitude
from {{ ref('nigeria_flare_state_monthly') }}
