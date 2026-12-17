select metric, year, value, unit, source_name, source_url, source_page
from {{ ref('stg_context_metrics') }}
