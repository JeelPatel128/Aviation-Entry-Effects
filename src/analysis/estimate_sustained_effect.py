"""Module 4 Step 2: the headline finding. Callaway & Sant'Anna (2021)
staggered-adoption event study for the sustained-duration entry group,
reproducing the numbers reported as the project's headline result.

This is the one causal estimate packaged as a committed, one-command-
reproducible script. It is NOT the full Module 4 robustness battery --
see README's Reproducibility section for exactly what that means and
why: the Rambachan-Roth sensitivity analysis (via R's HonestDiD through
rpy2, a heavy native-dependency chain), the Sun-Abraham cross-check, the
placebo and leave-one-carrier-out tests, and the entry-threshold/
market-size sensitivity grid were all run and their results are
documented with full reasoning in PROGRESS.md (Round 9-14), but were
exploratory diagnostic scripts, not preserved as a single packaged
pipeline. Reproducing this one script verifies the headline near-term
event-study coefficients; it does not re-run the full robustness suite.

Uses the 'sustained' duration_group directly from fct_entry_events
(dbt-native, not the ad hoc seasonal/transient_final three-way split
used in some PROGRESS.md rounds for a finer breakdown -- that split's
exact reconstruction logic was not preserved as committed code either,
for the same reason).
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from differences import ATTgt
from scipy import stats

from src.analysis.build_panel import DEFAULT_OUT_PATH as DEFAULT_PANEL_PATH


def fit_sustained_event_study(panel: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    p = panel[(panel["cohort"] == 0) | (panel["duration_group"] == "sustained")].copy()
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
    # Round 13/17 for why this is an approximation and its documented limitations
    df = len(beta)
    pval = 1 - stats.chi2.cdf(W, df)

    diagnostics = {"joint_pretrend_W": W, "joint_pretrend_df": df, "joint_pretrend_p": pval}
    return window, diagnostics


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel-path", type=Path, default=DEFAULT_PANEL_PATH)
    args = parser.parse_args()

    if not args.panel_path.exists():
        raise SystemExit(f"{args.panel_path} not found -- run src/analysis/build_panel.py first.")

    panel = pd.read_parquet(args.panel_path)
    window, diagnostics = fit_sustained_event_study(panel)

    print("=" * 80)
    print("SUSTAINED-GROUP EVENT STUDY (Callaway & Sant'Anna, not_yet_treated controls)")
    print("=" * 80)
    print(window[["relative_period", "EventAggregation_ATT", "EventAggregation_analytic_std_error"]].to_string(index=False))
    print()
    print(f"Joint pre-trend Wald test (diagonal-covariance approximation, see PROGRESS.md "
          f"for the proper full-covariance version): W={diagnostics['joint_pretrend_W']:.3f}, "
          f"df={diagnostics['joint_pretrend_df']}, p={diagnostics['joint_pretrend_p']:.4f} "
          f"({'REJECTS' if diagnostics['joint_pretrend_p'] < 0.05 else 'fails to reject'} flatness at 5%)")
    print()
    print("This reproduces the headline near-term coefficients. It does NOT reproduce the")
    print("Rambachan-Roth breakdown values, the Sun-Abraham cross-check, the placebo/leave-one-out")
    print("tests, or the threshold/market-size sensitivity grid -- see README and PROGRESS.md.")


if __name__ == "__main__":
    main()
