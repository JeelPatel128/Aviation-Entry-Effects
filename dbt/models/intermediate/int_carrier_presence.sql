{#
  Carrier passenger presence per route-quarter, nonstop-restricted
  (2026-08-10 decision) -- the input to entry-event detection
  (fct_entry_events). Grain: (origin_metro, dest_metro, carrier, year,
  quarter). Every carrier, not just designated entrants: incumbents need
  presence too, for the pre/post fare comparison and for identifying
  never-treated routes.

  Deliberately built from raw_source('db1b_market'), NOT ref('stg_db1b_market'):
  stg_db1b_market's fare-bounds filter ($50 floor / 99.5th percentile
  ceiling) is about the fare OUTCOME's measurement validity, not about
  whether a carrier is operationally present on a route. A flight that
  happens to log an outlier fare is still a flight that happened --
  filtering it out here would mean an entrant's presence could be
  undercounted for reasons that have nothing to do with entry detection.
  (int_route_quarter_fares.sql, by contrast, DOES build on stg_db1b_market,
  since that one is measuring the fare outcome itself.)
#}

with base as (

    select
        m.MktID as mkt_id,
        m.TkCarrier as carrier,
        m.Year as year,
        m.Quarter as quarter,
        coalesce(om.metro_code, m.Origin) as origin_metro,
        coalesce(dm.metro_code, m.Dest)   as dest_metro,
        m.Passengers as passengers
    from {{ raw_source('db1b_market') }} m
    inner join {{ ref('int_nonstop_markets') }} ns
        on m.MktID = ns.mkt_id and ns.is_nonstop
    left join {{ ref('seed_metro_collapse') }} om on m.Origin = om.airport_code
    left join {{ ref('seed_metro_collapse') }} dm on m.Dest = dm.airport_code

)

select
    origin_metro,
    dest_metro,
    carrier,
    year,
    quarter,
    sum(passengers) as passengers,
    count(*) as row_count,
    {{ is_covid_quarter('year', 'quarter') }} as is_covid_excluded_quarter
from base
group by origin_metro, dest_metro, carrier, year, quarter
