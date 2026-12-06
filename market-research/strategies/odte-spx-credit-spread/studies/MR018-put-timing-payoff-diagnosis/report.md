# MR018 Put opportunity timing and payoff mechanism diagnosis

**Prioritize exit observation around Policy D stops.** Gross stop overshoot accounted for $2,827.09 across 43 designated E01 stops. That exceeds both the $1,070.83 known deficit and the $2,280.83 arithmetic gap to +$10 per resolved trade. It is a material, exactly measured component of the archived loss. The available marks cannot establish how much could have been avoided. MR017 remains **Not Practically Supported**. [Mechanism evidence register](mechanism-register.md)

## Source and denominators

The diagnosis reconciled 148 authorized sessions, 3,552 market decisions, 21,312 Policy D candidates, 4,251 MR015 windows, 567 robust zones and all 2,664 original MR017 book-days in 18 books. All six E01 spread/pricing books have the same 124 admission timestamps and spots. The designated d10w10 Baseline has 121 resolved trades and three unresolved admissions. The study matched 831 unique archived model-price paths by entry time, side, exact strikes, width and spot. It reconciled original entry and exit raw model marks for 1,956 resolved book trades across books, which are overlapping evaluations. There were 71 complete and 77 incomplete Opening Ranges. The earlier original archives and the holdout remained separate from the new external results. [Accounting basis](accounting-basis.md) · [Verification](verification.md)

## Exact payoff and loss arithmetic

| d10w10 Baseline | Wins / losses / zeros | Average win | Average loss | Resolved expectancy | Empirical break-even win rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| E01 | 72 / 49 / 0 | +$193.01 | −$305.46 | −$8.85 | 61.28% |
| Control A | 78 / 64 / 0 | +$197.73 | −$325.48 | −$38.09 | 62.21% |
| Control B | 37 / 26 / 0 | +$194.07 | −$304.23 | −$11.57 | 61.05% |

The primary E01 win rate was 59.50%. Winning trades returned $13,896.61 and losses cost $14,967.43. The unrounded amounts reconcile to **−$1,070.83**. The simplified fee-free exact 70% target/100% stop ratio implies 58.82% break-even. The actual realized average win was only 0.632 times the average loss because credits differed, actual exits deviated from reference amounts, deadlines could win or lose, and fees were charged. Against A, the symmetric expectancy decomposition attributes +$23.37 per resolved trade to changed win/loss frequencies, +$8.57 to smaller average losses and −$2.70 to lower average wins. This compares the two resolved trade populations; the scheduled-day result uses the unchanged MR017 denominator.

| Primary exit reason | Count | Gross modeled P&L | Fees | Net modeled P&L |
| --- | ---: | ---: | ---: | ---: |
| Profit target | 64 | +$13,011.52 | −$128.00 | +$12,883.52 |
| Stop loss | 43 | −$14,501.86 | −$86.00 | −$14,587.86 |
| Deadline liquidation | 14 | +$661.52 | −$28.00 | +$633.52 |
| Total | 121 | −$828.83 | −$242.00 | −$1,070.83 |

Eight deadline exits won and six lost. Their aggregate buffered the book. The mutually exclusive bridge starts with $12,338.34 of target reference gross, adds $673.18 of target payoff deviation, subtracts $11,674.77 of stop reference gross and $2,827.09 of overshoot, then adds $661.52 deadline gross and subtracts the $242 fee. The reconciliation residual is zero using the original unrounded values. In the separate raw-mark bridge, original modeled gross was −$223.83 and embedded Baseline slippage was −$605.00, before the $242.00 fees. The raw and exit-reason bridges explain overlapping components.

| One-variable arithmetic requirement | Break-even expectancy | +$10 resolved expectancy |
| --- | ---: | ---: |
| Win frequency, holding payoff and zero rate fixed | 61.28% (+1.78 pp) | 63.29% (+3.78 pp) |
| Mean win, holding frequency and mean loss fixed | $207.88 (+$14.87) | $224.69 (+$31.68) |
| Absolute mean loss, holding frequency and mean win fixed | $283.60 (−$21.85) | $258.91 (−$46.55) |

These are arithmetic hurdles, with no estimate that the components can change independently.

## Stop development and recovery

