# Research log

Append meaningful research and development activity chronologically. Include date and time, related study ID when applicable, activity, affected files, progress, issues or limitations, commit or run references, and the next proposed action.

## 2026-12-04 11:13:05 EST (UTC−05:00)

- Activity — Initialized the Track B structure, knowledge base, templates, approvals guidance, publication catalog, and Python scaffold.
- Affected files — `market-research/` documentation, configuration templates, and the shared Python package marker.
- Progress — Verified the layout, documentation links, empty registries, JSON and TOML configuration, ignore rules, and shared package import. No research or backtests were run.
- Issues or limitations — External data locations and research approvals are outside the initialization scope.
- Reference — Branch `track-b/initialize-market-research`, based on `431a1b86fb54c9960614862928675d39af1a1b53`.
- Next proposed action — Await separate user instructions after initialization.

## 2026-12-04 — Inventory and design

- Related study — odte-spx-credit-spread/MR001.
- Activity — Began opportunity-first inventory and verified committed source timing and calculator interfaces. Recorded the existing seal before advancing to the scoped loader.
- Affected records — [Plan](research-plan.md), [design](studies/MR001-opportunity-discovery/design.md), [inventory](studies/MR001-opportunity-discovery/data-inventory.md), and [validation scope note](studies/MR001-opportunity-discovery/validation.md).
- Progress — Transitioned from initialization to exploratory study.
- Limitation — The initial schema probe preceded the cutoff check. The study validation record documents the exposure.

## 2026-12-04 11:51 EST

- Related study — odte-spx-credit-spread/MR001.
- Activity — Ran synthetic tests and the six-category historical sample. Corrected the first attempt's missing cached Jackson classpath in the Track B bridge.
- Affected records — Strategy-local runner, configuration, tests, and [validation record](studies/MR001-opportunity-discovery/validation.md).
- Run reference — 20261204T165138Z-7742da3b24.
- Progress — 14 Track B tests passed and all six sample dates were analyzed.

## 2026-12-04 12:01 EST

- Related study — odte-spx-credit-spread/MR001.
- Activity — Completed and audited the opened batch. Preserved 148 profiles including three unassessable days, all 64,824 scheduled candidate records, and 8,839 baseline candidate-configuration windows.
- Affected records — [Phase 1 report](studies/MR001-opportunity-discovery/report.md), [validation](studies/MR001-opportunity-discovery/validation.md), and the research index and handover.
- Commit and run references — Pipeline 5d6ffbbe457cde2bc5217f927abc0edc5bdd6960, run 20261204T165424Z-0838c836e1.
- Limitations — Six later files remained outside the batch under the existing Track A seal.
- Next action — Await separate instructions for holdout scope or Phase 2.

## 2026-12-04 12:49 EST

- Related study — odte-spx-credit-spread/MR002.
- Activity — Audited existing generated MR001 timestamps and replayed approved sessions under the 13:00 and 14:00 deadlines. Reused the committed production option pricer and original scenario definitions.
- Validation — Representative replay reproduced the stored uncapped events. All 23 Track B tests passed, and a one-day aggregation and chart smoke test passed.
- Files — [MR002 work](studies/MR002-morning-opportunity-analysis/README.md), [configuration](config/morning-opportunities.json), [timestamp audit](studies/MR002-morning-opportunity-analysis/timestamp-audit.md), and the new strategy-local code and tests.
- Replay — 20261204T174926Z-c13838f08a.

## 2026-12-04 — Morning analysis results

- Related study — odte-spx-credit-spread/MR002.
- Activity — Completed descriptive aggregation, 11 diagnostic charts, and comparisons under the existing pricing scenarios.
- Validation — All 148 opened profiles reconciled. The full-day favorable and robust counts matched MR001. All 42,420 replayed baseline path prefixes matched the archived source. Selection intervals, deadline clocks and SVG structure passed checks.
- References — Implementation 06e65691fa5fc0c026dcd7b296fb5b451283058f, replay 20261204T174926Z-c13838f08a, analysis 20261204T175743Z-d9af05a5a6, [report](studies/MR002-morning-opportunity-analysis/report.md).
- Next action — Await separate research instructions.

## 2026-12-04 — MR002-S01 post-Opening Range supplement

- Rebuilt compatible windows and selectors after 10:00 ET. Replayed the six additional noon-to-12:30 slots per session under the same 13:00 deadline.
- Robust entries remained on 142 of 145 analyzable dates before noon, with 122 stable dates. The extension yielded 144 robust dates.
- All 30 Track B tests passed. Verified 148 parent replay fingerprints, the rebuilt zone counts, 1,776 selection records, and seven SVGs. Visually reviewed an Opening Range example.
- Replay 20261204T183722Z-b183796209 and analysis 20261204T184143Z-2d048b5628. [Supplemental report](studies/MR002-morning-opportunity-analysis/MR002-S01/report.md)
- Await separate instructions for MR003.

