with monthly as (
    select * from {{ ref('mart_nigeria_flare_state_monthly') }}
),
bounds as (
    select
        max(month) as latest_month,
        strftime(strptime(max(month), '%Y-%m') - interval 1 month, '%Y-%m') as prev_month,
        strftime(strptime(max(month), '%Y-%m') - interval 11 month, '%Y-%m') as last12_start,
        strftime(strptime(max(month), '%Y-%m') - interval 12 month, '%Y-%m') as prev12_end,
        strftime(strptime(max(month), '%Y-%m') - interval 23 month, '%Y-%m') as prev12_start
    from monthly
),
agg as (
    select
        m.state,
        max(m.latitude) as latitude,
        max(m.longitude) as longitude,
        sum(case when m.month = b.latest_month then m.mscf else 0 end) as latest_mscf,
        sum(case when m.month = b.prev_month then m.mscf else 0 end) as prev_month_mscf,
        sum(case when m.month between b.last12_start and b.latest_month then m.mscf else 0 end) as last12_mscf,
        sum(case when m.month between b.prev12_start and b.prev12_end then m.mscf else 0 end) as prev12_mscf,
        max(case when m.month = b.latest_month then 1 else 0 end) as reported_latest
    from monthly m
    cross join bounds b
    group by m.state
),
windows as (
    select
        a.*,
        sum(latest_mscf) over () as total_latest_mscf,
        sum(last12_mscf) over () as total_last12_mscf
    from agg a
    where reported_latest = 1 or last12_mscf > 0
)
select
    w.state,
    b.latest_month,
    round(w.latest_mscf, 0) as latest_mscf,
    round(w.latest_mscf * 2.83168466e-8, 3) as latest_bcm,
    round(w.latest_mscf * 100.0 / nullif(w.total_latest_mscf, 0), 2) as latest_share_pct,
    round(w.prev_month_mscf, 0) as prev_month_mscf,
    round((w.latest_mscf / nullif(w.prev_month_mscf, 0) - 1) * 100, 1) as mom_pct,
    round(w.last12_mscf, 0) as last12_mscf,
    round(w.last12_mscf * 2.83168466e-8, 3) as last12_bcm,
    round(w.last12_mscf * 100.0 / nullif(w.total_last12_mscf, 0), 2) as last12_share_pct,
    round((w.last12_mscf / nullif(w.prev12_mscf, 0) - 1) * 100, 1) as yoy_pct,
    round(w.latitude, 4) as latitude,
    round(w.longitude, 4) as longitude,
    row_number() over (order by w.latest_mscf desc) as rank_latest,
    row_number() over (order by w.last12_mscf desc) as rank_last12
from windows w
cross join bounds b
order by w.last12_mscf desc
