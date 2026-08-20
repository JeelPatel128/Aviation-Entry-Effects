"""Module 4's entrant-presence-decay diagnostic (Round 10 Item 1):
what fraction of each duration group's cohort still has the entrant
carrier present (>=500 passengers, the same floor as the entry rule
itself) at each relative period. The finding that motivated it: cells
past relative period +8 substantially stop measuring ongoing
competition, which is why the "simple, overall" ATT (unweighted mean
over each cohort's whole observed horizon) is not used as a headline
number anywhere in this project.

Until Round 21, this lived only as `sustained_presence.py` /
`sustained_presence_output.txt` -- an ad hoc script, run once, never
committed. Generalized to all three groups then; reads the canonical
sustained/seasonal/transient grouping (`fct_entry_events_final.
duration_group_final`) as of Round 22 -- see PROGRESS.md.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import duckdb
import pandas as pd

DEFAULT_DB_PATH = Path(__file__).resolve().parents[2] / "dbt" / "aviation_dev.duckdb"
DEFAULT_OUT_PATH = Path(__file__).resolve().parents[2] / "data" / "analysis" / "entrant_presence.csv"
PAX_FLOOR = 500
MAX_RELATIVE_PERIOD = 37  # study window is 42 quarters; latest clean cohort's max observable horizon


def compute_presence_by_group(db_path: Path = DEFAULT_DB_PATH) -> pd.DataFrame:
    con = duckdb.connect(str(db_path), read_only=True)

    # Explicit ORDER BY on both fetches (Round 22 sweep, PROGRESS.md): not
    # currently load-bearing here (every downstream step is an
    # order-independent aggregation -- mean/count, no .first()/.to_dict()
    # duplicate-key collapse), but kept consistent with every other
    # script's query after two real bugs elsewhere turned out to depend
    # on exactly this kind of unordered fetch.
    events = con.execute("""
        select origin_metro, dest_metro, entrant_carrier, entry_quarter_index,
               duration_group_final as duration_group
        from main.fct_entry_events_final
        where is_clean_cohort
        order by origin_metro, dest_metro, entrant_carrier, entry_quarter_index
    """).fetchdf()

    presence = con.execute("""
        select origin_metro, dest_metro, carrier as entrant_carrier, year, quarter, passengers
        from main.int_carrier_presence
        order by origin_metro, dest_metro, carrier, year, quarter
    """).fetchdf()
    presence["quarter_index"] = (presence["year"] - 2015) * 4 + presence["quarter"]

    merged = events.merge(
        presence, on=["origin_metro", "dest_metro", "entrant_carrier"], how="left"
    )
    merged["relative_period"] = merged["quarter_index"] - merged["entry_quarter_index"]
    merged = merged[(merged["relative_period"] >= 0) & (merged["relative_period"] <= MAX_RELATIVE_PERIOD)]
    merged["present"] = merged["passengers"] >= PAX_FLOOR

    rows = []
    for group, grp in merged.groupby("duration_group"):
        n_cohort_events = events[events["duration_group"] == group].shape[0]
        for rel, sub in grp.groupby("relative_period"):
            rows.append({
                "duration_group": group,
                "relative_period": int(rel),
                "n_cohorts_observed": int(len(sub)),
                "pct_present": round(100 * sub["present"].mean(), 1),
            })
        rows.append({
            "duration_group": group, "relative_period": -1,
            "n_cohorts_observed": n_cohort_events, "pct_present": None,
        })

    result = pd.DataFrame(rows).sort_values(["duration_group", "relative_period"])
    result = result[result["relative_period"] >= 0]
    return result.reset_index(drop=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db-path", type=Path, default=DEFAULT_DB_PATH)
    parser.add_argument("--out-path", type=Path, default=DEFAULT_OUT_PATH)
    args = parser.parse_args()

    result = compute_presence_by_group(args.db_path)
    for group in result["duration_group"].unique():
        sub = result[result["duration_group"] == group]
        print(f"\n{group.upper()} -- entrant presence rate by relative period (>= {PAX_FLOOR} pax):")
        print(sub[["relative_period", "n_cohorts_observed", "pct_present"]].to_string(index=False))

    args.out_path.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(args.out_path, index=False)
    print(f"\nSaved to {args.out_path}")


if __name__ == "__main__":
    main()
