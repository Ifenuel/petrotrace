select country, year, flare_bcm
from {{ ref('stg_wb_flare') }}
where flare_bcm < 0
