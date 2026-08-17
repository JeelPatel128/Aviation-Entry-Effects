"""Module 5 eval set: sample 100 documents stratified across carriers
and years, write eval/to_label.csv with the source text and EMPTY label
columns matching the CompetitiveStatement schema.

Human gate (build plan, Module 5): this script does not populate any
label. Ground truth comes only from the user hand-labeling the returned
CSV -- not a second model call, not a simulated "probable" label. An
eval set the model wrote is not an eval set.
"""
from __future__ import annotations

import csv
import random
from collections import defaultdict
from pathlib import Path

from src.common.config import DATA_CACHE_DIR
from src.ingest.sec_edgar_client import download_filing_document, filing_document_url
from src.ingest.sec_section_extractor import extract_sections

RAW_FILING_DIR = Path("data/raw/sec_edgar")
EVAL_DIR = Path("eval")
EVAL_N = 100
RANDOM_SEED = 20260817  # fixed for reproducibility, per build plan

LABEL_COLUMNS = [
    "carrier", "fiscal_period", "capacity_posture", "pricing_posture",
    "named_competitors", "named_markets", "seasonality_language",
    "verbatim_span", "confidence",
]
REFERENCE_COLUMNS = [
    "doc_id", "iata", "carrier_title", "form", "filingDate", "reportDate",
    "accessionNumber", "source_url", "competition_text", "mdna_text",
]


def load_corpus_index() -> list[dict]:
    import json
    with open(DATA_CACHE_DIR / "sec_edgar" / "corpus_index.json") as f:
        idx = json.load(f)
    return [r for r in idx if r["form"] in ("10-K", "10-Q")]


def stratified_order(corpus: list[dict], seed: int) -> list[dict]:
    """Returns the FULL corpus in stratified round-robin order (every
    (carrier, year) stratum gets a pick before any gets a second, and so
    on), not just the first n -- so build_eval_csv can walk forward past
    any documents that fail to process (same bs4 quirk that hit the
    full-corpus run, see PROGRESS.md Round 13) and still land on exactly
    EVAL_N successes, drawn from the same stratified order rather than an
    ad hoc replacement rule.
    """
    rng = random.Random(seed)
    strata = defaultdict(list)
    for r in corpus:
        year = r["filingDate"][:4]
        strata[(r["iata"], year)].append(r)

    for group in strata.values():
        rng.shuffle(group)

    keys = sorted(strata.keys())
    order = []
    idx = 0
    while any(strata[k] for k in keys):
        k = keys[idx % len(keys)]
        if strata[k]:
            order.append(strata[k].pop())
        idx += 1
    return order


def build_eval_csv() -> None:
    corpus = load_corpus_index()
    candidate_order = stratified_order(corpus, RANDOM_SEED)
    print(f"Stratified candidate pool: {len(candidate_order)} documents (from {len(corpus)} total)")

    RAW_FILING_DIR.mkdir(parents=True, exist_ok=True)
    EVAL_DIR.mkdir(parents=True, exist_ok=True)

    rows = []
    skipped = []
    for r in candidate_order:
        if len(rows) >= EVAL_N:
            break
        doc_id = f"{r['iata']}_{r['accessionNumber']}"
        try:
            url = filing_document_url(r["cik"], r["accessionNumber"], r["primaryDocument"])
            dest = RAW_FILING_DIR / f"{r['cik']}_{r['accessionNumber']}_{r['primaryDocument']}"
            download_filing_document(url, dest)
            with open(dest, encoding="utf-8") as f:
                html = f.read()
            sections = extract_sections(html, r["form"])
        except Exception as exc:  # noqa: BLE001 -- same per-document isolation as prepare_requests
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
            "source_url": url,
            "competition_text": sections.competition_text,
            "mdna_text": sections.mdna_text,
        }
        for col in LABEL_COLUMNS:
            row[col] = ""
        rows.append(row)

    out_path = EVAL_DIR / "to_label.csv"
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=REFERENCE_COLUMNS + LABEL_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    by_carrier = defaultdict(int)
    by_year = defaultdict(int)
    for row in rows:
        by_carrier[row["iata"]] += 1
        by_year[row["filingDate"][:4]] += 1
    print("\nFinal sample by carrier:", dict(sorted(by_carrier.items())))
    print("Final sample by year:", dict(sorted(by_year.items())))
    if skipped:
        print(f"Skipped and backfilled from the stratified pool: {skipped}")

    print(f"\nWrote {len(rows)} rows to {out_path}")
    print(f"Reference columns: {REFERENCE_COLUMNS}")
    print(f"Empty label columns (fill by hand, matching CompetitiveStatement schema): {LABEL_COLUMNS}")


if __name__ == "__main__":
    build_eval_csv()
