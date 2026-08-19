"""Exploratory collapsed-category metrics, computed AFTER seeing the
four-way results (see PROGRESS.md Round 17) -- not pre-specified in the
build plan. Recomputed from labels already on disk; no re-run, no API
spend.

Four collapses, all requested directly rather than chosen to flatter a
number:
- capacity binary: expanding vs. everything else
- capacity binary (alt): any stated posture vs. not_stated
- pricing binary: any stated posture vs. not_stated
- pricing binary (alt): competitive response (defending_share or
  matching_competitors) vs. (holding_fares or not_stated)
"""
from __future__ import annotations

from src.extract.eval_score import load_ground_truth, load_predictions, bool_prf
from pathlib import Path


def binary_prf(y_true: list[bool], y_pred: list[bool], pos_label: str) -> dict:
    r = bool_prf(y_true, y_pred)
    r["pos_label"] = pos_label
    return r


def main() -> None:
    gt = load_ground_truth()
    doc_ids = sorted(gt.keys())
    preds = load_predictions(Path("data/cache/sec_edgar/full_run_results.json"), set(doc_ids))

    def p(doc_id, field, default):
        pr = preds.get(doc_id)
        return default if pr is None else pr[field]

    collapses = []

    # 1. capacity binary: expanding vs everything else
    y_true = [gt[d]["capacity_posture"] == "expanding" for d in doc_ids]
    y_pred = [p(d, "capacity_posture", "not_stated") == "expanding" for d in doc_ids]
    collapses.append(("capacity: expanding vs. rest", binary_prf(y_true, y_pred, "expanding")))

    # 2. capacity binary alt: any stated posture vs not_stated
    y_true = [gt[d]["capacity_posture"] != "not_stated" for d in doc_ids]
    y_pred = [p(d, "capacity_posture", "not_stated") != "not_stated" for d in doc_ids]
    collapses.append(("capacity: any stated vs. not_stated", binary_prf(y_true, y_pred, "stated")))

    # 3. pricing binary: any stated posture vs not_stated
    y_true = [gt[d]["pricing_posture"] != "not_stated" for d in doc_ids]
    y_pred = [p(d, "pricing_posture", "not_stated") != "not_stated" for d in doc_ids]
    collapses.append(("pricing: any stated vs. not_stated", binary_prf(y_true, y_pred, "stated")))

    # 4. pricing binary alt: competitive response vs (holding_fares or not_stated)
    def is_competitive_response(v):
        return v in ("defending_share", "matching_competitors")
    y_true = [is_competitive_response(gt[d]["pricing_posture"]) for d in doc_ids]
    y_pred = [is_competitive_response(p(d, "pricing_posture", "not_stated")) for d in doc_ids]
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


if __name__ == "__main__":
    main()
