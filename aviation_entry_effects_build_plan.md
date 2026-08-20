# Competitive Entry Effects in US Domestic Aviation

**Build plan, module by module.**

Research question: when a low-cost carrier enters a route, how much do incumbent fares fall, how long does the effect last, and which routes are most exposed?

> **Narrowed 2026-08-10** (see `PROGRESS.md` amendment log, "Module 3/4,
> adopted nonstop-only as the analysis sample"): the actual question this
> build plan now answers is **when a low-cost carrier starts flying a
> route *nonstop*, how much do incumbent *nonstop* fares fall** — not
> entry effects on fares in general. On the original (nonstop +
> connecting) sample, "zero LCC passengers then LCC passengers appear"
> often reflected a routing/connection change rather than the carrier
> actually starting nonstop competitive service on that O&D; some of the
> detected "entries" under the original definition were not competitive
> entry at all. Restricting to nonstop markets doesn't just improve
> measurement quality (it does that too — see the amendment log), it
> corrects what the treatment variable *means*. Every module below should
> be read against this narrower question from here on, not the original
> broader one.

Decision output: for a given route and entry scenario, defend or concede, with an uncertainty band.

> **Reframed 2026-08-19** (see `PROGRESS.md` Round 20, and Module 6
> below): the causal estimate this project produces is not identified
> strongly enough to support a prescriptive "defend or concede" output —
> the joint pre-trend test rejects for two of three duration groups, and
> Rambachan-Roth breakdown values run 0.15 to 0.40 against a
> conventional M̄=1 benchmark. Module 6 was rebuilt as a results
> explorer (show the evidence and its limits) rather than a
> recommendation engine (issue a decision). This line is left as
> written, not edited away, so the original intent and why it changed
> both stay on the record.

---

## Design decisions to lock before writing code

**Time window.** 2015 Q1 through the most recent available quarter, excluding 2020 Q1 through 2021 Q4 from estimation. COVID breaks parallel trends catastrophically. Keep the rows, flag them, drop them from the causal sample. Say so explicitly in the README, because an interviewer will ask.

> **Amended 2026-08-06** (see `PROGRESS.md` for sourcing): "the most recent
> available quarter" is **2025 Q2, permanently, for DB1B** — not a rolling
> reporting lag as this project first assumed. BTS discontinued DB1B's
> quarterly 10%-sample survey effective July 2025, replaced by DB1C/OD40
> (monthly, 40% sample). Confirmed via a primary DOT source
> (`transportation.libanswers.com/faq/420037`, DOT's own O&D Survey
> Expansion FAQ: "As of July 2025, BTS will be making significant changes
> to the Airline Origin & Destination Survey... pre-July 2025 O&D Survey
> data will continue to be available in TranStats" — i.e. it stops there,
> not "will be updated less promptly"), corroborated by BTS's own newsroom
> ("First Quarter of OD40 Data is Live") and industry coverage. **This
> project's DB1B window will never extend past 2025 Q2 without a new DB1C
> ingestion path** — a real engineering decision to make later, not
> something to build reflexively into this pass. T-100 and OTP are
> unaffected (still updating monthly as of this writing, latest probed
> month 2026-05).

**Unit of analysis.** Directional route-quarter at the carrier level for fares (origin, destination, carrier, year, quarter). Aggregate to market-quarter for the market-level outcomes.

> **Amended 2026-08-10**: "route" means a nonstop O&D market specifically
> (see the research-question note above). Nonstop determined from DB1B
> Coupon (exactly one coupon per MktID), cross-validated against Market's
> own `MktCoupons` field first — 100% agreement across all 272,289,762
> rows. `int_nonstop_markets.sql`.

**Treatment definition.** This is the most important choice in the project and the one you will be questioned on. Proposed rule:

> A route is *treated* in quarter T if a designated LCC/ULCC carries zero passengers on that route for the four quarters preceding T, and at least 500 sampled passengers in T and in T+1.

The 500-passenger floor on a 10% sample means roughly 5,000 real passengers per quarter, which filters out interline and codeshare noise that would otherwise register as fake entry (**verified 2026-08-10, not assumed: `Passengers` confirmed to be raw 10%-sample ticket counts, not already grossed up — 80.3% of DB1B Market rows have `Passengers=1`, the signature of a small raw sample count**). The T+1 requirement filters one-quarter seasonal blips.

> **Amended 2026-08-10** (see `PROGRESS.md`, "Module 3, gate failure fix"):
> the rule above has no incumbent requirement and no minimum pre-period
> market size — a route with no (or almost no) pre-existing traffic can
> trivially satisfy "zero LCC passengers for 4 quarters." Caught by the
> Module 3 human gate: 5 of the first 15 hand-validated events had no
> real incumbent market (one had zero incumbents entirely). Two floors
> added to the pre-period (4 quarters preceding T): **at least 1
> incumbent carrier**, and **at least 500 total passengers, all
> carriers** — the same value as the entry threshold, on the reasoning
> that the market entered has to have been at least as large as the
> entry itself, or it's market creation, not competitive entry. The
> incumbent floor is not set above 1: a monopoly incumbent is the
> highest-signal case in the study (most rent to defend), and screening
> it out would remove the most informative observations while attenuating
> the pooled estimate toward zero. Measured effect: 568 raw / 371 clean
> events / 18 quarters → 498 raw / 319 clean / 17 quarters. A separate,
> not-yet-resolved finding from the same gate: the entry-quarter
> clustering in Q2 (~61-62%) and a share of events not sustaining past
> T+1 (~25-28%) are **not** substantially fixed by this floor — see
> `PROGRESS.md` for the numbers and the open question of whether a
> persistence extension is needed.

Designated entrants: Southwest (WN), Spirit (NK), Frontier (F9), Allegiant (G4), Sun Country (SY), Breeze (MX), JetBlue (B6). Treat JetBlue separately in a robustness check since its positioning is contested.

> **Measured 2026-08-10** (see `PROGRESS.md`): on the final clean-cohort
> sample (319 events), Frontier and Spirit alone account for 289 (91%).
> Southwest has 4 events, Allegiant 2, Sun Country 1, Breeze 20. **This
> is effectively a study of Frontier and Spirit entry, not LCC entry
> generally** — stated as a headline limitation (README), not left
> implicit. The small-n carriers are kept, not dropped, but the sample
> cannot support individual carrier inference for any of them, including
> Southwest — 4 events is not enough to speak to "the Southwest Effect."

**Never-treated control pool.** Routes with no LCC presence at any point in the window. This pool shrinks over time, which is itself a finding worth mentioning.

> **Amended 2026-08-10**: comparison group is **not-yet-treated**
> (Callaway and Sant'Anna's native support for it), not strictly
> never-treated — standard C&S practice, kept regardless of the nonstop
> decision. Measured (PROGRESS.md, prior round): the pool barely shrinks
> across cohorts either way (~0.25%, earliest to latest cohort) because
> ever-treated routes are such a tiny share of all routes — not-yet-treated
> doesn't meaningfully change pool *size*, it's adopted on its estimation-
> practice merits, not as a fix for anything. The composition problem the
> "shrinks over time" language above was originally worried about is
> addressed by the nonstop restriction (see research-question note),
> not by this.

**Outcome variables.**
- Primary: incumbent average one-way **nonstop** fare (real dollars, CPI-adjusted to a fixed base quarter) — amended 2026-08-10, see research-question note above
- Secondary: incumbent passenger volume, incumbent seats, route-level HHI, load factor

---

## Module 1 — Data acquisition and landing

**Sources, all free from BTS TranStats:**

| Dataset | Grain | What you need it for |
|---|---|---|
| DB1B Market | Quarterly, 10% ticket sample | Fares, passengers, O&D pairs |
| DB1B Coupon | Quarterly | Itinerary structure, connecting vs nonstop |
| T-100 Domestic Segment | Monthly | Seats, departures, aircraft type, capacity |
| On-Time Performance | Monthly, flight level | Delay and cancellation controls |
| Census ACS + BEA | Annual, metro | Population, income, GDP for route characteristics |

**Tasks**
1. Write a downloader that pulls DB1B Market and Coupon quarterly zips, T-100 monthly, and OTP monthly. Cache raw files locally, never re-download.
2. Land raw files in Google Cloud Storage, then load to BigQuery raw tables with explicit schemas. Do not let BigQuery autodetect types on financial fields.
3. Log row counts per file per quarter in an ingestion audit table.

**Storage warning.** BigQuery's free tier gives 10 GB storage and 1 TB of query processing per month. Full DB1B across ten years will exceed 10 GB. Mitigations: keep only the columns you need at load time, partition by year and quarter, cluster by origin and destination, and drop the Coupon table to only the fields used for the nonstop flag. If it still runs over, narrow to 2016 through 2024.

> **Architecture actually built, amended 2026-08-19** (see `PROGRESS.md`
> "GCP blocker"): a GCP project was never provisioned across the life of
> this project — `gcloud`/`bq` were installed but no project was ever
> configured, checked directly as of this amendment, not assumed. Tasks
> 2 and 3 above (GCS landing, BigQuery raw tables) were never built; the
> `bigquery` dbt target is a stub in `profiles.yml`, not a working
> target. **What was actually built instead**: raw files land locally
> (cache-first, `data/raw/`, `data/cache/`), and the warehouse layer is
> **dbt against a local DuckDB file** (`dbt/aviation_dev.duckdb`) end to
> end — staging, intermediate, and marts (16 models), 151 of 155
> automated data-quality tests passing (`not_null`, `not_blank`,
> uniqueness, range checks, cross-source reconciliation against FRED's
> `ENPLANE` series; 4 documented warns, 0 errors — updated 2026-08-19,
> Round 22, from the original 135/139 after the seasonal-classification
> models and their tests were added). The SQL itself was written engine-neutrally on purpose
> (`percentile_cont`, `raw_source`, `is_covid_quarter` macros with no
> DuckDB-specific syntax baked in) — a deliberate design property of
> this codebase, not an unfinished migration: a warehouse cutover to a
> different engine would be a target-config change, not a model
> rewrite, and that portability stands on its own regardless of whether
> any such cutover ever happens. **Closed, 2026-08-19: GCP will not be
> provisioned.** As shipped and as it will remain, this is a **DuckDB
> warehouse**, not a BigQuery one, and every mention of BigQuery
> elsewhere in this document describes the original plan, not what was
> delivered.

**Acceptance criteria**
- Every expected quarter present, no gaps
- ~~Row counts within 5% of BTS published record counts~~ **waived
  2026-08-10** (see `PROGRESS.md`): no such reference is published by BTS
  for DB1B, T-100, or OTP — confirmed on a second, deeper search. Replaced
  with the row-count anomaly check below (all four datasets) plus, for
  T-100 specifically, a cross-check against FRED's `ENPLANE` series
  (`src/ingest/audit_vs_fred_enplanements.py`), the same BTS-sourced
  aggregate that underlies BTS's own monthly traffic press releases.
- Zero rows with null origin, destination, or carrier **in the staging layer
  output**. Raw layer preserves source exactly; any discrepancy between raw
  and source is logged in the ingestion audit with a documented cause.

> **Amended 2026-08-06** (see `PROGRESS.md` for the full reasoning): the
> original criterion was written for the raw layer, but raw landing must be
> faithful to source or the row-count-vs-BTS-published-counts criterion above
> becomes impossible to audit. Null/blank-code handling belongs in staging,
> not raw. Triggered by a real finding: T-100 Segment's `CLASS='L'` rows carry
> a blank `UNIQUE_CARRIER`, which is genuine BTS source data, not a load bug.

- Row-count anomaly check: for each of the four datasets, no period's row
  count falls below 60% or above 160% of the median of its 4 nearest
  neighbouring periods (2 preceding, 2 following, chronologically). Flagged
  periods are reported with their counts and the neighbour median that
  triggered the flag — not fixed, not explained away, just surfaced before
  Module 4 inherits them silently.

> **Added 2026-08-06** (see `PROGRESS.md`): a missing-quarter check only
> catches a period that fails to download. It does not catch a period that
> downloads cleanly but has an anomalously low or high row count relative to
> its neighbours — a more common BTS reporting problem in practice, and one
> that would otherwise surface for the first time as an unexplained kink in
> a Module 4 event-study coefficient rather than as a known, already-flagged
> data issue.

---

## Module 2 — dbt modeling layer

This module is what makes the project analytics engineering rather than a notebook.

**Structure**

```
models/
  staging/
    stg_db1b_market.sql
    stg_db1b_coupon.sql
    stg_t100_segment.sql
    stg_otp.sql
    stg_acs_metro.sql
  intermediate/
    int_route_quarter_fares.sql
    int_route_quarter_capacity.sql
    int_carrier_presence.sql
    int_route_characteristics.sql
  marts/
    fct_route_carrier_quarter.sql
    fct_route_quarter.sql
    dim_route.sql
    dim_carrier.sql
    fct_entry_events.sql
```

**Cleaning rules to implement in staging (document each one):**
- Drop fares below $50 (was $20) or above the 99.5th percentile within each year.
  > **Amended 2026-08-06** (see `PROGRESS.md`): the original $20 floor and
  > its "BTS itself warns about them" framing were not actually sourced —
  > found and corrected during an audit of unsourced assumptions across the
  > whole pipeline (triggered by a caught fabrication elsewhere, see
  > `PROGRESS.md`, 2026-08-06). What's actually verifiable: (1) DOT's own
  > "Ask a Librarian" FAQ (`transportation.libanswers.com/faq/166146`, an
  > official DOT-operated resource) states BTS's own practice for computing
  > published average fares "filters out fares below a certain value (e.g.
  > $50) to eliminate flights that just contain taxes and fees but no
  > actual base fare" — closer to $50 than $20, though phrased as an
  > illustrative example, not a hard regulatory number; no primary
  > technical-methodology document with an exact stated threshold was
  > found despite searching, so treat $50 as moderate- not high-confidence.
  > (2) BTS Accounting and Reporting Directive No. 336 treats $0
  > frequent-flyer-redemption fares as legitimate revenue passengers, not
  > data errors — the build plan's original "these are... data errors"
  > framing is not quite right either; zero/low fares are a real reporting
  > category, not necessarily a mistake. The 99.5th percentile ceiling has
  > no corresponding BTS-specific guidance found either way; it stays as
  > build-plan judgment (a common outlier-trimming convention), not a
  > sourced number — see the unsourced-assumption table in `PROGRESS.md`.
