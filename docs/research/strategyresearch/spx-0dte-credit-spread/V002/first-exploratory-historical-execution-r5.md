# V002 r5 first exploratory historical MODEL execution — engineering report

**V002_R5_FIRST_HISTORICAL_BACKTEST_COMPLETE**. The first authorized comparable Layer H evaluation processed all 148 present sessions for each of four pre-specified variants (592 distinct session runs), with zero technical failures, zero unresolved accounting outcomes and zero reconciliation discrepancies. The factual research package is ready for Claude. No research hypothesis disposition or scientific/economic validation is proposed.

## Authority and scope

Owner phase authorization `V002_R5_HISTORICAL_IMPLEMENTATION_AND_BACKTEST_AUTHORIZED` (2026-12-20). O1 and O2 were accepted and closed in StrategyResearch decision V002-O2-003 at `bc06614b0c5c7d18b127657c3e6d0b878fb6f31d`. The frozen strategy remains `ceabb539e313e7a03694e6b6f98583b9df845628`, with E1 `8ccd72c291f933b224c36234b95944e2bbe30843`, S1 `ec7187825dc77f9589b3acddac7dadff3e807a33` and E2 `dd890e67b34562e8376b6dd2b2f98fd67a376ff6`. The preceding O2 tested revision remains `c37f2802d7809824d2af55a354a03a2fc9ddffdf`; O2 evidence publication was `0f3ea55eac4d1b2445f2e9ea3f7ac4a264757380`. The historical execution source is `ecbdd58f55d1d30b62913edba080d41fbf03f9a2`.

This execution phase is the first comparable exploratory Layer H MODEL evaluation. It covers pre-specified E-P/H1, E-P/H2, E-P/H3 and E-0/H separately. No forward Layer F, actual brokerage, alternative comparison policy, optimization or strategy adoption decision is included. The research agent owns scientific interpretation and strategy-level analysis.

## Inherited V001 data and engineering preparation

The accepted V001 run `v001-r5-exploratory-001` covers 2026-04-01 through 2026-11-24 inclusive, 238 calendar dates, 165 scheduled normal sessions, 73 closed dates and 17 missing-source unattempted dates. Its actual released historical source bundle and archive are reused, including population digest `090b7d57c6587fe969e43d3a6ffbffb1605ec00d7144f1124976c9aed497047e`, modeled PM eligibility digest `8e7acd2dee1047f2ce0dffeb7fc3c49e1a7975ed5c5e7b69497cfd5483a861ce`, official settlement mapping digest `535a00e94a38e39a65c553315e820517bfa89898d738a443e74ce9d20d60765b`, OD-H05 VIX quality sidecar `2a1ef58d5bcbd3175a156486e88257596eb00bc948f47d6cf61c05f568bdc351`, and pricing configuration `932458277ec0ab178bdc57680235cbc46d5dcce2e34372d643bf443cfe3815ce`. All 148 present session archive hashes matched the inherited population. No source value or stored raw file was modified.

The new V002-specific `V002HistoricalPopulation` launcher calls the existing unchanged V001 `preflight`, pinned file readers, exploratory input preparation, normalization, VIX quality sidecar, exact modeled PM series eligibility, listing generation, MODEL valuation and official settlement preparation. V002 `HistoricalRun.runPrepared` uses those already-prepared events as the single market and valuation input set for the existing simulator. The historical projection retains original RADARS rows and exact modeled receipt provenance, matches interval and source label identity and retains the source-unusable VIX status from V001. Only V002-specific ADD convention processing, VWAP unavailability, prior-session context, decisions, journal and summary bindings are added. The V002 journal preserves the same ordered typed schema and create-only artifact publication, materializing one persisted record at a time to reduce memory needed for historical sessions. No V001 data or computation source was edited.

### Effective conventions

