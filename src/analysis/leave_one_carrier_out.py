"""Module 4 robustness check: leave-one-carrier-out. Frontier (F9) and
Spirit (NK) account for 91% of clean entry events (README section 4) --
this refits the sustained-group event study with each designated
entrant carrier's routes excluded in turn, to check the near-term
finding isn't an artifact of any single carrier. Ad hoc until this
round, never committed (see PROGRESS.md Round 21, "the standing rule").
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from src.analysis.build_panel import DEFAULT_OUT_PATH as DEFAULT_PANEL_PATH
from src.analysis.event_study import fit_event_study

DEFAULT_OUT_PATH = Path(__file__).resolve().parents[2] / "data" / "analysis" / "leave_one_carrier_out.json"
DESIGNATED_ENTRANTS = ["WN", "NK", "F9", "G4", "SY", "MX", "B6"]


def leave_one_out(panel: pd.DataFrame, duration_group: str, db_path: Path) -> dict:
    import duckdb
    con = duckdb.connect(str(db_path), read_only=True)
    # Same "first clean entry" logic as build_panel.py, including the
    # entrant_carrier tie-break -- a route can have >1 clean event from
    # different carriers, and the earlier version of this function built
    # carrier_of_route via a plain to_dict() with no ORDER BY, which
    # silently kept whichever duplicate row DuckDB fetched last. That's
    # the exact same class of non-determinism build_panel.py's tie-break
    # fixed (PROGRESS.md Round 21) -- caught here because this script's
    # output changed between runs. Must agree with build_panel.py's own
    # cohort assignment, not an independent, differently-tie-broken one.
    events = con.execute("""
        select origin_metro, dest_metro, entrant_carrier, entry_year, entry_quarter
        from main.fct_entry_events_final where is_clean_cohort
        order by origin_metro, dest_metro, entrant_carrier, entry_year, entry_quarter
    """).fetchdf()
    events["route_str"] = events["origin_metro"] + "->" + events["dest_metro"]
    events["entry_quarter_index"] = (events["entry_year"] - 2015) * 4 + events["entry_quarter"]
    first_clean = (
        events.sort_values(["entry_quarter_index", "entrant_carrier"], kind="mergesort")
        .groupby("route_str").first()
    )
    carrier_of_route = first_clean["entrant_carrier"].to_dict()

    results = {}
    _, full_diag = fit_event_study(panel, duration_group)
    full_window, _ = fit_event_study(panel, duration_group)
    results["all_carriers"] = {
        "n_routes": full_diag["n_routes"],
        "on_impact": float(full_window.loc[full_window.relative_period == 0, "EventAggregation_ATT"].iloc[0]),
        "peak": float(full_window.loc[full_window.relative_period == 2, "EventAggregation_ATT"].iloc[0]),
    }

    treated_routes_in_group = set(panel.loc[panel["duration_group"] == duration_group, "route_str"].unique())
    carriers_present = {carrier_of_route.get(r) for r in treated_routes_in_group} - {None}

    for carrier in sorted(carriers_present):
        excluded_routes = {r for r in treated_routes_in_group if carrier_of_route.get(r) == carrier}
        sub_panel = panel[~panel["route_str"].isin(excluded_routes)].copy()
        try:
            window, diag = fit_event_study(sub_panel, duration_group)
            results[f"excl_{carrier}"] = {
                "n_routes_excluded": len(excluded_routes),
                "n_routes_remaining": diag["n_routes"],
                "on_impact": float(window.loc[window.relative_period == 0, "EventAggregation_ATT"].iloc[0]),
                "peak": float(window.loc[window.relative_period == 2, "EventAggregation_ATT"].iloc[0]),
            }
        except Exception as e:
            results[f"excl_{carrier}"] = {"error": str(e), "n_routes_excluded": len(excluded_routes)}

    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel-path", type=Path, default=DEFAULT_PANEL_PATH)
    parser.add_argument("--db-path", type=Path, default=Path(__file__).resolve().parents[2] / "dbt" / "aviation_dev.duckdb")
    parser.add_argument("--out-path", type=Path, default=DEFAULT_OUT_PATH)
    parser.add_argument("--group", default="sustained")
    args = parser.parse_args()

    panel = pd.read_parquet(args.panel_path)
    results = leave_one_out(panel, args.group, args.db_path)

    print("=" * 80)
    print(f"LEAVE-ONE-CARRIER-OUT ({args.group} group)")
    print("=" * 80)
    for key, r in results.items():
        if "error" in r:
            print(f"{key}: FAILED ({r['error']})")
        else:
            print(f"{key}: on-impact={r['on_impact']:.2f}, peak={r['peak']:.2f}, "
                  f"n_routes={r.get('n_routes', r.get('n_routes_remaining'))}")

    args.out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out_path, "w") as f:
        json.dump(results, f, indent=2)
    print(f"\nSaved to {args.out_path}")


if __name__ == "__main__":
    main()
