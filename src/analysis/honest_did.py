"""Module 4 Step 4: Rambachan & Roth (2023) relative-magnitudes
sensitivity analysis (`Delta^RM`) on the sustained group's event study --
the headline identification caveat (breakdown values 0.15-0.40, well
under the conventional M-bar=1 benchmark). Ad hoc until this round, never
committed (see PROGRESS.md Round 21, "the standing rule").

Uses the Python `honestdid` package (PyPI port of R's reference
`HonestDiD`), diagonal-covariance approximation built from each period's
own analytic SE (same approximation `event_study.py` uses for the joint
pre-trend test -- not the proper full-covariance version documented in
PROGRESS.md, which requires the multiplier-bootstrap covariance matrix
`differences` doesn't expose directly). Cross-validating against R's
`HonestDiD` via `rpy2` is documented in PROGRESS.md Round 9 but not
re-run here -- see README's Reproducibility section for why (a heavy
native-dependency chain: R, GLPK, cmake, a Rust toolchain).

Reports the breakdown M-bar* for three targets on the sustained group:
on-impact (relative period 0), peak (relative period 2), and the
average over relative periods 0-8 -- the same three targets the README
cites.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import honestdid as hd
import numpy as np
import pandas as pd

from src.analysis.build_panel import DEFAULT_OUT_PATH as DEFAULT_PANEL_PATH
from src.analysis.event_study import fit_event_study

DEFAULT_OUT_PATH = Path(__file__).resolve().parents[2] / "data" / "analysis" / "honest_did.json"
# C-LF is simulation-based: ~10s PER Mbar evaluation measured directly
# (see PROGRESS.md Round 21). A grid scan (tried first: 201 points, then
# 51) does not finish in reasonable time -- 51 points x 3 targets would
# be ~25 minutes. The confidence set widens monotonically in Mbar here
# (checked: CS excludes 0 at Mbar=0, includes it by Mbar=0.5), so a
# breakdown point is a root-finding problem, not a scan -- bisection
# needs ~7 evaluations per target instead of 50+.
MBAR_LO, MBAR_HI, TOLERANCE = 0.0, 2.0, 0.01


def _includes_zero(betahat, sigma, n_pre, n_post, l_vec, mbar) -> bool:
    res = hd.createSensitivityResults_relativeMagnitudes(
        betahat=betahat, sigma=sigma, numPrePeriods=n_pre, numPostPeriods=n_post,
        l_vec=l_vec, Mbarvec=np.array([mbar]), method="C-LF",
    )
    row = res.iloc[0]
    return bool(row["lb"] <= 0 <= row["ub"])


class LVecUnsupported(Exception):
    """The installed honestdid's C-LF method errors on a non-trivial
    (non-basis-vector) l_vec -- documented in PROGRESS.md Round 9, hit
    again here on the 0-8 average target. Not caught silently: callers
    report this explicitly rather than a fabricated or omitted number."""


def _breakdown_mbar(betahat: np.ndarray, sigma: np.ndarray, n_pre: int, n_post: int, l_vec: np.ndarray) -> float | None:
    try:
        lo_includes = _includes_zero(betahat, sigma, n_pre, n_post, l_vec, MBAR_LO)
        hi_includes = _includes_zero(betahat, sigma, n_pre, n_post, l_vec, MBAR_HI)
    except TypeError as e:
        raise LVecUnsupported(str(e)) from e

    lo, hi = MBAR_LO, MBAR_HI
    if lo_includes:
        return 0.0  # already not significant with no relaxation at all
    if not hi_includes:
        return None  # never breaks down within [lo, hi]
    while hi - lo > TOLERANCE:
        mid = round((lo + hi) / 2, 3)
        if _includes_zero(betahat, sigma, n_pre, n_post, l_vec, mid):
            hi = mid
        else:
            lo = mid
    return round(hi, 2)


def compute_breakdown_values(window: pd.DataFrame) -> dict:
    window = window.sort_values("relative_period")
    pre = window[window["relative_period"] < 0]
    post = window[(window["relative_period"] >= 0) & (window["relative_period"] <= 8)]
    n_pre, n_post = len(pre), len(post)

    betahat = np.concatenate([pre["EventAggregation_ATT"].to_numpy(), post["EventAggregation_ATT"].to_numpy()])
    se = np.concatenate([pre["EventAggregation_analytic_std_error"].to_numpy(), post["EventAggregation_analytic_std_error"].to_numpy()])
    sigma = np.diag(se ** 2)

    on_impact = hd.basis_vector(1, n_post).flatten()
    # "Peak" = relative period 2, matching the README's stated definition
    # -- NOT the global-minimum post period. Checked: period 5 is actually
    # more negative (-24.04 vs period 2's -22.19) but carries a larger SE
    # and isn't what "peak" refers to anywhere else in this project's
    # write-up, so the target here matches that existing usage rather
    # than silently redefining "peak" to the minimum.
    post_reset = post.reset_index(drop=True)
    peak_idx = int(post_reset.index[post_reset["relative_period"] == 2][0]) + 1  # 1-indexed
    peak = hd.basis_vector(peak_idx, n_post).flatten()
    avg = np.full(n_post, 1.0 / n_post)

    result = {"peak_relative_period": int(post.iloc[peak_idx - 1]["relative_period"])}
    for key, l_vec in [("on_impact_mbar_star", on_impact), ("peak_mbar_star", peak), ("avg_0_8_mbar_star", avg)]:
        try:
            result[key] = _breakdown_mbar(betahat, sigma, n_pre, n_post, l_vec)
        except LVecUnsupported as e:
            result[key] = None
            result[f"{key}_error"] = (
                "honestdid's installed C-LF method errors on this (non-basis-vector) "
                "l_vec -- documented in PROGRESS.md Round 9 as a known package "
                f"limitation, hit again here. Raw error: {e}"
            )
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel-path", type=Path, default=DEFAULT_PANEL_PATH)
    parser.add_argument("--out-path", type=Path, default=DEFAULT_OUT_PATH)
    parser.add_argument("--group", default="sustained")
    args = parser.parse_args()

    if not args.panel_path.exists():
        raise SystemExit(f"{args.panel_path} not found -- run src/analysis/build_panel.py first.")

    panel = pd.read_parquet(args.panel_path)
    window, _ = fit_event_study(panel, args.group)
    result = compute_breakdown_values(window)
    result["group"] = args.group

    print("=" * 80)
    print(f"RAMBACHAN-ROTH BREAKDOWN VALUES ({args.group} group, Delta^RM, diagonal covariance)")
    print("=" * 80)
    print(f"On-impact (relative period 0): M-bar* = {result['on_impact_mbar_star']}")
    print(f"Peak (relative period {result['peak_relative_period']}): M-bar* = {result['peak_mbar_star']}")
    print(f"Average, relative periods 0-8: M-bar* = {result['avg_0_8_mbar_star']}")
    print()
    print("README cites 0.40 / 0.35 / 0.15 respectively (Python+R cross-validated, Round 9).")

    args.out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out_path, "w") as f:
        json.dump(result, f, indent=2)
    print(f"\nSaved to {args.out_path}")


if __name__ == "__main__":
    main()
