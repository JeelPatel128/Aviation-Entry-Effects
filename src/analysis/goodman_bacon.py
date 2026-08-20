"""Module 4 Step 1 (Round 8-9): plain TWFE, then a manual Goodman-Bacon
(2021) decomposition demonstrating *why* TWFE fails under staggered
adoption with time-varying treatment effects -- no PyPI package existed
for this at build time (`bacondecomp`, `goodman-bacon`, `pybacon` all
checked, none available), so it was implemented by hand as an ad hoc
script and never committed until now (see PROGRESS.md Round 21, "the
standing rule").

**A documented simplification of Bacon's exact variance-based weight,
not a re-derivation of the closed-form formula** (same caveat as the
original ad hoc version): every unordered pair of treated cohorts
(g_A < g_B) yields two comparisons --

- **clean**: A (already treated) vs. B (not yet treated) is a valid
  2x2 over the window [g_A, g_B), the only window where B is a valid
  not-yet-treated control for A.
- **forbidden**: B's effect estimated using A as a control over
  A's post-treatment history is contaminated, because A is *already
  treated* throughout -- Goodman-Bacon's namesake failure mode.

Each treated cohort is also compared against the never-treated pool
(always clean, window = the cohort's own post-treatment horizon).
Comparisons are weighted by `n_A * n_B * n_periods`, `n_periods` being
the comparison window's length in quarters -- consistent with the
original's documented weighting choice.

**WITHDRAWN, Round 23: this decomposition fails its own defining
identity.** A Goodman-Bacon decomposition is a weighted average of 2x2
DiD comparisons that must reconstruct the TWFE coefficient it
decomposes -- that identity is what makes "TWFE is a weighted average
of these comparisons, some of them forbidden" a meaningful claim rather
than just a pile of unrelated numbers. Checked directly (`main()` prints
this every run): the weighted sum of every bucket's DiD here is
**-10.08**; TWFE on the same sample, same outcome, same regression is
**+7.00**. A 17-point gap, not rounding noise. Root cause: the
`n_A * n_B * n_periods` weighting used here (described above) was
always documented as "a simplification of Bacon's exact variance-based
weight, not a re-derivation of the closed-form formula" -- that
simplification is not just imprecise, it does not preserve the
identity that makes a Goodman-Bacon decomposition a decomposition.
**Nothing about the decomposition -- bucket magnitudes, sign story, or
the 47.1%/0.9% weight split -- is reported as a result anywhere in this
project.** `fit_twfe()` is unaffected by this and remains reported: it
is a standard, correctly-specified two-way fixed-effects regression,
independent of the decomposition attempted alongside it. See
`PROGRESS.md` Round 23 and README §3 for what's said about the TWFE-
vs-C&S sign disagreement without the (withdrawn) decomposition's
explanation for it.

Original attempt, kept below for the record of what was tried, not as
a working method:
"""
from __future__ import annotations

import argparse
import json
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
from linearmodels.panel import PanelOLS

from src.analysis.build_panel import DEFAULT_OUT_PATH as DEFAULT_PANEL_PATH

DEFAULT_OUT_PATH = Path(__file__).resolve().parents[2] / "data" / "analysis" / "goodman_bacon.json"
PRE_WINDOW = 4


def fit_twfe(panel: pd.DataFrame) -> dict:
    p = panel.dropna(subset=["incumbent_avg_fare_real_2015q1"]).copy()
    p = p.set_index(["route_str", "quarter_index"])
    mod = PanelOLS.from_formula(
        "incumbent_avg_fare_real_2015q1 ~ treated + EntityEffects + TimeEffects", data=p
    )
    res = mod.fit(cov_type="clustered", cluster_entity=True)
    ci = res.conf_int().loc["treated"]
    return {
        "att": float(res.params["treated"]),
        "se": float(res.std_errors["treated"]),
        "ci_low": float(ci.iloc[0]),
        "ci_high": float(ci.iloc[1]),
    }


