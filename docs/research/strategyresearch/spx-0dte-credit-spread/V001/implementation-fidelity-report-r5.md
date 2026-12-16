# V001 r5 implementation fidelity report

**Owner review · DRAFT · NOT VALIDATED · NOT FROZEN.** StrategyResearch V001 r5 at design commit 86e93134bd6f8049b7bee9fe99409039dc88ebb0. The current governance publication is 0d12d392a9511aed92b5bece5e104badf6e129f9. The two commits have identical V001 version documents. The present Owner instruction authorizes this technical implementation and synthetic verification after the publications. Earlier authorization statements remain part of the published record.

## Baseline and evidence scope

| Reference | Verified |
| --- | --- |
| TradeEVO repository and branch | GaryChengld/TradeEvo, strategy/strategyresearch-spx-v001 |
| Starting and final local HEAD | 82b794a978ffd3f9be00edeab74cd89e1f6df96b, r4 adapter checkpoint |
| Ancestors | 022c9af66ef37e16135985e8c054aaf7971462b3 r4 implementation, 7d968bfcc6c3bf4ea2ffc67a61f7f4431da1b2b0 r3 implementation |
| Local origin tracking ref | 55ccc6e5f5fbd34867b05bd504d389e49676aa56 |
| Starting worktree | Unstaged owner-approved normalization changes in V001HistoricalInputs and V001HistoricalAdapterTest, untracked StartLabeledBarGrid and its tests, prior r3 handoff copies and r4 source-qualification evidence |
| Final worktree | Uncommitted r5 delta on that baseline. Existing work, hashes and earlier evidence remain in place. StrategyResearch was read at the pinned revisions. |
| Scope | Synthetic fixtures and existing repository tests. No historical data was used as a strategy or simulator input. |

The Git object table below pins the exact documents read. Domain requirements are trading specification rev 0.4, data specification rev 0.6, and research objectives rev 0.3. Current strategy, decision log, open questions, shared RADARS contract, boundaries, research memory and isolation acceptance informed the operating scope. Q005 applies to deployment governance and does not qualify an operating mode.

| Document | Commit | Git blob | SHA-256 |
| --- | --- | --- | --- |
| versions/V001/strategy.md | 86e9313 | a444e8f6f424e9a782ebae3b2a9549cb9c02ab1d | 6080feb38f944cefa77491867d7624e34645b430bf874d87f94e039c84f9a63f |
| versions/V001/design-rationale.md | 86e9313 | 9ad7f79a1f698d9ce22c33e353850ad116d097e4 | 729e8918a6bdcf263cbf81feedad1850fe4e8250eb08ec8101a39ac156aa748d |
| versions/V001/change-rationale.md | 86e9313 | 5719b91469dd55bad016b73d4684ad14a2805613 | e142b26066144709e3fac8e7cf1ef33164bdc5d63f99de4dea2559659650447b |
| versions/V001/critical-review.md | 86e9313 | 6e16c736cb44e95e15662132cd4650907626dad5 | 98e103ee00c5aaa2ff57f15098f1e1c605142c5a4efa5a8374895be47e905fd5 |
| versions/V001/report-questions.md | 86e9313 | 147f3afa172f58f9eb6071e4e83e9d73255b8ed8 | 33dbede2c7a3f9df673318bfc9fcd6bfa4928248835cd8ea9483a0e4ba1c2119 |
| trading-specification.md | 0d12d39 | 465f00ea7a26f5d3f4cf938be46327f1e77cfa7d | 0058a0d94e8d2a135a65641d8799b6ffb168d9d412e45f2b8c7ddc7e92b03b61 |
| data-specification.md | 0d12d39 | b1fd95989ac8e4d9965057d9b5a7cbd3d073364d | f7f0783509c49b3c07821ca94d37cd86c166fa386477f2eaeb9495bab6f07e12 |
| research-objectives.md | 0d12d39 | ac89b3e0deae4d7598b8da43d874e444d9aa52e9 | ea455e478f5b95a93142b8bd55ad272f29ec4d9e710322ef2a7c18f4e7da233c |
| interfaces/radars-tradeevo-interface-contract.md | 0d12d39 | be4b20cf243cbe84266a250f87f289bba9a7257e | 0664cb4634d81dba4385a87d61373af66aef9d52f981faa2e64aea77f39a0afd |
| current-strategy.md | 0d12d39 | 24b05ef2596c5db38a5468992daae1b852ff4da6 | f493e25c07ee795496e3ad90b5346ccf77a600037993c83961fb91195177d742 |
| memory/decision-log.md | 0d12d39 | 785eeda7af52246a3f6737b40d8832780ec6936f | b9f540364c54cfaec28ce76b499d7f878c9127947de246f8a2760bae742e8d68 |
| memory/open-questions.md | 0d12d39 | c937f569392b4afb1cb32cfc89fa276373f02d31 | 67717fe5e81f5439c269c18bf9f45283005bf8140ab4dfb43792bfbc4b4a08f1 |
| methodology/isolation-acceptance-v001-gov-001.md | 0d12d39 | 812de6185622f9e62f68371001c9fcca6e194d5a | 3cc70ee7cd6cc89a76f1dfc31c5794557f90c04d364f85648c645dbc7d47634f |
| methodology/boundaries.md | 0d12d39 | ac745673ee973a0d24a28f1dcd83b7db55880dde | c4ff7635fbcd2d3afa784b972b31496a9a8181a4b73d78dc7450e6445372d50f |
| methodology/research-memory.md | 0d12d39 | aa1967334de39bc80d4ced5b6f6a53c6e9f952ff | ae70f1901d9b9a5a820cbe21028b894b4570fbd70108eaf5fa9cb75e0c1ed8b4 |

