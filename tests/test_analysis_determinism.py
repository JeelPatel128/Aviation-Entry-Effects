"""Regression test for the unordered-DuckDB-fetch bug class (PROGRESS.md
Rounds 21-22): two separate scripts (`build_panel.py`,
`leave_one_carrier_out.py`) silently produced different output across
runs because a duplicate-key `.to_dict()` collapse depended on
DuckDB's un-ordered fetch order. Both were caught reactively, by
noticing output had changed between runs, not by inspection. This test
makes that failure mode fail loudly and automatically instead.

Requires the dbt warehouse to exist (`dbt/aviation_dev.duckdb`) --
skipped, not failed, if it doesn't, since building it is a multi-minute
`dbt build`, not something every environment running the fast unit
suite has done. Marked `slow` (~80s: two full C&S fits) and excluded
from the default `pytest -q` run (see pytest.ini) so this project's
established fast-feedback loop doesn't regress -- run explicitly after
`dbt build`:
    pytest tests/test_analysis_determinism.py -v -m slow
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

DB_PATH = Path(__file__).resolve().parents[1] / "dbt" / "aviation_dev.duckdb"

pytestmark = [
    pytest.mark.slow,
    pytest.mark.skipif(not DB_PATH.exists(), reason="dbt warehouse not built (run `dbt build` first)"),
]


def test_build_panel_is_deterministic():
    from src.analysis.build_panel import build_panel

    panel_a = build_panel().sort_values(list(build_panel().columns)).reset_index(drop=True)
    panel_b = build_panel().sort_values(list(panel_a.columns)).reset_index(drop=True)
    pd.testing.assert_frame_equal(panel_a, panel_b)


def test_sustained_event_study_is_deterministic():
    from src.analysis.build_panel import build_panel
    from src.analysis.event_study import fit_event_study

    panel = build_panel()
    window_a, diag_a = fit_event_study(panel, "sustained")
    window_b, diag_b = fit_event_study(panel, "sustained")

    pd.testing.assert_frame_equal(
        window_a.reset_index(drop=True), window_b.reset_index(drop=True)
    )
    assert diag_a["joint_pretrend_W"] == diag_b["joint_pretrend_W"]
    assert diag_a["joint_pretrend_p"] == diag_b["joint_pretrend_p"]


def test_leave_one_carrier_out_is_deterministic():
    from src.analysis.build_panel import build_panel
    from src.analysis.leave_one_carrier_out import leave_one_out

    panel = build_panel()
    result_a = leave_one_out(panel, "sustained", DB_PATH)
    result_b = leave_one_out(panel, "sustained", DB_PATH)

    assert result_a.keys() == result_b.keys()
    for key in result_a:
        assert result_a[key] == result_b[key], f"mismatch for {key}"
