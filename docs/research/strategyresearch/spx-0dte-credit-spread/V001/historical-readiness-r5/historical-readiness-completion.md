# V001 r5 Historical Readiness Completion Report

**Disposition** V001_R5_HISTORICAL_READINESS_PREPARATION_BLOCKED
**Historical contract conventions** OWNER_APPROVED
**Backtest readiness** PENDING_FORMAL_READINESS_ACCEPTANCE. The bounded path has open evidence and integration conditions.
**Strategy** DRAFT / NOT_VALIDATED / NOT_FROZEN. Paper and live readiness each remain NOT_READY.

## Baseline and review boundary

StrategyResearch design 86e93134bd6f8049b7bee9fe99409039dc88ebb0 and governance 0d12d392a9511aed92b5bece5e104badf6e129f9 were verified in the local StrategyResearch checkout. TradeEVO branch strategy/strategyresearch-spx-v001 started at d02c1c409e7c75b14af2df212c215211178447ba. The adapter checkpoint 82b794a978ffd3f9be00edeab74cd89e1f6df96b and normalization checkpoint 34f1645764e8b3733f7c0f6eae347a07564009da are in its history. The reviewed proposal and handoff matched SHA-256 250c70fc521ef0151c2470c53628957dcbb1c16e145705d78760b1ea3bb327ea and 35afd28f9fd1e802ff95a539923f3518928bd18fd40f8b8002a2fd04dc7d2d27 respectively. The review designation is DOCUMENT_LEVEL_FIDELITY_REVIEW_ACCEPTED. The Coordinator did not independently audit source or execute tests.

The [Owner decision record](owner-decisions.md) preserves all nine approvals and evidence conditions. The [accepted-conventions contract](accepted-historical-contract.md) and [candidate configuration](candidate-historical-configuration.json) pin the technical interpretation. Existing strategy and research documents and earlier evidence remain intact.

## Source-only results

The [source qualification report](source-qualification.md) contains provenance, exclusions and the unresolved clock evidence. Over 238 dates, 165 normal sessions and 73 closed days were preserved, with zero early closes. 148 files matched the frozen input fingerprints, and 17 scheduled files remained absent. 70 SPX grids were complete, 77 lacked the first expected slot only, and one had an internal gap. 129 extra close-boundary rows were recorded outside the expected grid. 77 is an input-structure count. It is not a count of r5 strategy fallback outcomes. For a present source file the first opening slot can reach terminal MISSING at 09:45 under the approved rule, before 10:01. The bridge differentiates absent payload, slot absence and a bad decisive delivery. For VIX the source-only diagnostic saw 144 of 148 ruler windows and 3,584 of 3,700 decision windows covered on the modeled capture clock. That clock is unqualified as a vendor observation clock.

There were 165 exact retrospective Cboe PM product/expiry joins, split 150 W, eight S and seven M. Each qualified retrospective key binds a PM SPXW root, normal session date, same-date expiration and one archived SPX value. The public [population and series manifest](population-and-pm-series.json) holds all date statuses, source file digests and settlement response hashes. The controlled companion settlement manifest holds official archived values with their typed modeled availability. It is kept outside Git. Its digest is 535a00e94a38e39a65c553315e820517bfa89898d738a443e74ce9d20d60765b. The archive does not evidence pre-use listing availability, original value vintage or the operative publication timestamp. No final close proxy is authorized.

## Historical bridge and engineering evidence

V001HistoricalBridge provides a filesystem source-only command. It verifies the pinned date population, each source file, the settlement bundle and pricing config before source inspection. It reuses RADARS parsing, SPX normalization and the same causal bar/VIX join and slot assessment as the strategy adapter, without creating MODEL valuations or executing the strategy for the archive. It constructs exact official settlement inputs for validation and keeps occurrence at expiration distinct from availability at 16:20 ET. It does not claim that the retrospective join supplies a tradable-series availability instant. Price and execution are exercised in a separate package-internal synthetic path with model fixtures and dates outside the bounded archive. The CLI has no synthetic file path or historical enable flag. HISTORICAL is rejected before reading inputs. A future execution checkpoint must connect accepted causal VIX and series eligibility evidence to the strategy adapter with separate run authorization and controlled output binding. The current candidate is descriptive preparation evidence and cannot enable a historical evaluation.

