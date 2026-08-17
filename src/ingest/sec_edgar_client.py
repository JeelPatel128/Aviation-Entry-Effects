"""SEC EDGAR downloaders for Module 5 (LLM extraction corpus).

Same cache-first discipline as src/ingest/bts_client.py: if the
destination file already exists and is non-empty, no network request is
made. SEC requires a descriptive User-Agent naming the requester and a
contact email (not a browser UA string) and asks that automated tools
stay under ~10 requests/second -- both enforced here (SEC_USER_AGENT,
a fixed inter-request delay well under that limit).

Two lookups:
- resolve_carrier(name_fragment) -- searches SEC's public company_tickers.json
  (cached locally) for a company name match, returns (title, ticker, cik) or
  None. Never assumes a ticker from memory (see config.py's
  MODULE5_CARRIER_SEARCH_NAMES docstring for why).
- get_submissions(cik) -- fetches a company's full filing history from the
  submissions API.
"""
from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass
from pathlib import Path

import requests

from src.common.atomic import atomic_rename, atomic_write_bytes
from src.common.config import (
    SEC_COMPANY_TICKERS_URL,
    SEC_EDGAR_ARCHIVES_BASE,
    SEC_EDGAR_DATA_BASE,
    SEC_USER_AGENT,
)

SEC_BROWSE_EDGAR_URL = "https://www.sec.gov/cgi-bin/browse-edgar"

log = logging.getLogger(__name__)

MAX_RETRIES = 3
RETRY_BACKOFF_SECONDS = 5
REQUEST_DELAY_SECONDS = 0.3  # well under SEC's ~10 req/sec fair-access guidance


def _session() -> requests.Session:
    s = requests.Session()
    s.headers.update({"User-Agent": SEC_USER_AGENT, "Accept-Encoding": "gzip, deflate"})
    return s


def _get_json_with_retries(url: str) -> dict | list | None:
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            time.sleep(REQUEST_DELAY_SECONDS)
            r = _session().get(url, timeout=60)
            if r.status_code == 404:
                return None
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            log.warning("GET attempt %d/%d failed for %s: %s", attempt, MAX_RETRIES, url, e)
            time.sleep(RETRY_BACKOFF_SECONDS * attempt)
    raise RuntimeError(f"Failed to fetch {url} after {MAX_RETRIES} attempts")


def fetch_company_tickers(cache_dir: Path) -> list[dict]:
    """Cache-first fetch of SEC's full public company/ticker/CIK list."""
    dest_path = cache_dir / "company_tickers.json"
    if dest_path.exists() and dest_path.stat().st_size > 0:
        with open(dest_path) as f:
            raw = json.load(f)
    else:
        raw = _get_json_with_retries(SEC_COMPANY_TICKERS_URL)
        tmp = atomic_write_bytes(dest_path, json.dumps(raw).encode())
        atomic_rename(tmp, dest_path)

    # raw is a dict of {"0": {"cik_str": ..., "ticker": ..., "title": ...}, "1": {...}, ...}
    return list(raw.values())


@dataclass
class CarrierMatch:
    query: str
    title: str
    ticker: str
    cik: int
    cik_padded: str


def resolve_carrier(name_fragment: str, tickers: list[dict]) -> CarrierMatch | None:
    """Case-insensitive substring match on company title against SEC's
    current-tickers file. Returns the first match -- logs if more than
    one candidate matched, so an ambiguous match is visible rather than
    silently picking the wrong company.

    company_tickers.json only lists companies with a CURRENT exchange
    ticker; it misses filers that were renamed or delisted (e.g. Spirit
    Airlines -> Spirit Aviation Holdings post-2025 bankruptcy
    reorganization). Callers should fall back to
    resolve_carrier_full_search() when this returns None -- confirmed
    necessary for 2 of 8 Module 5 carriers, see corpus discovery output.
    """
    frag = name_fragment.lower()
    matches = [t for t in tickers if frag in t["title"].lower()]
    if not matches:
        return None
    if len(matches) > 1:
        log.warning(
            "Ambiguous match for %r: %d candidates (%s) -- using the first",
            name_fragment, len(matches), [m["title"] for m in matches[:5]],
        )
    m = matches[0]
    cik = int(m["cik_str"])
    return CarrierMatch(
        query=name_fragment, title=m["title"], ticker=m["ticker"],
        cik=cik, cik_padded=f"{cik:010d}",
    )


