from __future__ import annotations

import csv

from src.ingest import audit_row_counts as arc

FIELDS = ["run_ts", "dataset", "year", "period", "status", "zip_bytes", "zip_cached",
          "parquet_bytes", "parquet_rows", "parquet_cached", "path", "error"]


def _write_audit(path, rows):
    with path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(FIELDS)
        for dataset, year, period, count in rows:
            w.writerow(["t", dataset, year, period, "ok", "1", "False", "1", count, "False", "p", ""])


def test_flags_a_low_outlier(tmp_path, monkeypatch):
    audit_path = tmp_path / "audit.csv"
    rows = [("db1b_market", 2015, q, 1000) for q in range(1, 5)]
    rows += [("db1b_market", 2016, 1, 200)]  # anomalously low
    rows += [("db1b_market", 2016, q, 1000) for q in range(2, 5)]
    _write_audit(audit_path, rows)
    monkeypatch.setattr(arc, "AUDIT_PATH", audit_path)

    series, anomalies = arc.find_anomalies("db1b_market")
    assert len(series) == 8
    assert len(anomalies) == 1
    assert (anomalies[0].year, anomalies[0].period) == (2016, 1)
    assert anomalies[0].direction == "low"


def test_flags_a_high_outlier(tmp_path, monkeypatch):
    audit_path = tmp_path / "audit.csv"
    # Enough clean periods on both sides that the outlier at month 4 falls
    # out of every other period's 2-before/2-after window.
    rows = [("otp", 2015, m, 500) for m in range(1, 4)]
    rows += [("otp", 2015, 4, 5000)]  # anomalously high
    rows += [("otp", 2015, m, 500) for m in range(5, 9)]
    _write_audit(audit_path, rows)
    monkeypatch.setattr(arc, "AUDIT_PATH", audit_path)

    _, anomalies = arc.find_anomalies("otp")
    assert len(anomalies) == 1
    assert anomalies[0].period == 4
    assert anomalies[0].direction == "high"


def test_outlier_can_cascade_into_a_false_flag_on_its_neighbor(tmp_path, monkeypatch):
    """Not a bug: a documented property of any small-window local-median
    check. With only 6 periods, month 4's outlier (5000) is itself one of
    month 6's only two available neighbours, dragging that neighbourhood's
    median up enough that month 6's perfectly normal 500 reads as "low"
    relative to it. This is exactly why the report lists neighbour_median
    next to every flagged period — so a human can see this happened instead
    of trusting the flag blindly."""
    audit_path = tmp_path / "audit.csv"
    rows = [("otp", 2015, m, 500) for m in range(1, 4)]
    rows += [("otp", 2015, 4, 5000)]
    rows += [("otp", 2015, m, 500) for m in range(5, 7)]
    _write_audit(audit_path, rows)
    monkeypatch.setattr(arc, "AUDIT_PATH", audit_path)

    _, anomalies = arc.find_anomalies("otp")
    flagged_periods = {a.period: a.direction for a in anomalies}
    assert flagged_periods == {4: "high", 6: "low"}


def test_stable_series_flags_nothing(tmp_path, monkeypatch):
    audit_path = tmp_path / "audit.csv"
    rows = [("t100_segment", 2015, m, 1000 + (m % 3) * 10) for m in range(1, 13)]
    _write_audit(audit_path, rows)
    monkeypatch.setattr(arc, "AUDIT_PATH", audit_path)

    _, anomalies = arc.find_anomalies("t100_segment")
    assert anomalies == []


def test_edges_with_fewer_than_two_neighbors_are_not_judged(tmp_path, monkeypatch):
    audit_path = tmp_path / "audit.csv"
    # Only 2 periods total: neither has 2 neighbours, so neither can be judged.
    rows = [("db1b_coupon", 2015, 1, 10), ("db1b_coupon", 2015, 2, 10000)]
    _write_audit(audit_path, rows)
    monkeypatch.setattr(arc, "AUDIT_PATH", audit_path)

    _, anomalies = arc.find_anomalies("db1b_coupon")
    assert anomalies == []


def test_empty_audit_returns_empty(tmp_path, monkeypatch):
    audit_path = tmp_path / "audit.csv"
    monkeypatch.setattr(arc, "AUDIT_PATH", audit_path)
    series, anomalies = arc.find_anomalies("db1b_market")
    assert series == []
    assert anomalies == []
