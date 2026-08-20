"""Sun & Abraham (2021) interaction-weighted estimator cross-check on
the sustained group, via R's `fixest::sunab()` (the reference
implementation) through `rpy2` -- the same bridge pattern this project
already uses for the R `HonestDiD` cross-validation (PROGRESS.md Round
9). Routed through R because Python's `pyfixest.did.SaturatedEventStudy`
(the intended Python-only path) hits a real `KeyError` on this panel's
never-treated encoding regardless of window size -- see
PROGRESS.md Round 21/22 and `event_study.py`'s docstring. Not attempted
in Python again here; R's `fixest` is the field's reference
implementation for `sunab()`, not a fallback of last resort.

Requires R (tested: 4.6.1) with the `fixest` package installed
(`Rscript -e 'install.packages("fixest")'`) -- same R environment the
`honestdid` R cross-validation already requires (README's
Reproducibility section documents this dependency; not pinned in
requirements.txt since it's a system-level, not pip-level, dependency).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd
import rpy2.robjects as ro
from rpy2.robjects import pandas2ri
from rpy2.robjects.packages import importr

from src.analysis.build_panel import DEFAULT_OUT_PATH as DEFAULT_PANEL_PATH

DEFAULT_OUT_PATH = Path(__file__).resolve().parents[2] / "data" / "analysis" / "sun_abraham.json"


def fit_sunab(panel: pd.DataFrame, duration_group: str = "sustained") -> pd.DataFrame:
    p = panel[(panel["cohort"] == 0) | (panel["duration_group"] == duration_group)].copy()
    p = p.dropna(subset=["incumbent_avg_fare_real_2015q1"])
    # fixest::sunab's documented never-treated convention: a cohort value
    # that never equals any observed treatment period. Never-treated
    # routes already carry cohort=0 in this panel, and quarter_index
    # starts at 1, so 0 can never collide with a real treatment quarter.
    p["route_id"] = p["route_str"].astype("category").cat.codes

    importr("fixest")
    with (ro.default_converter + pandas2ri.converter).context():
        r_df = ro.conversion.get_conversion().py2rpy(p)
    ro.globalenv["df"] = r_df

    ro.r("""
        fit <- feols(
            incumbent_avg_fare_real_2015q1 ~ sunab(cohort, quarter_index) | route_id + quarter_index,
            data = df, cluster = ~route_id
        )
        # sunab()'s formula macro already computes the interaction-weighted
        # per-relative-period coefficients directly -- coef names come out
        # as "quarter_index::<relative_period>", one row per relative
        # period, not per cohort. No separate aggregation step needed
        # (aggregate(fit, agg="att") gives a single pooled ATT instead,
        # which is a different, less granular number than the event-study
        # table this script wants).
        ct <- as.data.frame(fit$coeftable)
        ct$relative_period <- as.numeric(sub("quarter_index::", "", rownames(ct)))
        ct <- ct[!is.na(ct$relative_period), ]
    """)
    with (ro.default_converter + pandas2ri.converter).context():
        result = ro.conversion.get_conversion().rpy2py(ro.globalenv["ct"])

    result = result.rename(columns={
        "Estimate": "sunab_ATT", "Std. Error": "sunab_std_error",
    })
    return result.sort_values("relative_period").reset_index(drop=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel-path", type=Path, default=DEFAULT_PANEL_PATH)
    parser.add_argument("--out-path", type=Path, default=DEFAULT_OUT_PATH)
    parser.add_argument("--group", default="sustained")
    args = parser.parse_args()

    if not args.panel_path.exists():
        raise SystemExit(f"{args.panel_path} not found -- run src/analysis/build_panel.py first.")

    panel = pd.read_parquet(args.panel_path)
    result = fit_sunab(panel, args.group)

    print("=" * 80)
    print(f"SUN-ABRAHAM ({args.group} group, via R fixest::sunab, rpy2 bridge)")
    print("=" * 80)
    window = result[(result["relative_period"] >= -4) & (result["relative_period"] <= 8)]
    print(window[["relative_period", "sunab_ATT", "sunab_std_error"]].to_string(index=False))

    peak_row = window.loc[window["relative_period"] == 2]
    peak = float(peak_row["sunab_ATT"].iloc[0]) if len(peak_row) else None
    print(f"\nPeak (relative period 2): {peak}")

    args.out_path.parent.mkdir(parents=True, exist_ok=True)
    out = {
        "group": args.group,
        "window": window.to_dict(orient="records"),
        "peak_relative_period_2": peak,
    }
    with open(args.out_path, "w") as f:
        json.dump(out, f, indent=2, default=float)
    print(f"\nSaved to {args.out_path}")


if __name__ == "__main__":
    main()
