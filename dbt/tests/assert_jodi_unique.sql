select country_code, period, count(*) as n
from {{ ref('stg_jodi_oil') }}
group by 1, 2
having count(*) > 1
