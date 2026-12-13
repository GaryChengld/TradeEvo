# IR014-A RUN-001 economic diagnosis (DIAGNOSIS-001)

**EXPLORATORY - NOT CONFIRMED, MODEL-PRICED.** Every finding below is a description of one model-priced run over 148 registered dates (79 dates with sealed decisions for the sequential policies). It is not a market result, not a confirmation and not a ranking. Nothing here changes an S4 verdict: PCMP1 to PCMP4 stay INCONCLUSIVE, PCMP5 stays FAIL, zero primary comparisons passed. **No variant is selected, ranked, tuned or recommended.** No trading rule, parameter or threshold was changed, and no credit threshold is proposed.

## 1. What was done

A read-only analysis of the existing RUN-001 artifacts. Nothing was priced, simulated or rerun, and no market data and no date was opened.

| Item | Value |
|---|---|
| RUN-001 manifest | sha256 `b5a815db...14f7`, checked before reading; every artifact hash (`results.json`, `trades.jsonl`, `daily.jsonl`, `report.md`) was checked against it |
| Decision seal | `da0df322...5154`, checked equal to the seal RUN-001 used |
| Files read | `trades.jsonl` (1,872 rows), `daily.jsonl` (4,144 rows), sealed decision records (traces only). Zero-delay rows only: the 35 unresolved delayed-fill rows are not diagnosed |
| Tool | `tools/ir014a_diagnosis.py` (script sha256 `0640a58d...efe` for the Windows working copy that ran, which has CRLF line endings; the committed LF blob is `25f1a373...88b6`, byte-identical after converting CRLF to LF), tests `tests/test_ir014a_diagnosis.py`: **36 OK**, mutation check **15 of 15 killed** ([output](../mutation-check-output-diagnosis.txt), [tests](../python-test-output-diagnosis.txt)). Synthetic, hand-calculated fixtures only |
| Output | external `C:\Workspaces\sharedData\IRACS\runs\IR014-A-ECON-RUN-001-DIAGNOSIS-003\`: `diagnosis.json` `a19bb0d9...d81f`, `pair-dates.json` `6c2130a8...6878` (per-date, stays external), `manifest.json`. Created once, create-only |
| Published here | this report, [diagnosis-aggregate.json](diagnosis-aggregate.json) (`7d58bc92...28da`: `diagnosis.json` without the three lists that name individual dates or trades) and [diagnosis-manifest.json](diagnosis-manifest.json) |
| RUN-001 files after the diagnosis | byte-identical (sha256 of all five files compared before and after) |
| Earlier script passes | `...-DIAGNOSIS-001` and `-002` are development passes of the same script, kept unpublished. `-002` is `-001` plus a clock-state view; `-003` is `-002` plus the sign tests and clearer labels. Every shared number is identical across the three |

Single dates are not named in this report. Differences are given as amounts; the dated list is in the external `pair-dates.json`.

## 2. How to read the numbers

- **Money** is dollars for one lot of a 10-point spread. **Baseline** is the primary scenario, **Conservative** the stress scenario. All results are zero-delay fills. Net = market + scenario adjustments - fee (verified on every row).
- **Common support.** Every paired comparison uses the 79 dates on which both policies are `supported` in the sealed decisions, and a policy with no trade on such a date counts as zero. V11 has 84 supported dates, so its pairs use the 79 shared ones. **Single-policy tables (D3 to D5) use each policy's own population** (V01: 132 dates; V03, V06, V17, V21: 79 supported dates; V11: 84) and must not be compared across policies. Cross-policy statements are made only in the paired tables.
- **Pair categories** for policy A vs policy B on each common date: *same trade* (same clock and side), *same side, different clock* (timing), *different side* (direction, with its timing), *only A trades* and *only B trades* (availability), *neither trades*. Geometry (credit, strikes) follows clock and side, so **spread geometry cannot be separated from timing**; credit and strike changes are described, not attributed.
- **Sign tests** are exact two-sided tests on dates that differ, offered as description. They are unadjusted: 32 are computed (8 on whole pairs, 24 by category), on one sample of one period, so one or two values below 0.05 are expected by chance.
- **Evidence** means a number computed from the artifacts. **Speculation** is marked as such.

## 3. D1: V06 vs V03 (where the additional $568.1 came from)

Both policies use predictor R0, gate family AD1 and rule C1 (if both sides are admissible at a clock, wait for the next one). V06 adds a stricter NSLR condition (NS2) to the gate. 79 common dates.

**Evidence, Baseline.** Total difference V06 - V03 = **+568.09**.

| Category (V06 vs V03) | Dates | Difference | V06 net | V03 net | Dates V06 / V03 better | Sign-test p |
|---|---|---|---|---|---|---|
| Same trade | 49 | 0.0 | +278.45 | +278.45 | 0 / 0 | |
| Different side | 10 | **+622.15** | +231.35 | -390.80 | 7 / 3 | 0.34 |
| Only V06 trades | 7 | -62.72 | -62.72 | 0 | 4 / 3 | 1.00 |
| Same side, different clock | 8 | +8.66 | +35.04 | +26.37 | 4 / 4 | 1.00 |
| Neither trades | 5 | 0.0 | 0 | 0 | | |

- 49 of 79 dates are the identical trade. All of the difference sits on 25 dates; 15 favour V06 and 10 favour V03 (p = 0.42).
- **Concentration.** The five best dates add **+549.91 (97%)** of the total; each is a V06 target against a V03 stop on a different side. Without the top 1, 3 and 5 dates the total is +450.4, +221.4 and **+18.2**. The positive dates sum to +879.5 and the negative dates to -311.4. A single stop-versus-target flip is worth about $100 to $118 here, so the total equals about five such flips. The difference is positive in every month (July +149.5, August +262.2, September +124.2, October +23.3, November +9.0), but it is largest where the large flips fall.
- **Side-change dates.** V06 traded a lower-credit spread (mean raw credit 0.449 against 0.564), entered earlier on 8 of the 10 dates and later on 2 (mean shift -7.0 minutes). Outcome change V03 to V06: loss to win 7, win to loss 1, win to win 2. The 7 against 1 split on dates that changed outcome has an exact two-sided p of 0.07.
- **Where the dates come from.** At the clock where V06 entered, V03 had **both sides admissible** (a conflict it then waited out) on 8 of the 10 side-change dates (+534.8), on all 7 only-V06 dates (-62.7) and on 4 same-side dates (+5.4): 19 of the 25 differing dates, **+477.5** of the +568.1. The other 6 (V03 had already entered at an earlier clock) add +90.6. Nine of the ten side-change dates had at least one V03 conflict wait.
- **Fees and adjustments.** The only-V06 dates carry -35.0 of scenario adjustments and -14.0 of fees; all other differences are market P&L.

**Evidence, Conservative.** Total **+26.95**, 14 dates favour V06 and 11 favour V03 (p = 0.69). Different side +313.18 (8 / 2 dates, p = 0.11; market +222.8, adjustments +90.4), only V06 -186.40, same side different clock -99.83. Without the top date the total is **-64.6**; without the top three it is -227.8. By month: +131.6, +52.2, -211.5, +45.0, +9.7. The side-change gain survives the stress model; the loss on only-V06 trades and the timing changes offsets it.

**Reading.** The advantage in Baseline is a handful of side-choice dates on which V06's stricter gate removed one side where V03 saw a conflict and waited, and V03's eventual entry lost. That is a description of 10 dates. It is consistent with "the stricter gate chooses the side better when both sides look admissible", but it is also consistent with chance among about 25 differing dates (p = 0.42 on all of them, 0.07 on the outcome flips, before any adjustment for the number of looks). **Speculation:** the wait of C1 itself may cost P&L because V03 enters later and with a different market, independent of V06's side choice. The artifacts cannot separate the two, because V06's choice and V03's wait are on the same dates (H1 and H2 in section 8).

## 4. D2: V21 vs V03 (the economic contribution of Risk Evolution)

V21 adds the P4U evolution condition (diagnostic kind U, lookback of one clock) to the same AD1 gate and C1 rule. 79 common dates; 75 differ.

**Evidence, Baseline.** Total **+397.83**; 41 dates favour V21, 34 favour V03 (p = 0.49). The positive dates sum to +1,748.8 and the negative to -1,351.0, so the net is 13% of the gross swing.

| Effect | Category | Dates | Difference | Dates V21 / V03 better | p |
|---|---|---|---|---|---|
| Direction | Different side | 36 | +140.55 | 18 / 18 | 1.00 |
| Availability | Only V21 trades | 10 | **+227.40** | 9 / 1 | 0.02 |
| Timing | Same side, different clock | 29 | +29.89 | 14 / 15 | 1.00 |
| | Same trade / neither | 2 / 2 | 0.0 | | |

- Direction: V21's trade won where V03's lost on 10 dates and lost where V03's won on 9, win to win on 17. Mean credit 0.484 against 0.471; V21 entered earlier on 13 dates and later on 23 (mean -5.8 minutes). This category is a coin flip in count and small in amount.
- Availability: the only one-sided category (9 of 10, p = 0.02 unadjusted, one of 32 tests). V03 never resolved its conflict on these dates and had no entry, while V21 entered (market +297.4, adjustments -50.0, fees -20.0).
- Timing: later entries on 22 of 29 dates, mean clock shift -2.2 minutes, mean raw credit 0.516 against 0.522 and mean short-strike shift +0.5 points.
- **Concentration.** Without the top 1, 3 and 5 dates the total is +276.6, +52.2 and **-151.6**. By month: July +98.9, August -70.6, September +149.4, October **+305.5**, November -85.4.

**Splitting by the state at V21's entry clock** (the clock-state view): where V03 had *both sides admissible* at V21's clock (a conflict V03 waited out or never resolved) there are 30 dates and **+573.3** (different side +137.3, only V21 +227.4, timing +208.6). Where V03 had already entered before that clock there are 45 dates and **-175.5** (different side +3.2, timing -178.7). In words: in Baseline, V21's gain comes from the dates on which the evolution condition resolves a conflict that C1 left open, partly offset by entering later where V03 had entered earlier.

**Evidence, Conservative.** Total **+29.14**; 40 against 35 dates (p = 0.64). Different side -175.19, only V21 -60.56, timing +264.89. The same split gives **-109.3** on the 30 conflict dates and **+138.5** on the 45 later-entry dates: **the sign of both components reverses** between the scenarios. By month: +100.6, +395.6, -27.5, -358.6, -80.9.

**Veto reasons** (from V21's sealed trace, for the entry V03 took on the dates where the sides differ; Baseline): V03's side was vetoed by EVOLUTION_NOT_MET on 11 dates (+51.9), by EVOLUTION_UNAVAILABLE on 12 (-48.7) and never reached by V21 on 13 (+137.3). Conservative: -138.7, +80.8, -117.3. **Speculation:** EVOLUTION_UNAVAILABLE appears to mark clocks with no previous state to compare (the first clock), which would explain why V21 enters later on most timing dates; the artifacts show the status but not its cause.

**Context from the other pairs** (not requested for a winner; they show the size of single-flip effects).
- V17 vs V03 (persistence k = 2 moves every entry 5 minutes later; 25 same-side-later dates and one side change): Baseline **-123.82**, of which two dates contribute **-216.3**; without them the total is about +92.5. Conservative +79.0. Two dates carry the whole Baseline difference.
- V03 vs V11 (different predictor): Baseline +43.2 (V03 better on 42 dates, V11 on 24, p = 0.04), Conservative **-601.5**. The Conservative sign follows the 22 dates on which only V03 trades (-505.8).

**Reading.** Risk Evolution's Baseline contribution is positive in total but is carried by the conflict-resolution dates and about three dates in the tail (without the top three the total is +52); it is not stable under the stress model, where its two components change sign. Direction selection, taken alone, is indistinguishable from a coin flip. Geometry is not separable.

## 5. D3: credit and transaction cost

Unique executed entries pooled over all six policies (341 distinct date, clock and side combinations), bucketed by the frozen specification's own landmarks. These are descriptive buckets, **not thresholds, and no optimal minimum credit is selected.** Raw credit r: median 0.470, range 0.104 to 0.690 (10th percentile 0.338, 90th 0.600). No sealed entry has r at or above 0.70.

**Baseline** (round trip cost: scenario adjustments about $5.0 plus $2 fee, so $7 per trade for every credit):

| Raw credit bucket | Entries | Stop rate | Stops (adjustment-assisted / market) | Total net | Mean net | Win rate | Market P&L | Adjustments | Friction as % of credit dollars |
|---|---|---|---|---|---|---|---|---|---|
| r < 13/120 (0.108) | 1 | 0% | 0 | +3.4 | +3.44 | 100% | +10.4 | -5.0 | 67.1% |
| 13/120 to 13/48 (0.271) | 9 | 12.5% | 1 (1/0) | +79.3 | +9.91 | 87.5% | +135.3 | -40.0 | 31.1% |
| 13/48 to 0.375 | 53 | 39.6% | 21 (8/13) | -357.1 | -6.74 | 60.4% | +13.9 | -265.0 | 20.9% |
| 0.375 to 0.5 | 150 | 29.3% | 44 (15/29) | +464.6 | +3.10 | 70.7% | +1,514.6 | -750.0 | 15.9% |
| 0.5 and above | 128 | 35.9% | 46 (19/27) | -65.2 | -0.51 | 64.1% | +830.8 | -640.0 | 12.4% |

**Conservative** (adjustments are 20% of the credit or debit plus $0.05 each way, and the fee is $4):

| Raw credit bucket | Entries | Stop rate | Stops (mechanical / adjustment-assisted / market) | Total net | Mean net | Win rate | Market P&L | Adjustments | Friction as % of credit dollars |
|---|---|---|---|---|---|---|---|---|---|
| r < 13/120 | 1 | 100% | 1 (1/0/0) | -16.9 | -16.86 | 0% | +1.1 | -14.0 | 172% |
| 13/120 to 13/48 | 9 | 77.8% | 7 (7/0/0) | -140.7 | -15.63 | 22.2% | +53.8 | -158.5 | 98% |
| 13/48 to 0.375 | 53 | 71.7% | 38 (38/0/0) | -1,202.8 | -22.69 | 28.3% | +208.4 | -1,199.2 | 79% |
| 0.375 to 0.5 | 150 | 68.7% | 103 (0/97/6) | -4,159.8 | -27.73 | 31.3% | +490.8 | -4,050.6 | 70% |
| 0.5 and above | 128 | 69.5% | 89 (0/84/5) | -4,386.4 | -34.27 | 30.5% | +253.7 | -4,128.0 | 64% |

**Evidence.**
- **Baseline.** Stop frequency is not monotone in credit (39.6%, 29.3%, 35.9% across the three large buckets), and the rank correlation between credit and stop is **+0.035**. The credit-to-net correlation is +0.336, which is partly mechanical: a target pays 0.7 of the credit and a stop loses at least the credit, so dollars scale with credit. The lowest large bucket (13/48 to 0.375) is the only one with a clearly worse result (-357.1 on 53 entries, 21% friction).
- **Conservative.** The stress loss is not a structural-credit effect. The 63 entries with r at or below 0.375 (stop already met at the unchanged market value) stopped as mechanical stops 46 times (73%) and lost -1,360 in total; the 278 entries above 0.375 stopped **69%** of the time, almost the same rate, with **97 and 84 stops that the unadjusted market would not have triggered** and -8,546 of net P&L. Friction is $31 to $36 per trade against a mean credit of about $44 to $57, i.e. 64% to 70% of the credit dollars. Market P&L is positive in every bucket (+1,008 pooled over the five buckets) against adjustments of -9,550 and fees of -1,364.
- Per-trade Conservative loss is nearly constant across policies: -28.1 (V21), -29.2 (V06), -30.6 (V01), -31.1 (V11), -31.5 (V17), -32.7 (V03). The total ordering in Conservative therefore largely follows the number of trades.
- The V06 side-change dates do not show a credit effect: V06 chose the lower-credit trade on them (section 3).
- Per-policy bucket tables, stop classes and credit quantiles are in `diagnosis-aggregate.json` (`credit`).

**Speculation.** The Conservative result is an artifact of the frozen friction assumption on five-minute marks, which turns a market value near the stop into a stop. Whether real bid/ask costs are closer to the Baseline ($7) or the Conservative ($31 to $36) scale is not observable here. A credit filter would help only if friction were closer to the Conservative scale, and it has not been tested.

## 6. D4: missing marks

RUN-001 treats a missing mark as unobserved: no carry-forward, so a target or stop that happened inside a gap is invisible, and the first later valid mark decides the exit. 2.1% to 3.6% of scheduled five-minute marks before exit were missing, depending on the policy.

**Baseline, zero-delay** (resolved trades):

| Policy | Resolved | Gap-exposed trades | Exposed total | Exposed win % | Exposed mean hold (min) | Gap-free trades | Gap-free total | Gap-free win % | Gap-free mean hold (min) |
|---|---|---|---|---|---|---|---|---|---|
| V01 | 131 | 45 | +413.1 | 80.0 | 105.0 | 86 | -836.3 | 55.8 | 64.7 |
| V03 | 67 | 18 | +343.0 | 83.3 | 82.2 | 49 | -429.0 | 57.1 | 71.2 |
| V06 | 74 | 22 | +398.0 | 81.8 | 96.8 | 52 | +84.1 | 67.3 | 69.0 |
| V11 | 51 | 19 | +104.8 | 78.9 | 117.6 | 32 | -234.0 | 59.4 | 76.6 |
| V17 | 67 | 18 | +234.4 | 77.8 | 81.1 | 49 | -444.2 | 57.1 | 70.0 |
| V21 | 77 | 23 | +151.1 | 73.9 | 97.8 | 54 | +160.8 | 68.5 | 65.7 |

**Conservative:** gap-exposed totals are small (V01 -249.5, V03 +7.2, V06 +36.2, V11 +43.6, V17 +33.8, V21 -88.2) and gap-free totals carry the loss (-1,631.8 to -3,785.2).

**Evidence.**
- In Baseline, V06 earns **83%** of its total (+398 of +482) on the 22 gap-exposed trades (30% of its trades); V21 earns about half (+151 of +312). For V01, V03, V11 and V17 the gap-exposed trades are positive and the gap-free trades are negative (free -836, -429, -234 and -444); V06 (+84) and V21 (+161) are the only policies whose gap-free trades are positive.
- **Holding time is a confound, not a finding.** Exposed trades are the long ones (mean 81 to 118 minutes against 65 to 77), and long trades are mostly targets. Within the same holding-time stratum the picture is mixed: for V06 the gap-free trades are better or equal above 120 minutes (100% against 78% win; n = 8 and 9), the exposed trades are better at 61 to 120 minutes (n = 4) and 31 to 60 minutes (86% against 73%, n = 7 and 11); the quick-stop stratum (30 minutes or less) is almost all gap-free (V06 17 of 19) and loses (-525). The strata are too small (1 to 32 trades) to say that gaps help.
- **Fills are not unusually favourable.** Target exits fill at a debit of 0.135 to 0.30 times the credit with a median of **0.25 to 0.28** (trigger 0.30), the same for exposed and free trades (V06 0.258 and 0.263, V21 0.258 and 0.268, V03 0.256 and 0.252, V01 0.258 and 0.280). Only 3 of 309 Baseline target fills are at or below 0.15. Stop fills overshoot the 2.00 trigger (median 2.18 to 2.28 times the credit; maximum 2.85 for V06, 2.69 for V21 and 4.59 for V01), which is a five-minute-mark effect that works against the policies.
- **How many hidden stops would erase the positive totals.** Observed stop exits per observed mark are about 1.9% to 2.6% (Baseline). If missing marks behaved like observed ones, the expected number of stops hidden in the gaps is **0.5 to 0.7** per policy (V01 1.6). Illustrative arithmetic, *not a result*: replacing a gap-exposed target by the smallest loss a stop could have caused (debit exactly 2.00 times the credit, net about -100 times the credit minus the fee) costs on average $77 to $83 per trade for V06 and V21, so **about 6 replacements for V06 (of 18 exposed target exits) and about 4 for V21 (of 17)** would remove their Baseline totals. In Conservative the expected hidden stops are 1.2 to 2.0 (V01 3.6) and no total is positive. Replacing all exposed target and deadline exits would put every Baseline total between -1,008 and -2,840; that is a bound on arithmetic, not an estimate.

**Reading.** The positive Baseline totals of V06 and V21 do not rest on abnormally good fills, and the gap-exposed/gap-free contrast is mostly a holding-time effect. They are, however, positive by a margin that four to six hidden stops would remove, which is above the number expected if gaps were ordinary marks. **Speculation:** gaps probably cluster in fast markets, where hidden stops are more likely than the average; the one-minute intrabar diagnostic that RUN-001 deferred is the check that could settle it.

## 7. D5: profit concentration and stability

Own-population results, Baseline, zero-delay (resolved trades; win rate against the break-even rate implied by the average win and loss; drawdown on the adverse cumulative series, which equals the favourable one when nothing is unresolved):

| Policy | Trades | Total | Win rate | Break-even win rate | Margin (pp) | Std. error (pp) | Payoff ratio | Max drawdown | Positive months | Top-5 winners / gross profit | Total without top 5 winners | Total without worst 5 losers |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| V01 | 131 | -423.3 | 64.1% | 67.9% | -3.8 | 4.2 | 0.47 | 1,589 (807.7 favourable) | 3 / 8 | 9.3% | -638.8 | +38.0 |
| V03 | 67 | -86.0 | 64.2% | 65.5% | -1.3 | 5.9 | 0.53 | 332 | 1 / 5 | 16.0% | -310.6 | +328.3 |
| V06 | 74 | **+482.1** | 71.6% | 64.2% | +7.4 | 5.2 | 0.56 | 248 | 3 / 5 | 13.0% | **+265.4** | +835.4 |
| V11 | 51 | -129.2 | 66.7% | 69.1% | -2.4 | 6.6 | 0.45 | 256 | 2 / 4 | 18.6% | -331.7 | +362.9 |
| V17 | 67 | -209.8 | 62.7% | 66.0% | -3.3 | 5.9 | 0.52 | 410 | 1 / 5 | 16.2% | -429.9 | +207.7 |
| V21 | 77 | **+311.9** | 70.1% | 65.8% | +4.3 | 5.2 | 0.52 | 320 | 2 / 5 | 12.6% | **+92.4** | +735.3 |

**Conservative:** every policy loses in every month it trades (0 of 4 to 8 months positive); the average win is $17.7 to $21.5 against an average loss of $49.4 to $55.0 (payoff ratio 0.36 to 0.42), a win rate of 27.5% to 32.4% against a break-even of 70.4% to 73.6%, and a maximum drawdown within $25 of the final loss.

**Evidence.**
- **Trade level.** Profit is not concentrated in a few trades: the top five winners are 9.3% to 18.6% of gross profit, and V06 and V21 stay positive without them (+265 and +92). For V06 and V21 the largest winners are $42 to $46 (a target pays 70% of the credit) and the largest losses are $72 (V06) and $104 (V21).
- **Date and month level.** The V06-minus-V03 gap sits on five dates (section 3). V06's August and September are +230.6 and +265.6, together 103% of its total, with July +11.2, October -15.1 and November -10.2. V21's September and October (+290.8, +267.2) are 179% of its total, with July -39.3, August -102.1 and November -104.6. V03 is positive only in September (+141.4). October is the month that separates the policies (V21 +267.2, V11 -256.2, V06 -15.1, V03 -38.4).
- **Win rate against break-even.** V06's margin is +7.4 points on a standard error of 5.2 (1.4 errors); V21's is +4.3 (0.8 errors). The four other policies are 1.3 to 3.8 points below break-even. These are not significant, and the break-even itself is estimated from the same trades.
- **Drawdowns.** V06 248 (late July to early August) and V21 320 (August) fall in the first half of the sample; they are no deeper than V03's (332) and shallower than V17's (410). V06 and V03 reach their trough on the same date, so their drawdowns are not independent.
- **Side.** V06: CCS +339.6 (33 trades), PCS +142.5 (41). V21: PCS +381.5 (31 trades, 80.6% win), CCS -69.7 (46). V03 and V17: both sides near zero or negative. The side that carries the result differs between V06 and V21.
- **By conflict wait count and entry clock** (Baseline; `by_conflict_wait` and `by_entry_clock` in the aggregate): V06's profit is spread over no-wait (+109.7), one wait (+91.4) and two or more waits (+281.1). V21 trades mostly with no wait (65 of 77 trades, +254.3). Entries between 10:15 and 10:29 are profitable for V03, V06, V11 and V17 (+282.7, +298.5, +203.0, +362.0; 7 to 13 trades each, stop rates 0% to 9%) and entries between 10:30 and 10:59 are negative for all but V21 (V21 14 trades +237.5). These four policies share most of their trades (49 identical trades for V03 and V06 alone), so this is not four independent observations.

**Reading.** Trade-level concentration is low; the dependence is on a few dates for the V06-V03 gap and on two months each for V06 and V21. Over 79 dates, with a standard error of about five points on the win rate, the sample cannot separate these policies from the break-even.

## 8. D6: mechanisms, limitations and testable hypotheses

### What the evidence supports (stated once, without recommendation)

1. In Baseline, V06 and V21 are the only two positive totals, but their margins are +482 and +312 on a cost of $7 per trade, and each is within reach of a few outcome flips ($100 to $118 each).
2. V06's advantage over V03 is concentrated: five side-change dates give 97% of it. V21's is spread over more dates and has two regimes (conflict resolution +573, later entry -175) that both reverse in Conservative.
3. Credit, within the observed range, does not predict stop frequency in either scenario; Conservative losses are driven by the friction assumption (64% to 70% of credit), not by low credit.
4. Gap exposure does not look like favourable fill modeling; it is mostly a holding-time effect. Four to six hidden stops would remove the V06 and V21 Baseline totals, compared with 0.5 to 0.7 expected if gaps are ordinary marks.
5. The Conservative per-trade loss is $28 to $33 for every policy, so its totals largely follow trade counts.

### Plausible mechanisms (speculation)

- **M1.** When both sides pass AD1 at the same clock, the C1 wait may cost more than it saves (a later entry in a moved market), and the stricter NS2 and the evolution gates may help mainly by removing a conflict, not by better side selection.
- **M2.** V03's eventual side after a wait may be systematically the wrong one (the side that was still admissible after the first clock's move), which would show up as V06 choosing the other.
- **M3.** The Conservative scenario's stop inflation on five-minute marks may convert normal noise into stops, so every policy loses about the same per trade.

### Testable hypotheses for future, separately authorized experiments

Each needs new authorization, and none can be run on RUN-001 alone.

| ID | Hypothesis | What would test it | What would refute it |
|---|---|---|---|
| H1 | At a clock where both sides are admissible, the side kept by the NS2 gate has a higher target rate than the side V03 takes after waiting | Fix the rule in advance and evaluate it on dates not used here (new dates need owner authorization), counting side-change dates only | Outcome flips close to 50/50 on the new dates |
| H2 | The C1 wait has a cost independent of side | Price, on the same dates, the entry V03 would have taken at the first conflict clock on each side against the entry after the wait | Equal expected P&L before and after the wait |
| H3 | The evolution gate's value comes from conflict resolution and depends on the friction scale | Repeat the clock-state split on new dates and under a third, independently justified friction model | Same sign in both scenarios and on new dates |
| H4 | The Conservative loss is mostly friction on five-minute marks | Replace model mid prices with quote-based fills, or re-run with one-minute marks, on data the owner authorizes | Losses unchanged with tighter marks |
| H5 | Gap-exposed targets hide stops | The deferred intrabar diagnostic on the gap-exposed target exits of RUN-001 (115 policy-level rows in Baseline) | No stop-level excursion inside the gaps |
| H6 | A five-minute entry shift (persistence) changes P&L only through a few stop/target flips | Compare the same entries at 10:00, 10:05 and 10:10 on all dates, reporting the flip count | A shift effect spread over many dates |

### Limitations

- One run, one period (79 sealed dates, July to November 2026), one set of frozen rules and one pricer. Prices are model prices, not quotes.
- The diagnostic categories and 32 sign tests were chosen after seeing the results, on the pairs the directive named; they are unadjusted and exploratory.
- Daily outcomes are not independent (overlapping market regimes, the same dates shared by every policy), so the standard errors above are optimistic.
- Entry geometry follows clock and side and cannot be separated from timing and direction here.
- V11 has a different support (84 dates); its pair uses the 79 shared dates. V01 covers 132 dates and is not on common support in the single-policy tables.
- Delayed-fill results (mostly unresolved) were not diagnosed. Unresolved rows were excluded from resolved statistics, never imputed.
- Drawdown peak and trough dates and months appear in the aggregate file; per-date and per-trade P&L do not.

## 9. What this does not change

Original RUN-001 files are unmodified. S4 verdicts stand. No variant is selected or ranked. IR013 and IR014-B are not started. Nothing was merged into `main`. Further work (including any of H1 to H6) needs separate authorization.
