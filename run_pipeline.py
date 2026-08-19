"""Reproduces this project end to end, from a fresh clone, in one
command: `python run_pipeline.py`.

What this DOES run:
1. Ingestion (src/ingest/download_all.py) -- cache-first, only fetches
   what isn't already in data/raw/ and data/cache/.
2. dbt build (staging -> intermediate -> marts -> snapshots) against
   the local DuckDB target.
3. Module 4's core estimation (src/analysis/build_panel.py +
   estimate_sustained_effect.py) -- reproduces the headline sustained-
   group event-study coefficients and the joint pre-trend test.

What this does NOT run, and why:
- Module 4's full robustness battery (Rambachan-Roth via R/rpy2,
  Sun-Abraham, placebo tests, leave-one-carrier-out, threshold and
  market-size sensitivity grids). These were exploratory diagnostic
  scripts across many rounds of work, not preserved as a single
  packaged pipeline -- their results and full reasoning are in
  PROGRESS.md, but re-running all of them is not one command. See
  README's Reproducibility section.
- Module 5's LLM extraction (src/extract/*). This calls a paid API
  (Claude Haiku 4.5 via the Batch API) -- re-running it would re-spend
  real money and is never triggered automatically. The extraction
  results, eval labels, and eval scoring are already committed
  (eval/*.csv, and data/cache/sec_edgar/*_results.json is
  regenerable by re-running src/extract/full_run.py manually, not by
  this script). See README for the manual commands if you want to
  re-run Module 5 yourself, and its cost.
- `dbt docs generate` (data lineage) -- run manually if you want the
  interactive lineage graph; not needed for the numbers to reproduce.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
VENV_PYTHON = REPO_ROOT / ".venv" / "bin" / "python3"
PYTHON = str(VENV_PYTHON) if VENV_PYTHON.exists() else sys.executable
DBT_BIN = str(REPO_ROOT / ".venv" / "bin" / "dbt")


def run(cmd: list[str], cwd: Path = REPO_ROOT, env: dict | None = None) -> None:
    print(f"\n{'='*80}\n$ {' '.join(cmd)}   (cwd={cwd})\n{'='*80}")
    result = subprocess.run(cmd, cwd=cwd, env=env)
    if result.returncode != 0:
        raise SystemExit(f"Command failed (exit {result.returncode}): {' '.join(cmd)}")


def main() -> None:
    import os

    print("Step 1/3: Ingestion (cache-first -- skips anything already downloaded)")
    run([PYTHON, "-m", "src.ingest.download_all", "--dataset", "all", "--start", "2015-1", "--end", "latest"])

    print("\nStep 2/3: dbt build")
    dbt_env = {**os.environ, "DBT_PROFILES_DIR": "."}
    run([DBT_BIN, "deps"], cwd=REPO_ROOT / "dbt", env=dbt_env)
    run([DBT_BIN, "build", "--target", "duckdb_dev"], cwd=REPO_ROOT / "dbt", env=dbt_env)

    print("\nStep 3/3: Module 4 core estimation")
    env = {**os.environ, "PYTHONPATH": str(REPO_ROOT)}
    run([PYTHON, "-m", "src.analysis.build_panel"], env=env)
    run([PYTHON, "-m", "src.analysis.estimate_sustained_effect"], env=env)

    print("\n" + "=" * 80)
    print("Pipeline complete. See README.md for what this did and did not reproduce,")
    print("and PROGRESS.md for the full robustness battery's results and reasoning.")
    print("=" * 80)


if __name__ == "__main__":
    main()
