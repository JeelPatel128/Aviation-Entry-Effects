"""Regression test for the T-100 latest-month probe (PROGRESS.md,
2026-08-07 incident): using OTP's latest available month as a proxy for
T-100's was wrong by one month in practice -- BTS's own T-100 page said
"No data available for May 2026" while OTP's latest was already May.
probe_t100_available queries T-100 directly and must tell "genuinely not
published yet" (BTS's own message) apart from "something is actually
wrong" (an unexpected response shape) rather than treating both the same
way the old form-fields-may-have-changed error did.
"""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

import pytest

from src.ingest import bts_client


def _fake_response(content_type: str, text: str = ""):
    return SimpleNamespace(headers={"Content-Type": content_type}, text=text, content=b"PK\x03\x04fakezip")


def test_probe_returns_true_when_zip_is_returned():
    with patch.object(bts_client, "_t100_query", return_value=_fake_response("application/zip")):
        assert bts_client.probe_t100_available(2026, 4) is True


def test_probe_returns_false_on_bts_no_data_message():
    body = "... No data available for May 2026 ... Select all fields ..."
    with patch.object(bts_client, "_t100_query", return_value=_fake_response("text/html; charset=utf-8", body)):
        assert bts_client.probe_t100_available(2026, 5) is False


def test_probe_raises_on_truly_unexpected_response():
    """Neither a zip nor the known 'no data' message -- this is the case
    that should NOT be silently treated as 'not published yet', since it
    could mean the form fields genuinely changed."""
    with patch.object(bts_client, "_t100_query", return_value=_fake_response("text/html", "some other page entirely")):
        with pytest.raises(RuntimeError, match="neither a zip nor"):
            bts_client.probe_t100_available(2026, 5)


def test_download_raises_not_yet_published_distinctly(tmp_path):
    body = "No data available for May 2026"
    with patch.object(bts_client, "_t100_query", return_value=_fake_response("text/html", body)):
        with pytest.raises(bts_client.T100NotYetPublished):
            bts_client.download_t100_segment(2026, 5, tmp_path)


def test_not_yet_published_is_not_retried(tmp_path):
    """T100NotYetPublished is an expected outcome, not a transient
    failure -- retrying it would just be three slow requests to confirm
    what the first one already said."""
    calls = []

    def fake_query(year, month):
        calls.append((year, month))
        return _fake_response("text/html", "No data available for June 2026")

    with patch.object(bts_client, "_t100_query", side_effect=fake_query):
        with pytest.raises(bts_client.T100NotYetPublished):
            bts_client.download_t100_segment(2026, 6, tmp_path)
    assert len(calls) == 1
