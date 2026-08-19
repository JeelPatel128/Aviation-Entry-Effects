# Competitive Entry Effects in US Domestic Aviation

Research question: when a low-cost carrier starts flying a route
**nonstop**, how much do incumbent **nonstop** fares fall, how long does
the effect last, and which routes are most exposed?

**Narrowed 2026-08-10** from the original, broader framing ("when a
low-cost carrier enters a route"). The analysis sample is restricted to
nonstop O&D markets — see `PROGRESS.md`'s amendment log for the full
reasoning, but in short: on the full (nonstop + connecting) sample, an
LCC can already show passengers on a market through connecting itineraries
without ever flying it nonstop, so "zero LCC passengers, then LCC
passengers appear" often reflected a routing change rather than the
carrier actually starting competitive nonstop service on that O&D. This is
a narrower, more precisely defined question than the original — it is
about nonstop entry and nonstop fares specifically, not entry effects on
fares in general. Any summary of this project should say so; "entry
effects on fares" without qualification is no longer an accurate
description of what's being measured.

**Refined further, 2026-08-10** (Module 3 human-gate, second round): not
every detected entry event turns out to be the same kind of event.
Roughly a quarter of clean entry events don't sustain even minimal
passenger volume through the following year — consistent with real
airline network behavior (seasonal leisure-route launches and rapid
exits from underperforming routes), not a data or rule defect; a
market-size floor added the same round ruled out the alternative
explanation (thin/nonexistent markets), since the pattern persists even
in large, well-established markets.

**Primary grouping is three-way (2026-08-13, superseding an initial
binary split)**: **sustained** (entrant volume holds through +4
quarters), **seasonal** (~86% of the original "intermediate" residual —
entrant volume cycles on and off roughly annually, confirmed directly by
its entrant-presence rate: ~100% at entry, dropping to ~12-30% at
alternating quarters, rising again the following year — real recurring
leisure-season service, not failed entry), and **transient** (drops and
stays below threshold permanently). The binary split (sustained vs.
"non-sustained") was tried first and abandoned once the seasonality
diagnostic showed "non-sustained" was mixing two economically distinct
phenomena — pooling a route where the entrant returns every summer with
one where the entrant left for good produces a coefficient that
describes neither. Module 4 estimates all three groups separately and
reports the pooled estimate with a stated composition caveat.

**Module 4, Steps 1-4 run and reconciled 2026-08-10 to 2026-08-14:**
sustained entry produces a large, mostly-significant near-term incumbent
fare decline (peak roughly -$22 real 2015 dollars at relative period 2,
fading by relative period 8); transient shows no near-term effect and a
significant positive rebound by +4/+8 (the incumbent regaining, and
apparently overshooting, its prior pricing position once the entrant is
confirmed gone); seasonal is weak and mostly non-significant throughout,
consistent with intermittent competition producing a weaker, less
consistent response. This near-term path is corroborated by a genuinely
independent estimator (Sun & Abraham 2021, interaction-weighted, via
`pyfixest`), by leave-one-carrier-out, and by re-deriving the entry
events under four alternative entry-detection and market-size thresholds
— all reproduce the same shape. See `PROGRESS.md` Round 10 for the full
detail.

**The pooled "overall" ATT is not the headline number, and the reason
now goes further than "diluted."** It averages a cohort's entire
*observed* post-treatment history unweighted by how many periods that
is — a handful of small, early cohorts with 30+ quarters of follow-up
dominate it with a thin, later-period-positive tail. Checking directly
(Round 10 Item 1): sustained-group entrant presence holds near 100%
through relative period +4 (by construction), erodes to 72.7% by +10,
and **never again exceeds 70% for the remaining 27 quarters of observed
horizon** — from roughly +11 onward, a third to more than half of the
nominally "still treated" cells have no entrant present at all. **Those
long-horizon cells substantially do not measure the treatment's effect
at all, not merely a diluted or delayed version of it.** The near-term
(relative periods 0-8) event-study coefficients are what this project
reports as the finding.

**Pre-trends are not flat, stated precisely rather than in either
direction of overstatement.** Pre-period coefficients alternate in sign
rather than drifting monotonically in any of the three groups (6 of 12
pre-period coefficients across the three groups are individually
significant), which on its own would be consistent with pure noise
around a flat trend. **A formal joint test of each group's four
pre-period coefficients says otherwise for two of the three: it rejects
flatness for sustained (p=0.0108, the proper full-covariance analytical
test, confirmed by an independent multiplier bootstrap at p=0.016-0.019;
an earlier diagonal-covariance approximation had reported p=0.0034 —
both reject, see `PROGRESS.md` for the correction) and transient
(p<0.0001), and is borderline for seasonal (p=0.0521).**

**Three candidate explanations for the sustained-group rejection were
tested directly (2026-08-16) and none resolves it** — reported here
because a rejected explanation is still evidence, not because the
search was exhaustive:
- *Contaminated placebo, corrected.* The original placebo (fake entry 8
  quarters early, on real treated routes) is **withdrawn**: redesigned
  as a placebo on genuinely never-treated routes only (10 random draws,
  matched to the real cohort distribution), it comes back a clean null
  (0.90 significant coefficients per draw of 13, vs. 0.65 expected by
  chance; joint test rejects in only 1 of 10 draws). This does not
  rescue the identifying assumption — the real joint pre-trend test
  never depended on the placebo and is unaffected — but it does confirm
  the rejection is a feature of the data, not an estimator artifact,
  since the same estimator does not manufacture false rejections under
  a true null.
- *Anticipation.* Shifting the assumed treatment date 1 and 2 quarters
  earlier (the `differences` package has no native `anticipation`
  parameter; implemented via the standard equivalent cohort-shift
  construction) still rejects at both settings (p=0.0146, p=0.0485).
  The newly-reclassified "anticipation window" coefficients are a
  relabeling of already-reported pre-period estimates on a shifted base
  period, not a new measurement of incumbent behavior — the correct
  claim is that anticipation does not explain the rejection, not that
  it provides separate evidence about announcement-window pricing.
- *Calendar-quarter seasonality.* 59.4% of sustained entries are in Q2,
  confirmed directly. Regrouping the actual pre-period group-time ATT
  cells by calendar quarter instead of relative period produces a
  *more* dispersed pattern (spread 21.1 vs. 16.1), not a cleaner one —
  the opposite of what the seasonality-confound hypothesis predicts. No
  de-seasonalization remediation was run, since the diagnostic's own
  trigger condition wasn't met.

This is real, statistically detectable pre-period instability that does
not point in a single, correctable direction and that three specific,
plausible mechanical explanations each failed to account for — it
widens legitimate uncertainty about the parallel-trends assumption
rather than indicating a specific bias to adjust for. Full detail in
`PROGRESS.md` Round 11.

**Robustness is not established — this is the headline caveat, not an
appendix item, and the magnitude below should be read as an upper bound
on the causal effect, not a point estimate of it.** A Rambachan-Roth
(2023) relative-magnitudes sensitivity analysis, cross-validated against
R's reference `HonestDiD` implementation via `rpy2` (agrees with the
Python `honestdid` package to three significant figures), gives
breakdown values of **M̄*=0.40 (on-impact), 0.35 (peak effect, relative
period 2), and 0.15 (average over relative periods 0-8)** — all well
under the conventional M̄=1 benchmark, and **the multi-period average is
the least robust of the three, not the most**: an adversarial
parallel-trends violation has more periods to accumulate bias against a
9-period average than against any single relative period, so averaging
does not buy robustness here even though it shrinks the standard error.
**The sustained-entry finding's near-term point estimate is robust to
estimator, sample, threshold, and carrier-exclusion choice; its
statistical significance under even a modest parallel-trends violation
is not, three separate attempts to explain that away were unsuccessful,
and it should currently be read as an upper-bound estimate, not an
established causal magnitude.**

