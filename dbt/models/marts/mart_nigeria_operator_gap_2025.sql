with gas as (
    select
        operator_key,
        operator,
        contract_type,
        gas_ag_mmscf,
        gas_nag_mmscf,
        gas_produced_mmscf,
        gas_utilised_mmscf,
        flared_mmscf,
        shrinkage_mmscf,
        pct_flared_reported,
        source_name as gas_source_name,
        source_url as gas_source_url,
        source_page as gas_source_page
    from {{ ref('stg_nuprc_operator_gas_2025') }}
),
oil as (
    select
        operator_key,
        operator,
        contract_type,
        oil_bpd,
        condensate_bpd,
        oil_plus_condensate_bpd,
        oil_bbl,
        condensate_bbl,
        oil_plus_condensate_bbl,
        source_name as oil_source_name,
        source_url as oil_source_url,
        source_page as oil_source_page
    from {{ ref('stg_nuprc_operator_oil_2025') }}
),
keys as (
    select operator_key from gas
    union
    select operator_key from oil
),
combined as (
    select
        k.operator_key,
        coalesce(g.operator, o.operator) as operator,
        coalesce(g.contract_type, o.contract_type) as contract_type,
        g.gas_ag_mmscf,
        g.gas_nag_mmscf,
        g.gas_produced_mmscf,
        g.gas_utilised_mmscf,
        g.flared_mmscf,
        g.shrinkage_mmscf,
        g.pct_flared_reported,
        o.oil_bpd,
        o.condensate_bpd,
        o.oil_plus_condensate_bpd,
        o.oil_bbl,
        o.condensate_bbl,
        o.oil_plus_condensate_bbl,
        case when o.oil_plus_condensate_bbl > 0
            then round(g.flared_mmscf * 28316.8466 / o.oil_plus_condensate_bbl, 2)
        end as flare_intensity_m3_per_bbl,
        case when g.gas_produced_mmscf > 0
            then round(g.flared_mmscf * 100.0 / g.gas_produced_mmscf, 2)
        end as pct_of_own_gas_flared,
        g.operator_key is not null as in_gas_table,
        o.operator_key is not null as in_oil_table,
        g.gas_source_name,
        g.gas_source_url,
        g.gas_source_page,
        o.oil_source_name,
        o.oil_source_url,
        o.oil_source_page
    from keys k
    left join gas g on g.operator_key = k.operator_key
    left join oil o on o.operator_key = k.operator_key
),
totals as (
    select
        sum(flared_mmscf) as total_flared_mmscf,
        sum(oil_plus_condensate_bbl) as total_liquids_bbl,
        round(sum(flared_mmscf) * 28316.8466 / nullif(sum(oil_plus_condensate_bbl), 0), 2) as national_avg_intensity_m3_per_bbl
    from combined
)
select
    c.*,
    t.total_flared_mmscf,
    t.total_liquids_bbl,
    t.national_avg_intensity_m3_per_bbl,
    round(c.flared_mmscf * 100.0 / nullif(t.total_flared_mmscf, 0), 2) as share_of_national_flared_pct,
    round(c.flare_intensity_m3_per_bbl - t.national_avg_intensity_m3_per_bbl, 2) as intensity_gap_m3_per_bbl,
    case when c.oil_plus_condensate_bbl > 0 and c.flare_intensity_m3_per_bbl is not null
        then round(greatest((c.flare_intensity_m3_per_bbl - t.national_avg_intensity_m3_per_bbl) * c.oil_plus_condensate_bbl / 28316.8466, 0), 0)
    end as excess_mmscf_above_national_avg,
    row_number() over (order by c.flared_mmscf desc nulls last, c.operator) as rank_by_flared,
    row_number() over (partition by c.in_oil_table order by c.flare_intensity_m3_per_bbl desc nulls last, c.operator) as rank_by_intensity
from combined c
cross join totals t
order by c.flared_mmscf desc nulls last, c.operator