## 2026-12-04 - MR003 post-Opening Range features

- Reconciled the opened generated population to MR002-S01 and built causal SPX and VWAP features at entry and four pre-entry lags. Independently traced the bar clock to the committed collector. Retained contextual indicator and Gamma data with explicit timing uncertainty.
- Compared policy cells, deduplicated timestamps and days. Reviewed matched, strict-control, time-only, configuration-only, low-MAE and chronological comparisons. Preserved contrary cases and session-block intervals.
- Verified all 53,280 cells and 4,440 feature stacks. Thirty-eight Track B tests passed. Reproduced three dates exactly and checked all 13 SVGs. No raw or sealed data was opened.
- Run `20261204T191501Z-067182e9df`. [Report](studies/MR003-post-opening-range-features/report.md)
- Await instructions for any further study.

## 2026-12-04 - MR004 price action patterns and opportunity robustness

- Replayed the fixed-policy parent population under four exact-lag VIX clocks with unchanged production pricing. The reviewed 15-minute clock retained 89.7% of original robust cells and 188 of 217 stable zones. Aggregate robust day coverage changed by one.
- Completed the full-population pattern, complete and partial OR, future SPX, marked risk, and matching comparisons. Applied price controls on matched and all-cell common support. Produced 16 supportive and contradictory case charts.
- Verified all 53,280 unique cells, all 148 daily pricing hashes, exact three-date clock and feature reproduction, and 3,672 alternate pairs. All 45 Track B tests passed.
- Clock run `20261204T193609Z-52471317d3`. [MR004 results](studies/MR004-price-action-pattern-discovery/report.md).
- Await separate instructions for any preregistered experiment.

## 2026-12-04 - MR005 preregistered chronological signals

- Committed the frozen [specification](studies/MR005-market-pattern-signals/specification.md) in `8961a61f69b061cfa1ea7580cc11a974669eaa14` before execution.
- Reproduced the archived MR004 entry-time patterns on all opened dates and replayed independent one- and two-entry books. Kept entry quotes distinct from timestamped exit events and retained unknown outcomes.
- Call consolidation had a positive conditioned identification difference. Its designated book lost modeled money under all four pricing books. Put continuation passed the negative-prevalence comparison. Delay and put-consolidation comparisons remained exploratory.
- All 52 tests passed. Verified 75,552 modeled entries across all separate books, 88 rate tables, exact three-date reproducibility and 11 charts.
- Run `20261204T225937Z-4c5f8463c2`. [Results and limitations](studies/MR005-market-pattern-signals/report.md).

## 2026-12-04 - MR006 opportunity formation and signal failure diagnosis

- Recorded sequence, control, confirmation and case definitions before running the diagnostics. Reused the opened generated MR005 candidates and ledgers and rebuilt only the required model paths.
- Classified exact robust cells and independent directional-timestamp support. Pattern absence dominated, and re-arming was the largest operational block in focal consolidation books.
- Separated fixed-mark price changes from chronological component replay. Entry and exit factors dominated conservative losses and shifted stop frequency and allowable subsequent admissions.
- Verified all 148 pricing hashes, 672 exact book/scope summaries and 224 raw recall summaries, exact three-date reproduction, causal clock boundaries, and eight charts. All 58 Track B tests passed.
- Pricing run `20261205T005425Z-3fa050534f`. [MR006 findings](studies/MR006-opportunity-formation/report.md).

## 2026-12-04 - MR006-S01 realistic exit policy evaluation

- Committed the [frozen experiment specification](studies/MR006-S01-realistic-exit-policy/specification.md) before execution in `ee1658be4937a0b27f1b09f2f7bab586a905056e`.
- Rebuilt both directions through the deadline on all 148 previously opened generated dates using the unchanged production pricing adapter.
- Reconciled both legacy policies, rebuilt paired-price zones, and compared fixed-entry and chronological books. The strict stop comparator produced no historical change.
- All 64 tests passed. Independently verified 148 replay hashes, three exact rerun dates, quote bounds, positions, deadlines and separate book counts.
- Replay `20261205T011816Z-99d81cf6b6` and analysis `20261205T012230Z-737b231465`. [Results and limitations](studies/MR006-S01-realistic-exit-policy/report.md).

## 2026-12-04 - MR007 underlying market behavior and directional risk

- Committed the [specification](studies/MR007-underlying-market-behavior/specification.md) in `0ffc263fbc8c9a71a39026c6f0b0e7e2e92b0936` before execution.
- Froze the market-only results in `99f39bffd254a876268534f76086493cf5772449` before opening the MR006-S01 option artifacts. Repeated tests showed mixed downside evidence. Consolidation breaks underperformed the direction-matched reference.
- Joined 21,312 exact spread cells and reconciled all 112,356 A, D and legacy admissions across 148 parent day fingerprints. Preserved known survivors, unresolved position blocks and actual second positions separately.
- Reproduced three SPX-only dates byte for byte. Market run `20261205T014442Z-eddee71c78` and option run `20261205T014844Z-3e4409a56b`. [Results and limitations](studies/MR007-underlying-market-behavior/report.md).