The bridge reports gross and fill-fee-adjusted economics separately where available in synthetic tests. It withholds full net on residual settlement when non-fill charges have not been qualified. Unresolved cases have no completed gross or net output. A failed pin or exact-series check stops qualification. The underlying simulator and ledger maintain stable identity, order finality and residual-only settlement. A future runner must fail closed on contract violation with an explicit affected-session reason and incomplete run aggregates, preserving diagnostic evidence. See the [first evaluation reporting contract](first-evaluation-reporting.md) for required timestamps, provenance and scientific denominators.

### Verification

The final offline Maven reactor passed **698 tests** (63 core, 635 app), with **0 failures, 0 errors and 0 skipped**. It included 17 historical adapter/bridge tests and six dedicated atomic simulator tests. The source qualification checkpoint is 6955cc26d68517d7461d9920ed04ff2c5a45462b. The verified bridge checkpoint is 972ee08f58770745d36ba118091af969abcad987.

The focused exercises in the full reactor include the published 30 complete r5 examples and synthetic BAR1/BAR2, invalid and missing opening slots, later data gaps, calendar boundaries, VIX staleness and causal windows, synthetic strike provenance, MODEL snapshot availability, age, execution and finality, exact-series/settlement checks, fee accounting, repeatability and the historical guard. New bridge tests exercise the approved USD 6.00 normal two-leg round-trip charge and USD 3.00 fee on a two-leg opening with residual settlement, missing/late/conflicting bars, residual versus unresolved accounting and rejection of an AM mapping. The full source-only CLI, run against the pinned archive, printed only the population and coverage diagnostic above. No historical valuation, replay, signals, order simulation, fills, trades, P&L or backtest was generated.

Reproduction for the synthetic tests and full reactor, from TradeEVO under PowerShell with JDK 25.0.4.1 and Maven wrapper 3.9.11.

~~~powershell
$env:JAVA_HOME = 'C:/Program Files/Java/jdk-25.0.4.1'
$testTemp = Join-Path (Get-Location) 'tradeevo-core/target/v001-historical-test-temp'
New-Item -ItemType Directory -Force -Path $testTemp | Out-Null
$env:TEMP = $testTemp
$env:TMP = $testTemp
.\mvnw.cmd -o "-Dmaven.repo.local=C:/Users/Gary/.m2/repository" "-Djava.io.tmpdir=$testTemp" test
~~~

For the source-only CLI, use the built app and dependency classpath, Java class com.tradeevo.strategies.spxv001.V001HistoricalBridge, and pass PREFLIGHT followed by the population manifest, controlled official settlement manifest, config/pricing-models.json and the external RADARS archive directory. No output file or historical mode is required. The source paths are local configuration, and all compared archive hashes are pinned.

## C1–C7 bounded historical readiness assessment

