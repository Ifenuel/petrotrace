select *
from {{ ref('stg_nigeria_company_watchlist') }}
where company <> 'Rainoil Limited'
   or licensing_2025_status not like '%PPL 2A50%'
   or licensing_2025_status not like '%PPL 2A51%'