def _period_mean(panel: pd.DataFrame, routes: set, qi_range: range) -> float | None:
    sub = panel[panel["route_str"].isin(routes) & panel["quarter_index"].isin(qi_range)]
    sub = sub["incumbent_avg_fare_real_2015q1"].dropna()
    return float(sub.mean()) if len(sub) else None


def goodman_bacon_decomposition(panel: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    cohort_routes = (
        panel[panel["cohort"] > 0][["route_str", "cohort"]]
        .drop_duplicates()
        .groupby("cohort")["route_str"]
        .apply(set)
        .to_dict()
    )
    never_treated_routes = set(panel.loc[panel["cohort"] == 0, "route_str"].unique())
    cohorts = sorted(cohort_routes)

    comparisons = []

    # Treated-vs-never-treated: always clean.
    for g in cohorts:
        pre = _period_mean(panel, cohort_routes[g], range(g - PRE_WINDOW, g))
        post = _period_mean(panel, cohort_routes[g], range(g, g + PRE_WINDOW))
        ctrl_pre = _period_mean(panel, never_treated_routes, range(g - PRE_WINDOW, g))
        ctrl_post = _period_mean(panel, never_treated_routes, range(g, g + PRE_WINDOW))
        if None in (pre, post, ctrl_pre, ctrl_post):
            continue
        did = (post - pre) - (ctrl_post - ctrl_pre)
        weight = len(cohort_routes[g]) * len(never_treated_routes) * PRE_WINDOW
        comparisons.append({"type": "clean", "pair": f"{g} vs never-treated", "did": did, "weight": weight})

    # Treated-vs-treated pairs: clean (early vs not-yet-treated late) and forbidden (late vs already-treated early).
    for g_a, g_b in combinations(cohorts, 2):
        if g_b <= g_a:
            g_a, g_b = g_b, g_a
        window = g_b - g_a
        if window < 1:
            continue

        # Clean: A's effect, B not-yet-treated over [g_a, g_b).
        pre_a = _period_mean(panel, cohort_routes[g_a], range(g_a - PRE_WINDOW, g_a))
        post_a = _period_mean(panel, cohort_routes[g_a], range(g_a, g_b))
        pre_b = _period_mean(panel, cohort_routes[g_b], range(g_a - PRE_WINDOW, g_a))
        post_b = _period_mean(panel, cohort_routes[g_b], range(g_a, g_b))
        if None not in (pre_a, post_a, pre_b, post_b):
            did = (post_a - pre_a) - (post_b - pre_b)
            weight = len(cohort_routes[g_a]) * len(cohort_routes[g_b]) * window
            comparisons.append({"type": "clean", "pair": f"{g_a} vs {g_b} (not-yet-treated)", "did": did, "weight": weight})

        # Forbidden: B's effect, A already-treated, over [g_b, g_b + PRE_WINDOW).
        pre_b2 = _period_mean(panel, cohort_routes[g_b], range(g_b - PRE_WINDOW, g_b))
        post_b2 = _period_mean(panel, cohort_routes[g_b], range(g_b, g_b + PRE_WINDOW))
        pre_a2 = _period_mean(panel, cohort_routes[g_a], range(g_b - PRE_WINDOW, g_b))
        post_a2 = _period_mean(panel, cohort_routes[g_a], range(g_b, g_b + PRE_WINDOW))
        if None not in (pre_b2, post_b2, pre_a2, post_a2):
            did = (post_b2 - pre_b2) - (post_a2 - pre_a2)
            weight = len(cohort_routes[g_a]) * len(cohort_routes[g_b]) * PRE_WINDOW
            comparisons.append({"type": "forbidden", "pair": f"{g_b} vs {g_a} (already-treated)", "did": did, "weight": weight})

    df = pd.DataFrame(comparisons)
    summary = {}
    for t in ("clean", "forbidden"):
        sub = df[df["type"] == t]
        summary[t] = {
            "n_comparisons": int(len(sub)),
            "raw_count_share": None,
            "weighted_mean_did": float(np.average(sub["did"], weights=sub["weight"])) if len(sub) else None,
            "total_weight": float(sub["weight"].sum()),
        }
    total_n = summary["clean"]["n_comparisons"] + summary["forbidden"]["n_comparisons"]
    total_w = summary["clean"]["total_weight"] + summary["forbidden"]["total_weight"]
    for t in ("clean", "forbidden"):
        summary[t]["raw_count_share"] = round(100 * summary[t]["n_comparisons"] / total_n, 1) if total_n else None
        summary[t]["weighted_share"] = round(100 * summary[t]["total_weight"] / total_w, 1) if total_w else None

    return df, summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel-path", type=Path, default=DEFAULT_PANEL_PATH)
    parser.add_argument("--out-path", type=Path, default=DEFAULT_OUT_PATH)
    args = parser.parse_args()

    if not args.panel_path.exists():
        raise SystemExit(f"{args.panel_path} not found -- run src/analysis/build_panel.py first.")

    panel = pd.read_parquet(args.panel_path)

    print("=" * 80)
    print("STEP 1: Plain TWFE")
    print("=" * 80)
    twfe = fit_twfe(panel)
    print(f"ATT = {twfe['att']:.2f}  SE = {twfe['se']:.2f}  "
          f"95% CI [{twfe['ci_low']:.2f}, {twfe['ci_high']:.2f}]")

    print("\n" + "=" * 80)
    print("STEP 1b: Goodman-Bacon decomposition -- IDENTITY CHECK (Round 23)")
    print("=" * 80)
    df, summary = goodman_bacon_decomposition(panel)
    for t in ("clean", "forbidden"):
        s = summary[t]
        print(f"{t.upper():>10}: n={s['n_comparisons']} ({s['raw_count_share']}% by raw count, "
              f"{s['weighted_share']}% by weight), weighted mean DiD = {s['weighted_mean_did']:.2f}")

    weighted_sum = float(np.average(df["did"], weights=df["weight"]))
    identity_gap = weighted_sum - twfe["att"]
    print(f"\nA Goodman-Bacon decomposition's bucket-weighted average must equal the TWFE")
    print(f"coefficient it decomposes -- that identity is the whole point.")
    print(f"  Weighted sum of all bucket DiDs: {weighted_sum:.2f}")
    print(f"  TWFE (same sample, same outcome, same regression this decomposes): {twfe['att']:.2f}")
    print(f"  Gap: {identity_gap:.2f}")
    identity_holds = abs(identity_gap) < 1.0  # tolerance: rounding/window noise, not a 17-point gap
    print(f"  {'RECONCILES' if identity_holds else 'DOES NOT RECONCILE'} -- "
          f"{'bucket signs are surprising but the arithmetic is sound' if identity_holds else 'the approximate weighting scheme does not reconstruct the regression it claims to decompose'}.")
    if not identity_holds:
        print("\n  WITHDRAWN: the decomposition (bucket magnitudes AND the 47.1%/0.9% weight")
        print("  split) is not reported as a result anywhere -- see README/PROGRESS.md Round 23.")
        print("  TWFE itself is unaffected and remains reported.")

    out = {
        "twfe": twfe,
        "goodman_bacon_decomposition": {
            "status": "reconciles" if identity_holds else "WITHDRAWN -- fails its own identity, not reported as a result",
            "weighted_sum_of_buckets": weighted_sum,
            "twfe_att": twfe["att"],
            "identity_gap": identity_gap,
            "bucket_summary_for_diagnostic_purposes_only": summary,
        },
    }
    args.out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out_path, "w") as f:
        json.dump(out, f, indent=2)
    df.to_csv(args.out_path.with_suffix(".comparisons.csv"), index=False)
    print(f"\nSaved to {args.out_path}")


if __name__ == "__main__":
    main()
