select
    country,
    year,
    try_cast(oil_bbl as bigint) as oil_bbl,
    try_cast(condensate_bbl as bigint) as condensate_bbl,
    try_cast(oil_plus_condensate_bbl as bigint) as oil_plus_condensate_bbl,
    source_name,
    source_url,
    source_page
from {{ ref('nuprc_production_annual') }}
