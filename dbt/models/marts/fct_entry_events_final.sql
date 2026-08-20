{#
  Canonical entry-duration grouping (2026-08-19, PROGRESS.md Round 22):
  sustained / seasonal / transient -- the grouping this project reports
  and estimates on going forward. `fct_entry_events.duration_group`
  (sustained/transient/intermediate) is unchanged and still the raw,
  dbt-native rule; this model adds the seasonal split of 'intermediate'
  via `int_seasonal_classification` and folds non-seasonal intermediate
  events into 'transient', matching "transient(final) = strict transient
  + non-seasonal intermediate" (see that model's docstring for the full
  seasonality test definition and rationale).

  'sustained' and strict 'transient' pass through completely unchanged
  -- this model only touches the 'intermediate' bucket, so the sustained
  group's every downstream number (event study, presence rate, cohort
  count) is identical whether read from this model or the original.
#}

select
    e.*,
    case
        when e.duration_group in ('sustained', 'transient') then e.duration_group
        when e.duration_group = 'intermediate' and coalesce(s.seasonal_pattern, 'neither') != 'neither'
            then 'seasonal'
        else 'transient'
    end as duration_group_final
from {{ ref('fct_entry_events') }} e
left join {{ ref('int_seasonal_classification') }} s
    on e.origin_metro = s.origin_metro and e.dest_metro = s.dest_metro
   and e.entrant_carrier = s.entrant_carrier and e.entry_quarter_index = s.entry_quarter_index
