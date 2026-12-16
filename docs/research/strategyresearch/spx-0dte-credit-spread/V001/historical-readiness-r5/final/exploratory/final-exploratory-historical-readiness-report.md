# V001 r5 Final Exploratory Historical Readiness Report

**V001_R5_FINAL_EXPLORATORY_READINESS_PREPARATION_COMPLETE.** Recommend the approved exploratory historical MODEL scope for final Coordinator and Owner review. Formal readiness acceptance is pending. Qualified BACKTEST_READY remains NOT_READY and original C2 remains NOT_EVIDENCE_QUALIFIED.

## Decision and scope

[OD-H05 approval and accepted amendment](accepted-od-h05-amendment.md) record the Owner's unmodified approval of the reviewed [proposal](exploratory-evaluation-preparation.md). It applies only to EXPLORATORY_HISTORICAL_MODEL_EVALUATION. The already accepted HC01–HC07 and OD-H01–OD-H04 provisions remain at their approved scopes. B2 is ACCEPTED and B3 is ENGINEERING_REVIEW_ACCEPTED. StrategyResearch design 86e93134bd6f8049b7bee9fe99409039dc88ebb0, Governance 0d12d392a9511aed92b5bece5e104badf6e129f9, and V001 r5 strategy implementation d02c1c409e7c75b14af2df212c215211178447ba are unchanged. Baseline 7b3d03a09b1196c6e119536a528758c61b7489a4 supplies the accepted shared runner. The preparatory report, configuration and sidecar matched all three reviewed raw SHA-256 hashes. The review remains DOCUMENT_LEVEL_FIDELITY_REVIEW_ACCEPTED. Independent Coordinator source-code audit and independent test execution remain NOT_PERFORMED.

## Implementation and guard

The shared runner now has explicit qualified and exploratory evaluation scopes. Its qualified branch continues to require CAPTURE_MINUTE_QUALIFIED evidence and rejects OD-H05 artifacts. The exploratory branch requires OD-H05, the accepted amendment and the exact reviewed quality-sidecar digest. Sidecar identities are tied to the fixed population, dated source file fingerprints and zero-based ordinals in other_indexes_history. Source-only verification checked the 26 flagged ordinals against the pinned bytes of their 20 source files. No thresholds were added or reapplied. The 24 SUSPECTED_ADD_SHIFT records are source-unusable and the two ambiguities are retained with flags. Missing/null, invalid and source-unusable observations have distinct input coverage fields.

The VIX adapter preserves the original archived label as the dated ET proxy and adds 90 elapsed seconds for assumed availability. A label at 10:00 ET remains unavailable at 10:01 ET and becomes eligible on the availability axis at 10:01:30 ET. The normative observation window remains a separate requirement. The 90 seconds are a stipulated clock. Actual observation, actual arrival and archive vintage remain UNKNOWN. The selector, opening-bar fallback and all trading rules are unchanged. No earlier value is copied into a later point. Scope, VIX provenance, excluded/retained flags, and historical timing risk are reported through the shared three-layer output. The existing MODEL pricer, atomic simulator, 0.01-point adverse adjustment per leg, USD 1.50 per filled contract-leg, official PM settlement available at modeled 16:20 ET, residual accounting and fee limitations remain unchanged.

The signed binding includes evaluation scope, decision, accepted base and OD-H05 amendment digests, VIX evidence/sidecar digest, frozen strategy and runner revisions, exact configuration bytes, fixed population, run identity and canonical output destination. Preparation status, missing trust, wrong signature or a cross-scope binding cannot start a historical run. The preparation build contains no trusted historical release resource or actual-run grant. In-memory signing keys and data used for synthetic tests were fixture-only. Readiness preparation did not create a frozen strategy or an executable release.

## Verification

Final offline verification on Windows PowerShell used JDK 25.0.4.1 and Maven Wrapper 3.9.11. Focused suite: **101 passed**. Full reactor: **711 passed** (63 core, 648 app). Both runs had **0 failures, 0 errors and 0 skips**. Six added test executions cover the exploratory integration, with all 30 complete published normative examples retained.

The new synthetic cases exercised winter and summer ET conversion, untouched observation proxies and 90-second boundaries, independent availability and observation filters, stale prior and next-session rejection, exact binding of per-ordinal flags, digest, source, population, invalid and duplicate ordinal rejection, deterministic shared reporting, missing-file and unresolved-accounting reporting, both directions of cross-scope grant rejection, rejected fixture/untrusted signatures and required contract, amendment, revision and sidecar pins. Prior regression coverage protects the unchanged pricer, strategy, fills, reconciliation and settlement. The first focused attempt exposed an assertion expecting more specific rejection wording. The diagnostic was clarified and the complete focused and full suites were rerun.

