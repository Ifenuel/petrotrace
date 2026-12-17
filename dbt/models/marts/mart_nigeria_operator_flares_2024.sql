with total as (
    select value * 1000.0 as total_mmscf
    from {{ ref('stg_context_metrics') }}
    where metric = 'neiti_gas_flared_bscf'
),
op as (
    select operator, parent, flared_mmscf, source_name, source_url, source_page
    from {{ ref('stg_neiti_operator_flares') }}
    where country = 'Nigeria' and year = 2024
)
select
    o.operator,
    o.parent,
    2024 as year,
    o.flared_mmscf,
    round(o.flared_mmscf * 2.83168466e-5, 6) as flared_bcm,
    round(o.flared_mmscf / t.total_mmscf * 100, 2) as share_of_reported_flaring_pct,
    o.source_name,
    o.source_url,
    o.source_page
from op o
cross join total t
order by o.flared_mmscf desc
