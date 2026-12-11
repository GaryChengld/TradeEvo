# IR011-S0 owner decision points (revision 1)

"Review disposition" is the owner's direction in the CONDITIONAL ACCEPT review of `ae70a6349923b290c6f066c0b9d56e7f5761f873`. It sets the proposed direction but does not freeze any value. Final registration is an S1 act and S1 is NOT AUTHORIZED.

| ID | Decision | Review disposition (direction) | Remaining for owner |
|---|---|---|---|
| D-S1 | Confirmatory evidence source | Future untouched sessions after policy freeze are preferred; existing 148 dates exploratory; an unavailable confirmatory sample does not block IR012-IR014 exploratory development. | Whether any post-2026-11-24 sealed sessions are untouched and eligible; minimum number or duration of future sessions; who registers the future calendar. |
| D-S2 | Primary estimand | SafeEntryYield with explicit unsafe-entry constraint; four exact date-level definitions; unknown bounds; no composite weights. | Margin on SafeEntryYield; UnsafeEntryYield non-inferiority bound or absolute cap; optional minimum TradeCoverage. |
| D-S3 | Policy scope and variant cap | P0 anchor; P1, P2, P3 and bounded risk-evolution P4 prioritized; P5 and P6 deferred; predictors are plug-ins; R1/R2 out of scope. | Numeric variant cap; evolution descriptor set, maximum number and maximum lookback; k for P3; whether to reopen P5/P6 after S3. |
| D-S4 | Same-clock conflict | Independent admissibility retained; first-admissible is a core policy; fixed priority is deterministic but not side-neutral; no cross-side margin comparability assumed; no side preference from Package C outcomes; conflict resolution is a bounded research question. | Which conflict options (C1-C4) are registered and whether C3 is allowed at all, as a labelled convention. |
| D-S5 | Primary population | Full registered calendar proposed as primary strategy-level; supported and common reported separately; G4/G5 is not policy availability; S3 establishes support. | Confirm; name primary for each comparison. |
| D-S6 | Resampling | Joint date-level moving-block over the registered ordered calendar; block 5 and 10 and 10,000 draws as proposed values. | Final registration of values; treatment of unsupported dates in secondary populations; stream identity fields; equal-side combined-estimand handling. |
| D-S7 | Multiplicity | Small Bonferroni-controlled primary family preferred. | Primary family membership and size; numeric tails. |
| D-S8 | Support floors and acceptance | Left to S1 proposals and owner approval. | Event floors (entered, SAFE, UNSAFE dates), coverage constraints, guards, FAIL definition thresholds. |
| D-S9 | Unsupported/missing prediction action | WAIT-and-count default retained in the design; no implicit fallback. | Confirm; rule for partial evolution history (default: unavailable, not imputed). |
| D-S10 | Hindsight benchmark | Permitted, separately labelled NON-EXECUTABLE, missed-opportunity diagnosis only; never in decisions, selection or primary acceptance. | None, unless the owner wishes to restrict contents. |
| D-S11 | Predictor role | R0, REF, REF-ALL are plug-ins. | None. |
| D-S12 | R1/R2 | Out of scope. | None. |
| D-S13 | Entry window | All 24 registered clocks; any restriction is a registered parameter. | Confirm no restriction in the first registered variant set. |
| D-S14 | Parameter provenance | Classes OWNER_FIXED, PRIOR_SESSION_LEARNED, GRID_REGISTERED. | Class per parameter in S1; no evolution gate or threshold has been chosen. |
| D-S15 | Deviation-prevention controls | All eight controls retained; control 8 timing corrected to precede authorized outcome access; real-artifact read-only preflight added before any scoring authorization. | Confirm. |
| D-S16 | S1 authorization | Not given. | Whether and when to authorize S1 (protocol registration, no data). |
| D-S17 (new) | ADR-only versus ADR+NSLR budgets | Fair registered comparison budgets; no artificial grid equalization. | Budget (variants, tuning procedure) per arm. |
| D-S18 (new) | Status labels for exploratory outputs | IR012-IR014 may use exploratory evidence if no confirmation exists, labelled EXPLORATORY - NOT CONFIRMED. | Exact label wording and where it must appear. |

## What will not be done without these decisions

No stage after S0 begins. No threshold, margin, block length, draw count, family size, variant list, descriptor set or population is chosen. No outcome artifact is opened.
