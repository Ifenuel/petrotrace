select country, year
from {{ ref('mart_reconciliation_country_annual') }}
where country = 'Russia' and year in (2024, 2025) and reconciliation_status <> 'HOLD'