- SPX: existing start-labeled five-minute grid, bar-end +30s modeled availability, ten-minute grace, first decisive delivery final. Missing and invalid bars remain distinct.
- VIX: stored-label observation proxy, +90s availability, inherited OD-H05 reviewed unusable-row exclusions and flagged retained rows. Actual observation/availability and archive vintage remain unknown. Potential look-ahead bias NOT_EXCLUDED, native freshness unverified.
- ADD: stored numeric archive rows at label +90s, with the three frozen Layer H sample conventions, unattested archive provenance and unknown overwrite risk. No native observation reconstructed.
- SPY: all 148 files have only `spy.daily_stats`, no `spy.candles_5m` interval representation. No eligible representation was designated, and the annex §4.3 level-A outcome is SPY_PROVENANCE_UNVERIFIED for all sessions. No SPX or unqualified matched volume is consumed.
- Prior session: last regular scheduled session final bars from the same prepared source history under the modeled SPX finality clock. No previous-session source available before population start or across a missing immediate prior session produces unavailable context. Calendar closures do not become prior sessions.
- MODEL: exact inherited F5/ZeroDteOptionPricer Black-Scholes configuration and synthetic five-point strike universe; same zero mark latency, five-minute execution mark age, one-second match and report delays, two-second finality bound, 0.01 adverse points per leg and USD 1.50 per filled contract leg. Official PM settlement values use the inherited modeled 16:20 availability; non-fill settlement charges remain unqualified. Report fill-fee-adjusted P&L separately from complete net where applicable.

## Engineering verification and preflight

Initial historical targeted run `historical-integration-20261220-01` passed 59/59 methods. The final clean full regression `historical-integration-20261220-02` tested the historical execution source above and passed all 1,064 JUnit tests, including 113/113 inherited V001/shared regression methods and the existing 246/246 V002 mapped acceptance obligations. One new controlled test confirms the inherited unusable VIX projection and original source identity at the actual historical run boundary. Existing typed recording, reconstruction, historical capability, accounting, settlement, quarantine and replay tests passed; the accepted O2 phase was not reopened.

The native V001 population preflight and V002 compatibility checks completed with 148 present, 17 missing, 73 closed, 26 reviewed VIX flagged rows and zero raw SPY interval arrays. Historical input preflight PASS. The separate preflight manifest is stored at `C:\Workspaces\sharedData\ODTE-SPX\V002\verification\historical-preflight-20261220-01`.

## Execution and evidence

Run `v002-r5-exploratory-001` uses the existing V001 `backtest-restuls` directory convention under V002. The unique root is `C:\Workspaces\sharedData\ODTE-SPX\V002\backtest-restuls\v002-r5-exploratory-001`. Each session and variant has its own UUID, binding, actual inherited preparation evidence, create-only V002 journal and result. `sessions.jsonl` records the normal processed sessions, missing-source exclusions, calendar closures, execution results and final accounting. `decisions.jsonl` records structured projections of actual decision snapshots. The full typed journals remain the authoritative raw source. Transparent NTFS compression is enabled on the new run directory, preserving the original JSON byte content and replay-compatible filenames. The prior V001 run and O2 evidence remain intact.

The execution launch and regression logs are in `C:\Workspaces\sharedData\ODTE-SPX\V002\verification\historical-integration-20261220-02`, including the runtime classpath, source identity and preflight output. The exact inherited bundle directory is recorded in the run manifest. No historical data or bulky outputs are in Git.

### Reproduction

From the clean tested source revision `ecbdd58f55d1d30b62913edba080d41fbf03f9a2`, with JDK 25.0.4.1 and the existing Maven offline cache, run the full regression (`.\mvnw.cmd -o clean test`). The actual runtime classpath is the `java.class.path` property of the generated `TEST-com.tradeevo.strategies.spxv002.V002ReplayAndHistoricalPreparationTest.xml` Surefire file and was retained as `execution-classpath.txt`. Use the exact original bundle and archive paths from the new run manifest. The launcher validates the packaged runtime commit, pinned V001 census, modeled eligibility and settlement and the OD-H05 sidecar before proceeding. For a separately authorized reproduction choose fresh preflight and run directories; never overwrite the first evaluation:

```powershell
$launcher = 'com.tradeevo.strategies.spxv001.V002HistoricalPopulation'
$source = 'ecbdd58f55d1d30b62913edba080d41fbf03f9a2'
$owner = 'V002_R5_HISTORICAL_IMPLEMENTATION_AND_BACKTEST_AUTHORIZED'
& $java -Xmx8g -cp $cp $launcher PREFLIGHT $bundle $archive $newPreflight $source $owner
if ($LASTEXITCODE -ne 0) { throw 'Historical preflight failed' }
& $java -Xmx8g -cp $cp $launcher RUN $bundle $archive $newRun $source $owner
```

