# V001 r5 first exploratory research closure

**V001_R5_POST_BACKTEST_DIAGNOSIS_REVIEW_ACCEPTED**

| Disposition | Value |
| --- | --- |
| Scientific evaluation | COORDINATOR_AND_OWNER_ACCEPTED |
| Root cause diagnosis | COORDINATOR_AND_OWNER_ACCEPTED |
| First exploratory evaluation | CLOSED |
| Exploratory MODEL economic result | NEGATIVE |
| Material trading or accounting defect | NONE_IDENTIFIED |
| Reporting interpretation issue | IDENTIFIED_AND_DOCUMENTED |
| Additional V001 backtest required | NO |
| Strategy | DRAFT · NOT_VALIDATED · FROZEN |
| Qualified historical C2 | NOT_EVIDENCE_QUALIFIED |
| Paper and live readiness | NOT_READY |

The Owner approved this closure in the V001 r5 Research Closure, Repository Publication and Controlled Research Feedback Preparation instruction. That approval permits local records and publication of the accepted branch and two existing freeze tags to the intended private TradeEVO repository. StrategyResearch publication, transfer to Claude, additional backtests, optimization and V002 design require separate authorization.

## Accepted findings

Run v001-r5-exploratory-001 covered April 1 through November 24, 2026. The fixed 238 dates included 165 normal scheduled sessions, 73 closed dates, 148 attempts and 17 missing-source unattempted sessions. Thirty-five entries were submitted, 33 filled and two were cancelled without a fill. There were 33 reconciled outcomes, including two settlements with unqualified non-fill charges. Gross MODEL P&L was −$276.97. Modeled filled-leg fees of $192.00 yielded −$468.97 after those fees. The 19 wins and 14 losses yielded 57.58% observed wins and a 0.7576 profit factor. Maximum realized closed-equity drawdown was $833.28. Complete net P&L is unavailable.

Stops contributed −$1,905.50 after fill fees across 13 outcomes. Target exits contributed +$1,262.52 across 17, the filled time exit −$29.55, and the two residual time settlements +$203.56. In all 13 stops a strictly adverse pivot crossing occurred in a fully exposed bar before the stop. Of 23 positions with a crossing nine won, and 15 recorded a recovery close while still exposed, including five eventual stops. Four runner diagnostic intervals overlapped entry. The median crossing-bar-end to nominal stop was 25 minutes using the diagnostic and 20 using only strictly exposed bars. The difference concerns diagnostic coverage. The analysis found no material trading or ledger defect.

| Original hypothesis | Accepted exploratory assessment |
| --- | --- |
| HYP-1 Alignment | Partial descriptive support. Observed SPX crossing precedes the MODEL stop. Actual options repricing remains unmeasured. |
| HYP-2 Proximity | Partial descriptive contrary evidence. Smaller ratios were observed among losses with larger adverse excursions. |
| HYP-3 Activity | Descriptive support in scope. Next-15-minute median range was 39.72 points on 19 primary blocks across three dates versus 10.90 on 385 structure-recognized passes. Windows overlap. |
| HYP-4 Decay | MODEL consistency only. The target timing comparison is inconclusive without a matched decay baseline. |
| HYP-5 Side overshoot | Descriptive contrary evidence on the observed grid component. Median 0.186 option points PCS (8) and 0.365 CCS (5). |
| HYP-6 Selectivity | Mixed. 115 of 148 attempts had no completed entry, and 113 had no submission. The one-way subclaim lacks an applicable classification. |
| HYP-7 λ | MODEL consistency only. Independent option evidence remains necessary. |

The 3,200 primary reasons record ordered decision results. BAR1 had 24 filled entries from 71 sessions and BAR2_FALLBACK nine from 77; sources and market cohorts differ. These are exploratory associations. The identity of the mechanism driving historical executable results remains unresolved.

## Accepted research lessons

1. Negative economic performance alone cannot identify an implementation defect.
2. Detecting market structure and understanding its subsequent evolution are separate research questions.
3. Pivot crossing is associated with adverse risk and can occur on profitable trades.
4. Recovery after crossing can precede subsequent stop risk.
5. Record MODEL stop overshoot, execution delay and trading costs separately.
6. Ordered rejection reasons do not measure independent filter effects.
7. Small, overlapping observation windows do not supply independent samples.
8. Differences between initialization cohorts cannot establish causal initialization effects.
9. MODEL-derived relationships cannot independently validate option-market behavior.
10. Diagnostic observation horizons require explicit definitions.

These findings and methods do not establish new trading rules. The priority questions are which crossings persist or recover, whether independent option repricing supports the alignment estimate, and whether the activity and opening-cohort associations recur on independent dates. F15 and F16 remain binding. The frozen OD-H05 VIX observation proxy and assumed +90-second availability leave vintage and actual clocks unknown and **potential look-ahead bias NOT_EXCLUDED**. MODEL valuation, synthetic strikes, simulated execution and limited costs cannot establish historical executable profitability or independent validation.

## Provenance and reproducibility

Design: 86e93134bd6f8049b7bee9fe99409039dc88ebb0. Governance: 0d12d392a9511aed92b5bece5e104badf6e129f9. Normative implementation: d02c1c409e7c75b14af2df212c215211178447ba. Frozen executable: 4ec67b5528ff7e7ed07e3cc51faa68dec5530f8d. Executed local-authorization runner: 24635d495f41bbc225e9e5689d4d0e6a91c70ea4.

| Evidence | SHA-256 |
| --- | --- |
| Executed release | efc47ae1f06ceaa1e6e8bd27622668a12b9a2ae0b37ef7ed6f348738564c1dc4 |
| Original artifact manifest | 4f1b6c836b690cbb7fb84787b14eb960023d5b973aa18d9d2262967f792c6351 |
| Original report.json | e93f8caf78d22d4827b5f27b1c82b55c810e8561dd82a673b179bcc4f3b6a9b4 |
| Execution and authorization receipt | 61f49d82c57195598ad4747c4f1a14a4ac3a1b9c80c52f12a7b890ef6c642003 |
| Internal scientific evaluation | 5289db8b793d285cff23fc4a6412bbcdace4a709f846d63fdbc3d0ca6fa588a9 |
| Internal diagnosis | be3c6ed83ec522b2f93d4531e8e0aacb5b72f0cab5326cedd093344b283c9701 |
| Controlled derived package | f2abab898e72ae4dc33769857dc40c2596e7d579eb3099ec14497376c15c8e75 |
| Controlled derived manifest | 5561d6b89f7e69e8dd3aa8c1e0296051bcd08d213ff2e7ad3acc3bf47ddcda5e |

See [post-backtest review reference](post-backtest-diagnosis-review-r5.md) and the two existing freeze tags. The Owner-controlled original and derived directories are respectively identified by v001-r5-exploratory-001 and v001-r5-exploratory-001-diagnosis-001. The controlled package contains the offline Python source, input checks, data definitions, reports, matrices, visuals and reproduction command. The independent offline repetition reproduced 17 derived products byte-for-byte on Windows with CPython 3.12.10. All 18 original manifest entries passed. No evaluation code was invoked, and detailed outputs remain outside Git.
