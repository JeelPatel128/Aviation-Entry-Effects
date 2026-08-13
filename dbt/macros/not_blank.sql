{#
  Generic test: fails on NULL, empty string, or whitespace-only values.

  not_null alone missed the T-100 UNIQUE_CARRIER bug (PROGRESS.md,
  2026-08-10) for weeks: BTS's raw CSVs blank a field as an empty string,
  not SQL NULL, and not_null only tests IS NULL. A full sweep of every
  text-typed column across all four staging models (2026-08-10) found
  this same class of gap in T-100's REGION field too (same root cause,
  same 51 rows) -- this test exists so that class of bug can't recur
  silently in any key text column, not just the ones it happened to hit
  so far.

  Deliberately NOT applied to columns where blank is a legitimate,
  confirmed value (db1b_coupon.break_flag: 'X'/blank is a real binary
  flag convention, not a gap; otp.cancellation_code: blank is a 1:1
  correlate of a non-cancelled flight, confirmed directly). Applying it
  there would assert something false, the same mistake this project
  avoided elsewhere (e.g. stg_otp's uniqueness test).
#}

{% test not_blank(model, column_name) %}

select *
from {{ model }}
where {{ column_name }} is null
   or trim({{ column_name }}) = ''

{% endtest %}