- All 73 Track B tests passed, including nine MR007 tests.

## 2026-12-04 - MR008 research consolidation and market context data readiness

- Reviewed all MR001–MR007 and supplemental reports at `4de2eaeead2083de1736febd94ded63df0506739`. Preserved MR005 experiment verdicts and recorded contrary evidence.
- Audited the committed collector snapshot `ff86295fa13c0049af3e475b6a4a9f4cf887d190` and verified 148 previously opened daily metadata fingerprints. Historical per-symbol receipt and Gamma units remain unresolved.
- Produced the prospective data contract, quote validation design, five future proposals and a sealed-outcome prospective protocol. The prior archive and sealed holdout remain unchanged.
- Reproduced external audit `20261205T035611Z-1ae2dedbd2` without creating a second artifact. [Deliverables and verification](studies/MR008-context-data-readiness/README.md).

## 2026-12-04 — MR009 market context

- User amendment approved the archived TradingView label convention and Baseline-first evaluation. The specification was frozen at `8302701f94ac3e27202decd6e47efd9dfff8c26c` before analysis.
- Verified all 148 opened parent dates through 2026-11-24. Completed 3,552 observed SPX snapshots and 21,312 archived Policy D cell joins. The seven MR009 tests and the 80-test Track B suite passed.
- External runs `20261205T042325Z-6a53a44026` and `20261205T042943Z-5756c695ce`. Observed Call adverse excursion fell in the VIX contraction contrast. ADD agreement was associated with a lower favorable modeled Call rate than divergence. Combined context and Gamma proximity did not reliably separate outcomes. [Final report](studies/MR009-market-context/report.md)
- Production engineering and quote calibration are deferred. The existing research outputs and sealed holdout were preserved. Await separate authorization for further studies.

## 2026-12-05 — MR010 market context signal experiments

- Reconciled the actual MR009 scope, including the unexecuted joint ADD/TICK proposal and separate-market-freeze gap. Registered MR010 in `6973940033ce253c4859df7c0ecab7a475164692` and committed the market-stage receipt in `140408736be81a610d090d05261662dd623f717e` before accessing the archived option replay.
- Authenticated 148 opened sessions. Reproduced 3,552 MR006-S01 A/B book-days and 3,820 MR007 ledger positions. Ran 96 independent books and 86 tests. Verified two market outputs and 28 chronological artifacts byte for byte across separate runs.
- MR010's E02 and E03 were not supported as chronological signals. E01 and E04 require further exploration. E05 was not supported. Prior verdicts stand. [Report and run references](studies/MR010-market-context-signals/report.md)

## 2026-12-05 — MR011 day selection and entry timing diagnosis

- Committed the diagnostic specification at `51d3e1d603cf906ebae07e1270e5424e9b97a941` before summaries. Used only authenticated MR010 generated replay and market paths, with MR001 generated Gamma metadata. No new pricing or trading simulation.
- Reconciled 3,552 B/E04 book-days, 216 performance rows and 12 second-trade rows. An initial timing export field mismatch was corrected without changing the design. Primary external run `20261205T052540Z-5cb0892bcf` and reproduction `20261205T052615Z-9c25d84495` matched on 37 artifacts. All 93 tests passed.
- The designated day-selection contribution was +$1,850.76 and shared-date timing contribution −$142.56. The exact clock-matched reference lacked support, and the 10:00 and first-B feature contrasts did not justify a causal day-selection study. [Final report](studies/MR011-day-selection-entry-timing/report.md)

## 2026-12-05 — MR012 candidate strategy freeze and validation readiness

- Verified exact C01 and C02 source, boundary behavior, 3,552 archived decision marks, original verdicts and designated economics against pinned MR010/MR011 artifacts. No new session data, pricing or strategy search.
- Locked a future 500-session model-based observation protocol subject to separate authorization. Approximate sample-size estimates for the practical $15 effect span 1,556–3,830 scheduled dates at historical block scale and 2,906–6,299 with variance/attrition allowance. The 500-session design is underpowered for formal validation.
- Consolidated MR001–MR011 results, updated the negative findings and preserved later-episode and OR research questions as separate backlog items. [MR012 registry and deliverables](studies/MR012-candidate-freeze-readiness/README.md)

## 2026-12-05 — MR013 Opening Range breakout and acceptance

