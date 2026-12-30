-- One clean row per metric per period, keeping the most recently filed value.
-- Same logic as sec_data.py: duplicates come from the same period appearing in several filings.

with source as (

    select * from {{ source('raw', 'sec_facts') }}

),

typed as (

    select
        case tag
            when 'RevenueFromContractWithCustomerExcludingAssessedTax' then 'revenue'
            when 'Revenues' then 'revenue'
            when 'GrossProfit' then 'gross_profit'
            when 'OperatingExpenses' then 'opex'
            when 'OperatingIncomeLoss' then 'operating_income'
        end as metric,
        -- prefer the contract revenue tag when both revenue tags exist
        case tag when 'Revenues' then 2 else 1 end as tag_priority,
        try_to_date(period_start) as period_start,
        try_to_date(period_end) as period_end,
        val::number(38, 2) as value,
        form,
        try_to_date(filed) as filed_date,
        accession
    from source
    where form in ('10-Q', '10-K')

),

labeled as (

    select
        *,
        datediff('day', period_start, period_end) as period_days,
        case
            when datediff('day', period_start, period_end) between 80 and 100 then 'quarter'
            when datediff('day', period_start, period_end) between 350 and 380 then 'year'
            else 'other'
        end as period_type
    from typed
    where period_start is not null and period_end is not null

)

select
    metric,
    period_type,
    period_start,
    period_end,
    period_days,
    value,
    form,
    filed_date,
    accession
from labeled
where period_type in ('quarter', 'year')
qualify row_number() over (
    partition by metric, period_type, period_end
    order by tag_priority, filed_date desc, accession desc
) = 1
