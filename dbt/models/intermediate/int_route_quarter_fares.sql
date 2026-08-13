{#
  Nonstop-restricted fare outcome, route-carrier-quarter grain
  (2026-08-10 decision: nonstop-only is the analysis sample -- see the
  amendment log for the full reasoning, including why the original
  all-itinerary-type sample understated entry events and mismeasured what
  "entry" means).

  Built on stg_db1b_market, which already carries the single-carrier
  restriction, $50/99.5th-percentile fare bounds, CPI deflation, and
  metro-collapse -- this model adds only the nonstop join on top. (Note:
  nonstop implies single-carrier by construction, so the join here is not
  fighting stg_db1b_market's existing filter, just narrowing it further.)

  This is the actual outcome table for Module 4: incumbent average
  nonstop fare, by route and quarter, restricted to the nonstop product.
#}

with nonstop_market as (

    select s.*
    from {{ ref('stg_db1b_market') }} s
    inner join {{ ref('int_nonstop_markets') }} ns
        on s.mkt_id = ns.mkt_id and ns.is_nonstop

)

select
    origin_metro,
    dest_metro,
    tk_carrier as carrier,
    year,
    quarter,
    avg(mkt_fare_real_2015q1) as avg_fare_real_2015q1,
    sum(passengers) as passengers,
    count(*) as row_count,
    bool_or(is_covid_excluded_quarter) as is_covid_excluded_quarter
from nonstop_market
group by origin_metro, dest_metro, tk_carrier, year, quarter