- Preregistered in `b9a2b450d71fe5b361d50fbe27bfe00fa8a6e9b7` before outcomes. Committed market-only findings and 13 artifact hashes in `0f53e2c6a68f1f5db038a06928cb3ebe0ef6b6e1` before reading the Policy D replay.
- Reconciled 148 already-opened dates, 71 complete Opening Ranges, 1,704 complete-OR marks and 21,312 spread cells across the full 148-date join. All matched hypothesis comparisons were support-limited. The four final/reproduction runs under the external MR013 root produced 13 and 18 identical artifacts per stage, including 14 case charts in the option stage.
- Original market run `20261205T163844Z-75faf2860b`, archived-label run `20261205T164344Z-9076e81e1f`. All 104 Track B tests passed. No repricing, chronological books, new sessions or validation. [MR013 report](studies/MR013-opening-range-breakout/report.md)

## 2026-12-05 — MR014 Opening Range market states and transitions

- Committed the specification as `e060ce2cdc4d777c93131493a54db07ca924bb70` before outcomes and the market findings and 26 artifact hashes in `43089b6d9a67e98e81a666c3ecda1b8e05eb2919` before opening Policy D. The frozen market run was `20261205T171422Z-9f0e039896`.
- Verified 148 reused dates, 71 full Opening Ranges, 200 observed transitions, and 21,312 Policy D joins. Primary same-session risk results reversed the raw comparison. H01 was unsupported at the practical target, H02 was contradictory, and both age questions lacked support.
- The archived-label run `20261205T171916Z-85d73db362` reproduced all six outputs. All 117 Track B tests passed and ten charts were independently checked. Below-OR Call economics reversed under equal-date weights. No chronological experiment, validation, repricing or holdout access. [Final report](studies/MR014-opening-range-market-states/report.md)

## 2026-12-05 — MR015 daily opportunity structure discovery

- Preregistered at `6c4e490de101d9ab43abfb99b12bc4d158c204ce`. Committed feature definitions and all five stage fingerprints at `ac28bedf6f8d6ded74a558a5180324fe836f9d1e` before the archived outcome join.
- Reconciled 148 dates, 3,552 decision marks, 21,312 exact Policy D cells, 4,251 windows and 567 original zones. Verified 187 byte-reproduced discovery artifacts, the 148-date atlas with 20 additional SVG views and 130 passing Track B tests. Kept the initial chart export correction in its separate run directory.
- Frozen feature run `20261205T203439Z-bd8fd4237b`. Final discovery run `20261205T204450Z-2e165dea87`. More spread-adverse prior return supported a limited MR016 research question, while stabilization prevalence was lower at favorable starts. No new experiment, raw/unopened data, or validation. [Report](studies/MR015-daily-opportunity-structure-discovery/report.md)

## 2026-12-05 — MR016 directional displacement and trend exhaustion dynamics

- Preregistered at `9fd7b2b0bcddca9a43334c84148dbeb958f1e5d9`. Corrected feature freeze `f0a66bf3bfe80540f1e16d12dc460ea0168a1c48` and market-only freeze `8fc5e182f6862fd6d04e48864490b05eff2883f9` precede archived option access.
- Reconciled 148 opened dates, 3,552 market marks, 21,312 archived Policy D cells, 4,251 windows and 567 inherited zones. Reproduced 204 byte-identical artifacts across stages, verified the dated SVG atlas and case links and passed 142 Track B tests.
- Observed-market run `20261205T215815Z-0c44bc3e5c`. Archived option run `20261205T220844Z-54edc5e8cb`. Carry forward one conditional Put displacement hypothesis for possible separate authorization. Preserve negative findings on exhaustion filters and both technical corrections. [Report](studies/MR016-directional-displacement-exhaustion/report.md) · [Verification](studies/MR016-directional-displacement-exhaustion/verification.md)

## 2026-12-05 — MR017 Put displacement chronological signal experiment

- Preregistered at `66906fa4112b925568aa314ae92f759b52276d2a`. Entry identities and code frozen at `706bd7aff25b7d6b7b39ad2a0ab150b428cdd77b` before archived event or label decoding. Final book run `20261205T232715Z-066932252d`.
- Reconciled 148 dates, 3,552 scheduled marks, 21,312 exact Policy D candidates, 2,664 book-days, 4,251 windows and 567 robust zones. Reproduced all 185 deterministic artifacts and passed 156 tests. The opportunity atlas contains 148 dated SVGs, 15 case pages and an index.
- The designated Put book was Not Practically Supported. Relative improvement over early Time-only came from shared-date timing, whereas absolute expectancy remained negative, the paired lower bound missed the practical benchmark and the secondary clock/range reference remained competitive. [Report](studies/MR017-put-displacement-chronological/report.md) · [Verification](studies/MR017-put-displacement-chronological/verification.md)

## 2026-12-05 — MR018 Put opportunity timing and payoff mechanism diagnosis

