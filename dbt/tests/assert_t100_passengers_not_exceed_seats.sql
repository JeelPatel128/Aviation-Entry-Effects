{#
  Build plan custom test: "no route-quarter has more passengers than seats."
  Implemented at the T-100 segment-carrier-month grain (staging), the
  finest grain where both fields co-occur in one row. The build plan's
  literal "route-quarter" grain is a mart-layer aggregation not built yet;
  this is the staging-level version of the same data-quality concern and
  will still be true of the aggregate if it's true here.

  severity: warn (2026-08-06, per instruction). Investigated on a 1-month
  sample first (2 of 23,115 rows, both off by exactly 1) -- that
  characterization did NOT hold up at full scale and is corrected here
  rather than left stale (2026-08-09, on the complete 136-month dataset,
  3,362,519 rows): **190 rows (0.0057%)**. 118 of the 190 are off by
  exactly 1 (the same minor pattern as the sample suggested), but there's
  a real tail beyond that, up to 276 passengers over seats on some
  Hawaii inter-island rows. Spread across **36 different carriers**,
  including several of this study's own designated entrants (NK 18 rows,
  F9 7, G4 2, B6 1, SY 1) -- not concentrated in one small/irregular
  operator, so no single clean causal story is claimed here. Most likely
  explanation, not confirmed: SEATS is a single monthly figure that may
  not capture a mid-month aircraft/configuration swap to a higher-capacity
  substitute, while PASSENGERS reflects actual boardings across the whole
  month. Still a tiny fraction of rows either way. Kept at warn on
  magnitude; if this fraction grows materially on future data, that's the
  signal to escalate back to error.
#}
{{ config(severity='warn') }}

select *
from {{ ref('stg_t100_segment') }}
where passengers > seats
