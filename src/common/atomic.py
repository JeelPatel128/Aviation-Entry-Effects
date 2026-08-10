"""Atomic file writes: write to `<final>.tmp`, fsync, then os.rename.

`os.rename` is atomic on POSIX within the same filesystem, so a concurrent
reader always sees either the complete old file or the complete new one,
never a partial write. The fsync before rename matters too: without it, the
rename can land before the data is actually durable, so a crash right after
could leave the new name pointing at zero-length or truncated content.
"""
from __future__ import annotations

import os
from pathlib import Path


def atomic_write_bytes(path: Path, data: bytes) -> Path:
    """Write `data` to `path` atomically. Returns the tmp path used, in case
    the caller wants to validate contents before it's safe to trust the
    rename (see bts_client._write_and_validate_zip)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(path.name + ".tmp")
    with open(tmp_path, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    return tmp_path


def fsync_file(path: Path) -> None:
    """fsync a file that something else (e.g. pandas.to_parquet) already
    wrote, before we rename it into place."""
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def atomic_rename(tmp_path: Path, final_path: Path) -> None:
    os.rename(tmp_path, final_path)  # atomic on POSIX, same filesystem


def atomic_write_text_rows(path: Path, header: list[str], rows: list[list[str]]) -> None:
    """Rewrite a whole CSV atomically: tmp file with every row, fsync,
    rename over the target. Used for the ingestion audit log, which is small
    enough (one row per period) that a full rewrite per append is cheap and
    removes the failure mode where a kill mid-append leaves a half-written
    last line or, worse, a schema mismatch between old and new rows.
    """
    import csv

    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(path.name + ".tmp")
    with open(tmp_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
        f.flush()
        os.fsync(f.fileno())
    os.rename(tmp_path, path)
