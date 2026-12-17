select
    metric,
    year,
    try_cast(value as double) as value,
    unit,
    source_name,
    source_url,
    source_page
from {{ ref('context_metrics') }}
