"""Module 5 extraction schema. Pydantic, structured output enforced via
the Anthropic API's tool-use / structured-output mechanism (see
src/extract/haiku_pilot.py).

`verbatim_span` is required and is not decorative: every extraction is
checked against the source document after the fact
(src/extract/verify.py) and rejected if the span doesn't appear
verbatim in the text that was sent to the model. The rejection rate is
reported as a hallucination-rate metric on every processed document, not
just the 100-document hand-labeled eval subset -- see build plan,
Module 5.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class CompetitiveStatement(BaseModel):
    carrier: str
    fiscal_period: str
    capacity_posture: Literal["expanding", "disciplined", "reducing", "not_stated"]
    pricing_posture: Literal["defending_share", "holding_fares", "matching_competitors", "not_stated"]
    named_competitors: list[str] = Field(default_factory=list)
    named_markets: list[str] = Field(default_factory=list)
    seasonality_language: bool  # filing describes service as seasonal or trial
    verbatim_span: str
    confidence: float = Field(ge=0.0, le=1.0)


# JSON schema handed to the model as a tool definition (Anthropic's
# structured-output mechanism runs through tool-use: the model is forced
# to call this one tool with arguments matching the schema below).
COMPETITIVE_STATEMENT_TOOL = {
    "name": "record_competitive_statement",
    "description": (
        "Record the carrier's stated capacity and competitive/pricing posture "
        "as described in the provided filing excerpt."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "carrier": {"type": "string", "description": "The filing company's name, as given."},
            "fiscal_period": {
                "type": "string",
                "description": "The fiscal period the excerpt discusses, e.g. 'FY2024' or 'Q3 2023'.",
            },
            "capacity_posture": {
                "type": "string",
                "enum": ["expanding", "disciplined", "reducing", "not_stated"],
                "description": "The carrier's stated capacity growth posture.",
            },
            "pricing_posture": {
                "type": "string",
                "enum": ["defending_share", "holding_fares", "matching_competitors", "not_stated"],
                "description": "The carrier's stated pricing/competitive response posture.",
            },
            "named_competitors": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Competitor names explicitly mentioned in the excerpt.",
            },
            "named_markets": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Specific routes, cities, or markets explicitly named in the excerpt.",
            },
            "seasonality_language": {
                "type": "boolean",
                "description": "True if the filing describes service as seasonal, trial, or testing new markets.",
            },
            "verbatim_span": {
                "type": "string",
                "description": (
                    "The exact sentence or short passage from the excerpt that most directly "
                    "supports capacity_posture and pricing_posture. Must be copied verbatim, "
                    "character for character, from the provided text -- not paraphrased or summarized. "
                    "Empty string \"\" if and only if both capacity_posture and pricing_posture are "
                    "'not_stated' -- never a sentence describing the absence of relevant content."
                ),
            },
            "confidence": {
                "type": "number",
                "description": "Model's confidence in this extraction, 0.0 to 1.0.",
            },
        },
        "required": [
            "carrier", "fiscal_period", "capacity_posture", "pricing_posture",
            "named_competitors", "named_markets", "seasonality_language",
            "verbatim_span", "confidence",
        ],
    },
}

# Category definitions and edge-case rules below are ported verbatim
# from eval/labeling_rubric.md (the same rubric the human eval labeler
# used), not invented for the model and not adjusted based on which
# extraction cases failed. Before this port, the model had only the
# bare enum names and a one-line field description to go on -- see
# PROGRESS.md Round 17/18 for the diagnostic that found this gap and
# the decision to close it by porting the existing, already-committed
# rubric rather than writing new rules.
CATEGORY_DEFINITIONS = """
=== Category definitions (ported from the project's human-labeling rubric) ===

General principles, apply to every field:
- Label only what the carrier says about itself. A filing describing industry conditions ("the industry added capacity") is not the carrier stating its own posture. That is not_stated.
- Forward-looking or current-period statements count. Historical recaps do not. "We reduced capacity in 2019" in a 2023 filing is history, not posture. "We reduced capacity this quarter" is posture.
- Risk-factor boilerplate does not count. "We face intense competition" appears in every airline filing and states nothing about this carrier's posture.
- When in doubt, use not_stated. The cost of a false not_stated is lower than the cost of reading posture into vague language.

capacity_posture -- what the carrier says about its own seat/flight/ASM capacity direction:
- expanding: Adding routes, aircraft, frequencies, or ASMs. "We plan to grow capacity", "we are adding 15 new routes"
- disciplined: Deliberately restraining growth. "Capacity discipline", "measured growth", "we will not add capacity in this environment"
- reducing: Cutting capacity. "We are reducing ASMs", "we suspended service on X routes"
- not_stated: No statement about the carrier's own capacity direction
Edge cases:
- "We will not add capacity" -> disciplined, not reducing. Not growing is not shrinking.
- "We are reallocating capacity from X to Y" with no net direction -> not_stated
- Fleet order announcements with no capacity framing -> not_stated. Buying planes is not a capacity posture statement.
- Both growth and cuts mentioned -> pick the one framed as the overall plan. If genuinely balanced, use not_stated.
- Capacity numbers reported as results with no forward statement -> not_stated

pricing_posture -- what the carrier says about how it sets fares relative to competitors:
- defending_share: Will price to protect position. "We will match any fare", "we defend our share aggressively"
- holding_fares: Maintaining OR RAISING fare levels. "We held fares", "pricing discipline", "we are focused on yield". This category covers fares staying flat AND fares being raised as a deliberate posture -- not just "flat," despite the name.
- matching_competitors: Explicitly matches competitor pricing as policy
- not_stated: No statement about the carrier's own pricing behaviour
Edge cases:
- "Fares declined due to competitive pressure" -> not_stated. That is an outcome, not a posture.
- "Yield management" or "revenue management" mentioned as a general capability (not a specific stated intent) -> not_stated
- "We compete on price" as a generic business-model description -> not_stated. Too generic.
- defending_share vs. matching_competitors: defending implies initiative and intent to protect position; matching implies reactive policy. If genuinely ambiguous between the two, use matching_competitors.

named_competitors -- airlines named as competitors in this text:
- Include any carrier named in a competitive context, however briefly.
- Exclude subsidiaries or regional partners of the filer itself (e.g. American Eagle in an American Airlines filing).
- Exclude carriers named only in a codeshare, alliance, or partnership context.
- Exclude merger counterparties discussed as integration, not competition.
- Use the name as written in the filing. Do not normalize to IATA codes.

named_markets -- routes, cities, airports, or regions named in a competitive context:
- Include: "we face new competition in Denver", "Southwest entered our Chicago-Phoenix route".
- Include regions when named competitively: "the transatlantic market", "the Caribbean".
- Exclude hub lists. "Our hubs in Charlotte, Chicago, Dallas/Fort Worth..." is a description of the network, not a competitive statement -- this appears in nearly every filing and is never a named_markets entry.
- Exclude destination counts ("350 destinations in 50 countries").
- Use the name as written.

seasonality_language -- true only when the filing describes ITS OWN SERVICE as seasonal, summer/winter-only, trial, pilot, or temporary:
- True for: "seasonal service", "summer schedule", "we will operate this route seasonally", "planned seasonal pause".
- False for: "demand is seasonal", "our results are subject to seasonality" -- those describe demand or financial patterns, not service design, even though they use the word "seasonal".
- False for peak/off-peak fare discussion.
"""

SYSTEM_PROMPT = """You extract a single airline carrier's stated competitive and capacity posture from an excerpt of its SEC filing (10-K or 10-Q).

The excerpt below is drawn from two parts of the filing: the "Competition" subsection of Item 1 (Business), and competitively-relevant paragraphs from Management's Discussion and Analysis (MD&A). Either part may be empty if that section wasn't found.
""" + CATEGORY_DEFINITIONS + """
There are two distinct cases where you will not have a real quote to extract, and each has its own exact required output -- do not mix them up or write commentary in either case:

1. Both parts are empty (marked "[No Competition section or competitively-relevant MD&A text was found in this filing.]"): set capacity_posture and pricing_posture to "not_stated", named_competitors and named_markets to empty lists, and verbatim_span to an empty string "".
2. The excerpt has real text, but nothing in it actually describes the carrier's capacity growth plans or pricing/competitive response (per the category definitions above): set capacity_posture and pricing_posture to "not_stated" exactly as in case 1, and verbatim_span to an empty string "" -- do NOT write a sentence describing the absence of relevant content (e.g. do not write something like "No statements found regarding capacity or pricing posture"). An empty string is the only correct verbatim_span when there is nothing to quote, in both cases.

Otherwise, when the excerpt does describe capacity or pricing posture: call record_competitive_statement with your extraction. The verbatim_span field must be copied character-for-character from the excerpt -- do not paraphrase, summarize, or combine multiple sentences, even when a paraphrase would read more smoothly. If no single sentence captures the posture well, pick the single sentence that comes closest, exactly as it appears in the excerpt, and set confidence accordingly rather than lightly editing it to fit better.

Call record_competitive_statement exactly once. Base your extraction only on what the excerpt actually says. Do not use outside knowledge about the carrier's actual business performance or reputation."""


def build_user_message(carrier: str, fiscal_period: str, competition_text: str, mdna_text: str) -> str:
    parts = [f"Carrier: {carrier}", f"Filing period: {fiscal_period}", ""]
    if competition_text:
        parts.append("=== Competition section (Item 1) ===")
        parts.append(competition_text)
        parts.append("")
    if mdna_text:
        parts.append("=== Competitively-relevant MD&A excerpts ===")
        parts.append(mdna_text)
    if not competition_text and not mdna_text:
        parts.append("[No Competition section or competitively-relevant MD&A text was found in this filing.]")
    return "\n".join(parts)