The 43 stops had mean overshoot **$65.75**, median **$46.45**, p75 **$71.58**, p90 **$108.38**, p95 **$168.85** and maximum **$464.81** (June 17). The median represented 18.50% of adjusted credit. The first three chronological subperiods contributed $1,271.12, $1,170.67 and $385.29 of gross overshoot. June 17 alone accounted for 16.4% of the total. The remaining overshoot still exceeded the +$10 aggregate requirement after removing the largest contribution. Adding the observed overshoot to known net gives **+$1,756.26** as a mechanical accounting sensitivity. This neither values a replacement exit nor establishes an achievable fill.

| Time from admission to stop | Stops | Known net P&L from those stops |
| --- | ---: | ---: |
| Up to 15 minutes | 4 | −$1,202.22 |
| Over 15 through 30 | 5 | −$1,751.66 |
| Over 30 through 60 | 8 | −$2,482.53 |
| Over 60 through 120 | 11 | −$3,631.00 |
| Over 120 | 15 | −$5,520.45 |

The median archived stop was 85 minutes after entry. First observed negative gross marking was at a median five minutes and appeared within 15 minutes in 37 of 43 eventual stops. Twenty-six of 43 were recognized after an hour, with about $9,151 of known stop losses (62.7%). Their fixed market path can nevertheless show early continuation. The preregistered immediate-adverse type contained 20 admissions, 15 stops and −$5,124.81 known P&L, while the wide two-sided category had 16 admissions, six stops and −$415.91. Losing positions reached their modeled MAE at a median 85 minutes versus 10 minutes for winners. Modeled and OHLC peaks have separate support. Later holding is conditional on avoiding an earlier exit.

All 43 stops had authenticated original-clock marks immediately before the recognized trigger. Forty-two intervals were five minutes, with one longer gap. The median mark-to-mark debit jump was 1.22 option points against a 0.49-point median remaining buffer. SPX fell 6.35 points at the median between those endpoint closes. Thirteen final intervals fell at least 10 points. Eight had a debit increase of at least a quarter of credit with an absolute endpoint move below five points, and eight met the descriptive gradual-accumulation tag. The archived marks do not isolate VIX or ordering within the bar. The short strike was observably penetrated on an earlier bar for 38 stops, on the same stop bar for four, and had insufficient contiguous holding-path support for one.

At 30 minutes after the stop, nine had a ≥10-point favorable excursion only, 15 had a ≥10-point adverse excursion only, five had both, and 14 had neither. Five closed back above the short strike, while zero closed back at or above original entry within 30 minutes. By the last supported pre-liquidation mark, 22 had closed above the short strike and 10 at or above the original entry. These paths include recovery and continuation after the original exit. The analysis preserves the actual archived stops.

## Observed SPX risk across entry horizons

The table covers all 124 primary E01 admissions with contiguous market paths, including unresolved modeled entries. For the variable deadline, 123 market paths are supported. Positive terminal return is favorable to the Put spread. The distance vector gives strict adverse exceedance counts at 5, 10, 15, 20 and 30 SPX points, in that order. Stopped and closed positions can contribute subsequent market observations to these horizons.

| Horizon | Supported | Mean adverse / favorable (bp) | p95 adverse (bp) | Mean terminal (bp) | Mean range (points) | Short-strike penetration | Strict exceedance counts |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 5 min | 124 | 6.28 / 5.98 | 17.15 | +0.21 | 9.18 | 5 | 48 / 15 / 5 / 3 / 0 |
| 10 min | 124 | 8.92 / 8.34 | 28.89 | −0.16 | 12.92 | 16 | 61 / 24 / 12 / 8 / 1 |
| 15 min | 124 | 10.99 / 9.86 | 35.10 | −0.34 | 15.62 | 24 | 70 / 33 / 19 / 13 / 4 |
| 30 min | 124 | 14.69 / 13.62 | 48.20 | +0.70 | 21.22 | 38 | 80 / 45 / 33 / 21 / 11 |
| 60 min | 124 | 20.14 / 19.65 | 62.39 | +3.59 | 29.84 | 53 | 91 / 60 / 47 / 34 / 16 |
| 90 min | 124 | 22.70 / 23.57 | 62.39 | +2.99 | 34.70 | 60 | 92 / 65 / 55 / 43 / 19 |
| 120 min | 124 | 24.99 / 25.84 | 68.41 | +3.05 | 38.12 | 63 | 94 / 68 / 60 / 45 / 23 |
| Variable deadline | 123 | 34.34 / 32.55 | 111.78 | −1.25 | 50.12 | 70 | 104 / 79 / 68 / 59 / 37 |

