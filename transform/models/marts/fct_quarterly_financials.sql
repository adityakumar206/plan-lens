-- The clean quarterly table the model, app and Power BI read.
-- Q4 is not filed on its own, so Q4 = full year minus Q1 to Q3 (same as sec_data.py).

with facts as (

    select * from {{ ref('stg_sec_facts') }}

),

quarters as (

    select metric, period_end, value from facts where period_type = 'quarter'

),

years as (

    select metric, period_start, period_end, value from facts where period_type = 'year'

),

derived_q4 as (

    select
        y.metric,
        y.period_end,
        y.value - sum(q.value) as value
    from years y
    join quarters q
        on q.metric = y.metric
        and q.period_end > y.period_start
        and q.period_end < y.period_end
    group by y.metric, y.period_end, y.value
    having count(*) = 3

),

all_quarters as (

    select metric, period_end, value from quarters
    union all
    select d.metric, d.period_end, d.value
    from derived_q4 d
    where not exists (
        select 1 from quarters q
        where q.metric = d.metric and q.period_end = d.period_end
    )

),

pivoted as (

    select
        period_end as quarter_end,
        max(case when metric = 'revenue' then value end) as revenue,
        max(case when metric = 'gross_profit' then value end) as gross_profit,
        max(case when metric = 'opex' then value end) as opex,
        max(case when metric = 'operating_income' then value end) as operating_income
    from all_quarters
    group by period_end

),

complete as (

    select
        quarter_end,
        revenue,
        gross_profit,
        coalesce(opex, gross_profit - operating_income) as opex,
        operating_income,
        round(gross_profit / nullif(revenue, 0) * 100, 1) as gross_margin_pct
    from pivoted
    where revenue is not null
      and gross_profit is not null
      and operating_income is not null
    qualify row_number() over (order by quarter_end desc) <= 12

)

select * from complete
order by quarter_end
