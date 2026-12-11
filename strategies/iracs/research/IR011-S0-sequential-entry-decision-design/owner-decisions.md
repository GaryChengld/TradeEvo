# IR011-S0 owner decision points

Each decision is OPEN. "Recommendation" is a design suggestion, not an approval, and is not based on any new outcome access.

| ID | Decision | Options | Recommendation |
|---|---|---|---|
| D-S1 | Confirmatory evidence source | (a) sealed post-2026-11-24 sessions; (b) future sessions after policy freeze; (c) none, IR011 remains exploratory | Decide before S1; expect (b) or (c) given L8. State explicitly that the 148-date calendar is exploratory only for IR011-informed policies. |
| D-S2 | Primary estimand family | Risk-yield per eligible date (U); failure rate with coverage non-inferiority (R+C); other | A form that penalizes abstention (U or R+C). |
| D-S3 | Policy families and variant cap | Subset of P1-P6; maximum number of registered variants; evolution descriptors allowed | Start with P1, P2, P3 and P6 on R0, REF, REF-ALL; defer P4/P5 until S3 shows transition feasibility. Cap fixed numerically in S1. |
| D-S4 | Direction rule when both sides qualify | D1 fixed order, D2 within-side margin, D3 no-trade-on-conflict, D4 earliest-first | Treat as a registered comparison, not a tuned choice; D3 or D4 with D1 tie-break are the least dependent on cross-side risk comparison. |
| D-S5 | Primary population | Full-calendar (conservative), supported, common | Full-calendar for coverage-honest reporting plus supported/common for paired contrasts; name which is primary. |
| D-S6 | Resampling method | Shared date-level block stream over registered calendar (proposed); whether unsupported dates stay in the block order; block length(s); number of draws; relation to equal-side combined estimand | Joint date-level stream over the registered calendar with exact stream identity; block and draw values chosen by the owner (Package C used 5/10 and 10,000 as precedent only). |
| D-S7 | Multiplicity control | Bonferroni, fixed-sequence, gatekeeping; primary family size | Fixed-sequence or Bonferroni with numeric tails stated in S1. |
| D-S8 | Acceptance/rejection and support floors | Margin delta; coverage floor; minimum traded dates; minimum failure and pass dates | Numerical values by owner; floors fixed before any outcome access; FAIL defined, not only PASS. |
| D-S9 | Unsupported/missing prediction action | WAIT-and-count (proposed default); NO_TRADE for the session; fallback to another model as a separate variant | WAIT-and-count; no implicit fallback. |
| D-S10 | Non-executable hindsight benchmark | Exclude; include as labelled diagnostic only | Exclude by default. |
| D-S11 | Model role | Policy structure is predictor-agnostic with R0, REF, REF-ALL as plug-ins; or R0 only | Predictor-agnostic. |
| D-S12 | R1/R2 scope | Out of scope; in scope | Out of scope. |
| D-S13 | Entry window rules | Entry allowed at all 24 clocks; earliest/latest clock restrictions; effect on P5 | All 24 registered clocks; any restriction is a registered parameter. |
| D-S14 | Threshold provenance | Owner-fixed, prior-session-learned (walk-forward), registered grid | Per-parameter provenance class; no learning on confirmatory dates. |
| D-S15 | Deviation-prevention controls | Adopt validation design section 10 items 1-8, or subset | Adopt all; make receipt binding of method identifiers mandatory. |
| D-S16 | Authorization of IR011-S1 | Authorize S1 (protocol registration, no data) after decisions above | Authorize S1 only; S2 onward separately. |

## What will not be done without these decisions

No stage after S0 begins. No threshold, margin, block length, draw count, family size, variant list or population is treated as chosen. No outcome artifact is opened.
