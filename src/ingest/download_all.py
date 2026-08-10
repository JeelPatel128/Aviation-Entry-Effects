"""Orchestrates BTS downloads for the full study window and logs an audit trail.

Usage:
    python -m src.ingest.download_all --dataset db1b_market --start 2015-1 --end 2015-1
    python -m src.ingest.download_all --dataset all --start 2015-1 --end latest

`--end latest` probes BTS for the newest quarter/month actually published
instead of assuming a fixed end date, since DB1B/T-100/OTP release on
different lags.

Deliberately NOT optimized for speed. BTS TranStats is a public government
service with no documented rate-limit policy; REQUEST_DELAY_SECONDS below is
a fixed pause between periods on top of whatever the download itself takes,
so we're not hammering an undocumented ASP.NET endpoint (T-100) or a plain
file server (DB1B/OTP) back-to-back for hours unattended.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import logging
import shutil
import sys
import time
from pathlib import Path

import requests

from src.common import lockfile
from src.common.atomic import atomic_write_text_rows
from src.common.config import (
    BTS_PREZIP_BASE,
    DATA_CACHE_DIR,
    DATA_RAW_DIR,
    START_QUARTER,
    START_YEAR,
    USER_AGENT,
)
from src.ingest.bts_client import (
    T100NotYetPublished,
    download_db1b,
    download_otp,
    download_t100_segment,
    probe_t100_available,
)
from src.ingest.to_parquet import convert_to_parquet

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

AUDIT_PATH = DATA_CACHE_DIR / "ingestion_audit.csv"
LOCK_PATH = DATA_CACHE_DIR / "download.lock"
AUDIT_FIELDS = [
    "run_ts", "dataset", "year", "period", "status",
    "zip_bytes", "zip_cached", "parquet_bytes", "parquet_rows", "parquet_cached",
    "path", "schema_fingerprint", "error",
]

REQUEST_DELAY_SECONDS = 3

# Measured on the 2015 Q1 / Jan 2015 smoke test (2026-08-05), after pruning
# to the column contract and typing IDs as Int64 / categoricals as category.
# Used only to print an upfront disk estimate before a multi-hour pull, with
# a safety margin since later years generally have higher volume than 2015.
MEASURED_BYTES_PER_PERIOD = {
    "db1b_market": {"zip": 82_902_185, "parquet": 64_100_000},
    "db1b_coupon": {"zip": 183_229_326, "parquet": 94_500_000},
    "otp": {"zip": 23_061_477, "parquet": 4_000_000},
    "t100_segment": {"zip": 1_070_513, "parquet": 400_000},
}
SIZE_SAFETY_MARGIN = 1.3  # later years run higher volume than 2015


_DATASET_IDX, _YEAR_IDX, _PERIOD_IDX = AUDIT_FIELDS.index("dataset"), AUDIT_FIELDS.index("year"), AUDIT_FIELDS.index("period")


def append_audit(row: dict) -> None:
    """Read the full audit CSV, upsert one row keyed on (dataset, year,
    period), and rewrite it atomically (tmp file + fsync + rename — see
    src.common.atomic).

    Upsert, not append: every call to run_db1b/run_otp/run_t100 walks the
    *entire* requested date range, including periods a previous (possibly
    interrupted) run already completed. Resuming would otherwise re-log a
    fresh row for every already-cached period on every restart — found
    while proving the resume path (PROGRESS.md, 2026-08-06). Keying on the
    period and replacing any prior row for it keeps the audit log at one
    row per period, latest status wins, no matter how many times the run is
    interrupted and restarted. The file is small (one row per period, a few
    hundred total for the whole study window), so a full rewrite per call is
    cheap and also removes the schema-mismatch bug logged the same day,
    where AUDIT_FIELDS changed but old rows on disk didn't.
    """
    existing_rows: list[list[str]] = []
    if AUDIT_PATH.exists():
        with AUDIT_PATH.open() as f:
            reader = csv.reader(f)
            existing_header = next(reader, None)
            if existing_header is not None and existing_header != AUDIT_FIELDS:
                raise RuntimeError(
                    f"{AUDIT_PATH} has a stale schema ({existing_header}) that no longer "
                    f"matches AUDIT_FIELDS ({AUDIT_FIELDS}). Move or delete the old audit "
                    "file to start a fresh one with the current schema."
                )
            existing_rows = list(reader)

    new_row = [str(row.get(field, "")) for field in AUDIT_FIELDS]
    key = (new_row[_DATASET_IDX], new_row[_YEAR_IDX], new_row[_PERIOD_IDX])
    existing_rows = [r for r in existing_rows if (r[_DATASET_IDX], r[_YEAR_IDX], r[_PERIOD_IDX]) != key]
    atomic_write_text_rows(AUDIT_PATH, AUDIT_FIELDS, existing_rows + [new_row])


def quarters_in_range(start_year: int, start_q: int, end_year: int, end_q: int):
    y, q = start_year, start_q
    while (y, q) <= (end_year, end_q):
        yield y, q
        q += 1
        if q > 4:
            q = 1
            y += 1


def months_in_range(start_year: int, start_m: int, end_year: int, end_m: int):
    y, m = start_year, start_m
    while (y, m) <= (end_year, end_m):
        yield y, m
        m += 1
        if m > 12:
            m = 1
            y += 1


def probe_latest_db1b_quarter() -> tuple[int, int]:
    """Walk forward from START until a quarter 404s, return the last that existed."""
    y, q = START_YEAR, START_QUARTER
    latest = (y, q)
    today = dt.date.today()
    while (y, q) <= (today.year, (today.month - 1) // 3 + 1):
        url = f"{BTS_PREZIP_BASE}/Origin_and_Destination_Survey_DB1BMarket_{y}_{q}.zip"
        r = requests.head(url, headers={"User-Agent": USER_AGENT}, timeout=30)
        if r.status_code == 200:
            latest = (y, q)
        q += 1
        if q > 4:
            q = 1
            y += 1
    return latest


def probe_latest_otp_month() -> tuple[int, int]:
    y, m = START_YEAR, 1
    latest = (y, m)
    today = dt.date.today()
    while (y, m) <= (today.year, today.month):
        url = (
            f"{BTS_PREZIP_BASE}/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_{y}_{m}.zip"
        )
        r = requests.head(url, headers={"User-Agent": USER_AGENT}, timeout=30)
        if r.status_code == 200:
            latest = (y, m)
        m += 1
        if m > 12:
            m = 1
            y += 1
    return latest


def probe_latest_t100_month() -> tuple[int, int]:
    """Probes T-100's own on-demand query directly instead of reusing OTP's
    latest month as a proxy.

    That proxy (`download_all.py` used to comment "T100 lag tracks OTP
    closely") was wrong by exactly one month in practice: BTS's own T-100
    page said "No data available for May 2026" when OTP's latest was
    already May 2026 -- April was T-100's real latest (PROGRESS.md,
    2026-08-07). Walks backward from the current month instead of forward
    from START_YEAR like probe_latest_otp_month: T-100's actual publication
    lag is a handful of months, so backward-from-today finds the answer in
    a few requests instead of ~140 forward probes against a heavier
    GET+POST endpoint (vs. OTP's plain HEAD).
    """
    today = dt.date.today()
    y, m = today.year, today.month
    for _ in range(24):  # 24 months back is far more slack than any observed T-100 lag
        if probe_t100_available(y, m):
            return y, m
        m -= 1
        if m < 1:
            m = 12
            y -= 1
    raise RuntimeError("T-100 probe found no available month in the last 24 months -- something is wrong")


def estimate_and_check_disk(n_db1b_quarters: int, n_monthly_periods: int) -> None:
    """Print an upfront storage estimate and abort if headroom is under 2x."""
    zip_total = 0
    parquet_total = 0
    for ds in ("db1b_market", "db1b_coupon"):
        zip_total += MEASURED_BYTES_PER_PERIOD[ds]["zip"] * n_db1b_quarters
        parquet_total += MEASURED_BYTES_PER_PERIOD[ds]["parquet"] * n_db1b_quarters
    for ds in ("otp", "t100_segment"):
        zip_total += MEASURED_BYTES_PER_PERIOD[ds]["zip"] * n_monthly_periods
        parquet_total += MEASURED_BYTES_PER_PERIOD[ds]["parquet"] * n_monthly_periods

    est_total = (zip_total + parquet_total) * SIZE_SAFETY_MARGIN
    free = shutil.disk_usage(DATA_RAW_DIR.parent if DATA_RAW_DIR.exists() else Path.home()).free

    log.info(
        "Disk estimate: zips ~%.2f GB + parquet ~%.2f GB, x%.1f safety margin = ~%.2f GB total. "
        "Free space: %.2f GB.",
        zip_total / 1e9, parquet_total / 1e9, SIZE_SAFETY_MARGIN, est_total / 1e9, free / 1e9,
    )
    print(
        f"[disk-check] estimated footprint ~{est_total / 1e9:.2f} GB "
        f"(zips ~{zip_total/1e9:.2f} GB + parquet ~{parquet_total/1e9:.2f} GB, "
        f"x{SIZE_SAFETY_MARGIN} margin) | free space {free / 1e9:.2f} GB",
        flush=True,
    )
    if free < est_total * 2:
        raise RuntimeError(
            f"Disk headroom insufficient: free={free/1e9:.2f} GB, need >= {est_total*2/1e9:.2f} GB "
            f"(2x the ~{est_total/1e9:.2f} GB estimate). Aborting before starting the pull."
        )


def _process_one(dataset: str, download_fn, y: int, p: int) -> dict:
    row = {
        "run_ts": dt.datetime.now().isoformat(), "dataset": dataset, "year": y, "period": p,
        "status": "", "zip_bytes": "", "zip_cached": "", "parquet_bytes": "",
        "parquet_rows": "", "parquet_cached": "", "path": "", "schema_fingerprint": "", "error": "",
    }
    try:
        zip_res = download_fn(y, p, DATA_RAW_DIR)
        parquet_dir = DATA_RAW_DIR / f"{dataset}_parquet"
        pq_res = convert_to_parquet(dataset, zip_res.path, parquet_dir)
        row.update({
            "status": "ok",
            "zip_bytes": zip_res.bytes_written, "zip_cached": zip_res.cached,
            "parquet_bytes": pq_res.bytes_written, "parquet_rows": pq_res.row_count,
            "parquet_cached": pq_res.cached, "path": str(pq_res.path),
            "schema_fingerprint": pq_res.schema_fingerprint,
        })
        log.info(
            "%s %d-%02d: zip=%s (cached=%s) parquet_rows=%d (cached=%s)",
            dataset, y, p, zip_res.path.name, zip_res.cached, pq_res.row_count, pq_res.cached,
        )
    except T100NotYetPublished as e:
        # Expected outcome, not a failure: BTS itself says so. Distinct
        # status so this doesn't read as alarming next to a real "error"
        # in the audit log or the run summary.
        row["status"] = "not_published"
        row["error"] = str(e)
        log.info("%s %d-%02d: not yet published (%s)", dataset, y, p, e)
    except Exception as e:  # noqa: BLE001 - log and continue, never abort the whole run
        row["status"] = "error"
        row["error"] = str(e)
        log.error("%s %d-%02d FAILED: %s", dataset, y, p, e)
    append_audit(row)
    time.sleep(REQUEST_DELAY_SECONDS)
    return row


def run_db1b(kind: str, start: tuple[int, int], end: tuple[int, int]) -> list[dict]:
    dataset = f"db1b_{kind.lower()}"
    fn = lambda y, q, dest: download_db1b(kind, y, q, dest)  # noqa: E731
    return [_process_one(dataset, fn, y, q) for y, q in quarters_in_range(start[0], start[1], end[0], end[1])]


def run_otp(start: tuple[int, int], end: tuple[int, int]) -> list[dict]:
    return [_process_one("otp", download_otp, y, m) for y, m in months_in_range(start[0], start[1], end[0], end[1])]


def run_t100(start: tuple[int, int], end: tuple[int, int]) -> list[dict]:
    return [_process_one("t100_segment", download_t100_segment, y, m) for y, m in months_in_range(start[0], start[1], end[0], end[1])]


def parse_period(s: str) -> tuple[int, int]:
    y, p = s.split("-")
    return int(y), int(p)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", choices=["db1b_market", "db1b_coupon", "otp", "t100_segment", "all"], required=True)
    ap.add_argument("--start", default=f"{START_YEAR}-{START_QUARTER}", help="YYYY-Q or YYYY-M depending on dataset")
    ap.add_argument("--end", default="latest", help="YYYY-Q / YYYY-M, or 'latest' to probe BTS")
    ap.add_argument("--skip-disk-check", action="store_true")
    args = ap.parse_args()

    try:
        lockfile.acquire(LOCK_PATH)
    except lockfile.LockHeldError as e:
        log.error(str(e))
        sys.exit(1)

    try:
        start_y, start_p = parse_period(args.start)

        db1b_end = probe_latest_db1b_quarter() if args.end == "latest" else parse_period(args.end)
        otp_end = probe_latest_otp_month() if args.end == "latest" else parse_period(args.end)
        # T-100 probed directly, not via OTP as a proxy: that proxy was
        # wrong by one month in practice (PROGRESS.md, 2026-08-07 --
        # "No data available for May 2026" when OTP's latest was already
        # May). Only matters for --dataset t100_segment/all; other
        # datasets don't touch it.
        t100_end = (
            probe_latest_t100_month()
            if args.end == "latest" and args.dataset in ("t100_segment", "all")
            else otp_end if args.end == "latest"
            else parse_period(args.end)
        )
        log.info("DB1B latest available quarter: %s", db1b_end)
        log.info("OTP latest available month: %s", otp_end)
        log.info("T-100 latest available month: %s", t100_end)

        n_db1b_quarters = len(list(quarters_in_range(start_y, start_p, *db1b_end)))
        n_otp_monthly = len(list(months_in_range(start_y, start_p, *otp_end)))
        n_t100_monthly = len(list(months_in_range(start_y, start_p, *t100_end)))

        if args.dataset == "all" and not args.skip_disk_check:
            # Disk estimate only needs a monthly period count, and OTP/T-100
            # run for almost the same range in practice -- use whichever is
            # longer so the pre-flight estimate is never optimistic.
            estimate_and_check_disk(n_db1b_quarters, max(n_otp_monthly, n_t100_monthly))

        all_results: list[dict] = []

        if args.dataset in ("db1b_market", "all"):
            all_results += run_db1b("Market", (start_y, start_p), db1b_end)
        if args.dataset in ("db1b_coupon", "all"):
            all_results += run_db1b("Coupon", (start_y, start_p), db1b_end)
        if args.dataset in ("otp", "all"):
            all_results += run_otp((start_y, start_p), otp_end)
        if args.dataset in ("t100_segment", "all"):
            all_results += run_t100((start_y, start_p), t100_end)

        n_ok = sum(1 for r in all_results if r["status"] == "ok")
        not_published = [r for r in all_results if r["status"] == "not_published"]
        failures = [r for r in all_results if r["status"] == "error"]
        log.info(
            "=== Run summary: %d ok, %d not yet published, %d failed (of %d total) ===",
            n_ok, len(not_published), len(failures), len(all_results),
        )
        if failures:
            log.info("Failed periods:")
            for r in failures:
                log.info("  %s %s-%s: %s", r["dataset"], r["year"], r["period"], r["error"])
    finally:
        lockfile.release(LOCK_PATH)


if __name__ == "__main__":
    sys.exit(main())
