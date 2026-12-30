-- Quarters must be 13 or 14 weeks apart (84 to 98 days).
select *
from (
    select
        quarter_end,
        datediff('day', lag(quarter_end) over (order by quarter_end), quarter_end) as gap_days
    from {{ ref('fct_quarterly_financials') }}
)
where gap_days is not null and gap_days not between 84 and 98
