-- Gross profit minus opex must equal operating income (within $1K rounding).
select *
from {{ ref('fct_quarterly_financials') }}
where abs(gross_profit - opex - operating_income) > 1000
