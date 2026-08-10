"""Regression test for the resume double-counting bug found in PROGRESS.md
(2026-08-06): resuming a run re-walks the whole requested range, including
already-completed periods, and used to log a fresh audit row for each one
on every restart. append_audit now upserts on (dataset, year, period)."""
from __future__ import annotations

import csv

from src.ingest import download_all as da


def _row(dataset, year, period, status):
    return {
        "run_ts": "t", "dataset": dataset, "year": year, "period": period, "status": status,
        "zip_bytes": "1", "zip_cached": "False", "parquet_bytes": "1", "parquet_rows": "1",
        "parquet_cached": "False", "path": "p", "error": "",
    }


def _read_rows(path):
    with path.open() as f:
        reader = csv.DictReader(f)
        return list(reader)


def test_repeated_append_for_same_period_does_not_duplicate(tmp_path, monkeypatch):
    audit_path = tmp_path / "audit.csv"
    monkeypatch.setattr(da, "AUDIT_PATH", audit_path)

    da.append_audit(_row("db1b_market", 2015, 1, "ok"))
    da.append_audit(_row("db1b_market", 2015, 2, "ok"))
    # Simulate a resume: 2015-1 gets processed again (cache hit) and logged again.
    da.append_audit(_row("db1b_market", 2015, 1, "ok"))

    rows = _read_rows(audit_path)
    assert len(rows) == 2, f"expected 2 rows (one per distinct period), got {len(rows)}: {rows}"
    keys = {(r["dataset"], r["year"], r["period"]) for r in rows}
    assert keys == {("db1b_market", "2015", "1"), ("db1b_market", "2015", "2")}


def test_error_then_success_replaces_not_duplicates(tmp_path, monkeypatch):
    audit_path = tmp_path / "audit.csv"
    monkeypatch.setattr(da, "AUDIT_PATH", audit_path)

    da.append_audit(_row("t100_segment", 2021, 4, "error"))
    rows = _read_rows(audit_path)
    assert len(rows) == 1 and rows[0]["status"] == "error"

    # Interrupted period gets re-fetched cleanly on resume and succeeds.
    da.append_audit(_row("t100_segment", 2021, 4, "ok"))
    rows = _read_rows(audit_path)
    assert len(rows) == 1, f"expected the error row replaced, not appended to: {rows}"
    assert rows[0]["status"] == "ok"