Objective evidence derivation uses `python scripts/v002-historical-evidence.py <completed-run-directory>`, generator source checkpoint `52a3dcf3abaa3ad1785084324b756b63c5bf1d31`. This reads only existing recorded results and pinned settlement data; it does not invoke strategy execution. It refuses to overwrite an earlier research package, and requires the full comparable population and completion manifest.

## Final execution disposition and factual results

Run `v002-r5-exploratory-001` started at 2026-12-20 21:36:27 UTC and completed at 2026-12-21 04:15:04 UTC. Historical execution and the structured evidence generator each returned exit code 0. The final completion manifest records `POPULATION_PROCESSED`. There are 592 unique session run IDs and exactly 592 persisted V002 journals. Every variant used the same fixed dates and identical inherited source conventions. None of the four variants was pooled for economic measurement. The 161 trade records below are counts across distinct exploratory variant outcomes, not a combined portfolio or number of independent observations.

### Population and coverage

| Item | E-P/H1 | E-P/H2 | E-P/H3 | E-0/H |
|---|---:|---:|---:|---:|
| Fixed calendar dates | 238 | 238 | 238 | 238 |
| Scheduled normal sessions | 165 | 165 | 165 | 165 |
| Eligible present/processed sessions | 148 | 148 | 148 | 148 |
| Missing-source unattempted sessions | 17 | 17 | 17 | 17 |
| Calendar-closed dates | 73 | 73 | 73 | 73 |
| Technical failures or unresolved sessions | 0 | 0 | 0 | 0 |
| Sessions with a trade | 6 | 6 | 6 | 143 |
| Completed no-trade sessions | 142 | 142 | 142 | 5 |
| BAR1 opening | 71 | 71 | 71 | 71 |
| BAR2_FALLBACK opening | 77 | 77 | 77 | 77 |
| Final VALID SPX bars | 11,466 | 11,466 | 11,466 | 11,466 |
| Final MISSING SPX bars | 78 | 78 | 78 | 78 |
| Final INVALID/PENDING SPX bars | 0 | 0 | 0 | 0 |

The final SPX bar denominator is 148 × 78 = 11,544 per variant. The decision-side census is 20,160 per variant (10,080 recorded decision snapshots, each containing two sides); 416 side observations have v=U, 19,678 N and 66 Y in each variant. For each participation variant, all 20,160 decision-side rows have VWAP status SPY_PROVENANCE_UNVERIFIED. E-0/H does not consume ADD/VWAP. The decision-side counts are descriptive, correlated within each session and variant, and must not be interpreted as independent samples or actual provider availability.

### Objective simulated trade economics

USD, rounded to cents for presentation. The package retains full recorded precision. Win rate counts strictly positive fee-adjusted outcomes divided by recorded trade outcomes. Gross sums the reconciled ledger proceeds plus applicable official residual payoff times 100. Filled-leg fees follow the inherited USD 1.50/contract-leg schedule. Fee-adjusted P&L is gross less those fees. Profit factor is the sum of positive divided by the absolute sum of negative fee-adjusted trade outcomes. Maximum drawdown is the largest decline from peak realized cumulative fee-adjusted equity across dates, from starting equity of zero. No mark-to-market equity or actual real-market execution result is claimed.

