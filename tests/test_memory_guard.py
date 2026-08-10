"""Tests for the parquet-conversion memory guard (PROGRESS.md, 2026-08-06):
2.24 GB peak measured against 3.61 GB free at the time was 62%, over the
25%-of-available guideline. This guard waits for headroom instead of
proceeding into a conversion likely to run the machine out of memory.
"""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

from src.ingest.to_parquet import (
    MEASURED_PEAK_BYTES,
    MEMORY_HEADROOM_MULTIPLIER,
    MEMORY_WAIT_MAX_ATTEMPTS,
    _wait_for_memory_headroom,
)


def _mem(available_bytes):
    return SimpleNamespace(available=available_bytes)


def test_proceeds_immediately_when_headroom_is_sufficient():
    plenty = int(MEASURED_PEAK_BYTES * MEMORY_HEADROOM_MULTIPLIER * 2)
    with patch("src.ingest.to_parquet.psutil.virtual_memory", return_value=_mem(plenty)) as vm, \
         patch("src.ingest.to_parquet.time.sleep") as sleep:
        _wait_for_memory_headroom("test")
    vm.assert_called_once()
    sleep.assert_not_called()


def test_waits_then_proceeds_once_memory_frees_up():
    tight = int(MEASURED_PEAK_BYTES * MEMORY_HEADROOM_MULTIPLIER * 0.5)
    plenty = int(MEASURED_PEAK_BYTES * MEMORY_HEADROOM_MULTIPLIER * 2)
    # Low on first check, fine on the second.
    with patch("src.ingest.to_parquet.psutil.virtual_memory", side_effect=[_mem(tight), _mem(plenty)]), \
         patch("src.ingest.to_parquet.time.sleep") as sleep:
        _wait_for_memory_headroom("test")
    assert sleep.call_count == 1  # exactly one wait event logged/slept


def test_gives_up_after_max_attempts_and_proceeds_anyway():
    always_tight = int(MEASURED_PEAK_BYTES * MEMORY_HEADROOM_MULTIPLIER * 0.5)
    with patch("src.ingest.to_parquet.psutil.virtual_memory", return_value=_mem(always_tight)), \
         patch("src.ingest.to_parquet.time.sleep") as sleep:
        _wait_for_memory_headroom("test")  # must not raise or hang
    assert sleep.call_count == MEMORY_WAIT_MAX_ATTEMPTS
