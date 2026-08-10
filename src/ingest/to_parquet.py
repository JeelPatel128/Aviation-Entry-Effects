"""Converts a cached BTS zip into a pruned Parquet file.

Column contract enforcement happens here, immediately after the CSV header
is parsed and before a single row of data is processed (see
src/common/schemas.py for why this exists). The zip itself is left
untouched in data/raw/<dataset>/ as the durable cache; Parquet output goes
to a parallel data/raw/<dataset>_parquet/ directory so we never re-request
from BTS even if the Parquet conversion logic changes later.
"""
from __future__ import annotations

import csv
import hashlib
import io
import logging
import time
import zipfile
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import psutil
import pyarrow.parquet as pq

from src.common.atomic import atomic_rename, fsync_file
from src.common.schemas import FLOAT_COLUMNS, INTEGER_COLUMNS, REQUIRED_COLUMNS, validate_columns

log = logging.getLogger(__name__)

# Measured peak RSS for the download+conversion pipeline on a mid-sized
# 2015 quarter was 2.24 GB (PROGRESS.md, 2026-08-06) -- against RAM that
# was actually free on the dev machine at measurement time (3.61 GB), that
# was 62%, over the 25%-of-available guideline. This is the guard, not the
# fix: it waits for headroom instead of proceeding into a conversion that's
# likely to run the machine out of memory. The real fix (streaming
# pyarrow.csv instead of pandas.read_csv) is a separate, larger change,
# deliberately not made mid-pull -- see PROGRESS.md.
MEASURED_PEAK_BYTES = 2_244_231_168
MEMORY_HEADROOM_MULTIPLIER = 1.5
MEMORY_WAIT_SECONDS = 30
MEMORY_WAIT_MAX_ATTEMPTS = 10


def _wait_for_memory_headroom(context: str) -> None:
    """Block until free memory is comfortably above the measured peak, or
    give up after MEMORY_WAIT_MAX_ATTEMPTS and proceed anyway -- logged
    loudly either way, never silently. An unbounded wait risks hanging the
    whole pipeline if memory pressure never clears (another process
    leaking, or the box is just genuinely short); a silent proceed risks
    an OOM kill mid-conversion. Bounded retry is the compromise.
    """
    required = MEASURED_PEAK_BYTES * MEMORY_HEADROOM_MULTIPLIER
    for attempt in range(1, MEMORY_WAIT_MAX_ATTEMPTS + 1):
        available = psutil.virtual_memory().available
        if available >= required:
            if attempt > 1:
                log.info(
                    "Memory guard (%s): headroom OK after %d wait(s) -- %.2f GB free >= %.2f GB required.",
                    context, attempt - 1, available / 1e9, required / 1e9,
                )
            return
        log.warning(
            "Memory guard (%s): only %.2f GB free, want >= %.2f GB (%.1fx the measured %.2f GB peak). "
            "Waiting %ds (attempt %d/%d)...",
            context, available / 1e9, required / 1e9, MEMORY_HEADROOM_MULTIPLIER,
            MEASURED_PEAK_BYTES / 1e9, MEMORY_WAIT_SECONDS, attempt, MEMORY_WAIT_MAX_ATTEMPTS,
        )
        time.sleep(MEMORY_WAIT_SECONDS)
    log.warning(
        "Memory guard (%s): gave up waiting after %d attempts (%ds) -- proceeding anyway. "
        "This is the bounded-wait escape hatch, not silent: if this line appears, memory was "
        "still tight when conversion started.",
        context, MEMORY_WAIT_MAX_ATTEMPTS, MEMORY_WAIT_MAX_ATTEMPTS * MEMORY_WAIT_SECONDS,
    )


def _logical_type(arrow_type) -> str:
    """Collapses a dictionary-encoded type down to its value type, dropping
    the index width (int8 vs int16 vs ...).

    PyArrow picks the dictionary index width per-file based on how many
    distinct values that specific file's category column happens to
    contain -- e.g. AIRCRAFT_TYPE gets int8 indices in a month with few
    distinct aircraft types and int16 in a month with more. That's a
    harmless, data-dependent artifact (confirmed: DuckDB reads across a
    glob mixing both without error, and dbt build passes on it) and not
    the failure mode this check exists for -- a genuinely missing or
    extra column, which is what the T-100 incident actually was. Hashing
    the raw physical type would flag this harmless variation as a
    mismatch on essentially every T-100 file; collapsing to the logical
    value type keeps the check aimed at what actually matters.
    """
    if hasattr(arrow_type, "value_type"):  # pyarrow.DictionaryType
        return f"dictionary<{arrow_type.value_type}>"
    return str(arrow_type)


