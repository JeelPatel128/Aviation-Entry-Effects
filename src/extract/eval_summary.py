"""Freezes Module 5's already-computed eval metrics into a small,
committed summary (`eval/eval_summary.json`) -- aggregate numbers only,
no filing text, no API cost to regenerate the file itself.

Why this exists: the README claimed "eval scoring is committed," but
that was only true of the ground-truth *labels* (`eval/labeled.csv`,
`eval/holdout_labeled.csv`) -- the actual scored metrics
(precision/recall/F1, base rates) lived only in gitignored
`data/cache/sec_edgar/*_results.json` files or as prose in
PROGRESS.md. A fresh clone had no committed artifact for Module 6's
eval-metrics view to read. Fixed here (see PROGRESS.md Round 21).

Reads the held-out (n=30, genuinely independent) scoring output --
already computed and cached locally from Round 19-20's work, not
regenerated here (regenerating it requires the paid extraction run;
this script only re-packages what's already been measured and
reported). Run manually after `python -m src.extract.eval_holdout_report`
if that file needs refreshing; otherwise this just re-serializes what's
on disk.
"""
from __future__ import annotations

import json
from pathlib import Path

HOLDOUT_RESULTS_PATH = Path("data/cache/sec_edgar/eval_holdout_definitions_results.json")
OUT_PATH = Path("eval/eval_summary.json")

# Verified in Round 20 via a token-set-overlap check against the full
# 258-document processed corpus (not just the eval subset) -- see
# PROGRESS.md Round 20, "Correction: the unsupported-assertion subset is
# 0%, not 0.8%". Not recomputed here: doing so requires the full cached
# extraction corpus and the grounding-check logic in src/extract/verify.py
# re-run document by document, which is Module 5 pipeline work, not
# summary packaging.
VERBATIM_SPAN = {
    "n_documents_processed": 258,
    "verbatim_span_strict_failures": 8,
    "verbatim_span_failure_rate": round(8 / 258, 4),
    "unsupported_assertion_count": 0,
    "unsupported_assertion_rate": 0.0,
    "note": "All 8 strict-verbatim-span failures are close paraphrases "
            "(92-100% token overlap with source), not unsupported "
            "assertions. See PROGRESS.md Round 20.",
}


def main() -> None:
    if not HOLDOUT_RESULTS_PATH.exists():
        raise SystemExit(
            f"{HOLDOUT_RESULTS_PATH} not found. Regenerate with "
            f"`python -m src.extract.eval_holdout_report` (requires the "
            f"cached extraction results; see README Module 5 section for "
            f"re-running the paid API from scratch)."
        )

    holdout = json.loads(HOLDOUT_RESULTS_PATH.read_text())

    summary = {
        "eval_set": "held-out (n=30, genuinely independent, zero-shot with definitions)",
        "capacity_posture": {
            "accuracy": holdout["capacity_posture"]["accuracy"],
            "not_stated_base_rate": holdout["capacity_posture"]["not_stated_base_rate"],
            "macro_f1": holdout["capacity_posture"]["macro_f1"],
            "beats_base_rate": holdout["capacity_posture"]["accuracy"] > holdout["capacity_posture"]["not_stated_base_rate"],
        },
        "pricing_posture": {
            "accuracy": holdout["pricing_posture"]["accuracy"],
            "not_stated_base_rate": holdout["pricing_posture"]["not_stated_base_rate"],
            "macro_f1": holdout["pricing_posture"]["macro_f1"],
            "beats_base_rate": holdout["pricing_posture"]["accuracy"] > holdout["pricing_posture"]["not_stated_base_rate"],
        },
        "seasonality_language": {
            "f1": holdout["seasonality_language"]["f1"],
            "precision": holdout["seasonality_language"]["precision"],
            "recall": holdout["seasonality_language"]["recall"],
        },
        "verbatim_span_grounding": VERBATIM_SPAN,
        "decision": "posture-to-entry-group join dropped -- pricing_posture "
                    "accuracy (70.0%) is below its not_stated base rate "
                    "(80.0%); capacity_posture (70.0%) beats its base rate "
                    "(46.7%) but not by a margin supporting a substantive "
                    "claim (95% CI 52.1-83.3%).",
    }

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(summary, indent=2))
    print(f"Saved {OUT_PATH}")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
