"""Verbatim-span verification: reject any extraction whose verbatim_span
does not appear character-for-character in the source text it was
extracted from. Reported as a hallucination-rate metric on every
processed document (build plan, Module 5), not just the eval subset.

Three normalizations, all confirmed necessary against real full-corpus
results, not applied speculatively:

- Whitespace (collapsed runs of whitespace -> single space): HTML-derived
  text and a model's reproduction of it can differ in incidental
  whitespace without the span being any less "verbatim" in the sense
  that actually matters here.
- Typographic punctuation (curly quotes, en/em dashes -> ASCII
  equivalents): confirmed on a real rejected span (Frontier 10-Q,
  accession 0001670076-24-000021) that the model reproduces "RASM"
  with straight quotes when the source filing uses curly quotes
  ("RASM") -- standard behavior for how models represent text, not
  paraphrasing or fabrication.
- Case-folding: confirmed on a real rejected span (JetBlue 10-Q,
  accession 0001158463-15-000032) that the model capitalizes the first
  letter of a mid-sentence clause it pulls out as a standalone span
  ("We cannot predict..." vs. the source's "...However, we cannot
  predict...") -- ordinary behavior when presenting an extracted
  fragment as its own sentence, not evidence the content was changed.

Without these, the rejection-rate metric overstates hallucination by
flagging faithful reproductions as ungrounded -- confirmed directly:
fixing these three (plus a separate bug in what "source text" was even
being checked against, see haiku_pilot.py) dropped the full-corpus
rejection rate from a first-pass 13.9% to 9.1%, with the remainder
checked individually and found to be genuine paraphrasing or invented
meta-commentary, not further measurement artifacts (PROGRESS.md, Round
13).
"""
from __future__ import annotations

import re

_PUNCT_MAP = str.maketrans({
    "‘": "'", "’": "'",   # single quotes
    "“": '"', "”": '"',  # double quotes
    "–": "-", "—": "-",  # en dash, em dash
})


def _normalize(text: str) -> str:
    text = text.translate(_PUNCT_MAP)
    text = re.sub(r"\s+", " ", text).strip()
    return text.lower()


def verbatim_span_is_grounded(
    span: str, source_text: str,
    capacity_posture: str | None = None, pricing_posture: str | None = None,
) -> bool:
    """An empty verbatim_span is only valid when both posture fields are
    "not_stated" -- the schema's own correct way of saying "nothing to
    quote here" (see schema.py's SYSTEM_PROMPT, updated 2026-08-17 to
    require exactly this instead of the model writing its own "nothing
    found" commentary as a fake quote). An empty span paired with an
    actual claimed posture is a real inconsistency (the model asserted
    something without grounding it) and is NOT waved through just
    because the span happens to be empty.

    capacity_posture/pricing_posture are optional so existing callers
    that only have the span can still get the old (stricter) behavior;
    every current caller passes them.
    """
    span_stripped = (span or "").strip()
    if not span_stripped:
        return capacity_posture == "not_stated" and pricing_posture == "not_stated"
    return _normalize(span) in _normalize(source_text)
