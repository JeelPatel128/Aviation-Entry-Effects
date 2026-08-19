"""Local Streamlit helper for hand-labeling eval/to_label.csv.

Human gate (build plan, Module 5): this app collects ONLY the 5 fields
that will actually be scored (capacity_posture, pricing_posture,
named_competitors, named_markets, seasonality_language) -- carrier and
fiscal_period are derivable from the reference columns already shown,
and verbatim_span/confidence aren't meaningful human labels (see
PROGRESS.md Round 15).

This app does not import, open, read, or reference any model
prediction, from any path, under any name -- not
data/cache/sec_edgar/*_results.json (which no longer exist at that path
regardless, moved to .labeling_quarantine/ before this file was
written) and not .labeling_quarantine/ itself. The only files this
script touches are eval/to_label.csv (read) and eval/labeled.csv
(read + write). Grep this file for "quarantine" or "_results" if you
want to confirm that yourself -- there should be no match.

Round 18: removed the "Open full filing on SEC EDGAR" link that an
earlier version of this app rendered next to the source text. Found,
while diagnosing the eval shortfall (PROGRESS.md Round 17-18), at least
one original-eval case where the ground-truth label could not be
supported by the excerpt the model actually received, or in one case
by anything in the raw filing at all -- meaning the labeler may have
had access to information the model never saw. The link is gone so the
held-out labels are blind-to-full-context by construction, not just by
instruction.

Also Round 18: added an EVAL_DATASET environment variable so this same
app can label the held-out set without touching the original files.
Defaults to "original" (eval/to_label.csv + eval/labeled.csv, exactly
the prior behavior) so nothing about the already-completed original
labeling changes silently.

Run: streamlit run eval/label_app.py                        (original set)
Run: EVAL_DATASET=holdout streamlit run eval/label_app.py    (held-out set)
"""
from __future__ import annotations

import os
from pathlib import Path

import pandas as pd
import streamlit as st

_DATASET = os.environ.get("EVAL_DATASET", "original")
if _DATASET == "holdout":
    TO_LABEL_PATH = Path(__file__).parent / "holdout_to_label.csv"
    LABELED_PATH = Path(__file__).parent / "holdout_labeled.csv"
elif _DATASET == "original":
    TO_LABEL_PATH = Path(__file__).parent / "to_label.csv"
    LABELED_PATH = Path(__file__).parent / "labeled.csv"
else:
    raise ValueError(f"EVAL_DATASET must be 'original' or 'holdout', got {_DATASET!r}")

CAPACITY_OPTIONS = ["expanding", "disciplined", "reducing", "not_stated"]
PRICING_OPTIONS = ["defending_share", "holding_fares", "matching_competitors", "not_stated"]

LABELED_COLUMNS = [
    "doc_id", "capacity_posture", "pricing_posture",
    "named_competitors", "named_markets", "seasonality_language", "flag_note",
]

st.set_page_config(page_title="Module 5 eval labeling", layout="wide")


@st.cache_data
def load_to_label() -> pd.DataFrame:
    return pd.read_csv(TO_LABEL_PATH, dtype=str, keep_default_na=False)


def load_labeled() -> dict[str, dict]:
    if not LABELED_PATH.exists():
        return {}
    df = pd.read_csv(LABELED_PATH, dtype=str, keep_default_na=False)
    return {row["doc_id"]: row.to_dict() for _, row in df.iterrows()}


def save_labeled(labeled: dict[str, dict]) -> None:
    if not labeled:
        return
    df = pd.DataFrame(labeled.values(), columns=LABELED_COLUMNS)
    df.to_csv(LABELED_PATH, index=False)


def is_row_complete(row: dict) -> bool:
    return bool(row.get("capacity_posture")) and bool(row.get("pricing_posture"))


to_label_df = load_to_label()
n_docs = len(to_label_df)

if "labeled" not in st.session_state:
    st.session_state.labeled = load_labeled()

if "idx" not in st.session_state:
    resume_idx = 0
    for i, doc_id in enumerate(to_label_df["doc_id"]):
        existing = st.session_state.labeled.get(doc_id)
        if existing is None or not is_row_complete(existing):
            resume_idx = i
            break
    else:
        resume_idx = 0  # everything already labeled -- start at the top for review
    st.session_state.idx = resume_idx