## Complete r4 to r5 normative delta

| Change and authority | Implementation | Verification |
| --- | --- | --- |
| OD-10, §§1.3, 2.2a, 2.4. At the 10:00 nominal evaluation fix f at 1 for VALID bar 1 or 2 for MISSING bar 1 plus VALID bar 2. All other relevant combinations fail as a ruler data gap. | V001Session selects the path once at 10:01 ET from causal terminal statuses. Invalidity is distinct from missingness. Eligibility uses the original slots. SessionInputs retains first-decisive-event rules and enforces the revised bar-2 terminal bound Δ_grace ≤ 20 min + Δ_eval. | E23, E25a–c, invalid bar 2, grace boundary and late delivery. |
| §2.4. S_ref = C_f and unchanged U. | V001Session takes the initialized bar's close and existing VIX reference. Bar-origin diagnostics survive a missing VIX ruler. | E23, E25a, E25b, E25e and missing VIX with valid fallback. |
| §§3.2–3.3. Start the contiguous valid swing sequence and session extrema at f. Initialize candidate high/low from bar f with direction NONE and existing causal rules. | Bidirectional swing engine consumes the contiguous observed prefix beginning at f. EntryEvaluation emits one-based expected-slot indices for pivot occurrence and confirmation. This changes the reported index base for BAR1 as well. The reusable engine retains its local zero-based indices. | E25b exact pivot sequence, opposite initial extreme, same direction rules, session range, late arrival and prefix recomputation. |
| §3.6. w = min(w_max, n_T − f + 1). | EntryEvaluation applies the existing 12-bar cap to observed slots and the original range, scale and ratio formula. Spot is the close of the final expected bar when eligible. | E25b gives 11 observations at 10:30, E25e compares both paths, additional cap test gives 12 at later decisions. |
| §4.4 step 2. Require VALID bars f..n_T, with only the explicit opening exception. | EntryEvaluation checks the expected slot slice and preserves missing, invalid and pending precedence. Original history and clock remain available on the tick. | E9, E16/b/c, E23, E25c/d and invalid bar 2. |
| §§9, 11 and report-questions §J. Report init_path, f and both opening statuses. Emit OPENING_BAR_MISSING whenever bar 1 is MISSING, including unsuccessful fallback. | V001Session Tick exposes init_path, f, bar1Status and bar2Status. PENDING indicates that a terminal status is still unavailable at the grid. The missing flag is emitted once at the first grid that sees terminal MISSING. These fields support grouping by BAR1, BAR2_FALLBACK and NOT_INITIALIZED. | E23, E25a–d, pre-init diagnostics case and r5 JSON artifact test. No historical aggregates were produced. |
| §§10–12 and change-rationale rows 27–29. Revise E23, add E25a–e and acceptance criterion 11, update provenance. | The r5 artifact and session tag pin the design commit. The new and revised examples live alongside the prior acceptance suite. | Targeted and full Maven verification below. |

