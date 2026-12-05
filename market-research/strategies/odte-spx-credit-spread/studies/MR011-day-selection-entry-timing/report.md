# MR011 findings — Trading day selection and entry timing

**E04's designated $1,708.20 known modeled gain over B came from skipping B-only dates.** On the 60 shared resolved dates E04 earned $142.56 less, although it lowered observed adverse SPX movement and modeled MAE. E04 beat nearly all count-matched random B subsets. Matching both period and exact entry bucket lacked support, and the 10:00 and first-B feature tests did not identify a dependable early-day separator. The evidence is insufficient to proceed to a causal early-day suitability experiment under the registered criteria. MR010's E04 verdict remains **Further exploratory research required**.

## Exact accounting and timing

Designated `d10w10`, original-clock Baseline, one trade. Dollars are modeled net P&L for one spread. Every scheduled date is included exactly once.

| Date group | Dates | B known P&L | E04 known P&L | Difference |
| --- | ---: | ---: | ---: | ---: |
| Both resolved | 60 | $5,127.53 | $4,984.97 | −$142.56 |
| B only, resolved | 54 | −$1,850.76 | $0 | +$1,850.76 |
| E04 only, resolved | 0 | $0 | $0 | $0 |
| Neither entered | 33 | $0 | $0 | $0 |
| Either unresolved | 1 | Unknown | $0 | Bound −$278.55 to +$721.45 |
| 148 scheduled, known subtotal | 148 | $3,276.77 | $4,984.97 | **+$1,708.20** |

The B-only component accounts for 108.3% of the known improvement because timing on shared dates offset 8.3%. The unresolved B date gives a full-schedule difference bound of **+$1,429.65 to +$2,429.65**. That is a position-bound accounting range. On 147 jointly resolved scheduled dates, the full mean difference was +$11.62/session with 95% block interval [−$16.74, +$41.29]. Day selection was +$12.59 [−$9.52, +$37.42], and the shared-date component spread over the same schedule was −$0.97 [−$18.91, +$19.22]. All three Holm-adjusted p-values exceeded .86. The day-selection estimate was negative in July–September although the total paired estimate was positive in each chronological period. The 54 skipped dates contained 30 B winners and 24 losers. B-only profit factor was 0.76, with $198 average win versus $324 average loss.

E04 and B entered at the same timestamp on **18** shared dates, with exact strike, credit, exit and payout equality. E04 entered later on **42** dates and earlier on **zero**. The median wait was 42.5 minutes. Later E04 beat B on 13 dates and trailed it on 29. The later-entry mean difference was **−$3.39** [−$68.09, +$68.90], below the practical timing threshold. Mean entry credit was 0.19 option points lower, mean time to liquidation was 42.3 minutes shorter, mean hold was 21.8 minutes shorter, and modeled MAE was $33.21 lower [−$68.46, −$1.02]. The actual short-strike distance difference averaged −0.20 SPX points, with an interval that included zero. This shared-date evidence describes different entries, market paths and payoff terms. It does not make the eventual E04 day label observable at the earlier B entry.

## Frequency and profit concentration

Each supported Monte Carlo reference used 20,000 draws without replacement, sorted chronologically. The percentiles are conditional diagnostics. They do not account for serial dependence and are separate from session-block inference.

| Designated reference | Baseline P&L result | Conservative P&L result |
| --- | --- | --- |
| R1 · count match | B median +$1,725. E04 was at the 99.30th percentile. | B median −$7,207. E04 was at the 99.99th percentile. |
| R2 · period and count match | B median +$1,688. E04 was at the 99.34th percentile. | B median −$7,185. E04 was at the 99.99th percentile. |
| R3 · period, clock bucket and count match | Unsupported. The 11:30–12:00 counts needed 6/11/6 B trades by period and had 5/4/5. | Unsupported with the same late-bucket deficits. |
| R4 · actual resolved E04 dates | B +$5,128 and E04 +$4,985. Paired mean −$2.38 [−$47.31, +$46.82]. | B −$5,416 and E04 −$3,082. Paired mean +$39.56 [−$5.58, +$90.18]. |

