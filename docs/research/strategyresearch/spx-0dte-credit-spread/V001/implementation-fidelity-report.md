# V001 Implementation and Fidelity Report

**DRAFT_IMPLEMENTATION_PARTIAL**

## Provenance

| Item | Reference |
|---|---|
| StrategyResearch source | [StrategyResearch main at the verified source commit](https://github.com/GaryChengld/StrategyResearch/commit/650e9d116a85c8e799f6d2d0c566708cde2493a3) |
| Source commit | `650e9d116a85c8e799f6d2d0c566708cde2493a3` |
| Candidate | `spx-0dte-credit-spread`, V001 r3, Higher-Low / Lower-High Structural Credit Spread |
| Local branch | `strategy/strategyresearch-spx-v001` |
| TradeEVO implementation and test milestone | `7d968bfcc6c3bf4ea2ffc67a61f7f4431da1b2b0` |
| Authorization | Owner-authorized draft implementation and synthetic technical verification |
| Milestone acceptance | Owner accepted `DRAFT_IMPLEMENTATION_PARTIAL`. This handoff describes that milestone with the implementation and verification results preserved. |

V001 r3 defines the implemented behavior. Trading specification rev 0.3 and data specification rev 0.5 postdate the versions cited in r3. The open reconciliation and actual ambiguities are recorded in the [clarification requests](specification-clarification-requests.md). The candidate remains a conditional draft. No formal historical run, strategy performance report, freeze, paper/live registration or adoption was performed.

## Traceability and architecture

TradeEVO's app module houses instrument and market-analysis code. The existing core dependency boundary is preserved. `V001Session` is a deterministic, session-scoped evaluator with explicit timing, input history and X1 contracts. A new instance starts a new date. The evaluator is outside the backtest, REST and CLI strategy registries. Conditional execution is exercised through a synthetic interface. The three owner-pending timing values are required constructor inputs. There is no configured strategy run using the example durations.

| r3 reference | Implementation and evidence |
|---|---|
| §§2.1–2.4, 4.1 | `SessionInputs` and `V001Session` implement ET grid and causal availability, terminal bar slots, contiguous VALID prefix, fixed 10:00 ruler, VIX freshness, early-close draft behavior and new-session reset. An exchange session classification is supplied externally. `RadarsHistory` and `RadarsV001Adapter` consume the existing RADARS shape with separate provider evidence. |
| §§3.2–3.5 | Instrument-independent `Ohlc`, `CausalSwings` and `MarketStructure` implement strict candidate replacement, both-direction initialization, within-bar close confirmation, same-bar reset, immutable pivots, relation margins, strict subsequent-bar violation and range. V001 supplies the margin and direction rule. |
| §§2.6, 3.6–3.7 | `EntryEvaluation` computes the VIX-derived scales, rolling window, activity, search range and alignment intermediates. It inverts the existing TradeEVO normal CDF by bisection over the required quantile range. A synthetic test compares the quantiles to independent reference values at 1e-6. |
| §§2.5, 5.1–5.3 | `Valuations` uses the listed same-day PM-series data supplied by the contract, checks coherence and completeness, supports pair and leg values, and selects by the credit band and farther-OTM tie-break. It reuses `SpreadPricer`, `SpreadDirection` and `OptionType`. The pricing model and feed must be supplied explicitly. MODEL and QUOTE marks retain provenance. |
| §§4.2–4.3, 5.4, 7 | Entry ticks record steps 1–8, primary and secondary outcomes, dual-side structure checks and diagnostic inputs. The session submits one combination intent and consumes explicitly timestamped X1 status. It handles confirmed zero-fill cancellation or rejection, cancellation races, unresolved status and complete fills. The above-band fill flag preserves actual fill prices. |
| §§6.1–6.6 | Synthetic X1 verifies closing-debit checks, stop/target/time precedence, unavailable checks, exit retries, fill and cost fields, conditional non-atomic residual reconciliation, and official-settlement representation. A settlement record must identify the position series and verify order reconciliation. Gross P&L uses actual or settlement debit. Net P&L requires both cost inputs. |
| §9 and report questions | The evaluator emits causal, typed audit records. `V001Diagnostics` persists records in TradeEVO via `RunArtifactStore` and the existing create-only `JsonFiles` writer. `ExternalReportPath` derives the approved StrategyResearch path from strategy, version and run IDs. |

The existing SPX strategies, market view, VIX filters, pricer implementations, historical engine and RADARS producer are preserved. No market data schema change or new dependency was introduced.

## Synthetic verification

The worked-example test class has 14 invocations covering all 12 COMPLETE example IDs or variants. E14 has three exit scenarios.

| Examples | Observed result |
|---|---|
| E1 and E2 | Entry times, intermediate WAIT reasons, spread selection, credit, ruler, scales, activity, alignment values and position thresholds match the asserted results and tolerances. Fixture valuations are labeled MODEL. |
| E5 and E9 | Missing candidate values and later structure loss, and a terminal invalid-bar gap, match. E5 derives E1-equivalent pair credits from synthetic leg values and removes the 5900 leg. This makes both dependent pairs unavailable. |
| E12, E13, E15 and E16 | Stale VIX, no ruler, early-close no trade and pending bar outcomes match. Independent structure still passes in E12. |
| E14(a–c), E17a and E17b | Target, stop and time executions and their synthetic gross outcomes match. The verified order outcomes include same-tick re-evaluation after a zero-fill cancellation and managing an actual above-band fill. |
| E18 | Time-exit intent, official settlement representation, zero debit and stated synthetic gross outcome match. The most recent eligible mark remains the 15:40 mark under the inclusive five-minute rule. The example's missing-mark premise is ambiguous. A separate test verifies the truly unavailable closing-mark branch. |

The fixtures assign synthetic event timestamps where an example specifies a fill outcome without a precise event time. Assertions for decisions, reason codes and numeric expected results use the original strategy document. The distinction between no new observation and no eligible snapshot in E18 is recorded as V001-Q05.

E18 gives a 0.80 mark at 15:40 ET and describes no valuation at 15:45 ET. Its example parameters put the 15:45 decision cutoff at 15:46 and the earliest eligible observation at 15:40. The 15:40 mark is therefore eligible on the lower boundary. The fixture records the 0.80 mark with a 15:40 observation and still reaches the 15:45 time exit. With no execution before expiration and the example's official settlement value of 6010.00, the settlement debit is zero and gross P&L is +$106 on the synthetic 1.06 opening credit. A separate test supplies no eligible closing mark and reaches the same time-exit trigger. Only the mark availability claim is inconsistent. The tests retain the original expected action, reason and economics.

All 166 selected Maven tests passed with zero failures, errors or skips. The suite covers 31 new synthetic tests and 135 existing unit regressions, including pricing, options selection, market parsing and as-of views, entry and exit evaluators, the core boundary and atomic storage. The integration tests join an unchanged synthetic RADARS payload to separate timing evidence, exercise a real TradeEVO pricer with synthetic inputs, verify lifecycle invariants and confirm create-only trace storage. The regression selection excludes historical backtests and historical strategy replay.

| Preserved verification | Tests passed |
|---|---:|
| Reusable market analysis | 4 |
| V001 worked examples | 14 |
| V001 synthetic integration | 13 |
| Existing app unit regressions | 127 |
| Existing core unit regressions | 8 |

## Conditional implementation choices

The table records how the accepted draft behaves. It distinguishes policies exercised in synthetic tests from requirements still awaiting StrategyResearch or owner decisions.

| Area | Current draft behavior |
|---|---|
| Clock and calendar | The caller supplies the exchange-day classification and all three timing durations. The 1-minute evaluation delay, 10-minute bar grace and 5-minute valuation age are example fixtures. Closed days schedule no ticks. An early-close day emits an administrative no-trade result. The nominal normal-session exit grid ends at 15:45, with outstanding order processing continuing on the grid. |
| RADARS evidence and bar finality | Raw RADARS labels and values are joined to separate timing and usability evidence. A delivery at the exact grace deadline can qualify. Equal-availability deliveries precede missing declarations, and ties among deliveries retain provider row order. A first delivery fixes VALID or INVALID. Later events are logged as late or ignored revisions. Missing slots can also become terminal on declaration or deadline. |
| VIX ties and daily ruler | VIX eligibility uses inclusive observation and availability boundaries. The latest observation favors the latest arrival on a timestamp tie. The ruler's earliest eligible observation favors the earliest arrival on a timestamp tie. Exact ties fall through to supplied row order. The ruler is formed at 10:00 only. The opening-bar condition takes priority while that bar is unavailable, and a later valid opening bar does not restore the ruler. |
| Valuation and listings | Use the latest eligible full snapshot in the inclusive observation window. If multiple eligible snapshots share its newest observation time, valuation is unavailable. Require listing evidence for the relevant side and same-day PM series. Conflicting series or equal-availability conflicting strike sets make the listing unavailable. Only after an eligible snapshot can a known empty listing return EMPTY. |
| Mark convention | Round pair values to two decimals using half-up rounding. Use a direct pair mark when valid, unless both usable legs imply a different rounded mark. If an explicit direct mark is unusable, treat the pair as unavailable. An absent direct mark can be derived from two usable legs. Zero counts as supplied. Provider quality and permitted value domains remain subject to C3. Alignment uses the nominal bar close while B8 is open. |
| Entry and monitoring | Use the r3 draft envelope, including its fixed evaluation grid and provisional early-close rule. Report `WAIT_NO_STRUCTURE` with both side diagnostics and a separate active-side failure. For SELL_LIMIT, use the 1.00 credit floor and one interval validity. Permit a 12:00 signal to be resolved after that signal. Manage an above-band fill at the actual credit and flag it. |
| Execution and settlement | Use a correlated X1 report with occurrence and availability. Cancel a reported working order once after its resolution time arrives, and keep the order unresolved until status is known. A confirmed zero-fill entry can return to SEEK within the window. A zero-fill exit can retry before 16:00. Non-atomic reports in tests already identify reconciled residual exposure, which the draft attempts to flatten. A matching official settlement with reconciled exposure closes a position after a prior exit trigger. An unresolved late entry without an exit trigger has no terminal settlement reason in the draft. The local grid can poll unresolved states through 23:55 without asserting that they are resolved. |
| Reporting | Calculate gross results from fills or settlement debit. Net remains unavailable without both cost inputs. Retain quote/model labels and mark versus execution times. Counterfactual paths and empirical hypothesis results require separate authorization and evidence. |

## Reporting readiness

The internal session trace records both clocks, before/after states, input status and anomalies, all entry steps, pivots and confirmation times, structure margins, available VIX observation and arrival, range/volatility/activity, candidate marks and provenance, selection and alignment, order and cancellation events, actual fills, exit checks and closure. Records are stored under `runs/<run-id>/artifacts/`. Each trace records the exact source and TradeEVO commits and timing configuration.

| Hypothesis | Evidence available to an authorized future report | Further dependency |
|---|---|---|
| HYP-1 | Trigger mark, pivot, first evidenced crossing bar and input completeness | Intrabar crossing time and full implied-vol change require suitable market/valuation data. A bar identifies an interval. |
| HYP-2 | Entry proximity, price and causal bar path for excursion summaries | Full exposure path and actual execution evidence, including intrabar fill uncertainty. |
| HYP-3 | Causal activity and step results plus subsequent captured bar slots | Subsequent movement is hindsight. Calculation requires a complete authorized path and a defined window. |
| HYP-4 | Entry valuation geometry, spot, actual opening credit and mark/trigger times | Theoretical decay assumptions and an approved valuation model are necessary for a comparable model target time. |
| HYP-5 | Side, opening credit, trigger and actual closing debit | Fill coverage and source conventions for side comparisons. |
| HYP-6 | Reasons, pivots and session trace | Classification of skipped one-way sessions uses an authorized hindsight definition. |
| HYP-7 | λ and alignment where a spread is selected, with complete candidate information when available | λ is undefined for WAIT_NO_CONTRACT unless StrategyResearch defines a separate report-only statistic. |

Cost assumptions, quote comparability, official settlement, concentration and counterfactual results require authorized data and approved analytical methods. The timing and coverage limits also affect exposure around announcements. No announcement input was established for V001. A future publication must use the owner-approved branch and canonical `strategies/<strategy-id>/versions/<version-id>/reports/<run-id>-analysis.md` path. Raw data, logs and run artifacts stay in TradeEVO.

## Before freeze

- Resolve B1 envelope and risk budget, B2 early closes, B3 timing, B4 entry credit floor and order lifetime, B5 monitoring cadence, B6 above-band fills, B7 bar gaps and revisions, B8 valuation underlying reference, and B9 residual flattening. B10 records authorization to save the draft.
- Confirm C1–C7 using the [RADARS contract and readiness matrix](../../radars-tradeevo-interface-contract.md). Supply a causal capture contract, exact calendar and series/listing/valuation interfaces, and X1 policies for cancellations, fills, costs, residuals and settlement.
- Reconcile the current domain revisions, including ruler recovery, snapshot details, E18 and handling of fills reported after the management grid. Synchronize any approved specification revision under V001, then reverify fidelity. The owner separately decides freeze and any formal test authorization.