Session time, expected numbering, availability, entry windows, spread/credit policy, alignment, expiry, profit target, stop, time exit, position limits, partial-fill handling, finality, reconciliation and settlement rules retain their specified formulas and parameters. The fallback can change trading decisions. The evidence below supports the exercised cases and does not establish full r4/r5 behavioral equivalence.

## Acceptance coverage and test results

| Examples | Evidence |
| --- | --- |
| E1, E2, E5, E5b, E9, E12, E13, E14 (all three subcases), E15, E16, E16b/c, E17a/b, E18/b, E23, E24/b | V001ExamplesTest. E23 now requires both opening slots to be missing and validates its precedence and diagnostics. |
| E18c/d, E21/a, E22 and E22c | V001ExecutionTest. Covers order finality, residual settlement, execution exceptions and independent cancellation timers. |
| E25a–e | V001R5OpeningTest. Tests the normal path, fallback entry and its calculations, invalid first bar, later missing bar and formula/clock preservation. |
| Additional r5 engineering cases | V001R5OpeningTest tests invalid bar 2, missing VIX after origin selection, late bar and incremental/batch equality, observation cap and grace bound, and initial low candidate plus pre-initialization diagnostics. |
| Historical adapter synthetic integration | 13 V001HistoricalAdapterTest invocations, including the existing start-label/boundary test updated for the r5 fallback. It checks the same missing opening slot, excluded close row, original hash, evidence ordinals and causal availability, and verifies the fallback submit on the original clock. Six HistoricalAtomicSimulatorTest invocations retain synthetic matching and lifecycle evidence. |
| Source and general regression | StartLabeledBarGridTest and CausalSwingsTest cover untouched source geometry and generic swing behavior, with V001IntegrationTest covering timing, artifacts and other integration cases. |

All 30 COMPLETE examples ran as 32 normative acceptance invocations, including the three E14 subcases. The targeted suite passed 84 tests (32 normative invocations, 33 other engineering/integration cases, 13 adapter integration cases and six historical simulator cases). The full Maven reactor passed 694 tests (63 core and 631 application), including 610 outside the focused selection. Both runs completed with zero failures, errors or skips.

## Interface and historical contract dependencies

| Interface | Current acceptance and remaining dependency |
| --- | --- |
| C1 SPX bars | OPEN. Preserve Owner-confirmed Yahoo Finance start labels and regular-session boundary handling. Establish usable first-release timing and quality/missing semantics. The modeled delay is conditional. |
| C2 VIX | OPEN. Actual observation and arrival semantics, first-release vintage and accepted causal coverage. |
| C3 series, listings and valuations | OPEN. Exact as-of PM series qualification, listing convention, MODEL configuration and coherent eligible snapshots. Synthetic marks and strikes are conditional inputs. |
| C4 session calendar | OPEN for operating-mode acceptance. Preserve versioned calendar and verify any additional expiry/operating-mode evidence. |
| C5 order lifecycle | OPEN. Historical simulator is synthetic engineering evidence. Accept provider or simulator identity, event ordering and finality by scope. |
| C6 fills, slippage, latency and fees | OPEN. Matching, fill and cost conventions require explicit approval. Unknown fees keep net accounting unavailable. |
| C7 settlement | OPEN. Official historical value and causally available settlement evidence are distinct. Exact series mapping and the availability convention require approval. |