- The reconciled E01 d10w10 Baseline ledger retained 121 resolved outcomes and −$1,070.83 known net. The 43 stops incurred $2,827.09 of gross overshoot, and 26 triggered beyond the first hour. [Accounting and report](studies/MR018-put-timing-payoff-diagnosis/report.md)
- Same-entry d20w10 improved known Baseline P&L, while unresolved bounds and the risk-normalized interval crossed zero. The Conservative stress substantially changed exit lifecycles. Later favorable opportunities included both existing and new displacement episodes. [Mechanism evidence](studies/MR018-put-timing-payoff-diagnosis/mechanism-register.md)
- The 18 MR017 books and earlier verdicts remain frozen. The two completed runs reproduced 192 artifacts. [Verification](studies/MR018-put-timing-payoff-diagnosis/verification.md)

## 2026-12-06 — MR019 Practical Credit Spread Construction and Historical Opportunity Revaluation

- In the frozen census, 10-point PCV1 was feasible on 69.2% of Put and 55.5% of Call decision marks. Five-point feasibility was 6.8% and 11.0%. [Report](studies/MR019-practical-credit-construction/report.md)
- At original E01 admission times, width-10 PCV1 recorded +$930.39 known Baseline and −$4,272.76 Conservative. On jointly resolved Baseline pairs the difference versus original d10w10 was uncertain, and fixed 30-point positioning without a credit gate did better. [Report](studies/MR019-practical-credit-construction/report.md)
- Two execution runs verified the frozen construction and the revaluation independently. Preserve all historical verdicts. [Verification](studies/MR019-practical-credit-construction/verification.md)

## 2026-12-06 — MR019-S01 Unconstrained Target Credit Construction and Revaluation

- The user confirmed 10-point width. Treat the 30-point prior minimum as a historical PCV1 construction choice. [Specification](studies/MR019-S01-unconstrained-target-credit/specification.md)
- Recovered 368 Put and 396 Call marks with no changed common selections. Positive Baseline candidate payoff among the added marks accompanied negative Conservative outcomes and a lower known E01 replay contribution. [Report](studies/MR019-S01-unconstrained-target-credit/report.md)
- The research recommendation is a fixed-PCV2 study of early adverse consumption, subject to separate authorization. [Verification](studies/MR019-S01-unconstrained-target-credit/verification.md)

## 2026-12-06 — MR020 adverse movement risk discovery

- Froze reproducible market-only contrasts before joining PCV2. Both location contrasts and mirrored Call displacement passed. [Frozen findings](studies/MR020-adverse-movement-risk-discovery/market-findings.md)
- Exact pairing, observed paths, stop-buffer accounting and onset diagnostics preserved frozen opportunity and payoff records. [Report](studies/MR020-adverse-movement-risk-discovery/report.md) · [Verification](studies/MR020-adverse-movement-risk-discovery/verification.md)

## 2026-12-06 — MR021 session price location

- Preregistered E01 Put and E02 Call under PCV2. Froze and reproduced the six outcome-blind ledgers before reading payoff results.
- Independently reproduced archived outcome linkage, favorable-window identity, statistical tables and 148 daily atlas pages. [MR021 verification](studies/MR021-session-location-chronological/verification.md)
- Put Location is V02 Promising but Inconclusive. Call Location is V03 Not Practically Supported. Preserve all prior research verdicts. [Report](studies/MR021-session-location-chronological/report.md)

## 2026-12-06 — MR022 conditional momentum exhaustion

- Preregistered a sole primary Put within-quarter extreme contrast and an exploratory mirrored Call analysis. Reproduced and committed market-only results before option joins. [Market findings](studies/MR022-conditional-momentum-exhaustion/market-findings.md)
- Put H01 and mirrored Call ran in the adverse direction. Secondary mechanisms did not meet supported practical gates. Authenticated original PCV2 outcomes and MR021 admissions and reproduced the atlas. [Report](studies/MR022-conditional-momentum-exhaustion/report.md) · [Verification](studies/MR022-conditional-momentum-exhaustion/verification.md)

## 2026-12-06 ? MR023 Price Movement Development and Remaining Directional Risk

- Reproduced original H01 and all 60 later MR021 links. Put event-order interaction was ?0.09 points [?2.27, +2.08].
- Identical future bars preserved the Put difference. Initial admissions sampled earlier episode development.
- Closed the Location + Momentum research branch. The single follow-up question remains unrun. [MR023 report](studies/MR023-price-movement-development/report.md)

## 2026-12-06 — MR024 Call Displacement Chronological Experiment

- Froze E01/A/B at 123/144/75 admissions and reproduced all scenario results and atlas pages.
- E01 Baseline expectancy was −$4.51. Neither reference comparison reached the practical risk or payoff threshold. Conservative reversed relative to B.
- Recorded V03 and closed Location + Momentum as authorized. [MR024 report](studies/MR024-call-displacement-chronological/report.md)

## 2026-12-06 — MR025 post-entry risk evolution and stop mechanism discovery

