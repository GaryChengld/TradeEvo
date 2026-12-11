# IR011-S0 specification (PROPOSED)

All numeric values below that are not already frozen by accepted IRACS records are marked OPEN and listed in [owner-decisions.md](owner-decisions.md).

## 1. Fixed context inherited without change

- Calendar: the 148-date authorized calendar; 24 scheduled clocks per session, 10:00 to 11:55 at 5-minute spacing (3,552 clocks). The registered decision window is not extended or shortened.
- Candidates: PCS and CCS credit-spread candidates from the existing geometry (1.10 short-leg target, width 10; pricer unchanged), geometry state and reason retained per `(day, minute, side)`.
- Risk predictions: ADR = mapped quantile divided by strike distance (ISD); NSLR = J/n with limits 0.40/0.50/0.80/1.00 at 15/30/60/120 minutes (IRACS-RLV-0.1). R0 PRIMARY B/1.00 is the leading research candidate, not an approved model. REF and REF-ALL are comparators. R1 and R2 are not redesigned.
- Cross-side rule from Package C: ADR and NSLR are not compared across sides, because put skew in the pricer and absent call skew make strike distance differ by side for reasons unrelated to risk.
- One trade maximum per session. No forced trade. Entry only at a registered clock.

## 2. Research questions and how each is answered

| # | Question | Design element |
|---|---|---|
| Q1 | Current risk state (ADR, NSLR) | Per-clock, per-side **risk state** record (section 3); descriptive census first (S3), no outcomes. |
| Q2 | Sequential risk evolution across clocks | **Path features** computed only from prior and current clocks of the same session (changes, persistence, run-length of admissibility). Evolution is a state variable, not a chart pattern. |
| Q3 | Enter now versus wait | **Stopping decision** at every clock with action set {ENTER_PCS, ENTER_CCS, WAIT}; WAIT is the only action at the last clock besides ENTER or NO_TRADE for the session. |
| Q4 | Independent PCS and CCS evaluation | Each side has its own admissibility predicate, parameters and support accounting. No pooled side score. |
| Q5 | Direction when both qualify | Direction rule family (section 6); any rule must avoid cross-side ADR/NSLR comparison. OPEN (D-S4). |
| Q6 | Opportunity cost of waiting | Defined by registered descriptive quantities (section 7); credit economics are deferred to IR012. |
| Q7 | Incremental value of NSLR beyond ADR | **Nested policy comparison**: ADR-only versus ADR+NSLR with all other components identical (validation design section 3). |
| Q8 | Unsupported or missing predictions | **State taxonomy** and a-priori action table (section 5). |

## 3. State model (causal)

A decision at session date d and clock t may use only information with timestamp at or before t on date d, plus information from prior sessions that is released under the existing walk-forward rules (prior-session releases, expanding history). It must not use: outcomes of the current session after t, any later clock's prediction, any label, any realized MAE for the current session, or any statistic computed over the full calendar.

Per `(d, t, side)` the state contains:

- `geometry_state` and reason (VALID, UNPRICEABLE, early-close, missing-data and other existing states);
- `support_state` of the prediction (supported, unsupported with reason);
- `ADR` (and the mapped quantile and ISD behind it) for each registered model;
- `NSLR`, `J`, `n` and the marginal passing counts for each registered model;
- optional **evolution descriptors** from earlier clocks of the same session. Which descriptors exist is OPEN (D-S3); none is chosen here.

Trade state: `NOT_ENTERED` or `ENTERED(side, clock)`. After entry the session is closed to further decisions.

## 4. Design principles as testable requirements

| Principle | Testable requirement (applies to S2 verification) |
|---|---|
| Risk-first | Admissibility is defined from ADR/NSLR and geometry state only. No price-pattern classifier is a policy input. |
| Causal, chronological | A policy is a function of the state history up to t. A truncation test (set all inputs after t to poison values) must leave the decision at t unchanged. |
| Independent PCS/CCS | Side-specific predicate; swapping the other side's data must not change a side's admissibility. |
| Max one trade | Property test: no policy emits two entries on any date. |
| Registered window and geometry | Entry clocks outside the 24 registered clocks, or any geometry other than the registered one, are rejected. |
| No forced trade | NO_TRADE is a valid session outcome with no fallback entry at the last clock. |
| No retrospective best-entry | Policy code receives no outcome data. Outcome joins occur only in the evaluator, after policy decisions are sealed. |
| No mandatory pattern classification | No component may require a chart-pattern label. |
| No arbitrary scoring | No composite score with unregistered weights. Predicates are registered conjunctions/comparisons of named quantities, with each threshold's origin registered (section 8). |

## 5. Unsupported and missing states (Q8)

Taxonomy (each a distinct, reportable state; none is silently merged):

1. `NO_SUPPORT_POOL`: pool under the registered minimum (for example April-June, zero support under the 60-date pool).
2. `NO_SUPPORT_NEIGHBOURS`: neighbours or comparable dates below the registered limits for that clock.
3. `GEOMETRY_UNPRICEABLE`: geometry state not valid for that side.
4. `DATA_MISSING_OR_CLOSED`: missing file, closed or early-close session state.
5. `PREDICTION_UNKNOWN`: model produced no ADR or NSLR for a valid candidate.

A-priori action table (PROPOSED default, D-S9): in any of states 1-5 the side is **not admissible at that clock**, the decision for that side is WAIT (not a fallback to another model), and the state is counted in the report. A fallback to REF or REF-ALL is a separate registered policy, never an implicit rescue. A date with no admissible clock ends NO_TRADE. The evaluation population for unsupported dates is defined in validation design section 5.

## 6. Candidate decision-policy families (none finalized)

