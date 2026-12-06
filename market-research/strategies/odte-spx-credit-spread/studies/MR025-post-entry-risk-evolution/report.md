# MR025 Post-entry Risk Evolution and Stop Mechanism Discovery

**Most modeled stops occurred without observed short-strike touch.** The proportion was 96.4%–99.7% across the four side/scenario populations. On exact same-geometry valuation marks, the lower Conservative entry-credit-linked threshold accounted for roughly two-thirds of the mean increase in modeled stop margin. Higher adjusted debits accounted for the rest. The prespecified half-buffer warning had insufficient positive support in every population.

## Source reconciliation and full support

| Population or identity | Put | Call | Total |
|---|---:|---:|---:|
| Selected exact PCV2 construction identities (P0) | 2,827 | 2,368 | 5,195 |
| Supported fixed paths through 60 minutes (P1) | 2,827 | 2,368 | 5,195 |
| Supported deadline price paths | 2,807 | 2,356 | 5,163 |
| Resolved Baseline lifecycles (P2) | 2,793 | 2,348 | 5,141 |
| Resolved Conservative lifecycles (P3) | 2,797 | 2,353 | 5,150 |
| Both scenarios resolved on identical geometry (P4) | 2,779 | 2,344 | 5,123 |
| Baseline stops (P5) | 812 | 754 | 1,566 |
| Conservative stops (P6) | 1,547 | 1,464 | 3,011 |
| Supported 30-minute post-stop paths, Baseline (P9) | 783 | 741 | |
| Supported 30-minute post-stop paths, Conservative (P9) | 1,536 | 1,461 | |
| Favorable marks / windows / stable robust windows | 1,617 / 433 / 86 | 1,184 / 515 / 48 | |

The authenticated universe contains 148 sessions, 3,552 scheduled morning decision marks, 7,104 construction attempts and 71 complete versus 77 incomplete opening histories. All original MR020 price horizons matched exactly on supported paths. The descriptive 45-minute path was supported for all 5,195 positions. Market-only counterchecks reproduced 248,063 completed causal buffer observations before the lifecycle archive opened. The completed study preserves all 10,390 scenario identities, all unresolved statuses and all original lifecycle payouts. No construction, historical admission, pricing, or policy was rerun or changed.

Archive lineage binds MR006-S01, MR015, MR016, MR017, MR018, MR019-S01, MR020, MR021, MR022, MR023 and MR024. The predecessor outputs, exact lifecycles, source data, causal indicators and selection records are described in [Verification](verification.md). Continued observed afternoon paths originate only at authorized morning entries.

## Stop geometry and accounting

| Population | Stops | G3 no observed touch | Strict OHLC penetration | G1 supported penetration by observation | G4 stop-bar ordering ambiguous | Gross overshoot share | Median minimum holding clearance |
|---|---:|---:|---:|---:|---:|---:|---:|
| Put Baseline | 812 | 799 (98.40%) | 13 | 7 | 6 | 22.92% | 11.15 pts |
| Put Conservative | 1,547 | 1,542 (99.68%) | 5 | 5 | 0 | 23.20% | 24.38 pts |
| Call Baseline | 754 | 727 (96.42%) | 27 | 8 | 19 | 22.06% | 14.80 pts |
| Call Conservative | 1,464 | 1,457 (99.52%) | 7 | 1 | 6 | 23.47% | 26.27 pts |

There were no standalone G2 touch-without-penetration or G5 geometry-unsupported observed stop records. G4 still contributes to strict OHLC penetrations. Its bar crossed the strike with insufficient evidence to order that crossing relative to the modeled stop. G1 separates earlier observed penetration from a strictly penetrating price at the stop observation close in the stop ledger. Median peak consumption through stop was **69.45% versus 31.70%** for Put and **60.09% versus 26.05%** for Call, Baseline versus Conservative. Conservative stops can occur with considerably more of the original strike buffer intact.

Policy D reconciled exactly within inherited numeric precision. Adjusted debit exceeded twice the actual adjusted credit at each stop. Gross overshoot equals 100 times that margin, with explicit fees accounted separately. Total and median gross overshoot were **$26,465.79 / $23.52** for Put Baseline, **$39,587.28 / $16.06** for Put Conservative, **$23,353.82 / $19.13** for Call Baseline, and **$38,004.44 / $15.90** for Call Conservative. The corresponding p95 overshoots were **$106.70, $82.03, $100.13 and $83.19**. Larger aggregate overshoot under stress reflects more stops while typical individual overshoot fell. The underlying path, prior supported mark, VIX changes, raw-to-adjusted debit and pre-stop modeled margin remain separately auditable. Discrete archived triggers establish an accounting observation, with no claim about executable continuous threshold fills.

## Risk evolution and competing exits

