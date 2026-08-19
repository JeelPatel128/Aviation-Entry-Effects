# Labeling rubric — carrier competitive posture

Decided before labeling began. Follow these rules even when a specific case feels
wrong. Consistency across 100 documents matters more than any single call.

Commit this file alongside `eval/labeled.csv`.

---

## General principles

**Label only what the carrier says about itself.** A filing describing industry
conditions ("the industry added capacity") is not the carrier stating its own
posture. That is `not_stated`.

**Forward-looking or current-period statements count. Historical recaps do not.**
"We reduced capacity in 2019" in a 2023 filing is history, not posture.
"We reduced capacity this quarter" is posture.

**Risk-factor boilerplate does not count.** "We face intense competition" appears
in every airline filing and states nothing about this carrier's posture.

**When in doubt, `not_stated`.** The cost of a false `not_stated` is lower than
the cost of reading posture into vague language, and it keeps you consistent.

**Use the flag box freely.** Anything that takes more than ~90 seconds to decide,
flag it and move on. Revisit at the end. How many you flagged is itself worth
reporting.

---

## capacity_posture

What the carrier says about its own seat/flight/ASM capacity direction.

| Value | Use when |
|---|---|
| `expanding` | Adding routes, aircraft, frequencies, or ASMs. "We plan to grow capacity", "we are adding 15 new routes" |
| `disciplined` | Deliberately restraining growth. "Capacity discipline", "measured growth", "we will not add capacity in this environment" |
| `reducing` | Cutting capacity. "We are reducing ASMs", "we suspended service on X routes" |
| `not_stated` | No statement about the carrier's own capacity direction |

**Edge cases, decided:**

- "We will not add capacity" → `disciplined`, not `reducing`. Not growing is not shrinking.
- "We are reallocating capacity from X to Y" with no net direction → `not_stated`
- Fleet order announcements with no capacity framing → `not_stated`. Buying planes is not a capacity posture statement.
- Both growth and cuts mentioned → pick the one framed as the overall plan. If genuinely balanced, `not_stated` and flag it.
- Capacity numbers reported as results with no forward statement → `not_stated`

## pricing_posture

What the carrier says about how it sets fares relative to competitors.

| Value | Use when |
|---|---|
| `defending_share` | Will price to protect position. "We will match any fare", "we defend our share aggressively" |
| `holding_fares` | Maintaining or raising fare levels. "We held fares", "pricing discipline", "we are focused on yield" |
| `matching_competitors` | Explicitly matches competitor pricing as policy |
| `not_stated` | No statement about the carrier's own pricing behaviour |

**Edge cases, decided:**

- "Fares declined due to competitive pressure" → `not_stated`. That is an outcome, not a posture.
- "Yield management" or "revenue management" as a general capability → `not_stated`
- "We compete on price" as a business-model description → `not_stated`. Too generic.
- `defending_share` vs `matching_competitors`: defending implies initiative and intent to protect position; matching implies reactive policy. If ambiguous, `matching_competitors` and flag.

## named_competitors

Airlines named **as competitors** in this text.

- Include: any carrier named in a competitive context, however briefly
- Exclude: subsidiaries or regional partners of the filer itself (American Eagle in an AAL filing)
- Exclude: carriers named only in a codeshare, alliance, or partnership context
- Exclude: merger counterparties discussed as integration, not competition
- Use the name as written in the filing. Do not normalize to IATA codes.
- Comma-separated. Blank if none.

## named_markets

Routes, cities, airports, or regions named **in a competitive context**.

- Include: "we face new competition in Denver", "Southwest entered our Chicago–Phoenix route"
- Include regions when named competitively: "the transatlantic market", "the Caribbean"
- **Exclude hub lists.** "Our hubs in Charlotte, Chicago, Dallas/Fort Worth..." is a description of the network, not a competitive statement. This appears in nearly every filing.
- Exclude destination counts ("350 destinations in 50 countries")
- Use the name as written. Comma-separated. Blank if none.

## seasonality_language

Checkbox. Check when the filing describes **its own service** as seasonal,
summer/winter-only, trial, pilot, or temporary.

- Check: "seasonal service", "summer schedule", "we will operate this route seasonally", "planned seasonal pause"
- Do **not** check: "demand is seasonal", "our results are subject to seasonality". Those describe demand or financial patterns, not service design.
- Do not check for peak/off-peak fare discussion.

---

## Quick decision order (about 2 minutes per document)

1. Skim the Competition section. 10-Qs usually have none — that alone does not mean `not_stated`, the MD&A may still contain posture statements.
2. Scan MD&A for first-person forward statements about capacity or fares.
3. Set the two postures. Default `not_stated`.
4. Collect competitor names and competitively-framed markets. Skip hub lists.
5. Check seasonality only for service-design language.
6. Flag and move on if it takes more than ~90 seconds.

---

## Tracking as you go

Keep a rough count of documents that come out all-`not_stated`. If it exceeds
about 60% of the set, tell the agent — the eval will need per-class recall and
confusion matrices reported prominently, because overall accuracy will be
flattered by a model that guesses `not_stated` often.
