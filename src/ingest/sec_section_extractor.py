"""Extract the Competition subsection of Item 1 (Business) and the
competitively-relevant portions of MD&A from a 10-K or 10-Q filing's
primary HTML document.

This is the single biggest cost lever for Module 5's $5 budget (build
plan, Module 5): never send a whole filing (10-Ks here run 5,000-12,000+
lines of extracted text) to the model, only these two sections.

Two structural quirks of real SEC filings, both confirmed on live
filings, not assumed:

1. Modern filings use Inline XBRL (iXBRL): the raw HTML embeds every
   XBRL-tagged fact as invisible <ix:header>/<ix:hidden> or
   display:none-styled text at the top of the document. A naive
   BeautifulSoup .get_text() pulls all of that in as the first ~2,000+
   "lines" before any real narrative content. Stripped before any
   section-finding logic runs.

2. Every "Item N." heading repeats: once in the table of contents, and
   then, in filings that render each page with a running header (JetBlue's
   10-Qs, confirmed), potentially DOZENS more times -- once per page of
   that section. A naive "take the last occurrence" (works for a filer
   whose heading appears exactly twice, e.g. Southwest's 10-K) breaks
   badly here: it lands near the very end of the section instead of the
   start, and the extraction comes back nearly empty (confirmed: 302
   chars of signature-page boilerplate on a first attempt against a real
   JetBlue 10-Q).

   Fixed generally by finding the end of the table of contents first: TOC
   entries are packed tightly together (a few lines apart, confirmed:
   ~2-6 lines per entry, 8 entries in 43 lines on a real 10-Q), while the
   gap from the last TOC entry to the first real section heading is much
   larger (confirmed: 23 lines on that same filing). The boundary is
   found as the last index in the initial run of item-heading matches
   whose consecutive gaps stay under TOC_GAP_THRESHOLD_LINES. Every
   subsequent lookup (both the target heading and its closing boundary)
   then takes the FIRST match after that point, which is correct whether
   the real heading occurs once or repeats as a running header.
"""
from __future__ import annotations

import re
import warnings
from dataclasses import dataclass

from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning

warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

#  Item-heading formatting varies a lot by filer: bare ("Item 1."), with the
#  section name appended ("Item 1. Business", "ITEM 1.    BUSINESS"), and
#  using U+00A0 (non-breaking space) instead of a normal space, which
#  Python's \s does NOT match -- confirmed empirically (re.match(r"\s",
#  "\xa0") is False). \xa0 is normalized to a plain space in
#  _lines_from_soup before any of these run.
# Deliberately excludes lines where "Item N" is followed by a lowercase
# word (e.g. "Item 7 of Part II, ...") -- a real heading either ends right
# there or continues with a capitalized section name; a lowercase
# continuation is prose *referencing* an item, not a heading, and got
# matched as one on a real filing (Spirit Airlines 10-K MD&A's own
# opening line cross-references "Item 7 of Part II"), which broke the
# gap-based real-heading-vs-TOC-entry check below.
#
# The "not a-z" character class is wrapped in (?-i:...) to force it
# case-SENSITIVE despite the surrounding re.I: under re.I, "[^a-z]"
# excludes A-Z too (case-insensitivity applies to character ranges, not
# just literals), which silently rejected every real heading whose title
# starts with a capital letter -- confirmed by testing the pattern
# directly against known-good heading lines before this fix.
ANY_ITEM_RE = re.compile(r"^item\s*(\d+)([a-z]?)\.?(\s*$|\s+(?-i:[^a-z\s]))", re.I)
ITEM_1_RE = re.compile(r"^item\s*1\.?\s*(business)?\.?\s*$", re.I)
ITEM_1A_RE = re.compile(r"^item\s*1a\.?", re.I)
ITEM_2_10Q_RE = re.compile(r"^item\s*2\.?\s*(management.?s discussion.*)?\.?\s*$", re.I)
ITEM_7_10K_RE = re.compile(r"^item\s*7\.?\s*(\[reserved\])?\s*(management.?s discussion.*)?\.?\s*$", re.I)
ITEM_7A_RE = re.compile(r"^item\s*7a\.?", re.I)
ITEM_3_10Q_RE = re.compile(r"^item\s*3\.?", re.I)  # 10-Q's item right after MD&A
ITEM_8_10K_RE = re.compile(r"^item\s*8\.?", re.I)
COMPETITION_HEADING_RE = re.compile(r"competit", re.I)

TOC_GAP_THRESHOLD_LINES = 15

