# MR005 results

Preregistered in `8961a61f69b061cfa1ea7580cc11a974669eaa14` before any MR005 run. The full output is `20261204T225937Z-4c5f8463c2`. The approved generated archive covers 148 opened dates from April 1 through November 24, 2026. The primary opportunity universe contains 42,624 candidate-policy cells. The same historical archive was used in discovery. [Specification](specification.md) · [Run artifacts and reproduction](README.md)

| Experiment | Preregistered result | Main evidence |
| --- | --- | --- |
| E01 Call Consolidation | **Further exploratory research required** | Conditioned identification improved. Designated book P&L was negative under both model clocks and both pricing assumptions. The baseline paired performance interval crossed zero. |
| E02 Put Consolidation | **Further exploratory research required** | Similar raw frequency and poorer identification than E01. Time/configuration lift and direction-symmetry differences were uncertain. |
| E03 Put Continuation | **Advance to independent validation** | Passed only as a low-prevalence comparison. Its conditioned robust rate was lower under both VIX clocks. The designated trading book lost modeled money. |
| E04 Call Consolidation Delays | **Further exploratory research required** | Both unconditional delays passed the aggregate recall retention gate. Baseline gains in persistence variants disappeared under conservative pricing, and E01 did not clear its advance gate. |

## Eligibility, references and interpretation

Both consolidation experiments require absolute 30-minute return at most 10 bp, absolute five-minute return below 5 bp and a trailing 15-minute range at most 15 bp. Continuation requires an absolute 25-minute prior trend of at least 10 bp and a final five-minute move of at least 5 bp in the same direction. The completed-bar feature calculations and missing-history treatment reproduce MR004. VIX is a required input to the fixed pricer when available at the allowed valuation clock. VWAP, Opening Range position, VIX, ADD, TICK and Gamma are outside the pattern signal.

Raw signals are every observed pattern timestamp. The operational order attempt occurs on the first known true observation after a known false or the daily reset. Unknown history does not re-arm. Daily books run each spread/policy pair separately with one or two entries, independent under each pricing scenario. The deterministic time reference attempts entry on every scheduled five-minute mark subject to the same timing, quote, cap and position constraints. The conditioned reference requires known pattern state and compares paired-assessable non-pattern cells in the same date, time segment, side, spread and exit policy. Causal selection uses only entry-time data, with archived exit events accessible on their event timestamps. Missing and unassessable exits block further entry for that day.

SPX candles are historical observations. Modeled prices and exits reflect the inherited calculator, transaction costs and slippage. Robust and stable labels describe retrospective opportunities and enter the evaluation only. True VIX receipt timing and executable option quotes remain unresolved. The primary unit for uncertainty is the trading day. All intervals use circular five-session blocks, and the registered primary and secondary families have separate Holm adjustments.

## Opportunity identification

Original clock, primary 10:00–12:00 ET. Robust precision and recall are measured on paired-assessable candidate cells. A false negative is an assessable robust cell with no matching signal. Focal zone coverage requires an exact member. Dates with no signals remain in the universe.

| Experiment | Raw eligible execution timestamps / dates | Paired signal cells | Robust precision | Robust recall | Stable zone coverage | Conditioned lift, percentage points |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| E01 | 727 / 118 | 4,092 | 10.9% | 22.5% | 34 / 92 | +5.95 [2.64, 9.70] |
| E02 | 727 / 118 | 4,092 | 9.1% | 17.3% | 36 / 125 | +3.05 [−0.57, 6.80] |
| E03 | 411 / 125 | 2,217 | 9.2% | 9.5% | 24 / 125 | −8.04 [−12.23, −4.31] |
| E04 +5 min | 674 / 118 | 3,738 | 10.1% | 19.1% | 31 / 92 | +1.27 [−2.06, 4.82] |
| E04 +10 min | 632 / 117 | 3,513 | 11.1% | 19.6% | 33 / 92 | +2.13 [−1.51, 5.98] |
| E04 persistent +5 min | 405 / 87 | 2,274 | 10.5% | 12.0% | 18 / 92 | +4.26 [−0.14, 9.16] |
| E04 persistent +10 min | 246 / 64 | 1,398 | 10.7% | 7.5% | 12 / 92 | +0.32 [−5.90, 6.64] |