The denominator is the still-open, observed lifecycle inventory at the beginning of each elapsed interval. Target and deadline exits compete with stops. Unresolved outcomes lacking supported adjusted marks were censored at entry for these exit estimates and retained in market-path cohorts.

| Elapsed interval | Put Baseline | Put Conservative | Call Baseline | Call Conservative |
|---|---:|---:|---:|---:|
| Through 15 min | 90/2,793 (3.22%) | 763/2,797 (27.28%) | 90/2,348 (3.83%) | 825/2,353 (35.06%) |
| After 15 through 30 | 134/2,697 (4.97%) | 291/2,034 (14.31%) | 154/2,207 (6.98%) | 285/1,512 (18.85%) |
| After 30 through 60 | 229/2,502 (9.15%) | 239/1,728 (13.83%) | 252/1,922 (13.11%) | 211/1,182 (17.85%) |
| After 60 through 90 | 146/1,914 (7.63%) | 117/1,392 (8.41%) | 104/1,327 (7.84%) | 91/814 (11.18%) |
| After 90 through 120 | 87/1,346 (6.46%) | 57/1,055 (5.40%) | 72/889 (8.10%) | 27/540 (5.00%) |
| Beyond 120 through exit | 126/958 (13.15%) | 80/735 (10.88%) | 82/582 (14.09%) | 25/352 (7.10%) |

Within the finite reporting intervals Baseline had its highest stop incidence at **30–60 minutes** for both sides. The longer beyond-120-minute interval accumulated the highest conditional Baseline fraction among selected survivors. Conservative peaked in the first 15 minutes. Exact elapsed-event cumulative stop incidence with target and deadline competing was **29.07% / 55.31% Put** and **32.11% / 62.22% Call**, Baseline / Conservative. The absolute-clock inventory additionally distinguishes positions carried into each interval from positions first entering during it.

Limited initial risk did not imply limited later risk. Among positions with ≤5 points of adverse excursion and open at 15 minutes, later stops occurred in **241/1,448 Put Baseline**, **478/1,448 Put Conservative**, **198/1,089 Call Baseline** and **419/1,104 Call Conservative**. The 60-minute mean adverse excursions of later-stopped versus target/deadline positions were **16.07 versus 5.40 points** for Put Baseline and **17.53 versus 5.32** for Call Baseline. Under Conservative the corresponding means were **13.51 versus 4.06 Put** and **14.29 versus 3.13 Call**. These groups are retrospective and preserve an open-at-15 denominator. The fixed paths may extend past the archived exit. Actual holding excursions, modeled MAE/MFE and price and model peak clocks remain separately available.

## Dynamic buffers and post-stop recovery

| Fully observed 60-minute fixed path after entry | Put | Call |
|---|---:|---:|
| Reached at least 50% peak consumption | 673 | 564 |
| Subsequently closed below half consumption by 60 minutes | 531 (78.90%) | 381 (67.55%) |
| Re-expanded to half consumption after restoration | 390/531 (73.45%) | 283/381 (74.28%) |

By the supported deadline, restoration occurred in **1,132/1,266 Put** and **956/1,112 Call** half-buffer cases. These are observed fixed paths, which can continue after the modeled exit. State transitions distinguish favorable close moves, net consumption, earlier OHLC peak consumption and within-path re-expansion. The archived stop populations differ sharply in their clearance and buffer use. This separates geometric risk descriptively, with insufficient support for deploying a fixed close-based half-buffer warning. The continuous speed and volatility-adjusted clearance diagnostics include comparisons within the fixed buffer bands. Within the 0–<25% current-buffer band, median 15-minute consumption increases among next-window stops versus nonstops were 0.165 versus 0.091 for Put Baseline and 0.169 versus 0.103 for Call Baseline. The corresponding median volatility-adjusted remaining ratios were 1.58 versus 2.23 and 1.70 versus 2.08. Call’s 25–<50% band had nearly identical ratio medians of 1.11, and its speed difference was only 0.011. Directionally consistent raw medians in one band did not establish incremental predictive separation.

| Supported 30-minute observations following stop | Put Baseline | Put Conservative | Call Baseline | Call Conservative |
|---|---:|---:|---:|---:|
| Supported path | 783 | 1,536 | 741 | 1,461 |
| Additional adverse excursion strictly >10 pts | 43.55% | 39.39% | 33.87% | 35.73% |
| Additional adverse excursion strictly >20 pts | 15.58% | 15.17% | 10.66% | 10.54% |
| Half-recovery in closes, given positive adverse stop-anchor excursion | 21.07% | 46.54% | 15.65% | 42.98% |
| Half-recovery using OHLC, given positive adverse stop-anchor excursion | 31.80% | 60.89% | 19.70% | 55.72% |
| Recovered to entry in closes | 3.19% | 23.89% | 3.64% | 24.91% |
| Recovered to entry on OHLC | 4.73% | 30.99% | 5.13% | 32.65% |

