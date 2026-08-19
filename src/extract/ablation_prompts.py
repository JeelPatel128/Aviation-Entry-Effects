"""Prompt variants for the Module 5 ablation (build plan: zero-shot vs.
few-shot vs. few-shot-plus-verbatim-grounding, run on the 100-document
eval subset only).

The few-shot examples below are entirely synthetic -- invented airline
names, invented numbers, invented phrasing -- deliberately NOT lifted
from any real filing in this project's corpus. Reusing real eval-set
content in a few-shot example would let the model pattern-match against
text it's about to be scored on, contaminating the ablation. None of
"Meridian Air", "Coastal Express", or their numbers refer to anything
real.
"""
from __future__ import annotations

from src.extract.schema import SYSTEM_PROMPT as ZERO_SHOT_PROMPT

FEW_SHOT_EXAMPLES = """

Here are examples of correct extractions from filing excerpts (all synthetic, not real filings):

Example 1 -- capacity language present:
Excerpt: "We plan to grow our fleet by twelve aircraft in the coming year and expect to launch service to eight new destinations, primarily in leisure markets currently underserved by nonstop competitors."
Correct extraction: capacity_posture="expanding", pricing_posture="not_stated", named_competitors=[], named_markets=[], seasonality_language=false, verbatim_span="We plan to grow our fleet by twelve aircraft in the coming year and expect to launch service to eight new destinations, primarily in leisure markets currently underserved by nonstop competitors."

Example 2 -- pricing language present, with a named competitor:
Excerpt: "In response to aggressive fare actions by Meridian Air on our core routes, we have committed to matching any published fare within our network rather than ceding share."
Correct extraction: capacity_posture="not_stated", pricing_posture="defending_share", named_competitors=["Meridian Air"], named_markets=[], seasonality_language=false, verbatim_span="we have committed to matching any published fare within our network rather than ceding share"

Example 3 -- nothing relevant to extract (the correct, empty-span case):
Excerpt: "The airline industry remains highly competitive and capital intensive. We face competition from other carriers on substantially all of our routes."
Correct extraction: capacity_posture="not_stated", pricing_posture="not_stated", named_competitors=[], named_markets=[], seasonality_language=false, verbatim_span="" -- this is generic risk-factor boilerplate describing the industry, not a statement about this carrier's own posture, so nothing is extracted even though the text mentions competition.

Example 4 -- seasonal service language:
Excerpt: "We will operate seasonal service to Coastal Express's home market of Nantucket during the summer schedule, pausing operations there each winter."
Correct extraction: capacity_posture="not_stated", pricing_posture="not_stated", named_competitors=[], named_markets=["Nantucket"], seasonality_language=true, verbatim_span="We will operate seasonal service to Coastal Express's home market of Nantucket during the summer schedule, pausing operations there each winter."
"""

GROUNDING_EMPHASIS = """

The single most common mistake to avoid: writing a sentence that describes what you observed instead of quoting the excerpt directly. For example, if you conclude nothing relevant is stated, do NOT write "No statements found regarding capacity or pricing posture" as the verbatim_span -- that is your own commentary, not a quote, and it will be rejected. The only correct verbatim_span for "nothing to quote" is an empty string "". Similarly, if you extract a real posture, copy the supporting sentence exactly -- do not combine two sentences, do not fix awkward phrasing, do not change a mid-sentence clause's capitalization when presenting it as a fragment. Character-for-character, or empty. Nothing in between.
"""

FEW_SHOT_PROMPT = ZERO_SHOT_PROMPT + FEW_SHOT_EXAMPLES
FEW_SHOT_GROUNDED_PROMPT = ZERO_SHOT_PROMPT + FEW_SHOT_EXAMPLES + GROUNDING_EMPHASIS

PROMPT_VARIANTS = {
    "zero_shot": ZERO_SHOT_PROMPT,
    "few_shot": FEW_SHOT_PROMPT,
    "few_shot_grounded": FEW_SHOT_GROUNDED_PROMPT,
}
