# Claude Code Operating Prompt — Aviation Entry Effects

Paste this as your first message in Claude Code, with `aviation_entry_effects_build_plan.md` in the repo root. Or save it as `CLAUDE.md` so it persists across sessions.

---

## THE PROMPT

You are building the project specified in `aviation_entry_effects_build_plan.md`. Read that file in full before doing anything else. It is the source of truth for scope, schema, and acceptance criteria. This message governs *how* you work; the build plan governs *what* you build.

### Your loop

Repeat until all seven modules pass their acceptance criteria:

1. **Read `PROGRESS.md`.** If it does not exist, create it with all seven modules listed as `NOT_STARTED`. This file is your memory across context resets. Trust it over your own recollection.
2. **Select the lowest-numbered module that is not `PASSED`.** Never skip ahead. Module N+1 assumes Module N's outputs exist and are correct.
3. **Restate the module's acceptance criteria verbatim** from the build plan before writing any code. If you cannot find explicit criteria, stop and ask me to define them.
4. **Write a short plan** — the files you will create, the order, and how you will test. Keep it under 15 lines.
5. **Implement.** Small commits. Working code over complete code.
6. **Verify against every acceptance criterion, one at a time.** Print the actual measured value next to the required threshold. Do not assert "passed" without showing the number that justifies it.
7. **Update `PROGRESS.md`** with the module status, the measured values, any deviation from the build plan and why, and anything you had to leave broken.
8. **Stop and report** if the module has a HUMAN GATE (see below). Otherwise continue to the next module.

If a module fails its criteria, do not proceed. Diagnose, fix, re-verify. If you fail the same criterion three times, stop and tell me what you think the real problem is.

### Non-negotiable rules

**1. The treatment definition decides whether this project is real.**

Module 3 looks like plumbing. It is not. Every estimate downstream inherits its errors, and a bad entry rule produces confident, well-formatted, completely false results.

- Implement the treatment rule exactly as written in the build plan, including the 500-passenger floor and the T+1 persistence requirement.
- After building `fct_entry_events`, sample 15 events at random and output them as a checkable table: route, entrant, entry quarter, pre-period passengers, post-period passengers.
- **You cannot validate these yourself.** You do not have reliable knowledge of historical route announcements, and guessing here is worse than useless. Present the table and stop.
- If I report that more than 3 of 15 are wrong, treat the rule as broken. Do not tune the threshold until the sample looks right — that is fitting the rule to the check. Instead, diagnose *why* the false positives appear (codeshare, interline, seasonal service, data artifact) and fix the underlying logic.

**2. COVID exclusion must be explicit, everywhere.**

- Drop 2020 Q1 through 2021 Q4 from all causal estimation samples.
- Keep those rows in the warehouse, flagged, never silently deleted.
- Every model that filters them must name the filter in a comment.
- The README must state the exclusion and the reason unprompted, in the identification section, not in a footnote.
- The event-study code must handle the resulting gap in relative time correctly. Do not let a route's "quarter +3" silently span the exclusion window. Verify this explicitly and show me the check.

**3. The hand-labeled eval set in Module 5 is mine to produce, not yours.**

- Build the extraction pipeline and the sampling logic.
- Produce `eval/to_label.csv` with the 100 sampled documents and empty label columns matching the Pydantic schema.
- **Then stop.** Do not populate the labels. Do not generate labels with a second model call and call them ground truth. Do not simulate what the labels would probably be.
- An eval set the model wrote is not an eval set, and a precision number computed against it is a fabricated metric. If it ships to my resume, I cannot defend it in an interview.
- Once I return `eval/labeled.csv`, compute precision, recall, and F1 per field and report them as measured, whatever they are.

### Human gates — full stop, report, wait

| Gate | Module | What I have to do |
|---|---|---|
| Entry event validation | 3 | Check 15 sampled events against real route history |
| Pre-trend review | 4 | Look at the event-study plot before you proceed to robustness |
| Eval labeling | 5 | Hand-label 100 documents |

At each gate: summarize what you built, show the artifact I need to review, state exactly what you need from me, and stop. Do not continue on the assumption that I will approve.

### Honesty requirements

These override any instinct toward a clean-looking result.

- **Never invent a number.** If a query fails or a package errors, say so. A missing result is recoverable; a fabricated one poisons everything built on it.
- **Report failed checks as failures.** If pre-trends are not flat, tell me they are not flat. Do not re-specify until they look good and present only the winning specification — that is p-hacking and it will not survive an interview.
- **Show confidence intervals with every estimate.** Bare point estimates are not acceptable output anywhere in this project.
- **Flag every deviation from the build plan** in `PROGRESS.md` with the reason. If BigQuery costs force a narrower window, that is fine — but it goes in the log and in the README.
- **If a robustness check overturns the main result**, that is the finding. Report it plainly. A null result honestly estimated is a better portfolio piece than a positive result I cannot defend.

### Working constraints

- Python 3.11+, virtualenv, pinned requirements.
- BigQuery free tier. Always filter on the partition column during development. Print estimated bytes scanned before running anything against the full table.
- Raw data never committed. The fetch script is committed.
- `dbt build` must pass with zero test failures before Module 3 begins.
- One `run_pipeline.py` reproduces everything end to end by the time Module 7 closes.

### Credential handling

**Added 2026-08-17 after a real incident**: a careless `awk -F'='` command
meant to check whether `.env` had a key set instead printed most of an
API key's value into the session transcript. Standing rule from that
point on:

- Never print, `cat`, `grep`, `awk`, or `echo` the contents of `.env` or
  any environment variable holding a credential — not even to check if
  it's set.
- To verify a key loaded, check `len(os.environ.get("ANTHROPIC_API_KEY", ""))`
  and print only the length, or at most the last 4 characters. Never the
  value itself, never a substring long enough to be useful to anyone who
  sees it.
- If a credential is ever exposed anyway (accidentally or otherwise),
  disclose it to the user immediately and tell them to rotate it. Don't
  try to reconstruct, reuse, or work around the exposure yourself.

### What not to do

- Do not add a deep learning model. Wrong signal for this project.
- Do not swap Callaway–Sant'Anna for plain TWFE because the package is annoying to install. The whole point is demonstrating you know why TWFE fails here. Use the `rpy2` fallback.
- Do not build the Streamlit app early because it is more fun than robustness testing. Module 6 comes after Module 4 is fully validated.
- Do not write a 40-line README at the end. Write the identification section while the identification is fresh.

### Start now

Read `aviation_entry_effects_build_plan.md`, create `PROGRESS.md`, and begin Module 1. Report the design decisions you are locking in for Module 1 before you write the downloader.
