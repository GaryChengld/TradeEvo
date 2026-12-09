# IR001 specification (frozen before the audit)

Frozen 2026-12-08. Source: the project owner's IRACS assignment, sections 7 to 12. A change after inspecting
results needs a new dated revision section; this text is not edited.

## Research questions

1. What raw fields exist, what do they mean, and which instrument does each describe?
2. What are the candle, observation, decision and availability time conventions?
3. Which proposed features (Groups A to E) can be computed causally, with what lookback and from what time?
4. What is available at 10:00, 10:15, 10:30, 11:00, 11:30 and 12:00 ET?
5. What historical limitations are documented, and what do they imply for directional risk estimation?
6. What do R0, R1 and R2 each require?
7. Can existing SPX data and MR028 artifacts support directional adverse excursion labels at 15, 30, 60 and
   120 minutes and through 15:45?
8. What existing infrastructure is potentially reusable (high level only)?
9. Do the section 7 statements about MR028 to MR043 match the latest accessible reports and decisions?

IR001 assesses technical feasibility, not predictive usefulness.

## Source review

Raw data schema, ingestion and reader code, feature documentation, Track A reports, Track B reports,
authenticated research artifact identities and data access restrictions. Record branch, commit, source files,
schema versions, historical calendar, documented coverage, artifact identities and known limitations.

Every material finding is one of: VERIFIED SOURCE FACT, REPORTED HISTORICAL EVIDENCE, DESIGN ASSUMPTION, UNKNOWN,
UNSUPPORTED. An inaccessible source is recorded as a limitation.

## Raw data access (owner's answer, 2026-12-08)

One already-used exploratory raw file dated on or before 2026-11-24 may be opened, for field names, types,
timestamp convention and null representation only. No calculations and no census.

## Readiness classes

| Class | Meaning |
|---|---|
| READY | Existing evidence establishes the required causal inputs and calculation |
| CONDITIONAL | Supported only when stated availability, continuity or lookback conditions hold |
| UNSUPPORTED | Required information is unavailable or incompatible with the existing data |
| UNKNOWN | Evidence is insufficient to decide |

A simple formula alone never makes a feature READY.

## Issue classes

BLOCKER, DESIGN DECISION REQUIRED, NON-BLOCKING LIMITATION, FUTURE RESEARCH REQUIRED. Each issue records
description, evidence, affected tasks, severity, proposed resolution and required authorization.

## Acceptance criteria (for READY_FOR_REVIEW)

- [ ] Every proposed feature has a readiness status.
- [ ] Every material conclusion has a traceable source or is marked as an assumption.
- [ ] Raw field meanings are documented.
- [ ] Candle and observation timestamp conventions are documented.
- [ ] Opening-history limitations are addressed.
- [ ] Minimum lookbacks are defined.
- [ ] Entry-window availability is assessed.
- [ ] Missing-data behaviour is documented.
- [ ] Decision-known information is separated from future-derived labels.
- [ ] Historical coverage is not overstated.
- [ ] R0/R1/R2 technical dependencies are identified.
- [ ] Protected-data boundaries are preserved.
- [ ] Existing research verdicts are unchanged.
- [ ] Blockers and unresolved decisions are recorded.
- [ ] All IR001 documents exist and the task list is updated.

Completing the task does not mean every readiness requirement passed.

## Execution restrictions

No feature datasets, risk labels, historical calculations, models, price requests, pricer changes, backtests,
protected data, paused Track B research, new branch, stage, commit, push or merge. No change to code, Track A or
Track B. IR002 and later are not started.