idx = st.session_state.idx
row = to_label_df.iloc[idx]
doc_id = row["doc_id"]
existing = st.session_state.labeled.get(doc_id, {})


def _split_list(s: str) -> list[str]:
    return [x.strip() for x in s.split(",") if x.strip()]


def save_current() -> None:
    capacity = st.session_state.get("capacity_widget") or ""
    pricing = st.session_state.get("pricing_widget") or ""
    competitors = st.session_state.get("competitors_widget", "")
    markets = st.session_state.get("markets_widget", "")
    seasonality = st.session_state.get("seasonality_widget", False)
    flag_note = st.session_state.get("flag_widget", "")

    # Skip writing a blank row for a document nobody has touched yet --
    # avoids padding labeled.csv with empty entries just from paging
    # through without labeling.
    if not (capacity or pricing or competitors or markets or seasonality or flag_note):
        return

    st.session_state.labeled[doc_id] = {
        "doc_id": doc_id,
        "capacity_posture": capacity,
        "pricing_posture": pricing,
        "named_competitors": "; ".join(_split_list(competitors)),
        "named_markets": "; ".join(_split_list(markets)),
        "seasonality_language": seasonality,
        "flag_note": flag_note,
    }
    save_labeled(st.session_state.labeled)


def go_to(new_idx: int) -> None:
    save_current()
    st.session_state.idx = max(0, min(n_docs - 1, new_idx))


n_labeled = sum(1 for v in st.session_state.labeled.values() if is_row_complete(v))
st.progress(n_labeled / n_docs)
st.caption(f"Document {idx + 1} of {n_docs}  —  {n_labeled} of {n_docs} labeled so far")

st.header(f"{row['iata']}  —  {row['carrier_title']}")
st.caption(f"doc_id: {doc_id}  |  {row['form']}  |  filed {row['filingDate']}  |  period ending {row['reportDate']}")
st.caption("Label only from the text shown below -- no link to the full filing, by design (Round 18: "
           "the full-filing link was found to let ground truth reflect content the model never saw).")

col1, col2 = st.columns(2)
with col1:
    st.subheader("Competition section (Item 1)")
    if row["competition_text"]:
        st.text_area("competition_text", value=row["competition_text"], height=350,
                      disabled=True, label_visibility="collapsed", key=f"comp_{doc_id}")
    else:
        st.info("No Competition section was extracted for this filing.")
with col2:
    st.subheader("Competitively-relevant MD&A excerpts")
    if row["mdna_text"]:
        st.text_area("mdna_text", value=row["mdna_text"], height=350,
                      disabled=True, label_visibility="collapsed", key=f"mdna_{doc_id}")
    else:
        st.info("No competitively-relevant MD&A text was extracted for this filing.")

st.divider()
st.subheader("Your labels")

cap_default = CAPACITY_OPTIONS.index(existing["capacity_posture"]) if existing.get("capacity_posture") in CAPACITY_OPTIONS else None
price_default = PRICING_OPTIONS.index(existing["pricing_posture"]) if existing.get("pricing_posture") in PRICING_OPTIONS else None

lc1, lc2 = st.columns(2)
with lc1:
    st.radio("capacity_posture", CAPACITY_OPTIONS, index=cap_default, key="capacity_widget")
with lc2:
    st.radio("pricing_posture", PRICING_OPTIONS, index=price_default, key="pricing_widget")

st.text_input("named_competitors (comma-separated)",
              value=existing.get("named_competitors", "").replace("; ", ", "), key="competitors_widget")
st.text_input("named_markets (comma-separated)",
              value=existing.get("named_markets", "").replace("; ", ", "), key="markets_widget")
st.checkbox("seasonality_language", value=str(existing.get("seasonality_language", "")).lower() == "true",
            key="seasonality_widget")
st.text_area("Flag for review (leave blank if none)", value=existing.get("flag_note", ""), key="flag_widget", height=68)

nav1, nav2, nav3 = st.columns([1, 1, 4])
with nav1:
    st.button("Prev", on_click=go_to, args=(idx - 1,), disabled=(idx == 0), width="stretch")
with nav2:
    st.button("Next", on_click=go_to, args=(idx + 1,), disabled=(idx == n_docs - 1), width="stretch")

# Autosave on every rerun (widget change, not just Prev/Next), so a crash
# between navigation clicks still loses nothing.
save_current()
