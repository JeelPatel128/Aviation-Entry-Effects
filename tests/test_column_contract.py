"""Column-contract regression test.

Directly targets the bug logged in PROGRESS.md: a field-selection regex
silently dropped PASSENGERS/SEATS from a T-100 request and nothing caught
it. This test proves that a header missing a required column is now a hard
failure, not a silent gap.
"""
from __future__ import annotations

import pytest

from src.common.schemas import REQUIRED_COLUMNS, ColumnContractError, validate_columns


@pytest.mark.parametrize("dataset", list(REQUIRED_COLUMNS.keys()))
def test_full_header_passes(dataset):
    validate_columns(dataset, REQUIRED_COLUMNS[dataset])  # should not raise


def test_t100_missing_passengers_and_seats_is_rejected():
    """Reproduces the exact real-world bug: a truncated fixture missing
    PASSENGERS and SEATS must fail loudly, not silently pass through."""
    truncated_header = [c for c in REQUIRED_COLUMNS["t100_segment"] if c not in ("PASSENGERS", "SEATS")]
    with pytest.raises(ColumnContractError) as exc_info:
        validate_columns("t100_segment", truncated_header)
    assert "PASSENGERS" in str(exc_info.value)
    assert "SEATS" in str(exc_info.value)


def test_db1b_market_missing_fare_column_is_rejected():
    truncated_header = [c for c in REQUIRED_COLUMNS["db1b_market"] if c != "MktFare"]
    with pytest.raises(ColumnContractError):
        validate_columns("db1b_market", truncated_header)


def test_unknown_dataset_is_rejected():
    with pytest.raises(ColumnContractError):
        validate_columns("not_a_real_dataset", ["Origin", "Dest"])
