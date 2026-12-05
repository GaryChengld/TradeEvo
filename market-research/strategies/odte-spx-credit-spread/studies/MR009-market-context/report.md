# MR009 findings — Market context and post-Opening Range opportunities

**Market internals added some descriptive information after controlling for recent SPX behavior, with different effects for Put and Call spreads.** VIX contraction was associated with lower 30-minute adverse underlying excursion for Calls. It did not clearly improve favorable Policy D Call outcomes. ADD moving with a falling SPX was associated with fewer favorable modeled Call outcomes than ADD divergence during a similar SPX decline. The other headline contrasts, the combined context and the Gamma level comparisons did not establish a dependable entry condition.

## Data and outcome coverage

The inputs were fingerprinted generated artifacts from MR001, the MR002 timestamp audit and MR006-S01. MR009 evaluated 148 opened dates, April 1–November 24, 2026, with 3,552 scheduled timestamps in the 10:00–12:00 ET window and 1,776 in the 10:00–11:00 core. All 3,552 had completed SPX entry candles and contiguous forward paths at 5, 10, 15, 30 and 60 minutes. The observed market analysis includes every timestamp, regardless of option assessment. Opening Ranges were complete on 71 dates and incomplete on 77.

| Input | Recorded level observed, 10:00–12:00 | Complete 15-minute history | Level observed, 10:00–11:00 |
| --- | ---: | ---: | ---: |
| ADD | 3,293/3,552 on 144 dates | 2,953/3,552 | 1,632/1,776 |
| TICK | 3,308/3,552 on 144 dates | 2,965/3,552 | 1,653/1,776 |
| VIX, using existing validity filter | 3,280/3,552 on 144 dates | 2,900/3,552 | 1,632/1,776 |
| Reported Gamma sign class | 3,216/3,552 on 134 dates | Single reported context | 1,608/1,776 |
| Gamma Flip distance | 3,240/3,552 on 135 dates | Single reported level | 1,620/1,776 |
| Each Gamma wall distance | 3,264/3,552 on 136 dates | Single reported level | 1,632/1,776 |

Each side had three fixed spread configurations and 10,656 scheduled Policy D cells. Baseline favorable rates were 51.0% for Puts and 48.8% for Calls on their respective assessed denominators. Conservative is a joint adverse-price-and-cost stress. The corresponding raw favorable rates were 12.6% and 11.0%, with different assessment denominators. Formal side-by-side pricing comparisons use the same paired-assessed cells.

| Archived Policy D outcome | Put | Call |
| --- | ---: | ---: |
| Baseline assessable | 9,673 | 9,682 |
| Baseline favorable | 4,937 | 4,723 |
| Baseline losing | 3,689 | 3,599 |
| Baseline stop | 3,341 | 3,156 |
| Conservative assessable | 9,698 | 9,722 |
| Conservative favorable | 1,225 | 1,065 |
| Both prices assessable | 9,607 | 9,643 |
| Stable robust | 847 | 612 |
| Isolated robust | 378 | 453 |
| Baseline favorable, conservative unassessable | 66 | 39 |
| Baseline unassessable | 983 | 974 |

Losing and stop populations can overlap. The stable/isolated distinction is inherited from the primary-window robust zones. The full feature distribution table includes losing, stop, favorable, stable, isolated, baseline-only and unassessable populations by spread and deduplicated directional timestamp. A timestamp can appear in several outcome populations when its spreads differ.

## Headline contrasts

Effects are exposed minus reference. For SPX, positive adverse excursion means more movement against the spread's favorable direction. For option outcomes, positive means a higher Baseline favorable rate in percentage points. The contrasts match on session, 15-minute time bin, trailing SPX return sign and 15-minute range band, with spread held fixed for option cells. Gamma uses period-stratified between-session references. Intervals are 95% circular five-session block intervals. The p-values use the block-based standard error and Holm correction across the 16 frozen tests.

