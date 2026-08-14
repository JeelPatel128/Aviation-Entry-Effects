{#
  Entry event construction (Module 3), on the nonstop-restricted sample
  (2026-08-10 decision -- see amendment log). Treatment rule: a
  designated LCC/ULCC carries zero passengers on a route for the 4
  quarters preceding T, then >=500 sampled passengers in both T and T+1
  (build plan, unchanged) -- **plus two market-existence floors added
  2026-08-10 after the first human-gate validation failed**: at least 1
  pre-period incumbent carrier, and at least 500 pre-period total
  passengers (all carriers, summed over the same 4 preceding quarters).
  See the amendment log ("Module 3, gate failure -- market-existence
  floor added") for the full reasoning: without these, the rule could be
  satisfied by a route with no pre-existing market at all (5 of the
  first 15 hand-validated events were exactly this -- e.g. a route with
  zero incumbents, where "incumbent fare response" is undefined).
  DESIGNATED_PAX_FLOOR is deliberately the same 500 used for the entry
  threshold itself: the market has to have been at least as large as the
  entry being detected, or the entrant's first quarter would exceed the
  entire prior market -- market creation, not entry into a competitive
  one. The incumbent-count floor is doing almost no independent
  filtering work once the pax floor is applied (measured: both floors
  together vs. pax-floor-alone land on the same 319 clean events) -- it's
  present for the estimand's correctness (an event needs an incumbent to
  have a fare response to measure), not for its filtering effect.

  Grain: one row per (route, entrant_carrier, entry_quarter) satisfying
  the rule -- a route can appear more than once if more than one entrant
  qualifies on it (measured: ~10% of ever-treated routes do, pre-decision
  analysis, PROGRESS.md 2026-08-10), which this grain handles correctly
  since each entrant's transition is its own row.

  Quarter panel is fully densified (every route x entrant x quarter in
  the study window gets a row, coalesced to 0 passengers if no flights
  happened) before applying the rule -- absence of a row in
  int_carrier_presence means true zero passengers, not unknown, since
  every row there is summed from actual ticketed-passenger flights (never
  zero by construction). Without densifying, "zero for 4 preceding
  quarters" would be unanswerable for a route-carrier pair with no rows
  at all in that window.

  is_clean_cohort flags whether this event has 4 consecutive clean
  (in-window, non-COVID) quarters both before and after T -- the Module 3
  cohort-inclusion window (build plan, amended 2026-08-06). Reported for
  every event meeting the entry + market-existence rule, not just clean
  ones, so the raw-vs-clean gap stays visible rather than silently
  filtered before this table exists.

  duration_group (added 2026-08-10, second human-gate round -- see
  amendment log "Module 3, sustained vs transient entry split"): the
  sample is NOT restricted on this -- every event keeps its row
  regardless of group. 'sustained' = entrant at or above 500 passengers
  at T+2, T+3, AND T+4. 'transient' = below 500 at T+2, T+3, AND T+4.
  'intermediate' = anything else (mixed pattern). This is a
  post-treatment-outcome characteristic of the event, not a pre-treatment
  covariate -- group assignment uses information that only exists after
  entry happened, so splitting on it is descriptive heterogeneity by
  realized entry duration, not exogenous assignment to duration. Module 4
  estimates sustained and transient separately and reports the pooled
  ATT alongside, with this caveat attached (see README limitations and
  the build plan, Module 4).
#}

{% set min_pre_period_incumbents = 1 %}
{% set min_pre_period_pax = 500 %}

{% set entrants = ['WN', 'NK', 'F9', 'G4', 'SY', 'MX', 'B6'] %}

with quarter_calendar as (

    select
        2015 + (n // 4) as year,  -- // is DuckDB's integer division; n/4 is float division
                                   -- and silently produced fractional/rounded years the first
                                   -- time this was written (2026-08-10) -- caught before ever
                                   -- reaching a downstream row (fct_entry_events returned 0
                                   -- rows), not silently.
        1 + (n % 4) as quarter,
        row_number() over (order by n) as quarter_index
    from range(0, 42) as t(n)  -- 2015 Q1 .. 2025 Q2, DB1B's fixed window

),

routes as (

    select distinct origin_metro, dest_metro
    from {{ ref('int_route_characteristics') }}

),

entrant_list as (

    select unnest([{% for e in entrants %}'{{ e }}'{{ "," if not loop.last }}{% endfor %}]) as carrier

),

panel_grid as (

    select r.origin_metro, r.dest_metro, e.carrier, c.year, c.quarter, c.quarter_index
    from routes r
    cross join entrant_list e
    cross join quarter_calendar c

),

presence_indexed as (

    select p.*, c.quarter_index
    from {{ ref('int_carrier_presence') }} p
    inner join quarter_calendar c on p.year = c.year and p.quarter = c.quarter

),

panel as (

    select
        g.origin_metro, g.dest_metro, g.carrier, g.year, g.quarter, g.quarter_index,
        coalesce(p.passengers, 0) as passengers
    from panel_grid g
    left join presence_indexed p
        on g.origin_metro = p.origin_metro and g.dest_metro = p.dest_metro
       and g.carrier = p.carrier and g.quarter_index = p.quarter_index

),

with_windows as (

    select
        *,
        lag(passengers, 1) over w as pax_t_minus_1,
        lag(passengers, 2) over w as pax_t_minus_2,
        lag(passengers, 3) over w as pax_t_minus_3,
        lag(passengers, 4) over w as pax_t_minus_4,
        lead(passengers, 1) over w as pax_t_plus_1,
        lead(passengers, 2) over w as pax_t_plus_2,
        lead(passengers, 3) over w as pax_t_plus_3,
        lead(passengers, 4) over w as pax_t_plus_4
    from panel
    window w as (partition by origin_metro, dest_metro, carrier order by quarter_index)

),

candidate_events as (

    select
        origin_metro, dest_metro, carrier as entrant_carrier,
        year as entry_year, quarter as entry_quarter, quarter_index,
        passengers as entry_quarter_passengers, pax_t_plus_1 as entry_plus_1_passengers,
        pax_t_minus_4, pax_t_minus_3, pax_t_minus_2, pax_t_minus_1,
        pax_t_plus_2, pax_t_plus_3, pax_t_plus_4
    from with_windows
    where quarter_index > 4
      and pax_t_minus_1 = 0 and pax_t_minus_2 = 0 and pax_t_minus_3 = 0 and pax_t_minus_4 = 0
      and passengers >= 500
      and pax_t_plus_1 >= 500

),

pre_period_stats as (

    select
        e.origin_metro, e.dest_metro, e.entrant_carrier, e.entry_year, e.entry_quarter,
        sum(p.passengers) as pre_period_total_pax,
        count(distinct case when p.passengers > 0 then p.carrier end) as pre_period_incumbent_count
    from candidate_events e
    left join presence_indexed p
        on p.origin_metro = e.origin_metro and p.dest_metro = e.dest_metro
       and p.quarter_index between e.quarter_index - 4 and e.quarter_index - 1
    group by e.origin_metro, e.dest_metro, e.entrant_carrier, e.entry_year, e.entry_quarter

),

-- Market-existence floor (added 2026-08-10, gate-failure fix -- see model
-- docstring): a candidate event only qualifies as an entry event at all if
-- a market existed for the entrant to enter. This is a sample-definition
-- filter, applied before clean-cohort determination, not a change to the
-- entry-detection rule itself.
qualifying_events as (

    select e.*
    from candidate_events e
    inner join pre_period_stats p
        on e.origin_metro = p.origin_metro and e.dest_metro = p.dest_metro
       and e.entrant_carrier = p.entrant_carrier
       and e.entry_year = p.entry_year and e.entry_quarter = p.entry_quarter
    where p.pre_period_incumbent_count >= {{ min_pre_period_incumbents }}
      and p.pre_period_total_pax >= {{ min_pre_period_pax }}

),

clean_cohort_flag as (

    select
        e.*,
        (e.quarter_index - 4 >= 1 and e.quarter_index + 4 <= 42) as within_window,
        not exists (
            select 1 from quarter_calendar qc
            where qc.quarter_index between e.quarter_index - 4 and e.quarter_index - 1
              and {{ is_covid_quarter('qc.year', 'qc.quarter') }}
        ) as pre_period_clean,
        not exists (
            select 1 from quarter_calendar qc
            where qc.quarter_index between e.quarter_index + 1 and e.quarter_index + 4
              and {{ is_covid_quarter('qc.year', 'qc.quarter') }}
        ) as post_period_clean
    from qualifying_events e

)

select
    c.origin_metro,
    c.dest_metro,
    c.entrant_carrier,
    c.entry_year,
    c.entry_quarter,
    c.quarter_index as entry_quarter_index,
    c.entry_quarter_passengers,
    c.entry_plus_1_passengers,
    c.pax_t_minus_4,
    c.pax_t_minus_3,
    c.pax_t_minus_2,
    c.pax_t_minus_1,
    c.pax_t_plus_2,
    c.pax_t_plus_3,
    c.pax_t_plus_4,
    p.pre_period_total_pax,
    p.pre_period_incumbent_count,
    (c.within_window and c.pre_period_clean and c.post_period_clean) as is_clean_cohort,
    case
        when c.pax_t_plus_2 >= 500 and c.pax_t_plus_3 >= 500 and c.pax_t_plus_4 >= 500 then 'sustained'
        when c.pax_t_plus_2 < 500 and c.pax_t_plus_3 < 500 and c.pax_t_plus_4 < 500 then 'transient'
        else 'intermediate'
    end as duration_group
from clean_cohort_flag c
left join pre_period_stats p
    on c.origin_metro = p.origin_metro and c.dest_metro = p.dest_metro
   and c.entrant_carrier = p.entrant_carrier
   and c.entry_year = p.entry_year and c.entry_quarter = p.entry_quarter