*Clarification, not a defence of the estimate:* the relative-magnitudes
bound scales to the single largest observed pre-period deviation, so
volatile pre-period coefficients mechanically depress M̄* regardless of
whether that volatility is directional drift or undirected imprecision
— both are real, distinct limitations, and the low breakdown values
should not be read as directly quantifying one specifically.

**Methodological limitation, stated here rather than at write-up time:**
sustained/transient group assignment uses *post-entry* information (does
the entrant still have volume 2-4 quarters later) — it is not an
exogenous, pre-treatment characteristic. This makes the split
**descriptive heterogeneity by realized entry duration**, not a causal
design with duration assigned independently of outcomes. Any framing of
"sustained entry produces a larger fare effect" needs to carry this
caveat: it is a comparison across two realized groups, not a randomized
or quasi-randomized contrast on duration itself.

**Carrier concentration, a headline limitation, not a footnote.**
Frontier (F9) and Spirit (NK) account for 289 of 319 clean entry events
(91%). **This is effectively a study of Frontier and Spirit nonstop
entry, not LCC entry in general.** Southwest has 4 clean events, Allegiant
2, Sun Country 1, Breeze 20 (of which 17 sustained) — the small-n
carriers are kept and their counts reported, but **the sample cannot
support carrier-specific inference for any of them individually**,
Southwest included: 4 events is not enough to say anything about "the
Southwest Effect" one way or the other.

