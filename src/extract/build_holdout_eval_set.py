"""Module 5 held-out eval set (Round 18): 30 documents sampled from the
158 filings NOT in the original 100-document eval, same stratification
method as the original. The original 100 surfaced the specification gap
between the extraction prompt and the labeling rubric (PROGRESS.md
Round 17) -- the port in schema.py was informed by comparing the two
documents, not by looking at which of these specific documents failed,
but validating the fix on the same 100 documents would still be
circular. This set exists so the fix can be validated on documents the
process has not seen before.

No `source_url` column, unlike the original to_label.csv -- Round 18
also found evidence that the original eval's ground truth may in at
least one case reflect content outside what the model received,
plausibly via the "open full filing" link the labeling app used to
render. That link is removed from eval/label_app.py; this file removes
the column that made it possible in the first place, so the held-out
set is blind by construction, not just by app behavior.

Same human gate as the original: no label is populated here.
"""
from __future__ import annotations

import csv
import random
from collections import defaultdict
from pathlib import Path

from src.extract.build_eval_set import LABEL_COLUMNS, RAW_FILING_DIR, load_corpus_index
from src.ingest.sec_edgar_client import download_filing_document, filing_document_url
from src.ingest.sec_section_extractor import extract_sections

EVAL_DIR = Path("eval")
HOLDOUT_N = 30
RANDOM_SEED = 20260817  # same seed as the original -- stratified_order is deterministic,
                         # so re-running it here reproduces the exact same first-100 selection;
                         # excluding those doc_ids leaves exactly the 158-document remainder.

HOLDOUT_REFERENCE_COLUMNS = [
    "doc_id", "iata", "carrier_title", "form", "filingDate", "reportDate",
    "accessionNumber", "competition_text", "mdna_text",
]  # deliberately no source_url -- see module docstring


def original_eval_doc_ids() -> set[str]:
    with open(EVAL_DIR / "to_label.csv") as f:
        return {row["doc_id"] for row in csv.DictReader(f)}


def carrier_first_stratified_order(corpus: list[dict], seed: int) -> list[dict]:
    """Two-level round-robin: outer loop cycles CARRIERS (so all 7 get a
    pick before any gets a second), inner loop cycles that carrier's own
    years. Deliberately different from build_eval_set.stratified_order's
    flat (carrier, year) round-robin over alphabetically-sorted keys --
    that flat version was fine for the original 100-document draw
    (enough picks to get through 1.5 passes over ~65 strata reasonably
    evenly) but breaks badly at n=30: the first attempt at this held-out
    set, reusing the flat version, produced zero AAL/B6/F9 documents
    (their strata had already been exhausted for second picks within the
    original 100, in alphabetical order, so continuing the same sequence
    just picked up mid-exhaustion); re-stratifying the flat way on the
    remaining pool alone still zeroed out NK/SY/WN for the same
    structural reason. Carrier-first fixes it because it guarantees
    every carrier gets floor(n/7) or ceil(n/7) picks before the pool
    even starts distinguishing by year.
    """
    rng = random.Random(seed)
    by_carrier: dict[str, dict[str, list[dict]]] = defaultdict(lambda: defaultdict(list))
    for r in corpus:
        by_carrier[r["iata"]][r["filingDate"][:4]].append(r)

    carriers = sorted(by_carrier.keys())
    rng.shuffle(carriers)  # randomize carrier visiting order, not alphabetical
    year_queues = {}
    for c in carriers:
        years = sorted(by_carrier[c].keys())
        rng.shuffle(years)
        for y in years:
            rng.shuffle(by_carrier[c][y])
        year_queues[c] = years

    order = []
    year_idx = {c: 0 for c in carriers}
    remaining = {c: sum(len(v) for v in by_carrier[c].values()) for c in carriers}
    while any(remaining[c] > 0 for c in carriers):
        for c in carriers:
            if remaining[c] == 0:
                continue
            years = year_queues[c]
            # find the next year (cycling) for this carrier that still has documents
            for _ in range(len(years)):
                y = years[year_idx[c] % len(years)]
                year_idx[c] += 1
                if by_carrier[c][y]:
                    order.append(by_carrier[c][y].pop())
                    remaining[c] -= 1
                    break
    return order


def build_holdout_csv() -> None:
    corpus = load_corpus_index()
    original_ids = original_eval_doc_ids()
    remaining_corpus = [r for r in corpus if f"{r['iata']}_{r['accessionNumber']}" not in original_ids]
    print(f"Full corpus: {len(corpus)}  |  Original eval: {len(original_ids)}  |  "
          f"Remaining pool: {len(remaining_corpus)}")

    candidate_order = carrier_first_stratified_order(remaining_corpus, RANDOM_SEED)
    print(f"Held-out candidate pool (carrier-first stratified order on the remaining pool): {len(candidate_order)}")

    RAW_FILING_DIR.mkdir(parents=True, exist_ok=True)
    EVAL_DIR.mkdir(parents=True, exist_ok=True)

    rows = []
    skipped = []
    for r in candidate_order:
        if len(rows) >= HOLDOUT_N:
            break
        doc_id = f"{r['iata']}_{r['accessionNumber']}"
        try:
            url = filing_document_url(r["cik"], r["accessionNumber"], r["primaryDocument"])
            dest = RAW_FILING_DIR / f"{r['cik']}_{r['accessionNumber']}_{r['primaryDocument']}"
            download_filing_document(url, dest)
            with open(dest, encoding="utf-8") as f:
                html = f.read()
            sections = extract_sections(html, r["form"])
        except Exception as exc:  # noqa: BLE001
            print(f"SKIPPING {doc_id} ({r.get('primaryDocument')}): {exc!r}")
            skipped.append(doc_id)
            continue
        row = {
            "doc_id": doc_id,
            "iata": r["iata"],
            "carrier_title": r["carrier_title"],
            "form": r["form"],
            "filingDate": r["filingDate"],
            "reportDate": r["reportDate"],
            "accessionNumber": r["accessionNumber"],
            "competition_text": sections.competition_text,
            "mdna_text": sections.mdna_text,
        }
        for col in LABEL_COLUMNS:
            row[col] = ""
        rows.append(row)

    out_path = EVAL_DIR / "holdout_to_label.csv"
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=HOLDOUT_REFERENCE_COLUMNS + LABEL_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    by_carrier = defaultdict(int)
    by_year = defaultdict(int)
    for row in rows:
        by_carrier[row["iata"]] += 1
        by_year[row["filingDate"][:4]] += 1
    print("\nHeld-out sample by carrier:", dict(sorted(by_carrier.items())))
    print("Held-out sample by year:", dict(sorted(by_year.items())))
    if skipped:
        print(f"Skipped and backfilled from the stratified pool: {skipped}")

    print(f"\nWrote {len(rows)} rows to {out_path}")
    print(f"Reference columns (no source_url): {HOLDOUT_REFERENCE_COLUMNS}")


if __name__ == "__main__":
    build_holdout_csv()