For E01, the broad paired reference was 1,987 robust calls across 19,439 cells (10.2%). The unconditional lift was 0.70 percentage points. The conditioned result reflects comparable intraday strata, with support from 114 dates and Holm-adjusted p = 0.0024. At the 15-minute VIX clock, the conditioned lift was +4.47 points and raw recall was 21.3%. The original-clock cell confusion matrix had 447 hits, 3,645 false positives, 1,540 false negatives and 13,807 true negatives. False positive and false negative rates were 20.9% and 77.5%. Stable precision was 7.1%. Deduplicating across spread/policy pairs produced 102 hits in 684 paired-assessable signal timestamps, for 14.9% precision and 23.2% recall. All raw hits came from 51 distinct dates.

In the 10:00–11:00 core, E01 reached 170 of 937 robust cells, at 12.6% precision and 18.1% recall within that window. It hit 24 dates. Actual original-clock baseline entries in the designated one-trade book had 13.0% exact-configuration precision, 4.2% exact-configuration recall and 10.2% of corresponding stable zones. The matching time-only book had 11.8% precision, 4.8% recall and 6.8% zone coverage. Re-arming, position duration, availability and daily limits reduce eligible raw alerts into actual trades. A detected robust timestamp does not transfer that qualification to its other configurations.

E02's conditioned lift differed from E01 by −2.90 points on common dates, with interval −7.33 to +1.92 and Holm-adjusted p = 0.885. This sample leaves direction symmetry unresolved. E03's negative conditioned lift held across all three chronological periods and at the 15-minute VIX clock (−8.18 points, interval −11.59 to −4.96). Its original-clock Holm-adjusted p was 0.00042. Rising prior trends aligned with puts and accounted for 109 robust cells among 1,144 paired cells (9.5%). Falling prior trends accounted for 95 of 1,073 (8.9%). Both groups are part of E03. These are low-prevalence comparisons for possible independent replication, with no implication to take the opposite side.

## Chronological model results

The designated book is `d10w10` with `half-credit-60m`. Dollars are for one spread. Assessed subtotals omit unresolved trades and their possible terminal range is available in the ledgers. Days without entries contribute zero to daily paired comparisons. Across all variants there are 528 separate books, with a primary and core-entry summary for each. Trades are repeated across books and are never combined into one portfolio.

| Original-clock designated one-trade book | Entries | Assessed P&L | Profit factor | Mean win ÷ mean loss | Max drawdown |
| --- | ---: | ---: | ---: | ---: | ---: |
| E01 baseline | 115 | −$1,651 | 0.80 | 0.66 | $2,868 |
| E01 conservative | 115 | −$15,195 | 0.15 | 0.38 | $15,195 |
| Call time-only baseline | 144 | −$4,440 | 0.69 | 0.56 | $4,679 |
| Call time-only conservative | 144 | −$23,376 | 0.12 | 0.40 | $23,444 |
| E02 baseline | 115 | −$1,402 | 0.82 | 0.55 | $2,486 |
| E02 conservative | 115 | −$12,749 | 0.13 | 0.32 | $12,749 |
| E03 baseline | 119 | −$1,592 | 0.82 | 0.61 | $2,851 |
| E03 conservative | 119 | −$14,642 | 0.14 | 0.35 | $14,642 |
| Put time-only baseline | 144 | −$2,857 | 0.76 | 0.59 | $4,130 |
| Put time-only conservative | 144 | −$20,043 | 0.14 | 0.33 | $20,205 |

E01 baseline recorded 63 wins and 52 losses, for a 54.8% win rate. Average win was $104 and average loss $157. Expected modeled net P&L was −$14.36 per trade. The median daily P&L was $0 with 33 zero-entry dates. Marked MAE had a $70 median and the 95th percentile of losing-trade magnitude was $347. Median hold was 60 minutes. The stop and profit-target frequencies were 7.0% and 22.6%, and the worst loss streak was seven. These books did not use future profit or retrospective labels to select entries. The original-clock E03 conservative subtotal excludes one unassessable exit. All original-clock E01 designated one-trade outcomes were assessable.

The E01 original baseline paired difference was +$18.84/day versus time-only, with 95% interval −$12.38 to +$51.65 and Holm-adjusted p = 0.258. April–June was +$47.63/day, July–September −$28.29 and October–November +$59.98. E01 baseline profit factor was 0.87 with the delayed VIX clock and 0.80 with the original. Under conservative pricing the paired differences were +$55.27/day [+$18.45, +$93.92] and +$53.37/day [+$18.40, +$90.14], respectively. These reflect smaller losses relative to losing time-only books as well as fewer trades. Both conservative E01 books had negative expectancy (−$132 and −$124 per trade) and profit factor below 0.17. The gate requires a profitable conservative book as well as relative improvement.

