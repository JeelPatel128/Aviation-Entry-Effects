"""Module 4 Step 2: the headline finding. Thin CLI wrapper around
`src.analysis.event_study.fit_event_study(panel, "sustained")` -- kept
as a separate entry point since it's the one causal estimate named
directly in run_pipeline.py and the README. See `event_study.py` for
the seasonal/transient groups and the shared implementation.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from src.analysis.build_panel import DEFAULT_OUT_PATH as DEFAULT_PANEL_PATH
from src.analysis.event_study import fit_event_study


def fit_sustained_event_study(panel: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    return fit_event_study(panel, "sustained")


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
          f"({'REJECTS' if diagnostics['joint_pretrend_rejects_5pct'] else 'fails to reject'} flatness at 5%)")
    print()
    print("This reproduces the headline near-term coefficients. It does NOT reproduce the")
    print("Rambachan-Roth breakdown values, the Sun-Abraham cross-check, the placebo/leave-one-out")
    print("tests, or the threshold/market-size sensitivity grid -- see README and PROGRESS.md.")


if __name__ == "__main__":
    main()
