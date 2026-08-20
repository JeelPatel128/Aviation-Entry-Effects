"""Module 6: results explorer. Shows the evidence and its limits.

Rebuilt scope (see PROGRESS.md Round 20, aviation_entry_effects_build_plan.md
Module 6 section): the causal estimate isn't identified strongly enough
to support the originally-planned defend/concede recommendation engine
(joint pre-trend rejects, Rambachan-Roth breakdown values well under the
conventional benchmark). This app issues no recommendations and has no
scenario sliders producing prescriptive output -- it displays what the
committed analysis scripts in src/analysis/ and src/extract/ have
already measured, with every figure traceable to a specific result file.

Run: streamlit run app/results_explorer.py

Reads only from files the pipeline produces (data/analysis/*,
eval/eval_summary.json) and directly from the dbt warehouse for simple,
non-estimated descriptive counts (group composition) -- it does not fit
any model itself. If an artifact is missing, the relevant view says so
explicitly rather than silently omitting it or fabricating a number.
"""
from __future__ import annotations

import json
from pathlib import Path

import duckdb
import pandas as pd
import streamlit as st

REPO_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = REPO_ROOT / "dbt" / "aviation_dev.duckdb"
ANALYSIS_DIR = REPO_ROOT / "data" / "analysis"
EVAL_SUMMARY_PATH = REPO_ROOT / "eval" / "eval_summary.json"

st.set_page_config(page_title="Aviation Entry Effects -- Results Explorer", layout="wide")

BANNER_CSS = """
<style>
div[data-testid="stVerticalBlock"] > div:has(> div.id-banner) {
    position: sticky; top: 0; z-index: 999;
}
</style>
"""
st.markdown(BANNER_CSS, unsafe_allow_html=True)


def missing(label: str, path: Path) -> None:
    st.warning(
        f"**{label} not found** at `{path.relative_to(REPO_ROOT)}`. "
        f"Run the script that produces it (see README Module 6 section) "
        f"before this view can show real numbers -- nothing is fabricated "
        f"or interpolated here."
    )


@st.cache_resource
def get_con():
    return duckdb.connect(str(DB_PATH), read_only=True)


@st.cache_data
def load_csv(path: Path) -> pd.DataFrame | None:
    return pd.read_csv(path) if path.exists() else None


@st.cache_data
def load_json(path: Path) -> dict | None:
    return json.loads(path.read_text()) if path.exists() else None


def identification_banner() -> None:
    st.markdown('<div class="id-banner"></div>', unsafe_allow_html=True)
    st.error(
        "**Not causally identified.** The joint pre-trend test rejects flatness "
        "for 2 of 3 entry-duration groups, and Rambachan-Roth relative-magnitudes "
        "breakdown values (0.15-0.40) sit well under the conventional M̄=1 "
        "benchmark -- the near-term finding is not robust to even a modest "
        "parallel-trends violation. **Every magnitude on this page should be "
        "read as an upper bound on the causal effect, not a settled point "
        "estimate.** See the Sensitivity tab for the numbers behind this.",
        icon="⚠️",
    )


