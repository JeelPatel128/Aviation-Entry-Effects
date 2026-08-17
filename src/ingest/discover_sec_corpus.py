"""Module 5 corpus discovery: resolve the 8 target carriers to SEC
CIKs, list their 10-K/10-Q/8-K filings in the 2015-2025 window, and
report counts by carrier and year. Flags thin or zero coverage rather
than padding the corpus or silently dropping a carrier.

Run: python -m src.ingest.discover_sec_corpus
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict

from src.common.config import DATA_CACHE_DIR, MODULE5_CARRIER_SEARCH_NAMES
from src.ingest.sec_edgar_client import (
    fetch_company_tickers,
    get_older_filings_page,
    get_submissions,
    resolve_carrier,
    resolve_carrier_full_search,
)

CACHE_DIR = DATA_CACHE_DIR / "sec_edgar"
FORM_TYPES = {"10-K", "10-Q", "8-K"}
WINDOW_START = "2015-01-01"
WINDOW_END = "2025-12-31"


def main() -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    tickers = fetch_company_tickers(CACHE_DIR)
    print(f"Loaded SEC company_tickers.json: {len(tickers)} registered companies\n")

    resolved = {}
    for iata, name_fragment in MODULE5_CARRIER_SEARCH_NAMES.items():
        m = resolve_carrier(name_fragment, tickers)
        source = "company_tickers.json"
        if m is None:
            # Fall back to SEC's full company search -- covers renamed/
            # delisted filers (e.g. Spirit -> Spirit Aviation Holdings)
            # that the current-tickers file misses.
            m = resolve_carrier_full_search(name_fragment, CACHE_DIR)
            source = "browse-edgar full search"
        resolved[iata] = m
        if m is None:
            print(f"{iata:4s} {name_fragment:28s} -> NO MATCH FOUND in either source "
                  f"(likely not a public SEC filer)")
        else:
            ticker_str = f" ticker={m.ticker}" if m.ticker else ""
            print(f"{iata:4s} {name_fragment:28s} -> {m.title!r}{ticker_str} CIK={m.cik} (via {source})")

    print()
    corpus_index = []  # rows: iata, ticker, cik, accession, form, filingDate, reportDate, primaryDocument
    coverage_summary = {}

    for iata, m in resolved.items():
        if m is None:
            coverage_summary[iata] = {"status": "NOT_FOUND", "counts": {}}
            continue

        subs = get_submissions(m.cik_padded, CACHE_DIR)
        if subs is None:
            coverage_summary[iata] = {"status": "SUBMISSIONS_FETCH_FAILED", "counts": {}}
            continue

        # Merge the "recent" block with any paginated older-filings pages
        # that overlap the 2015-2025 window -- the "recent" block alone
        # truncates at ~1000 filings and silently drops early-window
        # years for every long-tenured filer in this corpus (confirmed:
        # Spirit, JetBlue, Southwest, American all had older filings
        # pushed into filings.files pages).
        blocks = [subs["filings"]["recent"]]
        for page in subs["filings"].get("files", []):
            if page["filingTo"] >= WINDOW_START:  # page overlaps our window at all
                page_data = get_older_filings_page(m.cik_padded, page["name"], CACHE_DIR)
                if page_data is not None:
                    blocks.append(page_data)

        by_year_form = Counter()
        rows_this_carrier = 0
        for block in blocks:
            n = len(block["form"])
            for i in range(n):
                form = block["form"][i]
                filing_date = block["filingDate"][i]
                if form not in FORM_TYPES:
                    continue
                if not (WINDOW_START <= filing_date <= WINDOW_END):
                    continue
                year = filing_date[:4]
                by_year_form[(year, form)] += 1
                rows_this_carrier += 1
                corpus_index.append({
                    "iata": iata,
                    "carrier_title": m.title,
                    "ticker": m.ticker,
                    "cik": m.cik,
                    "accessionNumber": block["accessionNumber"][i],
                    "form": form,
                    "filingDate": filing_date,
                    "reportDate": block["reportDate"][i],
                    "primaryDocument": block["primaryDocument"][i],
                })

        coverage_summary[iata] = {
            "status": "OK",
            "title": m.title,
            "ticker": m.ticker,
            "cik": m.cik,
            "total_in_window": rows_this_carrier,
            "by_year_form": {f"{y}_{f}": c for (y, f), c in sorted(by_year_form.items())},
        }

    print("=" * 100)
    print("COVERAGE SUMMARY, by carrier")
    print("=" * 100)
    for iata, info in coverage_summary.items():
        print(f"\n{iata} ({MODULE5_CARRIER_SEARCH_NAMES[iata]}):")
        if info["status"] != "OK":
            print(f"  STATUS: {info['status']}  <-- FLAG: zero coverage")
            continue
        print(f"  {info['title']} (ticker {info['ticker']}, CIK {info['cik']})")
        print(f"  Total 10-K/10-Q/8-K filings in 2015-2025 window: {info['total_in_window']}")
        years_covered = sorted({k.split("_")[0] for k in info["by_year_form"]})
        missing_years = [str(y) for y in range(2015, 2026) if str(y) not in years_covered]
        if missing_years:
            print(f"  Years with ZERO filings in window: {missing_years}  <-- FLAG: thin/no coverage")
        for k, c in info["by_year_form"].items():
            print(f"    {k}: {c}")

    total_10k_10q = sum(
        c for info in coverage_summary.values() if info["status"] == "OK"
        for k, c in info["by_year_form"].items() if "10-K" in k or "10-Q" in k
    )
    print(f"\n\nTotal 10-K + 10-Q filings across all resolved carriers, 2015-2025: {total_10k_10q}")
    print(f"(build plan target: 200-300 documents -- this counts FILINGS, not extracted")
    print(f" sections; each filing yields ~1 Competition-section extraction unit)")

    out_path = CACHE_DIR / "corpus_index.json"
    with open(out_path, "w") as f:
        json.dump(corpus_index, f, indent=2)
    print(f"\nWrote {len(corpus_index)} filing records to {out_path}")


if __name__ == "__main__":
    main()
