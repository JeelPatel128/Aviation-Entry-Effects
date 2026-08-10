{#
  ANSI-standard: expands to a plain OR-chain of equality checks, no
  engine-specific date functions. Used to FLAG covid rows, never to filter
  them out here -- "keep the rows, flag them, drop them from the causal
  sample" (build plan, Design decisions). Downstream (intermediate/mart
  layer, not built yet) is where estimation samples actually exclude them.
#}
{% macro is_covid_quarter(year_col, quarter_col) %}
  (
    {% for y, q in var('covid_excluded_quarters') %}
      ({{ year_col }} = {{ y }} and {{ quarter_col }} = {{ q }})
      {%- if not loop.last %} or {% endif %}
    {% endfor %}
  )
{% endmacro %}
