"""Row-count anomaly check across the ingestion audit log.

Module 1's original exit criteria only catch a quarter/month that fails to
download at all. They do not catch a period that downloads cleanly but has
an anomalously low (or high) row count relative to its neighbors — the more
common BTS reporting problem in practice, and one that never shows up as a
download failure. This is a surface-only check: it flags, it does not fix,
and it does not guess why a period is anomalous.

Usage:
    python -m src.ingest.audit_row_counts
    python -m src.ingest.audit_row_counts --dataset db1b_market
"""
from __future__ import annotations

import argparse
import csv
import statistics
from dataclasses import dataclass
from pathlib import Path

from src.common.config import DATA_CACHE_DIR

AUDIT_PATH = DATA_CACHE_DIR / "ingestion_audit.csv"

LOW_THRESHOLD = 0.60
HIGH_THRESHOLD = 1.60
N_NEIGHBORS_EACH_SIDE = 2  # "4 nearest neighbours" = 2 preceding + 2 following


@dataclass
class Anomaly:
    dataset: str
    year: int
    period: int
    row_count: int
    neighbor_median: float
    ratio: float
    direction: str  # "low" or "high"


def _period_sort_key(row: dict) -> tuple[int, int]:
    return (int(row["year"]), int(row["period"]))


def load_series(dataset: str) -> list[tuple[int, int, int]]:
    """Returns [(year, period, row_count), ...] sorted chronologically, for
    successfully-landed periods of one dataset only."""
    if not AUDIT_PATH.exists():
        return []
    with AUDIT_PATH.open() as f:
        rows = [r for r in csv.DictReader(f) if r["dataset"] == dataset and r["status"] == "ok" and r["parquet_rows"]]
    rows.sort(key=_period_sort_key)
    return [(int(r["year"]), int(r["period"]), int(r["parquet_rows"])) for r in rows]


def find_anomalies(dataset: str) -> tuple[list[tuple[int, int, int]], list[Anomaly]]:
    series = load_series(dataset)
    anomalies: list[Anomaly] = []
    for i, (year, period, count) in enumerate(series):
        lo = max(0, i - N_NEIGHBORS_EACH_SIDE)
        hi = min(len(series), i + N_NEIGHBORS_EACH_SIDE + 1)
        neighbor_counts = [series[j][2] for j in range(lo, hi) if j != i]
        if len(neighbor_counts) < 2:
            continue  # not enough context at the edges of the series to judge
        med = statistics.median(neighbor_counts)
        if med == 0:
            continue
        ratio = count / med
        if ratio < LOW_THRESHOLD:
            anomalies.append(Anomaly(dataset, year, period, count, med, ratio, "low"))
        elif ratio > HIGH_THRESHOLD:
            anomalies.append(Anomaly(dataset, year, period, count, med, ratio, "high"))
    return series, anomalies


def report(dataset: str) -> list[Anomaly]:
    series, anomalies = find_anomalies(dataset)
    print(f"\n=== {dataset}: {len(series)} periods with row counts on file ===")
    if not series:
        print("  (no successfully-landed periods yet)")
        return []
    if not anomalies:
        print(f"  no anomalies (all periods within [{LOW_THRESHOLD:.0%}, {HIGH_THRESHOLD:.0%}] of their 4 nearest neighbours' median)")
        return []
    print(f"  {len(anomalies)} FLAGGED period(s):")
    for a in anomalies:
        print(
            f"    {a.year} P{a.period}: {a.row_count:,} rows vs neighbor median {a.neighbor_median:,.0f} "
            f"({a.ratio:.0%}, {a.direction})"
        )
    return anomalies


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", choices=["db1b_market", "db1b_coupon", "otp", "t100_segment", "all"], default="all")
    args = ap.parse_args()
    datasets = ["db1b_market", "db1b_coupon", "otp", "t100_segment"] if args.dataset == "all" else [args.dataset]
    all_anomalies: list[Anomaly] = []
    for ds in datasets:
        all_anomalies += report(ds)
    print(f"\n=== TOTAL FLAGGED: {len(all_anomalies)} ===")


if __name__ == "__main__":
    main()
