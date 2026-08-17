"""Verbatim-span verification: reject any extraction whose verbatim_span
does not appear character-for-character in the source text it was
extracted from. Reported as a hallucination-rate metric on every
processed document (build plan, Module 5), not just the eval subset.

Whitespace is normalized before comparison (collapsed runs of
whitespace -> single space) since HTML-derived text and a model's
reproduction of it can differ in incidental whitespace without the
span being any less "verbatim" in the sense that actually matters here.
"""
from __future__ import annotations

import re


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def verbatim_span_is_grounded(span: str, source_text: str) -> bool:
    if not span or not span.strip():
        return False
    return _normalize(span) in _normalize(source_text)