| Statistic | E-P/H1 | E-P/H2 | E-P/H3 | E-0/H |
|---|---:|---:|---:|---:|
| Trades | 6 | 6 | 6 | 143 |
| PCS / CCS | 2 / 4 | 2 / 4 | 3 / 3 | 76 / 67 |
| Winning / losing | 3 / 3 | 3 / 3 | 3 / 3 | 63 / 80 |
| Breakeven trades | 0 | 0 | 0 | 0 |
| Gross MODEL P&L | 127.98 | 127.98 | 123.58 | -183.69 |
| Modeled filled-leg fees | 36.00 | 36.00 | 36.00 | 855.00 |
| Fee-adjusted MODEL P&L | 91.98 | 91.98 | 87.58 | -1,038.69 |
| Complete net within inherited fee scope | 91.98 | 91.98 | 87.58 | UNAVAILABLE |
| Win rate | 50.00% | 50.00% | 50.00% | 44.06% |
| Average winning trade | 71.98 | 71.98 | 71.00 | 72.60 |
| Average losing trade | -41.32 | -41.32 | -41.80 | -70.16 |
| Expectancy per trade | 15.33 | 15.33 | 14.60 | -7.26 |
| Profit factor | 1.7420 | 1.7420 | 1.6984 | 0.8149 |
| Maximum realized drawdown | 113.01 | 113.01 | 114.46 | 1,774.21 |
| Best trade / session | 79.64 | 79.64 | 79.64 | 100.05 |
| Worst trade / session | -68.86 | -68.86 | -68.86 | -349.08 |
| Median entry credit (option points) | 1.1072 | 1.1072 | 1.0999 | 1.0983 |
| Median closing debit (option points) | 0.8080 | 0.8080 | 0.8080 | 1.3354 |
| Median actual exposure duration (minutes) | 22.5 | 22.5 | 22.5 | 40.0 |
| Spread width (points, all completed positions) | 10 | 10 | 10 | 10 |

E-0/H contains one residual official-settlement closure, whose filled-leg-fee-adjusted result is recorded and reconciled. Additional non-fill settlement charges are unqualified under the inherited convention, so complete aggregate net P&L is unavailable for that variant. The other three variants contain no residual settlements. The full daily cumulative fee-adjusted equity, monthly results, entry/exit time distributions, trade distribution and path metrics are in the research handoff. Zero daily economics is supplied only for recorded completed no-trade sessions; missing and closed dates have no fabricated execution outcome.

### V002 diagnostic and lifecycle census

| Item | E-P/H1 | E-P/H2 | E-P/H3 | E-0/H |
|---|---:|---:|---:|---:|
| Entry submissions | 6 | 6 | 6 | 168 |
| Filled entry orders | 6 | 6 | 6 | 143 |
| Zero-fill entry orders | 0 | 0 | 0 | 25 |
| Total order identities | 12 | 12 | 12 | 313 |
| Recorded fill contract legs | 24 | 24 | 24 | 570 |
| QUIET entries | 5 | 5 | 4 | 92 |
| DEFICIT entries | 1 | 1 | 2 | 51 |
| EXIT_HARVEST | 2 | 2 | 2 | 60 |
| EXIT_DEEP_BREAK | 3 | 3 | 3 | 65 |
| EXIT_DETERIORATION | 1 | 1 | 1 | 16 |
| EXIT_SURVIVAL_CAP | 0 | 0 | 0 | 1 |
| EXIT_TIME_SETTLED | 0 | 0 | 0 | 1 |
| DATA_CONSERVATIVE exits | 1 | 1 | 1 | 0 |
| Recorded 15:45 late checks | 0 | 0 | 0 | 1 |
| HOLD_LATE | 0 | 0 | 0 | 0 |
| S1 defined Z_F | 48 | 48 | 39 | 1,199 |
| S1 undefined Z_F | 15 | 15 | 18 | 392 |
| S1 position diagnostic checks | 63 | 63 | 57 | 1,591 |

The recorded gate census shows 4,898 H1/H2 and 4,902 H3 decision snapshots with primary result `WAIT_STATE(CONFLICTED_DATA) / WAIT_STATE(CONFLICTED_DATA)`, and 6, 6, and 4 primary WAIT_PERSISTENCE outcomes respectively. E-0/H records 43 WAIT_SIDE_TIE, 25 WAIT_ENTRY_PENDING and 50 EXIT_CHECK_UNAVAILABLE primary outcomes. The full ordered reason census and candidate disposition counts (including below-floor, placement rejection and selected-for-side records) are retained separately from terminal outcomes. These are ordered results, not independent filter effects. For ADD, H1/H2 each record 19,058 INSUFFICIENT and 83 UNMATCHED side observations; H3 records 19,072 and 80 respectively. Side observation denominator 20,160 per variant includes non-evaluable rows where an ADD classification is absent. These values use the predeclared historical sample/availability convention, not native source attestation or a recovered observation history. The handoff includes state by side, nominal time and opening origin, entry/exit distributions, diagnostic F/q/Z_F values, declared VIX strata and observed path metrics at fully exposed valid intervals.

### Execution and integrity reconciliation

