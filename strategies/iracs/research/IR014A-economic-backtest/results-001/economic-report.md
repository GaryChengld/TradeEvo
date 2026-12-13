# IR014-A exploratory economic backtest: results (RUN-001)

**EXPLORATORY - NOT CONFIRMED, MODEL-PRICED.** Every option value is a Black-Scholes model price from the frozen pricer, not a market quote. Nothing here changes an S4 verdict: PCMP1 to PCMP4 stay INCONCLUSIVE, PCMP5 stays FAIL, zero primary comparisons passed. Profitability or loss in this report cannot reverse, confirm or rank any S4 result. No variant was selected, tuned or re-ranked.

## 1. What was run

One run, one attempt, 35 seconds, no failure record, no retry. Specification IRACS-ECONOMIC-0.2 (frozen), implementation commit `71a13a7db961174a87e059a3401d6769d8720d75` (clean tree).

| Item | Value |
|---|---|
| Policies | V00, V01 (benchmark), V03, V06, V11, V17, V21, from the sealed S3-C decisions (seal sha256 `da0df322...5154`); ENTER / supported dates 0/0, 132/132, 67/79, 74/79, 51/84, 67/79, 77/79, as registered |
| Dates | The 148 registered dates, 2026-04-01 to 2026-11-24. 148 raw day files read; nothing after 2026-11-24 was opened |
| Geometry | Sealed PKC-C-S2-001 PRIMARY, final seal `131c1144...2ab9`: 148 days, 7,104 rows (6,560 VALID, 544 UNKNOWN), both published layouts verified |
| Pricer check | All 341 executable entry rows (682 legs) were repriced with this run's pricer and equal the sealed geometry's premiums and spot: **0 mismatches** |
| Scenarios | Baseline (primary) and Conservative (stress), unchanged |
| Fills | Zero-delay (primary) and one-bar-delay (sensitivity) |
| Populations | Full calendar (148 dates, no-trade dates as zero) and common support (dates both policies are `supported`) |
| Bootstrap | Descriptive moving-block, blocks 5 and 10, 10,000 draws, seed 20261214 |

