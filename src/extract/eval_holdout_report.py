"""Scores the definitions-in-prompt (Round 18) predictions against the
held-out set ONLY (eval/holdout_labeled.csv, n=30) -- never against the
original 100, which motivated the fix and would make any accuracy
number circular.

Reports the same field-level metrics as eval_score.py, plus Wilson-
score confidence intervals on the n=30 headline numbers (a small
sample; a point estimate alone overstates precision), the four
collapsed-category binaries recomputed on the held-out set, and the
zero-shot-with-definitions row of the ablation comparison table.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from src.extract.eval_collapsed import binary_prf
from src.extract.eval_score import load_ground_truth, load_predictions, print_report, score

HOLDOUT_LABELED_PATH = Path("eval/holdout_labeled.csv")
DEFINITIONS_PREDICTIONS_PATH = Path("data/cache/sec_edgar/full_run_results.json")


def wilson_ci(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson score interval -- more reliable than the normal
    (Wald) approximation at small n or when the proportion is near 0 or
    1, both of which apply here (n=30, several classes with 0 support).
    """
    if n == 0:
        return (float("nan"), float("nan"))
    p = successes / n
    denom = 1 + z**2 / n
    center = (p + z**2 / (2 * n)) / denom
    half_width = (z * math.sqrt((p * (1 - p) + z**2 / (4 * n)) / n)) / denom
    return (max(0.0, center - half_width), min(1.0, center + half_width))


def main() -> None:
    gt = load_ground_truth(HOLDOUT_LABELED_PATH)
    doc_ids = set(gt.keys())
    print(f"Held-out ground truth: {len(gt)} documents\n")

    preds = load_predictions(DEFINITIONS_PREDICTIONS_PATH, doc_ids)
    n_missing = sum(1 for d in doc_ids if d not in preds or preds[d] is None)
    print(f"Predictions loaded: {len(preds)}, missing/failed: {n_missing}\n")

    results = score(preds, gt, "zero-shot with definitions (held-out, n=30)")
    print_report(results)

    print("\n" + "=" * 90)
    print("CONFIDENCE INTERVALS (Wilson 95%, n=30 -- wide by construction, read accordingly)")
    print("=" * 90)
    n = len(doc_ids)
    cap_correct = round(results["capacity_posture"]["accuracy"] * n)
    price_correct = round(results["pricing_posture"]["accuracy"] * n)
    seas_correct = round(results["seasonality_language"]["accuracy"] * n)
    for label, correct in [("capacity_posture accuracy", cap_correct),
                            ("pricing_posture accuracy", price_correct),
                            ("seasonality_language accuracy", seas_correct)]:
        lo, hi = wilson_ci(correct, n)
        print(f"{label}: {correct}/{n} = {100*correct/n:.1f}%  [95% CI: {100*lo:.1f}%, {100*hi:.1f}%]")

    print("\n" + "=" * 90)
    print("CLASS SUPPORT IN HELD-OUT GROUND TRUTH -- flagging zero-support classes")
    print("=" * 90)
    for field in ["capacity_posture", "pricing_posture"]:
        support = results[field]["per_class"]
        for cls, v in support.items():
            flag = "  <-- ZERO SUPPORT: recall undefined on this held-out set" if v["support"] == 0 else ""
            print(f"{field}.{cls}: support={v['support']}{flag}")

    print("\n" + "=" * 90)
    print("COLLAPSED-CATEGORY BINARIES, HELD-OUT SET (n=30)")
    print("=" * 90)
    doc_ids_sorted = sorted(doc_ids)

    def p(doc_id, field, default):
        pr = preds.get(doc_id)
        return default if pr is None else pr[field]

    collapses = []
    y_true = [gt[d]["capacity_posture"] == "expanding" for d in doc_ids_sorted]
    y_pred = [p(d, "capacity_posture", "not_stated") == "expanding" for d in doc_ids_sorted]
    collapses.append(("capacity: expanding vs. rest", binary_prf(y_true, y_pred, "expanding")))

    y_true = [gt[d]["capacity_posture"] != "not_stated" for d in doc_ids_sorted]
    y_pred = [p(d, "capacity_posture", "not_stated") != "not_stated" for d in doc_ids_sorted]
    collapses.append(("capacity: any stated vs. not_stated", binary_prf(y_true, y_pred, "stated")))

    y_true = [gt[d]["pricing_posture"] != "not_stated" for d in doc_ids_sorted]
    y_pred = [p(d, "pricing_posture", "not_stated") != "not_stated" for d in doc_ids_sorted]
    collapses.append(("pricing: any stated vs. not_stated", binary_prf(y_true, y_pred, "stated")))

    def is_competitive_response(v):
        return v in ("defending_share", "matching_competitors")
    y_true = [is_competitive_response(gt[d]["pricing_posture"]) for d in doc_ids_sorted]
    y_pred = [is_competitive_response(p(d, "pricing_posture", "not_stated")) for d in doc_ids_sorted]
    collapses.append(("pricing: competitive response vs. (holding_fares/not_stated)", binary_prf(y_true, y_pred, "competitive_response")))

    print(f"{'collapse':<58}{'base rate':>10}{'accuracy':>10}{'precision':>11}{'recall':>9}{'f1':>9}")
    for label, r in collapses:
        base = f"{r['positive_base_rate']*100:.1f}%"
        acc = f"{r['accuracy']*100:.1f}%"
        prec = f"{r['precision']*100:.1f}%" if r['precision'] == r['precision'] else "n/a"
        rec = f"{r['recall']*100:.1f}%" if r['recall'] == r['recall'] else "n/a"
        f1 = f"{r['f1']*100:.1f}%" if r['f1'] == r['f1'] else "n/a"
        print(f"{label:<58}{base:>10}{acc:>10}{prec:>11}{rec:>9}{f1:>9}")
        print(f"    TP={r['tp']} FP={r['fp']} FN={r['fn']} TN={r['tn']}")

    with open("data/cache/sec_edgar/eval_holdout_definitions_results.json", "w") as f:
        json.dump(results, f, indent=2, default=str)

    print("\n" + "=" * 90)
    print("COMPARISON TABLE")
    print("=" * 90)
    print(f"{'Condition':<38}{'capacity acc':>14}{'pricing acc':>14}{'seasonality F1':>16}")
    print(f"{'Zero-shot, bare enums (n=100)':<38}{'68.0%':>14}{'58.0%':>14}{'53.6%':>16}")
    print(f"{'Zero-shot, definitions (n=30)':<38}"
          f"{results['capacity_posture']['accuracy']*100:>13.1f}%"
          f"{results['pricing_posture']['accuracy']*100:>13.1f}%"
          f"{results['seasonality_language']['f1']*100:>15.1f}%")
    print(f"{'Few-shot examples (n=100)':<38}{'65.0%':>14}{'57.0%':>14}{'46.8%':>16}")
    print(f"{'Few-shot + grounding (n=100)':<38}{'63.0%':>14}{'57.0%':>14}{'44.4%':>16}")


if __name__ == "__main__":
    main()
