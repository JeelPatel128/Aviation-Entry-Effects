# Competitive Entry Effects in US Domestic Aviation

This project asks whether incumbent airlines cut fares when a low-cost
carrier starts flying a route nonstop, and answers it with a staggered-
adoption difference-in-differences design (Callaway & Sant'Anna 2021)
against ten years of BTS fare, capacity, and schedule data, all modeled
in a dbt/DuckDB warehouse with 155 automated data-quality tests. The
headline finding — a real, economically large near-term fare decline
for sustained entry, peaking near $22 two quarters in — is reported in
the same breath as the evidence against it: a formal pre-trend test
that rejects flatness, and a sensitivity analysis showing the result
isn't robust to even a modest violation of the identifying assumption,
so every magnitude here is an upper bound, not a settled estimate. A
companion module tests whether carriers' SEC-filing language predicts
which entries turn out to persist, using LLM-based extraction over a
hand-labeled evaluation set — and closes on a documented negative
result: the extraction wasn't accurate enough to support the intended
join, so it isn't reported as a finding. Every number here traces to
committed, tested code; the whole pipeline reproduces end to end from
a fresh clone with one command (`python run_pipeline.py`); and a
results explorer (Streamlit) shows the evidence and its limits rather
than issuing a recommendation. See [§6](#6-reproducibility) for how to
run it and `PROGRESS.md` for the complete module-by-module status.

## 1. The question

When a low-cost carrier (LCC) starts flying a US domestic route
**nonstop**, how much do incumbent carriers' **nonstop** fares fall, how
long does the effect last, and which routes are most exposed?

This is a commercial question before it's an academic one. An airline's
network planning and revenue management teams need to decide, route by
route, whether to defend a market when a low-cost entrant shows up —
cut fares to hold share, add capacity, or concede and let the entrant
take share at the current price. That decision is currently made on
intuition and anecdote per-route. A credible, historically-estimated
answer to "how much does entry actually move incumbent fares, and does
it last" is directly useful input to that decision, even before it's
turned into a recommendation (see [§4](#4-what-the-data-does-not-support)
and [Module 6](aviation_entry_effects_build_plan.md) for why this
project stops at *evidence* and does not issue that recommendation
itself).

**Narrowed from the original framing.** The original question was "when
an LCC enters a route" without qualification. It was narrowed to
nonstop-only entry and nonstop-only fares after finding that, in the
full (nonstop + connecting) sample, an LCC could already show passengers
on a market through connecting itineraries without ever flying it
nonstop — "zero LCC passengers, then LCC passengers appear" often
reflected a routing change, not the carrier starting competitive
nonstop service. This is a narrower, more precisely defined question
than the original, and every number in this document should be read
against it: this is a study of nonstop entry and nonstop fares
specifically.

---

## 2. Headline finding

**Sustained nonstop entry by a low-cost carrier produces a real,
economically large incumbent fare decline — peaking at roughly $22
(real 2015 dollars) at two quarters post-entry, fading by two years —
but the identifying parallel-trends assumption is not established: a
formal joint test of pre-period trends rejects flatness for two of the
three entry-duration groups, and a relative-magnitudes sensitivity
analysis finds the finding is not robust even to a modest violation of
that assumption (breakdown values of 0.15–0.40 against a conventional
benchmark of 1).** The magnitude above should be read as an **upper
bound on the causal effect**, not a settled point estimate.

| | Estimate | 95% CI (approx., from reported SE) |
|---|---|---|
| On-impact effect (relative period 0) | −$10.74 | [−$16.64, −$4.84] |
| Peak effect (relative period 2) | −$22.19 | [−$29.44, −$14.95] |
| Effect at +8 quarters | −$0.43 | not distinguishable from zero |

*(These are the exact figures `run_pipeline.py` reproduces from a clean
build — confirmed identical across two independent clean rebuilds. See
[§6](#6-reproducibility) for the determinism fix and why these differ
slightly, in the third decimal of economic significance but not in
shape or conclusion, from earlier in-development figures in
`PROGRESS.md` Round 8.)*

This is not a hedge added at write-up time — it's the same conclusion
the project reached through its own robustness testing, reported in the
same terms throughout. See [§4](#4-what-the-data-does-not-support) for
the identification caveats in full, and `PROGRESS.md` (Rounds 9–14) for
every specification this survived and the two it didn't (statistical
significance under a parallel-trends violation; the Module 5 posture
join, dropped — [§4](#4-what-the-data-does-not-support)).

**What the estimate is robust to**, checked directly rather than
assumed: estimator choice (Callaway & Sant'Anna vs. Sun-Abraham via R's
`fixest::sunab()` — on-impact −$10.83 vs. C&S's −$10.74, peak −$20.75 vs.
−$22.19, same sign and shape throughout), the full entry-threshold
(250/500/1,000 passengers) × market-size-floor (500/2,500/5,000
pre-period passengers) 3×3 grid (on-impact −$6.14 to −$10.74 across all
9 combinations, every one negative), and carrier exclusion (dropping any
single designated entrant, including Frontier or Spirit, the two
carriers responsible for 91% of the clean sample — on-impact −$7.64 to
−$18.84). The near-term point estimate did not flip sign or lose its
shape under any of these, every one now backed by a committed,
re-runnable script (`src/analysis/`, see [§6](#6-reproducibility)).

---

## 3. Identification strategy

**Design: staggered-adoption difference-in-differences.** Routes are
first served nonstop by a designated LCC/ULCC (WN, NK, F9, G4, SY, MX,
B6) at different calendar quarters across 2015–2025 — a *staggered*
treatment rollout, not a single event date. Each treated route is
compared against not-yet-treated and never-treated routes using
[Callaway & Sant'Anna (2021)](https://doi.org/10.1016/j.jeconom.2020.12.001)'s
group-time ATT estimator (`differences` package), which estimates a
separate treatment effect for each (entry-cohort, calendar-quarter) cell
and aggregates them into an event-study path — the standard fix for a
problem that has a specific, checkable failure mode in this exact
setting (next paragraph).

**Why not plain two-way fixed effects (TWFE).** With staggered
adoption, canonical TWFE effectively uses *already-treated* units as
part of the control group for *later*-treated units — comparisons
[Goodman-Bacon (2021)](https://doi.org/10.1016/j.jeconom.2021.03.014)
calls "forbidden," because they can carry the wrong sign if treatment
effects change over time, which is the literature's well-established
account of why staggered-adoption TWFE can fail and part of why C&S is
this project's estimator of choice. **The plain TWFE estimate on this
data is +7.00 (SE 2.31, 95% CI [2.47, 11.53])** — the wrong sign for a
competitive-entry effect, disagreeing with the C&S sustained-group
estimate ([§2](#2-headline-finding)). **That disagreement is real and
reproducible** (`src/analysis/goodman_bacon.py::fit_twfe`, a standard,
correctly-specified regression, checked directly). **This project's own
attempt to empirically demonstrate the Goodman-Bacon mechanism behind
it is withdrawn, not reported as a result.** A Goodman-Bacon
decomposition is a weighted average of pairwise 2×2 DiD comparisons
that must reconstruct the TWFE coefficient it decomposes — that
identity is what makes the decomposition meaningful, not just a pile of
numbers. Checked directly: the weighted sum of this implementation's
comparison buckets is **−10.08**, against a TWFE of **+7.00** — a
17-point gap, not rounding noise. The approximate weighting scheme
used (`n_A × n_B × n_periods`, documented from the start as a
simplification of Bacon's exact variance-based weight) does not
preserve the identity that makes a Goodman-Bacon decomposition a
decomposition, so nothing about it — bucket magnitudes, sign story, or
the comparison-count/weight split — is reported here. **What this
leaves**: TWFE gives the wrong-signed, unreliable estimate the
literature predicts it can give under staggered adoption with
time-varying effects (this project's own effects fade from a large
near-term decline toward zero by +8 quarters, textbook conditions for
the failure Goodman-Bacon describes); C&S gives the theoretically
appropriate, directly checkable estimator for this exact setting. The
mechanism is cited to the literature, not re-derived by this project's
own empirical decomposition, which failed its own arithmetic and was
withdrawn rather than kept for the parts that happened to look right.
Separately, an earlier round of this project confirmed TWFE's headline
number only *looked* reasonable next to a full-horizon C&S average by
coincidence, not because TWFE was working correctly (full mechanism in
`PROGRESS.md`
Round 9).

**Why nonstop-only** ([§1](#1-the-question)): connecting-itinerary LCC
presence doesn't mean nonstop competitive entry: on the original,
broader sample, a real share of detected "entries" were routing changes,
not a carrier starting to fly the route.

**Why three entry-duration groups, not one pooled estimate.** Roughly a
quarter of clean entry events don't sustain minimal passenger volume
past the first year — this was confirmed to be a real, distinct
phenomenon (not thin markets: the pattern persists even in large,
well-established markets), and that "intermediate" bucket contains two
*structurally different treatment paths*, not just two subjective
labels for the same underlying pattern: entrants who return annually
(**seasonal** — the entrant is present again at relative periods 4 and
8, not just briefly at entry) and entrants who exit and stay gone
(**transient**). **The reason to split them is mechanical, not
prevalence-based**: pooling a route where the entrant comes back at +4
and +8 with one where it never returns makes the pooled relative-period
coefficient uninterpretable at exactly those periods — it isn't
measuring "the effect of entry that has faded by then" for one group
and "the effect of entry that's still fully present" for the other, it's
averaging two different treatment states at the same relative period
and calling the average a single number. That composition problem holds
regardless of how many events end up in each bucket. Confirmed directly
via each group's own entrant-presence rate, not assumed: seasonal
events run 16–25% present in off-season quarters vs. 75–93% in
on-season ones (a real oscillation, not noise) — but under the
canonical classification (below), **only 29 of 80 "intermediate"
events (36.2%) are seasonal; 51 (63.8%) show no clean seasonal pattern
and are transient by elimination.** The split does not rest on seasonal
being the dominant pattern in the intermediate bucket — it isn't — it
rests on the two treatment paths being different enough that averaging
them at relative periods 4 and 8 specifically would misrepresent both.
The three groups are estimated separately; `sustained` (160 of 319
clean events) carries the headline finding above and is entirely
unaffected by anything in this paragraph (a dbt test asserts this
exactly — see [§6](#6-reproducibility)).

**The seasonal/transient split itself was rebuilt in Round 22, and the
original justification for it is withdrawn along with the original
numbers.** The original classification claimed 69 of 80 (86%)
intermediate events were seasonal — "a coherent phenomenon, not a
residual bucket" — and that prevalence was the stated reason for
splitting at all. That script was ad hoc, never committed, and this
project's reconstruction attempts didn't reproduce the 69/80 figure (six
variants landed at 22–32/80) — so a canonical version was built as
committed, tested dbt models (`int_seasonal_classification.sql`,
`fct_entry_events_final.sql`) instead of continuing to chase an
unrecoverable number, and the canonical result is 29/80 (36.2%), not
86%. **The split survives on the mechanical argument above, which does
not depend on seasonal being the majority pattern — the original
prevalence-based justification does not survive and is not restated.**

**Seasonal's results should not be interpreted as a third estimated
finding.** 29 events, 26 routes, **5 cohort quarters against this
project's own 12-quarter floor** — a genuinely underpowered group, not
a null result. Its joint pre-trend test fails to reject (p=0.0788), and
that number reflects low power, not evidence of flat pre-trends; every
coefficient in its event study carries a standard error of $6–17,
several times the coefficient magnitudes themselves. The taxonomy (this
paragraph) and the entrant-presence oscillation (previous paragraph)
are reported descriptively because they're directly observed, sample-
size-independent facts; the *event-study coefficients* for `seasonal`
are shown in [§6](#6-reproducibility)'s results explorer for
completeness, not as a result this README asks a reader to draw a
conclusion from. `transient` (130 events, 118 routes, **12 cohort
quarters — exactly at the floor**) is on firmer footing but still
worth reading with the floor in mind.

**This grouping uses post-entry information** (does the entrant still
have volume 2–4 quarters later, and does it show a seasonal pattern in
the following 8 quarters) to classify an event, which makes it
descriptive heterogeneity by realized entry duration, not an exogenous,
pre-treatment design — stated here because it affects how the headline
finding should be read: "sustained entry produces a larger fare effect"
is a comparison across *realized* groups, not a randomized contrast on
duration itself.

---

## 4. What the data does not support

Stated here, near the top, because it changes how §2's number should be
read — not as an appendix caveat found only by a reader who gets that
far.

**The joint pre-trend test rejects flatness for at least two of the
three groups.** `sustained` keeps its proper full-covariance Wald
statistic (cross-validated by an independent multiplier bootstrap, see
`PROGRESS.md` Round 13) since it's unaffected by the Round 22
reclassification: **rejects at p=0.0108**. `seasonal` and `transient`
were redefined in Round 22 (previous paragraph), and the proper
full-covariance version of this test was never committed as reusable
code either — a further instance of the same gap, not separately
solved here. On the diagonal-covariance approximation this project's
own committed script (`event_study.py`) uses and explicitly flags as an
approximation: **transient rejects at p<0.0001**, **seasonal fails to
reject at p=0.0788** (n=26 routes, 5 cohort quarters — likely
underpowered to reject anything, not evidence of flat pre-trends).
Pre-period coefficients alternate in sign rather than drifting
monotonically in any group (4 of 12 individually significant across the
three groups, by the same diagonal-approximation standard errors) —
real, statistically detectable pre-period instability in at least two
of three groups that doesn't point in one correctable direction, not
proof of a specific bias, but also not the "no evidence of drift" story
it might be tempting to tell.

**A relative-magnitudes sensitivity analysis finds the finding is
fragile.** [Rambachan & Roth (2023)](https://doi.org/10.1093/restud/rdad018)
breakdown values — the largest post-treatment parallel-trends violation
(relative to the largest observed pre-period one) the finding survives
— cross-validated between the Python `honestdid` package and R's
reference `HonestDiD` implementation (agree to 3 significant figures):
**0.40 on-impact, 0.35 at the peak effect, 0.15 averaged over relative
periods 0–8.** All are well under the conventional benchmark of 1
(a post-period violation exactly as large as the worst pre-period one).
The multi-period average is the *least* robust of the three, not the
most — an adversarial confound has more periods to accumulate bias
against a 9-period average than against any single relative period, so
the smaller standard error from averaging doesn't buy robustness here.

**A placebo test is not a clean null.** Fake entry dates set 8 quarters
before actual entry produced significant coefficients in the run-up to
the real entry date — internally consistent with the joint pre-trend
rejection above (the same real pre-period instability, not a new
problem), but a real disagreement with what a clean placebo should show,
reported as such rather than as a footnote.

**Carrier concentration.** Frontier (F9) and Spirit (NK) account for 289
of 319 clean entry events (91%). This is effectively a study of
Frontier and Spirit nonstop entry, not LCC entry in general — the
sample cannot support carrier-specific inference for any of the other
five designated entrants individually, including Southwest (4 events).

**Module 5's intended posture-to-entry-group join was dropped.** The
build plan's original Module 5 finding — "does a carrier's *stated*
capacity/pricing posture in its SEC filings predict whether its route
entries turn out sustained vs. transient" — is not reported, because the
LLM extraction pipeline's accuracy was measured and found insufficient
to support it. On the field most central to that intended finding
(`pricing_posture`), the model scored **70.0% accuracy against an 80.0%
`not_stated` base rate** — a classifier that always guessed `not_stated`
would have scored ten points higher. This is the most decisive number
in the whole Module 5 evaluation: not "accuracy was mediocre," but
"the extraction was worse than the trivial baseline" on the field the
intended finding depended on most. `capacity_posture` (70.0% against a
46.7% base rate) does beat the trivial baseline, by a real margin, but
not one precise enough (95% CI 52.1%–83.3% on a 30-document held-out
validation) to hang a substantive claim on.

Separately, the extraction pipeline's grounding check — every field is
required to cite a verbatim span from the source filing, verified
programmatically against the exact text sent to the model — measured a
**3.1% strict verbatim-span failure rate across all 258 processed
filings, of which 0.0% are unsupported assertions: every one of the 8
rejections is a close paraphrase, at 92–100% word overlap with the
source, not a fabricated claim.** No fabrication in the corpus; the
posture-extraction shortfall above is a categorization-accuracy problem,
not a grounding problem.

Full diagnosis — a
definitional gap between the extraction prompt and the human-labeling
rubric, a few-shot ablation that made every metric *worse* (not better),
and an independent held-out validation that confirmed the fix's gains
weren't statistically distinguishable from noise — in `PROGRESS.md`
Rounds 15–20. **This is reported as Module 5's result, not as an
abandoned module**: the module's job was to determine whether this
extraction approach could support the intended join, and it did that
job correctly by determining that it could not.

---

## 5. Data lineage

dbt-modeled, staging → intermediate → marts, all against a local DuckDB
warehouse (`dbt/aviation_dev.duckdb`) — see [§6](#6-reproducibility) for
why DuckDB and not the originally-planned BigQuery.

```
staging/                              intermediate/                       marts/
  stg_db1b_market      ─┐               int_route_quarter_fares  ─┐          fct_route_quarter
  stg_db1b_coupon      ─┼─────────────▶ int_route_quarter_capacity├────────▶ fct_route_carrier_quarter
  stg_t100_segment     ─┤               int_carrier_presence      │          dim_route (+ snapshot)
  stg_otp              ─┘               int_route_characteristics─┘          dim_carrier
                                         int_nonstop_markets ─────────────▶  fct_entry_events
                                                                              int_seasonal_classification*
                                                                              fct_entry_events_final*
  seeds/
    seed_cpi_quarterly, seed_metro_collapse, seed_state_census_region
```
<sub>* mart-layer models despite the name/position — both consume
`fct_entry_events` and feed the canonical sustained/seasonal/transient
grouping, see [§3](#3-identification-strategy) and PROGRESS.md Round 22.</sub>

- **staging**: one model per BTS source table, typed and cleaned (fare
  floors, blank-code handling, engine-neutral SQL — no DuckDB-specific
  syntax, see [§6](#6-reproducibility)).
- **intermediate**: route-quarter fare and capacity aggregation, carrier
  presence panel (the basis for entry detection), route characteristics
  (distance, hub status, region), nonstop-market restriction.
- **marts**: `fct_route_quarter` and `fct_route_carrier_quarter` (the
  analysis panel's outcome variables — fares, load factor, HHI),
  `fct_entry_events` (the treatment variable — every LCC/ULCC nonstop
  entry event meeting the 500-passenger + persistence rule, with
  `duration_group` classifying the dbt-native sustained/transient/
  intermediate outcome), `fct_entry_events_final` (adds
  `duration_group_final` — sustained/seasonal/transient, the canonical
  grouping this project estimates on and reports), `dim_route`/
  `dim_carrier` (dimension tables, `dim_route` snapshotted for
  slowly-changing metro-collapse history).

**Interactive lineage graph** (not committed — regenerate locally):

```bash
cd dbt && DBT_PROFILES_DIR=. ../.venv/bin/dbt docs generate --target duckdb_dev && ../.venv/bin/dbt docs serve
```

**Automated data-quality testing**: 155 tests across the DAG (`not_null`,
a project-custom `not_blank` generic test, uniqueness, referential and
range checks, cross-source reconciliation of T-100 against FRED's
`ENPLANE` series, plus 14 new tests on the Round 22 seasonal-
classification models — including a direct assertion that the
sustained-group count is identical before and after that
reclassification) — 151 pass, 4 warn (documented, not silently
tolerated — see `PROGRESS.md`'s "unsourced-assumption audit" and the
warn-level test entries), 0 error.

---

## 6. Reproducibility

**One command:**

```bash
python3.11 -m venv .venv
./.venv/bin/pip install -r requirements.txt
python run_pipeline.py
```

`run_pipeline.py` runs ingestion (cache-first — safe to re-run, skips
anything already downloaded), `dbt build`, and Module 4's core
estimation (`src/analysis/build_panel.py` +
`src/analysis/estimate_sustained_effect.py`), reproducing the headline
sustained-group event-study coefficients and joint pre-trend test in
[§2](#2-headline-finding)/[§4](#4-what-the-data-does-not-support) end to
end from a fresh clone. **Verified**: `data/` (raw files and cache) is
gitignored and not committed; the fetch script (`src/ingest/`) is
committed; dbt seeds (3 CSVs) are committed; Module 5's eval sets and
both label sets (`eval/to_label.csv`, `eval/labeled.csv`,
`eval/holdout_to_label.csv`, `eval/holdout_labeled.csv`,
`eval/labeling_rubric.md`) are committed.

**Determinism.** `boot_iterations=0` (the `differences` package's default,
unchanged here) means the multiplier bootstrap never runs for this fit —
point estimates and analytic SEs are closed-form, not simulated, so
bootstrap seeding was never the risk. The real one, found by testing:
`build_panel.py`'s "first clean entry" selection broke ties on
`entry_quarter_index` using whatever row order DuckDB happened to
return from an un-ordered table scan — a real gap, affecting 2 of 295
treated routes (DFW↔SJU, 2023 Q2, two clean entrants in the same
quarter). Fixed with an explicit secondary sort key
(`entrant_carrier`) and explicit `ORDER BY` on every query feeding it;
verified by artificially reversing the input row order and confirming
identical output. Two independent clean rebuilds (`dbt build` from
scratch against the same cached source data) after the fix produced
**bit-identical results to six decimal places** on every coefficient
and the joint pre-trend statistic — the headline table above is what
those runs produced. It differs modestly from an earlier in-development
figure recorded in `PROGRESS.md` Round 8 (−10.92/−22.24 vs. today's
−10.74/−22.19); that figure came from an ad hoc script that was never
committed, run at an unrecorded point in a single day's mart-layer
development — its exact intra-day state isn't reconstructable, which is
precisely why every number-producing script is committed code now (see
"Design decisions that changed during the build," below). The
conclusion is unaffected either way: same sign, same shape, same
2-quarter peak, same order of magnitude.

**A second instance of the same bug class, found by the same
discipline.** `leave_one_carrier_out.py` built its route→carrier lookup
via `.to_dict()` against an `ORDER BY`-less query -- for routes with
multiple clean entrants from different carriers, this non-deterministically
kept whichever duplicate DuckDB fetched last. Caught because the
script's own output changed across runs during Round 22's work (not by
inspection — running things twice and diffing is what catches this
class of bug, and is now standard practice for every script here).
Fixed with the same tie-break pattern as `build_panel.py`.

**Full-suite determinism, not just the headline script.** Two
independent clean runs of `run_full_analysis.py` (`build_panel`,
all three canonical event studies, entrant presence, Goodman-Bacon,
leave-one-carrier-out, the threshold/market-size grid), from a fully
emptied `data/analysis/`: `diff -rq` between the two runs' complete
output directories — including the binary `module4_panel.parquet` —
produced **zero output**. Every byte of every file matched.

**What `run_pipeline.py` does not reproduce, and why:**
- **All of Module 4's robustness battery is now committed** (Goodman-
  Bacon, leave-one-carrier-out, the entry-threshold/market-size grid,
  the Rambachan-Roth breakdown values, the Sun-Abraham cross-check —
  `src/analysis/*`, see `PROGRESS.md` Rounds 21-22, "the standing rule":
  every number that appears in `PROGRESS.md` or here now has committed
  code behind it) but it's run via `run_full_analysis.py` (Rambachan-
  Roth and Sun-Abraham manually, see that script's own output) rather
  than bundled into `run_pipeline.py` — Rambachan-Roth alone takes
  several minutes (simulation-based per grid point) and Sun-Abraham
  requires R with the `fixest` package, neither of which belongs in a
  "reproduce the headline number quickly, no extra system dependencies"
  script. Sun-Abraham's Python path (`pyfixest`'s beta
  `SaturatedEventStudy`) hit a real `KeyError` bug and is routed through
  R's `fixest::sunab()` instead (the field's reference implementation,
  not a fallback of last resort) — see the Results Explorer section
  below.
- **Module 5's LLM extraction** (`src/extract/`) calls a paid API
  (Claude Haiku 4.5 via the Batch API, ~$2.09 spent total across this
  project). It is never triggered automatically. To re-run it: set
  `ANTHROPIC_API_KEY` in `.env` (never commit this file — see
  `CLAUDE.md`'s credential-handling rule) and run
  `python -m src.extract.full_run` manually. The eval **labels**
  (ground truth) are committed (`eval/*.csv`); the extraction results
  and computed scoring live in gitignored `data/cache/` and are not
  committed as raw output — but the scored **summary** is, in
  `eval/eval_summary.json` (`src/extract/eval_summary.py`), so a fresh
  clone has real Module 5 numbers without re-running the paid API.
- **`dbt docs generate`** ([§5](#5-data-lineage)) — run manually if you
  want the interactive lineage graph; not needed for the numbers to
  reproduce.

**Environment**: Python 3.11+, pinned in `requirements.txt`
(`requirements.in` is the hand-edited source list). R 4.6.1 plus a
native-dependency chain (`HonestDiD` for the Rambachan-Roth cross-
validation, `fixest` for the Sun-Abraham cross-check — neither needed
for `run_pipeline.py`) is documented in `PROGRESS.md` Round 9 and 22,
not pinned in `requirements.txt` since it's a system-level, not
pip-level, dependency. Install both with:
```r
install.packages(c("HonestDiD", "fixest"))
```

**Ingestion detail** (also runnable standalone):

```bash
./.venv/bin/python -m src.ingest.download_all --dataset all --start 2015-1 --end latest
./.venv/bin/python -m src.ingest.audit_row_counts   # row-count anomaly check
```

Cache-first, resumable, rate-limited (deliberately not optimized for
speed — BTS TranStats is a public government service with no documented
rate-limit policy). Only one instance may run at a time; a PID lock at
`data/cache/download.lock` enforces this.

⚠️ **Do not delete `data/raw/` or `data/cache/`.** Both are gitignored
and both are load-bearing: `data/raw/<dataset>/*.zip` is every BTS
source file ever downloaded, kept even after conversion to the pruned
Parquet cache used downstream, which is what makes past pruning
decisions (e.g. dropping `ItinID` from the DB1B schema for storage
budget reasons) reversible without a new network request rather than
requiring a ~14 GB re-download. `data/cache/ingestion_audit.csv` is the
only record of what was downloaded, when, with what row count, and is
itself a Module 1 acceptance-criterion input. No cleanup tooling exists
that touches either directory — confirmed by inspection, not assumption.

---

## Results explorer (Module 6)

A Streamlit app, not a recommendation engine — [§4](#4-what-the-data-does-not-support)'s
identification caveats mean the causal estimate can't support a
defend/concede tool honestly, so it doesn't try. It shows what the
committed analysis scripts have measured and nothing else: no
recommendations, no scenario sliders producing prescriptive output, and
a permanent, non-dismissible banner stating the estimate's identification
status on every tab.

**Four views**: event studies for the canonical sustained / seasonal /
transient grouping ([§3](#3-identification-strategy), Round 22) with the
cohort-count panel directly beneath every coefficient plot; group
composition (counts, cohort quarters, carrier concentration, entrant
presence rate); sensitivity (Rambachan-Roth breakdown values, the joint
pre-trend test per group, the Goodman-Bacon decomposition, the
Sun-Abraham cross-check, leave-one-carrier-out, and the entry-threshold/
market-size grid); and Module 5's eval metrics with the `not_stated`
base rate shown next to every accuracy figure.

**Run it:**

```bash
python run_full_analysis.py          # populates data/analysis/ (a few minutes --
                                      # the Rambachan-Roth step is simulation-based)
./.venv/bin/python3 -m src.analysis.sun_abraham_r  # requires R + fixest, see below
python -m src.extract.eval_summary   # only if data/cache/sec_edgar/*_results.json exists locally
./.venv/bin/streamlit run app/results_explorer.py
```

Cold start measured at 0.89s (`streamlit.testing.v1.AppTest`, well under
the 3-second acceptance criterion). Every number is read from a file
`run_full_analysis.py` (or `sun_abraham_r.py`, or `eval_summary.py`)
produces, or from a direct, non-estimated count query against the dbt
warehouse — the app does not fit any model itself. If an artifact is
missing, the relevant view says so explicitly instead of omitting the
section silently or showing a stale number.

**Sun-Abraham is delivered via R, not Python.** `pyfixest`'s
`SaturatedEventStudy` (currently in beta) throws a `KeyError` on this
panel's never-treated encoding regardless of window size — a real
package bug, reported in `PROGRESS.md` Round 21. Rather than withdraw
the cross-check, it's routed through R's `fixest::sunab()` (the field's
reference implementation) via the same `rpy2` bridge this project
already uses for the Rambachan-Roth R cross-validation
(`src/analysis/sun_abraham_r.py`) — requires R with the `fixest`
package installed, documented in [§6](#6-reproducibility) alongside the
existing R dependency.

---

## Architecture: a portable DuckDB warehouse

This project is built on **a dbt-modeled DuckDB warehouse** — staging
through marts, 16 models, the 155-test automated data-quality suite
described in [§5](#5-data-lineage), and a fully engine-neutral SQL
layer: custom macros for percentile calculations, raw-source
references, and COVID-quarter flagging, with no DuckDB-specific syntax
anywhere in the model layer. That portability is a **deliberate design
property of this codebase**, not a placeholder for an unfinished cloud
migration: the warehouse is complete, tested, and one command
(`python run_pipeline.py`) reproduces it end to end from a fresh clone,
with no cloud account, billing setup, or network service beyond BTS's
and SEC's own public data endpoints. A `bigquery` dbt target exists in
`dbt/profiles.yml` as a documented illustration of that portability (a
warehouse migration would be a target-config change, not a model
rewrite) — it is a stub with a placeholder project ID and was never
connected to a real GCP project at any point in this project's history,
which is exactly the point: the engine-neutral SQL is what was built,
and it stands on its own against a local DuckDB file today.

---

## Design decisions that changed during the build

A research project's design responding to evidence partway through is a
strength, not something to hide — the alternative is deciding everything
up front and refusing to update, which is worse. The full reasoning for
each is in `PROGRESS.md`'s amendment log; the headline changes:

- **The treatment (entry-detection) rule was revised after its own
  human-validation gate failed.** The first hand-validation round (5 of
  the first 15 sampled events) found routes with *zero pre-existing
  incumbents* qualifying as "entry" — market creation, not entry into a
  competitive market, which the estimand requires. A market-existence
  floor (≥1 pre-period incumbent, ≥500 pre-period passengers) was added
  in response, and the same 500-passenger figure was used deliberately —
  the market has to have been at least as large as the entry being
  detected.
- **The entry-duration split went from binary to three-way** after a
  seasonality diagnostic showed the "non-sustained" bucket (everything
  that didn't sustain volume) was mixing two economically distinct
  phenomena — recurring seasonal service and permanent exit — that
  produce the same *pooled* post-entry fade pattern for entirely
  different reasons. Confirmed directly via each candidate group's own
  entrant-presence rate before committing to the split, not assumed from
  the coefficient pattern alone.
- **The TWFE-vs-C&S framing was corrected mid-project, including a
  self-correction.** An early round proposed that TWFE's headline
  estimate (+7.00) looked consistent with Callaway & Sant'Anna's own
  full-horizon pooled average (+8.65) — this was tested directly and
  found to be two independently-diluted aggregates resembling each other
  coincidentally, not TWFE working correctly ([§3](#3-identification-strategy)).
  Both proposed corrections and the pushback against an incorrect one
  were treated symmetrically — verified against the data either way, not
  deferred to on request.
- **Module 5's acceptance criterion was met on 1 of 5 fields, and the
  module still closed as PASSED** — on the amended, honest terms in
  [§4](#4-what-the-data-does-not-support): the shortfall was diagnosed
  (not obscured), a real fix was attempted and independently validated
  (not declared successful on the same data that motivated it), and the
  negative result was carried to its correct conclusion (the join is
  dropped, not built on an unreliable measurement).
- **Module 6 was reframed from a recommendation engine to a results
  explorer, and built that way.** The original plan (`aviation_entry_
  effects_build_plan.md`) specified a "defend or concede" scenario tool
  driven by the Module 4 estimate. Given [§4](#4-what-the-data-does-not-support)'s
  identification caveats, a tool issuing prescriptive output on that
  basis would overclaim exactly what the rest of the project was careful
  about — the build plan's Module 6 section documents the full reframing
  and reasoning; the Results explorer section above documents what got
  built instead.
- **The original seasonal/transient classification was withdrawn and
  rebuilt as a canonical, committed model** ([§3](#3-identification-strategy),
  PROGRESS.md Round 22). It was ad hoc analysis from early in the
  project, run once, never committed — a real instance of the exact
  failure mode the "every number has committed code behind it" rule
  (Round 21) exists to prevent, caught by this project's own standing
  rule rather than left standing. Rather than keep chasing an
  unrecoverable number across further reconstruction attempts, a new
  canonical definition was built as tested dbt models on its own
  explicit reasoning, and the original figures were withdrawn outright.
  The headline finding was checked, not assumed, to be unaffected: the
  sustained group is a byte-for-byte pass-through, asserted by a dbt
  test and confirmed by an identical six-decimal-place re-run. The
  *justification* for the split was rewritten too, not just the count:
  the original case rested on seasonal being 86% of the "intermediate"
  bucket (a prevalence argument that no longer holds at 36.2%); the
  current case is mechanical — pooling a route where the entrant
  returns at relative periods 4 and 8 with one where it never returns
  makes the pooled coefficient uninterpretable at exactly those
  periods, regardless of how many events land in each bucket.
- **The Goodman-Bacon decomposition was withdrawn entirely after
  failing its own defining identity** ([§3](#3-identification-strategy)).
  A Goodman-Bacon decomposition's bucket-weighted average must
  reconstruct the TWFE coefficient it decomposes; this project's
  committed implementation's weighted sum (−10.08) did not reconstruct
  its own TWFE fit (+7.00) — a 17-point gap, checked directly rather
  than assumed to be close enough. An earlier round had kept the exact
  comparison-count and weight-share figures as "verified" while only
  flagging the per-bucket magnitudes as unreproduced; that position
  didn't survive checking the one property that makes a decomposition
  meaningful in the first place, so the whole thing — not just the
  parts that looked wrong — was withdrawn. The TWFE-vs-C&S sign
  disagreement itself is untouched: it's a real, reproducible fact
  about this data, and its explanation now comes from the Goodman-Bacon
  (2021) literature directly rather than this project's own failed
  attempt to demonstrate the mechanism empirically.

See `aviation_entry_effects_build_plan.md` for full module-by-module
scope and `PROGRESS.md` for the complete build history, every design
decision's full reasoning, and every measured number behind the ones
summarized here.

---

## Data quality notes

This project treats "not sourced" and "wrong" as different problems
that need different fixes — a judgment call, clearly labeled, is fine
to keep; a judgment call that reads like a fact is not. `PROGRESS.md`
(2026-08-06, "unsourced-assumption audit") has the full table with
origins and confidence levels for every constant, threshold, grouping,
and code list in the pipeline. The load-bearing ones:

- **DB1B's usable window ends at 2025 Q2, permanently**, not a rolling
  reporting lag — BTS discontinued the quarterly 10%-sample DB1B survey
  effective July 2025, replaced by DB1C/OD40 (monthly, 40% sample).
  Extending past 2025 Q2 needs a new DB1C ingestion path, not built.
  OTP and T-100 are unaffected (still monthly).
- **The single-carrier restriction drops rows unevenly by treatment
  status**: routes never served by a designated LCC/ULCC lose 59.3% of
  raw rows to this filter vs. 14.2% for ever-LCC-served routes (measured
  on the complete `db1b_market`). Since the never-treated control pool
  draws disproportionately from the worse-retention population, treated
  and control routes carry systematically different measurement quality
  before Module 4 estimates anything. Tested via a robustness check
  (re-estimate including interline itineraries with an allocated fare)
  rather than changed outright.
- **Metro-area collapsing**: 7 of 8 groups verified exactly against
  BTS's own `CityMarketID` field; the 8th (MIA/FLL/PBI) is supported by
  the official OMB Metropolitan Statistical Area definition (CBSA 33100)
  instead, since BTS's own grouping splits PBI out.
- **T-100 capacity figures carry real aircraft-mix noise** (45.79% of
  carrier-route-months involve more than one aircraft type) but this
  does not concentrate in designated LCC entrants specifically (legacy
  carriers show *more* churn, 2.74 vs. 1.92 distinct types on average) —
  checked directly since a treatment-correlated version of this noise
  would have mismeasured a treatment-relevant variable.
- **190 T-100 rows (0.006%) have `PASSENGERS > SEATS`; cause unknown.**
  An initial guess (mid-month aircraft swap) was tested directly and
  refuted — these rows have *below*-average aircraft churn, not above.
  Kept at warn severity; "unknown" is the accurate word, not the
  refuted guess.
- **`stg_acs_metro` (Census ACS route-characteristic controls) is not
  built.** Census ACS and BEA both require registration keys neither
  obtained during this build; blocked on the user, not attempted and
  silently dropped.
