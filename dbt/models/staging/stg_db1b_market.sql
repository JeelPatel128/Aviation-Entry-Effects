{#
  DB1B Market staging: fare, passenger, and O&D data restricted to the
  population usable for the fare outcome. Every cleaning rule from the
  build plan's "Cleaning rules to implement in staging" is its own CTE
  below, in the order applied (single-carrier restriction first, since the
  fare-outlier bounds are computed on the population the fare outcome
  actually represents, not on interline fares we're about to discard
  anyway). Rows-in/rows-out per rule: see scripts/funnel_report.py, not
  duplicated as SQL here to keep this model a single clean SELECT chain.
#}

with source as (

    select
        MktID              as mkt_id,
        MktCoupons         as mkt_coupons,
        Year               as year,
        Quarter            as quarter,
        Origin             as origin,
        OriginAirportID    as origin_airport_id,
        OriginCityMarketID as origin_city_market_id,
        OriginState        as origin_state,
        Dest               as dest,
        DestAirportID      as dest_airport_id,
        DestCityMarketID   as dest_city_market_id,
        DestState          as dest_state,
        TkCarrier          as tk_carrier,
        OpCarrier          as op_carrier,
        TkCarrierChange    as tk_carrier_change,
        OpCarrierChange    as op_carrier_change,
        BulkFare           as bulk_fare,
        Passengers         as passengers,
        MktFare            as mkt_fare,
        MktDistance        as mkt_distance,
        MktDistanceGroup   as mkt_distance_group,
        MktGeoType         as mkt_geo_type,
        ItinGeoType        as itin_geo_type
    from {{ raw_source('db1b_market') }}

),

-- Cleaning rule: "Restrict to single-carrier itineraries for the fare
-- outcome. Interline fare allocation is not reliable." A carrier change on
-- either the ticketing or operating leg means the fare can't be cleanly
-- attributed to one carrier.
single_carrier as (

    select *
    from source
    where tk_carrier_change = 0
      and op_carrier_change = 0

),

-- Cleaning rule: "Drop fares below $50 or above the 99.5th percentile
-- within each year." $50 (not the build plan's original $20) per DOT's own
-- stated average-fare screening practice -- moderate-confidence source, see
-- PROGRESS.md and the build-plan amendment log, 2026-08-06. Computed on the
-- single-carrier population above, not the raw population, since that's
-- the population the fare outcome represents. percentile_cont() is a local
-- macro, not the bare SQL function -- DuckDB has no PERCENTILE_CONT (see
-- macros/percentile_cont.sql and PROGRESS.md's engine-specific constructs
-- list).
fare_bounds as (

    select
        *,
        {{ percentile_cont('mkt_fare', 0.995) }} over (partition by year) as year_p995_fare
    from single_carrier

),

fare_filtered as (

    select *
    from fare_bounds
    where mkt_fare >= 50
      and mkt_fare <= year_p995_fare

),

-- Cleaning rule: "Deflate all fares to constant dollars using CPI."
-- Base quarter and source documented in seeds/seed_cpi_quarterly.csv /
-- schema.yml (FRED CPIAUCNS, base = 2015 Q1).
deflated as (

    select
        fare_filtered.*,
        cpi.cpi_deflator_to_2015q1,
        fare_filtered.mkt_fare * cpi.cpi_deflator_to_2015q1 as mkt_fare_real_2015q1
    from fare_filtered
    left join {{ ref('seed_cpi_quarterly') }} as cpi
        on fare_filtered.year = cpi.year
       and fare_filtered.quarter = cpi.quarter

),

-- Cleaning rule: "Collapse metro areas, not airports." A plain join
-- against a seed table (not a CASE WHEN macro) so the mapping is a single
-- engine-neutral asset instead of embedded SQL logic duplicated per model.
-- COALESCE to the airport's own code for every airport not in a defined
-- metro group (i.e. most airports are their own singleton "metro").
metro_collapsed as (

    select
        deflated.*,
        coalesce(origin_metro.metro_code, deflated.origin) as origin_metro,
        coalesce(dest_metro.metro_code, deflated.dest)     as dest_metro
    from deflated
    left join {{ ref('seed_metro_collapse') }} as origin_metro
        on deflated.origin = origin_metro.airport_code
    left join {{ ref('seed_metro_collapse') }} as dest_metro
        on deflated.dest = dest_metro.airport_code

),

-- Cleaning rule: "Keep the rows, flag them, drop them from the causal
-- sample" (build plan, Design decisions). Flag only -- never filtered out
-- here. Estimation-sample exclusion happens downstream (Module 4, not
-- built yet).
final as (

    select
        *,
        {{ is_covid_quarter('year', 'quarter') }} as is_covid_excluded_quarter
    from metro_collapsed

)

select * from final
