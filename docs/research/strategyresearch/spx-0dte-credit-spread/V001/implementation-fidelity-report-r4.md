# V001 r4 implementation fidelity report

**V001 r4 · DRAFT · NOT VALIDATED · NOT FROZEN**  
**Historical evaluation NOT AUTHORIZED · historical conventions NOT ACCEPTED**

| Provenance | Verified reference |
|---|---|
| StrategyResearch specification | `fac43e87fda13ce885a8acc621ebd0a77084431b`, verified against repository main. The five published r4 records are authoritative. The current task authorizes engineering synchronization only and leaves the published research status unchanged. |
| Previous strategy specification | V001 r3 at `650e9d116a85c8e799f6d2d0c566708cde2493a3`; prior technical handoff, not the r4 authority |
| TradeEVO checkout and remote | `GaryChengld/TradeEvo`, branch `strategy/strategyresearch-spx-v001`, local and remote HEAD `55ccc6e5f5fbd34867b05bd504d389e49676aa56`. Prior implementation `7d968bfcc6c3bf4ea2ffc67a61f7f4431da1b2b0` is in its history. |
| Current engineering evidence | Uncommitted working-tree diff based on that HEAD. Existing untracked r3 review copies were identified and preserved. No other unexpected baseline changes were present. |
| Verification scope | Synthetic strategy fixtures and existing unit regressions. Historical observations, historical replay, backtests and profit evaluation were outside this work. |

## E1 impact matrix and fidelity

| Specification and class | r3 and existing implementation | Required r4 and implementation change | Verification and dependency |
|---|---|---|---|
| §§1, 3.1–3.7, 4.1 — UNCHANGED / REUSE | Causal swings, HL/LH integrity, session range, VIX ruler formula, activity ratio, spread construction and alignment already existed. | Preserve formulas, pivot state, numerical entry/exit parameters, one spread budget, early-close no trade, use of nominal spot, and no re-optimization. Timing constants are now fixed per OD-7. | E1, E2, E13, E15, E23, mirrored CCS and normal inverse CDF checks. Explicit calendar classification still requires C4. |
| §§2.1–2.4 — MODIFY, data semantics | r3 accepted separate evidence, but provider-order ties could choose an arbitrary bar or VIX point. Ruler precedence and first-event handling were conditional. | First decisive batch wins. A delivery beats an equal-time declaration, identical duplicate deliveries count once, different deliveries invalidate, and revisions or late arrivals cannot change the status. VIX resolves latest arrival at chosen observation and discards conflicting observations. Ruler is evaluated once at 10:00 with explicit bar-first failure. | E9, E12, E13, E16, E16b/c, E23, E24/b and equal-time tests. Full and incremental bar checks agree for each independent prefix tested; the swing component retains prefix equivalence checks. C1/C2 evidence remains open. |
| §§2.5, 3.7, 5.2–5.3 — MODIFY, valuations | r3 direct marks could be rejected by a leg cross-check; an empty candidate set still needed a snapshot. Mixed sources lacked a declared run selector. | One declared MODEL or QUOTE source; coherent completion and per-record availability; newest distinct same-time conflict without fallback; valid direct mark takes precedence, invalid direct is final; leg fallback only for an absent direct record. Check [0, width] before half-up rounding. Preserve coarser precision and zero. Compare direct and derived only for audit. Empty sets do not require a snapshot; scale fields become NOT_APPLICABLE without selection. | E5, E5b, E18/b and range, zero, tie, source, rounding and empty-set tests. C3 series/listings and snapshot evidence remain open. |
| §§4.2–4.5, 5.4 — MODIFY, decision and execution semantics | r3 polled order reports at grid cutoffs and entry checks could run with incomplete prerequisite logic. | Independent availability clock, explicit prerequisite checks, both structure outcomes and unqualified WAIT_NO_STRUCTURE. Noon remains the final signal. Consume fills at availability, manage late normal fills through the final exit grid and reconcile early zero-fill finality before a coincident grid. | E1, E9, E12, E16, E17a/b, E21/a, E23 and noon boundary tests. C5/C6 provider contracts remain open. |
| §§2.7, 4.3, 6–7 — NEW COMPONENT / MODIFY, infrastructure and execution | r3 inferred execution by polling, had a single residual intent, and could infer closure from a settlement event. | X1 sequenced per-leg reports, explicit expiry and finality, independent timer and cutoff, one cancel request at expiry while unresolved, separate 16:00 cancellation sweep, no submission at or after cutoff. After an exception wait for all orders to become final and close only reconciled residual exposure. Keep ordinary grid exit checks unchanged. `FillLedger` is reusable and contains no V001 rules. | E14, E18c/d, E21/a, E22 and E22c, same-instant ordering, duplicate identity and cutoff tests. X1 adapter and guarantees remain external. |
| §§4.3, 6.3, 7, 8 — MODIFY / EXTERNAL DEPENDENCY, accounting | r3 computed a result using reported spread debit or assumed-reconciled settlement. | Explicit terminal time, verified final quantities, per-fill identity and signed cash flow, settlement on the final residual only, exception outcomes and SUPERSEDED audit. Net is unavailable if required final order costs are unavailable. | E18–E18d, E21–E22c and duplicate and post-final tests. Verified settlement, costs and ongoing provider finality remain external. |
| §§9–12 — MODIFY, diagnostics | r3 causal traces lacked the full dual-clock record and some specified result labels. | Store revision-qualified r4 traces, ordered X1/X2 events, input conflicts, entry steps, two structure diagnostics, candidate marks and leg diagnostics, cutoff and trigger timestamps, terminal accounting and superseded outcomes. Keep the existing artifact writer and destination resolver. | Synthetic RADARS and storage integration plus full versus incremental event trace. No HYP outcomes were measured. |
| §1.3, F15–F16, F20–F21 — EXTERNAL DEPENDENCY / BLOCKED, historical assumptions | Existing simulation and pricers have partial capability. No matching V001 historical adapter or accepted conventions exist. | Carry G1–G7 into the proposal, enforce the 16:00 strategy cutoff, and keep modeled values and actual events distinguishable. U1/U2 remain conditional. Do not reuse the r3 historical limitations as r4 policy. | See the [interface assessment](../../radars-tradeevo-interface-assessment-r4.md) and [historical contract proposal](historical-evaluation-contract-proposal-r4.md). No historical readiness or guarantee acceptance. |

