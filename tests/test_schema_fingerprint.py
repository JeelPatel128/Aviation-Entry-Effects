from __future__ import annotations

import csv

import pandas as pd
import pyarrow.parquet as pq

from src.ingest import audit_schema_fingerprint as asf
from src.ingest import to_parquet

FIELDS = ["run_ts", "dataset", "year", "period", "status", "zip_bytes", "zip_cached",
          "parquet_bytes", "parquet_rows", "parquet_cached", "path", "schema_fingerprint", "error"]


def _write_audit(path, rows):
    with path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(FIELDS)
        for dataset, year, period, fp in rows:
            w.writerow(["t", dataset, year, period, "ok", "1", "False", "1", "1", "False", "p", fp, ""])


def test_flags_a_schema_outlier(tmp_path, monkeypatch):
    audit_path = tmp_path / "audit.csv"
    rows = [("t100_segment", 2015, m, "aaaa") for m in range(1, 13)]
    rows += [("t100_segment", 2016, 1, "bbbb")]  # the stale-schema file
    rows += [("t100_segment", 2016, m, "aaaa") for m in range(2, 13)]
    _write_audit(audit_path, rows)
    monkeypatch.setattr(asf, "AUDIT_PATH", audit_path)

    mismatch = asf.check("t100_segment")
    assert mismatch is not None
    assert mismatch.majority_fingerprint == "aaaa"
    assert mismatch.outlier_periods == [(2016, 1, "bbbb")]


def test_uniform_schema_flags_nothing(tmp_path, monkeypatch):
    audit_path = tmp_path / "audit.csv"
    rows = [("db1b_market", 2015, q, "same") for q in range(1, 5)]
    _write_audit(audit_path, rows)
    monkeypatch.setattr(asf, "AUDIT_PATH", audit_path)

    assert asf.check("db1b_market") is None


def test_rows_without_a_recorded_fingerprint_are_skipped_not_flagged(tmp_path, monkeypatch):
    """Audit rows written before this check existed have an empty
    schema_fingerprint field. They shouldn't count as a mismatch against
    themselves or against real fingerprints -- just excluded until the
    period is re-touched (matching how audit_row_counts.py already treats
    missing/partial data: skip, don't guess)."""
    audit_path = tmp_path / "audit.csv"
    rows = [("otp", 2015, m, "real") for m in range(1, 4)]
    rows += [("otp", 2015, 4, "")]  # pre-fingerprint-era row
    _write_audit(audit_path, rows)
    monkeypatch.setattr(asf, "AUDIT_PATH", audit_path)

    fingerprints = asf.load_fingerprints("otp")
    assert len(fingerprints) == 3
    assert asf.check("otp") is None


def test_empty_audit_returns_none(tmp_path, monkeypatch):
    audit_path = tmp_path / "audit.csv"
    monkeypatch.setattr(asf, "AUDIT_PATH", audit_path)
    assert asf.check("db1b_market") is None


def test_single_period_returns_none(tmp_path, monkeypatch):
    """Nothing to compare a lone period against."""
    audit_path = tmp_path / "audit.csv"
    _write_audit(audit_path, [("db1b_coupon", 2015, 1, "only")])
    monkeypatch.setattr(asf, "AUDIT_PATH", audit_path)
    assert asf.check("db1b_coupon") is None


def test_fingerprint_reflects_the_file_on_disk_not_the_dataframe_that_wrote_it(tmp_path):
    """The regression this check exists for: two files sharing a dataset
    but differing in actual on-disk schema must get different
    fingerprints, computed by re-reading the file -- not by trusting
    whatever the writing process's in-memory schema happened to be."""
    df_old = pd.DataFrame({"A": pd.array([1, 2], dtype="Int64"), "B": pd.Categorical(["x", "y"])})
    df_new = pd.DataFrame({
        "A": pd.array([1, 2], dtype="Int64"),
        "B": pd.Categorical(["x", "y"]),
        "C": pd.Categorical(["z", "z"]),  # the "column added mid-session" case
    })
    path_old = tmp_path / "old.parquet"
    path_new = tmp_path / "new.parquet"
    df_old.to_parquet(path_old)
    df_new.to_parquet(path_new)

    fp_old = to_parquet.schema_fingerprint(path_old)
    fp_new = to_parquet.schema_fingerprint(path_new)
    assert fp_old != fp_new

    # And re-fingerprinting the same file twice is stable.
    assert to_parquet.schema_fingerprint(path_old) == fp_old


def test_fingerprint_ignores_dictionary_index_width(tmp_path):
    """Real false-positive found running this check against the actual
    landed T-100 data: PyArrow picks int8 vs int16 dictionary indices for
    a category column per-file based on that file's own cardinality (e.g.
    AIRCRAFT_TYPE has few distinct values in some months, more in others).
    Confirmed harmless (DuckDB reads across a glob mixing both without
    error, dbt build passes) -- the fingerprint must not flag it, or every
    T-100 file pair with different index widths reads as a schema
    mismatch when nothing is actually wrong."""
    few_categories = pd.Categorical(["A", "B", "A"])  # small cardinality -> int8 indices
    many_categories = pd.Categorical([f"TYPE_{i}" for i in range(300)])  # >255 -> int16 indices

    df_small = pd.DataFrame({"AIRCRAFT_TYPE": few_categories})
    df_large = pd.DataFrame({"AIRCRAFT_TYPE": many_categories})
    path_small = tmp_path / "small.parquet"
    path_large = tmp_path / "large.parquet"
    df_small.to_parquet(path_small)
    df_large.to_parquet(path_large)

    schema_small = pq.ParquetFile(path_small).schema_arrow
    schema_large = pq.ParquetFile(path_large).schema_arrow
    assert schema_small.field(0).type.index_type != schema_large.field(0).type.index_type, (
        "test setup assumption failed: expected different physical index widths"
    )

    assert to_parquet.schema_fingerprint(path_small) == to_parquet.schema_fingerprint(path_large)
