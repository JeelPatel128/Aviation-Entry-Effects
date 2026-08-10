{#
  Engine-specific construct (logged in PROGRESS.md per instruction).

  DuckDB target: resolves to {{ source('raw_bts', dataset) }}, which
  dbt-duckdb backs with read_parquet() via the `external_location` meta key
  on each source table (see models/staging/sources.yml) -- this is what
  makes the raw parquet cache show up as a real node in `dbt docs generate`
  lineage instead of disappearing into an opaque macro call, which an
  earlier version of this macro did (found and fixed 2026-08-06, see
  PROGRESS.md).

  BigQuery target: once Module 1's GCS/BigQuery load happens, this branch
  will reference the already-loaded raw table
  (`{{ target.project }}.{{ var('bq_raw_dataset') }}.<dataset>`) directly,
  since sources.yml's external_location meta is DuckDB-specific and a
  BigQuery-target sources.yml would need its own (schema-only) source
  definitions -- not done yet, noted as a Module 2 BigQuery-cutover
  follow-up in PROGRESS.md. Every staging model's cleaning logic downstream
  of this macro is unchanged either way regardless of which branch runs.
#}
{% macro raw_source(dataset) %}
  {% if target.type == 'duckdb' %}
    {{ source('raw_bts', dataset) }}
  {% elif target.type == 'bigquery' %}
    `{{ target.project }}.{{ var("bq_raw_dataset", "aviation_raw") }}.{{ dataset }}`
  {% else %}
    {{ exceptions.raise_compiler_error("raw_source(): unsupported target type " ~ target.type) }}
  {% endif %}
{% endmacro %}
