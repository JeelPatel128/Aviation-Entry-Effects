{#
  Market-level (route-quarter) fact table (build plan's model list).
  Nonstop-restricted. Grain: (origin_metro, dest_metro, year, quarter).

  incumbent_avg_fare_real_2015q1: passenger-weighted average of
  int_route_quarter_fares.avg_fare_real_2015q1 across carriers NOT in the
  designated-entrant list -- a weighted average of already-carrier-level
  averages (weights = each carrier's own DB1B passenger count on that
  route-quarter), not a row-level reweighting back to raw Market data.
  Documented approximation, not exact.

  hhi: Herfindahl-Hirschman Index on the 0-10,000 scale (standard
  antitrust convention: sum of squared percentage market shares), computed
  from DB1B passenger shares across all carriers present (entrants
  included, since HHI describes the route's actual competitive structure,
  not just the incumbent side) -- inherits the single-carrier + fare-bounds
  filtering already documented as a limitation for int_route_quarter_fares
  elsewhere in this project (README).

  route_load_factor: deliberately uses T-100's own passenger count
  (t100_passengers, full census), NOT db1b_passengers (a 10% sample), as
  the numerator against T-100's seats (also full census) -- caught before
  this shipped: an earlier version divided the 10%-sample DB1B passenger
  count by the full-census T-100 seat count, producing an impossible
  ~11.6% average "load factor" (real load factors run 75-85%) instead of
  the correct ~68% this model now produces, matching
  int_route_quarter_capacity's own (correctly-scaled) load_factor field.
#}

{% set entrants = ['WN', 'NK', 'F9', 'G4', 'SY', 'MX', 'B6'] %}
{% set entrants_sql = "('" + "','".join(entrants) + "')" %}

with route_quarter_carriers as (

    select *
    from {{ ref('fct_route_carrier_quarter') }}
    where db1b_passengers is not null

),

shares as (

    select
        *,
        db1b_passengers * 1.0 / nullif(sum(db1b_passengers) over (partition by origin_metro, dest_metro, year, quarter), 0) as market_share
    from route_quarter_carriers

)

select
    origin_metro,
    dest_metro,
    year,
    quarter,
    sum(db1b_passengers) as total_passengers,
    sum(t100_passengers) as total_t100_passengers,
    sum(seats) as total_seats,
    case when sum(seats) > 0 then sum(t100_passengers) * 1.0 / sum(seats) end as route_load_factor,
    sum(power(market_share * 100, 2)) as hhi,
    count(distinct carrier) as n_carriers,
    sum(case when carrier in {{ entrants_sql }} then db1b_passengers else 0 end) as entrant_passengers,
    sum(case when carrier not in {{ entrants_sql }} then avg_fare_real_2015q1 * db1b_passengers else 0 end)
        / nullif(sum(case when carrier not in {{ entrants_sql }} then db1b_passengers else 0 end), 0)
        as incumbent_avg_fare_real_2015q1,
    bool_or(is_covid_excluded_quarter) as is_covid_excluded_quarter
from shares
group by origin_metro, dest_metro, year, quarter
