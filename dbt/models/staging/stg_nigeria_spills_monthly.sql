select
    month,
    year,
    try_cast(spill_count as integer) as spill_count,
    try_cast(estimated_quantity as double) as estimated_quantity,
    try_cast(recovered_quantity as double) as recovered_quantity,
    try_cast(missing_quantity as integer) as missing_quantity,
    try_cast(missing_coordinates as integer) as missing_coordinates
from {{ ref('nigeria_spills_monthly') }}