Randomly halving B's assessed trade count did not usually match E04's P&L or drawdown. Baseline E04's $677 drawdown was at the 0.15th percentile of R1 and 0.11th of R2, where lower corresponds to a smaller drawdown. R1/R2 were favorable descriptively across all spreads and both prices. Every period-by-time R3 configuration lacked support. On E04's actual dates B earned slightly more under Baseline across all three spreads. Against the full B schedule, E04 Baseline known improvement was +$1,243 at `d10w5`, +$1,708 at `d10w10`, and +$1,209 at `d20w10`. Their paired intervals all included zero. E04 was less negative under Conservative across the spreads, with designated assessed P&L −$3,082 versus −$13,803. Those modeled stress results preserve the original price/cost assumptions and offer no fill calibration.

E04's largest 1, 3, 5 and 10 winners contributed **5.3%, 15.6%, 25.3% and 48.6%** of its known net P&L. B's corresponding shares were 9.3%, 26.2%, 42.2% and 80.9%. Removing E04's largest one, three or five wins left +$4,723, +$4,207 and +$3,721. E04 remained positive after individually excluding any session or month; the lowest leave-one-month subtotal was +$3,114 without October. October itself contributed +$1,871, or 37.5% of E04 net P&L. The median E04 trade was +$190 and the largest loss was −$404 on September 25. The longest assessed-equity drawdown lasted 30 scheduled sessions versus B's 49. The case directory and equity table retain losses and outcome-conditioned exclusions.

## Episode development, early stages and time of day

The 148 schedules contained **322 B episodes** across **118 dates with any raw B signal**. E04 was observed on 60 dates. First E04 occurred at initial B on 18, after B within that first episode on 11, and in a later episode on **31**. Across all B episodes, 78 contained E04, 46 at the first observed mark and 32 after a wait with no unknown B gap before E04. On the other 88 days, at least one missing history prevents establishing complete absence. This includes all 30 days with no observed B signal. The episode data preserves counts and chronology instead of treating a future E04 mark as a feature. Of 77 paired-assessable `d10w10` Baseline episodes with eventual E04, favorable outcomes went from 53 at first B to 51 at first E04; the paired mean mark comparison was −$10.22. It does not support a generic improvement from waiting inside an episode.

None of the 16 preregistered early tests passed. At 10:00, the strongest standardized difference between B-only losers and winners was recent VIX change (0.50 pooled SD, 18/23 observed dates). Its interval crossed zero, and its Holm-adjusted p-value was 1.00. The first-B tests also failed, with the largest absolute standardized difference about 0.30 for VWAP slope. At exactly 10:00 the next captured 10:00:10 mark was not yet available. The Stage A book retains the observed partial OR, with no imputation of the sixth candle. Eventual-E04 dates had a narrower median Stage A observed range (23.73 bp) than the 88 dates with no E04 observed and incomplete histories (31.49 bp), but that compares retrospective groups. The descriptive Stage B ADD differences (+33 vs −40 median for eventual E04 and B-only groups) did not identify which skipped B trades would lose. Stage C necessarily selects dates with an observed trigger.

| Fixed entry window ET | B admissions / known P&L | E04 admissions / known P&L |
| --- | ---: | ---: |
| 10:00–10:15 | 16 / +$841 | 4 / +$819 |
| 10:15–10:30 | 23 / +$2,585 | 7 / +$1,123 |
| 10:30–10:45 | 16 / +$734 | 2 / −$673 |
| 10:45–11:00 | 19 / −$1,524 | 7 / +$810 |
| 11:00–11:30 | 27 / −$391 | 17 / +$29 |
| 11:30–12:00 | 14 / +$1,031 | 23 / +$2,877 |

The last bucket supplied 57.7% of E04's known P&L. On 19 of the 23 dates whose first observed E04 occurred there, it formed in a later B episode. Late admissions had 78.3% targets, 8.7% stops, 90-minute median hold and 2.64-point median credit. Core E04 had 75% targets, 20% stops, 112.5-minute median hold and 2.89-point credit. Median VIX differed little (16.11 vs 15.92). The largest late winner was +$245 on April 23, and the bucket also included losses of −$311 and −$297. The late result mixes episode maturity, different dates, later execution and payoff differences. Sparse exact-time references leave it unisolated and give no basis for changing the window.

## Opportunity quality, underlying risk and payoff

