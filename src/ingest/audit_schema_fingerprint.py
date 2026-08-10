"""Cross-file schema fingerprint check across the ingestion audit log.

Every landed file for a dataset should share the exact same on-disk
Parquet schema (column names, order, and dtypes). The T-100 incident
(PROGRESS.md, 2026-08-07) happened because that wasn't true and nothing
checked it: a long-running download process kept an old REQUIRED_COLUMNS
in memory after schemas.py was edited mid-session, so 135 of 136 T-100
files were written with a stale schema and only 1 had the current one --
caught by luck, when a later dbt build happened to glob all of them
together and hit a read_parquet schema-mismatch error. This check makes
that class of bug detectable directly from the audit log, on demand,
without needing a downstream dbt build to stumble into it.

Usage:
    python -m src.ingest.audit_schema_fingerprint
    python -m src.ingest.audit_schema_fingerprint --dataset t100_segment
"""
from __future__ import annotations

import argparse
import csv
from collections import Counter
from dataclasses import dataclass

from src.common.config import DATA_CACHE_DIR

AUDIT_PATH = DATA_CACHE_DIR / "ingestion_audit.csv"


@dataclass
class FingerprintMismatch:
    dataset: str
    majority_fingerprint: str
    majority_count: int
    outlier_periods: list[tuple[int, int, str]]  # (year, period, fingerprint)


def load_fingerprints(dataset: str) -> list[tuple[int, int, str]]:
    """Returns [(year, period, schema_fingerprint), ...] for successfully
    landed periods of one dataset that have a recorded fingerprint (older
    audit rows predating this check will have an empty string here --
    skipped, not treated as a mismatch)."""
    if not AUDIT_PATH.exists():
        return []
    with AUDIT_PATH.open() as f:
        rows = [
            r for r in csv.DictReader(f)
            if r["dataset"] == dataset and r["status"] == "ok" and r.get("schema_fingerprint")
        ]
    return [(int(r["year"]), int(r["period"]), r["schema_fingerprint"]) for r in rows]


def check(dataset: str) -> FingerprintMismatch | None:
    fingerprints = load_fingerprints(dataset)
    if len(fingerprints) < 2:
        return None
    counts = Counter(fp for _, _, fp in fingerprints)
    majority_fp, majority_count = counts.most_common(1)[0]
    outliers = [(y, p, fp) for y, p, fp in fingerprints if fp != majority_fp]
    if not outliers:
        return None
    return FingerprintMismatch(dataset, majority_fp, majority_count, sorted(outliers))


def report(dataset: str) -> FingerprintMismatch | None:
    fingerprints = load_fingerprints(dataset)
    print(f"\n=== {dataset}: {len(fingerprints)} periods with a recorded schema fingerprint ===")
    if not fingerprints:
        print("  (no periods with a fingerprint on file -- run the downloader to backfill, or none landed yet)")
        return None
    mismatch = check(dataset)
    if mismatch is None:
        distinct = len(set(fp for _, _, fp in fingerprints))
        print(f"  OK: all {len(fingerprints)} periods share one schema fingerprint (distinct count: {distinct})")
        return None
    print(
        f"  MISMATCH: {mismatch.majority_count}/{len(fingerprints)} periods share fingerprint "
        f"{mismatch.majority_fingerprint}; {len(mismatch.outlier_periods)} period(s) differ:"
    )
    for y, p, fp in mismatch.outlier_periods:
        print(f"    {y} P{p}: fingerprint {fp} (does not match majority)")
    return mismatch


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", choices=["db1b_market", "db1b_coupon", "otp", "t100_segment", "all"], default="all")
    args = ap.parse_args()
    datasets = ["db1b_market", "db1b_coupon", "otp", "t100_segment"] if args.dataset == "all" else [args.dataset]
    mismatches = [m for ds in datasets if (m := report(ds)) is not None]
    total_outliers = sum(len(m.outlier_periods) for m in mismatches)
    print(f"\n=== TOTAL DATASETS WITH MISMATCH: {len(mismatches)}, TOTAL OUTLIER PERIODS: {total_outliers} ===")


if __name__ == "__main__":
    main()