# Roughly 4 chars/token for English prose (a standard rough estimate, not
# exact -- the pilot measures real tokenization and this gets reconciled
# against actual counts before any full run). ~6,000 chars targets ~1,500
# tokens per section, ~3,000 tokens for both sections combined per
# document -- comfortably under the build plan's ~10K token/doc check-in
# threshold with headroom for the system prompt and schema.
COMPETITION_CHAR_CAP = 6000
MDNA_CHAR_CAP = 6000

COMPETITIVE_KEYWORDS = [
    "competit", "low-cost", "low cost", "ultra-low-cost", "ultra low cost",
    "lcc", "ulcc", "market share", "capacity discipline", "fare", "yield",
    "pricing", "load factor", "new entrant", "entrant", "discount",
    "spirit", "frontier", "allegiant", "sun country", "breeze", "jetblue",
    "southwest", "american airlines", "delta", "united airlines",
]


def _join_with_char_cap(parts: list[str], char_cap: int, sep: str = "\n\n") -> str:
    out = []
    total = 0
    for p in parts:
        if total + len(p) > char_cap and out:
            break
        out.append(p)
        total += len(p) + len(sep)
    return sep.join(out)


def _clean_soup(html: bytes | str) -> BeautifulSoup:
    """Root cause of a real, deterministic bug found and fixed this round
    (see PROGRESS.md Round 14): find_all(style=True) materializes its
    result list up front, but some filers (confirmed: Sun Country's 2021
    filings specifically) nest a style-tagged element INSIDE another
    style-tagged "display:none" element. Decomposing the outer element
    mid-loop also invalidates the inner one (bs4 sets a decomposed tag's
    .attrs to None), so a later iteration calling .get("style", ...) on
    that now-decomposed descendant raised AttributeError. Guarded with
    `tag.decomposed` -- skip anything already torn down by an earlier
    iteration instead of assuming every entry in the materialized list is
    still live.
    """
    soup = BeautifulSoup(html, "lxml")
    for tag in soup.find_all(["ix:header", "ix:hidden"]):
        if not tag.decomposed:
            tag.decompose()
    for tag in soup.find_all(style=True):
        if tag.decomposed:
            continue
        if "display:none" in tag.get("style", "").replace(" ", ""):
            tag.decompose()
    return soup


def _lines_from_soup(soup: BeautifulSoup) -> list[str]:
    text = soup.get_text("\n").replace("\xa0", " ")
    return [l.strip() for l in text.split("\n") if l.strip()]


def _find_real_heading(lines: list[str], pattern: re.Pattern, start: int = 0) -> int | None:
    """Finds the first occurrence of `pattern` that is a real section
    heading rather than a table-of-contents entry.

    A single global "where does the TOC end" cutoff turned out not to
    generalize (tried first, confirmed wrong two different ways on real
    filings): a fixed line-gap threshold that correctly separates
    Southwest's TOC from its body (gap of 8 lines) also swallows the real
    heading into the "TOC" on the same document, because JetBlue's 10-Q
    TOC has larger internal gaps (up to 28 lines, since Part I and Part II
    each list their own items) than the gap out of the TOC on other
    filings. And "stop at the first repeated item number" -- reasonable
    since a real TOC lists every item exactly once -- breaks on 10-Qs
    specifically, because Part II legitimately restarts numbering
    ("Item 1. Legal Proceedings" after Part I's "Item 1. Financial
    Statements") *inside* the TOC itself.

    What's actually reliable, checked per-candidate rather than as one
    global cutoff: a TOC entry is followed almost immediately by the
    *next* item heading (no real prose in between -- a few lines at
    most), while a real section heading is followed by substantial prose
    before the next item-heading line, whether that's the section's own
    boundary or, on filings with a running per-page header, a repeat of
    the same heading on the next page. Confirmed on both filing styles.
    """
    for i in range(start, len(lines)):
        if not pattern.match(lines[i]):
            continue
        next_any_item = None
        for j in range(i + 1, len(lines)):
            if ANY_ITEM_RE.match(lines[j]):
                next_any_item = j
                break
        gap = (next_any_item - i) if next_any_item is not None else float("inf")
        if gap > TOC_GAP_THRESHOLD_LINES:
            return i
    return None


def _first_match_index(lines: list[str], pattern: re.Pattern, start: int = 0) -> int | None:
    for i in range(start, len(lines)):
        if pattern.match(lines[i]):
            return i
    return None


@dataclass
class ExtractedSections:
    competition_text: str
    competition_found: bool
    mdna_text: str
    mdna_found: bool
    total_source_lines: int


