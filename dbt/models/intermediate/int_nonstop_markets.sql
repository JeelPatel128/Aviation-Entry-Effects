{#
  Nonstop-market flag per MktID (2026-08-10 decision, see amendment log:
  "Module 3/4, adopted nonstop-only as the analysis sample").

  Derived from Coupon (count of coupon rows per MktID = 1) rather than
  trusting Market's own self-reported MktCoupons field, per instruction --
  cross-validated first: 100% agreement across all 272,289,762 rows, zero
  mismatches, so this is not a case of picking a stricter source over a
  looser one, just following instruction on an already-confirmed-identical
  pair.

  Nonstop implies single-carrier by construction: a market with exactly
  one coupon can't have a ticketing- or operating-carrier *change* between
  coupons, since there's only one coupon (verified: 100% single-carrier
  retention under this restriction, PROGRESS.md 2026-08-10). This is why
  stg_db1b_market's existing single-carrier filter doesn't need to be
  touched -- every nonstop market already passes it.
#}

with coupon_counts as (

    select
        MktID as mkt_id,
        count(*) as coupon_count
    from {{ raw_source('db1b_coupon') }}
    group by MktID

)

select
    mkt_id,
    coupon_count,
    coupon_count = 1 as is_nonstop
from coupon_counts
