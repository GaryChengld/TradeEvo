# V002 r5 final engineering evidence completion

## Authority and scope

Owner-authorized EC-1, EC-2 and EC-3, following acceptance of substantial ER-09 evidence and accessible ER-10 investigation. StrategyResearch checkpoint `dfd244a0f1c550c3ab66ba67f643656c0921e974`. Frozen strategy `ceabb539e313e7a03694e6b6f98583b9df845628`, E1 `8ccd72c291f933b224c36234b95944e2bbe30843`, S1 `ec7187825dc77f9589b3acddac7dadff3e807a33`, E2 `dd890e67b34562e8376b6dd2b2f98fd67a376ff6`. Historical execution `ecbdd58f55d1d30b62913edba080d41fbf03f9a2`, publication `c2245e9bf2406c8dadba3872db427fd9395cd467`, extension `a42cc7e842bcba12f9b24a5c553e0249440d79a8`, starting quantitative publication `94c3333e4577955251a9eec7757477e1fded3cfe`. Local and remote starting branches matched. Selection and diagnostic production files are unchanged from historical execution source.

The offline plan was frozen before new calculations. SHA-256 `c7a06ec839eb5dc689d97b61d22c26555378edab20d4b6c21cd497eb607866fd`. Executed source SHA-256 `b7f400724a9a76a6cb97a8e8785e0b885accfc4905956ca1f2e02283481485db`. Python 3.12.10. The scope is engineering evidence verification within the recorded historical population. No strategy execution, pricing, order simulation, new backtest, optimization or scientific hypothesis disposition.

## Integrity

The three accepted ZIP identities matched the pinned hashes and their extracted files and included member checksums were checked before and after. Original summary file hashes also matched before and after. Counts reconcile for 148 sessions, 592 variant-sessions, 161 trades, 80,640 decision-side records, 42,624 entry-window identities, 255,744 forward horizons, 1,774 position checks, 6,461 candidate assessments and 174 recorded side-selection contexts. Original raw archive files and individual execution journals were not accessed in this completion run. Their bytewise preservation was not independently reverified in EC. The accepted earlier archive integrity evidence remains available. No original material was modified.

## EC-1 candidate selection

Against frozen sections 4.1–4.3 and 5.1–5.3 and the executed Java semantics, independently reconstruct recorded listed membership using adverse distance, inclusive 2.5 sigma range and the listed 10-point long leg. Require all marks, choose farthest floor-passing candidate first (distinct short strikes), and check the selected candidate against the cap and deep placement restriction. The cap and placement are subsequent checks. Structural lines use recorded availability; eligibility requires strictly between spot and strike and sufficient strike distance. Cross-side selection uses recorded eligible side state and buffer, with DEFICIT preference then the 0.25 buffer rule. Trace actual entry authorization to the selected side, original trade strikes, submitted SELL_LIMIT order and associated entry fill IDs.

All 174 contexts reconcile recorded listing membership and candidate ordering, cap/placement, retained line qualification and cross-side outcome. Classification RECONCILED_WITH_PARTIAL_RANK_EVIDENCE 174, full frozen selection 0, unassessable 0, discrepancy 0. The partial classification is conservative because upstream prior-state/gate reconstruction and independent native listing/mark provenance are outside the check. Retained listed candidates are not a theoretical option grid or independent validation of the MODEL quotes. All 6,461 candidate identities reconcile.

| Cushion | Below floor | Floor passing |
|---|---:|---:|
| <=0.40 | 0 | 1,040 |
| (0.40,0.70] | 351 | 415 |
| >0.70 | 4,634 | 21 |

There are 4,985 below-floor, 1,302 other floor-eligible, 174 side-selected and 161 actual selections. The seven contexts with numerical higher-cushion eligibility contain 20 candidates satisfying all three recorded predicates. Seven rank winners (one per context) and 13 farther-ranked-first alternatives reconcile. One additional >0.70 floor-passing assessment fails a subsequent numerical predicate. The seven context winners are recorded side selections, not necessarily actual cross-side authorizations. All 13 non-traded side selections lost to the other side, 11 by DEFICIT preference and two by range buffer; they are not asserted as unfilled orders. Results and stable IDs are in ec1-context-reconciliation.csv, ec1-candidate-ranking.csv, ec1-higher-cushion.csv, ec1-nontrade.csv, ec1-census.csv and ec1-rule-inventory.csv.

## EC-2 independent S1 calculation

Reconstructed each prefix from the retained complete slot grid starting at the entry decision nominal clock slot, ending at check slot; terminal VALID first-delivery availability must be at or before check cutoff. SessionInputs sets the terminal VALID status time at the accepted first delivery availability. Retained final journal projection supplied these values to the verified extension. No future close was used. Fixed ruler is from entry geometry, independent of the check's recorded diagnostic value. PCS favorable maximum and CCS favorable minimum, exact earliest occurrence, clock-slot elapsed time and ordered undefined reasons match S1 sections 4.2–4.8. Compare F, q, elapsed, status, reason and identity exactly. The approved numerical check uses absolute tolerance 1e-12 plus 1e-12 times absolute expected, with exact numerical zero. No rounding or numeric sentinel.