E04 retained **107 of 727** B raw signals and **60 of 118** signal dates. Fixed-spread favorable and profitable raw precision rose from 55.4%/66.1% to 65.7%/77.1%, while robust precision fell from 13.2% to 10.6%. Raw robust recall fell from 24.1% to 2.9%, stable-zone coverage fell from 37.5% to 8.0%, and actual robust entry recall fell from 3.5% to 1.9%. Once entered, E04's modeled win rate was 76.7% versus 66.7%. Its known P&L per scheduled day was $33.68 versus $22.14. A stricter filter can discard robust labels and remove adverse B dates, while its realized modeled win percentage rises. These are different selection and outcome denominators.

In raw 30-minute paths E04's observed adverse-upward p95 was 20.73 bp versus B's 24.00 bp, and strict short-strike crossing was 9.3% versus 13.5%. The matched raw contrast against B with known false E04 was −0.48 bp [−2.07, +0.98], with only 23 compared dates and 33/31 matched observations. On the 60 actual shared dates E04's 30-minute adverse excursion was **2.65 bp lower** [−4.22, −1.22], Holm p=.0013. Shared-date contrasts also favored E04 at 15, 60, 90, 120 minutes and the separate variable pre-15:00 horizon. The actual active samples still contain different entry times and horizons, and E04's unpaired actual p99 was higher (36.86 vs 34.64 bp). Lower average observed risk does not imply improved payout. Complete observed paths, all registered horizons, actual strike distances and fixed 10/20-point crossings are tabulated separately.

Baseline E04 cut the stop rate from 31.6% to 16.7% and raised targets from 54.4% to 68.3%. Its absolute average win fell ($195 vs $203), but its average loss fell more ($286 vs $320) and its modeled break-even win rate improved to about 59.4% from 61.2%. Median stop overshoot was higher ($38.60 vs $28.50), with only 10 E04 stops versus 36 B stops. E04's median modeled MAE was $67 versus $159 overall and $110 for B on E04's same dates. Its shared-day win rate matched B (76.7%) and shared-day payout was slightly worse. Stop behavior, fewer weaker dates and selected downside paths explain the descriptive payoff difference better than a general timing premium.

For afternoon exposure, B/E04 had 83/52 positions open at noon, 57/35 at 13:00, 37/22 at 14:00 and 16/9 resolved liquidations (plus one unresolved B cutoff). E04 incurred $879 of modeled after-13 losses versus B's $2,433 overall, yet B lost only $650 in the E04 shared-date cohort. On those dates comparable after-13 marks covered 30 B and 35 E04 positions. E04 had 12 after-13 short breaches versus B's 11 on shared dates. Archived modeled Gamma supported 16 of 35 E04 13:00 survivors and 30 of 30 B shared-date survivors. These conditional comparisons describe different surviving positions. The designated Baseline cap-two ledger contained two actual E04 second trades (+$382), insufficient for a second-trade conclusion. The E04 Conservative second trades totaled −$84.

## Cases, validation and disposition

Nine deterministic SVGs show same-entry, later better, later worse, B-only loss/win, E04 loss, late formation, and a paired early-environment case. On April 13 E04 entered later and reduced B's loss, and still lost $336 itself. April 6 supplies the earliest later-worse case. September 15 and October 21 had similar observable early contexts by the frozen distance, with E04 observed on the first and unobserved on the second. The figures identify raw marks, admitted entries and modeled exits. [Artifact guide](README.md)

Preregistration `51d3e1d603cf906ebae07e1270e5424e9b97a941`. The primary run `20261205T052540Z-5cb0892bcf` and reproduction `20261205T052615Z-9c25d84495` produced **37 byte-identical outputs**. A prior run `20261205T052424Z-5367cbcb6e` remains recorded as failed after a timing export field-name mismatch. The technical correction used the existing lowercase ledger fields and added a regression assertion without changing the specification. All **93 Track B tests** passed. Reconciled 3,552 archived B/E04 book-days, 216 performance rows and 12 second-trade rows. Independently checked all scheduled partitions, exact-stage chronology, draw counts, source hashes and SVGs. No new pricing, trades, or sealed-session reads occurred.

The exploratory evidence supports describing E04 as a hindsight date selector with lower selected-path risk rather than attributing its gain to within-day timing. The frozen early-day progression gate failed, so keep the MR010 verdict and holdout. A reasonable future question, with separate authorization, is whether the narrower opening context and later episode development recur on additional untouched observations with adequate late-morning support, while freezing the existing B/E04 definitions. An executable early-day filter is outside MR011.
