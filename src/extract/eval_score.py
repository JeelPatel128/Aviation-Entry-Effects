"""Module 5 eval scoring: precision/recall/F1 on the 5 judgment fields
(PROGRESS.md Round 15 scope decision), confusion matrices for both
posture fields, and list-field matching under two explicit rules.

Ground truth: eval/labeled.csv (100 hand-labeled documents, rubric at
eval/labeling_rubric.md). Predictions: a results file in the same shape
as data/cache/sec_edgar/full_run_results.json (custom_id + extraction),
filtered to the labeled doc_ids -- this module never assumes a specific
prompt variant, so the same scoring code runs zero-shot, few-shot, and
few-shot+grounding results identically for the ablation.
"""
from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

LABELED_PATH = Path("eval/labeled.csv")
TO_LABEL_PATH = Path("eval/to_label.csv")

POSTURE_FIELDS = ["capacity_posture", "pricing_posture"]
LIST_FIELDS = ["named_competitors", "named_markets"]
BOOL_FIELD = "seasonality_language"
CAPACITY_CLASSES = ["expanding", "disciplined", "reducing", "not_stated"]
PRICING_CLASSES = ["defending_share", "holding_fares", "matching_competitors", "not_stated"]


def load_ground_truth(path: Path = LABELED_PATH) -> dict[str, dict]:
    with open(path) as f:
        rows = list(csv.DictReader(f))
    gt = {}
    for r in rows:
        gt[r["doc_id"]] = {
            "capacity_posture": r["capacity_posture"],
            "pricing_posture": r["pricing_posture"],
            "named_competitors": [x.strip() for x in r["named_competitors"].split(";") if x.strip()],
            "named_markets": [x.strip() for x in r["named_markets"].split(";") if x.strip()],
            "seasonality_language": r["seasonality_language"].strip().lower() == "true",
        }
    return gt


def load_predictions(results_path: Path, doc_ids: set[str]) -> dict[str, dict]:
    with open(results_path) as f:
        results = json.load(f)
    preds = {}
    for r in results:
        cid = r.get("custom_id")
        if cid not in doc_ids:
            continue
        if r.get("status") != "succeeded":
            preds[cid] = None  # extraction failed -- scored as a miss on every field
            continue
        ex = r["extraction"]
        preds[cid] = {
            "capacity_posture": ex.get("capacity_posture", "not_stated"),
            "pricing_posture": ex.get("pricing_posture", "not_stated"),
            "named_competitors": ex.get("named_competitors", []) or [],
            "named_markets": ex.get("named_markets", []) or [],
            "seasonality_language": bool(ex.get("seasonality_language", False)),
        }
    return preds


# ------------------------- categorical fields -------------------------


def confusion_matrix(y_true: list[str], y_pred: list[str], classes: list[str]) -> dict:
    cm = {t: {p: 0 for p in classes} for t in classes}
    for t, p in zip(y_true, y_pred):
        cm[t][p] += 1
    return cm


def per_class_prf(y_true: list[str], y_pred: list[str], classes: list[str]) -> dict:
    out = {}
    for c in classes:
        tp = sum(1 for t, p in zip(y_true, y_pred) if t == c and p == c)
        fp = sum(1 for t, p in zip(y_true, y_pred) if t != c and p == c)
        fn = sum(1 for t, p in zip(y_true, y_pred) if t == c and p != c)
        support = sum(1 for t in y_true if t == c)
        precision = tp / (tp + fp) if (tp + fp) else float("nan")
        recall = tp / (tp + fn) if (tp + fn) else float("nan")
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) and precision == precision and recall == recall and (precision + recall) > 0 else float("nan")
        out[c] = {"precision": precision, "recall": recall, "f1": f1, "support": support}
    accuracy = sum(1 for t, p in zip(y_true, y_pred) if t == p) / len(y_true)
    macro_p = sum(v["precision"] for v in out.values() if v["precision"] == v["precision"]) / len(classes)
    macro_r = sum(v["recall"] for v in out.values() if v["recall"] == v["recall"]) / len(classes)
    macro_f1 = sum(v["f1"] for v in out.values() if v["f1"] == v["f1"]) / len(classes)
    return {"per_class": out, "accuracy": accuracy, "macro_precision": macro_p, "macro_recall": macro_r, "macro_f1": macro_f1}


