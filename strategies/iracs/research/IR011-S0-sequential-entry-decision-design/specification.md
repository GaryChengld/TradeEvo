# IR011-S0 specification (PROPOSED, revision 1)

Revision 1 incorporates the owner's CONDITIONAL ACCEPT review of `ae70a6349923b290c6f066c0b9d56e7f5761f873`; see [review response](review-response.md). All numeric values not already frozen by accepted IRACS records are OPEN and listed in [owner decisions](owner-decisions.md). Nothing here is a final protocol.

## 1. Fixed context inherited without change

- Calendar: the 148-date authorized calendar; 24 scheduled clocks per session, 10:00 to 11:55 at 5-minute spacing (3,552 clocks). The registered decision window and candidate geometry are not changed.
- Candidates: PCS and CCS credit-spread candidates from the existing geometry (1.10 short-leg target, width 10; pricer unchanged), with geometry state and reason retained per `(day, minute, side)`.
- Risk predictions: ADR = mapped quantile divided by strike distance (ISD). NSLR = J/n with limits 0.40/0.50/0.80/1.00 at 15/30/60/120 minutes (IRACS-RLV-0.1). R0 PRIMARY B/1.00 is the leading research candidate, not an approved model. REF and REF-ALL are predictor plug-ins and comparators. R1 and R2 are out of scope.
- Package C cross-side rule: ADR, NSLR and normalized margins are not assumed comparable across sides, because put skew in the pricer and absent call skew make strike distance differ by side for reasons unrelated to risk.
- One trade maximum per session. No forced trade. Entry only at a registered clock.

## 2. Research questions and how each is answered

| # | Question | Design element |
|---|---|---|
| Q1 | Current risk state (ADR, NSLR) | Per-clock, per-side risk state (section 3), described outcome-free first (S3). |
| Q2 | Sequential risk evolution across clocks | Risk-evolution descriptors (section 3.2), a bounded evolution-aware family P4 (section 6), and persistence family P3. |
| Q3 | Enter now versus wait | Per-clock action set {ENTER_PCS, ENTER_CCS, WAIT}; first-admissible P2 is the core immediate-entry policy; P3/P4 are bounded waiting rules. |
| Q4 | Independent PCS and CCS evaluation | Side-specific admissibility, parameters and support accounting; no pooled side score. |
| Q5 | Direction when both qualify | First-admissible plus a bounded same-clock conflict research question (section 6.2). |
| Q6 | Opportunity cost of waiting | Registered quantities in section 7; credit economics deferred to IR012. |
| Q7 | Incremental value of NSLR beyond ADR | Nested ADR-only versus ADR+NSLR comparison with fair registered comparison budgets (validation design section 3). |
| Q8 | Unsupported or missing predictions | State taxonomy and a-priori action table (section 5). |

## 3. State model (causal)

A decision at date d and clock t may use only information timestamped at or before t on date d, plus prior-session information released under the existing walk-forward rules. It must not use outcomes, any later clock's prediction, realized MAE of the current session, or any statistic computed over the full calendar.

### 3.1 Per `(d, t, side)` state

- `geometry_state` and reason (existing states);
- `support_state` of the prediction (supported, or unsupported with reason);
- for each registered predictor: the **underlying adverse-move forecast** (the mapped quantile per horizon, before division by strike distance), the **candidate geometry** (ISD and geometry/credit flags), **ADR** (their ratio), **NSLR**, `J`, `n` and the marginal passing counts per horizon;
- risk-evolution descriptors (3.2).

Trade state: `NOT_ENTERED` or `ENTERED(side, clock)`. After entry the session accepts no further decisions.

### 3.2 Risk-evolution descriptors (bounded; none finalized)

Evolution is described by changes between the current clock and earlier clocks of the same session, within a registered lookback measured in clocks (OPEN). Descriptors are kept separate by source so that a change in the underlying forecast is never confused with a change in geometry:

| Source | Quantity tracked | Why it is separate |
|---|---|---|
| Underlying forecast | Mapped quantile per horizon (points or return units, before geometry). | Reflects the model's view of adverse underlying movement; independent of strikes. |
| Candidate geometry | ISD (strike distance), geometry state and credit flags. | Changes with spot, VIX and the selector, not with the risk forecast. |
| ADR | Ratio of the two above. | Combined effect. The change decomposes as change in log quantile minus change in log ISD, so each ADR move is attributed to forecast or geometry. Both components are always reported alongside ADR. |
| NSLR | NSLR, J, n and the four marginal passing counts. | Probability-like state; limited dynamic range (L6) must be checked in S3. |

