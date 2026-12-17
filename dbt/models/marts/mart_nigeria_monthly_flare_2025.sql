select
    g.month,
    g.year,
    g.month_name,
    g.gas_ag_mmscf,
    g.gas_nag_mmscf,
    g.gas_produced_mmscf,
    f.flared_mmscf,
    f.pct_flared,
    round(f.flared_mmscf / 1000.0, 2) as flared_bscf,
    round(g.gas_produced_mmscf / 1000.0, 2) as gas_produced_bscf,
    g.avg_daily_mmscfd,
    g.source_name,
    g.source_url,
    f.source_page as flare_source_page
from {{ ref('stg_nuprc_gas_monthly_2025') }} g
join {{ ref('stg_nuprc_flare_monthly_2025') }} f on f.month = g.month
order by g.month