G1 limit, G2 fill structure, G3 finality, G4 no fills after finality, G5 fill-time bound, G6 event identity/order, and G7 settlement availability are individually **NOT ACCEPTED**. Synthetic cases exercise the internal contracts. They do not establish source, simulator or broker guarantees in service. U1 and U2 remain conditional on the relevant approved contract.

No material ambiguity in OD-10 was found. The end-label interface remains available for callers with separately qualified sources, while the historical Yahoo archive uses its existing start-label projection. The strategy explicitly keeps INVALID distinct from MISSING. The shared trading and data documents retain their published revisions, and L3 records the question of reflecting the owner amendment in those domain documents. Before the ruler cut, PENDING is a causal diagnostic snapshot of an unresolved or not-yet-evaluated slot. Report consumers should use f when present and retain the initialization-path denominator. No production feed, broker interface, or accepted historical evaluation environment was established.

| Mode | Readiness |
| --- | --- |
| Implementation | V001_R5_IMPLEMENTATION_READY_FOR_REVIEW |
| Historical | BACKTEST_READY NOT_READY, contract and separate Owner authorization pending |
| Paper | PAPER_TRADING_READY NOT_READY, forward-input and execution evidence pending |
| Live | LIVE_TRADING_READY NOT_READY, production data, execution and settlement evidence pending |

## Exact r5 file inventory and reproduction

| Path relative to TradeEVO | r5 change |
| --- | --- |
| tradeevo-app/src/main/java/com/tradeevo/strategies/spxv001/V001Session.java | Fixed opening origin, ruler reference, prefix selection, provenance and trace |
| tradeevo-app/src/main/java/com/tradeevo/strategies/spxv001/SessionInputs.java | Slot status, origin-aware contiguous prefix, bar-2 timing bound |
| tradeevo-app/src/main/java/com/tradeevo/strategies/spxv001/EntryEvaluation.java | Observed-slot completeness/activity and absolute pivot diagnostics |
| tradeevo-app/src/main/java/com/tradeevo/strategies/spxv001/V001Diagnostics.java | Explicit pivot-index basis in the serialized session trace |
| tradeevo-app/src/main/java/com/tradeevo/strategies/spxv001/V001HistoricalAdapter.java | Explicit pivot-index basis and clarified r4 baseline field in the adapter manifest |
| tradeevo-app/src/test/java/com/tradeevo/strategies/spxv001/V001ExamplesTest.java | Normative E23 updated |
| tradeevo-app/src/test/java/com/tradeevo/strategies/spxv001/V001R5OpeningTest.java | E25a–e and engineering cases added |
| tradeevo-app/src/test/java/com/tradeevo/strategies/spxv001/V001HistoricalAdapterTest.java | Existing uncommitted source-normalization test retained and its r5 strategy expectation updated |
| tradeevo-app/src/test/java/com/tradeevo/strategies/spxv001/V001IntegrationTest.java | R5 artifact revision and serialized opening diagnostics |
| docs/research/strategyresearch/spx-0dte-credit-spread/V001/implementation-fidelity-report-r5.md | This internal Owner-review report |

Tradeevo-app source normalization production files and tests from the starting worktree are outside the r5 production delta. No code, fixtures, individual test records, logs or outcomes were transferred to Claude or StrategyResearch. Implementation and release remain separate. The next step is Owner review of this diff and any separately authorized technical handoff. Historical contract acceptance, freeze and execution would require their own authorization.

Run from TradeEVO in PowerShell with JDK 25 and the Maven wrapper cache. The temporary path below is for test fixtures and artifacts only.