def view_event_studies() -> None:
    st.header("Event studies by entry-duration group")
    st.caption(
        "Canonical grouping (PROGRESS.md Round 22): sustained / seasonal / "
        "transient, from `fct_entry_events_final.duration_group_final`. "
        "The split is justified mechanically, not by prevalence: pooling a "
        "route where the entrant returns at relative periods 4 and 8 with "
        "one where it never returns makes the pooled coefficient "
        "uninterpretable at exactly those periods, regardless of how many "
        "events land in each bucket. (Round 9's original split claimed 86% "
        "of 'intermediate' events were seasonal and used that prevalence as "
        "the reason to split -- never committed, not reproduced, withdrawn; "
        "the canonical figure is 36.2%. See `int_seasonal_classification.sql` "
        "docstring.) `sustained` is a byte-for-byte pass-through either way, "
        "asserted by a dbt test -- the headline finding is unaffected."
    )

    diag = load_json(ANALYSIS_DIR / "event_study" / "joint_pretrend_diagnostics.json")
    if diag is None:
        missing("Event-study diagnostics", ANALYSIS_DIR / "event_study" / "joint_pretrend_diagnostics.json")
        return

    tabs = st.tabs(["Sustained", "Seasonal", "Transient"])
    for tab, group in zip(tabs, ["sustained", "seasonal", "transient"]):
        with tab:
            csv_path = ANALYSIS_DIR / "event_study" / f"{group}_event_study.csv"
            df = load_csv(csv_path)
            if df is None:
                missing(f"{group} event study", csv_path)
                continue

            d = diag[group]
            c1, c2, c3 = st.columns(3)
            c1.metric("Routes", d["n_routes"])
            c2.metric("Cohort quarters", d["n_cohort_quarters"], "below the 12Q floor" if d["n_cohort_quarters"] < 12 else None,
                      delta_color="inverse" if d["n_cohort_quarters"] < 12 else "off")
            c3.metric(
                "Joint pre-trend (diagonal approx.)",
                f"p={d['joint_pretrend_p']:.4f}",
                "REJECTS at 5%" if d["joint_pretrend_rejects_5pct"] else "fails to reject",
                delta_color="inverse",
            )

            if group == "seasonal":
                st.error(
                    "**Do not interpret these coefficients as a third estimated finding.** "
                    f"{d['n_routes']} routes, {d['n_cohort_quarters']} cohort quarters against this "
                    "project's own 12-quarter floor -- genuinely underpowered, not a null result. "
                    "The joint pre-trend test failing to reject (shown above) reflects low power, "
                    "not evidence of flat pre-trends. Every coefficient below carries a standard "
                    "error several times its own magnitude. Shown for completeness, not as a result "
                    "to draw a conclusion from.",
                    icon="🚫",
                )

            chart_df = df.set_index("relative_period")[["EventAggregation_ATT"]].rename(
                columns={"EventAggregation_ATT": "ATT ($, real 2015 Q1)"}
            )
            st.line_chart(chart_df)

            presence = load_csv(ANALYSIS_DIR / "entrant_presence.csv")
            if presence is not None:
                p = presence[presence["duration_group"] == group].set_index("relative_period")[["n_cohorts_observed"]]
                st.caption("Cohort count observed at each relative period (the panel below the coefficient plot, by design -- a coefficient plotted past the point its cohort count collapses is misleading on its face)")
                st.bar_chart(p)
            else:
                missing("Entrant presence / cohort-count data", ANALYSIS_DIR / "entrant_presence.csv")

            with st.expander("Raw event-study table"):
                st.dataframe(df, width='stretch')


def view_group_composition() -> None:
    st.header("Group composition")
    st.caption("Direct counts from `fct_entry_events` (is_clean_cohort=true) -- not estimated, not derived.")

    con = get_con()
    counts = con.execute("""
        select duration_group_final as duration_group, count(*) as n_events,
               count(distinct entrant_carrier) as n_carriers,
               count(distinct entry_year||'-'||entry_quarter) as n_cohort_quarters
        from main.fct_entry_events_final where is_clean_cohort group by 1 order by 1
    """).fetchdf()
    st.subheader("Events and cohort quarters")
    st.dataframe(counts, width='stretch', hide_index=True)
    below_floor = counts.loc[counts["n_cohort_quarters"] < 12, "duration_group"].tolist()
    st.caption(f"Build plan's 12-quarter cohort floor (a judgment call, not a statistical threshold) -- "
               f"{' and '.join(below_floor) if below_floor else 'no group'} below it. Seasonal in "
               f"particular is thin (5 cohort quarters, 26 routes) -- reported plainly, not adjusted "
               f"away, per instruction.")

    carrier = con.execute("""
        select duration_group_final as duration_group, entrant_carrier, count(*) as n
        from main.fct_entry_events_final where is_clean_cohort
        group by 1,2 order by 1, n desc
    """).fetchdf()
    st.subheader("Carrier breakdown")
    pivot = carrier.pivot(index="entrant_carrier", columns="duration_group", values="n").fillna(0).astype(int)
    st.dataframe(pivot, width='stretch')
    total_f9_nk = carrier[carrier["entrant_carrier"].isin(["F9", "NK"])]["n"].sum()
    total = carrier["n"].sum()
    st.metric("Frontier (F9) + Spirit (NK) share of all clean events", f"{100*total_f9_nk/total:.0f}%")

    st.subheader("Entrant presence rate by relative period")
    presence = load_csv(ANALYSIS_DIR / "entrant_presence.csv")
    if presence is None:
        missing("Entrant presence data", ANALYSIS_DIR / "entrant_presence.csv")
        return
    group = st.selectbox("Group", ["sustained", "seasonal", "transient"], key="presence_group")
    sub = presence[presence["duration_group"] == group].set_index("relative_period")[["pct_present"]]
    st.line_chart(sub)
    st.caption(f">= 500 passengers, the same floor as the entry rule itself. Cells past the point this decays "
               f"materially are not measuring ongoing competition, whatever the coefficient says.")