- Authenticated all 5,195 PCV2 selections, independently reproduced the observed market freeze and diagnosed all 4,577 archived stops.
- Found most modeled stops without observed short-strike touch. Conservative caused many Baseline target-to-stop transitions on identical geometry.
- Registered half-buffer warning positives were too sparse for confirmation. No new entry, pricing or exit policy was executed. [MR025 report](studies/MR025-post-entry-risk-evolution/report.md)

## 2026-12-06 — MR026 pricing and stop threshold sensitivity

- Reconciled 48,106 original simultaneous marks and froze 37,799 contiguous observations before component analysis.
- Credit-only versus debit-only primary differences were smaller than 1.1 percentage points. Both inputs were required for most identifiable original target-to-stop transitions.
- Resolved 139 positions in all four combinations. Continued adjusted valuation remained unsupported for truncated lifecycles. [MR026 report](studies/MR026-pricing-stop-sensitivity/report.md)

## 2026-12-06 — MR027 fixed-geometry valuation capability

- Authenticated the original raw path references and reproduced all four MR026 post-exit coverage totals.
- Froze Stage A STOP after all four 80% coverage gates failed. Reconstruction, parity and mixed replay were unreached. [MR027 report](studies/MR027-fixed-geometry-valuation-reconstruction/report.md)

## 2026-12-06 — MR028 multi-horizon market risk

- Closed Pricing and Stop Sensitivity. Preserved MR027 Stage A STOP and the MR026 component findings.
- Froze independently reproduced market-only results before joining exact PCV2 archives. Four of six tests passed market progression. Call Session Location had the strongest SLR improvement.
- Reproduced archived correspondence and all daily atlas pages. Prior chronological verdicts remain in force. [MR028 report](studies/MR028-multi-horizon-market-risk/report.md)

## 2026-12-06 — MR029 Call Location SLR formation and admission diagnosis

- Preserved exact C02 as a frozen exploratory market confirmation candidate. No independent data access.
- The fixed +15-minute same-episode comparison failed both support gates. Preserved all short, censored and excluded episodes in the census.
- Reconciled all 109 original E02 entries and 470 SLR windows. Later cap-only SLR marks occurred on 55 non-SLR admission dates. [Report](studies/MR029-call-location-slr-opportunity-formation/report.md)

## 2026-12-06 — MR030 sequential opportunity selection

- Independently froze 50 E03 admissions with strictly earlier-date SLR training and a fixed 20-date warmup.
- E03 captured 22 SLR entries versus 34 for E02 on the common 128 dates. Both market and economic progression failed.
- Reproduced all evaluation and atlas artifacts. Rules, archived pricing, prior verdicts and closed research branches were preserved. [Report](studies/MR030-sequential-opportunity-selection/report.md)

## 2026-12-07 — MR031 market condition coverage and complementarity

- Committed matching and membership before future-risk access and independently reproduced market results before opening lifecycle outcomes.
- Both unions added SLR coverage and passed tail-risk and construction gates. Both failed precision preservation.
- Dual-direction retrospective coverage reached 134 common-eligible dates. Original books and verdicts remain frozen. [Report](studies/MR031-market-condition-complementarity/report.md)

## 2026-12-07 — MR032 dual-direction Location

- Froze exact shared-cap admissions and verified D01 parity with the earlier original Location entry on every date.
- D01 captured 49 SLR dates compared with 44 for dual Time-only. Market-risk and economic progression both failed despite adequate support.
- Reproduced archived evaluation and all 148 atlas pages. Original strategies, pricing and exit policy stand. [Report](studies/MR032-dual-direction-location/report.md)

## 2026-12-07 — MR033 entry risk state

- Authenticated prior initial-buffer and post-entry risk studies. Froze one sub-1.00 entry veto with the original D01 direction locked.
- Reproduced the corrected causal-only run before opening outcomes. All disabled-veto admissions matched D01 on 148 dates.
- D02 preserved coverage and failed both progression decisions. Archived findings and D01 remain intact. [Report](studies/MR033-entry-risk-state/report.md)

## 2026-12-07 — MR034 early-loss-control capability

- Preserved D01 and audited a single 30-minute checkpoint against authenticated original adjusted valuation support.
- Both scenario prefix-coverage gates failed, and each had fewer than 20 supported warning dates.
- Reproduced and committed the capability stop and 148-session atlas. Sequential evaluation was not opened. [Report](studies/MR034-early-loss-control/report.md)

## 2026-12-07 — MR035 valuation archive readiness

- Traced archive generation and retention and independently reproduced the existing 5,195-position and frozen D01 audits.
- Verified source, interval and adjusted-export gaps and preserved unknown raw causes.
- Reproduced immutable archive and sequential reader verification on synthetic fixtures. No historical replay or capture was activated. [Report](studies/MR035-valuation-archive-readiness/report.md)

## 2026-12-07 ? MR036 exit-independent valuation archive writer

- Implemented and verified versioned valuation persistence, complete slot accounting, independent scenario readers and synthetic parity through the unchanged calculator.
- Retained earlier verdicts and archive limits. A historical raw-record transformation requires separate authorization. [Report](studies/MR036-valuation-archive-writer/report.md)

