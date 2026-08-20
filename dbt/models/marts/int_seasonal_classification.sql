{#
  Canonical seasonal-vs-transient(final) split of fct_entry_events'
  'intermediate' duration_group (2026-08-19, see PROGRESS.md Round 22
  amendment log). Round 9 (2026-08-13) first ran this diagnostic as an
  ad hoc, never-committed script and reported 69/80 (86.2%) intermediate
  events as seasonal. That script no longer exists; six faithful
  reconstruction attempts (PROGRESS.md Round 21) produced 22-32/80, not
  69/80, and the original's exact methodology is not recoverable from
  its prose description alone. Per instruction, this model does not
  attempt to reproduce that number -- it defines the canonical test on
  its own terms and is the number this project reports going forward.
  The Round 8-9 figures (69/80, 46/23/11, and every event-study/
  presence-rate table computed against that split) are WITHDRAWN, not
  reconciled -- see the amendment log.

  Definition, and why it's the right reading of "does this event show a
  seasonal return pattern" (build plan Step 3c only defines the binary
  sustained/transient/intermediate split at the dbt level; "seasonal"
  itself was never given a build-plan-level formal test, only Round 8's
  prose diagnostic -- this model is this project's own considered
  choice, not a literal spec):

  - **Window: relative periods T+1 through T+8**, not the full observed
    horizon (which runs to T+37 for the earliest cohorts). Chosen
    because (a) it matches the -4/+8 window used everywhere else in this
    project's event studies and pre-trend tests -- not an arbitrary new
    choice; (b) a full-horizon test conflates true recurring seasonality
    with late-horizon market exit or restructuring, which is a different
    phenomenon entirely; (c) it gives every event comparable exposure
    regardless of how early or late its cohort is, where a full-horizon
    test structurally favors early cohorts (more quarters to average
    over).
  - **COVID-excluded quarters are dropped from the window.** Passenger
    volume is structurally depressed for every carrier during COVID
    regardless of true seasonal pattern; including those quarters would
    bias the classification toward "below floor" for reasons that have
    nothing to do with seasonality.
  - **Winter = calendar Q1 (Jan-Mar) and Q4 (Oct-Dec); summer = Q2
    (Apr-Jun) and Q3 (Jul-Sep).** Standard US leisure-travel-season
    mapping (winter Caribbean/Florida snowbird travel, summer beach/ski-
    adjacent travel).
  - **Bidirectional majority rule**: an event passes if MORE THAN HALF
    of its observed winter quarters are below the 500-passenger floor
    AND more than half of its observed summer quarters are at or above
    it (summer-peaking), OR the reverse (winter-peaking) -- a route can
    be seasonal in either phase, and testing only one direction would
    miss real seasonal service running opposite the naive assumption.
  - **Requires at least one observed quarter in each season** (post-
    COVID-exclusion) to classify at all; otherwise 'neither' (genuinely
    insufficient data, not assumed non-seasonal).

  duration_group_final in fct_entry_events folds 'neither' into
  'transient' -- matching the original design intent that "transient
  (final)" means strict transient plus non-seasonal intermediate, not a
  new residual category.
#}

{% set pax_floor = 500 %}
{% set window_len = 8 %}
{% set winter_quarters = [1, 4] %}
{% set summer_quarters = [2, 3] %}

with intermediate_events as (

    select origin_metro, dest_metro, entrant_carrier, entry_quarter_index
    from {{ ref('fct_entry_events') }}
    where is_clean_cohort and duration_group = 'intermediate'

),

post_window as (

    select
        e.origin_metro, e.dest_metro, e.entrant_carrier, e.entry_quarter_index,
        p.year, p.quarter, p.passengers,
        (p.year - 2015) * 4 + p.quarter as quarter_index
    from intermediate_events e
    inner join {{ ref('int_carrier_presence') }} p
        on p.origin_metro = e.origin_metro and p.dest_metro = e.dest_metro
       and p.carrier = e.entrant_carrier

),

windowed as (

    select *
    from post_window
    where quarter_index > entry_quarter_index
      and quarter_index <= entry_quarter_index + {{ window_len }}
      and not {{ is_covid_quarter('year', 'quarter') }}

),

seasonal_flags as (

    select
        origin_metro, dest_metro, entrant_carrier, entry_quarter_index,
        case
            when quarter in ({{ winter_quarters | join(',') }}) then 'winter'
            when quarter in ({{ summer_quarters | join(',') }}) then 'summer'
        end as season,
        passengers
    from windowed

),

season_summary as (

    select
        origin_metro, dest_metro, entrant_carrier, entry_quarter_index,
        avg(case when passengers < {{ pax_floor }} then 1.0 else 0.0 end)
            filter (where season = 'winter') as winter_below_frac,
        avg(case when passengers >= {{ pax_floor }} then 1.0 else 0.0 end)
            filter (where season = 'summer') as summer_atabove_frac,
        avg(case when passengers < {{ pax_floor }} then 1.0 else 0.0 end)
            filter (where season = 'summer') as summer_below_frac,
        avg(case when passengers >= {{ pax_floor }} then 1.0 else 0.0 end)
            filter (where season = 'winter') as winter_atabove_frac,
        count(*) filter (where season = 'winter') as n_winter_observed,
        count(*) filter (where season = 'summer') as n_summer_observed
    from seasonal_flags
    group by 1, 2, 3, 4

)

select
    origin_metro,
    dest_metro,
    entrant_carrier,
    entry_quarter_index,
    n_winter_observed,
    n_summer_observed,
    case
        when n_winter_observed = 0 or n_summer_observed = 0 then 'neither'
        when winter_below_frac > 0.5 and summer_atabove_frac > 0.5 then 'summer_peaking'
        when summer_below_frac > 0.5 and winter_atabove_frac > 0.5 then 'winter_peaking'
        else 'neither'
    end as seasonal_pattern
from season_summary
