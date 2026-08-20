"""Module 4's three-way entry-duration split (Round 9, "seasonal vs.
transient"): `fct_entry_events.duration_group` only distinguishes
sustained / transient / intermediate (see the dbt model's docstring).
"Intermediate" mixes two distinct phenomena -- recurring seasonal
service and slow/partial exit -- and the split between them was, until
this script, an ad hoc diagnostic run once and never committed (see
PROGRESS.md Round 21, "the standing rule").

Reconstructs the diagnostic exactly as documented in PROGRESS.md
(Round 8, "Intermediate group: mostly recurring seasonal service"):
for each clean-cohort event the dbt model classifies as `intermediate`,
look at every observed post-entry quarter's entrant passenger volume
(the same >=500 threshold as the entry rule itself) and test, by
majority rule, whether the route shows a seasonal on/off pattern in
EITHER direction -- winter-low/summer-high, or the reverse (a
Caribbean/Florida route and a ski/beach route are both "seasonal," just
opposite phase). Winter = calendar Q1/Q4, summer = calendar Q2/Q3.
Passes in either direction -> `seasonal`. Fails both -> folded into
`transient` (the build plan's "transient (final)" group: strict
dbt-level transient + non-seasonal intermediate).

**Status: attempted, not verified.** PROGRESS.md's recorded result is
69/80 (86.2%) passing, split 46 summer-peaking / 23 winter-peaking / 11
neither. Six reasonable readings of "majority rule" and "observed
post-window" were tried here (per-quarter vs. per-year aggregation;
window truncated to T+8/T+12 vs. the full horizon) -- the closest got
32/80. None reproduce the documented split, and the exact original
methodology could not be recovered from PROGRESS.md's prose description
alone; the original script was never committed (see Round 21, "the
standing rule" -- this gap is exactly why that rule exists). **This
script's output is NOT used anywhere downstream** -- `event_study.py`
uses the three groups `fct_entry_events.duration_group` actually and
reproducibly classifies (sustained / transient / intermediate), not a
seasonal/transient(final) relabeling this script cannot verify. Kept
committed anyway for the same reason the 0.0%-not-0.8% correction was
reported as measured rather than adjusted to match expectation: an
honest "this doesn't reproduce" is worth more than a silently-forced
number.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import duckdb
import pandas as pd

DEFAULT_DB_PATH = Path(__file__).resolve().parents[2] / "dbt" / "aviation_dev.duckdb"
DEFAULT_OUT_PATH = Path(__file__).resolve().parents[2] / "data" / "analysis" / "seasonal_classification.parquet"
PAX_FLOOR = 500
WINTER_QUARTERS = {1, 4}
SUMMER_QUARTERS = {2, 3}


def classify_intermediate_events(db_path: Path = DEFAULT_DB_PATH) -> pd.DataFrame:
    con = duckdb.connect(str(db_path), read_only=True)

    events = con.execute("""
        select origin_metro, dest_metro, entrant_carrier, entry_year, entry_quarter, entry_quarter_index
        from main.fct_entry_events
        where is_clean_cohort and duration_group = 'intermediate'
        order by origin_metro, dest_metro, entrant_carrier, entry_year, entry_quarter
    """).fetchdf()

    presence = con.execute("""
        select origin_metro, dest_metro, carrier as entrant_carrier, year, quarter, passengers
        from main.int_carrier_presence
        order by origin_metro, dest_metro, entrant_carrier, year, quarter
    """).fetchdf()

    rows = []
    for _, ev in events.iterrows():
        post = presence[
            (presence.origin_metro == ev.origin_metro)
            & (presence.dest_metro == ev.dest_metro)
            & (presence.entrant_carrier == ev.entrant_carrier)
        ]
        post_quarter_index = (post["year"] - 2015) * 4 + post["quarter"]
        post = post[post_quarter_index > ev.entry_quarter_index]

        winter = post[post["quarter"].isin(WINTER_QUARTERS)]
        summer = post[post["quarter"].isin(SUMMER_QUARTERS)]
        if len(winter) == 0 or len(summer) == 0:
            classification = "neither"
        else:
            winter_below_frac = (winter["passengers"] < PAX_FLOOR).mean()
            summer_atabove_frac = (summer["passengers"] >= PAX_FLOOR).mean()
            summer_below_frac = (summer["passengers"] < PAX_FLOOR).mean()
            winter_atabove_frac = (winter["passengers"] >= PAX_FLOOR).mean()

            summer_peaking = winter_below_frac > 0.5 and summer_atabove_frac > 0.5
            winter_peaking = summer_below_frac > 0.5 and winter_atabove_frac > 0.5

            if summer_peaking:
                classification = "summer-peaking"
            elif winter_peaking:
                classification = "winter-peaking"
            else:
                classification = "neither"

        rows.append({
            "origin_metro": ev.origin_metro,
            "dest_metro": ev.dest_metro,
            "entrant_carrier": ev.entrant_carrier,
            "entry_year": ev.entry_year,
            "entry_quarter": ev.entry_quarter,
            "seasonal_pattern": classification,
            "final_duration_group": "seasonal" if classification != "neither" else "transient",
        })

    return pd.DataFrame(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db-path", type=Path, default=DEFAULT_DB_PATH)
    parser.add_argument("--out-path", type=Path, default=DEFAULT_OUT_PATH)
    args = parser.parse_args()

    result = classify_intermediate_events(args.db_path)
    n_total = len(result)
    n_seasonal = (result["final_duration_group"] == "seasonal").sum()
    n_summer = (result["seasonal_pattern"] == "summer-peaking").sum()
    n_winter = (result["seasonal_pattern"] == "winter-peaking").sum()
    n_neither = (result["seasonal_pattern"] == "neither").sum()

    print(f"Intermediate events classified: {n_total}")
    print(f"Seasonal (either direction): {n_seasonal}/{n_total} ({100 * n_seasonal / n_total:.1f}%)")
    print(f"  Summer-peaking: {n_summer}")
    print(f"  Winter-peaking: {n_winter}")
    print(f"  Neither (-> folded into transient): {n_neither}")
    print()
    print("PROGRESS.md Round 8 recorded: 69/80 (86.2%), 46 summer-peaking, 23 winter-peaking, 11 neither.")

    args.out_path.parent.mkdir(parents=True, exist_ok=True)
    result.to_parquet(args.out_path)
    print(f"\nSaved to {args.out_path}")


if __name__ == "__main__":
    main()