OD-1, OD-3, OD-5 and OD-6 retain the envelope, actual-credit monitoring and early-close rules. OD-2 and OD-4 govern the event-clock lifecycle. OD-7 through OD-9 govern causal inputs, valuation and diagnostics. Q01–Q09 are reconciled in r4: final signal and late fills, ruler precedence, arrival conflicts, valuations, E18, execution finality, dual structure codes, E5 and λ. F17–F21 are reflected in the expiry timers, terminal time, residual settlement, first decisive bar event, guarantee boundaries and 16:00 submission invariant. See the [remaining conditional and exceptional issues](specification-clarification-requests-r4.md).

## E3 synthetic fidelity

The baseline r3 suite of 166 tests was rerun without failures before editing. It is r3 evidence. The r4 run passed **188 tests**, comprising **53 synthetic tests** (21 worked-example invocations in `V001ExamplesTest`, 12 in `V001ExecutionTest`, 16 integration cases and 4 swing tests) and **135 existing unit regressions**. Both modules completed with no failures, errors or skips. Verification used the Maven wrapper in offline mode with Java 25 and an explicit unit-test selection. No historical or strategy-evaluation command was invoked.

The table covers all 25 COMPLETE example IDs and all three E14 subcases. Tests use the published tolerances and the stated synthetic clock. When a fixture supplies unspecified per-leg values or a fill time, it does so only to reproduce the asserted synthetic total.