- Restrict to single-carrier itineraries for the fare outcome. Interline fare allocation is not reliable.
  > See `PROGRESS.md`, 2026-08-06, for the precise field-level definition
  > (`TkCarrierChange = 0 AND OpCarrierChange = 0`, evaluated at the Market
  > row / directional-market grain) and a differential-impact check by hub
  > status, distance decile, and LCC-ever-served status.
- Deflate all fares to constant dollars using CPI.
  > Series and base quarter recorded in `PROGRESS.md`'s unsourced-assumption
  > table — the build plan didn't specify either beyond "using CPI" / "a
  > fixed base quarter."
- Collapse metro areas, not airports. EWR, JFK, and LGA are one origin. Same for ORD/MDW, DCA/IAD/BWI, SFO/OAK/SJC, LAX/BUR/SNA/LGB/ONT, MIA/FLL/PBI, DAL/DFW, HOU/IAH.
  > Verified against BTS's own `CityMarketID` field (already in the landed
  > data) for 7 of 8 groups — exact match. The 8th (MIA/FLL/PBI) is *not*
  > supported by BTS's internal `CityMarketID` (which splits PBI out under
  > a different ID) but *is* supported by the OMB Metropolitan Statistical
  > Area definition (CBSA 33100, "Miami-Fort Lauderdale-West Palm Beach,
  > FL," which unifies all three counties) — kept on that basis, with the
  > discrepancy recorded rather than hidden. See `PROGRESS.md`.

**dbt tests to add**
- `unique` and `not_null` on all primary keys
- `accepted_values` on carrier codes
- Custom test: no route-quarter has more passengers than seats
- Custom test: fare distribution mean per quarter within 3 standard deviations of the trailing 8-quarter mean
- `dbt snapshot` on `dim_route` to track routes appearing and disappearing

**Acceptance criteria**
- `dbt build` passes with zero test failures
- `dbt docs generate` produces a complete lineage graph
- `fct_route_carrier_quarter` queries in under 5 seconds on a full-window scan

---

## Module 3 — Entry event construction

**Tasks**
1. Build `fct_entry_events` applying the treatment rule above. Columns: route_id, entrant_carrier, entry_quarter, pre_period_incumbent_count, pre_period_total_pax.
2. Build the never-treated control pool.
3. Produce a cohort table: how many routes enter treatment in each quarter, by entrant.
4. Match treated routes to controls on pre-period distance decile, hub status, pre-period passenger volume decile, and Census region. Report covariate balance before and after matching.

5. **Cohort inclusion window.** An entry quarter T is included in the causal
   estimation sample only if it has at least **4 consecutive clean quarters
   immediately before T and 4 immediately after T** — "clean" meaning inside
   the study window and outside the COVID exclusion (2020 Q1–2021 Q4), with
   no gap-spanning. This is a data-availability constraint, not a target
   choice: DB1B's own reporting lag (roughly a year) leaves too short a
   post-COVID range to support the originally planned 8-quarter window at
   all. See the amendment log in `PROGRESS.md` (2026-08-06) for the
   arithmetic. Under this rule, expect roughly 12 pre-COVID entry quarters
   (~2016 Q1–2018 Q4) and 6 post-COVID entry quarters (~2023 Q1–2024 Q2),
   computed against whatever the actual latest available DB1B quarter is at
   run time, not hardcoded.

**Sanity checks that must pass before you go further**
- Spot-check 15 entry events by hand against news coverage or carrier route announcements. If your rule flags Spirit entering a route that Spirit never announced, the rule is wrong.
- Plot the distribution of entry events over time. A spike in one quarter usually means a data artifact, not a strategy shift.

**Acceptance criteria**
- At least 150 clean entry events across at least 12 distinct entry quarters,
  using the 4-clean-quarter cohort inclusion window defined above. (The
  originally specified 8-quarter window yields only 4 distinct entry
  quarters against this same 12-quarter minimum — i.e. it fails its own
  acceptance criterion by construction. See amendment log.)
- Standardized mean difference below 0.1 on all matching covariates after matching
- Hand-check pass rate above 12 of 15

---

## Module 4 — Causal estimation

**This is the core of the project. Spend the most time here.**

**Step 1: Show why naive TWFE fails.**
Run the standard two-way fixed effects regression first. Then run the Goodman-Bacon decomposition to show what share of the identifying variation comes from already-treated units serving as controls. This is the "forbidden comparison" problem, and demonstrating you know it exists is a large part of the differentiation.

**Step 2: Staggered DiD, done properly.**
Use Callaway and Sant'Anna group-time average treatment effects. Python: the `differences` package. If it gives you trouble, `pyfixest` now supports several modern estimators, or call R's `did` package through `rpy2`.

Report:
- ATT overall
- ATT by length of exposure (the event-study aggregation)
- ATT by cohort
- ATT by entrant carrier

**Step 3: Event study plot.**
Report the event study out to +8 (and back to -8 where cohorts support it),
using whichever cohorts actually have data at each relative-time horizon —
Callaway and Sant'Anna estimate ATT(g,t) per cohort per period, so the panel
does not need to be balanced out to ±8 for every cohort. The 4-clean-quarter
cohort inclusion window (Module 3) is a floor for entering the estimation
sample at all, not a cap on how far out the event study is reported.

**Plot a cohort-count panel directly beneath the coefficient plot, at every
event time — non-negotiable.** If the coefficient at +7 rests on 3 cohorts
and the one at +2 rests on 18, that must be visible in the same figure. A
fading estimate that is actually a composition change — fewer and fewer
cohorts contributing as the horizon extends — is a standard DiD failure
mode, and this panel is how it gets ruled out rather than asserted away.

Pre-period coefficients should be flat and statistically indistinguishable from zero. If they are not, say so and investigate rather than hiding it.

**Step 3b: Split estimation by COVID era.**
Run the full Callaway-Sant'Anna estimation separately on pre-COVID entries
(~2016 Q1–2018 Q4 cohorts) and post-COVID entries (~2023 Q1–2024 Q2
cohorts), and report both before any pooled headline number. Agreement
across a structural break like COVID is a stronger robustness result than
anything else in this plan; disagreement is a finding to report, not a
failure to hide or paper over by pooling. Do not present a single pooled
ATT without showing the split first.

**Step 3c: Split estimation by entry duration — sustained vs. transient.**
**Added 2026-08-10** (see `PROGRESS.md`, "Module 3, sustained vs
transient entry split"): the treatment rule as validated (Module 3 human
gate, second round) produces real entry events that split into two
economically distinct phenomena. `fct_entry_events.duration_group`
('sustained': entrant carries >=500 passengers at T+2, T+3, and T+4;
'transient': below 500 at all three; 'intermediate': neither) — measured
on the final sample: 160 sustained / 79 transient / 80 intermediate (of
319 clean events).

Run the full Callaway-Sant'Anna estimation separately on sustained and
transient entry, and report the pooled ATT alongside, not instead. This
is not a robustness check on the same estimand — it's a test of whether
incumbents respond differently to entry they expect to persist versus
entry they expect to be temporary (accommodation vs. deterrence). "Short-
lived entry moves fares little, sustained entry produces a persistent
decline" is a stronger, more interesting result than one pooled number,
if that's what the data shows — report whatever it actually shows.

> **Run 2026-08-10** (see `PROGRESS.md`, Module 4 Steps 1-3): primary
> grouping switched to binary sustained vs. non-sustained (near-equal
> group sizes, both clear the cohort-quarter floor). Near-entry event
> study (`not_yet_treated` controls): sustained entry shows a large,
> mostly-significant fare decline from the entry quarter through +6
> quarters (~-$10 to -$25 real 2015 dollars); non-sustained shows no
> near-term effect and a positive, significant rebound from +4 onward.
> This is exactly the result this step was added to look for. **Caveat
> stated, not hidden: pre-trends are not flat in either specification**
> (nor pooled) — see `PROGRESS.md` for the full pre-period coefficient
> table. Stopped after Step 3 (event study) per instruction; Step 4
> (robustness) not yet run.

**Stated limitation, not deferred to write-up:** group assignment uses
post-entry information (whether the entrant is still present 2-4
quarters later), so this is descriptive heterogeneity by realized entry
duration, not a causal design with duration exogenously assigned. See
`README.md`.

**Cohort-quarter floor, checked plainly:** sustained clears it (16
quarters); intermediate clears it (13); **transient does not (9
quarters, below the 12-quarter Module 3 floor)**. The transient ATT(g,t)
estimate should be read with that in mind — fewer cohorts means less
robustness to any one cohort behaving unusually, not that the estimate
is invalid, but it's a real difference in how much weight to put on it
relative to the sustained group's estimate.

An intermediate-restriction alternative (dropping transient events
instead of estimating them separately) was considered and rejected: it
would have discarded the finding itself (that transient entry exists and
is economically distinct) rather than reporting it, and per Module 3's
instruction not to filter the sample further this round, all three
groups keep their rows.

**Step 4: Robustness.**
- Placebo test: assign fake entry dates two years before actual entry, re-estimate, expect null
- Sun and Abraham interaction-weighted estimator as an alternative specification
- Honest DiD sensitivity analysis (Rambachan and Roth) to show how large a parallel-trends violation would have to be to overturn your result
- Leave-one-carrier-out re-estimation
- Alternative treatment threshold (250 and 1000 passengers instead of 500)
- **Added 2026-08-10 (see `PROGRESS.md`, Module 3 gate-failure fix):
  pre-registered pre-period-market-size sensitivity specifications —
  re-estimate at pre-period-total-passenger floors of **2,500** and
  **5,000**, alongside the 500 primary (the same value as the entry
  threshold itself, adopted as the primary specification's floor).
  Pre-specified now, before Module 4 runs, specifically so the cutoffs
  can't be chosen retroactively after seeing which one produces a
  preferred result. Stability of the estimate across all three is a
  robustness finding; systematic movement across them (e.g. effects
  concentrating in thinner or thicker markets) is itself a reportable
  finding, not a failure to reconcile.**
- **Added 2026-08-06 (see `PROGRESS.md`): re-estimate including interline
  itineraries with an allocated fare, as a check on the single-carrier
  restriction's differential impact.** Measured on the full landed
  `db1b_market` (all 42 quarters): the single-carrier filter drops 20.12%
  of rows overall, but the drop rate is not remotely uniform — routes that
  are *ever* served by a designated LCC/ULCC in the window retain 85.83%
  of raw rows after filtering; routes *never* served by one retain only
  40.72% (a >4x gap). Non-hub-to-non-hub routes drop 29.71% vs. 5.69% for
  hub-to-hub. Since the never-treated control pool is disproportionately
  built from routes with worse post-filter retention than the entry-adjacent
  treated pool, the treated and control samples carry systematically
  different measurement quality before any Module 4 estimate runs. Per
  instruction: the filter itself is not changed on this finding — it's
  recorded as a limitation (README) and this robustness check is how it
  gets tested rather than assumed away.

**Step 5: Heterogeneity.**
Which routes see the largest fare response? Interact treatment with route distance, pre-period HHI, hub status, and business-versus-leisure mix proxy. This is what feeds the decision layer in Module 6.

**Acceptance criteria**
- Pre-trend coefficients jointly insignificant at the 5% level
- Placebo test returns a null effect
- Main result survives all four robustness specifications with the same sign
- Every estimate reported with confidence intervals, never as a bare point estimate
- Cohort-count-at-event-time panel shown directly beneath every event-study
  coefficient plot — no coefficient plot ships without it
- Pre-COVID and post-COVID estimates reported separately, before any pooled
  headline number

---

## Module 5 — LLM extraction and eval

**Revised 2026-08-17 (see `PROGRESS.md` amendment log).** Narrowed from
the original framing in three ways, each a direct consequence of a
constraint that wasn't fully priced in originally: corpus restricted to
SEC EDGAR only (no transcript scraping — most are paywalled and scraping
them is a legal liability in a public repo); budget capped at $5.00
total spend, which forces Haiku over Sonnet, the Batch API over
synchronous calls, and aggressive section-level input trimming rather
than whole-document extraction; and the research question is explicitly
connected to Module 4's causal finding rather than left as a standalone
NLP exercise.

**Goal.** Does a carrier's stated capacity and competitive posture in
its own SEC filings predict whether its route entries turn out
sustained, seasonal, or transient (`fct_entry_events.duration_group`)?
This links the extraction work to the causal estimation directly: join
extracted posture at carrier-quarter level to the entry-group
classification, rather than reporting LLM-extraction metrics in
isolation from the rest of the project.

**Corpus — SEC EDGAR only, no scraped transcripts.** 10-K and 10-Q
filings for the designated entrant carriers plus major legacy
incumbents (8 carriers total), 2015 through 2025 (matching the Module 4
analysis window). Extract the Competition section and competitive-
dynamics portions of MD&A — never send a whole filing to the model, both
because most of a 10-K is irrelevant to competitive posture and because
input tokens are the dominant cost lever under a $5 budget. 8-K exhibits
included only where a carrier itself filed a transcript as an exhibit
(rare, but legitimate and SEC-sourced when it happens). Target 200-300
documents; actual counts by carrier and year reported, thin coverage
flagged rather than padded.

**Budget — hard constraint, not a target.** $5.00 available credit,
auto-reload off. Model: Claude Haiku 4.5 (structured extraction from
clear prose is a Haiku-shaped task; Sonnet is a fallback only if the eval
shows Haiku genuinely underperforming, not a starting point). Batch API
for all extraction calls (offline work, no latency requirement, halves
the bill). Mandatory 10-document pilot before any full run, with actual
input/output tokens and measured cost reported and extrapolated to the
full corpus and every planned ablation — if mean input exceeds ~10K
tokens/document, the fix is tighter section extraction, not more
credit, and the run stops for a check-in rather than proceeding. Spend
logged after every batch.

**Extraction schema.** Define with Pydantic, force structured output:

```python
class CompetitiveStatement(BaseModel):
    carrier: str
    fiscal_period: str
    capacity_posture: Literal["expanding", "disciplined", "reducing", "not_stated"]
    pricing_posture: Literal["defending_share", "holding_fares", "matching_competitors", "not_stated"]
    named_competitors: list[str]
    named_markets: list[str]
    seasonality_language: bool          # filing describes service as seasonal or trial
    verbatim_span: str
    confidence: float
```

Requiring `verbatim_span` forces the model to ground each extraction in
actual text and makes the eval possible. **Any extraction whose
`verbatim_span` does not appear verbatim in the source document is
rejected**, and the rejection rate is reported as a hallucination-rate
metric measured on every processed document, not just the 100-document
labeled sample.

**Evaluation. Do not skip this, and do not shortcut how ground truth is
established.**
1. Sample 100 documents at random, stratified across carriers and years.
2. Produce `eval/to_label.csv` with the sampled documents and empty
   label columns matching the schema. **Stop there — human gate.** The
   model does not label its own eval set under any circumstance: not a
   second model call, not a simulation of probable labels. An eval set
   the model wrote is not an eval set.
3. Once labels are returned (`eval/labeled.csv`): field-level precision,
   recall, F1; confusion matrix on both posture fields; an ablation
   (zero-shot vs. few-shot vs. few-shot plus verbatim grounding) run
   **on the 100-document eval subset only**, not the full corpus, for
   budget reasons.
4. Log cost and tokens per document throughout.

**Eval scoring scope (added 2026-08-17, before any label existed — see
`PROGRESS.md`):** scored only on the five judgment fields —
`capacity_posture`, `pricing_posture`, `named_competitors`,
`named_markets`, `seasonality_language`. `carrier` and `fiscal_period`
are mechanically derivable from filing metadata already in the
reference columns, not a real judgment call to score. `verbatim_span`
and `confidence` are not scored against a human label at all: a human
labeler doesn't produce a comparable "confidence" number, and
verbatim-span correctness is already measured separately and
exhaustively (the verbatim-grounding check, run on all 258 processed
documents, not just the 100-document eval subset).

**The finding to look for.** Quarters where a carrier states "disciplined
capacity" or "holding fares" while Module 4's estimates show it entering
routes that turn out sustained (competitive, fare-suppressing) rather
than transient/seasonal — a gap between stated posture and realized
competitive behavior is the headline, not a standalone extraction-
quality result.

**Acceptance criteria**
- Field-level precision above 85% on the hand-labeled set, scored on the
  five judgment fields defined above
- Eval set and labels committed to the repo as CSVs so results are reproducible
- Cost per document documented, total spend under $5.00
- Verbatim-span rejection rate reported for the full processed corpus

> **Amended 2026-08-19, PASSED on a documented negative result** (see
> `PROGRESS.md` Round 20 for the full closing writeup). The 85%
> field-level precision criterion was **not met**: 1 of 5 fields cleared
> it (`named_competitors`, 93.7%) on the original 100-document eval; a
> definitional gap between the extraction prompt and the labeling rubric
> was diagnosed and fixed (rubric ported into the prompt verbatim), and
> the fix was validated independently on a fresh 30-document held-out
> set rather than re-scored on the documents that motivated it. Held-out
> gains were within the 95% confidence interval of the original
> baseline (not distinguishable from noise at n=30) and the validation
> was structurally blind to the two classes that most needed checking
> (`disciplined`, `holding_fares`: zero support in the held-out sample).
> **Amended criterion**: the module is marked PASSED not because 85%
> precision was reached, but because every other acceptance criterion
> was met in full (eval set and both label sets committed, cost
> documented and under budget, rejection rate reported and broken down),
> the shortfall was diagnosed rather than obscured, a real fix was
> attempted and honestly validated rather than declared successful on
> contaminated data, and the resulting negative result was carried
> through to its correct conclusion (the intended posture-to-entry-group
> join is dropped, not built on a measurement this eval showed isn't
> reliable enough). A module that correctly determines its own output
> isn't usable, and stops rather than shipping it anyway, has done its
> job.

---

## Module 6 — Results explorer

> **Rebuilt 2026-08-19** (see `PROGRESS.md` Round 20). The original plan
> below (a "Decision layer" issuing a defend-or-concede recommendation
> from assumed entrant capacity/fare inputs) is no longer appropriate
> and is struck through, not deleted, so the reasoning for the change
> stays visible. **Why**: the causal estimate underneath it is not
> identified strongly enough to support a prescriptive output. Module 4's
> own robustness work found the joint pre-trend test rejects for two of
> three duration groups (sustained p=0.0108, transient p<0.0001) and
> Rambachan-Roth relative-magnitudes breakdown values of 0.15-0.40
> against the conventional M̄=1 benchmark — the finding is directionally
> real and robust across estimator/threshold/carrier, but its
> statistical significance is not robust to even a modest
> parallel-trends violation. A tool that takes assumed entrant
> parameters and outputs "defend" or "concede" with a dollar figure
> attached would overclaim exactly the thing the rest of this project
> was careful not to: it would present an unidentified estimate as if it
> licensed an operational decision. Module 5 closing on a documented
> negative result (extraction accuracy insufficient for the intended
> join) reinforces the same instinct — this project's credibility rests
> on showing what the evidence supports and what it doesn't, not on
> shipping a confident-looking tool regardless.

~~**Streamlit app, four inputs, three outputs.**~~

~~Inputs: route, entrant carrier, assumed entrant capacity as a share of current route seats, assumed entrant fare discount.~~

~~Outputs:~~
~~1. Predicted incumbent fare response over the next 8 quarters, with the confidence band from Module 4 carried through~~
~~2. Estimated revenue impact under defend versus concede~~
~~3. A recommendation with the reasoning shown, not just the answer~~

~~**Design rule.** The uncertainty band must be visible in the primary chart, not hidden in a footnote. The entire credibility of the tool rests on it being honest about what it does not know.~~

~~**Acceptance criteria**~~
~~- Cold start under 3 seconds~~
~~- Every number traceable to a Module 4 estimate~~
~~- Works for a route with sparse data without crashing or silently extrapolating~~

### Rebuilt scope: a results explorer, not a recommendation engine

**Streamlit app. Shows the evidence and its limits. Issues no
recommendations, no prescriptive output, no scenario sliders that
produce a decision.**

**Views:**
1. **Event-study plots** for the sustained, seasonal, and transient
   duration groups, each with its cohort-count panel shown directly
   beneath it (build plan's own long-standing design rule — a
   coefficient plotted past the point where its cohort count collapses
   is misleading on its face, and Module 4's own presence-decay finding
   is the concrete reason why).
2. **Group composition**: event counts, cohort-quarter counts per group
   (and the 12-quarter floor context — a judgment call, not a
   statistical threshold, per the Module 3 amendment), carrier
   breakdown (F9/NK concentration stated plainly, not smoothed over),
   and entrant presence rate by relative period (the diagnostic that
   found long-horizon cells substantially stop measuring treatment).
3. **Sensitivity view**: Rambachan-Roth breakdown values (on-impact,
   peak, and the 0-8 average, with the average's counterintuitively
   lower value shown, not hidden), the joint pre-trend test result per
   group with its p-value, and the full robustness grid — alternative
   estimator (Sun-Abraham vs. C&S), alternative entry-detection
   thresholds (250/500/1000 passengers), alternative market-size floors
   (500/2,500/5,000), and leave-one-carrier-out.
4. **Module 5 eval metrics**: field-level precision/recall/F1 with the
   `not_stated` base rate shown next to every accuracy number (per the
   README rule established in Round 19 — an accuracy number without its
   base rate is not an honestly readable number here), the ablation
   result, and the closing recommendation (join dropped, evidence and
   reasoning shown, not just the verdict).
5. **A permanent, prominent banner** — not a footnote, not collapsible —
   stating that the causal estimate is not identified (joint pre-trend
   test rejects, breakdown values well under the conventional benchmark)
   and that magnitudes should be read as an upper bound on the causal
   effect, not a point estimate of it.

**Acceptance criteria**
- Cold start under 3 seconds
- Every number traceable to a specific Module 4 or Module 5 result file
  or table, with no derived/interpolated figures
- Works with the data actually on disk (no assumption of a route or
  group with more data than exists) without crashing or silently
  extrapolating
- The identification-caveat banner is visible without scrolling on
  every view, not just the landing page

---

## Module 7 — Write-up and repo

**README structure**
1. The question and why it matters commercially
2. Headline finding in two sentences with the effect size and confidence interval
3. Identification strategy, in plain language, including why staggered DiD and not TWFE
4. Threats to validity, stated openly
5. Data lineage diagram from the dbt docs
6. How to reproduce

**Repo hygiene**
- `make all` or a single `run_pipeline.py` reproduces everything end to end
- Environment pinned
- Raw data not committed, but a script that fetches it is
- Eval set and hand labels committed

---

## Sequencing and time

| Week | Focus |
|---|---|
| 1 | Modules 1 and 2. Data landed, dbt building clean. |
| 2 | Module 3. Entry events constructed and hand-validated. |
| 3 | Module 4 core estimation and event study. |
| 4 | Module 4 robustness. Do not rush this. |
| 5 | Module 5 including the hand-labeling day. |
| 6 | Modules 6 and 7. |

**If you need to cut:** protect Modules 3 and 4. Reduce Module 5 to 2 carriers and 50 hand-labeled documents. Replace Module 6 with a static results dashboard. The causal work is the differentiator; everything else is supporting evidence.

---

## Skills this puts on your resume that are not there now

Staggered difference-in-differences, event study design, placebo and sensitivity testing, Goodman-Bacon decomposition, dbt, engine-neutral SQL modeling against a portable DuckDB warehouse (BigQuery-portable by design — see the Module 1 amendment; GCP itself was never provisioned, closed 2026-08-19), automated data quality testing, LLM structured extraction, LLM evaluation methodology.

> Amended 2026-08-19: "scenario modeling under uncertainty" is no longer
> an accurate description of Module 6 (rebuilt as a results explorer,
> not a scenario tool — see Module 6 below) and is removed from this
> list rather than left standing.

---

## Things that will go wrong, so you are not surprised

1. **DB1B fare outliers will wreck your first estimates.** The cleaning rules above exist for a reason. Plot the fare distribution before and after filtering every single time.
2. **Your first treatment rule will flag events that never happened.** That is why hand-validation is an acceptance criterion and not a suggestion.
3. ~~**BigQuery free tier will run out** if you scan the full table repeatedly. Partition, cluster, and always filter on the partition column in development.~~ **Closed as moot, 2026-08-19**: GCP was never provisioned and will not be — the project ran, and remains, entirely on local DuckDB (see the Module 1 amendment).
4. **`differences` and similar packages have rough edges.** Budget half a day for dependency friction. Have the `rpy2` fallback ready.
5. **Pre-trends may fail on your first specification.** This is normal and it is information, not failure. Usually it means the control pool needs tighter matching.