Recovery and extended adversity can occur within the same supported window. The post-stop tape anchors on the stop observation close, excludes that bar’s earlier extremes, and retains unsupported horizons. Positive recovery denominators, OTM return after observed penetration, continued extension beyond the through-stop extreme and no-touch through deadline have separate fields and support. Scenario exits occur at different clocks and therefore their post-stop anchors differ.

## Same-geometry pricing sensitivity

| Exact paired measure | Put | Call |
|---|---:|---:|
| Jointly resolved position identities | 2,779 | 2,344 |
| Common valuation marks / position identities | 29,677 / 2,633 | 18,429 / 2,257 |
| Mean same-mark Conservative − Baseline stop margin | +0.7208 pts | +0.7380 pts |
| Same-mark modeled debit component | +0.2223 pts | +0.2394 pts |
| Same-mark credit-linked stop-threshold component | +0.4985 pts | +0.4986 pts |
| Threshold share of mean margin change | 69.2% | 67.6% |
| Baseline target → Conservative stop | 613 | 633 |
| Baseline deadline → Conservative stop | 104 | 68 |
| Both stop, earlier under Conservative | 765 | 709 |
| Equal-date jointly resolved net payoff change | −$48.75 | −$55.57 |
| Credit / exit debit / explicit fee contributions | −$24.93 / −$21.82 / −$2.00 | −$24.94 / −$28.64 / −$2.00 |

The same-mark calculation never compares different timestamps and stops at each scenario’s authentic exit. The principal estimator first averages within position and then weights dates equally. Unavailable adjusted valuation histories remain missing. Original settings apply **1.0/1.0** entry/exit factors, **0.025 points** slippage per spread execution and **$2** explicit round-trip fees under Baseline. Conservative uses **0.8/1.2**, **0.05 points** and **$4**. Raw versus adjusted exit accounting is only evaluated where both archived raw marks exist. The reported threshold share is an arithmetic share of margin change, with no estimate of what changing one component alone would have done to exits.

Baseline target → Conservative stop was the largest source of deterioration. On a pooled jointly resolved denominator it contributed **−$41.85 per Put** and **−$50.76 per Call**. Positions stopped in both scenarios contributed positively on net to the relative deterioration table, about **+$7.57 Put** and **+$6.55 Call** per jointly resolved position, reflecting the economics of those actual earlier exits under stress. This finding cautions against equating reduced stop frequency or duration with improved expectancy.

## Archived economic payoff structure

| Population | Win rate | Avg win / avg loss magnitude | Break-even win rate among nonflat trades | Profit factor | Pooled expectancy | Equal-date expectancy |
|---|---:|---:|---:|---:|---:|---:|
| Put Baseline | 70.25% | $77.96 / $142.05 | 64.57% | 1.296 | +$12.50 | +$12.29 |
| Put Conservative | 44.30% | $57.90 / $113.75 | 66.27% | 0.405 | −$37.71 | −$37.92 |
| Call Baseline | 66.70% | $79.67 / $139.17 | 63.59% | 1.147 | +$6.79 | +$4.08 |
| Call Conservative | 37.36% | $59.37 / $114.19 | 65.79% | 0.310 | −$49.35 | −$51.84 |

Nominal 95% date-block intervals for equal-date expectancy were [−$0.24, +$24.50] for Put Baseline, [−$47.51, −$28.15] for Put Conservative, [−$8.76, +$15.93] for Call Baseline, and [−$61.03, −$43.30] for Call Conservative. The win/loss decomposition matched archived resolved mean payoff, with breakeven outcomes accounted separately. Stress reduced win probabilities and average gains and increased the frequency of realized stops with large losses relative to average wins. Full-population positive Baseline means are overlapping alternative-candidate statistics. MR024 E01 has an actual frozen chronological ledger and its own negative expectancy. A directional excursion comparison cannot remove modeled credit, debit, time exposed, loss asymmetry or five-minute overshoot effects.

## Prespecified 15-minute warning

| At 15 minutes, next 15-minute stop | Put Baseline | Put Conservative | Call Baseline | Call Conservative |
|---|---:|---:|---:|---:|
| Open and observed (P8) | 2,697 | 2,034 | 2,207 | 1,512 |
| Open in both scenarios | 2,019 | 2,019 | 1,474 | 1,474 |
| Warning-positive / known nonnegative warning-negative | 6 / 1,214 | 0 / 618 | 1 / 1,151 | 0 / 501 |
| Positive supporting dates | 6 | 0 | 1 | 0 |
| True positive / false positive | 4 / 2 | 0 / 0 | 1 / 0 | 0 / 0 |
| True negative / false negative | 1,092 / 122 | 404 / 214 | 1,015 / 136 | 306 / 195 |
| Precision | 66.7% | Unsupported | 100% | Unsupported |
| Recall | 3.17% | 0% | 0.73% | 0% |
| Compatible matched pairs | 4 | 0 | 0 | 0 |

