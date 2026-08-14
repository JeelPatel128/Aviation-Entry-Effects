{#
  Route dimension (build plan's model list). Thin wrapper over
  int_route_characteristics with a stable surrogate key, nonstop-
  restricted routes only (15,788 routes as of the 2026-08-10 decision).
  Snapshotted (see snapshots/dim_route_snapshot.sql) to track routes
  appearing and disappearing over time, per the build plan's dbt-tests
  list ("dbt snapshot on dim_route to track routes appearing and
  disappearing").
#}

select
    {{ dbt_utils.generate_surrogate_key(['origin_metro', 'dest_metro']) }} as route_id,
    origin_metro,
    dest_metro,
    distance,
    distance_decile,
    origin_hub,
    dest_hub,
    origin_census_region
from {{ ref('int_route_characteristics') }}