~~~powershell
$env:JAVA_HOME = 'C:/Program Files/Java/jdk-25.0.4.1'
$t = Join-Path (Get-Location) 'tradeevo-core/target/v001-historical-test-temp'
New-Item -ItemType Directory -Force $t | Out-Null
$env:TEMP = $t
$env:TMP = $t
$mavenArgs = @('-o','-Dmaven.repo.local=C:/Users/Gary/.m2/repository',"-Djava.io.tmpdir=$t")
.\mvnw.cmd @mavenArgs "-Dtest=V001*Test,HistoricalAtomicSimulatorTest,StartLabeledBarGridTest,CausalSwingsTest" "-Dsurefire.failIfNoSpecifiedTests=false" test
.\mvnw.cmd @mavenArgs test
~~~

The fixed population remains 2026-04-01 through 2026-11-24 inclusive, 238 dates with 165 scheduled normal sessions, 73 closed dates, 148 present SPX files and 17 scheduled source absences. OD-H05 source-only coverage is 144/148 ruler, 3,561/3,700 decision and 10,907/11,396 adapter windows. This reuses the reviewed source audit, with no repeat producer investigation. Missing-source and unresolved sessions remain separate from completed no-trade or zero-exposure results.

## Readiness and scientific interpretation

| Scope or gate | Recommended disposition |
| --- | --- |
| OD-H05 | OWNER_APPROVED_AND_ENGINEERING_VERIFIED. Recommend formal acceptance within the approved exploratory MODEL scope. |
| OD-H03 and original C2 | Owner-approved capture convention, evidence not qualified. Preserve original C2 and qualified BACKTEST_READY = NOT_READY. |
| C2 exploratory applicability | OWNER_ACCEPTED_EXPLORATORY_LIMITATION. The approved source policy and assumed clock have engineering evidence. This makes no recommendation to close original C2. |
| C1 and C3–C7 | Retain earlier dispositions and the same census, PM series, MODEL, execution, cost and settlement terms. The new VIX mode does not qualify provider timing or actual executable prices. |
| G1–G7 | Retain earlier bounded simulator and settlement recommendations. Regression protects their existing behavior. Formal gate acceptance remains with the Coordinator and Owner. |
| Material exploratory engineering blocker | None identified. Formal review, freeze and a separate signed execution release remain pending. |
| Paper and live | Both remain NOT_READY. |

The [existing reporting contract](../../first-evaluation-reporting.md) and [exploratory assessability table](exploratory-evaluation-preparation.md#reporting-and-hypothesis-assessability) still govern. Layer 1 distinguishes observed SPX and official settlement from VIX timing assumptions. Layer 2 reports behavior conditional on OD-H05. Layer 3 separates MODEL pricing, simulated execution, gross, fee-adjusted economics and unresolved outcomes. Look-ahead bias and incorrect historical observation alignment cannot be ruled out. HYP-1 through HYP-7, F15 and F16 are preserved. No new thresholds, alternative delays, optimization targets or independent validation claims are introduced. Hindsight remains outside evaluator inputs.

## Review artifacts and stop point

See the [final PREPARATION_ONLY candidate](final-exploratory-candidate-configuration.json), [candidate freeze inventory](exploratory-candidate-freeze-inventory.md) and the controlled approved quality sidecar. No actual grant, frozen release identity or historical results are embedded. Approval checkpoint e5fb4fa874c946e61dc7da89a30c2b435162f6d1. Runner and tests checkpoint 4ec67b5528ff7e7ed07e3cc51faa68dec5530f8d. The approved sidecar SHA-256 is 2a1ef58d5bcbd3175a156486e88257596eb00bc948f47d6cf61c05f568bdc351.

V001 remains DRAFT / NOT_VALIDATED / NOT_FROZEN. EXPLORATORY_BACKTEST_READY remains PENDING_FORMAL_ACCEPTANCE, independent of qualified, paper and live NOT_READY statuses. Strategy freeze, actual replay, first backtest, optimization and Claude transfer remain unauthorized. No historical evaluation, signals, MODEL valuations, simulated execution, fills, trades or P&L were generated. No archive data was changed. No push, merge, publication or transfer occurred.
