"""Regression test for a gap found while proving the resume path
(PROGRESS.md, 2026-08-06): the original cache-hit check only verified
`exists() and size > 0`, so a corrupt/truncated file sitting at the final
destination path (from any source, not just this project's own writer) was
silently trusted and reused forever instead of being re-fetched.
"""
from __future__ import annotations

import zipfile

from src.ingest.bts_client import _is_valid_cached_zip


def _make_real_zip(path):
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("data.csv", "a,b\n1,2\n")


def test_valid_zip_is_accepted(tmp_path):
    path = tmp_path / "good.zip"
    _make_real_zip(path)
    assert _is_valid_cached_zip(path) is True


def test_garbage_file_is_rejected_not_silently_trusted(tmp_path):
    path = tmp_path / "corrupt.zip"
    path.write_bytes(b"not a real zip, just garbage bytes")
    assert _is_valid_cached_zip(path) is False


def test_missing_file_is_rejected(tmp_path):
    path = tmp_path / "does_not_exist.zip"
    assert _is_valid_cached_zip(path) is False


def test_empty_file_is_rejected(tmp_path):
    path = tmp_path / "empty.zip"
    path.write_bytes(b"")
    assert _is_valid_cached_zip(path) is False
