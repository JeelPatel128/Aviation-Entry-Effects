"""Module 4 Step 2 (generalized): Callaway & Sant'Anna (2021) event study
for any of the three canonical entry-duration groups -- sustained /
seasonal / transient, from `fct_entry_events_final.duration_group_final`
(PROGRESS.md Round 22) -- against not-yet-treated/never-treated controls,
plus the diagonal-covariance joint pre-trend Wald test.
`estimate_sustained_effect.py` is a thin backward-compatible wrapper
around `fit_event_study(panel, "sustained")`.

**Round 9's original "sustained/seasonal/transient(final)" split
(69/80 intermediate events seasonal) is withdrawn**, not reproduced --
that ad hoc script was never committed, and this project's reconstruction
attempts (`seasonal_classification.py`, six variants) landed at 22-32/80,
not 69/80. `int_seasonal_classification.sql` / `fct_entry_events_final.sql`
define this project's own canonical seasonal test going forward (29/80
seasonal under that definition) -- see those models' docstrings for the
full definition and rationale. `sustained` is a byte-for-byte pass-through
of `fct_entry_events.duration_group` either way (asserted by a dbt test),
so the headline finding is unaffected by any of this.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from differences import ATTgt
from scipy import stats

from src.analysis.build_panel import DEFAULT_OUT_PATH as DEFAULT_PANEL_PATH

DURATION_GROUPS = ["sustained", "seasonal", "transient"]
DEFAULT_OUT_DIR = Path(__file__).resolve().parents[2] / "data" / "analysis" / "event_study"


def fit_event_study(panel: pd.DataFrame, duration_group: str) -> tuple[pd.DataFrame, dict]:
    if duration_group not in DURATION_GROUPS:
        raise ValueError(f"duration_group must be one of {DURATION_GROUPS}, got {duration_group!r}")

    p = panel[(panel["cohort"] == 0) | (panel["duration_group"] == duration_group)].copy()
    p["cohort"] = np.where(p["cohort"] == 0, np.nan, p["cohort"])
    p_indexed = p.set_index(["route_str", "quarter_index"])

    att = ATTgt(data=p_indexed, cohort_column="cohort")
    att.fit("incumbent_avg_fare_real_2015q1", control_group="not_yet_treated", progress_bar=False)
    event = att.aggregate("event")
    event_flat = event.copy()
    event_flat.columns = ["_".join([c for c in col if c]) for col in event_flat.columns]
    event_flat = event_flat.reset_index()
    window = event_flat[(event_flat.relative_period >= -4) & (event_flat.relative_period <= 8)].sort_values("relative_period")

    pre = window[window["relative_period"] < 0]
    beta = pre["EventAggregation_ATT"].to_numpy()
    se = pre["EventAggregation_analytic_std_error"].to_numpy()
    W = float(np.sum((beta / se) ** 2))  # diagonal-covariance approximation -- see PROGRESS.md
    df = len(beta)
    pval = 1 - stats.chi2.cdf(W, df)

    n_events = int(panel.loc[panel["duration_group"] == duration_group, "route_str"].nunique())
    n_cohort_quarters = int(panel.loc[panel["duration_group"] == duration_group, "cohort"].nunique())

    diagnostics = {
        "duration_group": duration_group,
        "n_routes": n_events,
        "n_cohort_quarters": n_cohort_quarters,
        "joint_pretrend_W": W,
        "joint_pretrend_df": df,
        "joint_pretrend_p": pval,
        "joint_pretrend_rejects_5pct": bool(pval < 0.05),
    }
    return window, diagnostics


def fit_all_groups(panel: pd.DataFrame) -> tuple[dict[str, pd.DataFrame], dict[str, dict]]:
    windows, diags = {}, {}
    for group in DURATION_GROUPS:
        windows[group], diags[group] = fit_event_study(panel, group)
    return windows, diags


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel-path", type=Path, default=DEFAULT_PANEL_PATH)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--group", choices=DURATION_GROUPS, default=None,
                         help="Fit one group only. Default: fit all three.")
    args = parser.parse_args()

    if not args.panel_path.exists():
        raise SystemExit(f"{args.panel_path} not found -- run src/analysis/build_panel.py first.")

    panel = pd.read_parquet(args.panel_path)
    groups = [args.group] if args.group else DURATION_GROUPS

    args.out_dir.mkdir(parents=True, exist_ok=True)
    all_diagnostics = {}
    for group in groups:
        window, diagnostics = fit_event_study(panel, group)
        print("=" * 80)
        print(f"{group.upper()}-GROUP EVENT STUDY (Callaway & Sant'Anna, not_yet_treated controls)")
        print("=" * 80)
        print(window[["relative_period", "EventAggregation_ATT", "EventAggregation_analytic_std_error"]].to_string(index=False))
        print(f"Routes: {diagnostics['n_routes']}, cohort quarters: {diagnostics['n_cohort_quarters']}")
        print(f"Joint pre-trend Wald (diagonal approx.): W={diagnostics['joint_pretrend_W']:.3f}, "
              f"df={diagnostics['joint_pretrend_df']}, p={diagnostics['joint_pretrend_p']:.4f} "
              f"({'REJECTS' if diagnostics['joint_pretrend_rejects_5pct'] else 'fails to reject'} flatness at 5%)")
        print()

        window.to_csv(args.out_dir / f"{group}_event_study.csv", index=False)
        all_diagnostics[group] = diagnostics

    with open(args.out_dir / "joint_pretrend_diagnostics.json", "w") as f:
        json.dump(all_diagnostics, f, indent=2)
    print(f"Saved event-study tables and diagnostics to {args.out_dir}")


if __name__ == "__main__":
    main()
