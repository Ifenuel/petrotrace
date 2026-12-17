select
    month,
    year,
    spill_count,
    round(estimated_quantity, 2) as estimated_quantity,
    round(recovered_quantity, 2) as recovered_quantity,
    missing_quantity,
    missing_coordinates
from {{ ref('stg_nigeria_spills_monthly') }}
where year between 2024 and 2026
order by month
