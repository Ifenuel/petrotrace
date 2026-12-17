select *
from (
    select sum(oil_plus_condensate_bbl) as total
    from {{ ref('stg_nuprc_operator_oil_2025') }}
) t
where abs(total - 589600527) > 2
