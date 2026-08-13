{#
  Static, time-invariant route characteristics for Module 3 matching:
  distance decile, hub status, and Census region. Grain: one row per
  (origin_metro, dest_metro), nonstop-restricted (2026-08-10 decision).

  Hub proxy: top 20 metros by total nonstop passenger volume (origin-side
  + dest-side combined) within this same nonstop-restricted population --
  NOT the official FAA large-hub classification, and recomputed on the
  nonstop sample specifically rather than reusing the broader-population
  proxy from the pre-decision analysis, so it's internally consistent with
  the sample this now feeds.

  Census region: build plan says "Census region" (singular) as a matching
  covariate without specifying which endpoint of a directional route --
  judgment call, documented as such: uses the ORIGIN's region. A metro
  group can span more than one state (e.g. WAS = DCA/IAD in VA, BWI in
  MD), so max(state) per metro is used to pick a representative state --
  verified safe: every metro group in seed_metro_collapse has all its
  airports within a single Census region even when they span states (VA
  and MD are both "South"), so this never produces a wrong region, only a
  displayed state code that could differ from the specific route's actual
  origin airport.

  Distance: MktDistance is the same physical O-D distance every quarter,
  but metro-collapsing can combine airports with slightly different exact
  distances (e.g. JFK-LAX vs EWR-LAX under "NYC-LAX") -- averaged, not a
  hack, a genuine small aggregation over near-identical values.
#}

with nonstop_market_rows as (

    select
        m.MktID          as mkt_id,
        coalesce(om.metro_code, m.Origin) as origin_metro,
        coalesce(dm.metro_code, m.Dest)   as dest_metro,
        m.MktDistance     as distance,
        m.OriginState     as origin_state,
        m.Passengers      as passengers
    from {{ raw_source('db1b_market') }} m
    inner join {{ ref('int_nonstop_markets') }} ns
        on m.MktID = ns.mkt_id and ns.is_nonstop
    left join {{ ref('seed_metro_collapse') }} om on m.Origin = om.airport_code
    left join {{ ref('seed_metro_collapse') }} dm on m.Dest = dm.airport_code

),

metro_volume as (

    select metro, sum(passengers) as total_passengers
    from (
        select origin_metro as metro, passengers from nonstop_market_rows
        union all
        select dest_metro as metro, passengers from nonstop_market_rows
    )
    group by metro

),

hub_metros as (

    select metro
    from metro_volume
    order by total_passengers desc
    limit 20

),

route_base as (

    select
        origin_metro,
        dest_metro,
        avg(distance) as distance,
        max(origin_state) as origin_state
    from nonstop_market_rows
    group by origin_metro, dest_metro

)

select
    route_base.origin_metro,
    route_base.dest_metro,
    route_base.distance,
    ntile(10) over (order by route_base.distance) as distance_decile,
    route_base.origin_metro in (select metro from hub_metros) as origin_hub,
    route_base.dest_metro in (select metro from hub_metros) as dest_hub,
    coalesce(osr.census_region, 'Other/Territory') as origin_census_region
from route_base
left join {{ ref('seed_state_census_region') }} osr
    on route_base.origin_state = osr.state_code
