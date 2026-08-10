"""Downloaders for BTS TranStats source files.

Every function here is a cache-first fetch: if the destination file already
exists and is non-empty, no network request is made. This satisfies the
build plan's "cache raw files locally, never re-download" requirement.

Two distinct download mechanisms are used, because BTS TranStats itself uses
two distinct mechanisms:

- DB1B (Market, Coupon) and On-Time Performance are served as static
  pre-zipped files at a predictable URL: PREZIP/<table>_<year>_<period>.zip.
- T-100 Domestic Segment has no static per-month archive. It is generated
  on demand by POSTing a field selection back to an ASP.NET WebForms page
  (DL_SelectFields.aspx), which returns the zip directly in the response
  body. This requires a fresh GET (for __VIEWSTATE/__EVENTVALIDATION
  tokens) immediately before each POST, since those tokens are single-use.
"""
from __future__ import annotations

import logging
import time
import zipfile
from dataclasses import dataclass
from pathlib import Path

import requests
from bs4 import BeautifulSoup

from src.common.atomic import atomic_rename, atomic_write_bytes
from src.common.config import (
    BTS_DL_SELECT_FIELDS_URL,
    BTS_PREZIP_BASE,
    T100_SEGMENT_GNOYR_VQ,
    T100_SEGMENT_QO_FU146_ANZR,
    USER_AGENT,
)

log = logging.getLogger(__name__)

MAX_RETRIES = 3
RETRY_BACKOFF_SECONDS = 5


@dataclass
class DownloadResult:
    dataset: str
    year: int
    period: int
    path: Path
    bytes_written: int
    cached: bool
    row_count: int | None = None


def _session() -> requests.Session:
    s = requests.Session()
    s.headers.update({"User-Agent": USER_AGENT})
    return s


def _write_and_validate_zip(content: bytes, dest_path: Path) -> int:
    """Write bytes to dest_path only after confirming they form a valid zip.

    Raises zipfile.BadZipFile if the response was an HTML error page
    (e.g. an ASP.NET error) rather than the expected archive, instead of
    silently caching a corrupt/empty file. Written via write-tmp/fsync/rename
    (src.common.atomic) so a concurrent reader — or a process killed mid-file
    and restarted — never observes a partial file at dest_path: it's either
    absent or complete, never truncated.
    """
    tmp_path = atomic_write_bytes(dest_path, content)
    with zipfile.ZipFile(tmp_path):
        pass  # raises BadZipFile if invalid
    atomic_rename(tmp_path, dest_path)
    return len(content)


def _is_valid_cached_zip(path: Path) -> bool:
    """Cheap integrity check for a cache-hit candidate.

    Found while testing the resume path (PROGRESS.md, 2026-08-06): the
    original cache check was `exists() and size > 0`, which trusts *any*
    non-empty file at the destination path, including a corrupt or
    truncated one from a source other than this project's own atomic
    writer (disk-full during an old pre-fsync write, a manual copy, etc.).
    Opening the central directory is fast (no decompression) and catches
    that instead of silently caching garbage forever.
    """
    if not (path.exists() and path.stat().st_size > 0):
        return False
    try:
        with zipfile.ZipFile(path):
            return True
    except zipfile.BadZipFile:
        return False


def _count_csv_rows(zip_path: Path) -> int:
    with zipfile.ZipFile(zip_path) as zf:
        data_members = [n for n in zf.namelist() if n.lower() != "documentation.csv"]
        if not data_members:
            return 0
        with zf.open(data_members[0]) as f:
            # subtract 1 for header
            return sum(1 for _ in f) - 1


def download_db1b(kind: str, year: int, quarter: int, dest_dir: Path) -> DownloadResult:
    """kind is 'Market' or 'Coupon'."""
    assert kind in ("Market", "Coupon")
    fname = f"Origin_and_Destination_Survey_DB1B{kind}_{year}_{quarter}.zip"
    dest_path = dest_dir / f"db1b_{kind.lower()}" / fname
    if _is_valid_cached_zip(dest_path):
        return DownloadResult(f"db1b_{kind.lower()}", year, quarter, dest_path, dest_path.stat().st_size, cached=True)

    url = f"{BTS_PREZIP_BASE}/{fname}"
    content = _get_with_retries(url)
    if content is None:
        raise RuntimeError(f"DB1B {kind} {year}Q{quarter} not available at {url}")
    n = _write_and_validate_zip(content, dest_path)
    return DownloadResult(f"db1b_{kind.lower()}", year, quarter, dest_path, n, cached=False)


def download_otp(year: int, month: int, dest_dir: Path) -> DownloadResult:
    fname = f"On_Time_Reporting_Carrier_On_Time_Performance_1987_present_{year}_{month}.zip"
    dest_path = dest_dir / "otp" / fname
    if _is_valid_cached_zip(dest_path):
        return DownloadResult("otp", year, month, dest_path, dest_path.stat().st_size, cached=True)

    url = f"{BTS_PREZIP_BASE}/{fname}"
    content = _get_with_retries(url)
    if content is None:
        raise RuntimeError(f"OTP {year}-{month:02d} not available at {url}")
    n = _write_and_validate_zip(content, dest_path)
    return DownloadResult("otp", year, month, dest_path, n, cached=False)


