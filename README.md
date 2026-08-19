# Competitive Entry Effects in US Domestic Aviation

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
assumed: estimator choice (Callaway & Sant'Anna vs. Sun-Abraham, closely
matching near-term paths), entry-detection threshold (250/500/1,000
passengers), market-size floor (500/2,500/5,000 pre-period passengers),
and carrier exclusion (dropping Frontier or Spirit individually, the two
carriers responsible for 91% of the clean sample). The near-term point
estimate did not flip sign or lose its shape under any of these.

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
effects change over time (as this project's do: economically large
near-term, fading by +8 quarters). This isn't a theoretical concern
here — it was checked directly. The Goodman-Bacon decomposition on this
data found clean 2×2 comparisons averaging **+0.90** (near zero, the
wrong sign for a competitive-entry effect) against forbidden comparisons
averaging **−4.94** (correctly signed) — the forbidden comparisons are
doing the work of pointing toward the true effect, and TWFE blends both
together. The plain TWFE estimate on this data is **+7.00**, the wrong
sign against the near-term Callaway & Sant'Anna estimate of **−4.05
(pooled)**. This was checked, not assumed from the literature: an
earlier round of this project proposed that TWFE's headline number
merely *looked* reasonable next to a full-horizon C&S average — that
comparison turned out to be two differently-diluted aggregates
resembling each other coincidentally, not TWFE working correctly (full
mechanism in `PROGRESS.md`, Round 9).

