# V002 r5 historical evidence extension 001

## 1. Authorization and scope

Owner authorization `V002_R5_HISTORICAL_EVIDENCE_EXTENSION_AUTHORIZED`. This extension reads the first completed exploratory historical MODEL run and produces descriptive research labels. It does not invoke strategy execution, replay, quote generation, alternative fills or parameter search. Claude and the Coordinator retain responsibility for scientific conclusions. The four historical variants remain separate.

## 2. Source identities

| Identity | Value |
|---|---|
| StrategyResearch research publication | `0f64c549e0f0181007675b73d85e866492f06fbb` |
| Frozen V002 r5 | `ceabb539e313e7a03694e6b6f98583b9df845628` |
| E1 / S1 / E2 | `8ccd72c291f933b224c36234b95944e2bbe30843` / `ec7187825dc77f9589b3acddac7dadff3e807a33` / `dd890e67b34562e8376b6dd2b2f98fd67a376ff6` |
| Original engineering publication | `c2245e9bf2406c8dadba3872db427fd9395cd467` |
| Original execution source | `ecbdd58f55d1d30b62913edba080d41fbf03f9a2` |
| Original evidence generator | `52a3dcf3abaa3ad1785084324b756b63c5bf1d31` |
| Pinned population SHA-256 | `090b7d57c6587fe969e43d3a6ffbffb1605ec00d7144f1124976c9aed497047e` |
| Original research-handoff ZIP SHA-256 | `cae159bc7407a3d08d21106c251b79837433c8d13c3de210a368be6daFA7b755` (case-insensitive) |
| Extension generator SHA-256 | `7967ee67bbb6ce33dd36ab2a331d8ae246af26df477aa4faf136927345b0a863` |

Read the required strategy, historical annex, report questions, change and design rationale, S1, E1, E2, implementation-fidelity report, research analysis and methodology records at the research publication. The frozen strategy document was also retrieved directly at its approved commit. The publication contains subsequent governance annotations. The prior engineering report and run manifest bind the executable historical evidence to the frozen strategy and approved supplements. Local and remote starting TradeEVO HEAD both matched the original engineering publication. The remote is public and PR #1 was confirmed open, draft and unmerged.

## 3. Extraction methodology

`scripts/v002-evidence-extension.py` reads the original manifest, pinned population and official settlement mapping, original CSV handoff, projected decision and session JSONL, and the final recorded market and session diagnostic payloads in the retained journals. It imports only the original evidence reader and accounting summarizer as Python functions. No Java application or strategy class is called. Historical SPX price labels come from the actual final retained bar evidence, and availability at the original cutoff is checked before a decision reference is used. Later closes and full intervals supply research outcomes. ADD classifications derive independently from archived rows using the exact historical slot-containment and modeled cutoff definition, including the inherited `RadarsHistory.time` label normalization. The retained sample values, source slots, labels and modeled availabilities are compared for the last recorded sample prefix. Raw archive row values and original evidence are read-only.

## 4. WP1 — ER-01R ADD availability

Aggregate source-record counts over the common 148 dates (the archived source observations are shared across conventions):

| Source classification | Records |
|---|---:|
| Archived index-history rows | 12,221 |
| Numeric ADD values | 11,254 |
| Null or absent ADD values | 967 |
| Non-null invalid ADD values | 0 |
| Numeric values within observed prefix | 10,698 |
| Usable values after their own slot cutoff | 10,551 |
| Usable values by their own slot cutoff | 147 |

The history array is absent on 1/148 dates, numeric ADD exists on 147/148, and usable numeric ADD exists on 145/148. There is substantial source-record presence. The dominant measured attrition is the modeled cutoff (10,551/10,698 = 98.63% of usable records), particularly observations exactly at the interval end with modeled visibility 90 seconds later than the label and after the cutoff at 60 seconds. Native timestamps, vintage and overwrite risk remain unknown.

| Slot or recorded decision statistic | H1 | H2 | H3 |
|---|---:|---:|---:|
| Full 78-slot grid assignable contained source records | 10,698 | 10,698 | 10,559 |
| Full grid cutoff-available assignable source records | 147 | 147 | 15 |
| Repeat exclusions among cutoff-available records | 0 | 1 | 0 |
| Full grid derived selected samples | 147 | 146 | 15 |
| Dates with derived selected sample | 136 | 135 | 10 |
| Actual aligned-current recorded snapshots | 15 | 15 | 15 |
| Recorded snapshots with baseline sample in `[f,n−2]` | 441 | 441 | 431 |
| Recorded decision-side outcomes INSUFFICIENT | 19,058 | 19,058 | 19,072 |
| Recorded decision-side outcomes MISSING | 350 | 350 | 350 |
| Recorded decision-side outcomes UNMATCHED | 83 | 83 | 80 |
| Recorded decision-side outcomes NEUTRAL / CONFIRMATION / DIVERGENCE | 661 / 6 / 0 | 661 / 6 / 0 | 650 / 6 / 0 |
| Dates with at least one determinate alpha | 7 | 7 | 7 |

