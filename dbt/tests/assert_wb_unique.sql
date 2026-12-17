select country, year, count(*) as n
from {{ ref('stg_wb_flare') }}
group by 1, 2
having count(*) > 1
