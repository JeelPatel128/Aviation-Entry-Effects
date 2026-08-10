{#
  Build plan custom test: "fare distribution mean per quarter within 3
  standard deviations of the trailing 8-quarter mean." Deliberately run on
  the full population including COVID quarters (staging keeps them, per
  design) -- if a COVID quarter trips this, that's real, explainable
  volatility surfacing correctly, not a reason to quietly exclude it from
  the one test built to catch exactly this kind of swing. Requires at
  least 4 quarters of trailing history before judging a quarter, so the
  first few quarters of the study window (with no real trailing window
  yet) aren't spuriously flagged.

  severity: warn (2026-08-06, per instruction). Investigated, not
  suppressed: flags 2020 Q1, Q2, Q3 and 2022 Q2 on the full landed window
  (recomputed after the fare-floor amendment to $50 -- was 3 quarters at
  $20, is 4 at $50, still all COVID-era). 2020 Q1-Q3 are the COVID crash
  (2020 Q2 mean fare $177 vs. trailing mean $229 -- 2020 Q2 is
  independently flagged by the separate row-count anomaly check too, from
  a completely different signal); 2022 Q2 is the COVID-recovery fare surge
  ($228 vs. trailing $184). All four are real, well-documented macro
  events, not data defects -- forcing this test to pass would mean either
  dropping COVID from the check (hiding the exact volatility it exists to
  catch) or loosening the 3-sigma/8-quarter spec the build plan itself
  set. Left failing-but-visible at warn instead. If a future non-COVID
  quarter trips this, that's the signal to look closely.
#}
{{ config(severity='warn') }}

with quarterly as (

    select
        year,
        quarter,
        avg(mkt_fare_real_2015q1) as mean_fare
    from {{ ref('stg_db1b_market') }}
    group by 1, 2

),

with_trailing as (

    select
        year,
        quarter,
        mean_fare,
        avg(mean_fare) over (
            order by year, quarter rows between 8 preceding and 1 preceding
        ) as trailing_mean,
        stddev(mean_fare) over (
            order by year, quarter rows between 8 preceding and 1 preceding
        ) as trailing_stddev,
        count(*) over (
            order by year, quarter rows between 8 preceding and 1 preceding
        ) as trailing_n
    from quarterly

)

select *
from with_trailing
where trailing_n >= 4
  and (
    mean_fare < trailing_mean - 3 * trailing_stddev
    or mean_fare > trailing_mean + 3 * trailing_stddev
  )