def schema_fingerprint(parquet_path: Path) -> str:
    """Hash of the ordered (column name, logical dtype) pairs actually on
    disk.

    Deliberately reads back the just-written (or cache-hit) file rather
    than fingerprinting the in-memory DataFrame that produced it -- the
    T-100 incident (PROGRESS.md, 2026-08-07) was exactly a mismatch
    between what the in-process code believed the schema was and what an
    *older sibling file already on disk* actually contained. A
    fingerprint computed from memory would have reproduced that same
    blind spot; one computed from the file catches it.
    """
    schema = pq.ParquetFile(parquet_path).schema_arrow
    parts = [f"{field.name}:{_logical_type(field.type)}" for field in schema]
    return hashlib.sha256("|".join(parts).encode()).hexdigest()[:16]


@dataclass
class ParquetResult:
    path: Path
    row_count: int
    bytes_written: int
    cached: bool
    schema_fingerprint: str


def convert_to_parquet(dataset: str, zip_path: Path, parquet_dir: Path) -> ParquetResult:
    parquet_path = parquet_dir / (zip_path.stem + ".parquet")
    if parquet_path.exists() and parquet_path.stat().st_size > 0:
        # Same lesson as bts_client._is_valid_cached_zip: don't trust a
        # cache hit without checking it actually opens. Regenerate instead
        # of crashing (and re-crashing on every future run) on a corrupt file.
        try:
            pf = pq.ParquetFile(parquet_path)
            row_count = pf.metadata.num_rows
            return ParquetResult(
                parquet_path, row_count, parquet_path.stat().st_size, cached=True,
                schema_fingerprint=schema_fingerprint(parquet_path),
            )
        except Exception:  # noqa: BLE001
            pass  # fall through and regenerate from the (separately cached) zip

    with zipfile.ZipFile(zip_path) as zf:
        members = [n for n in zf.namelist() if n.lower() != "documentation.csv"]
        if not members:
            raise ValueError(f"{zip_path}: no data member found (only Documentation.csv?)")
        member = members[0]
        with zf.open(member) as f:
            # Read header first (via csv.reader, not a naive .split(","),
            # since BTS quotes every header field) and validate before
            # touching row data.
            header_line = f.readline().decode("utf-8", errors="replace")
            header = [h.strip() for h in next(csv.reader(io.StringIO(header_line)))]
            validate_columns(dataset, header)

        # Re-open for a full read now that the contract is confirmed.
        # This is the memory-heavy step (pandas.read_csv with dtype=str
        # before casting) -- check headroom immediately before it, not
        # earlier, since the wait itself doesn't consume the memory we're
        # waiting for.
        _wait_for_memory_headroom(f"{dataset}:{zip_path.name}")
        with zf.open(member) as f:
            keep_cols = REQUIRED_COLUMNS[dataset]
            df = pd.read_csv(f, usecols=keep_cols, dtype=str, keep_default_na=False)

    int_cols = INTEGER_COLUMNS.get(dataset, [])
    float_cols = FLOAT_COLUMNS.get(dataset, [])
    for col in int_cols:
        df[col] = pd.to_numeric(df[col].replace("", pd.NA), errors="coerce").astype("Int64")
    for col in float_cols:
        df[col] = pd.to_numeric(df[col].replace("", pd.NA), errors="coerce").astype("float32")
    categorical_cols = [c for c in df.columns if c not in int_cols and c not in float_cols]
    for col in categorical_cols:
        df[col] = df[col].astype("category")

    parquet_dir.mkdir(parents=True, exist_ok=True)
    tmp_path = parquet_path.with_name(parquet_path.name + ".tmp")
    df.to_parquet(tmp_path, index=False, compression="snappy")
    fsync_file(tmp_path)  # durable before the rename that makes it visible
    atomic_rename(tmp_path, parquet_path)

    return ParquetResult(
        parquet_path, len(df), parquet_path.stat().st_size, cached=False,
        schema_fingerprint=schema_fingerprint(parquet_path),
    )