| Gate | Approved decision and evidence | Recommended disposition and remaining effect |
| --- | --- | --- |
| C1 SPX | HC01/06. Owner-confirmed archive labels, file and slot evidence, source-only bridge and synthetic first-decisive slot tests. | Recommend acceptance within bounded archive/model clock scope. Unknown vintage and lack of actual provider arrivals are accepted limitations. |
| C2 VIX | HC01. Capture labels and descriptive window counts, positive-value/conflict filters and synthetic timing. | OPEN / BLOCKER. Qualify the actual observation semantics or approve a defensible clock for capture-label-based research after producer evidence review. Delay approval alone applies to a qualified clock. |
| C3 options | HC02/03. Pinned MODEL and synthetic strike acceptance. Exact retrospective SPXW root/date/PM join. | OPEN / BLOCKER. Provide dated listing/reference evidence or accept a documented eligibility convention available at each use with a reviewable evidence basis. No actual strike data required in this bounded scope. |
| C4 calendar | HC06. Pinned Cboe holiday/calendar sources, fixed 238 dates, 165 normal sessions and date-level expiration mapping. | Recommend the population/calendar component for acceptance. Exact-series eligibility remains a C3 dependency. |
| C5 execution | HC04. Restricted atomic simulator, clock and tie contract exercised synthetically. | Recommend simulator component for acceptance, conditional on final runner binding, validated evidence and formal review. |
| C6 adjustment and fees | HC05. Post-adjustment limit guard and fixed USD 1.50/contract-leg fee verified. | Recommend acceptance of gross and qualified modeled fill-fee scope. Full net is incomplete for affected non-fill charges. |
| C7 settlement | HC07. 165 official PM source matches, modeled +1,200 s approved, exact-series and residual handling verified synthetically. | OPEN / BLOCKER for residual-dependent economic completeness until C3 eligibility and the populated runner bind the official mappings. Missing/conflicting evidence stays unresolved. |

## G1–G7 bounded historical guarantees

| Gate | Engineering verification | Recommended disposition and dependencies |
| --- | --- | --- |
| G1 limit | Simulator tests cover exact adjusted limit and below-limit rejection. | Convention approved conditionally. Recommend acceptance for the bounded simulator after readiness review. MODEL marks and modeled slippage only. |
| G2 structure | Both legs share qualified synthetic series and one atomic fill, with contract-leg costs. | Convention approved conditionally. Recommend acceptance for atomic simulation. Actual market partial fills and queue probabilities are outside scope. |
| G3 finality | Distinct cancel, expiry and finality events, plus delayed final terminal reports and the two-second bound. | Convention approved conditionally. Recommend acceptance after final integration. |
| G4 no new fills after finality | Already matched fills may report with finality. No new post-finality match; ledger identity and replay tests apply. | Convention approved conditionally. Recommend acceptance after final integration. |
| G5 time bounds | No match before eligible mark availability, after mark-age bound or at expiry / 16:00. Delayed report preserves match occurrence. | Convention approved conditionally. Recommend acceptance after final integration and source clock qualification. |
| G6 identity and order | Stable order, fill and snapshot IDs; deterministic repeated synthetic results and existing incremental/batched and event tie tests. | Convention approved conditionally. Recommend acceptance after final integration. Historical source arrival ordering remains modeled where approved. |
| G7 residual settlement | Exact mapped official PM value and 16:20 modeled availability verified per date, plus synthetic finality, residual-only and one-time accounting. | OPEN / BLOCKER. Requires C3 eligibility, final qualified runner binding and formal acceptance. A missing/conflicted value for residual exposure withholds terminal economic reporting. |

These dispositions apply to the bounded historical simulator only. Paper and live would require their own provider timestamp, tradable listing, broker execution/finality and settlement/correction evidence. They remain independently NOT_READY.

## Readiness blockers and review request

1. C2 needs a qualified point clock. Obtain provider/producer clock evidence for the RADARS VIX value or bring a conservative, operationally defensible capture-clock convention to the Owner and Coordinator.
2. C3/C7/G7 need dated before-use eligibility. Review exchange eligibility/listing evidence or explicitly accept an evidence-backed retrospective eligibility convention for the modeled scope. Use the dated official value manifest with the accepted causal schedule only once series eligibility is established.
3. The filesystem bridge currently performs preflight, and synthetic integration exercises the evaluator separately. The accepted historical sources must be bound into the controlled execution entry point and output contract after source decisions, with a separate Owner-controlled authorization boundary. The prepared configuration cannot activate it.

Any future report must separate market evidence, behavior and MODEL economics, preserve F15/F16 and all seven hypothesis boundaries, and avoid economic success thresholds beyond approved design authority. Full net for affected charges is a separately labeled research limitation. The Owner-review handoff remains controlled. No historical execution, freeze, first backtest, strategy optimization or external transfer is authorized.