Derived evolution concepts (definitions registered in S1, none chosen here):

- **improvement / deterioration**: sign and size of recent change in each tracked quantity;
- **persistence**: number of consecutive clocks a registered predicate has held;
- **recovery**: predicate holds again after at least one lapse, with registered lapse length;
- **multi-horizon consistency**: agreement of the four horizon-specific marginal states (the NSLR path counts) and of the horizon-specific forecast structure, for example whether the 15/30/60/120 minute forecasts move together or diverge;
- **NSLR evolution**: change and persistence of NSLR and of its marginal counts.

Bounds: a registered maximum number of descriptors per policy, a registered maximum lookback, descriptors computed only from the same session's earlier-or-current clocks and prior-session releases, no free-form feature search. Evolution gates and thresholds are not finalized; they are parameters with a provenance class (section 8).

## 4. Design principles as testable requirements

| Principle | Testable requirement (S2) |
|---|---|
| Risk-first | Admissibility depends only on risk-state fields, geometry state and evolution descriptors. |
| Causal, chronological | Truncation test: poisoning all inputs after t leaves the decision at t unchanged. Descriptors use only clocks at or before t. |
| Independent PCS/CCS | Replacing the other side's data must not change a side's admissibility or its descriptors. |
| Max one trade | Property test: at most one entry per date. |
| Registered window and geometry | Entries outside the 24 clocks or off the registered geometry are rejected. |
| No forced trade | NO_TRADE is valid; no fallback at the last clock. |
| No retrospective best-entry | Policy code receives no outcome data; outcome joins occur only in the evaluator after decisions are sealed. |
| No mandatory pattern classification | No component requires a chart-pattern label. |
| No arbitrary scoring | No composite score or utility with unregistered weights; predicates are registered comparisons of named quantities. |

## 5. Unsupported and missing states (Q8)

Taxonomy (distinct, reportable, outcome-free):

1. `NO_SUPPORT_POOL`: pool under the registered minimum (for example April-June).
2. `NO_SUPPORT_NEIGHBOURS`: neighbours or comparable dates below limits at that clock.
3. `GEOMETRY_UNPRICEABLE`: geometry state not valid for that side.
4. `DATA_MISSING_OR_CLOSED`: missing file, closed or early-close session.
5. `PREDICTION_UNKNOWN`: no ADR or NSLR for a valid candidate.
6. `EVOLUTION_UNAVAILABLE`: a descriptor needs earlier clocks that are unsupported or absent (early clocks, gaps).

Proposed default (D-S9): in any of these states the side is not admissible at that clock, the action is WAIT, and the state is counted. No fallback to another model is implicit; fallback is a separate registered variant. Whether an evolution descriptor with partial history is computed over the available clocks or marked unavailable is a registered rule (default: unavailable, not imputed). A date with no admissible clock ends NO_TRADE.

## 6. Candidate decision-policy families

Policies are registered families with parameter lists; values are OPEN. The variant cap is fixed in S1.

| Family | Idea | Status |
|---|---|---|
| P0 Never trade | No entry. | Anchor. |
| P1 Fixed-clock entry | Enter at a registered clock on every date where the candidate is geometry-valid, regardless of risk. | Core comparator. |
| P2 First-admissible | At each clock, per side, enter if the registered risk predicate holds; first admissible clock wins. | Core policy candidate. |
| P3 Confirmed-admissible | Admissibility must persist for k clocks. | Core, tests persistence. |
| P4 Risk-evolution-aware (bounded) | Admissibility depends on the state and a small registered set of evolution descriptors (3.2): for example enter on an admissible state only when risk is not deteriorating, or on recovery after a lapse, or when multi-horizon forecasts are consistent. | Core bounded extension. Rules are examples of the family, not chosen rules. |
| P5 Wait-for-improvement | Wait when a better state is expected from prior-session transition estimates. | DEFERRED unless later evidence justifies the complexity. |
| P6 Deadline-relaxed | Predicate strictness changes by schedule as the window closes. | DEFERRED. |

Predictors are a **plug-in axis**, not policy families: R0, REF and REF-ALL can each drive any of P1-P4 (P1 uses no predictor). R1 and R2 are out of scope. Risk basis is a second axis: ADR only, or ADR+NSLR. Evolution descriptors must be reported for the underlying forecast, ISD and ADR alongside any ADR-based evolution rule, so that P4 results can be attributed.

### 6.1 Independent admissibility and first-admissible

PCS and CCS keep independent admissibility predicates evaluated each clock. P2 is a core candidate: the earliest clock at which either side is admissible triggers entry on that side.