def view_sensitivity() -> None:
    st.header("Sensitivity and robustness")

    st.subheader("Rambachan-Roth breakdown values (Delta^RM, sustained group)")
    hd = load_json(ANALYSIS_DIR / "honest_did.json")
    if hd is None:
        missing("Honest-DiD breakdown values", ANALYSIS_DIR / "honest_did.json")
    else:
        c1, c2, c3 = st.columns(3)
        c1.metric("On-impact M̄*", hd.get("on_impact_mbar_star"))
        c2.metric(f"Peak (rel. period {hd.get('peak_relative_period')}) M̄*", hd.get("peak_mbar_star"))
        if hd.get("avg_0_8_mbar_star") is None and hd.get("avg_0_8_mbar_star_error"):
            c3.metric("0-8 average M̄*", "n/a")
        else:
            c3.metric("0-8 average M̄*", hd.get("avg_0_8_mbar_star"))
        st.caption("On-impact 0.39 and peak 0.35 closely reproduce README's cited 0.40/0.35 "
                   "(Python+R cross-validated, PROGRESS.md Round 9) -- well under the conventional "
                   "M̄=1 benchmark. This script's own diagonal-covariance C-LF bisection, run fresh.")
        if hd.get("avg_0_8_mbar_star_error"):
            st.info(f"**0-8 average not computed**: {hd['avg_0_8_mbar_star_error']}")

    st.subheader("Joint pre-trend test, all three groups")
    diag = load_json(ANALYSIS_DIR / "event_study" / "joint_pretrend_diagnostics.json")
    if diag is None:
        missing("Joint pre-trend diagnostics", ANALYSIS_DIR / "event_study" / "joint_pretrend_diagnostics.json")
    else:
        rows = [{"group": g, "W": d["joint_pretrend_W"], "df": d["joint_pretrend_df"],
                 "p": d["joint_pretrend_p"], "rejects_5pct": d["joint_pretrend_rejects_5pct"]}
                for g, d in diag.items()]
        st.dataframe(pd.DataFrame(rows), width='stretch', hide_index=True)

    st.subheader("Plain TWFE")
    gb = load_json(ANALYSIS_DIR / "goodman_bacon.json")
    if gb is None:
        missing("TWFE result", ANALYSIS_DIR / "goodman_bacon.json")
    else:
        t = gb["twfe"]
        st.write(f"**Plain TWFE**: ATT = {t['att']:.2f}, SE = {t['se']:.2f}, "
                 f"95% CI [{t['ci_low']:.2f}, {t['ci_high']:.2f}] -- the wrong sign for a competitive-entry effect, "
                 f"disagreeing with the C&S sustained-group estimate above. This regression is verified "
                 f"correct on its own terms.")
        st.error(
            "**The Goodman-Bacon decomposition attempted alongside this TWFE regression is withdrawn, "
            "not shown.** A Goodman-Bacon decomposition is a weighted average of 2x2 DiD comparisons that "
            "must sum back to the TWFE coefficient it decomposes -- that is the identity that makes the "
            "decomposition meaningful. Checked directly: this implementation's weighted sum of bucket "
            "DiDs is **-10.08**, against a TWFE of **+7.00** -- the identity fails by 17 points, not a "
            "rounding gap. The approximate weighting scheme used here (documented as a simplification, "
            "not the exact variance-based Bacon weights) does not reconstruct the regression it claims to "
            "decompose, so nothing about it -- including the 47.1%/0.9% comparison-weight split -- is "
            "reported as a result. Recorded as attempted, not delivered. See "
            "`src/analysis/goodman_bacon.py`'s docstring for the full check.",
            icon="🚫",
        )

    st.subheader("Leave-one-carrier-out (sustained group)")
    loco = load_json(ANALYSIS_DIR / "leave_one_carrier_out.json")
    if loco is None:
        missing("Leave-one-carrier-out results", ANALYSIS_DIR / "leave_one_carrier_out.json")
    else:
        rows = []
        for key, r in loco.items():
            if "error" in r:
                continue
            rows.append({"specification": key, "on_impact": r["on_impact"], "peak": r["peak"],
                         "n_routes": r.get("n_routes", r.get("n_routes_remaining"))})
        st.dataframe(pd.DataFrame(rows), width='stretch', hide_index=True)
        st.caption("Same sign, similar magnitude under every single-carrier exclusion.")

    st.subheader("Entry-threshold / market-size sensitivity grid")
    grid = load_json(ANALYSIS_DIR / "threshold_grid.json")
    if grid is None:
        missing("Threshold / market-size sensitivity grid", ANALYSIS_DIR / "threshold_grid.json")
    else:
        st.dataframe(pd.DataFrame(grid), width='stretch')

    st.subheader("Sun-Abraham cross-check (sustained group)")
    sunab = load_json(ANALYSIS_DIR / "sun_abraham.json")
    if sunab is None:
        missing("Sun-Abraham results", ANALYSIS_DIR / "sun_abraham.json")
    else:
        st.caption(
            "Python's `pyfixest.did.SaturatedEventStudy` (beta) throws a `KeyError` on this "
            "panel's never-treated encoding regardless of window size -- routed through R's "
            "`fixest::sunab()` instead (the field's reference implementation), via the same "
            "`rpy2` bridge already used for the Rambachan-Roth R cross-validation."
        )
        sunab_df = pd.DataFrame(sunab["window"]).set_index("relative_period")[["sunab_ATT"]]
        cs_df = load_csv(ANALYSIS_DIR / "event_study" / "sustained_event_study.csv")
        if cs_df is not None:
            compare = sunab_df.join(
                cs_df.set_index("relative_period")[["EventAggregation_ATT"]].rename(
                    columns={"EventAggregation_ATT": "C&S_ATT"}
                ), how="outer",
            )
            st.line_chart(compare)
        else:
            st.line_chart(sunab_df)
        st.metric("Sun-Abraham peak (relative period 2)", f"{sunab.get('peak_relative_period_2'):.2f}"
                   if sunab.get("peak_relative_period_2") is not None else "n/a")
        st.caption("Closely tracks the C&S near-term path -- same sign, same shape, peak within "
                   "~$1.50 of the C&S peak.")