The negative net-consumption band was retained separately, and a second descriptive confusion matrix includes it. Positive warning coverage was only **0.22% Put Baseline** and **0.05% Call Baseline**, with median observed warning lead of five minutes for detected stops in each. The half-buffer condition produced no supported Conservative warning positives at the landmark. These counts failed the 30-positive and 20-positive-date gates in all four comparisons. The nominal **+60.98 pp** same-date Put Baseline actual-stop gap is based on six dates. The associated price-only strict >10-point gap was **+21.30 pp**, with a wide **[−32.14, +72.54] pp** interval. The single-date Call estimate cannot establish chronological consistency. Mechanical model headroom is a separate benchmark with availability limited to archived contemporaneous adjusted marks. No threshold, causal score or exit policy is advanced.

## Frozen chronological book and opportunity correspondence

| Frozen Baseline cohort | Resolved | Stops without observed touch / all stops | Resolved expectancy |
|---|---:|---:|---:|
| MR017 E01 historical d10w10 | 121 | Historical geometry reported separately | −$8.85 |
| MR019-S01 exact PCV2 replay of MR017 E01 | 107 | 32 / 33 | +$8.26 |
| MR021 Put Location E01 | 87 | 25 / 26 | +$11.38 |
| MR021 Call Location E02 | 108 | 36 / 37 | +$5.52 |
| MR024 Call Displacement E01 | 122 | 46 / 47 | −$4.51 |

The original MR017 historical book had 43 Baseline stops and 72 Conservative stops. Archive-wide and exact PCV2 frozen cohorts commonly stop before a supported strike touch. MR024 E01 had **89 Conservative stops, all without observed touch, and −$68.17 expectancy**. Its early adverse differences reproduced at **−0.68 points vs A** and **−1.59 vs B**. Baseline same-date different entries contributed **+$2,276.88 vs A** and **+$1,498.05 vs B** and had respectively **25 vs 36** and **22 vs 28** modeled stops. The same component under Conservative was **+$839.36 vs A** and **−$268.18 vs B**. On those shared different-entry dates, median E01 hold was **7.5 minutes shorter than A**, **5 minutes longer than B** in Baseline. The exact records preserve later fixed risk, initial geometry, stop overshoot and both exit clocks. Reference-only date contributions and original daily-cap diagnoses retain their own meanings. MR021 had 59 of 60 later favorable links blocked by the cap alone, and MR024 37 of 40.

Opportunity labels condition on historical outcomes. Among Baseline Put positions, mean adverse movement at 15/60 minutes was **4.52/6.87 points** in favorable positions and **10.85/23.89** in nonfavorable positions. The respective Call values were **4.03/5.57** and **9.77/21.01**. Stable robust members had lower observed averages, with heterogeneous paths retained. These hindsight group differences do not establish an entry or holding feature.

## Chronological stability, scope and decision

Equal-date Baseline expectation by April–June, July–September and October–November was **+$22.91 / +$8.10 / +$2.43 Put** and **−$7.42 / +$8.68 / +$14.63 Call**. Conservative was negative in every period for both sides. Monthly, leave-one-month-out, core versus extension, six entry segments, absolute clock, opening completeness, VIX and PCV1 versus PCV2 newly feasible support are published separately. All inherited verdicts remain unchanged, including MR017, MR021, MR022, MR023 and MR024. No independent validation or live evidence is represented.

Five-minute OHLC cannot order an intrabar crossing relative to a modeled trigger. Adjusted model marks are not observed executable option quotes and can end at the archived exit. Baseline and Conservative are research scenarios. The approximate 20% valuation tolerance is uncalibrated. The reused TradingView per-symbol receipt timing is unverified, SPY volume is a proxy and reported market Gamma is not a position-specific option Greek. No absent price path or valuation was fabricated. The atlas index links every authorized session and all supported cases. The clean half-buffer-then-target case was absent at the registered 15-minute landmark.

**One follow-up research question.** In a separately authorized, component-isolated sensitivity study, how often does lower adjusted entry credit advance the existing Policy D modeled stop compared with higher adjusted exit debit on the same selected geometry? MR025 preserves a supported accounting relationship and strong model sensitivity, with insufficient causal warning support. No subsequent pricing, exit-policy or strategy experiment was executed.

[Evidence register](evidence-register.md) · [Verification, artifacts and reproduction](verification.md)
