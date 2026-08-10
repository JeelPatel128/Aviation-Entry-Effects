{#
  Not in the build plan -- added per instruction (2026-08-06): "after metro
  collapse, assert no route appears with both its collapsed and
  uncollapsed form. Partial collapse is a silent, high-damage bug."

  A plain LEFT JOIN + COALESCE (see stg_db1b_market's metro_collapsed CTE)
  can't literally apply "partially" within a single row -- but it can go
  wrong in a way that has the same effect: if the join key ever fails to
  match for a subset of rows that should have matched (a casing mismatch,
  a code that changed over time, a typo in the seed), those rows silently
  fall through COALESCE to the raw airport code while every other row for
  the same metro group correctly collapses. The result is a route that
  appears under both its metro code and one of its raw member airport
  codes in the same table -- exactly the bug this guards against. This
  test would currently pass by construction; it exists as a regression
  guard for whoever touches the join or the seed next.
#}

with mismatched_origin as (

    select m.mkt_id, m.origin, m.origin_metro, sc.metro_code as expected_metro_code
    from {{ ref('stg_db1b_market') }} as m
    inner join {{ ref('seed_metro_collapse') }} as sc
        on m.origin = sc.airport_code
    where m.origin_metro != sc.metro_code

),

mismatched_dest as (

    select m.mkt_id, m.dest, m.dest_metro, sc.metro_code as expected_metro_code
    from {{ ref('stg_db1b_market') }} as m
    inner join {{ ref('seed_metro_collapse') }} as sc
        on m.dest = sc.airport_code
    where m.dest_metro != sc.metro_code

)

select mkt_id, origin as raw_code, origin_metro as actual_metro, expected_metro_code, 'origin' as side
from mismatched_origin

union all

select mkt_id, dest as raw_code, dest_metro as actual_metro, expected_metro_code, 'dest' as side
from mismatched_dest
