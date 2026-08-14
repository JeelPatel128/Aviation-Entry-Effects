{#
  Route-carrier-quarter fact table (build plan's model list) -- the
  primary Module 4 estimation panel. Nonstop-restricted throughout
  (2026-08-10 decision).

  Grain: (origin_metro, dest_metro, carrier, year, quarter). Left-joins
  int_route_quarter_fares (DB1B, 10%-sample passengers and fares) to
  int_route_quarter_capacity (T-100, full-census seats/departures/load
  factor) -- these are two different passenger measures from two
  different BTS surveys with different sampling, kept as separate
  columns (db1b_passengers vs t100_passengers), not blended into one
  number. Carrier codes are assumed to align across DB1B and T-100 (both
  are BTS's own carrier master coding) -- not independently
  cross-validated between the two datasets this round.
#}

select
    coalesce(f.origin_metro, c.origin_metro) as origin_metro,
    coalesce(f.dest_metro, c.dest_metro) as dest_metro,
    coalesce(f.carrier, c.carrier) as carrier,
    coalesce(f.year, c.year) as year,
    coalesce(f.quarter, c.quarter) as quarter,
    f.avg_fare_real_2015q1,
    f.passengers as db1b_passengers,
    f.row_count as db1b_row_count,
    f.is_covid_excluded_quarter,
    c.seats,
    c.t100_passengers,
    c.departures,
    c.load_factor
from {{ ref('int_route_quarter_fares') }} f
full outer join {{ ref('int_route_quarter_capacity') }} c
    on f.origin_metro = c.origin_metro and f.dest_metro = c.dest_metro
   and f.carrier = c.carrier and f.year = c.year and f.quarter = c.quarter
