"""Rows-in / rows-out / percent-dropped per cleaning rule, for the chat
report -- not a dbt asset. The staging models themselves stay a single
clean CTE chain (correct dbt pattern); this script re-runs each stage's
filter directly against the built DuckDB database to report the funnel
without cluttering the models with intermediate materializations.

Run after `dbt run`/`dbt build` against duckdb_dev, from the dbt/ directory:
    ../.venv/bin/python funnel_report.py

NOTE: this is a snapshot against whatever data has landed in data/raw/*
at the moment it's run. The historical pull was still in progress (Coupon
phase) when this was last run for the report in PROGRESS.md -- see that
file for the exact timestamp and which datasets were complete vs. partial.
"""
from __future__ import annotations

import duckdb

con = duckdb.connect("aviation_dev.duckdb", read_only=True)


def pct(n: int, d: int) -> str:
    return f"{100 * n / d:.2f}%" if d else "n/a"


def funnel_db1b_market() -> None:
    raw = con.execute("select count(*) from read_parquet('../data/raw/db1b_market_parquet/*.parquet')").fetchone()[0]
    single_carrier = con.execute(
        "select count(*) from read_parquet('../data/raw/db1b_market_parquet/*.parquet') "
        "where TkCarrierChange = 0 and OpCarrierChange = 0"
    ).fetchone()[0]
    fare_filtered = con.execute("select count(*) from stg_db1b_market").fetchone()[0]

    print("\n=== stg_db1b_market funnel ===")
    print(f"  raw (source parquet):                        {raw:,}")
    print(f"  after single-carrier restriction:            {single_carrier:,}  "
          f"(dropped {raw - single_carrier:,}, {pct(raw - single_carrier, raw)})")
    print(f"  after fare bounds ($50 floor, p99.5 ceiling): {fare_filtered:,}  "
          f"(dropped {single_carrier - fare_filtered:,}, {pct(single_carrier - fare_filtered, single_carrier)})")
    print(f"  TOTAL dropped from raw:                       {raw - fare_filtered:,}  ({pct(raw - fare_filtered, raw)})")
    print(f"  final rows in stg_db1b_market:                {fare_filtered:,}")


def funnel_t100_segment() -> None:
    raw = con.execute("select count(*) from read_parquet('../data/raw/t100_segment_parquet/*.parquet')").fetchone()[0]
    scheduled = con.execute("select count(*) from stg_t100_segment").fetchone()[0]

    print("\n=== stg_t100_segment funnel ===")
    print(f"  raw (source parquet):                 {raw:,}")
    print(f"  after CLASS='F' filter (scheduled psg): {scheduled:,}  "
          f"(dropped {raw - scheduled:,}, {pct(raw - scheduled, raw)})")


def funnel_passthrough(dataset: str, model: str) -> None:
    raw = con.execute(f"select count(*) from read_parquet('../data/raw/{dataset}_parquet/*.parquet')").fetchone()[0]
    out = con.execute(f"select count(*) from {model}").fetchone()[0]
    print(f"\n=== {model} funnel ===")
    print(f"  raw (source parquet): {raw:,}")
    print(f"  staged (no row-dropping cleaning rules apply -- see model docstring): {out:,}  "
          f"(dropped {raw - out:,}, {pct(raw - out, raw)})")


if __name__ == "__main__":
    funnel_db1b_market()
    funnel_t100_segment()
    funnel_passthrough("db1b_coupon", "stg_db1b_coupon")
    funnel_passthrough("otp", "stg_otp")
