select
    company,
    year,
    spill_count,
    round(estimated_quantity, 2) as estimated_quantity,
    round(recovered_quantity, 2) as recovered_quantity
from {{ ref('stg_nigeria_operator_spills') }}
where year between 2024 and 2026
order by year desc, estimated_quantity desc