def bool_prf(y_true: list[bool], y_pred: list[bool]) -> dict:
    tp = sum(1 for t, p in zip(y_true, y_pred) if t and p)
    fp = sum(1 for t, p in zip(y_true, y_pred) if not t and p)
    fn = sum(1 for t, p in zip(y_true, y_pred) if t and not p)
    tn = sum(1 for t, p in zip(y_true, y_pred) if not t and not p)
    precision = tp / (tp + fp) if (tp + fp) else float("nan")
    recall = tp / (tp + fn) if (tp + fn) else float("nan")
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) and precision == precision and recall == recall else float("nan")
    accuracy = (tp + tn) / len(y_true)
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "precision": precision, "recall": recall, "f1": f1, "accuracy": accuracy,
             "positive_base_rate": sum(y_true) / len(y_true)}


# ---------------------------- list fields -------------------------------


def _normalize_item(s: str) -> str:
    return " ".join(s.strip().lower().split())


def list_field_prf(gt_lists: list[list[str]], pred_lists: list[list[str]], rule: str) -> dict:
    """rule: 'exact' (case-sensitive, as-written) or 'normalized'
    (lowercased, whitespace-collapsed). Both are set-overlap comparisons
    at the item level, micro-averaged (TP/FP/FN pooled across all 100
    documents, not averaged per-document first) -- standard for
    information-extraction list fields, and avoids letting documents
    with 0-1 true items dominate a per-document average.
    """
    norm = _normalize_item if rule == "normalized" else (lambda s: s)
    tp = fp = fn = 0
    exact_set_match_docs = 0
    for gt_items, pred_items in zip(gt_lists, pred_lists):
        gt_set = {norm(x) for x in gt_items}
        pred_set = {norm(x) for x in pred_items}
        tp += len(gt_set & pred_set)
        fp += len(pred_set - gt_set)
        fn += len(gt_set - pred_set)
        if gt_set == pred_set:
            exact_set_match_docs += 1
    precision = tp / (tp + fp) if (tp + fp) else float("nan")
    recall = tp / (tp + fn) if (tp + fn) else float("nan")
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) and precision == precision and recall == recall else float("nan")
    return {
        "rule": rule, "tp": tp, "fp": fp, "fn": fn,
        "precision": precision, "recall": recall, "f1": f1,
        "doc_level_exact_set_match_rate": exact_set_match_docs / len(gt_lists),
    }


# ------------------------------ report -----------------------------------


def score(predictions: dict[str, dict], ground_truth: dict[str, dict], label: str) -> dict:
    doc_ids = sorted(ground_truth.keys())
    # A missing/failed prediction is scored as the least-informative guess
    # ("not_stated"/False/empty lists) rather than dropped -- dropping
    # would let extraction failures disappear from the metric instead of
    # counting against it.
    def pred_for(doc_id, field, default):
        p = predictions.get(doc_id)
        if p is None:
            return default
        return p[field]

    results = {"label": label, "n_docs": len(doc_ids)}

    for field, classes in [("capacity_posture", CAPACITY_CLASSES), ("pricing_posture", PRICING_CLASSES)]:
        y_true = [ground_truth[d][field] for d in doc_ids]
        y_pred = [pred_for(d, field, "not_stated") for d in doc_ids]
        # Guard against a class appearing in predictions but not in our
        # fixed class list (schema violation) -- map to itself so it's
        # visible as a confusion-matrix miss rather than crashing.
        for c in set(y_pred):
            if c not in classes:
                classes = classes + [c]
        results[field] = {
            **per_class_prf(y_true, y_pred, classes),
            "confusion_matrix": confusion_matrix(y_true, y_pred, classes),
            "not_stated_base_rate": sum(1 for t in y_true if t == "not_stated") / len(y_true),
        }

    y_true_bool = [ground_truth[d][BOOL_FIELD] for d in doc_ids]
    y_pred_bool = [pred_for(d, BOOL_FIELD, False) for d in doc_ids]
    results[BOOL_FIELD] = bool_prf(y_true_bool, y_pred_bool)

    for field in LIST_FIELDS:
        gt_lists = [ground_truth[d][field] for d in doc_ids]
        pred_lists = [pred_for(d, field, []) for d in doc_ids]
        results[field] = {
            "exact": list_field_prf(gt_lists, pred_lists, "exact"),
            "normalized": list_field_prf(gt_lists, pred_lists, "normalized"),
            "gt_items_total": sum(len(x) for x in gt_lists),
            "gt_docs_with_any_item": sum(1 for x in gt_lists if x),
        }

    return results