~~~
$env:JAVA_HOME='C:/Program Files/Java/jdk-25.0.4.1'
$r5Temp = Join-Path (Get-Location) 'tradeevo-core/target/v001-historical-test-temp'
New-Item -ItemType Directory -Force -Path $r5Temp
$env:TEMP=$r5Temp
$env:TMP=$r5Temp
.\mvnw.cmd -o "-Djava.io.tmpdir=$r5Temp" "-Dtest=V001*Test,HistoricalAtomicSimulatorTest,StartLabeledBarGridTest,CausalSwingsTest" "-Dsurefire.failIfNoSpecifiedTests=false" test
.\mvnw.cmd -o "-Djava.io.tmpdir=$r5Temp" test
~~~


## Engineering checkpoint review addendum

Disposition DOCUMENT_LEVEL_FIDELITY_REVIEW_ACCEPTED records the Research Coordinator's review of the complete report. The checkpoint includes the source normalization as a separate preceding commit. The immutable commit IDs and final regression evidence are recorded in the r5 historical contract proposal. Earlier baseline and verification sections describe the reviewed pre-checkpoint worktree.

### Diagnostic compatibility

V001 r5 session trace and historical-adapter manifest expose pivotIndexBasis = ONE_BASED_EXPECTED_SESSION_SLOT. The fields index and confirmationIndex in a V001 r5 pivot both use expected session slot numbering. Consumers should dispatch on the revision and index basis before joining to candle arrays. In a full expected-slot array the offset is index minus 1. In a contiguous observed-array slice beginning at f the offset is index minus f. Use the pivot and confirmation timestamps when joining sparse or later-gap data. Legacy r4 artifacts retain their existing zero-based indexing. Consumers should reject an unknown schema or index basis. CausalSwings and its local indexes are unchanged. The historical adapter's strategyCheckpoint field identifies the r4 baseline. The committed r5 implementation is pinned by the separate engineering checkpoint.

### Opening diagnostics and denominators

R5 §9 names OPENING_BAR_MISSING a log flag and defines it for terminal MISSING bar 1 regardless of fallback. E23 and E25b show the two outcomes. Section 11 separately requires initialization fields at every decision. The flag is emitted once at the first decision grid that sees terminal MISSING. bar1Status persists as MISSING on later assessed grids. The two diagnostics support event auditing and session classification respectively. No timing or strategy code correction was needed for this flag.

Classify each uniquely identified session once from the 10:00 nominal evaluation at 10:01 ET. BAR1 and BAR2_FALLBACK are fixed origin cohorts. NOT_INITIALIZED at that evaluation means no valid origin. When bar 1 is MISSING and bar 2 is MISSING or INVALID, also classify that NOT_INITIALIZED session as unsuccessful fallback. INVALID bar 1 is a different subgroup with no fallback. A valid origin with unavailable VIX ruler stays in BAR1 or BAR2_FALLBACK and carries NO_TRADE_NO_RULER as a separate reason. Missing files, scheduled exclusions, absent initialization ticks and unresolved inputs each retain explicit census accounting. Pre-initialization NOT_INITIALIZED snapshots cannot establish the terminal classification. Count opening-gap sessions by their terminal bar1Status and use event totals as a separate audit check.

Preserve the scheduled-session denominator and show the number evaluated at the initialization cut, each initialization cohort, and unavailable outcomes. Within BAR1 and BAR2_FALLBACK show the denominator applicable to each later metric, with any missing observation, non-trade or unresolved exposure accounted for. This avoids conflating successful origin selection with a ruler, trade or resolved execution.

### Domain reconciliation

Trading specification rev 0.4 leaves version-specific rules to the strategy. Data specification rev 0.6 defines the first expected regular slot and requires timestamp, validity and missing-data semantics. OD-10 leaves the calendar positions intact and changes only how V001 can initialize after a terminally missing first slot. L3 therefore identifies a documentation scope question and a genuine C1 input-evidence dependency. No normative conflict was found and no Owner trading-policy decision is required. An optional domain cross-reference could clarify the scope if the Owner requests it. The source projection remains separate from the V001 evaluator.