| Context | Observed 30-minute adverse excursion, Put / Call (bp) | Policy D Baseline favorable rate, Put / Call (pp) |
| --- | --- | --- |
| ADD agreement vs divergence, within trade-aligned SPX moves | +1.81 [0.63, 3.16] / +1.92 [0.68, 3.31] | −2.15 [−6.60, 2.72] / **−8.57 [−13.85, −3.97], adjusted p=.012** |
| TICK persistent alignment vs opposition | +4.20 [1.01, 7.53] / +2.36 [−0.07, 4.97] | −11.11 [−25.93, 0.00] / +3.17 [0.00, 9.52] |
| VIX contraction vs expansion | +3.02 [0.79, 6.61] / **−1.26 [−2.08, −0.47], adjusted p=.027** | −3.23 [−5.87, −0.83] / +3.01 [−0.93, 7.03] |
| SPX within 10 bp of Gamma Flip vs farther | +1.41 [−1.89, 4.46] / +0.18 [−1.81, 4.61] | −17.61 [−29.84, 2.15] / −5.35 [−23.75, 6.03] |

The other 14 primary comparisons had adjusted p-values above .05. The intervals shown are per contrast. Counts and chronological breakdowns are in `headline-family.csv`. Sparse adjusted support and differences under tighter price controls matter even when an individual interval excludes zero.

## What the context adds

**VIX and underlying risk.** The Call risk contrast used 349 contraction and 341 expansion timestamps in supported strata over 130 dates. Call adverse excursion was lower in all three periods (−0.37, −1.87 and −1.49 bp), and the tighter OR/VWAP control gave −1.32 bp [−2.22, −0.48]. In the 10:00–11:00 core, the effect weakened to −0.94 bp [−1.94, 0.13]. The broader primary sample had higher Call-direction signed returns at 15, 30 and 60 minutes. Puts had the opposite exposure to the same SPX paths, including higher 30-minute downside excursion, larger in Oct–Nov than earlier. These directional views share underlying prices. The raw rise in Call favorable labels shrank to an uncertain +3.01 pp after the price adjustment. The adjusted modeled P&L differences were also uncertain, −$2.84 Baseline and +$5.85 Conservative on paired support. The inverse SPX/VIX condition within an already-aligned SPX move did not reproduce the contraction result for Calls. Its 30-minute adverse-excursion contrast was +1.78 bp [0.63, 2.84] in a different subset. High VIX (≥25 vs 15–<25) had only 58 exposed timestamps and failed the minimum date support gate. Treat the contraction result as a descriptive risk association.

**ADD, agreement and opportunity quality.** For Calls, the −8.57 pp Baseline result used 405 and 381 compared cells over 71 dates, all three chronological period effects were negative, and it stayed negative under time-only (−9.63 pp) and tighter OR/VWAP (−5.16 pp) references. Shared-support Baseline differences were −7.28, −6.57 and −11.85 pp across `d10w5`, `d10w10` and `d20w10`. Conservative favorable separation narrowed to −4.58 pp [−10.23, 0.62], but modeled mean P&L separation was negative under both cases on the same support (−$13.02 Baseline and −$22.30 Conservative per spread). The Baseline losing rate was +3.38 pp [0.72, 6.41], while the stop contrast was imprecise. Stable robust moved −3.68 pp [−7.43, 0.00], and isolated robust was unclear. For Puts the Baseline favorable estimate was uncertain. The observed SPX contrast showed a larger adverse move in both aligned-breadth groups, with the Put effect weaker in the core. The five-minute and 15-minute ADD changes also showed larger adverse excursion in both directions in the predeclared exploratory contrasts. ADD persistence mostly carried session context, leaving only five dates with comparable same-session strata. These comparisons do not establish that a divergence rule improves trading performance.

**TICK pressure.** Trade-aligned TICK level had higher observed 30-minute adverse excursion in both directions in exploratory comparisons. The persistent alignment contrast used just 25 exposed and 25 reference timestamps across 24 dates after price conditioning. The Put effect attenuated from +4.20 to +2.69 bp with tighter controls, whose interval included zero. Core Put persistence used 12 compared dates, and the Call Baseline favorable effect was zero after the tighter adjustment. There is limited evidence for incremental separation beyond coarse price/time controls. The tape and population tables preserve dated level/change, pressure persistence, and observed 15-minute minima and maxima. These are extrema of sparse observations.

