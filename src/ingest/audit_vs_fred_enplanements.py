"""Cross-check T-100 Segment passenger totals against FRED's ENPLANE series.

Resolves the Module 1 acceptance criterion "row counts within 5% of BTS
published record counts" (build plan, Module 1). No such reference was
ever located -- confirmed again this round via direct checks of BTS's own
likely pages (the O&D Survey page, TranStats DatabaseInfo, TranStats
ReleaseInfo): none publish per-period record counts for DB1B, T-100, or
OTP. That literal criterion is waived; see PROGRESS.md and the build plan
amendment log for the full reasoning.

What replaces it, for T-100 only: BTS itself publishes monthly domestic +
international scheduled-passenger enplanement totals (its own "U.S.
Airline Traffic Data" newsroom releases), built from T-100 in the first
place. Those press releases aren't machine-fetchable (bts.gov/newsroom
403s automated fetches), but the same series is mirrored, keylessly and
fetchable, on FRED as ENPLANE ("Enplanements for U.S. Air Carrier
Domestic and International, Scheduled Passenger Flights", source: BTS,
monthly, thousands, NSA) -- the same mechanism this project already uses
for the CPI seed.

This is a passenger-total check, not a row-count check, and ENPLANE is
domestic+international while our T-100 ingestion is domestic-only, so it
is not a literal 5%-of-published-counts test. Empirically (see
PROGRESS.md), T-100 domestic CLASS='F' passengers / ENPLANE for the same
month sits in a tight, stable band (0.860-0.902) across 28 spot-checked
months spanning 2019, 2022, and 2024 -- pre-COVID, COVID-recovery, and
current. FLAG_LOW/FLAG_HIGH below are that empirical band with a margin,
not a theoretically derived tolerance -- there is no BTS documentation
stating what the "right" domestic share of ENPLANE should be, only what
was observed to hold in this project's own landed data.

DB1B and OTP have no equivalent external reference: DB1B is a 10% sample
of itineraries (not comparable to a monthly enplanement count without a
much larger, unvalidated set of assumptions about sampling and O&D-vs-
segment methodology), and OTP has no passenger field at all (flight-level
delay/cancellation data). Both continue to rely on the row-count
anomaly check (audit_row_counts.py) alone -- unchanged by this script.
"""
from __future__ import annotations

import csv
import io
from dataclasses import dataclass

import duckdb
import requests

from src.common.config import DATA_RAW_DIR, USER_AGENT

FRED_ENPLANE_CSV_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=ENPLANE"
T100_SCHEDULED_PASSENGER_CLASS = "F"

# Empirical band (see module docstring): observed 0.860-0.902 across 28
# months in 2019/2022/2024. Padded outward as a flag threshold, not a tight
# pass/fail -- a miss here means "look at this month," not "the file is bad."
FLAG_LOW = 0.80
FLAG_HIGH = 0.93


@dataclass
class MonthComparison:
    year: int
    month: int
    t100_domestic_pax: int
    fred_enplane_total: float
    ratio: float
    flagged: bool


def fetch_fred_enplane() -> dict[tuple[int, int], float]:
    resp = requests.get(FRED_ENPLANE_CSV_URL, headers={"User-Agent": USER_AGENT}, timeout=30)
    resp.raise_for_status()
    out: dict[tuple[int, int], float] = {}
    for row in csv.reader(io.StringIO(resp.text)):
        if not row or row[0] == "observation_date":
            continue
        date, value = row
        if value in (".", ""):
            continue  # FRED's own missing-value marker
        year, month, _ = date.split("-")
        out[(int(year), int(month))] = float(value) * 1000  # series is in thousands
    return out


def load_t100_monthly_domestic_pax() -> dict[tuple[int, int], int]:
    parquet_glob = str(DATA_RAW_DIR / "t100_segment_parquet" / "*.parquet")
    con = duckdb.connect()
    rows = con.execute(
        f"""
        select YEAR, MONTH, sum(PASSENGERS) as pax
        from read_parquet('{parquet_glob}')
        where CLASS = '{T100_SCHEDULED_PASSENGER_CLASS}'
        group by YEAR, MONTH
        order by YEAR, MONTH
        """
    ).fetchall()
    return {(int(y), int(m)): int(p) for y, m, p in rows}


def compare() -> list[MonthComparison]:
    fred = fetch_fred_enplane()
    t100 = load_t100_monthly_domestic_pax()
    results = []
    for (year, month), pax in sorted(t100.items()):
        fred_val = fred.get((year, month))
        if fred_val is None:
            continue  # FRED hasn't published this month yet, or a genuine gap
        ratio = pax / fred_val
        flagged = not (FLAG_LOW <= ratio <= FLAG_HIGH)
        results.append(MonthComparison(year, month, pax, fred_val, ratio, flagged))
    return results


def main() -> None:
    results = compare()
    print(f"T-100 domestic (CLASS='F') vs FRED ENPLANE (domestic+international): {len(results)} months compared")
    print(f"Flag band: ratio outside [{FLAG_LOW}, {FLAG_HIGH}] (empirical 2019/2022/2024 range: 0.860-0.902)")
    flagged = [r for r in results if r.flagged]
    if not flagged:
        print("No months flagged.")
    for r in flagged:
        print(f"  FLAGGED {r.year}-{r.month:02d}: T-100={r.t100_domestic_pax:,} FRED={r.fred_enplane_total:,.0f} ratio={r.ratio:.3f}")
    print(f"\nTotal flagged: {len(flagged)} / {len(results)}")


if __name__ == "__main__":
    main()
