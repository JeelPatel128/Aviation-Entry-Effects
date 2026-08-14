{#
  Seat capacity per route-carrier-quarter, from T-100 Segment. T-100 is
  segment-level (nonstop by definition -- it has no itinerary/connection
  concept at all, unlike DB1B), so no nonstop join is needed here the way
  int_carrier_presence needed one for DB1B Market.

  Built from stg_t100_segment (already CLASS='F' scheduled-passenger-only
  filtered) aggregated monthly data up to quarterly grain, metro-collapsed
  to match the Market-based route definition used everywhere else.
#}

with source as (

    select
        coalesce(om.metro_code, s.origin) as origin_metro,
        coalesce(dm.metro_code, s.dest)   as dest_metro,
        s.unique_carrier as carrier,
        s.year,
        s.quarter,
        s.seats,
        s.passengers,
        s.departures_performed
    from {{ ref('stg_t100_segment') }} s
    left join {{ ref('seed_metro_collapse') }} om on s.origin = om.airport_code
    left join {{ ref('seed_metro_collapse') }} dm on s.dest = dm.airport_code

)

select
    origin_metro,
    dest_metro,
    carrier,
    year,
    quarter,
    sum(seats) as seats,
    sum(passengers) as t100_passengers,
    sum(departures_performed) as departures,
    case when sum(seats) > 0 then sum(passengers) * 1.0 / sum(seats) end as load_factor
from source
group by origin_metro, dest_metro, carrier, year, quarter