| Variant | Full prefix | Defined | Undefined |
|---|---:|---:|---:|
| E-0/H | 1,591 | 1,199 | 392 |
| E-P/H1 | 63 | 48 | 15 |
| E-P/H2 | 63 | 48 | 15 |
| E-P/H3 | 57 | 39 | 18 |
| Total | 1,774 | 1,334 | 440 |

All 1,774 FULL_PREFIX_RECONCILED on the retained causal modeled bar evidence. No formula-only, identity-only or unassessable checks. All 440 undefined reasons ZERO_ELAPSED_SLOT. No F, q, elapsed, status, reason, Z_F or identity mismatches. Maximum absolute and relative residual both 0.0. No exact tied favorable reference, defined genuine zero or late-eligible bar check was observed in this population. Controlled tests cover later tie producing exact zero, zero elapsed, adverse sign, missing slot, missing intermediate bar, cutoff exclusion and numerical comparison. No claim of historical late-data or native timing qualification. Check rows, undefined/tie subset and variant summary are external.

## EC-3 coverage and discrepancies

The final register retains 36 question, 23 hypothesis and eight kill-test identities. It additionally records 11 explicitly deferred dependency groups and all CR-H17–38. Of 67 inherited mapping rows, 28 are available in accepted evidence, 2 are derivable from structured evidence alone, 6 from structured evidence and journals, 2 from structured evidence and archives, 12 require new controlled experiments alone, 1 requires population and provenance, 1 requires unrecorded evidence and experiment, 1 requires experiment and provenance, 3 require experiment and population, 2 require structured evidence and experiment, 1 requires producer/provider provenance alone, 8 require experiment and scientific interpretation. These classifications are dependency assessments, and do not assert that new experiments or scientific comparisons have been executed. Original criteria are retained from package 003; full private research documents are external.

CR-H32 nominal R2 11 at five minutes, 22 within ten, 34 within twenty (formerly 12/23/35). CR-H33 preceding 15-minute adverse >=15 points 5/7 full-width versus 11/58 other R2 (formerly 10/58), retrospective only. CR-H34 complete 30-minute event denominators 1136/5566 QUIET,447/1595 DEFICIT,478/1649 BUILDING_OBSERVED,418/1832 combined CONFLICTED. CR-H35 exact R2 decimal gross -4116.35598648209463, fees 390.00, adjusted -4506.35598648209463 USD; cause of approximately USD 0.034 discrepancy not established. CR-H36 fixed deep/pressure recoveries 50/65 and 15/65 versus changing-scale 60/65 and 52/65; missing observation limitations retained. CR-H37 session-weighted rates QUIET 22.26%, DEFICIT 24.47%, BUILDING_OBSERVED 23.26%, CONFLICTED_DATA 18.69%, CONFLICTED_UNRESOLVED 22.73%; coarsened comparison does not meet original E-H2 matched cushion. CR-H38 confirmed same-record ADD/VIX equality June 17 and June 22, source locators in 003. ER-10 accessible scope complete; producer provenance unresolved and mapping defect not established. None of these are scientific closure determinations. No new material candidate selection, S1, accounting or source identity discrepancy was found.

Explicitly defer survival/causal modeling, sparse adjustment, additional Q3 trajectories, first-excursion extraction, artificial matched-cushion reconstruction, predictive models/thresholds, comparator experiments, ablations, new historical populations and provider investigation. Further extraction needs separate authorization. ER-09 full requested scope remains partial.

## Verification and handoff

`python -m unittest discover -s scripts -p 'test_v002*.py' -q` ran 24 tests, 24 passed, zero failed. Five new controlled test methods exercise frozen rank before cap, missing mark, cross-side precedence, tie/zero elapsed, cutoff exclusion, incomplete slot grid, missing intermediate observation, CCS clock-slot arithmetic and numerical tolerance. Existing 19 extraction and analysis tests also pass. The controlled test scope does not independently exercise every requested synthetic case (in particular the coverage audit and end-to-end order identity tests rely on actual evidence joins). No production Java changed, no Java or historical regression execution.

Output directory `C:\Workspaces\sharedData\ODTE-SPX\V002\backtest-restuls\v002-r5-exploratory-001\final-engineering-evidence-completion-002`, ZIP sibling `final-engineering-evidence-completion-002.zip`, 276,580 bytes, 22 files, 21/21 checksums verified, SHA-256 `f1d7007f9a9459de6d18610272397e40fa020b4c19c8285c1dc4af395b6e563c`. Initial successful 001 retained; 002 adds explicit coverage dependency classifications and entry-fill IDs. Both use the frozen completion plan. Use 002 with the original, extension and accepted quantitative 003 ZIPs, without duplicating raw data. Reproduce with `python scripts/v002-final-completion.py <original-run-directory> --identity <unused-id>`. Package manifest and receipts provide exact identities. No direct transfer to Claude.

Bounded engineering completion is ready for Coordinator review within the documented partial EC-1 and EC-3 criterion limitations and independently reconciled EC-2 historical check scope. Scientific and economic validation are not established. V002 research remains open.

Publication strips the executed source's trailing blank line and Git normalizes line endings. The execution receipt retains the executed source hash.