**Reported Gamma context.** At 30 minutes, SPX strictly crossed the flip in 88/126 entries that began within 10 bp above it and 100/121 that began within 10 bp below. The corresponding near-wall strata held 138 Call Wall and 82 Put Wall timestamps. Median signed distances at all available primary timestamps were +45.74 bp to the flip, −97.72 bp to the Call Wall and +125.10 bp to the Put Wall. The adjusted estimates comparing near versus farther for both walls were uncertain, and the flip's Call risk estimate changed sign across periods. A wholly positive reported Gamma range had lower Call adverse excursion than a wholly negative range (−4.57 bp [−6.94, −1.44]) in an exploratory between-session comparison, with no clear Baseline favorable separation. Volatility, session regime, distance and marker timing can confound these contrasts. A near-level crossing rate also depends on geometric proximity. The archive supports descriptions of reported levels and sign, with no intraday Gamma path, verified publication clock or normalization.

**Combined price, breadth, TICK, and VIX.** On complete-OR observations that already met the price/VWAP criteria, the combined exposed group held 122 Put and 117 Call timestamps, versus 278 and 281 references. The adjusted Baseline differences were +1.98 pp [−0.98, 8.33] for Puts (28 dates) and −1.04 pp [−12.50, 15.74] for Calls (16 dates). Observed adverse excursion and stable robust rates were inconclusive. Call Conservative favorable difference was −15.10 pp [−31.67, 2.56], with most adverse separation in a thin late subgroup. Adding Gamma Flip proximity left insufficient overlap to support an estimate. This joint comparison leaves the large partial-OR cohort outside its eligible definition.

## Pricing and chronological context

The archived original-clock Policy D ledgers cover 132 distinct fixed experiment/spread/pricing/cap books and 18,446 entered position records. Counts repeat positions across variants. These are existing chronologically admitted positions and MR009 made no new admissions. The designated E01 Call Consolidation `d10w10` book retained +$3,277 Baseline and −$13,803 Conservative assessed modeled P&L with the primary one-trade cap (115 admissions per scenario, one and two unresolved exits). At the secondary two-trade cap the figures were +$3,322 and −$16,928 (129 and 154 admissions). Actual second positions contributed +$45 across 14 Baseline positions and −$3,126 across 39 Conservative positions. Unresolved exits remain excluded from those subtotals. The books establish pricing sensitivity of these estimates. MR005's historical verdicts remain in force.

The accepted approximately 20% valuation error is a research assumption. The combined stress alters both entry and exit estimates with additional costs and cannot be calibrated as typical random pricing error. Stress loss alone does not reject an exploratory association. P&L estimates do not establish executable option profitability.

## Limitations and verification

- The study uses the recorded TradingView label as available at the archived decision mark under the user-approved assumption. Per-symbol receipt, revision timing and historical collector deployment remain unresolved. The primary analysis uses directly archived indicators with exact-grid continuity, no filling, and completed candles. An alternative assumed-delay run was unnecessary for this scope. The earlier timing audit and pricing cases remain available. [MR008 indicator audit](../MR008-context-data-readiness/indicator-audit.md)
- Results reflect within-date common support or cross-session contrasts described above. Coarse SPX strata do not equate all market conditions. The dates were previously opened, block intervals are exploratory, and the chronological subperiods are stability checks. Overlapping path horizons and spread cells share market observations. Effects should be treated as descriptive context for manual research.
- The frozen comparison choices were committed at `8302701f94ac3e27202decd6e47efd9dfff8c26c`; the analysis reused identical spread, exit and quality definitions. A pre-run test caught minute-only parsing for seconds-bearing modeled marks. The implementation switched to the existing seconds-aware parser before processing the archive. All 80 Track B tests then passed, including seven MR009-specific causality, provenance, missingness, label and determinism tests.
- Primary run `20261205T042325Z-6a53a44026` and reproducibility run `20261205T042943Z-5756c695ce` are under `C:\Workspaces\sharedData\ODTE-SPX\market-research\MR009-market-context\runs`. All twelve output files matched byte-for-byte across runs. The 3,552 x 6 candidate join, table denominators and staged source hashes reconciled. See the [reproduction and artifact guide](README.md). The original run manifest SHA-256 is `d467ee238c2bd4b6948abb53ebd20c166af617a744bc321f2ce1ae3e391df7cd`. The holdout remains sealed, and future execution or validation requires separate authorization.
