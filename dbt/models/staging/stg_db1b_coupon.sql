{#
  DB1B Coupon staging: itinerary/coupon-level structure (nonstop vs
  connecting, per the build plan's Module 1 table). None of the build
  plan's staging cleaning rules (fare bounds, single-carrier restriction,
  CPI deflation, metro collapse) apply to Coupon specifically -- those are
  about the fare outcome, which lives in Market. Deriving the actual
  nonstop/connecting flag from Coupons/SeqNum is intermediate-layer logic
  (int_route_quarter_capacity.sql in the build plan's model list), not
  staging, and intermediate models are explicitly out of scope for this
  pass. This model is a thin standardize-and-flag layer.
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
        Break       as break_flag,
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