### 6.2 Same-clock conflict (bounded research question)

When both sides are admissible at the same clock, resolution is a bounded research question, not a design assumption. Option list for registration (D-S4):

- **C1 No-trade-on-conflict**: neither side is entered at that clock and the policy keeps waiting. Side-neutral; discards some opportunities.
- **C2 Registered pseudo-random tie-break**: a deterministic function of date and protocol identity chooses the side; side-neutral in expectation and reproducible; adds noise.
- **C3 Fixed side priority**: deterministic but **not side-neutral**: it embeds a side preference. If used it is a labelled convention, never justified by the exposed Package C outcomes, and reported with the alternative.
- **C4 Comparability-based rule** (for example comparing within-side admissibility margins): excluded by default. Cross-side ADR, NSLR and normalized margins are not assumed comparable; this option needs a registered argument for comparability, which does not currently exist.

How often same-clock conflicts occur is an outcome-free S3 quantity. No side preference is introduced from observed PCS/CCS differences in Package C results, which remain exploratory.

## 7. Opportunity cost of waiting (Q6)

Without credit or P&L (IR012-IR014), opportunity cost is expressed by registered risk-based quantities:

- distribution of entry clock among entered dates and share of dates with no admissible clock;
- TradeCoverage relative to P1 on the same dates;
- SafeEntryYield and UnsafeEntryYield relative to P1 (validation design section 1);
- outcome-free within-session transition frequencies from prior sessions only (S3), informing whether deferred families P5/P6 are worth reconsidering.

**Non-executable hindsight benchmark.** A separately labelled benchmark that selects, using realized outcomes, the best clock/side per date is permitted for missed-opportunity diagnosis only. It is computed only by the evaluator, never enters policy decisions, parameter or variant selection, or any primary acceptance criterion, and is reported in a separate section labelled NON-EXECUTABLE.

## 8. Threshold and parameter provenance

Every numeric value is assigned a provenance class before registration:

- `OWNER_FIXED`: fixed by the owner with written rationale;
- `PRIOR_SESSION_LEARNED`: produced by a frozen registered procedure using only data released before the decision date;
- `GRID_REGISTERED`: a point on a finite registered grid, counted as a variant.

Learning on dates later used for confirmatory inference is prohibited. No evolution gate or threshold is chosen in S0.

## 9. Proposed research stages (revised)

All stages beyond S0 require separate owner authorization. Each ends READY_FOR_REVIEW and stops. The **exploratory development track** (S1-S4) and the **prospective confirmation track** (S5) are separate; failure to obtain a confirmatory sample does not block IR012-IR014 exploratory development, which must carry the label EXPLORATORY - NOT CONFIRMED. Exploratory closure never implies confirmatory success or production readiness.

| Stage | Purpose | Data access | Outputs |
|---|---|---|---|
| S0 | This design (revision 1). | None. | Design documents. |
| S1 | Protocol registration: owner decisions resolved; protocol, variant registry, estimands, resampling method and stream identities, multiplicity, acceptance/rejection, conformance checklist and traceability design registered for the exploratory track, plus the prospective confirmation plan. Registration precedes any authorized outcome access. | None. | Registered protocol (no outcomes). |
| S2 | Synthetic implementation and verification (causal truncation, one-trade, side independence, evolution descriptors, taxonomy, independent resampler parity). | Synthetic only. | Code, tests. |
| S3 | Outcome-free census of actual policy support from causal input availability: predictions, ADR and NSLR states, evolution descriptor availability, admissibility rates, same-clock conflict frequency, transition feasibility. **Plus a real-artifact read-only production preflight** (identities, schemas, joins, calendars, runner path) that stops before outcome scoring and result publication. | Sealed forecast and geometry artifacts; outcome artifacts are not read. Owner receipt. | Sealed census, support decision, preflight evidence. |
| S4 | Exploratory development evaluation on the already-exposed 148 dates (labelled EXPLORATORY), with a fresh real-artifact preflight for the outcome-reading path before scoring authorization. | Outcomes; owner receipt. | Exploratory report; input to IR012-IR014. |
| S5 | Prospective confirmation of frozen policies on future untouched sessions accrued after policy freeze (preferred source). Calendar registered after freeze; single execution; preflight required. | Outcomes on confirmation sessions; owner receipt. | Sealed confirmation report. |
| S6 | Review and closure; hand-off statement of what is exploratory and what is confirmed. | None new. | Closure record. |

S3 precedes S4 so that support and trade availability are known before outcomes are examined. S1 precedes all so that resampling and inference cannot drift.