The H1/H2 full grid includes slot 78. All 132 H1 selected slot-78 observations have label 15:59, with modeled availability 16:00:30. Those observations are outside the last retained strategy decision snapshot and never represented by `alignedCurrent` in the decision projections. H2 excludes one such sample as REPEAT. H3 moves H1 source slot 78 to target 79, outside the grid. This explains the difference between full-grid assignment counts and the 15 aligned-current snapshots. The 15 corresponding H1 samples occupy 10 sessions. Repeated numerical values are distinguished from record identity, and repeat exclusions are convention-specific. No stale-reading inference is made.

`PressureEvidence.addSummary` populates `alignedCurrent` with the fixed sample at current target slot `n` before testing feed presence and baseline. `addSampleLabel`, `addSampleAvailability` and `addSourceSlot` are that sample's source label, modeled availability and source slot. They identify neither a carried-forward sample nor proof of a baseline or a determinate alpha. A baseline can exist with no current sample. A baseline is required in `[f,n−2]`; feed presence is separately required in `[T−10 minutes, cutoff]`. The retained sample-prefix checks found zero value/label/availability/source-slot discrepancies.

The research report grouped UNMATCHED with valid alpha in one row. The strategy's `PressureEvidence.Add.missing()` treats UNMATCHED as missing participation evidence. Determinate alpha here means NEUTRAL, CONFIRMATION or DIVERGENCE. H1/H2 have 667 determinate side outcomes and H3 has 656. Counting UNMATCHED as a separate reached-baseline, non-determinate category yields 750 and 736 respectively. The seven-date coverage is unchanged.

Specific dates from actual H1 snapshots:

| Date | Source label / target | At target and following snapshot | Next snapshot | Evidence |
|---|---|---|---|---|
| 2026-04-02 | 12:23 / slot 35 | 12:25 and 12:30 INSUFFICIENT | 12:35 MISSING | The sample is not yet in `[f,n−2]` when feed is present; at the first baseline-eligible time feed presence has expired. |
| 2026-04-20 | 14:36 / slot 62 | 14:40 and 14:45 INSUFFICIENT | 14:50 MISSING | Same temporal separation. |
| 2026-11-06 | 14:23 / slot 59 | 14:25 and 14:30 INSUFFICIENT | 14:35 MISSING | Same temporal separation. |

The archive has no later numeric ADD label on each of these three dates. Complete three-variant special traces cover these dates and the seven determinate-alpha dates (04-17, 04-27, 06-18, 06-22, 09-23, 10-09, 10-22). All 444 variant-session and 34,632 full-grid slot rows retain explicit source/target and cutoff classifications, candidate evidence and last-snapshot assignment where recorded. The 132 slot-78 samples are descriptive grid assignments only. No further alpha or strategy decision is evaluated.

## 5. WP2 — ER-08 forward-path evidence

The package contains 42,624 recorded entry-window decision-side identities, 10,656 per variant, with six horizons each (255,744 rows). Each variant has 63,808 complete rows, 116 incomplete rows and 12 reference-unavailable rows. Entry-window scope is nominal 10:30–13:30 inclusive; the missing decision-side census reflects recorded snapshot coverage, including sessions with no ruler. A missing reference remains unavailable. Each present row retains the original decision, side, state, flags, reference, ordered gate result and actual entry link. The path includes 5, 10, 15, 30, 60 minutes and close. Beyond-close requests are capped and labeled truncated. No missing value is imputed.

Favorable signed move is future close minus reference for PCS and reference minus future close for CCS. Adverse and favorable maxima are nonnegative; close-based and complete-post-cutoff intrabar extreme-based values have distinct denominators and timestamps. Intrabar ordering is unknown. Fixed ruler and decision-time remaining sigma quantities provide reference units. A strike cushion is supplied only for a recorded selected pair. The horizons use nominal decision-time anchors, while the actual cutoff excludes already available or overlapping intervals from the applicable research measures. This is descriptive unmatched evidence, not a matched comparison or predictive test.

## 6. WP3 — Entry geometry

