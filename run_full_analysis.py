"""Generates every artifact Module 6's results explorer (app/results_
explorer.py) reads from `data/analysis/` and `eval/eval_summary.json`.

Separate from `run_pipeline.py` on purpose: `run_pipeline.py` reproduces
the headline sustained-group finding in well under a minute and is meant
to be run by anyone checking the numbers. This script runs the full
Module 4 robustness suite (Goodman-Bacon, Rambachan-Roth breakdown
values, leave-one-carrier-out, the entry-threshold/market-size grid) --
all committed code now (see PROGRESS.md Round 21, "the standing rule"),
but the Rambachan-Roth step alone takes several minutes (the `honestdid`
package's C-LF method is simulation-based per grid point), so bundling
this into the one-command path would blow past a "reproduce the
headline number quickly" expectation. Run this once before launching
`streamlit run app/results_explorer.py` if `data/analysis/` is empty.

Requires `dbt build` to have already run (see run_pipeline.py).
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
VENV_PYTHON = REPO_ROOT / ".venv" / "bin" / "python3"
PYTHON = str(VENV_PYTHON) if VENV_PYTHON.exists() else sys.executable


def run(module: str) -> None:
    print(f"\n{'='*80}\n$ python -m {module}\n{'='*80}")
    result = subprocess.run([PYTHON, "-m", module], cwd=REPO_ROOT)
    if result.returncode != 0:
        raise SystemExit(f"{module} failed (exit {result.returncode})")


def main() -> None:
    run("src.analysis.build_panel")
    run("src.analysis.event_study")
    run("src.analysis.entrant_presence")
    run("src.analysis.goodman_bacon")
    run("src.analysis.leave_one_carrier_out")
    run("src.analysis.threshold_grid")
    print("\nSkipping src.analysis.honest_did by default -- the C-LF method is "
          "slow (minutes, not seconds) per grid point. Run it manually:")
    print(f"  {PYTHON} -m src.analysis.honest_did")
    print("\nSkipping src.analysis.sun_abraham_r by default -- requires R with the "
          "fixest package installed (see README's Reproducibility section). Run manually:")
    print(f"  {PYTHON} -m src.analysis.sun_abraham_r")
    print("\nSkipping src.extract.eval_summary -- requires the cached extraction "
          "results (data/cache/sec_edgar/*_results.json), not regenerated here. "
          "Run manually if that cache is populated:")
    print(f"  {PYTHON} -m src.extract.eval_summary")
    print("\nDone. Launch the explorer with:")
    print(f"  {PYTHON} -m streamlit run app/results_explorer.py")


if __name__ == "__main__":
    main()
