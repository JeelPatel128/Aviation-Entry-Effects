{#
  On-Time Performance staging: delay and cancellation controls (build
  plan, Module 1 table). No fare/single-carrier/CPI/metro rule applies to
  OTP specifically -- those are about the fare outcome. Standardize and
  flag only.
#}

with source as (

    select
        Year                as year,
        Quarter             as quarter,
        Month               as month,
        DayofMonth          as day_of_month,
        DayOfWeek           as day_of_week,
        FlightDate          as flight_date,
        Reporting_Airline   as reporting_airline,
        Origin              as origin,
        Dest                as dest,
        DepDelay            as dep_delay,
        DepDelayMinutes     as dep_delay_minutes,
        DepDel15            as dep_del15,
        ArrDelay            as arr_delay,
        ArrDelayMinutes     as arr_delay_minutes,
        ArrDel15            as arr_del15,
        Cancelled           as cancelled,
        CancellationCode    as cancellation_code,
        Diverted            as diverted,
        Distance            as distance,
        Flights             as flights,
        CarrierDelay        as carrier_delay,
        WeatherDelay        as weather_delay,
        NASDelay            as nas_delay,
        SecurityDelay       as security_delay,
        LateAircraftDelay   as late_aircraft_delay
    from {{ raw_source('otp') }}

),

final as (

    select
        *,
        {{ is_covid_quarter('year', 'quarter') }} as is_covid_excluded_quarter
    from source

)

select * from final