def print_report(results: dict) -> None:
    print(f"\n{'='*90}\nEVAL REPORT: {results['label']}  (n={results['n_docs']} documents)\n{'='*90}")

    for field in POSTURE_FIELDS:
        r = results[field]
        print(f"\n--- {field} ---")
        print(f"not_stated base rate (ground truth): {r['not_stated_base_rate']*100:.1f}%")
        print(f"Overall accuracy: {r['accuracy']*100:.1f}%  |  Macro P: {r['macro_precision']*100:.1f}%  "
              f"Macro R: {r['macro_recall']*100:.1f}%  Macro F1: {r['macro_f1']*100:.1f}%")
        print(f"{'class':<22}{'support':>8}{'precision':>12}{'recall':>10}{'f1':>10}")
        for c, v in r["per_class"].items():
            p = f"{v['precision']*100:.1f}%" if v['precision'] == v['precision'] else "n/a"
            rec = f"{v['recall']*100:.1f}%" if v['recall'] == v['recall'] else "n/a"
            f1 = f"{v['f1']*100:.1f}%" if v['f1'] == v['f1'] else "n/a"
            print(f"{c:<22}{v['support']:>8}{p:>12}{rec:>10}{f1:>10}")
        classes = list(r["per_class"].keys())
        print(f"\nConfusion matrix (rows=true, cols=predicted):")
        header = "true\\pred".ljust(22) + "".join(c[:10].ljust(12) for c in classes)
        print(header)
        for t in classes:
            row = r["confusion_matrix"][t]
            print(t.ljust(22) + "".join(str(row[p]).ljust(12) for p in classes))

    r = results[BOOL_FIELD]
    print(f"\n--- {BOOL_FIELD} ---")
    print(f"Positive (True) base rate (ground truth): {r['positive_base_rate']*100:.1f}%")
    print(f"TP={r['tp']} FP={r['fp']} FN={r['fn']} TN={r['tn']}")
    print(f"Precision: {r['precision']*100:.1f}%  Recall: {r['recall']*100:.1f}%  "
          f"F1: {r['f1']*100:.1f}%  Accuracy: {r['accuracy']*100:.1f}%")

    for field in LIST_FIELDS:
        r = results[field]
        print(f"\n--- {field} (ground truth: {r['gt_items_total']} total items across "
              f"{r['gt_docs_with_any_item']} documents with >=1 item) ---")
        for rule in ["exact", "normalized"]:
            rr = r[rule]
            print(f"  [{rule}] TP={rr['tp']} FP={rr['fp']} FN={rr['fn']}  "
                  f"Precision: {rr['precision']*100:.1f}%  Recall: {rr['recall']*100:.1f}%  "
                  f"F1: {rr['f1']*100:.1f}%  Doc-level exact-set-match rate: {rr['doc_level_exact_set_match_rate']*100:.1f}%")


if __name__ == "__main__":
    gt = load_ground_truth()
    doc_ids = set(gt.keys())
    preds = load_predictions(Path("data/cache/sec_edgar/full_run_results.json"), doc_ids)
    results = score(preds, gt, "zero-shot (production prompt)")
    print_report(results)
    with open("data/cache/sec_edgar/eval_zero_shot_results.json", "w") as f:
        json.dump(results, f, indent=2, default=str)