For the two-entry cap, E01 original baseline traded 156 times with assessed P&L −$2,603 and profit factor 0.77. The corresponding time-only book traded 287 times and assessed −$7,767 with profit factor 0.70, with one unresolved exit. The paired difference was +$33.75/day [−$6.13, +$75.73]. Original and delayed conservative E01 two-entry books lost $23,228 and $22,422, respectively. Both had higher modeled drawdowns than their one-entry counterparts. Every spread/policy comparison and each book's conditional interval, chronology and uncertainty bounds are available in the external tables. [Output map](README.md)

### All E01 fixed variants

Original-clock one-entry book, assessed net P&L. The 15-minute delayed conservative books also had negative totals for every variant, ranging from −$7,521 to −$14,138.

| Spread | Fixed policy | Baseline | Conservative |
| --- | --- | ---: | ---: |
| d10w5 | half-credit-60m | −$1,351 | −$8,828 |
| d10w5 | three-quarter-credit-120m | −$747 | −$8,309 |
| d10w10 | half-credit-60m | −$1,651 | −$15,195 |
| d10w10 | three-quarter-credit-120m | −$518 | −$13,684 |
| d20w10 | half-credit-60m | −$754 | −$10,271 |
| d20w10 | three-quarter-credit-120m | −$53 | −$9,412 |

All six E01 one-entry variants improved relative to their time-only controls under both conservative clocks. No original-clock E01 baseline one-entry variant made a modeled profit. This illustrates the distinction between avoiding costly entries and finding enough favorable entries with sufficient payoff.

## Delayed entry

At the original VIX clock, unconditional +5 and +10 minutes retained 84.8% and 87.0% of E01 aggregate raw recall, satisfying the 75% gate. Aggregate recall can include newly favorable execution timestamps. In the designated original-clock common-origin comparison, 37 and 31 of 82 originally robust raw signals remained robust at their delayed marks (45.1% and 37.8%). Requiring persistence reduced retained common-origin robust signals to 21 and 11. At those delays 53 and 95 raw origins missed the noon cutoff, while persistence rejected 269 and 386 known failed pattern paths. No candidate was advanced to a later mark after an unavailable execution input.

| E04 original-clock designated one-trade book | Baseline entered / unresolved | Baseline assessed P&L | Baseline PF | Conservative P&L |
| --- | ---: | ---: | ---: | ---: |
| Unconditional +5 | 113 / 2 | −$1,297 | 0.83 | −$15,210 |
| Unconditional +10 | 115 / 1 | −$628 | 0.91 | −$14,728 |
| Persistent +5 | 84 / 2 | +$690 | 1.15 | −$10,229 |
| Persistent +10 | 62 / 1 | +$559 | 1.17 | −$6,355 |

The corresponding delayed-clock conservative subtotals were also negative, from roughly −$6,639 to −$14,489. Positive baseline persistence variants are contrary evidence worth preserving. Their narrower reach and stress losses did not resolve the primary E01 shortfall. Conditioning on a successful future exit or waiting for a more favorable delayed strike was outside the experiments.

## Cases, limitations and validation

The first designated E01 assessed robust gain was April 28 at 10:30:10 ET, with +$138 modeled net P&L and $0 marked MAE, exiting by maximum hold. The first assessed loss was April 9 at 10:45:10, with −$348 and $346 marked MAE under the same fixed policy. Both charts preserve observed pre-10:00 SPX. Drawdown charts are daily assessed-subtotal curves. Book tables additionally report trade-sequence drawdown. Five-minute sampling and assumed pricing do not resolve intrabar execution or quote availability. Observed chronological blocks are sensitivity checks on the original exploratory archive.

All 52 Track B tests passed. Validation independently checked 75,552 modeled entries across the separate books against archived quotes, reconstructed strikes, original outcomes, timing, no overlap, daily caps, delayed persistence and missing exit handling. Reproduced the smoke ledgers on three dates, verified all 88 identification-summary denominators and hashes, and parsed all 11 charts. No new or sealed data was accessed. Bulk records and charts remain external. [Reviewed run and reproduction](README.md)