def resolve_carrier_full_search(name_fragment: str, cache_dir: Path) -> CarrierMatch | None:
    """Fallback resolver: SEC's full company search (browse-edgar),
    which covers every filer that has ever registered regardless of
    current listing/ticker status -- handles renames (Spirit -> Spirit
    Aviation Holdings) and delistings that company_tickers.json misses.
    No ticker symbol available from this endpoint; CarrierMatch.ticker
    is set to the empty string in that case.
    """
    import xml.etree.ElementTree as ET

    cache_key = name_fragment.lower().replace(" ", "_")
    dest_path = cache_dir / f"browse_search_{cache_key}.xml"
    if dest_path.exists() and dest_path.stat().st_size > 0:
        text = dest_path.read_text()
    else:
        url = (
            f"{SEC_BROWSE_EDGAR_URL}?action=getcompany&company={name_fragment}"
            f"&type=10-K&dateb=&owner=include&count=40&output=atom"
        )
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                time.sleep(REQUEST_DELAY_SECONDS)
                r = _session().get(url, timeout=60)
                r.raise_for_status()
                text = r.text
                break
            except requests.RequestException as e:
                log.warning("GET attempt %d/%d failed for %s: %s", attempt, MAX_RETRIES, url, e)
                time.sleep(RETRY_BACKOFF_SECONDS * attempt)
        else:
            raise RuntimeError(f"Failed to fetch {url} after {MAX_RETRIES} attempts")
        tmp = atomic_write_bytes(dest_path, text.encode())
        atomic_rename(tmp, dest_path)

    ns = {"a": "http://www.w3.org/2005/Atom"}
    root = ET.fromstring(text)
    company_info = root.find("a:company-info", ns)
    if company_info is None:
        return None
    cik_el = company_info.find("a:cik", ns)
    name_el = company_info.find("a:conformed-name", ns)
    if cik_el is None or name_el is None:
        return None
    cik = int(cik_el.text)
    return CarrierMatch(
        query=name_fragment, title=name_el.text, ticker="",
        cik=cik, cik_padded=f"{cik:010d}",
    )


def get_submissions(cik_padded: str, cache_dir: Path) -> dict | None:
    """Cache-first fetch of a company's filing history (recent + a pointer
    to older filings if paginated)."""
    dest_path = cache_dir / f"submissions_CIK{cik_padded}.json"
    if dest_path.exists() and dest_path.stat().st_size > 0:
        with open(dest_path) as f:
            return json.load(f)

    url = f"{SEC_EDGAR_DATA_BASE}/submissions/CIK{cik_padded}.json"
    data = _get_json_with_retries(url)
    if data is None:
        return None
    tmp = atomic_write_bytes(dest_path, json.dumps(data).encode())
    atomic_rename(tmp, dest_path)
    return data


def get_older_filings_page(cik_padded: str, page_name: str, cache_dir: Path) -> dict | None:
    """Cache-first fetch of one paginated older-filings file.

    The submissions API's "recent" block caps out at roughly the most
    recent ~1,000 filings; every carrier checked in the Module 5 corpus
    (several filing continuously since the 1990s-2000s) has filings
    older than that cutoff referenced in filings.files, and skipping
    that page silently understates filing counts for exactly the
    earliest years of this project's 2015-2025 window -- confirmed for
    Spirit (missing 2015-2017), JetBlue (missing 2015-2016), Southwest
    and American (2015 partially missing) before this fetch was added.
    page_name is one of the "name" entries in submissions.filings.files,
    e.g. "CIK0001498710-submissions-001.json".
    """
    dest_path = cache_dir / page_name
    if dest_path.exists() and dest_path.stat().st_size > 0:
        with open(dest_path) as f:
            return json.load(f)

    url = f"{SEC_EDGAR_DATA_BASE}/submissions/{page_name}"
    data = _get_json_with_retries(url)
    if data is None:
        return None
    tmp = atomic_write_bytes(dest_path, json.dumps(data).encode())
    atomic_rename(tmp, dest_path)
    return data


def filing_document_url(cik: int, accession_number: str, primary_document: str) -> str:
    acc_nodash = accession_number.replace("-", "")
    return f"{SEC_EDGAR_ARCHIVES_BASE}/{cik}/{acc_nodash}/{primary_document}"


def download_filing_document(url: str, dest_path: Path) -> bool:
    """Cache-first fetch of a single filing document (10-K/10-Q HTML,
    typically). Returns True if freshly downloaded, False if served from
    cache."""
    if dest_path.exists() and dest_path.stat().st_size > 0:
        return False

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            time.sleep(REQUEST_DELAY_SECONDS)
            r = _session().get(url, timeout=120)
            if r.status_code == 404:
                raise RuntimeError(f"404 for filing document {url}")
            r.raise_for_status()
            tmp = atomic_write_bytes(dest_path, r.content)
            atomic_rename(tmp, dest_path)
            return True
        except requests.RequestException as e:
            log.warning("GET attempt %d/%d failed for %s: %s", attempt, MAX_RETRIES, url, e)
            time.sleep(RETRY_BACKOFF_SECONDS * attempt)
    raise RuntimeError(f"Failed to fetch {url} after {MAX_RETRIES} attempts")