161/161 actual trades and 6,461 recorded candidate assessments at their entry decisions: H1 204, H2 204, H3 242 and E-0/H 5,811. All 161 actual selected candidates are identified. Candidate dispositions comprise 4,985 BELOW_FLOOR, 1,302 OTHER_FLOOR_ELIGIBLE_CANDIDATE and 174 SELECTED_FOR_SIDE (side selection is distinct from actual trade selection). All actual entries are UNSTRUCTURED; 18/18 E-P and 138/143 E-0/H lie at entry cushion ≤0.70 with approved selected-placement floor >0.40. Five E-0/H entries are above 0.70. The tables retain candidate prices/marks, marks' recorded timestamps, cushion and credit eligibility measurements, actual selection, and recorded line assessments. The geometry predicates are descriptive fields independent of ordered selection disposition. Strike-grid points excluded before becoming candidate assessments are outside this candidate row census. No new candidate or MODEL mark is generated.

## 7. WP4 — Exit, recovery and terminal evidence

All 161 trades have entry geometry, pre-exit summary, post-exit paths at six horizons (966), recovery summary, and independently reconciled terminal arithmetic. Underlying path table includes 10,474 recorded slot observations, and 524 path rows cover the eight full-width terminal trades. Terminal classification counts are E-0/H 128 OTM, 7 partial-width ITM, 8 full-width ITM; each E-P variant has six OTM. E-0/H's 65 deep-break exits include 54 OTM, four partial-width ITM and seven full-width ITM; each E-P has three deep-break exits, all OTM.

The first observed pressure/deep crossing is measured on observed closes after the entry decision, distinct from the entry cushion and actual eligible exit evaluation. Entry-to-exit summary separates nominal trigger, cutoff and closing fill/settlement; post-exit horizons are anchored at the exit decision, with actual closing fill or settlement separately identified. Actual exposure may persist after an exit decision. The close-path recovery summary has 160/161 complete through-close observation windows. Recorded valid-close observations reach the entry price in 121, favorable side of the original short strike in 161, above deep boundary in 156, and above pressure boundary in 146. These are first observed recoveries, not claims about unrecorded intrabar paths or realizable alternative orders. Missing observations can hide an earlier crossing. Entry reference sigma decays by remaining clock slots for descriptive cushion. At session close the cushion is undefined; official settlement evidence is separate.

The exact Decimal terminal debit and gross payoff calculations reconcile in 161/161 trades with the original `trade-paths.csv`. Terminal payoff uses original actual opening credit and original contract width; settlement provenance comes from the pinned official mapping. The hypothetical payoff arithmetic is a descriptive label. No hold-to-settlement comparator or hypothetical execution was run.

## 8. WP5 — S1 and mechanism evidence

All 1,774 original S1 check identities join to actual decision snapshots, actual trade identities and the original F/q/Z_F/status values. There are 10,644 supplemental path rows (six horizons per check). Rule ledger has 9,032 rows: actual evaluated rule records plus 161 final-market late-policy records. Actual primary selections are R1 1, R2 74, R3 19, H 66 and L 1. D is recorded NO_TRIGGER on 1,774 checks. R1 and H each record 51 NOT_EVALUABLE checks. The H rule fired on 66 checks; all 66 were base-threshold eligible using the recorded debit and base numerator over 120. None required overlay-only eligibility. R3 fired on 37 checks (including co-triggers), with 19 primary selections. The underlying line is absent for all entries, so a structural predicate lacks its required reference. Recorded rule details preserve relevant gate and data conditions; a missing structural reference must not be classified as an observed structure crossing.

The single 15:45 L evaluation selected EXIT_TIME (subsequently settled). There were no HOLD_LATE selections. For all 161 trades the final-market slot-76 `lateDecision` and `lateDecisionStatus` are null while `lateFinalStatus` is VALID. `V002Session` evaluates the 15:50 policy only in `LATE_HOLD`; raw final slot-76 status is not an actual slot-76 strategy evaluation. Consequently the 15:50 policy and EXIT_LATE_DATA are NOT_REACHED in this population, not evaluated false. EXIT_DATA_GAP was evaluated with no trigger. There were no extra late checks manufactured from final market observations.

## 9. WP6 — Integrity and reconciliation

