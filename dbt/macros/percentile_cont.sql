{#
  Engine-specific construct (logged in PROGRESS.md per instruction).

  DuckDB has no PERCENTILE_CONT (confirmed by testing directly -- it
  suggests "pi" as the closest match, which is not helpful). Its ordered-
  set aggregate is named quantile_cont(expr, fraction) instead, same
  semantics, different name. BigQuery implements the ANSI name
  PERCENTILE_CONT(expr, fraction) OVER (...) directly. This macro is the
  single place that difference lives, so every model calls one name.
#}
{% macro percentile_cont(column, fraction) %}
  {% if target.type == 'duckdb' %}
    quantile_cont({{ column }}, {{ fraction }})
  {% elif target.type == 'bigquery' %}
    percentile_cont({{ column }}, {{ fraction }})
  {% else %}
    {{ exceptions.raise_compiler_error("percentile_cont(): unsupported target type " ~ target.type) }}
  {% endif %}
{% endmacro %}
