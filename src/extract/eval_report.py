"""Runs eval_score.score() against all 3 prompt variants (zero-shot,
few-shot, few-shot+grounding) and prints the comparison table -- the
"lift from each" the build plan asks for. Zero-shot uses the production
full-corpus results; the other two use the ablation batches from
run_ablation.py.
"""
from __future__ import annotations

import json
from pathlib import Path

from src.extract.eval_score import load_ground_truth, load_predictions, print_report, score

VARIANT_PATHS = {
    "zero_shot": Path("data/cache/sec_edgar/full_run_results.json"),
    "few_shot": Path("data/cache/sec_edgar/ablation/few_shot.json"),
    "few_shot_grounded": Path("data/cache/sec_edgar/ablation/few_shot_grounded.json"),
}

SUMMARY_ROWS = [
    ("capacity_posture accuracy", lambda r: r["capacity_posture"]["accuracy"]),
    ("capacity_posture macro F1", lambda r: r["capacity_posture"]["macro_f1"]),
    ("pricing_posture accuracy", lambda r: r["pricing_posture"]["accuracy"]),
    ("pricing_posture macro F1", lambda r: r["pricing_posture"]["macro_f1"]),
    ("seasonality_language F1", lambda r: r["seasonality_language"]["f1"]),
    ("named_competitors F1 (normalized)", lambda r: r["named_competitors"]["normalized"]["f1"]),
    ("named_markets F1 (normalized)", lambda r: r["named_markets"]["normalized"]["f1"]),
]


def main() -> None:
    gt = load_ground_truth()
    doc_ids = set(gt.keys())

    all_results = {}
    for name, path in VARIANT_PATHS.items():
        preds = load_predictions(path, doc_ids)
        n_missing = sum(1 for d in doc_ids if d not in preds or preds[d] is None)
        print(f"variant={name}: {len(preds)} predictions loaded, {n_missing} missing/failed")
        results = score(preds, gt, name)
        all_results[name] = results
        print_report(results)

    out_path = Path("data/cache/sec_edgar/eval_all_variants_results.json")
    with open(out_path, "w") as f:
        json.dump(all_results, f, indent=2, default=str)
    print(f"\nWrote {out_path}")

    print("\n\n" + "=" * 90)
    print("ABLATION SUMMARY -- lift from each variant")
    print("=" * 90)
    print(f"{'metric':<45}{'zero-shot':>15}{'few-shot':>15}{'few-shot+ground':>18}")
    for label, fn in SUMMARY_ROWS:
        vals = [fn(all_results[v]) for v in ["zero_shot", "few_shot", "few_shot_grounded"]]
        print(f"{label:<45}" + "".join(f"{v*100:>14.1f}%" for v in vals))


if __name__ == "__main__":
    main()
