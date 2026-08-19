"""Module 4 robustness check: entry-detection threshold and market-size
floor sensitivity grid. Reimplements `fct_entry_events.sql`'s
entry-detection rule directly in vectorized pandas against
`int_carrier_presence` -- not by re-running `dbt build` once per grid
point (an entry threshold of 250/500/1000 x a market floor of
500/2,500/5,000 would mean 9 full dbt rebuilds, impractically slow for
what is otherwise a same-day check). The rule itself (0 passengers for
4 preceding quarters, >=threshold at T and T+1, market-existence floor
over the same 4 preceding quarters) mirrors the SQL model's window-
function logic exactly -- see that model's docstring for the rule this
reimplements. Ad hoc until this round, never committed (see
PROGRESS.md Round 21, "the standing rule").

For each (entry_threshold, market_floor) combination: rebuilds clean-
cohort events and duration_group under that rule, refits the sustained
group's Callaway & Sant'Anna event study, and reports on-impact/peak.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from src.analysis.event_study import fit_event_study

DEFAULT_DB_PATH = Path(__file__).resolve().parents[2] / "dbt" / "aviation_dev.duckdb"
DEFAULT_OUT_PATH = Path(__file__).resolve().parents[2] / "data" / "analysis" / "threshold_grid.json"
COVID_QI = set(range(21, 29))
ENTRY_THRESHOLDS = [250, 500, 1000]
MARKET_FLOORS = [500, 2500, 5000]
DESIGNATED_ENTRANTS = {"WN", "NK", "F9", "G4", "SY", "MX", "B6"}


def _load_presence(db_path: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    con = duckdb.connect(str(db_path), read_only=True)
    presence = con.execute("""
        select origin_metro, dest_metro, carrier, year, quarter, passengers
        from main.int_carrier_presence
        order by origin_metro, dest_metro, carrier, year, quarter
    """).fetchdf()
    presence["quarter_index"] = (presence["year"] - 2015) * 4 + presence["quarter"]

    route_quarter = con.execute(
        "select * from main.fct_route_quarter order by origin_metro, dest_metro, year, quarter"
    ).fetchdf()
    route_quarter["quarter_index"] = (route_quarter["year"] - 2015) * 4 + route_quarter["quarter"]
    return presence, route_quarter


def _densify(presence: pd.DataFrame, routes: pd.DataFrame, carriers: set[str]) -> pd.DataFrame:
    """Mirrors fct_entry_events.sql's panel_grid/panel CTEs: a route-carrier
    pair with zero flights in a quarter has NO row in int_carrier_presence
    (not a zero-passenger row) -- densify before any lag/lead, or shift()
    silently operates across gaps instead of across quarters."""
    quarters = pd.DataFrame({"quarter_index": range(1, 43)})
    grid = routes.merge(pd.DataFrame({"carrier": sorted(carriers)}), how="cross").merge(quarters, how="cross")
    dense = grid.merge(
        presence[presence["carrier"].isin(carriers)][["origin_metro", "dest_metro", "carrier", "quarter_index", "passengers"]],
        on=["origin_metro", "dest_metro", "carrier", "quarter_index"], how="left",
    )
    dense["passengers"] = dense["passengers"].fillna(0)
    return dense


def _detect_events(presence: pd.DataFrame, routes: pd.DataFrame, entry_threshold: int, market_floor: int) -> pd.DataFrame:
    entrants = _densify(presence, routes, DESIGNATED_ENTRANTS)
    entrants = entrants.sort_values(["origin_metro", "dest_metro", "carrier", "quarter_index"])
    g = entrants.groupby(["origin_metro", "dest_metro", "carrier"])
    for lag in (1, 2, 3, 4):
        entrants[f"pax_t_minus_{lag}"] = g["passengers"].shift(lag)
    entrants["pax_t_plus_1"] = g["passengers"].shift(-1)

    candidates = entrants[
        (entrants["quarter_index"] > 4)
        & (entrants[[f"pax_t_minus_{i}" for i in (1, 2, 3, 4)]].fillna(-1).eq(0).all(axis=1))
        & (entrants["passengers"] >= entry_threshold)
        & (entrants["pax_t_plus_1"] >= entry_threshold)
    ].copy()

    # Matches fct_entry_events.sql's pre_period_stats exactly: counts and
    # sums over ALL carriers present on the route (not just non-designated
    # incumbents) -- a designated entrant with separate pre-existing
    # presence on the same route counts toward both pax and carrier-count.
    rows = []
    for _, ev in candidates.iterrows():
        window = range(int(ev["quarter_index"]) - 4, int(ev["quarter_index"]))
        pre_all = presence[
            (presence.origin_metro == ev.origin_metro) & (presence.dest_metro == ev.dest_metro)
            & (presence.quarter_index.isin(window))
        ]
        total_pax = pre_all["passengers"].sum()
        n_incumbents = pre_all.loc[pre_all["passengers"] > 0, "carrier"].nunique()
        if n_incumbents >= 1 and total_pax >= market_floor:
            rows.append(ev)

    qualifying = pd.DataFrame(rows)
    if qualifying.empty:
        return qualifying

    g2 = entrants.set_index(["origin_metro", "dest_metro", "carrier", "quarter_index"])["passengers"]

    def get_pax(row, offset):
        key = (row.origin_metro, row.dest_metro, row.carrier, int(row.quarter_index) + offset)
        return g2.get(key, np.nan)

    qualifying["pax_t_plus_2"] = qualifying.apply(lambda r: get_pax(r, 2), axis=1)
    qualifying["pax_t_plus_3"] = qualifying.apply(lambda r: get_pax(r, 3), axis=1)
    qualifying["pax_t_plus_4"] = qualifying.apply(lambda r: get_pax(r, 4), axis=1)

    qualifying["within_window"] = (qualifying["quarter_index"] - 4 >= 1) & (qualifying["quarter_index"] + 4 <= 42)
    qualifying["pre_clean"] = ~qualifying["quarter_index"].apply(lambda qi: any(q in COVID_QI for q in range(int(qi) - 4, int(qi))))
    qualifying["post_clean"] = ~qualifying["quarter_index"].apply(lambda qi: any(q in COVID_QI for q in range(int(qi) + 1, int(qi) + 5)))
    qualifying["is_clean_cohort"] = qualifying["within_window"] & qualifying["pre_clean"] & qualifying["post_clean"]

    sustained_mask = (qualifying["pax_t_plus_2"] >= entry_threshold) & (qualifying["pax_t_plus_3"] >= entry_threshold) & (qualifying["pax_t_plus_4"] >= entry_threshold)
    transient_mask = (qualifying["pax_t_plus_2"] < entry_threshold) & (qualifying["pax_t_plus_3"] < entry_threshold) & (qualifying["pax_t_plus_4"] < entry_threshold)
    qualifying["duration_group"] = np.select([sustained_mask, transient_mask], ["sustained", "transient"], default="intermediate")

    return qualifying


def _build_panel_for_grid(events: pd.DataFrame, route_quarter: pd.DataFrame) -> pd.DataFrame:
    clean = events[events["is_clean_cohort"]]
    first_clean = (
        clean.sort_values(["quarter_index", "carrier"], kind="mergesort")
        .groupby(["origin_metro", "dest_metro"]).first()
    )
    cohort_map = first_clean["quarter_index"].to_dict()
    group_map = first_clean["duration_group"].to_dict()

    any_raw_entry = set(zip(events["origin_metro"], events["dest_metro"]))
    treated_routes = set(cohort_map.keys())
    all_routes = route_quarter[["origin_metro", "dest_metro"]].drop_duplicates()
    never_treated_routes = set(zip(all_routes["origin_metro"], all_routes["dest_metro"])) - any_raw_entry

    estimation_routes = treated_routes | never_treated_routes
    route_pair = list(zip(route_quarter["origin_metro"], route_quarter["dest_metro"]))
    keep_mask = pd.Series(route_pair, index=route_quarter.index).isin(estimation_routes)
    panel = route_quarter[keep_mask].copy()
    panel = panel[~panel["quarter_index"].isin(COVID_QI)].copy()

    panel["route_str"] = panel["origin_metro"] + "->" + panel["dest_metro"]
    route_key = list(zip(panel["origin_metro"], panel["dest_metro"]))
    panel["cohort"] = pd.Series(route_key, index=panel.index).map(cohort_map).fillna(0).astype(int)
    panel["duration_group"] = pd.Series(route_key, index=panel.index).map(group_map).fillna("control")
    return panel


def run_grid(db_path: Path = DEFAULT_DB_PATH) -> list[dict]:
    presence, route_quarter = _load_presence(db_path)
    routes = route_quarter[["origin_metro", "dest_metro"]].drop_duplicates()
    results = []
    for threshold in ENTRY_THRESHOLDS:
        for floor in MARKET_FLOORS:
            events = _detect_events(presence, routes, threshold, floor)
            n_clean = int(events["is_clean_cohort"].sum()) if not events.empty else 0
            n_sustained_routes = 0
            on_impact = peak = None
            if n_clean > 0:
                panel = _build_panel_for_grid(events, route_quarter)
                n_sustained_routes = int((panel["duration_group"] == "sustained").any() and
                                          panel.loc[panel["duration_group"] == "sustained", "route_str"].nunique())
                if n_sustained_routes >= 5:
                    try:
                        window, _ = fit_event_study(panel, "sustained")
                        on_impact = float(window.loc[window.relative_period == 0, "EventAggregation_ATT"].iloc[0])
                        peak = float(window.loc[window.relative_period == 2, "EventAggregation_ATT"].iloc[0])
                    except Exception as e:
                        on_impact = peak = f"error: {e}"
            results.append({
                "entry_threshold": threshold, "market_floor": floor,
                "n_clean_events": n_clean, "n_sustained_routes": n_sustained_routes,
                "on_impact": on_impact, "peak": peak,
            })
            print(f"threshold={threshold} floor={floor}: n_clean={n_clean} "
                  f"n_sustained_routes={n_sustained_routes} on_impact={on_impact} peak={peak}")
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db-path", type=Path, default=DEFAULT_DB_PATH)
    parser.add_argument("--out-path", type=Path, default=DEFAULT_OUT_PATH)
    args = parser.parse_args()

    results = run_grid(args.db_path)
    args.out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out_path, "w") as f:
        json.dump(results, f, indent=2)
    print(f"\nSaved to {args.out_path}")
    print("Main specification (threshold=500, floor=500) matches build_panel.py/estimate_sustained_effect.py by construction.")


if __name__ == "__main__":
    main()