def extract_sections(html: bytes | str, form_type: str, mdna_max_paragraphs: int = 40) -> ExtractedSections:
    """form_type: '10-K' or '10-Q' -- MD&A's item number differs (Item 7
    vs Item 2), and 10-Qs generally don't carry a standalone Item 1
    Business/Competition section at all (most 10-Qs state competitive
    developments only within MD&A) -- competition_found=False is the
    correct, honest outcome for most 10-Qs, not an extraction failure.
    """
    soup = _clean_soup(html)
    lines = _lines_from_soup(soup)

    # --- Item 1 Business -> Competition subsection (10-K only, in practice) ---
    competition_text = ""
    competition_found = False
    item1_start = _find_real_heading(lines, ITEM_1_RE)
    if item1_start is not None:
        item1a_start = _first_match_index(lines, ITEM_1A_RE, start=item1_start + 1)
        item1_end = item1a_start if item1a_start is not None else min(item1_start + 1200, len(lines))
        item1_lines = lines[item1_start:item1_end]

        # A real subheading ("Competition", "Industry and Competition") is
        # short and has no trailing sentence punctuation. Without the
        # punctuation check, the first bullet in a Risk Factors summary
        # ("The competitiveness of our industry;") matches too and wins by
        # being earlier in the document -- confirmed wrong on a real filing
        # (Spirit Airlines 10-K) before this check was added.
        comp_heading_idx = None
        for i, l in enumerate(item1_lines):
            if (
                len(l) < 40
                and not l.rstrip().endswith((".", ",", ";", ":"))
                and COMPETITION_HEADING_RE.search(l)
            ):
                comp_heading_idx = i
                break
        if comp_heading_idx is not None:
            # Extract from the competition heading forward, up to the next
            # short/title-like heading line (a new subsection) or a 200-line
            # cap, whichever comes first.
            window_end = len(item1_lines)
            for j in range(comp_heading_idx + 1, len(item1_lines)):
                l = item1_lines[j]
                is_short_heading_like = (
                    len(l) < 70
                    and not l.endswith((".", ",", ";", ":"))
                    and l[:1].isupper()
                    and not COMPETITION_HEADING_RE.search(l)
                    and sum(1 for c in l if c.isupper()) / max(len(l.replace(" ", "")), 1) > 0.15
                )
                if is_short_heading_like and j > comp_heading_idx + 3:
                    window_end = j
                    break
                if j - comp_heading_idx > 200:
                    window_end = j
                    break
            competition_text = _join_with_char_cap(item1_lines[comp_heading_idx:window_end], COMPETITION_CHAR_CAP, sep="\n")
            competition_found = True

    # --- MD&A -> competitively-relevant paragraphs only ---
    mdna_text = ""
    mdna_found = False
    if form_type == "10-K":
        mdna_start_pat, mdna_end_pat = ITEM_7_10K_RE, ITEM_7A_RE
        fallback_end_pat = ITEM_8_10K_RE
    else:
        mdna_start_pat, mdna_end_pat = ITEM_2_10Q_RE, ITEM_3_10Q_RE
        fallback_end_pat = ITEM_3_10Q_RE

    mdna_start = _find_real_heading(lines, mdna_start_pat)
    if mdna_start is not None:
        mdna_end = _first_match_index(lines, mdna_end_pat, start=mdna_start + 1)
        if mdna_end is None:
            mdna_end = _first_match_index(lines, fallback_end_pat, start=mdna_start + 1)
        if mdna_end is None:
            mdna_end = min(mdna_start + 1500, len(lines))
        mdna_lines = lines[mdna_start:mdna_end]

        # Reassemble into paragraphs (join consecutive non-heading lines),
        # then keep only paragraphs mentioning a competitive keyword. Also
        # drops any line that is itself just a repeated running-header
        # (an ANY_ITEM_RE match) so those don't get glued into paragraph text.
        paragraphs = []
        buf = []
        for l in mdna_lines:
            if len(l) < 15 or ANY_ITEM_RE.match(l):  # table fragments/numbers/running headers, not prose
                if buf:
                    paragraphs.append(" ".join(buf))
                    buf = []
                continue
            buf.append(l)
        if buf:
            paragraphs.append(" ".join(buf))

        relevant = [p for p in paragraphs if any(kw in p.lower() for kw in COMPETITIVE_KEYWORDS)]
        relevant = relevant[:mdna_max_paragraphs]
        if relevant:
            # Hard character cap on top of the paragraph-count cap: paragraph
            # length varies enormously by filer (confirmed: Spirit's 40
            # matched paragraphs ran 55K chars vs. American's 12.8K for the
            # same cap) -- a count-only cap doesn't bound cost predictably,
            # which is the whole point under a $5 budget.
            mdna_text = _join_with_char_cap(relevant, MDNA_CHAR_CAP)
            mdna_found = True

    return ExtractedSections(
        competition_text=competition_text,
        competition_found=competition_found,
        mdna_text=mdna_text,
        mdna_found=mdna_found,
        total_source_lines=len(lines),
    )