Policies are specified by family. Each family has a registered parameter list; values are OPEN. The total number of registered variants is capped and fixed before any outcome access (validation design section 7).

| Family | Idea | Role |
|---|---|---|
| P0 Never trade | No entry. | Degenerate anchor. |
| P1 Fixed-clock entry | Enter at a registered clock on every supported date, independent of risk state. | Naive comparator; defines the unconditional opportunity set. |
| P2 First-admissible | At each clock, per side, admit if a registered risk predicate on ADR (and optionally NSLR) holds; enter at the first admissible clock. | Core immediate-entry family. |
| P3 Confirmed-admissible | As P2, but admissibility must persist for k consecutive clocks (k OPEN). | Tests sequential risk evolution (Q2). |
| P4 Wait-for-improvement | Enter at an admissible clock only if no better risk state is expected later, using prior-session-only estimates of within-session risk transitions; otherwise WAIT. | Opportunity-cost family (Q3, Q6). Requires S3 transition feasibility. |
| P5 Deadline-relaxed | Predicate strictness changes by a registered schedule as the window closes. | Opportunity-cost family; highest overfitting risk. |
| P6 Reference-model plug-ins | Any of P2-P5 evaluated with REF or REF-ALL in place of R0. | Model comparators within identical policy structure. |

Components that vary across families are registered separately so nested comparisons are possible:

- Predictor: R0, REF, REF-ALL (R1, R2 out of scope by default, D-S12).
- Risk basis: ADR only, ADR+NSLR (Q7).
- Direction rule when both sides qualify (see below).
- Unsupported-state action (section 5).

**Direction rules when both sides are admissible at the same clock** (D-S4; exploratory PCS/CCS differences in sealed results are not a basis for a side preference):

- D1 Side-neutral deterministic tie rule that does not use cross-side risk comparison (for example a registered fixed order). Simple, but arbitrary; must be justified, not inferred from results.
- D2 Within-side margin rule: choose the side with the larger margin to its own registered admissibility limit, with margins expressed in each side's own normalized units. Requires an argument that margins are comparable across sides without comparing ADR/NSLR levels; unresolved.
- D3 No-trade-on-conflict: enter neither when both qualify at the same clock, and continue to wait.
- D4 Earliest-first: the side that becomes admissible first wins; same-clock ties resolved by D1 or D3.

D1-D4 are alternatives to be restricted by the owner. None is recommended on outcome evidence.

## 7. Opportunity cost of waiting (Q6)

Without credit or P&L (IR012/IR014), opportunity cost is expressed in registered, outcome-free or risk-based quantities:

- distribution of entry clock among traded dates, and share of supported dates with no admissible clock;
- trade rate relative to P1 on the same supported dates;
- within-session risk-state transition frequencies (estimated from prior sessions only);
- for evaluation (S4/S5 only): risk outcomes of entered trades versus the outcomes P1 would have had on the same dates.

A retrospective best-entry benchmark is a non-executable diagnostic. By default (D-S10) it is excluded; if permitted it is labelled non-executable, computed only by the evaluator, never used for tuning, and never a comparator for any acceptance criterion.

## 8. Threshold and parameter provenance

Every numeric value is assigned one provenance class before registration:

- `OWNER_FIXED`: fixed by the owner by design reasoning, with a written rationale.
- `PRIOR_SESSION_LEARNED`: produced by a registered procedure using only data released before the decision date (walk-forward), with the procedure frozen.
- `GRID_REGISTERED`: one of a finite registered grid, evaluated as a counted variant under multiplicity control.

Learning a threshold on the same dates that are then used for confirmatory inference is prohibited (see [evidence tiers](evidence-register.md#c-evidence-tiers)). No value is chosen in IR011-S0.

## 9. Proposed research stages

All stages beyond S0 require separate owner authorization. Each stage ends in READY_FOR_REVIEW and a stop.

| Stage | Purpose | Data access | Outputs |
|---|---|---|---|
| IR011-S0 | This design. | None. | Design documents. |
| IR011-S1 | Protocol registration: owner decisions D-S1 to D-S16 resolved; `IRACS-SEQDECISION-0.1` frozen with policy-variant list, estimand definitions, bootstrap identities, multiplicity, acceptance/rejection rules, conformance checklist and traceability matrix. | None. | Frozen protocol and amendment-control rules. |
| IR011-S2 | Synthetic implementation and verification: policy engine, causal-truncation tests, one-trade invariant, independent re-implementation of the resampler checked against the frozen identity, state taxonomy tests. | Synthetic only. | Code, tests, parity evidence. |
| IR011-S3 | Outcome-free state census: availability of predictions, ADR/NSLR states, admissibility rates under registered predicates, within-session transition feasibility for P4/P5. Used for support and feasibility, not for selecting outcome-optimal parameters. | Sealed forecasts and geometry artifacts only; no outcomes. Owner receipt required. | Sealed census, support decision. |
| IR011-S4 | Exploratory development evaluation on already-exposed dates (labelled EXPLORATORY), nested walk-forward if any parameter is learned. | Outcomes; owner receipt. | Exploratory report. |
| IR011-S5 | Confirmatory evaluation of frozen policies on dates not previously used for any IR011 design choice, if enough exist (D-S1). | Outcomes on confirmatory dates; owner receipt; single execution. | Sealed confirmatory report. |
| IR011-S6 | Review and closure, with hand-off to IR012 (credit economics, minimum credit, complete specification). | None new. | Closure record. |

Proposed ordering rationale: S3 before S4 so that support and trade availability are known before outcomes are examined; S1 before everything so the resampling and inference choice cannot drift (the Package C failure mode).