## 2026-12-07 — MR037 historical archive transformation

- Authenticated legacy raw and adjusted lineage and replayed the original Policy D contract exclusively.
- The D01 pilot reconciled its validated reference records. Full historical parity passed. Checkpoint capability is evaluated separately. [Report](studies/MR037-historical-valuation-archive/report.md)

## 2026-12-07 ? MR038 Profit Protection

- Preregistered D04 and reproduced exact disabled Policy D parity on 286 scenario references.
- Independently reproduced and committed the causal D04 decisions before comparative outcome access.
- Reproduced the paired evaluation, support and 148-date atlas. Fourteen Baseline and four Conservative exits failed intervention support and sacrificed more positive payoff than downside avoided. [Report](studies/MR038-profit-protection/report.md)

## 2026-12-07 ? MR039 Call Session Location Confirmation Readiness

- Reconstructed frozen C02 market-only parity on previously exposed dates. Independent runs matched all parity, support, exposure and planning hashes.
- Audited Track A and Track B metadata. The seven documented sealed files stay inaccessible and there are zero verified eligible untouched dates.
- Proposed a fixed 720-session calendar with locked C02 methods and pre-enrollment custody verification. No date was assigned and no independent confirmation took place. [Report](studies/MR039-call-location-confirmation-readiness/report.md)

## 2026-12-08 — MR040 implementation and synthetic verification

- Recorded approved Revision 1 in the worktree before implementation.
- Implemented separate causal, archive identity and retrospective reporting interfaces. Reproduced the complete synthetic run. The 388-test Track B suite passed.
- Historical classification and outcome attachment remain pending separate authorization. [Verification](studies/MR040-archived-opportunity-pattern-prioritization/verification.md)

## 2026-12-08 — MR040 historical causal freeze

- Reconciled the 148 opened historical dates and verified causal source parity; classified the four approved patterns and froze outcome-blind matches.
- Two independent processes reproduced all six causal artifacts. Failed Breakout has five compatible pairs across five dates per direction, below the matching support floors. [Causal report](studies/MR040-archived-opportunity-pattern-prioritization/causal-report.md)
- Opportunity and outcome attachment remain separately authorized stages.

## 2026-12-08 — MR040 final opportunity attribution

- Attached the authorized PCV2 and MR028 archives to the authenticated causal freeze without reclassification or rematching.
- Reproduced all four attribution artifacts. Four pairs passed Stage A. CCS Stabilization ranked first on observed coverage. Incomplete recognition history could erase the lead, so MR040 recommended no pair.
- Preserved the prior verdicts and MR039 boundary. [Final report](studies/MR040-archived-opportunity-pattern-prioritization/report.md)

## 2026-12-08 — MR040 closure preparation and MR041 draft

- Recorded acceptance of MR040 results and preserved its official recommendation NONE, exact ranking and unresolved bounds. [Closure preparation](studies/MR040-archived-opportunity-pattern-prioritization/closure-preparation.md)
- Recorded the research owner's separate allocation to CCS Stabilization, with CCS Pullback next. Prepared one proposed market-only onset contrast. [MR041 design draft](studies/MR041-ccs-stabilization-development/design.md)

## 2026-12-08 — MR040 closure documentation and MR041 Revision 1

- Finalized MR040 closure documentation and rechecked the approved specification and freeze receipt hashes. Retained the separately recorded human research allocation. [Closure record](studies/MR040-archived-opportunity-pattern-prioritization/closure-preparation.md)
- Specified MR041 causal onset, exact matching, support checks and signed SLR inference for final approval. [Revision 1 design](studies/MR041-ccs-stabilization-development/design-revision-1.md)

## 2026-12-08 — MR040 closure acceptance and MR041 synthetic implementation

- Recorded the user's acceptance of MR040 closing documentation. Recommendation NONE, the frozen records and the independent planning allocation carry forward.
- Froze MR041 Revision 1 before implementation, then verified the causal and risk components on synthetic data. Two fresh processes reproduced both outputs. [Verification](studies/MR041-ccs-stabilization-development/verification.md)

## 2026-12-08 — MR041 historical causal verification

- Reconciled all 3,552 morning Stabilization tags, verified inherited causal sources and independently reproduced eight artifacts.
- Froze one compatible pair on one date and stopped below both approved support floors without opening outcomes. [Causal report](studies/MR041-ccs-stabilization-development/causal-report.md)

## 2026-12-08 — MR041 closure and MR042 research planning

- Recorded the owner-accepted MR041 closure with insufficient comparable support. The frozen ledgers and untested hypothesis are preserved. [Closure](studies/MR041-ccs-stabilization-development/closure.md)
- Drafted MR042 as a descriptive fresh-onset anatomy study for human review. Reviewed study documents and causal receipts only. [Revision 0 plan](studies/MR042-ccs-stabilization-opportunity-anatomy/research-plan.md)

