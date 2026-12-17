select
    company,
    year,
    try_cast(spill_count as integer) as spill_count,
    try_cast(estimated_quantity as double) as estimated_quantity,
    try_cast(recovered_quantity as double) as recovered_quantity
from {{ ref('nigeria_operator_spills') }}