All 592 session statuses are COMPLETED. There are 161 completed trade closures across variant outcomes, 0 quarantined sessions, 0 unresolved position closures, and 0 technical failures. For every trade closure, independent reconstruction from signed leg fills and official intrinsic settlement payoff (where residual exposure exists) matches gross. Independent USD 1.50-per-filled-contract-leg arithmetic matches reconciled order fees, and gross less recorded fees matches fee-adjusted P&L. All 161 gross, fee, net and settlement checks passed, with zero unassessable integrity comparisons. This fee-adjusted reconciliation does not establish missing non-fill charges. All 592 actual final market evidence records and all 161 trade-path summaries were extracted. The first-run execution was never halted, reconfigured or rerun based on economic results. All actual output and journals are preserved.

No production trading, accounting or causal-integrity defect was discovered during execution. Pre-execution engineering work supplied the missing V002 population launcher and actual inherited prepared-source integration, including VIX source-usability, and reduced journal persistence peak memory with row streaming. These are integration/resource handling changes, not trading-rule or shared historical data-logic changes. The completed execution and regression results establish readiness within this expressly authorized exploratory historical scope only.

## Structured Claude research handoff

The create-only evidence-generation job completed successfully without invoking any strategy execution. The 4,077,576-byte ZIP package contains 28 files, and all 27 included file hashes and archive integrity verified. It is intended for the Owner to provide directly to Claude; no external transfer was performed. It contains actual usable factual evidence rather than references alone:

| File | Contents / coverage |
|---|---|
| `manifest.json`, `preflight.json`, `completion.json`, `evidence-generator.json` | Actual scope, source and configuration identities, execution and generator metadata |
| `daily.csv`, `trades.csv` | 952 variant/date rows, including exclusions, and 161 completed trade rows |
| `orders.csv`, `fills.csv`, `fee-receipts.csv`, `settlements.csv` | 349 order records, 642 fill records, 642 fee receipts and one applied settlement |
| `statistics.json`, `equity.csv`, `monthly.csv`, `trade-distributions.csv` | Per-variant factual economics, distributions and cumulative drawdown |
| `decision-sides.csv`, `state-counts.csv`, `gate-counts.csv`, `candidate-counts.csv` | 80,640 decision-side rows and actual ordered gate/selection counts |
| `position-diagnostics.csv`, `trade-paths.csv`, `session-quality.csv`, `prespecified-strata.csv` | 1,774 held-position diagnostic checks, 161 trade path rows, 592 final-session quality rows and 161 strata rows |
| `representative-decision-traces.json` | Chronologically first traded session entry/exit decision evidence separately for each variant |
| `research-question-evidence-mapping.md`, `hypothesis-evidence-mapping.csv`, `data-dictionary.md`, `reproduction.md`, `SHA256.json` | Question-level evidence and limitations, field definitions, source reproduction and package hashes |

The handoff package is `C:\Workspaces\sharedData\ODTE-SPX\V002\backtest-restuls\v002-r5-exploratory-001\research-handoff.zip`. The unpacked structured files are in the sibling `research-handoff/` directory. `summary-sha256.csv` at the run root covers the key manifest, session/decision summaries, completion record and package. The raw typed journals and inherited per-session preparation evidence remain in `runs/<UUID>/artifacts/`. No bulky evidence package or raw archive is published in TradeEVO.

The research-question mapping identifies which factual observations are available and the relevant denominators. It flags the unavailable SPY representation, native observation timing, actual option quotes/fills, unqualified settlement non-fill charges and absent separate comparator/ablation/matched-null experiments. Detailed original path and decision provenance remain available in the raw journal, with trade-level summaries and representative actual traces included in the package. The mapping makes no scientific hypothesis disposition. H1/H2/H3 remain separate sensitivity scenarios and E-0/H remains the distinct comparator. No parameter or historical convention was selected on economic results.

**Final engineering disposition:** V002_R5_FIRST_HISTORICAL_BACKTEST_COMPLETE. Source identity `ecbdd58f55d1d30b62913edba080d41fbf03f9a2`. First exploratory historical evaluation completed, objective structured evidence ready for Claude, Coordinator scientific review pending. No additional evaluation, optimization, strategy-level analysis, production release or trading is authorized.