**Module 5 (LLM extraction from SEC filings): eval scored, acceptance
criterion not met, stated plainly rather than downplayed.** 258 filings
processed on Claude Haiku 4.5; 100 hand-labeled against a written rubric
(`eval/labeling_rubric.md`). Scored on 5 fields (`capacity_posture`,
`pricing_posture`, `named_competitors`, `named_markets`,
`seasonality_language`) — **field-level precision above 85%, the build
plan's stated acceptance criterion, is met on only 1 of the 5** (named
competitors, 93.7%; the two posture fields and seasonality land in the
56-68% range).

**Read per-class recall, not accuracy — the headline number is
flattered by how common `not_stated` is.** `not_stated` makes up 34%
of `capacity_posture` labels and 45% of `pricing_posture` labels, and
the model recalls it correctly 80-88% of the time — well above every
substantive posture class. `holding_fares` recall specifically is 15%
(3 of 20 correct). A model that leaned on the base rate would already
look decent on overall accuracy without actually distinguishing the
substantive categories from each other; every accuracy number in this
project's Module 5 reporting is paired with the per-class breakdown for
exactly this reason.

**Definitional finding: two independently-written specifications of the
same categories disagree more than expected, and at least one specific
case traces directly to it.** The extraction prompt never actually
defines what `expanding`/`disciplined`/`reducing` or
`defending_share`/`holding_fares`/`matching_competitors` mean beyond the
bare enum names — no worked examples, none of the rubric's eight written
edge cases (historical-vs-forward-looking, boilerplate exclusion,
results-vs-posture, generic-business-model exclusion). Checked directly
against the confusion matrices: the disagreement isn't the clean "model
defaults everything to `not_stated`" story that hypothesis predicted —
errors split roughly evenly between defaulting to `not_stated` and
picking a *different* substantive category — but a clean example
confirms the definitional gap is doing real damage regardless. JetBlue's
2015 10-K MD&A states: *"Our objective is to optimize our fare mix to
increase our overall average fare while continuing to provide our
customers with competitive fares."* The rubric maps this to
`holding_fares` ("maintaining or raising fare levels... 'focused on
yield'"); the model extracted this exact sentence but called it
`defending_share` — a plausible read if you only have the name
"holding_fares" to go on, since it doesn't obviously suggest "raising"
fares is included. See `PROGRESS.md` Round 17 for the full side-by-side
comparison and all divergences identified.

**Ablation: few-shot examples made every metric worse, not better —
confirmed real, not an artifact, and reported as measured.** Testing
whether adding worked examples to the prompt would help found the
opposite of the usual expectation: capacity accuracy 68.0% -> 65.0% ->
63.0% (zero-shot -> few-shot -> few-shot+grounding), pricing macro F1
49.7% -> 43.5% -> 41.6%, and every other metric moved the same
direction. Verified this wasn't a scoring bug by tracing individual
documents: American Airlines' 2015 10-K states "total capacity increased
2.2%, as compared to 2013" — zero-shot correctly extracted this and
labeled `capacity_posture=expanding` (matching the ground truth);
few-shot returned an empty `verbatim_span` and `not_stated` for the
identical excerpt. The mechanism is visible in the data: `not_stated`
recall held flat or *rose* under both few-shot variants while every
substantive class's recall fell. The likely cause is one of four
synthetic few-shot examples that demonstrates the correct "nothing to
extract, even though competition is mentioned" case — plausibly
over-weighted by the model relative to how rarely that judgment call
should actually apply, teaching it to be *more* trigger-happy about
`not_stated`, not less. Most practitioners who add few-shot examples
never ablate to check whether they helped; this project did, and they
didn't. No further prompt variants were tried in search of a version
where few-shot wins.

**Collapsed-category diagnostic (Round 17) and why it wasn't the final
answer.** Given the four-way task's difficulty, four binary collapses of
the original 100 labels were computed post hoc: only one cleared 85%
precision — "did the carrier state *any* capacity posture, regardless of
direction, vs. stating none" (92.2% precision, 71.2% recall). The
initial recommendation was to proceed on that binary alone. **Overruled,
correctly**: a disclosure-propensity binary ("did the carrier say
anything") can't answer whether stated *posture* predicts entry
durability — the research question needs the direction, not just
whether something was said. The eval numbers were also judged a floor,
not a ceiling: the extraction prompt had never actually defined the
categories (bare enum names only) against a rubric with eight written
edge-case rules, so 68%/58% zero-shot accuracy was measuring an unfair
comparison as much as it was measuring the model.

**Definitions ported into the extraction prompt, verbatim, before
looking at any specific failure (Round 18).** The rubric's category
definitions and edge-case rules — including the decided calls
("we will not add capacity" is `disciplined` not `reducing`; results
are not postures; hub lists are not `named_markets`; seasonality means
service design, not demand patterns — were transcribed into the prompt
exactly as written, not rewritten or tuned against which cases had
failed. All 258 filings were reprocessed under the new prompt
(verbatim-span rejection rate 3.1%, down slightly from 3.9%; total
project spend $2.09 of $5.00). **Accuracy against the original 100 was
deliberately not recomputed** — scoring the fix on the documents that
motivated it would be circular. A fresh 30-document held-out sample
(`eval/holdout_to_label.csv`, stratified across all 7 carriers and
across 2015-2025, zero overlap with the original 100) validated it
independently instead.

**Held-out result (Round 19): a real limitation on what this
validation can show, before any accuracy number.** `capacity_posture=disciplined`
and `pricing_posture=holding_fares` — the two worst-performing classes
in the original diagnosis, and the specific class the JetBlue example
above traces to — have **zero true instances in the 30-document
held-out sample**. This validation cannot say whether the fix helped on
the failure mode that motivated it; every number below covers only the
other three-quarters of the task.

| Condition | capacity acc | pricing acc | seasonality F1 |
|---|---|---|---|
| Zero-shot, bare enums (n=100) | 68.0% | 58.0% | 53.6% |
| Zero-shot, definitions (n=30) | 70.0% | 70.0% | 42.9% |
| Few-shot examples (n=100) | 65.0% | 57.0% | 46.8% |
| Few-shot + grounding (n=100) | 63.0% | 57.0% | 44.4% |

**The definitions row is measured on a different, much smaller sample,
and its 95% confidence intervals (52.1%-83.3% for both posture fields)
comfortably contain the n=100 baseline** — the apparent gains are
suggestive, not established, and seasonality got worse (both within
noise at this sample size, reported either way). The collapsed binary
that cleared 85% precision on the original 100 (capacity: any stated
posture vs. none) does **not** clear it on held-out data either (83.3%,
95% CI 55.2%-95.3%, TP=10/FP=2 of 12 predicted-positive) — the two CIs
overlap, so the drop isn't proven real, but the fallback plan's own
validation landed under the bar it was chosen for clearing.

**Recommendation: do not proceed with the posture-to-entry-group join
on the evidence in hand.** Neither the directional posture fields nor
the collapsed binary hold up cleanly under independent validation, and
the validation that exists cannot speak to the specific failure mode
(`holding_fares`) that justified the whole prompt-fix effort. A larger
held-out sample (enough to get real `disciplined`/`holding_fares`
support) is the defensible path if the join is wanted badly enough to
be worth further spend — not a default. See `PROGRESS.md` Round 19 for
the full field-by-field results and reasoning.

**Eval validity limitation: labeler and model may have seen different
context, on a specific and identifiable subset.** The original labeling
app rendered a link to the full SEC filing next to the extracted
excerpt; the rubric doesn't restrict labeling to only the shown text.
Checked systematically, not just by inspection: of 25 cases where the
model returned a fully empty extraction (`not_stated`, empty
`verbatim_span`) against a true substantive label, checking the
*entire raw filing* (not just the excerpt given to the model) found 4
(16%) where the ground truth is not well-supported by what the model
actually received — one case where the label isn't traceable to
anything in the filing at all, two where the filing supports the label
but the relevant text falls outside this project's Competition/MD&A
section-extraction boundaries (a real, separate section-extractor
coverage gap, not fixed this round), and one resting on Item 1A
risk-factor boilerplate the rubric's own rules say shouldn't count.
**All four are Frontier filings from the same narrow window (Q1
2021-Q3 2022, the COVID-recovery period)** — a concentrated pattern,
not a diffuse one, but real. The "open full filing" link has been
removed from `eval/label_app.py`, and the held-out CSV has no
`source_url` column at all, so this specific exposure can't recur —
recorded here regardless, since it affects how much weight the original
100's numbers should carry.

See `aviation_entry_effects_build_plan.md` for full scope and
`PROGRESS.md` for build status, design decisions, and their reasoning.

## Setup

```bash
python3.11 -m venv .venv
./.venv/bin/pip install -r requirements.txt
cp .env.example .env   # fill in after a GCP project exists (see PROGRESS.md)
```

## Ingestion

```bash
./.venv/bin/python -m src.ingest.download_all --dataset all --start 2015-1 --end latest
./.venv/bin/python -m src.ingest.audit_row_counts   # row-count anomaly check
```

Cache-first, resumable, rate-limited (deliberately not optimized for
speed — see PROGRESS.md). Only one instance may run at a time; a PID lock
at `data/cache/download.lock` enforces this, not just the instruction to
launch it one way.

## ⚠️ Do not delete `data/raw/` or `data/cache/`

Both are gitignored (raw data is never committed — the fetch script is) and
both are load-bearing, not disposable scratch space:

- **`data/raw/<dataset>/*.zip`** — every BTS source file ever downloaded,
  kept even after being converted to the pruned Parquet cache used
  everywhere downstream. This is what makes every pruning decision in this
  project *reversible without a new network request*. Concretely: `ItinID`
  was dropped from the DB1B Market/Coupon Parquet schema (see PROGRESS.md,
  2026-08-06, "Reconsider dropping ItinID") specifically because it didn't
  fit the BigQuery storage budget — but that call is only cheap to revisit
  because the raw zips (which still contain `ItinID`) were never deleted.
  Reclaim this space and that reversal now requires re-downloading ~14 GB
  from BTS instead of a few minutes of local reprocessing.
- **`data/cache/ingestion_audit.csv`** — the only record of what was
  actually downloaded, when, and with what row count. It's also the input
  to the row-count anomaly check (`audit_row_counts.py`) and — going
  forward — a Module 1 acceptance criterion depends on it.
- **`data/cache/download.lock`** — self-managing (written and removed by
  the downloader itself); don't hand-delete it while a pull is running.

**No cleanup tooling exists that touches either directory.** Confirmed by
inspection, not assumption: there is no Makefile, no `clean.sh`, no cron
job, nothing in `.gitignore` that executes anything (`.gitignore` only
controls what `git add` picks up — it cannot and does not delete files).
The only thing that writes to `data/raw/` or `data/cache/` is
`src/ingest/*`, and every write in that code path is cache-first (skips
existing valid files) or additive (the audit log), never destructive. If
that ever changes, it needs to be flagged here the same way this section
itself was added.

### Reversal procedure: adding `ItinID` back

1. Edit `src/common/schemas.py`: add `"ItinID"` to `REQUIRED_COLUMNS["db1b_market"]`
   and `REQUIRED_COLUMNS["db1b_coupon"]`, and to the corresponding
   `INTEGER_COLUMNS` lists (not `FLOAT_COLUMNS`, not left to default to
   `category` — see PROGRESS.md for why: dictionary encoding measured worse
   than `Int64` for this column).
2. Delete only the derived Parquet cache, not the raw zips:
   `rm -rf data/raw/db1b_market_parquet data/raw/db1b_coupon_parquet`
3. Re-run the downloader for just those two datasets:
   `./.venv/bin/python -m src.ingest.download_all --dataset db1b_market --end latest`
   `./.venv/bin/python -m src.ingest.download_all --dataset db1b_coupon --end latest`
   Every zip is already cached, so this makes **zero new network requests**
   — it only re-reads each cached zip and re-writes its Parquet file with
   `ItinID` included. Expected runtime: CPU-bound Parquet conversion only,
   observed at a few seconds per quarter during this project's own
   development — order of 10-20 minutes for the full 2015–present window
   across both datasets, versus multiple hours to re-download from BTS.
4. Re-run `dbt build` once Module 2 exists, and re-check the BigQuery
   storage estimate in `PROGRESS.md` before loading — adding `ItinID` back
   was measured to cost ~2.73 GB against a ~2.74 GB storage margin at the
   time this was written; that margin may have moved since.

## dbt (staging layer)

```bash
cd dbt
DBT_PROFILES_DIR=. ../.venv/bin/dbt deps
DBT_PROFILES_DIR=. ../.venv/bin/dbt build --target duckdb_dev
DBT_PROFILES_DIR=. ../.venv/bin/dbt docs generate --target duckdb_dev
../.venv/bin/python funnel_report.py   # rows-in/rows-out per cleaning rule
```

Must be run from `dbt/` — DuckDB resolves `read_parquet()` paths relative
to the invoking process's cwd. `bigquery` is a stubbed target (see
`profiles.yml`), not wired up until a GCP project exists.

## Limitations

This project treats "not sourced" and "wrong" as different problems that
need different fixes — a judgment call, clearly labeled, is fine to keep;
a judgment call that reads like a fact is not. `PROGRESS.md` (2026-08-06,
"unsourced-assumption audit") has the full table with origins and
confidence levels for every constant, threshold, grouping, and code list
in the pipeline. The load-bearing ones:

- **DB1B's usable window ends at 2025 Q2, permanently**, not on a rolling
  reporting lag. BTS discontinued the quarterly 10%-sample DB1B survey
  effective July 2025, replaced by DB1C/OD40 (monthly, 40% sample) — see
  `PROGRESS.md` for the primary-source citation. Extending past 2025 Q2
  needs a new DB1C ingestion path, not yet built. OTP and T-100 are
  unaffected (still monthly).
- **DB1B Market's $50 fare floor** is DOT's own stated average-fare
  screening practice (moderate confidence — an official but informal
  citation, no primary methodology PDF found with an exact number). The
  99.5th-percentile ceiling has no BTS-specific backing either way and is
  build-plan judgment (a common trimming convention).
- **The single-carrier restriction drops rows very unevenly**, and this
  matters for the causal design specifically: routes never served by a
  designated LCC/ULCC in the study window lose 59.3% of raw rows to this
  filter, vs. 14.2% for routes that are ever LCC-served (measured on the
  complete `db1b_market`, all 42 quarters). Non-hub/non-hub routes lose
  29.7% vs. 5.7% for hub-to-hub. Since LCC entry concentrates on
  point-to-point routes and the never-treated control pool draws
  disproportionately from the worse-retention population, **treated and
  control routes carry systematically different measurement quality before
  Module 4 estimates anything.** The filter itself was not changed on this
  finding (per design decision) — it's tested instead via a Module 4
  robustness check added for this purpose: re-estimate including interline
  itineraries with an allocated fare, and check whether the headline result
  survives.
- **Metro-area collapsing**: 7 of 8 groups verified exactly against BTS's
  own `CityMarketID` field. The 8th (MIA/FLL/PBI) is *not* supported by
  BTS's internal grouping (which splits PBI out) but *is* supported by the
  official OMB Metropolitan Statistical Area definition (CBSA 33100),
  which is what it's kept on.
- **Judgment calls carried forward as judgment, not fact**: the COVID
  exclusion window's exact quarter boundaries, the designated-entrant
  carrier list, the CPI base quarter (2015 Q1), the fare-distribution
  stability test's 8-quarter/3σ window, and Module 3's (not yet built)
  500-passenger treatment threshold and T+1 persistence rule are all
  build-plan or project design decisions, not externally sourced facts.
  Flagged here specifically so none of them get mistaken for one later.
- **`stg_acs_metro` is not built.** Census ACS requires a registration key
  (confirmed directly, not assumed — the keyless endpoint returns
  `X-DataWebAPI-KeyError: 1`); BEA (GDP) needs one too. Blocked on the
  user obtaining and providing these.
- **T-100 `SEATS`/capacity figures carry real aircraft-mix noise.** 45.79%
  of carrier-route-months in the landed data involve more than one
  distinct aircraft type (measured, `PROGRESS.md` 2026-08-10). Checked
  specifically for whether this concentrates in designated LCC entrants
  (which would differentially mismeasure a treatment-relevant variable) —
  it does not: legacy carriers (AA/DL/UA) show *more* churn than entrants
  (avg 2.74 vs. 1.92 distinct types). Not a reason to demote seat-based
  capacity/load-factor to secondary outcomes — fares and passengers
  (ticket-derived) are unaffected either way.
- **190 T-100 `PASSENGERS > SEATS` rows (0.0057% of 3,362,519): cause
  unknown.** An earlier guess ("most likely a mid-month
  aircraft/configuration swap") was tested directly via the aircraft-churn
  diagnostic above and refuted — these 190 rows have *below*-average
  aircraft churn, not above, and 83% come from small regional carriers
  outside both the LCC-entrant and legacy comparison groups. No cause is
  confirmed. Kept at `warn` severity — the magnitude doesn't warrant
  further investigation, but "unknown" is the accurate word, not the
  refuted guess.
- **Module 5's carrier-posture join has no coverage for Breeze (MX).**
  Confirmed directly against SEC EDGAR (not assumed): Breeze Airways has
  no SEC filer entity at all — it remains privately held, so no 10-K or
  10-Q exists to extract a stated posture from. This affects 3 of the
  causal sample's clean-cohort entry events (2 sustained, 1
  intermediate; `entrant_carrier = 'MX'`) — a small, analytically
  negligible slice of the 319-event sample, but recorded explicitly as a
  **coverage gap in the join**, not a silent absence. Any Module 5
  analysis joining stated posture to entry-duration outcomes should
  report MX's 3 events as "posture data unavailable," not omit them from
  denominators or counts.