- 148/148 pinned archive hashes matched before and after extraction; the pinned population digest matched, 592 distinct variant-session identities and 161 actual trades remained accounted for.
- The five recorded original run summary hashes, original 27 package-file hashes, ZIP integrity and original unpacked package checks were verified before and after extraction. The original complete journals were opened read-only; no prior full-journal byte-hash inventory was used to claim full-journal bytewise revalidation.
- Reconciled identity multisets independently against the retained session summaries: 349 orders, 642 fills and 642 fee receipts, zero duplicates and unmatched. All 161 gross, filled-leg fee, fee-adjusted P&L, exit-class and settlement arithmetic comparisons passed with exact Decimal equality. Complete net remains unavailable where inherited non-fill settlement charges are unqualified.
- A separately executed CSV key audit found zero duplicate keys in `add-session-availability`, `add-slot-alignment`, `decision-side-forward-paths`, `entry-geometry`, `entry-candidate-geometry`, `trade-post-exit-paths`, `trade-underlying-paths` and `s1-diagnostic-extension`. Source join assertions completed without missing identities. The original 80,640 decision-side and 1,774 diagnostic rows were counted. Exact original trade IDs and realized results were preserved.
- The verified extension manifest and reconciliation report give all table row counts. Blank fields denote unavailable or inapplicable evidence. The path coverage table reports incomplete and reference-unavailable cases separately.

## 10. Engineering discrepancies

No material original execution or mapping discrepancy was detected by the performed comparisons. The alpha aggregate terminology and slot-76 interpretation differences above are evidence-definition findings for Coordinator review. Three initial extraction attempts stopped before output creation because the first parser assumed a present history array and canonical two-digit ASCII time labels. The extractor was corrected to match the established archive parser and tested. One read-only extraction attempt was deliberately interrupted before output creation to improve causal mechanism labeling and identity reconciliation. No original run was rerun or altered.

## 11. Evidence limitations and remaining requirements

The source data retains archived labels and modeled availability, and lacks native ADD/VIX attestation, archive vintage and overwritten records. SPY provenance remains unverified. The remaining data gaps, lack of actual option quotes and execution, unqualified settlement fee scope and original historical MODEL assumptions remain applicable. The original candidate records do not provide executable counterfactual prices; the path labels do not constitute matched comparisons. The report-question mapping points to the original and extended evidence for ER-01R, ER-08, entry geometry, deep break, recovery, terminal payoff, E-H2/H4/H7/H8/H9/H12/H14/H15 and E-M3. A causal or matched design, alternative order execution or new historical evaluation would require separate authorization and evidence. Scientific hypothesis dispositions and research closure are reserved for the research workflow.

## 12. Tooling and verification

`python -m unittest discover -s scripts -p test_v002_evidence_extension.py -q` passed 5/5 controlled tests (cutoff boundaries, repeats and duplicate labels, H3 predecessor, inherited label normalization, both side signs, horizon truncation, missing intervals, intrabar cutoff treatment, geometry/settlement, recovery and create-only preservation). The complete descriptive extractor executed to exit code 0, including its population, actual-sample prefix, exact S1, accounting, terminal arithmetic, original hashes and ZIP assertions. Independent CSV key and ZIP checksum audits also passed. No production/shared Java source was edited, and no strategy or engineering regression execution was needed in this extension.

## 13. Research handoff contents

The self-contained extension is intended for use with the original `research-handoff.zip`. It contains 31 files, including the requested per-work-package CSV/JSON tables, field definitions, manifest, reconciliation report, question/hypothesis evidence mapping, reproduction instructions and SHA256 inventory. No raw market file, complete execution journal, strategy source or credentials are included. The ZIP and its 30 listed checksums passed independent verification. No transfer to Claude was performed.

## 14. Exact package identity

`C:\Workspaces\sharedData\ODTE-SPX\V002\backtest-restuls\v002-r5-exploratory-001\research-evidence-extension-001.zip`

- Size 20,077,788 bytes.
- SHA-256 `820aff37e7c349b59b7dcfb3cc1121f43ed9289c054437c0792308d51787e590`.
- Unpacked sibling `research-evidence-extension-001/`.
- Original package and all original artifacts remain in their original locations.

## 15. Reproduction

At the published extractor revision, run the unit command above and `python scripts/v002-evidence-extension.py <completed-run-directory>` against an authorized preserved copy of the original run with its pinned archive and bundle paths accessible. The script requires both extension paths to be absent. It verifies the original package and manifest hashes, reads existing journals without invoking strategy execution, creates a new extension directory and ZIP, and checks all package hashes. The existing extension must not be overwritten.

## 16. Disposition

Historical Evidence Extension 001 is ready for Coordinator review and Owner handoff to Claude. This is additional factual evidence within V002 r5. Scientific and economic validation remain unestablished. Research closure and a successor version are outside the authorization.