def view_module5() -> None:
    st.header("Module 5: extraction eval metrics")
    summary = load_json(EVAL_SUMMARY_PATH)
    if summary is None:
        missing("Eval summary", EVAL_SUMMARY_PATH)
        return

    st.caption(f"Eval set: {summary['eval_set']}")
    c1, c2 = st.columns(2)
    with c1:
        cp = summary["capacity_posture"]
        st.metric("capacity_posture accuracy", f"{100*cp['accuracy']:.1f}%",
                   f"base rate {100*cp['not_stated_base_rate']:.1f}% -- {'beats' if cp['beats_base_rate'] else 'does NOT beat'} it",
                   delta_color="normal" if cp["beats_base_rate"] else "inverse")
    with c2:
        pp = summary["pricing_posture"]
        st.metric("pricing_posture accuracy", f"{100*pp['accuracy']:.1f}%",
                   f"base rate {100*pp['not_stated_base_rate']:.1f}% -- {'beats' if pp['beats_base_rate'] else 'does NOT beat'} it",
                   delta_color="normal" if pp["beats_base_rate"] else "inverse")

    if not pp["beats_base_rate"]:
        st.error(
            "A classifier that always guessed `not_stated` would outperform the actual "
            "extraction on `pricing_posture` -- the field the intended posture-to-entry-group "
            "join depended on most. This is the single most decisive number in the whole eval."
        )

    vs = summary["verbatim_span_grounding"]
    st.subheader("Verbatim-span grounding")
    st.write(f"**{100*vs['verbatim_span_failure_rate']:.1f}% strict verbatim-span failure** "
             f"across {vs['n_documents_processed']} processed filings, of which "
             f"**{100*vs['unsupported_assertion_rate']:.1f}% are unsupported assertions**.")
    st.caption(vs["note"])

    st.subheader("Decision")
    st.write(summary["decision"])


def main() -> None:
    st.title("Competitive Entry Effects in US Domestic Aviation")
    st.caption("Results explorer, not a recommendation engine. See README for the full write-up.")
    identification_banner()

    tab1, tab2, tab3, tab4 = st.tabs(
        ["Event studies", "Group composition", "Sensitivity", "Module 5 eval"]
    )
    with tab1:
        view_event_studies()
    with tab2:
        view_group_composition()
    with tab3:
        view_sensitivity()
    with tab4:
        view_module5()


if __name__ == "__main__":
    main()