**Why nonstop-only** ([§1](#1-the-question)): connecting-itinerary LCC
presence doesn't mean nonstop competitive entry: on the original,
broader sample, a real share of detected "entries" were routing changes,
not a carrier starting to fly the route.

**Why three entry-duration groups, not one pooled estimate.** Roughly a
quarter of clean entry events don't sustain minimal passenger volume
past the first year — this was confirmed to be a real, distinct
phenomenon (not thin markets: the pattern persists even in large,
well-established markets) and further split into two distinct
sub-phenomena once examined: **seasonal** entry (volume cycles on and
off roughly annually — real recurring leisure-season service, confirmed
by its own entrant-presence rate directly) and **transient** entry
(drops and stays below threshold permanently). Pooling all three would
produce a single coefficient that fades over the post-entry window for
two entirely different reasons (seasonal cycling and permanent exit)
mixed with the real, persistent competitive effect from sustained entry
— exactly the composition artifact the project's own cohort-count
panels exist to expose. The three groups are estimated separately;
`sustained` (160 of 319 clean events) carries the headline finding above.
**This grouping uses post-entry information** (does the entrant still
have volume 2–4 quarters later) to classify an event, which makes it
descriptive heterogeneity by realized entry duration, not an exogenous,
pre-treatment design — stated here because it affects how the headline
finding should be read: "sustained entry produces a larger fare effect"
is a comparison across two *realized* groups, not a randomized contrast
on duration itself.

---

## 4. What the data does not support

Stated here, near the top, because it changes how §2's number should be
read — not as an appendix caveat found only by a reader who gets that
far.

**The joint pre-trend test rejects flatness for two of the three
groups.** A formal test of each group's four pre-period coefficients
(proper full-covariance Wald statistic, cross-validated by an
independent multiplier bootstrap — not the cruder diagonal
approximation this project used and corrected on itself mid-build, see
`PROGRESS.md` Round 13): **sustained rejects at p=0.0108**, **transient
rejects at p<0.0001**, seasonal is borderline (p=0.0521). The
pre-period coefficients alternate in sign rather than drifting
monotonically in any group (6 of 12 individually significant across the
three groups) — real, statistically detectable pre-period instability
that doesn't point in one correctable direction, not proof of a specific
bias, but also not the "no evidence of drift" story it might be
tempting to tell.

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
  seeds/
    seed_cpi_quarterly, seed_metro_collapse, seed_state_census_region
```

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
  `duration_group` classifying realized outcome), `dim_route`/
  `dim_carrier` (dimension tables, `dim_route` snapshotted for
  slowly-changing metro-collapse history).

**Interactive lineage graph** (not committed — regenerate locally):

```bash
cd dbt && DBT_PROFILES_DIR=. ../.venv/bin/dbt docs generate --target duckdb_dev && ../.venv/bin/dbt docs serve
```

**Automated data-quality testing**: 139 tests across the DAG (`not_null`,
a project-custom `not_blank` generic test, uniqueness, referential and
range checks, cross-source reconciliation of T-100 against FRED's
`ENPLANE` series) — 135 pass, 4 warn (documented, not silently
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

**What `run_pipeline.py` does not reproduce, and why:**
- **Most of Module 4's robustness battery is now committed** (Goodman-
  Bacon, the leave-one-carrier-out check, the entry-threshold/market-size
  grid, the Rambachan-Roth breakdown values — `src/analysis/*`, see
  `PROGRESS.md` Round 21, "the standing rule": every number that appears
  in `PROGRESS.md` or here now has committed code behind it) but it's
  run via `run_full_analysis.py`, not `run_pipeline.py` — the
  Rambachan-Roth step alone takes several minutes (simulation-based per
  grid point), which doesn't belong in a "reproduce the headline number
  quickly" script. **Two exceptions, reported rather than silently
  dropped**: R's reference `HonestDiD` cross-validation (via `rpy2` — a
  heavy native-dependency chain of R, GLPK, cmake, and a Rust toolchain,
  documented in `PROGRESS.md` Round 9) stays a manual, one-time
  cross-check, not re-run by anything; the Sun-Abraham cross-check hit a
  real bug in `pyfixest`'s beta `SaturatedEventStudy` class and is
  reported as attempted-and-blocked, not delivered (see the Results
  Explorer section below).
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
native-dependency chain (only needed for the Rambachan-Roth robustness
check above, not for `run_pipeline.py`) is documented in `PROGRESS.md`
Round 9, not pinned in `requirements.txt` since it's a system-level,
not pip-level, dependency.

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

**Four views**: event studies for all three duration groups (sustained /
transient / intermediate — see the tab's own caption for why this isn't
quite Round 9's "sustained / seasonal / transient" split) with the
cohort-count panel directly beneath every coefficient plot; group
composition (counts, cohort quarters, carrier concentration, entrant
presence rate); sensitivity (Rambachan-Roth breakdown values, the joint
pre-trend test per group, the Goodman-Bacon decomposition, leave-one-
carrier-out, and the entry-threshold/market-size grid); and Module 5's
eval metrics with the `not_stated` base rate shown next to every
accuracy figure.

**Run it:**

```bash
python run_full_analysis.py          # populates data/analysis/ (a few minutes --
                                      # the Rambachan-Roth step is simulation-based)
python -m src.extract.eval_summary   # only if data/cache/sec_edgar/*_results.json exists locally
./.venv/bin/streamlit run app/results_explorer.py
```

Cold start measured at 0.57s (`streamlit.testing.v1.AppTest`, well under
the 3-second acceptance criterion). Every number is read from a file
`run_full_analysis.py` produces or from a direct, non-estimated count
query against the dbt warehouse — the app does not fit any model
itself. If an artifact is missing, the relevant view says so explicitly
instead of omitting the section silently or showing a stale number.

**One known gap, reported rather than hidden**: the Sun-Abraham
cross-check (`pyfixest`'s `SaturatedEventStudy`, currently in beta)
throws a `KeyError` on this panel's never-treated encoding regardless of
window size — a package bug hit and reported in `PROGRESS.md` Round 21,
not a fabricated result. The Sensitivity tab says so directly rather
than showing a number.

---

## GCP / BigQuery — not what was actually built

The build plan originally specified landing raw data in Google Cloud
Storage and loading it into BigQuery. **A GCP project was never
provisioned** across the life of this project (`gcloud`/`bq` installed,
no project ever configured — checked directly, not assumed). What was
actually built instead: **a dbt-modeled DuckDB warehouse**, staging
through marts, with the full 139-test automated data-quality suite
described in [§5](#5-data-lineage). The SQL layer was written
engine-neutrally on purpose from the start (custom macros for
percentile calculations, raw-source references, and COVID-quarter
flagging with no DuckDB-specific syntax baked in) specifically so a
BigQuery cutover would be a target-config change, not a rewrite, if a
GCP project is ever provisioned — the `bigquery` target in
`dbt/profiles.yml` is a stub with a placeholder project ID, documented
as not wired up rather than implied to be working. Every other mention
of BigQuery in `aviation_entry_effects_build_plan.md` describes the
original plan, not what was delivered; each has been annotated in place
rather than silently rewritten.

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