| Example | Test ID | Expected | Actual | Status |
|---|---|---|---|---|
| E1 | `e1PcsEntry` | Side-specific structure waits, documented scales/alignment, PCS 5940/5930 at 1.06 | Matching decisions, values and 10:35 first exit check | PASS |
| E2 | `e2WaitExtendedThenEntry` | WAIT_EXTENDED then PCS 5945/5935 at 1.12 | Matching selection, pivots and first exit check | PASS |
| E5 | `e5IncompleteValuationThenStructureLost` | Unavailable two pairs, then S3 | WAIT_NO_VALUATION then WAIT_NO_STRUCTURE with specified skips | PASS |
| E5b | `e5bInvalidDirectPairPreventsFallback` | Invalid direct is final despite valid legs | Pair unavailable; leg-derived diagnostic present | PASS |
| E9 | `e9InvalidBar` | INVALID, step 2 DATA_GAP | DONE_NO_TRADE and required dependent skips | PASS |
| E12 | `e12StaleVixStillEvaluatesStructure` | WAIT_VIX_STALE with structure pass | Step 4 PASS, steps 5–8 NOT_EVALUABLE | PASS |
| E13 | `e13NoRuler` | NO_TRADE_NO_RULER at 10:00 | Matching permanent reason | PASS |
| E14a | `e14ExitPrices[EXIT_TARGET]` | Trigger 0.31; actual debit 0.33; gross +73 | EXIT_TARGET and matching debit/gross | PASS |
| E14b | `e14ExitPrices[EXIT_STOP]` | Trigger 2.15; actual debit 2.30; gross −124 | EXIT_STOP and matching debit/gross | PASS |
| E14c | `e14ExitPrices[EXIT_TIME]` | Trigger mark 0.55; actual debit 0.60; gross +46 | EXIT_TIME and matching debit/gross | PASS |
| E15 | `e15EarlyClose` | NO_TRADE_EARLY_CLOSE | Matching reason and no orders | PASS |
| E16 | `e16PendingBarAtCutoff` | WAIT_BAR_PENDING, steps 4–5 skip | PENDING at 10:31; dependent checks skipped | PASS |
| E16b | `e16DistinguishesFirstDecisiveEvent[E16b]` | Declaration wins; late valid delivery ignored | PENDING then MISSING, LATE_BAR and permanent DATA_GAP; prefix parity | PASS |
| E16c | `e16DistinguishesFirstDecisiveEvent[E16c]` | Delivery wins; later declaration ignored | PENDING then VALID, MISSING_DECLARATION_IGNORED; prefix parity | PASS |
| E17a | `e17aExpiryFinalityBeforeSameGridEvaluation` | 10:36 expiry finality, wait code, same-grid evaluation | Exact event precedes grid; no fill or cancel request after finality | PASS |
| E17b | `e17bFillAboveBand` | Actual 1.23, above-band flag and unrounded thresholds | IN_POSITION, flags and thresholds 0.369 and 2.46 | PASS |
| E18 | `e18TimeExitAndSettlement[E18]` | Use 15:40 mark at 15:46; settlement, +106 at 16:20 | 0.80 mark retained, EXIT_TIME_SETTLED, terminal 16:20 | PASS |
| E18b | `e18TimeExitAndSettlement[E18b]` | 15:35 mark eligible at 15:40 only; time exit without mark | 15:45 missing mark; same settlement and gross | PASS |
| E18c | `settlementCannotFinalizeAnUnresolvedOrder[E18c]` | 15:51 cancel, settlement at 16:20, complete close available 16:30, gross +21 | Interim outcome absent; EXIT_TIME at 16:30, zero residual settlement | PASS |
| E18d | `settlementCannotFinalizeAnUnresolvedOrder[E18d]` | 16:30 zero-fill finality, settlement on full residual, gross +106 | EXIT_TIME_SETTLED at 16:30 with one application | PASS |
| E21 | `e21LateEntryAfterLastExitGridIsFlattenedAtEventTime` | Late entry at 15:50, combination flatten, +66, no normal trigger | EXCEPTION_FLATTENED after 15:50:20 debit; no EXIT_TIME | PASS |
| E21a | `e21aLateEntryBeforeLastExitGridIsManagedNormally` | Late fill at 10:37, IN_POSITION, first check 10:40 | Matching lifecycle and flags; no unfilled code | PASS |
| E22 | `e22NonAtomicFillWaitsForFinalityThenFlattensOnlyResidual` | Cancel at 10:32:10, wait, buy one at 10:32:40, −15 | Exact residual/clock, terminal EXCEPTION_FLATTENED, no re-entry | PASS |
| E22c | `e22cCorrectiveExpiryAndRetryRunOutsideGrid` | Timer at 10:37:40; finality/retry at 10:37:55; −20 | Matching timer, one-leg order and terminal amount | PASS |
| E23 | `e23OpeningBarFailurePrecedesMissingVixReference` | DATA_GAP takes precedence over no VIX ruler | Step 1 DATA_GAP, steps 4–8 skipped and DONE_NO_TRADE | PASS |
| E24 | `e24VixConflictAndLatestArrival[E24]` | Conflicted 10:30 excluded; 10:29 value 15.80 and PCS | Matching value, flag and selection | PASS |
| E24b | `e24VixConflictAndLatestArrival[E24b]` | Latest arrival 15.90 wins and PCS | Matching value, no conflict, same selection | PASS |

Additional invariants exercised: event watermark admission; incremental versus batched event traces; expiry notification does not imply finality; terminal accounting never precedes all final statuses; duplicated fill cannot change exposure; post-final novel fill can supersede an outcome; simulated 16:00 cutoff and last grid precedence; out-of-range, unavailable and cross-source marks; exact half-up rounding; and one complete corrective combination when both legs eventually fill.

## Remaining engineering gates

- Historical mode is **NOT_READY**. Obtain owner review of the C1–C7/G1–G7 conventions, establish source and calendar coverage, implement the historical adapter, verify its bounds on synthetic fixtures, and obtain formal readiness acceptance, freeze and separate evaluation authorization before any replay.
- Paper is **NOT_READY**. It still needs verified forward inputs, scheduling, execution simulation, recovery and position reconciliation.
- Live is **NOT_READY**. It needs production market data, broker integration, guarantees or owner risk policy for exceptional cases, and settlement/recovery evidence.

The review diff changes only V001 draft code, the reusable fill ledger, V001 synthetic tests and revision-qualified technical documentation. Existing r3 Git history, prior handoff evidence, other strategies and the canonical RADARS schema are preserved. No numerical strategy setting was optimized, no historical convention was accepted and no StrategyResearch record was changed.