At 30 minutes, Control A had mean adverse excursion of 15.91 bp and a p95 of 52.98 bp on 144 paths. Control B had 14.05 bp and 45.04 bp on 63 paths. The different admission populations limit this unconditional comparison. The external tables give median, p75, p90, strike touches, holding-specific paths, stop-window timing and post-exit follow-up for each book. [Artifact schema](artifact-schema.md)

## Same-entry spread and price mechanisms

d20w10 moved the short strike 10 points farther away at the same width and on the same 124 admitted timestamps. Entry credit and the stop reference fell by a mean $76.76, and target amount fell by $53.73. On identical 30-minute SPX paths the farther short strike penetrated 17.74 pp less often; holding-specific penetration fell 19.17 pp on 120 supported pairs. Under Baseline, five fewer trades stopped, and the 38 double-stop pairs had almost the same mean dollar overshoot (difference −$1.31, interval −$13.61 to +$11.78).

| d20w10 minus d10w10 Baseline transition | Count | Known net difference |
| --- | ---: | ---: |
| Stop → stop | 38 | +$3,006.86 |
| Stop → deadline | 4 | +$1,279.55 |
| Stop → target | 1 | +$844.95 |
| Target → target | 64 | −$3,577.92 |
| Deadline → target | 9 | +$551.72 |
| Deadline → deadline | 5 | +$394.65 |
| Both unresolved | 3 | $0 known contribution |

The sum is **+$2,499.82**. Fifty-one identical exit timestamps accounted for +$1,838.46. The lower stop reference and altered strike clearance accounted for much of the benefit, alongside lifecycle changes. The farther spread gave up $3,509.90 across 72 pairs that both won. No resolved near winner became a far loser in this sample, although both spreads lost on 40 dates. June 17 contributed $844.95 of the difference. The mean of the 121 resolved pairs was **+$20.66** (95% block interval +$1.11 to +$42.45). The average net-to-risk difference was +2.66 pp (interval −0.26 to +5.84), whereas net-to-credit was +9.19 pp (interval +2.17 to +17.20). The full-schedule relative payoff bound spans **−$707.63 to +$5,292.37**, and absolute d20w10 Baseline bounds span −$870.58 to +$2,129.42. The period estimates were positive but individually uncertain in Baseline. The same-width farther spread had a favorable **relative** Conservative difference of +$43.95 per resolved pair, with negative absolute known −$8,095.43. The smaller-width d10w5 Baseline relative estimate was +$1.46 per resolved pair, with a wide interval crossing zero. The primary spread is preserved.

At identical d10w10 entries, Conservative reduced adjusted credit by $58.14 on average, lowering the absolute stop reference by the same amount. On the 121 paired resolved trades, the stop rate rose 22.31 pp and net payoff fell **$97.84 per trade** (interval −$132.81 to −$62.66). Holding time fell 33.02 minutes on average. Nine identical exit timestamps contributed −$910.86, 112 changed exit timestamps contributed −$10,928.36, and unresolved comparisons contributed −$591.35 of incomplete known difference. Nineteen Baseline targets became stops (−$8,982.22), eight deadlines became stops (−$2,269.47), and the 43 double-stops actually improved by $2,271.68 in aggregate as the stop reference changed. The exact shared-clock arithmetic separates changed credit, adjusted debit and explicit fee. Changed-clock differences also reflect different exit triggers and their later quote paths. The result does not identify the impact of any one stress variable.

## Timing, state and reference composition

All 34 misplaced admissions were linked to the first mark of the earliest subsequent favorable window. The median wait was 25 minutes. Sixteen windows began in the original episode, 13 in a new episode and five at a below-threshold mark. Counting the first qualifying mark anywhere in the window instead gives 16 in the original episode, 16 in a new episode and two with no qualifying mark. At that first window mark, 29 prior positions still overlapped the window, four had already closed, and one was unresolved. This distinguishes the one-position cap from simultaneous position exposure. Selection to the favorable window changes the population.

Later entries were 15.70 SPX points lower on average, short strikes 15.59 points lower, actual short clearance 0.11 points smaller, and adjusted entry credit $6.34 lower. Observed adverse risk was 9.62 bp lower over the same 30-minute horizon on 34 dates and 18.22 bp lower on the common future interval on just 20 dates. The hindsight payoff difference was **+$345.67** per resolved comparison on 33 dates, with three negative differences and one unresolved actual entry. This is a selected opportunity cost, with no contribution to any MR017 book. Of the 34 misplacements and 61 favorable captures, 23 had compatible cross-date clock, range and VIX matches. Their median adverse-displacement difference was only −0.14 bp. Matching had reference reuse and supplies descriptive evidence only.