Complete outputs are in external storage (not in the repository): `C:\Workspaces\sharedData\IRACS\runs\IR014-A-ECON-RUN-001\` with `results.json` `64bb9da9...f1f9b`, `trades.jsonl` (1,872 trade rows) `4b57e3ef...7582`, `daily.jsonl` (4,144 date rows with cumulative P&L) `3dfce222...ba83f`. Published here: this report, the generated `report.md` (all tables), and `manifest.json` (input, commit, pricer and output hashes; manifest sha256 `b5a815db...14f7`).

Checks on the outputs: every resolved trade satisfies `market + scenario adjustments - fee = net` (0 violations in 1,872 rows); every resolved trade lies inside its contractual bounds (0 outside).

## 2. How to read the numbers

Money is dollars for one lot of a 10-point spread. A trade is UNRESOLVED when its exit mark (or, in the delayed sensitivity, its fill bar) is missing. It is never imputed or dropped. **ADVERSE** puts it at its contractual lowest net P&L (-$942 to -$995 for the trades in this run), **FAVOURABLE** at its highest (+$0.2 to +$56). **Total, mean and return figures** are contractual bounds on the truth. **Win rate, profit factor, Sharpe, drawdown and bootstrap intervals** are scenario results under each treatment, not guaranteed bounds. Where a table shows one number, nothing was unresolved.

## 3. Baseline, zero-delay fills (primary), full calendar

| Variant | Trades | Unresolved | Total net, adverse | Total net, favourable | $/trade (resolved) | Win rate | Profit factor | Max drawdown | Stops / targets / deadline |
|---|---|---|---|---|---|---|---|---|---|
| V00 | 0 | 0 | 0 | 0 | n/a | n/a | n/a | 0 | 0 / 0 / 0 |
| **V01** | 132 | 1 | **-1,410.0** | **-412.5** | -3.23 | 63.6% | 0.62 | 1,589 / 808 | 47 / 83 / 1 |
| V03 | 67 | 0 | -86.0 | -86.0 | -1.28 | 64.2% | 0.94 | 332 | 24 / 43 / 0 |
| V06 | 74 | 0 | **+482.1** | +482.1 | +6.52 | 71.6% | 1.41 | 248 | 21 / 53 / 0 |
| V11 | 51 | 0 | -129.2 | -129.2 | -2.53 | 66.7% | 0.89 | 256 | 17 / 34 / 0 |
| V17 | 67 | 0 | -209.8 | -209.8 | -3.13 | 62.7% | 0.87 | 410 | 25 / 42 / 0 |
| V21 | 77 | 0 | **+311.9** | +311.9 | +4.05 | 70.1% | 1.22 | 320 | 23 / 54 / 0 |

The benchmark V01 lost money in the primary scenario: the 131 resolved trades total -423.3. Its one unresolved trade (2026-04-01 10:00 PCS, 64 missing marks, no 15:45 mark) is bounded between -986.8 and +10.7, which is the whole gap between its adverse and favourable totals. Of the policies other than V01, only V06 (+482.1) and V21 (+311.9) are positive. Exits are mostly targets; stops are about a third of V01 exits. Mean holding time is 73 to 92 minutes.

Why the money is made or lost (resolved trades, Baseline): the model-market P&L before any scenario adjustment is **positive for every policy** (V01 +493.7, V03 +383.0, V06 +1,000.1, V11 +227.8, V17 +259.2, V21 +850.9). The scenario adjustments (the 0.025 entry and exit price concessions) cost 255 to 655 and the $2 fees cost 102 to 262, which turns V01, V03, V11 and V17 negative. So in the Baseline scenario the result depends on the assumed trading friction at least as much as on the policies.

## 4. Conservative stress, zero-delay fills, full calendar

| Variant | Trades | Total net | $/trade | Win rate | Profit factor | Market part | Adjustments | Fees | Stops: mechanical / adjustment-assisted / market |
|---|---|---|---|---|---|---|---|---|---|
| V01 | 132 | -4,034.7 | -30.57 | 28.0% | 0.14 | +69.4 | -3,576.0 | -528.0 | 25 / 64 / 6 |
| V03 | 67 | -2,189.7 | -32.68 | 28.4% | 0.15 | +55.0 | -1,976.6 | -268.0 | 9 / 38 / 1 |
| V06 | 74 | -2,162.7 | -29.23 | 32.4% | 0.18 | +221.8 | -2,088.5 | -296.0 | 11 / 37 / 2 |
| V11 | 51 | -1,588.2 | -31.14 | 27.5% | 0.16 | +116.1 | -1,500.3 | -204.0 | 0 / 35 / 2 |
| V17 | 67 | -2,110.7 | -31.50 | 31.3% | 0.17 | +124.8 | -1,967.5 | -268.0 | 7 / 36 / 3 |
| V21 | 77 | -2,160.6 | -28.06 | 31.2% | 0.19 | +352.4 | -2,205.0 | -308.0 | 7 / 44 / 2 |

Every policy loses in the stress scenario, and the loss is almost entirely **mechanical, not market**: the model-market part is slightly positive, the scenario adjustments are the loss. In V01, 36 of 132 trades start with the Conservative stop already satisfied at an unchanged market value, 10 have an impossible target, and only 6 of its 95 stops were market-driven. The per-trade loss is nearly identical across policies (-28 to -33), so differences in total mostly reflect how many trades a policy takes. The stress scenario shows that these structures cannot survive its assumed costs; it does not describe what the market did.

## 5. One-bar-delay fills (sensitivity)

| Variant | Baseline: unresolved | Total, adverse to favourable | Conservative: unresolved | Total, adverse to favourable |
|---|---|---|---|---|
| V01 | 6 | -5,869.3 to +115.7 | 10 | -13,326.3 to -3,376.3 |
| V03 | 1 | -1,095.4 to -97.9 | 2 | -4,161.2 to -2,171.2 |
| V06 | 2 | -1,401.8 to +593.2 | 3 | -4,882.6 to -1,897.6 |
| V11 | 1 | -961.6 to +35.9 | 1 | -2,586.0 to -991.0 |
| V17 | 2 | -2,054.6 to -59.6 | 0 | -2,155.6 |
| V21 | 5 | -4,133.8 to +853.7 | 2 | -3,952.1 to -1,962.1 |

A delayed fill needs the next five-minute bar to exist. On 18 dates it did not (a missing bar or mark right after the trigger), so those trades are UNRESOLVED and the adverse totals are dominated by the -942 to -995 lower bound of each one. The delayed results therefore carry **wide uncertainty and are not point estimates**. What can be said: where fills could be observed, delaying by one bar left the Baseline V01 resolved trades near break-even (126 resolved trades total -69.6, against -423.3 on 131 at zero delay; the sets differ), and the Conservative picture did not change materially (122 resolved trades, -3,586.5, -29.4 per trade, against -30.6 at zero delay). No conclusion about latency cost should be drawn from the adverse figures.

## 6. Comparisons (differences A minus B; descriptive)

Total difference is shown as the range between the least and most favourable pairing of unresolved trades; the interval is the block-5 bootstrap 2.5 to 97.5 percentile of the mean difference per date (least favourable series). Intervals are descriptive, are not tests and carry no verdict.

**Baseline, zero-delay**

| A vs B | Dates | Total difference | Mean $/date, interval | Block 10 interval |
|---|---|---|---|---|
| V06 vs V03 (full calendar and common support, 79 dates) | 148 / 79 | +568.1 | +3.84 [0.04, 8.31] (common support +7.19 [0.44, 15.02]) | [0.57, 8.00] |
| V21 vs V03 | 148 / 79 | +397.8 | +2.69 [-2.99, 8.56] | [-2.38, 8.87] |
| V17 vs V03 | 148 / 79 | -123.8 | -0.84 [-3.27, 1.21] | [-3.70, 1.33] |
| V03 vs V11 | 148 / 79 | +43.2 | +0.29 [-3.51, 4.35] | [-3.29, 4.30] |
| V03 vs V01 | 148 | +326.6 to +1,324.1 | +2.21 [-4.23, 8.23] | [-3.59, 7.21] |
| V06 vs V01 | 148 | +894.6 to +1,892.1 | +6.04 [-1.47, 13.57] | [-0.85, 12.84] |
| V11 vs V01 | 148 | +283.3 to +1,280.8 | +1.91 [-5.23, 8.54] | [-5.42, 8.47] |
| V17 vs V01 | 148 | +202.7 to +1,200.2 | +1.37 [-5.55, 7.64] | [-5.23, 6.97] |
| V21 vs V01 | 148 | +724.4 to +1,721.9 | +4.89 [-3.93, 13.05] | [-3.14, 12.67] |

On common support (identical dates, both policies' full metrics are in `report.md`): V06 vs V01 on 76 dates, V06 total +546.6 against V01 -294.1 (difference +840.7, interval [1.55, 24.12]); V21 vs V01 on 76 dates, +203.9 against -294.1 (difference +498.0, interval [-5.81, 22.74]); V03 vs V01, -67.0 against -294.1 (+227.2, [-5.02, 13.71]); V17 vs V01, -190.5 against -294.1 (+103.7, [-8.02, 13.15]); V11 vs V01 on 81 dates, -106.4 against -353.1 (+246.8, [-6.14, 14.38]).

The full-calendar differences against V01 are confounded by trading dates: V01 trades from April, while the other policies are supported on 79 to 84 dates and V06 and V21 first trade in July, so V01 carries the April to June results (-958 in April alone, including the unresolved trade). The like-for-like common-support figures are the ones to read. In the Baseline zero-delay scenario only three block-5 intervals exclude zero (V06 vs V03 on the full calendar and on common support, and V06 vs V01 on common support); with 80 differences examined (10 pairs, 2 scenarios, 2 fills, 2 populations) and no multiplicity adjustment, this is a descriptive observation, not evidence of an effect. It does not change the S4 verdict on any registered comparison, and V06 was not selected.

**Conservative, zero-delay.** Every policy beats V01 by 1,845 to 2,447 in total with intervals above zero, but, as section 4 shows, this follows from taking fewer trades at an almost identical per-trade loss. Between policies the differences are small: V06 vs V03 +26.9 [-3.30, 3.63], V17 vs V03 +79.0 [-0.58, 1.95], V21 vs V03 +29.1 [-5.84, 6.27], and V03 vs V11 -601.5 [-8.92, 0.56] (block 10 [-8.58, -0.44]).

**One-bar-delay.** Almost all differences span zero from adverse to favourable and cannot be interpreted; see section 5.

## 7. Breakdowns (descriptive)

Monthly and PCS/CCS tables for every variant, scenario and fill are in `report.md`. Examples, Baseline zero-delay adverse total (trades): V01 by month, Apr -958 (14, includes the unresolved trade), May +72, Jun -25, Jul -277, Aug -170, Sep +90, Oct -67, Nov -75 (8); by side PCS -886 (69, win rate 70%, includes the unresolved PCS trade), CCS -524 (63, 57%). V06 earns +231 in August and +266 in September and trades only from July; CCS +340 (33), PCS +143 (41). V21 by side: PCS +382 (31, win rate 81%), CCS -70 (46). All are small samples and are not tested.

## 8. Missing marks and limitations

1. **Model prices, not quotes.** There are no option quotes in the archive. The pricing model was calibrated on quotes from 2026-11-02 to 2026-11-19, which lie inside the sample. The model's accuracy as a statement about fills is unknown.
2. **Missing five-minute marks.** 46 of V01's 132 Baseline trades (35%) had at least one missing mark between entry and exit (86 had none; the count under other policies is 18 to 23 per policy). Missing marks are not carried or repaired, so a stop or target may have been hit on an unobserved bar and the trade resolved on a later mark. The resolved trades with gaps total +413.0 and those without gaps -836.3 for V01, which is consistent with, but does not prove, hidden stops. Treat positive results as potentially optimistic by this amount.
3. **Unresolved trades.** 1 trade at zero delay (Baseline V01, 2026-04-01) and 35 trade rows in the delayed sensitivity (17 Baseline, 18 Conservative, on 18 dates); see sections 3 and 5. Nonlinear metrics under both treatments are scenario results, not bounds.
4. **Intrabar diagnostic deferred.** Five-minute closes can miss stops and targets reached within a bar, so stops may be understated and targets overstated.
5. **Scenarios are assumptions.** The 0.025 and 0.05 concessions and the $2 and $4 fees are inputs, not measurements; the Baseline result flips sign for four policies on those inputs alone (section 3).
6. **One lot, no sizing, no margin, no compounding, no tax**; capital at risk is the 10-point width less credit.
7. **Multiple looks, one sample.** Seven policies, two scenarios, two fills, two populations on 148 dates, with no adjustment and no out-of-sample period. The dates are the same sample on which the S4 evaluation was done.
8. **Variant roles unchanged.** V21 was evaluated like every other policy and is not favoured; the positive results of V06 and V21 do not alter their S4 status.

## 9. Conclusion

Under the frozen assumptions and model prices, in the primary Baseline zero-delay scenario the fixed 10:00 benchmark V01 lost money, V03, V11 and V17 were slightly negative, and V06 (+482) and V21 (+312) were positive. The model-market P&L of every policy was positive before assumed costs, and the result in each case is of the same size as the assumed friction. Under the Conservative stress scenario every policy lost, mainly because of construction mechanics (stops already satisfied at entry, price concessions and fees) rather than market moves. The delayed-fill sensitivity is mostly uninformative because the next bar was often missing. The data are partly incomplete (35% of V01 trades exposed to missing marks) and no option quotes were used.

These results are exploratory. They do not confirm that any policy is tradable, do not reverse or support any S4 verdict, and are not a basis for selecting a variant. IR013 (production Java) and IR014-B (parity) are not started.
