"""Column contract for each BTS source file.

`REQUIRED_COLUMNS[dataset]` is the single source of truth for two things at
once: (1) the columns that MUST be present in the raw CSV header, checked
immediately after parsing and before anything else happens, and (2) the
columns kept when writing the pruned Parquet cache. Using one list for both
purposes is deliberate — it is what makes it structurally impossible to
repeat the bug where a hand-maintained field-selection list silently dropped
PASSENGERS/SEATS from a request (see PROGRESS.md, Module 1).

Column choices reflect only what aviation_entry_effects_build_plan.md
actually uses downstream (fares, passengers, O&D pairs, single-carrier
itinerary detection, nonstop/connecting structure, delay/cancellation
controls, seats/departures/aircraft type). Geographic detail beyond the
airport code itself (state FIPS, WAC, city name, etc.) is dropped at this
stage since dbt staging joins back to `dim_route` for that.
"""
from __future__ import annotations

REQUIRED_COLUMNS: dict[str, list[str]] = {
    "db1b_market": [
        "MktID", "MktCoupons", "Year", "Quarter",
        "Origin", "OriginAirportID", "OriginCityMarketID", "OriginState",
        "Dest", "DestAirportID", "DestCityMarketID", "DestState",
        "TkCarrier", "OpCarrier", "TkCarrierChange", "OpCarrierChange",
        "BulkFare", "Passengers", "MktFare",
        "MktDistance", "MktDistanceGroup", "MktGeoType", "ItinGeoType",
    ],
    "db1b_coupon": [
        "MktID", "SeqNum", "Coupons", "Year", "Quarter",
        "Origin", "Dest", "TkCarrier", "OpCarrier", "Passengers",
        "CouponType", "Break", "Distance", "ItinGeoType", "CouponGeoType",
    ],
    "otp": [
        "Year", "Quarter", "Month", "DayofMonth", "DayOfWeek", "FlightDate",
        "Reporting_Airline", "Origin", "Dest",
        "DepDelay", "DepDelayMinutes", "DepDel15",
        "ArrDelay", "ArrDelayMinutes", "ArrDel15",
        "Cancelled", "CancellationCode", "Diverted",
        "Distance", "Flights",
        "CarrierDelay", "WeatherDelay", "NASDelay", "SecurityDelay", "LateAircraftDelay",
    ],
    "t100_segment": [
        "YEAR", "QUARTER", "MONTH", "ORIGIN", "DEST",
        "UNIQUE_CARRIER", "CARRIER", "AIRLINE_ID",
        "DEPARTURES_SCHEDULED", "DEPARTURES_PERFORMED", "SEATS", "PASSENGERS",
        "DISTANCE", "DISTANCE_GROUP", "CLASS", "AIRCRAFT_TYPE", "AIRCRAFT_GROUP",
        "AIRCRAFT_CONFIG", "REGION",
    ],
}

# Columns cast to numeric after reading everything as string (avoids pandas
# silently mis-typing things). Two buckets: true IDs/counts/flags go to a
# downcast integer dtype (they're never fractional and never absent in a
# valid row); fares/distances/rates that can be fractional stay float.
# Everything NOT listed here (Origin, Dest, carrier codes, CLASS, etc.) is a
# categorical code, not a quantity, and is written as pandas `category`
# dtype instead — Parquet stores repeated categorical values as a dictionary,
# which is where most of the size reduction vs. the raw CSV/zip comes from.
INTEGER_COLUMNS: dict[str, list[str]] = {
    "db1b_market": [
        "MktID", "MktCoupons", "Year", "Quarter",
        "OriginAirportID", "OriginCityMarketID", "DestAirportID", "DestCityMarketID",
        "TkCarrierChange", "OpCarrierChange", "Passengers", "MktDistanceGroup",
    ],
    "db1b_coupon": ["MktID", "SeqNum", "Coupons", "Year", "Quarter", "Passengers"],
    "otp": [
        "Year", "Quarter", "Month", "DayofMonth", "DayOfWeek",
        "DepDel15", "ArrDel15", "Cancelled", "Diverted", "Flights",
    ],
    "t100_segment": [
        "YEAR", "QUARTER", "MONTH", "AIRLINE_ID",
        "DEPARTURES_SCHEDULED", "DEPARTURES_PERFORMED", "SEATS", "PASSENGERS",
        "DISTANCE_GROUP",
    ],
}

FLOAT_COLUMNS: dict[str, list[str]] = {
    "db1b_market": ["BulkFare", "MktFare", "MktDistance"],
    "db1b_coupon": ["Distance"],
    "otp": [
        "DepDelay", "DepDelayMinutes", "ArrDelay", "ArrDelayMinutes", "Distance",
        "CarrierDelay", "WeatherDelay", "NASDelay", "SecurityDelay", "LateAircraftDelay",
    ],
    "t100_segment": ["DISTANCE"],
}

# Kept for backward-compat call sites; union of the two typed buckets above.
NUMERIC_COLUMNS: dict[str, list[str]] = {
    ds: INTEGER_COLUMNS.get(ds, []) + FLOAT_COLUMNS.get(ds, [])
    for ds in REQUIRED_COLUMNS
}


class ColumnContractError(ValueError):
    pass


def validate_columns(dataset: str, header: list[str]) -> None:
    """Hard-fail if any required column is missing from a parsed CSV header.

    This is the structural fix for the earlier bug: no field-selection list
    is trusted implicitly again. Every raw file is checked against this
    contract before a single row is processed.
    """
    if dataset not in REQUIRED_COLUMNS:
        raise ColumnContractError(f"Unknown dataset {dataset!r}; no column contract defined.")
    header_set = set(h.strip() for h in header)
    missing = [c for c in REQUIRED_COLUMNS[dataset] if c not in header_set]
    if missing:
        raise ColumnContractError(
            f"{dataset}: missing required column(s) {missing} in parsed header {header}. "
            "Refusing to proceed — this is exactly the failure mode that silently "
            "dropped PASSENGERS/SEATS earlier in this project."
        )