The frozen **837 qualifying marks formed 264 episodes on 131 dates**, 38 left-censored. Of 264 episodes, 152 overlapped a favorable window and 38 overlapped stable robust membership. Twenty-seven episodes with an assessed unfavorable origin had later favorable overlap. Equal-date favorable rates by observed age were 55.3%, 51.3%, 52.9%, and 57.1% (121, 104, 74 and 29 supported dates). Neither those age rates nor the 34 outcome-selected cases support a uniform delay rule. The first-origin requirement is a timing bottleneck on some dates; the 10 bp condition can describe a developing opportunity state, but separates no uniquely actionable window.

All **207 missed favorable windows** retained their original classifications: 115 below threshold, 41 without an in-window origin, 39 blocked by the daily cap, and 12 wholly history-blocked. Among the 39 cap cases, 36 still overlapped the earlier position and three did not. The 41 no-origin windows contained 117 qualifying age marks with median episode age 20 minutes; 108 of those marks traced to an available origin quote. No 15-minute alternative was evaluated.

Of 87 different-time A/E01 shared resolved dates, 68 had lower E01 entry spot and contributed **+$8,251.66** relative to A; 19 had higher spot and contributed **−$1,115.17**. The total was +$7,136.49, with a median 30-minute admission difference, median spot −6.72 points and average VIX −0.22 points. Those quantities, strike location and remaining time move together. The tighter same-date clock/range/VIX group had +$23.39 on 46 resolved pairs, with an interval spanning zero and many identical entries. With B there were only 16 comparable resolved dates, with +$33.75 and interval −$19.87 to +$97.93. The lower-frequency B clock/range reference had better Baseline absolute payoff; outside its warm-up E01 was −$6.11 per resolved scheduled pair. The study could not isolate displacement from later clock or volatility. On 19 A-only resolved dates A won 17 and earned **+$2,892.46**. On 15 there was no E01 origin and on four no eligible E01 quote. Twelve had later favorable windows. This is an observed cost of skipped dates, with no fallback modeled.

## Chronological stability and decision

| Primary E01 period | Stops | Gross stop overshoot | Known modeled net |
| --- | ---: | ---: | ---: |
| April–June | 14 | $1,271.12 | +$2.99 |
| July–September | 21 | $1,170.67 | −$1,011.37 |
| October–November | 8 | $385.29 | −$62.44 |

July's known absolute loss of −$2,086.86 included −$742.16 of gross overshoot. The mid-period p95 adverse deterioration documented in MR017 stands alongside better overall relative timing. E01's relative A gain persisted outside October–November. Absolute payoff remained negative after any one-date deletion, from −$1,355.04 to −$349.51; removing the largest one, three or five winners worsened payoff to −$1,355.04, −$1,852.13 or −$2,332.26. Spread, pricing and risk severity vary by period, and the stable cross-period finding is that overshoot occurred in all three periods, with different magnitudes. The [mechanism register](mechanism-register.md) compares this direct accounting evidence with the competing associative and hindsight explanations.

The proposed next question is whether denser, timestamped spread observations can separate debit jumps from five-minute observation overshoot around the **unchanged** Policy D stop. A separately authorized observation design would need timestamp-aligned executable bid/ask observations, explicit missingness, and a matched reading of the same lifecycle under frozen entry and stop conventions. Compare against the observed $18.85 total-expectancy hurdle per resolved trade (roughly $53 per existing stop for the +$10 goal), and retain unresolved and contradictory cases. Reject a cadence explanation if excess losses largely persist at closely spaced supported observations or if uncertainty and coverage cannot establish a material effect. This is an observation question before any policy change. Track A's scoring, delta construction and execution assumptions require separate research. The approved work ends here.

The atlas includes 21 supported deterministic case selections and explicitly marks the unavailable d20w10 loss paired with a d10w10 win. The detailed accounting, path classifications, pair dossiers and full 148-session atlas are in external run `20261206T003318Z-02a3d03b7e`. [Artifact schema](artifact-schema.md) · [Negative findings](negative-findings.md)
