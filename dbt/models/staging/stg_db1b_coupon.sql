{#
  DB1B Coupon staging: itinerary/coupon-level structure (nonstop vs
  connecting, per the build plan's Module 1 table). None of the build
  plan's staging cleaning rules (fare bounds, single-carrier restriction,
  CPI deflation, metro collapse) apply to Coupon specifically -- those are
  about the fare outcome, which lives in Market. Deriving the actual
  nonstop/connecting flag from Coupons/SeqNum is intermediate-layer logic
  (int_nonstop_markets.sql), not staging. This model is a thin
  standardize-and-flag layer.

  Break (BTS: "Trip Break Code") found blank on 33.83% of rows during the
  2026-08-10 empty-string sweep -- investigated before assuming it was a
  bug, and it isn't one: the only non-blank value observed anywhere in the
  landed data is 'X'. This is a binary flag encoded as present/absent, the
  same convention as BTS's own Gateway Indicator field, not a missing-data
  gap. Exposed as an explicit boolean (is_break) instead of a raw,
  ambiguous blank-or-'X' string.
#}

with source as (

    select
        MktID       as mkt_id,
        SeqNum      as seq_num,
        Coupons     as coupons,
        Year        as year,
        Quarter     as quarter,
        Origin      as origin,
        Dest        as dest,
        TkCarrier   as tk_carrier,
        OpCarrier   as op_carrier,
        Passengers  as passengers,
        CouponType  as coupon_type,
        (Break = 'X') as is_break,
        Distance    as distance,
        ItinGeoType as itin_geo_type,
        CouponGeoType as coupon_geo_type
    from {{ raw_source('db1b_coupon') }}

),

final as (

    select
        *,
        {{ is_covid_quarter('year', 'quarter') }} as is_covid_excluded_quarter
    from source

)

select * from final
