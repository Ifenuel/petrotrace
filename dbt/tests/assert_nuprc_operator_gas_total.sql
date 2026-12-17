select *
from (
    select sum(flared_mmscf) as total
    from {{ ref('stg_nuprc_operator_gas_2025') }}
) t
where abs(total - 216256) > 5
