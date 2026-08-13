{#
  T-100 Domestic Segment staging: seats, departures, aircraft type,
  capacity. Filtered to scheduled passenger service only -- a
  unit-of-analysis decision, not a null-handling fix (see PROGRESS.md,
  2026-08-06, "T-100 service class filter"). Source: 14 CFR 291.45(c)(1).
  G/P are cargo-only, L is nonscheduled/charter; none compete on posted
  fares the way scheduled passenger service does.

  Corrected 2026-08-10: this filter does NOT remove 100% of blank-
  UNIQUE_CARRIER rows -- that was true on the 1-month smoke test (all 48
  blanks were CLASS='L') but false at full scale: 51 of 3,362,519 CLASS='F'
  rows also have a blank UNIQUE_CARRIER (small carriers, same pattern as
  the L-class case -- CARRIER is always populated for these rows, e.g.
  carrier '2HQ' on EWB/HPN/SRQ/PWM/MLB/VRB commuter routes in 2018). This
  is the coalesce(UNIQUE_CARRIER, CARRIER) fix the original Module 1 note
  flagged as an alternative to the CLASS filter but never implemented,
  since the CLASS filter alone looked sufficient on the smoke-test sample.
  See PROGRESS.md for the full-scale finding.

  Also found in the same investigation, same 51 rows exactly: REGION is
  blank too (both fields are blank on precisely the same rows -- BTS's own
  carrier-master lookup is missing for these small operators, not two
  independent gaps). Unlike UNIQUE_CARRIER, there is no fallback column in
  this file to coalesce REGION from, so it's left NULL (via nullif) rather
  than silently left as a misleading empty string, and tested at
  severity:warn (schema.yml) since there's no data-driven fix available --
  flagged, not hidden, per this project's standard for a real but
  unfixable-from-this-data anomaly.
#}

with source as (

    select
        YEAR                  as year,
        QUARTER               as quarter,
        MONTH                 as month,
        ORIGIN                as origin,
        DEST                  as dest,
        coalesce(nullif(UNIQUE_CARRIER, ''), CARRIER) as unique_carrier,
        CARRIER               as carrier,
        AIRLINE_ID            as airline_id,
        DEPARTURES_SCHEDULED  as departures_scheduled,
        DEPARTURES_PERFORMED  as departures_performed,
        SEATS                 as seats,
        PASSENGERS            as passengers,
        DISTANCE              as distance,
        DISTANCE_GROUP        as distance_group,
        CLASS                 as service_class,
        AIRCRAFT_TYPE         as aircraft_type,
        AIRCRAFT_GROUP        as aircraft_group,
        AIRCRAFT_CONFIG       as aircraft_config,
        nullif(REGION, '')    as region
    from {{ raw_source('t100_segment') }}

),

-- Cleaning rule (locked 2026-08-06, not in the original build plan text):
-- scheduled passenger service only.
scheduled_passenger_only as (

    select *
    from source
    where service_class = 'F'

),

final as (

    select
        *,
        {{ is_covid_quarter('year', 'quarter') }} as is_covid_excluded_quarter
    from scheduled_passenger_only

)

select * from final