T100_URL = f"{BTS_DL_SELECT_FIELDS_URL}?gnoyr_VQ={T100_SEGMENT_GNOYR_VQ}&QO_fu146_anzr={T100_SEGMENT_QO_FU146_ANZR}"

# BTS's own text when a queried month hasn't been published yet, confirmed
# live 2026-08-10 (e.g. "No data available for August 2026") -- a normal,
# expected outcome, not a site-changed-underneath-us error. Matched
# case-insensitively on the substring only, not the full sentence with the
# month name, since that varies per query.
T100_NO_DATA_MARKER = "no data available"


class T100NotYetPublished(Exception):
    """Raised when BTS's own response says a queried T-100 month has no
    data yet -- distinct from every other failure mode (which stays a
    RuntimeError), so callers can tell "genuinely not out yet" apart from
    "something is actually broken" without parsing message text."""


def _t100_query(year: int, month: int) -> requests.Response:
    """One GET (for fresh single-use __VIEWSTATE/__EVENTVALIDATION tokens)
    + POST against T-100's on-demand query form. Shared by the real
    download and the availability probe so both see the exact same
    request BTS does -- the only way to know whether a T-100 month is
    published, since there's no separate lightweight status endpoint.
    """
    sess = _session()
    r1 = sess.get(T100_URL, timeout=60)
    r1.raise_for_status()
    soup = BeautifulSoup(r1.text, "html.parser")

    def hidden(name: str) -> str:
        tag = soup.find("input", {"name": name})
        return tag["value"] if tag and tag.has_attr("value") else ""

    data = {
        "__VIEWSTATE": hidden("__VIEWSTATE"),
        "__VIEWSTATEGENERATOR": hidden("__VIEWSTATEGENERATOR"),
        "__EVENTVALIDATION": hidden("__EVENTVALIDATION"),
        "__EVENTTARGET": "",
        "__EVENTARGUMENT": "",
        "cboGeography": "All",
        "cboYear": str(year),
        "cboPeriod": str(month),
        "chkAllVars": "on",
        "chkDownloadZip": "on",
        "btnDownload": "Download",
    }
    r2 = sess.post(T100_URL, data=data, timeout=180)
    r2.raise_for_status()
    return r2


def probe_t100_available(year: int, month: int) -> bool:
    """True/False, never raises for the ordinary not-yet-published case.

    Does the exact same request as a real download and throws the response
    body away either way -- there is no cheaper way to ask BTS's on-demand
    T-100 endpoint "is this month out yet" than to actually query it.
    """
    r = _t100_query(year, month)
    if "zip" in (r.headers.get("Content-Type") or ""):
        return True
    if T100_NO_DATA_MARKER in r.text.lower():
        return False
    raise RuntimeError(
        f"T-100 {year}-{month:02d} probe got neither a zip nor the expected "
        f"'{T100_NO_DATA_MARKER}' message (Content-Type={r.headers.get('Content-Type')!r}). "
        "The site's ASP.NET form fields may have changed."
    )


def download_t100_segment(year: int, month: int, dest_dir: Path) -> DownloadResult:
    dest_path = dest_dir / "t100_segment" / f"T_T100D_SEGMENT_US_CARRIER_ONLY_{year}_{month}.zip"
    if _is_valid_cached_zip(dest_path):
        return DownloadResult("t100_segment", year, month, dest_path, dest_path.stat().st_size, cached=True)

    last_err = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            r2 = _t100_query(year, month)
            if T100_NO_DATA_MARKER in r2.text.lower() and "zip" not in (r2.headers.get("Content-Type") or ""):
                raise T100NotYetPublished(f"T-100 {year}-{month:02d}: BTS reports no data available yet")
            if "zip" not in (r2.headers.get("Content-Type") or ""):
                raise RuntimeError(
                    f"Expected a zip response for T-100 {year}-{month:02d}, "
                    f"got Content-Type={r2.headers.get('Content-Type')!r}. "
                    "The site's ASP.NET form fields may have changed."
                )
            n = _write_and_validate_zip(r2.content, dest_path)
            return DownloadResult("t100_segment", year, month, dest_path, n, cached=False)
        except T100NotYetPublished:
            raise  # not transient, don't burn retries on an expected outcome
        except Exception as e:  # noqa: BLE001 - retry loop, re-raised below on final attempt
            last_err = e
            log.warning("T-100 download attempt %d/%d failed for %s-%02d: %s", attempt, MAX_RETRIES, year, month, e)
            time.sleep(RETRY_BACKOFF_SECONDS * attempt)
    raise RuntimeError(f"T-100 {year}-{month:02d} failed after {MAX_RETRIES} attempts: {last_err}")


def _get_with_retries(url: str) -> bytes | None:
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            r = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=180)
            if r.status_code == 404:
                return None
            r.raise_for_status()
            return r.content
        except requests.RequestException as e:
            log.warning("GET attempt %d/%d failed for %s: %s", attempt, MAX_RETRIES, url, e)
            time.sleep(RETRY_BACKOFF_SECONDS * attempt)
    return None
