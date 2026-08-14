{#
  Snapshot of dim_route (build plan's dbt-tests list: "dbt snapshot on
  dim_route to track routes appearing and disappearing"). check strategy
  (not timestamp -- dim_route has no natural updated_at column; it's
  derived wholesale from the current nonstop-market universe each run).

  Honest limitation, not glossed over: a snapshot's value is in its
  history across independent runs over time, and this one is being
  created and first-run in the same session as every other model in this
  project -- so as of today it captures exactly one point in time and
  cannot yet show anything "appearing or disappearing." The
  infrastructure is real and correct; the history it exists to build
  starts accumulating from here, on future independent dbt runs (e.g.
  once GCP/BigQuery data refreshes happen), not retroactively.
#}

{% snapshot dim_route_snapshot %}

{{
    config(
        target_schema='snapshots',
        unique_key='route_id',
        strategy='check',
        check_cols=['distance', 'distance_decile', 'origin_hub', 'dest_hub', 'origin_census_region'],
    )
}}

select * from {{ ref('dim_route') }}

{% endsnapshot %}