## 2026-12-08 — MR042 Design Revision 0

- Recorded acceptance of MR041 closure and in-principle approval of the MR042 plan. Prepared the onset anatomy design for review using documentary sources only. [Design Revision 0](studies/MR042-ccs-stabilization-opportunity-anatomy/design.md)

## 2026-12-08 ? MR042 synthetic verification

- Froze approved Revision 0 before implementation. All 412 Track B tests passed, including 12 MR042 tests. Two fresh processes reproduced causal, retrospective and chart artifacts. [Verification](studies/MR042-ccs-stabilization-opportunity-anatomy/verification.md)
- Kept historical data and outcomes closed. Historical execution awaits separate authorization.

## 2026-12-08 ? MR042 historical causal freeze

- Reconciled authorized market sources and frozen MR040/MR041 records. Verified all 534 fresh onsets. The 30-minute and observed-session views were complete and 402 trailing 60-minute paths were complete.
- Reproduced ten artifacts in two independent processes and froze the case rules. No outcome files were opened and no cases were selected. [Causal report](studies/MR042-ccs-stabilization-opportunity-anatomy/causal-report.md)

## 2026-12-08 ? MR042 opportunity anatomy complete

- Attached original archived PCV2 and MR028 outcomes to the accepted causal freeze. Reconciled all 534 onsets and 342 joint-known records. Independent processes reproduced all nine attribution artifacts.
- Retained 28 deterministic visual cases, the full-cohort summaries and contrary evidence. Recommended no mechanism and stopped for human review. [MR042 report](studies/MR042-ccs-stabilization-opportunity-anatomy/report.md)

## 2026-12-08 ? MR042 closure and MR043 research planning

- Recorded owner acceptance of MR042 closure, recommendation NONE and deferral of CCS Stabilization development. Verified the preserved specification and both receipt hashes. [MR042 closure](studies/MR042-ccs-stabilization-opportunity-anatomy/closure.md)
- Drafted one CCS Pullback development question after reviewing prior documents and tag definitions. Outcome archives stayed closed. [MR043 Research Plan Revision 0](studies/MR043-ccs-pullback-development/research-plan.md)

## 2026-12-08 - MR043 Research Design Revision 0

- Recorded acceptance of MR042 closure and in-principle MR043 plan approval. Drafted a single Pullback confirmation and invalidation sequence using prior documents only. [MR043 Research Design Revision 0](studies/MR043-ccs-pullback-development/design.md)

## 2026-12-08 - MR043 synthetic verification

- Froze the approved MR043 specification and implemented the completed-bar lifecycle, representative freeze, archive accounting and progression gates. All 428 Track B tests passed and independent synthetic hashes matched. [MR043 synthetic verification](studies/MR043-ccs-pullback-development/verification.md)
- Historical causal and outcome archives remained closed.

## 2026-12-08 - MR043 historical causal freeze

- Reconciled 329 Pullback episodes on 121 dates and all 312 eligible setup lifecycles. Verified 53 distinct bearish confirmation marks on 41 dates. Two independent processes reproduced nine artifacts. [MR043 causal report](studies/MR043-ccs-pullback-development/causal-report.md)
- Froze the earliest setup per confirmation mark. Opportunity, market-risk and economic archives stayed closed.

## 2026-12-08 - MR043 outcome evaluation complete

- Reconciled all 53 common-supported frozen pairs on 41 dates. SLR declined 24.80 pp, every period declined and all three tail gates failed. No mechanism advanced.
- Independently reproduced six retrospective artifacts and stopped for human review. [MR043 report](studies/MR043-ccs-pullback-development/report.md)

## 2026-12-08 - MR043 closure and existing onset review

- Recorded accepted closure and mechanism recommendation NONE. Rechecked the causal and attribution receipt hashes and the published retrospective artifact hashes.
- Reviewed the existing summary for all 156 bearish onsets, keeping later lifecycle groups separate. Recommended deferral of CCS Pullback and identified unpublished date and period breakdowns. No historical calculations were run. [MR043 closure and onset review](studies/MR043-ccs-pullback-development/closure.md)

## 2026-12-08 - Pattern initiative paused and research handoff prepared

- Recorded the owner-approved deferral of PCS Pullback and CCS Trend Continuation, preserved the original verdicts and documented the new research allocation. [Track B research handoff](findings/track-b-research-handoff.md)
- Consolidated existing reports without new historical analysis or publication.

## 2026-12-08 - Research handoff accepted and Track B on standby

- Recorded the owner's acceptance. The MR040 initiative remains paused. Track B is on standby for an explicitly authorized targeted research request from Track A development or diagnosis. [Track B research handoff](findings/track-b-research-handoff.md)
- Preserved all research verdicts, artifacts, reproduction records and data boundaries. No new study or historical work began.
