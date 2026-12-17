select
    p.country,
    p.year,
    p.jodi_valid_months,
    p.jodi_missing_months,
    p.jodi_oil_million_bbl,
    p.wb_oil_million_bbl,
    p.nuprc_oil_million_bbl,
    p.nuprc_total_million_bbl,
    p.jodi_vs_wb_pct,
    p.jodi_vs_nuprc_oil_pct,
    p.flare_bcm,
    p.flaring_intensity_m3_per_bbl,
    case
        when p.jodi_missing_months = 12 then 'HOLD'
        when abs(coalesce(p.jodi_vs_wb_pct, 0)) > 5 then 'CHECK'
        when abs(coalesce(p.jodi_vs_nuprc_oil_pct, 0)) > 1 then 'CHECK'
        else 'OK'
    end as reconciliation_status,
    case
        when p.jodi_missing_months = 12 then 'JODI has no usable crude oil production months for this year.'
        when abs(coalesce(p.jodi_vs_nuprc_oil_pct, 0)) > 1 then 'JODI crude oil total differs from NUPRC reconciled oil total by more than 1%.'
        when abs(coalesce(p.jodi_vs_wb_pct, 0)) > 5 then 'JODI crude oil total differs from World Bank oil production by more than 5%.'
        else 'Sources are within the one percent or five percent tolerance used here.'
    end as status_reason
from {{ ref('mart_country_production_annual') }} p
order by p.country, p.year
