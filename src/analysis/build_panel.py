"""Module 4 Step 1: builds the route x quarter_index panel used for
causal estimation, from the dbt marts. This is the one committed,
reproducible entry point into Module 4 -- see README's Reproducibility
section for why this script (not the full robustness battery) is what's
packaged as a one-command pipeline step.

Estimation universe (documented simplification, unchanged since Round 8):
- treated routes = the clean-cohort entry events' routes, using each
  route's FIRST clean entry as its cohort/treatment date (~10% of
  ever-treated routes have more than one qualifying entrant over the
  window; using first-entry is a standard simplification for a
  route-level panel, not an attempt to model repeat entry).
- control routes = routes with ZERO raw qualifying entry events of any
  kind (clean or not) -- true never-treated, no ambiguity about status.
  Routes with a raw-but-not-clean entry event are EXCLUDED from the
  estimation panel entirely (status is genuinely ambiguous: not usable
  as a clean cohort, but not truly never-treated either).
- COVID quarters (2020 Q1 - 2021 Q4, quarter_index 21-28) dropped from
  the estimation panel per the build plan.

duration_group (2026-08-19, PROGRESS.md Round 22): reads
duration_group_final from fct_entry_events_final -- sustained/seasonal/
transient, the canonical grouping. 'sustained' is a straight pass-
through of fct_entry_events.duration_group (see that model's own test:
the sustained-group count is asserted identical between the two
tables), so the headline event study is unaffected by this join.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

DEFAULT_DB_PATH = Path(__file__).resolve().parents[2] / "dbt" / "aviation_dev.duckdb"
DEFAULT_OUT_PATH = Path(__file__).resolve().parents[2] / "data" / "analysis" / "module4_panel.parquet"
COVID_QI = set(range(21, 29))  # 2020 Q1 (qi=21) .. 2021 Q4 (qi=28)


def build_panel(db_path: Path = DEFAULT_DB_PATH) -> pd.DataFrame:
    con = duckdb.connect(str(db_path), read_only=True)

    # Explicit ORDER BY: DuckDB does not guarantee row order for a table
    # scan absent one, and downstream .groupby().first() tie-breaking
    # (below) must not depend on incidental fetch order.
    events_all = con.execute(
        "select * from main.fct_entry_events_final "
        "order by origin_metro, dest_metro, entrant_carrier, entry_year, entry_quarter"
    ).fetchdf()
    events_clean = events_all[events_all["is_clean_cohort"]].copy()
    route_quarter = con.execute(
        "select * from main.fct_route_quarter order by origin_metro, dest_metro, year, quarter"
    ).fetchdf()
    route_char = con.execute(
        "select * from main.int_route_characteristics order by origin_metro, dest_metro"
    ).fetchdf()

    route_quarter["quarter_index"] = (route_quarter["year"] - 2015) * 4 + route_quarter["quarter"]
    events_clean["entry_quarter_index"] = (events_clean["entry_year"] - 2015) * 4 + events_clean["entry_quarter"]

    all_routes = route_char[["origin_metro", "dest_metro"]].drop_duplicates()

    # route -> first CLEAN entry quarter_index (cohort) and duration_group.
    # 2 of 295 treated routes (DFW_METRO<->SJU, 2023 Q2) have two clean
    # entrants in the SAME entry quarter -- a genuine tie on
    # entry_quarter_index. entrant_carrier is the secondary sort key so
    # "first" is a fixed, deterministic choice (alphabetically-first
    # carrier) regardless of upstream row order, not an artifact of
    # whichever row DuckDB happened to return first.
    first_clean = (
        events_clean.sort_values(["entry_quarter_index", "entrant_carrier"], kind="mergesort")
        .groupby(["origin_metro", "dest_metro"])
        .first()
    )
    cohort_map = first_clean["entry_quarter_index"].to_dict()
    group_map = first_clean["duration_group_final"].to_dict()

    any_raw_entry = set(zip(events_all["origin_metro"], events_all["dest_metro"]))
    treated_routes = set(cohort_map.keys())
    never_treated_routes = set(zip(all_routes["origin_metro"], all_routes["dest_metro"])) - any_raw_entry

    print(f"Treated routes (>=1 clean entry): {len(treated_routes)}")
    print(f"Never-treated routes (zero raw entries ever) -- control pool: {len(never_treated_routes)}")

    estimation_routes = treated_routes | never_treated_routes
    route_pair = list(zip(route_quarter["origin_metro"], route_quarter["dest_metro"]))
    keep_mask = pd.Series(route_pair, index=route_quarter.index).isin(estimation_routes)
    panel = route_quarter[keep_mask].copy()

    panel = panel[~panel["quarter_index"].isin(COVID_QI)].copy()

    panel["route_str"] = panel["origin_metro"] + "->" + panel["dest_metro"]
    route_key = list(zip(panel["origin_metro"], panel["dest_metro"]))
    panel["cohort"] = pd.Series(route_key, index=panel.index).map(cohort_map).fillna(0).astype(int)
    panel["duration_group"] = pd.Series(route_key, index=panel.index).map(group_map).fillna("control")
    panel["treated"] = ((panel["cohort"] > 0) & (panel["quarter_index"] >= panel["cohort"])).astype(int)
    panel["event_time"] = np.where(panel["cohort"] > 0, panel["quarter_index"] - panel["cohort"], np.nan)

    print(f"\nPanel rows: {len(panel):,}")
    print(f"Distinct routes: {panel['route_str'].nunique():,}")
    print(f"Treated route-quarters: {panel['treated'].sum():,}")
    print(f"Outcome (incumbent_avg_fare_real_2015q1) non-null: "
          f"{panel['incumbent_avg_fare_real_2015q1'].notna().sum():,} / {len(panel):,}")

    return panel


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db-path", type=Path, default=DEFAULT_DB_PATH)
    parser.add_argument("--out-path", type=Path, default=DEFAULT_OUT_PATH)
    args = parser.parse_args()

    panel = build_panel(args.db_path)
    args.out_path.parent.mkdir(parents=True, exist_ok=True)
    panel.to_parquet(args.out_path)
    print(f"\nSaved panel to {args.out_path}")


if __name__ == "__main__":
    main()
