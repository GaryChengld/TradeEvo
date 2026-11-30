# A001 — Baseline analysis of version 1

All P&L figures are per one-lot spread, in dollars, on model prices (not real fills). Numbers are engine metrics
from the run unless marked *(computed)*: those were computed from the run's `details.trades` and
`details.trace`, as described next to them.

## 1. Metadata

- Analysis ID: A001
- Strategy ID: `odte-spx-credit-spread`
- Strategy Version: 1
- Strategy Hash: `8d4c8fcda2d75ab61d3eb9efd2d19153bed64e6918e2036e73c2c278b0c6244b`
- Run ID: `20261130-013644-fd1ec3ed`
  (`C:\Workspaces\sharedData\ODTE-SPX\backtest-results\20261130-013644-fd1ec3ed.json`)
- Baseline Run ID: `20261129-080017-fc70c966` (the same entries with the earlier exits, takeProfitFraction 0.30
  and stopLossMultiple 3.0). There is no earlier analysis.
- Dataset: `rawdata` (`C:\Workspaces\sharedData\ODTE-SPX\rawdata`)
- Dataset Hash: `cd4d8831d7be397909a5a3802888d7a90ee6701cdd4b8b56faea6c1734e00291`
- Backtest Period: 2026-04-01 to 2026-11-24
- Engine Version / Commit: 0.1.0-SNAPSHOT, `f76ef0a`, **dirty** (uncommitted changes, so the run cannot be
  rebuilt from a commit)
- Pricing Model: black-scholes, ivMultiplier 0.42, vixRef 20, multiplier 0.35–1.0, timeSlope 0.35, putSkew 0.23;
  slippage 0.05 per fill, commission 0
- Analysis Date: 2026-11-29
- Analyst / LLM Model: Claude Opus 5.5 (`claude-opus-5-5`)
- Previous Analysis IDs: none

## 2. Executive Summary

### Overall Assessment

Version 1 broke even: 110 trades, 69.1% wins, net +6, profit factor 1.00. The win rate equals the break-even win
rate for its payoff (average loss 94 / (average win 42 + average loss 94) = 69.1%). There is no evidence of an
edge, and no evidence of a structural loss either.

The result rests on weak foundations. The largest loss (−307) comes from a bad VIX print, model prices run about
1.7× real fills, and the rule effects that look promising reverse between the first and second half of the
period. The first job is to fix the data, not to tune the rules.

### Key Strengths

- No unresolved, late or settled trades. Every trade ended by take-profit or stop-loss, and every step could be
  priced.
- Only 1 of 110 trades was breached (SPX through the short strike while the trade was open).
- The engine is deterministic and the run carries its hashes, so later runs can be compared exactly.

### Key Weaknesses

- **Bad VIX prints are accepted** (D001). Nine 5-minute VIX values such as 154, 568 and 1.0 passed as `VALID`.
  Two trades were decided by them.
- **The payoff needs a 69% win rate.** The stop-loss at 2× credit exits 30 of its 34 losers while the short
  strike is still out of the money at exitBy (D002).
- **Prices are unreliable** (D003). The model is 1.71× the real fill on the user's 20 real trades.
- **Rule evidence is not stable** (D004). The wall rules, score ≥ 6 and positive gamma all reverse sign between
  April–August and September–November.
- **Results depend on the period** (D005). April–August lost 756 and September–November made 761; June alone
  lost 805.

### Primary Research Priority

Make VIX validation reject impossible values, then re-run version 1 as the new baseline (E001). Every later
comparison depends on it.

## 3. Data Quality & Reliability

### Dataset Coverage

- Expected Trading Days: 165 (NYSE days from 2026-04-01 to 2026-11-24)
- Available Trading Days: 148 (data files)
- Valid Trading Days: 146
- Missing Trading Days: 17 (no file). The engine reports 90 missing dates because weekends and holidays have no
  `{"session":"closed"}` file.
- Skipped Trading Days: 2 (2026-04-01 and 04-02, out-of-order `other_indexes_history` times)

### Data Quality Issues

Counts are evaluation steps (one every 5 minutes), from `details.dataQuality` and the trace.

- Missing SPX: 0 steps.
- Missing / Stale VIX: 237 missing, 44 stale, 8 invalid. **Plus 9 steps with impossible values marked VALID**
  *(computed: a one-step jump of more than 15% that reverses at the next step)*:

  | Date | Time | VIX before | VIX | VIX after | Effect |
  |---|---|---|---|---|---|
  | 04-06 | 13:45 | 24.32 | 103.0 | 24.22 | no trade open |
  | 04-09 | 13:20 | 19.92 | 568.0 | 19.80 | no trade open |
  | 05-04 | 10:30 | 17.49 | 1.0 | 17.21 | **closed a put at TAKE_PROFIT, +46** |
  | 06-08 | 12:00 | 18.35 | 493.0 | 18.33 | entry step, score below threshold |
  | 06-15 | 15:30 | 16.13 | 372.0 | 16.12 | outside the entry window |
  | 06-23 | 10:25 | 19.49 | 154.0 | 19.13 | **closed a put at STOP_LOSS, −307** |
  | 06-25 | 10:05 | 18.80 | 550.0 | 19.70 | entry step, data insufficient anyway |
  | 06-29 | 11:00 | 18.41 | 75.0 | 18.52 | no trade open |
  | 08-13 | 14:45 | 14.70 | 209.0 | 14.66 | no trade open |

  The same scan of SPX finds no such spikes.
- Missing / Stale ADD: 237 missing, 44 stale (the same steps as VIX: both come from `other_indexes_history`).
- Missing GEX: walls missing on 770 steps; 11 days have no walls at all. `gammaRegime` was missing on 671 of the
  2,850 entry steps.
- Invalid Pricing: 0 steps.
- Unresolved Trades: 0.

### Known Limitations

- Pricing is a model calibrated on 2026-11-02 to 11-19 quotes. On the 20 real trades (April–July) the model price
  is a median 1.71× the real fill (range 0.20–2.46).
- The candle timestamp convention is unconfirmed; the `t ≤ T − 5` rule delays data by 5 minutes on about half the
  days.
- 110 trades, at most one per day.
- The engine was dirty when the run was made.
- This analysis looked at the 09-01 to 11-24 holdout. Hypotheses formed here cannot be validated on it (see 11).

### Reliability Assessment

- Data Reliability: **MEDIUM.** SPX is clean, but VIX has impossible values that pass validation and decided 2 of
  110 trades, and walls are missing on 11 days.
- Pricing Reliability: **LOW.** Model credits and marks are about 1.7× real on the real trades available, and the
  calibration period sits inside the holdout. Read P&L only as a comparison between runs with the same pricing.
- Statistical Confidence: **LOW.** Profit factor 1.00 on 110 trades cannot be told apart from zero edge, and the
  segment effects flip between periods.

## 4. Performance Analysis

### Overall Performance

The baseline is run `20261129-080017-fc70c966`: the same 110 entries with takeProfitFraction 0.30 and
stopLossMultiple 3.0.

| Metric | Current | Baseline | Change |
|--------|---------|----------|--------|
| Trading Days | 146 | 146 | 0 |
| Total Trades | 110 (48 call, 62 put) | 110 | 0 |
| Win Rate | 69.1% | 81.8% | −12.7 pt |
| Net P&L | +6 | +401 | −396 |
| Expectancy | +0.05 | +3.65 | −3.60 |
| Profit Factor | 1.00 | 1.13 | −0.13 |
| Average Win | +42.3 | +39.6 | +2.7 |
| Average Loss | −94.4 | −158.2 | +63.8 |
| Max Drawdown | 1,385 | 1,519 | −134 |
| Max Losing Streak | 4 | 3 | +1 |
| Average Holding Time | 87 min | 95 min | −8 min |
| Short Strike Breach Rate | 0.9% (1 trade) | — | — |
| Unresolved Trades | 0 | 0 | 0 |

The exit change was one decision, not an experiment, and it changed two parameters at once (see D002).

### CALL vs PUT

| Side | Trades | Win rate | Net | Expectancy | Profit factor | Stop-losses |
|---|---|---|---|---|---|---|
| CALL | 48 | 67% | +12 | +0.2 | 1.01 | 16 |
| PUT | 62 | 71% | −6 | −0.1 | 1.00 | 18 |

No direction bias. SPX rose from about 6,770 to 7,150 over the period, and puts were taken more often (62 against
48) without doing better.

### Performance by Time Segment

By entry time. The entry window is 10:00–15:00, so the first segment starts at 10:00 and the last one is empty.

| Entry | Trades | Win rate | Net | Expectancy | Profit factor |
|---|---|---|---|---|---|
| 10:00–10:30 | 85 | 71% | +252 | +3.0 | 1.11 |
| 10:30–12:00 | 15 | 73% | +62 | +4.1 | 1.16 |
| 12:00–13:30 | 8 | 50% | −157 | −19.7 | 0.50 |
| 13:30–15:00 | 2 | 50% | −151 | −75.7 | 0.20 |
| 15:00–16:00 | 0 | — | — | — | — |

58 trades opened at exactly 10:00, the first step (expectancy −3.5; later entries +4.0). The afternoon samples are
too small to judge.

### Performance by VIX Regime

| VIX at entry | Trades | Win rate | Net | Expectancy |
|---|---|---|---|---|
| < 15 | 8 | 75% | +102 | +12.8 |
| 15–20 | 93 | 68% | −234 | −2.5 |
| 20–25 | 7 | 71% | +43 | +6.1 |
| ≥ 25 | 2 | 100% | +94 | +46.9 |

85% of trades sit in one VIX bucket, so this split says little.

### Performance by Entry Score

The score of the side taken.

| Score | Trades | Win rate | Net | Expectancy | Profit factor |
|---|---|---|---|---|---|
| 5 | 74 | 68% | −261 | −3.5 | 0.89 |
| 6 | 34 | 74% | +290 | +8.5 | 1.40 |
| 7 | 2 | 50% | −24 | −11.8 | 0.61 |

Score 6 looks better over the full period, but not in the second half (D004). All 36 trades with score ≥ 6 had
the wall rule TRUE, so this is the same evidence as the wall rule, not separate support.

### Performance by Exit Reason

| Reason | Trades | Average P&L | Median hold |
|---|---|---|---|
| TAKE_PROFIT | 76 | +42.3 | 80 min |
| STOP_LOSS | 34 | −94.4 | 30 min |
| CLOSE_RULE, TIME, TIME_LATE, SETTLED_AT_CLOSE, UNRESOLVED | 0 | — | — |

Every trade ends at a price limit well before exitBy. With a 0.05 slippage per fill, the round trip costs $10, a
quarter of the average win.

## 5. Entry Quality Analysis

### Underlying Price Movement

*(computed from `details.trades`; EM is the expected move from entry to the close.)*

- Maximum adverse movement (SPX toward the short strike while open): median 0.21 EM, 90th percentile 0.45 EM.
  Take-profit trades 0.10, stop-loss trades 0.37.
- Maximum favorable movement: median MFE $44, against a median MAE of $26.
- Short strike breach rate: 1 of 110.
- Distance from the short strike at exitBy: median 0.74 EM. 20 trades were within 0.25 EM, and 6 were through the
  strike.
- Fixed-horizon movement toward the short strike *(computed from trace SPX, in EM at entry)*:

  | After entry | Median | Share moving toward the strike | Stop-loss trades | Take-profit trades |
  |---|---|---|---|---|
  | 30 min | −0.02 | 46% | +0.12 | −0.05 |
  | 60 min | −0.02 | 47% | +0.14 | −0.07 |
  | 120 min | −0.05 | 44% | +0.26 | −0.17 |

  The entries have no directional edge: SPX moves toward the short strike about as often as away from it. The
  strategy earns, when it does, from time decay at a distance.

### Entry Timing

Entries cluster at the open of the window. 58 trades opened at 10:00 and 72 by 10:05, because the score usually
reaches 5 at the first step. The 10:00 entries did worse than later ones (−3.5 against +4.0 per trade), on samples
too small to act on (D006).

### Missed Opportunities

- 36 of 146 days had no trade. On 25 of them the score never reached the threshold, and on 29 of the 36 the best
  score was 4. On the other 11 the walls were missing all day, so entry was blocked as data-insufficient.
- Of the 2,850 entry-eligible steps, 704 were blocked as data-insufficient: 483 for walls only and 183 for VIX,
  ADD and walls together.
- The user's real trades: 20 days in the comparison. The strategy entered on 2 of them, on the same side once
  (04-20 CALL). It rejected 16 below the threshold and 2 for missing walls. The real trades on those days netted
  −365, so this is no evidence that the threshold rejects profitable trades.

## 6. Rule Effectiveness Analysis

Step counts are the 2,850 entry-eligible steps *(computed: flat, inside the window, not blocked by the daily
limit)*. Trade counts are the side's own trades: call rules against the 48 call trades, put rules against the 62
put trades, positive-gamma against all 110.

| Rule | Weight | TRUE / FALSE / UNKNOWN steps | Match | Trades TRUE / not TRUE | Win TRUE / not | Expectancy TRUE / not | Assessment |
|---|---|---|---|---|---|---|---|
| `call-below-vwap` | 2 | 1296 / 1554 / 0 | 45% | 42 / 6 | 64% / 83% | −3.5 / +26.7 | INCONCLUSIVE |
| `call-up-exhaustion` | 2 | 211 / 2456 / 183 | 7% | 2 / 46 | 100% / 65% | +46.6 / −1.8 | INCONCLUSIVE |
| `call-vix-rising` | 1 | 1042 / 1588 / 220 | 37% | 37 / 11 | 65% / 73% | −2.7 / +10.1 | INCONCLUSIVE |
| `call-add-weak` | 1 | 1105 / 1529 / 216 | 39% | 31 / 17 | 68% / 65% | −0.3 / +1.3 | NEUTRAL |
| `call-short-above-wall` | 2 | 317 / 1828 / 705 | 11% | 29 / 19 | 72% / 58% | +10.3 / −15.2 | INCONCLUSIVE |
| `put-above-vwap` | 2 | 1554 / 1296 / 0 | 55% | 59 / 3 | 73% / 33% | +3.3 / −67.3 | INCONCLUSIVE |
| `put-down-exhaustion` | 2 | 112 / 2500 / 238 | 4% | 5 / 57 | 60% / 72% | −25.6 / +2.1 | INCONCLUSIVE |
| `put-vix-falling` | 1 | 1552 / 1078 / 220 | 54% | 44 / 18 | 66% / 83% | −6.6 / +15.9 | INCONCLUSIVE |
| `put-add-strong` | 1 | 1529 / 1105 / 216 | 54% | 42 / 20 | 64% / 85% | −4.7 / +9.5 | INCONCLUSIVE |
| `put-short-below-wall` | 2 | 337 / 1808 / 705 | 12% | 42 / 20 | 79% / 55% | +7.7 / −16.5 | INCONCLUSIVE |
| `positive-gamma` | 1 | 881 / 1298 / 671 | 31% | 76 / 34 | 63% / 82% | −5.3 / +12.0 | INCONCLUSIVE |

Observations:

- **The VWAP rules pick the direction.** `call-below-vwap` and `put-above-vwap` are exact complements, so each
  step gives 2 points to exactly one side. 42 of 48 call trades and 59 of 62 put trades had their VWAP rule TRUE,
  and the "not TRUE" groups (6 and 3 trades) are too small to judge.
- **The exhaustion rules almost never fire** (7% and 4% of steps, 2 and 5 trades). At weight 2 they have no
  measurable effect in this sample.
- **The confirmation rules lean negative.** On the put side, trades with VIX falling or ADD positive did worse
  than without them (−6.6 vs +15.9, −4.7 vs +9.5). On the call side, VIX rising leans the same way and ADD is
  flat. This is the opposite of the rules' intent, but the samples behind the "not TRUE" groups are 11–20 trades.
- **The wall rules look like the strongest separators** over the full period (+10.3 vs −15.2 and +7.7 vs −16.5),
  but the effect does not hold in both halves:

  | Period | Wall TRUE | Wall not TRUE | Score 5 | Score ≥ 6 | Gamma TRUE | Gamma not TRUE |
  |---|---|---|---|---|---|---|
  | 04-01 to 08-31 | 36 trades, +1.2 | 32 trades, −24.9 | 49, −19.6 | 19, +10.8 | 55, −9.6 | 13, −17.7 |
  | 09-01 to 11-24 | 35 trades, +16.6 | 7 trades, +25.6 | 25, +28.0 | 17, +3.6 | 21, +5.8 | 21, +30.4 |

  (Both sides together; values are expectancy per trade.) The wall rule and score ≥ 6 help in the first half and
  not in the second; positive gamma reverses the other way.
- **Possible redundancy.** Within each side the TRUE results are only moderately correlated (|φ| ≤ 0.35). The
  wall rules are negatively correlated with the VWAP, VIX and ADD rules (φ −0.29 to −0.35): when the market leans
  the way the score wants, the short strike is less often beyond the wall.
- None of these is a contribution. The next step for a rule question is an ablation run on the development period.

## 7. Loss Analysis

### Loss Distribution

- 34 losses, all stop-losses, average −94, median hold 30 minutes. The largest is −307, which is fabricated (see
  06-23 below). The next largest is −190.
- By month *(computed)*:

  | Month | Trades | Win rate | Net | Expectancy |
  |---|---|---|---|---|
  | 2026-04 | 9 | 78% | +140 | +15.6 |
  | 2026-05 | 15 | 53% | −230 | −15.4 |
  | 2026-06 | 15 | 47% | −805 | −53.7 |
  | 2026-07 | 14 | 64% | −34 | −2.4 |
  | 2026-08 | 15 | 73% | +174 | +11.6 |
  | 2026-09 | 16 | 75% | +138 | +8.6 |
  | 2026-10 | 20 | 80% | +356 | +17.8 |
  | 2026-11 | 6 | 100% | +268 | +44.6 |

- By direction: 16 call and 18 put losses, in proportion to the trade counts.
- By time: the 10 entries after 12:00 lost 308 together, and 5 of them stopped out.
- By score: 25 of 34 losses had score 5.

### Representative Losing Trades

Trade ID is `date/side/entry time`.

**2026-06-23/PUT/10:00** (−307, the largest loss)
- Entry: score 5 (`put-above-vwap`, `put-vix-falling`, `put-short-below-wall`), VIX 19.57, short 7325, fill 0.60.
- After entry: SPX rose from 7,399 to 7,420 and the mark fell from 0.48 to 0.30 by 10:20, close to take-profit
  (0.15).
- Exit: STOP_LOSS at 10:25, mark 3.62. The VIX value at that step is 154.0, between 19.49 and 19.13. SPX never
  moved toward the strike (maximum adverse move 0.00 EM).
- Problem: a bad data point closed a winning trade at a large loss. Its real outcome is unknown until the run is
  repeated with the bad print rejected (D001).

**2026-07-02/PUT/10:05** (−129)
- Entry: score 5 (`put-above-vwap`, `put-vix-falling`, `put-add-strong`, `positive-gamma`), VIX 15.88, short 7485,
  fill 0.62. The 10:00 step was blocked as VIX invalid.
- After entry: SPX fell 28 points in 25 minutes (7,536 to 7,508).
- Exit: STOP_LOSS at 10:30, mark 1.81. By exitBy SPX was through the short strike (−0.35 EM).
- Problem: a real adverse move. Here the stop limited the loss: holding would have lost more.

**2026-06-01/CALL/10:00** (−171)
- Entry: score 5 (`call-below-vwap`, `call-vix-rising`, `call-add-weak`, `positive-gamma`), VIX 16.14, short 7620.
- After entry: SPX rallied 0.61 EM toward the strike over three and a half hours.
- Exit: STOP_LOSS at 13:45; at exitBy SPX was 0.18 EM from the strike.
- Problem: the call was entered below VWAP, with bearish confirmation, on a day that trended up. The score's
  short-term confirmation did not anticipate the trend.

**2026-06-17/CALL/14:05** (−190)
- Entry: score 5, VIX 16.79, short 7485. SPX had dropped 55 points in the 5 minutes before entry (7,517 to 7,463),
  which turned `call-below-vwap` TRUE.
- After entry: SPX rebounded 15 points.
- Exit: STOP_LOSS at 14:10, 5 minutes after entry, mark 2.34. At exitBy SPX was 1.77 EM below the strike.
- Problem: an afternoon entry right after a sharp drop. Less time is left, so the mark reacts strongly to a small
  rebound, and the stop fired on a move that later reversed.

## 8. Winning Trade Analysis

- The 76 winners are trades where SPX did not come toward the strike: maximum adverse move median 0.10 EM, and
  SPX moved away at every horizon (−0.05, −0.07 and −0.17 EM at 30, 60 and 120 minutes).
- No entry feature separates winners from losers consistently. The candidates (wall rules, score ≥ 6, VIX
  < 15 or ≥ 20, and the absence of confirmation rules) either reverse between periods or rest on fewer than 20
  trades.
- The median win takes 80 minutes to reach 75% of the credit, against 30 minutes for a stop.
- One winner is fabricated: 2026-05-04/PUT/10:20 closed at TAKE_PROFIT (+46) on a VIX print of 1.0.

## 9. Diagnosis

### Diagnosis D001 — Impossible VIX values pass as valid

- Category: DATA_QUALITY
- Severity: HIGH
- Status: SUPPORTED
- Confidence: HIGH

#### Observation

Nine 5-minute VIX values between 75 and 568, and one of 1.0, sit between normal neighbors and were marked `VALID`.
Two of them decided trades.

#### Evidence

- Run ID: `20261130-013644-fd1ec3ed`
- Relevant Metrics: `details.dataQuality.vix` shows 8 INVALID, which does not include these 9.
- Sample Size: 9 steps on 9 days.
- Supporting Trade IDs: 2026-06-23/PUT/10:00 (STOP_LOSS −307 at the 154.0 print), 2026-05-04/PUT/10:20
  (TAKE_PROFIT +46 at the 1.0 print).
- Supporting Evaluation Traces: the steps in the table in section 3.

#### Hypothesis

The VIX check only rejects missing or non-positive values, not implausible ones. The pricer then marks the spread
at that VIX, so one bad point can trigger either exit.

#### Alternative Explanations

- The raw files hold the bad values, so the source feed is at fault. But the strategy still has to reject them.
- A real VIX spike. Not plausible: each one reverts within 5 minutes, and SPX shows no matching move.

#### Impact

Net P&L moves by roughly +260 to +350 once the two trades are re-decided (−307 removed; +46 removed; the
06-23 put was 0.15 from take-profit). The maximum loss falls from 307 to 190. The scores at the 9 steps change
slightly, which could also move an entry.

#### Verification Method

E001: reject VIX points that are implausible against the last valid point (no look-ahead), re-run v1, and
confirm that only the affected steps and trades change.

#### Related Historical Experiments

None.

### Diagnosis D002 — The 2× stop exits trades that would have recovered

- Category: EXIT_LOGIC
- Severity: HIGH
- Status: SUPPORTED
- Confidence: MEDIUM

#### Observation

The current exits need a 69.1% win rate to break even, and the strategy wins exactly 69.1%. Most stop-losses
leave while the short strike is still safe.

#### Evidence

- Runs: `20261130-013644-fd1ec3ed` (TP 0.25, SL 2.0) against `20261129-080017-fc70c966` (TP 0.30, SL 3.0), with
  the same 110 entries.
- 30 of 34 stop-loss trades had the short strike out of the money at exitBy; 13 were more than 0.5 EM away
  *(computed from `exitByDistanceEm`)*.
- 14 trades that took profit under the old exits stop out under the new ones. Those 14 made +521 before and lose
  −1,052 now, a swing of −1,573. The other 96 have the same exit reason in both runs.
- Stop-losses happen fast (median 30 minutes), and stop-loss trades had moved only +0.12 EM toward the strike
  after 30 minutes.

#### Hypothesis

At delta 0.10 the model mark is very sensitive to small SPX moves and to VIX, so the spread often doubles on noise
that later reverses. A 2× stop turns those swings into losses.

#### Alternative Explanations

- The comparison changed two parameters. Some of the 14 flips may come from the lower take-profit level (0.25
  instead of 0.30) and not from the stop.
- The model mark is too reactive (D003). With real prices, the spread may double less often.
- A wider stop adds tail risk: the old exits' average loss was −158. The 3.0 run won more over this period, but a
  single trend day could take back many wins.
- Hindsight: "still out of the money at exitBy" is only known after the fact.

#### Impact

Up to the +396 gap between the two runs, which is the whole of the old run's profit.

#### Verification Method

Vary only `stopLossMultiple` (2.0, 2.5, 3.0), with `takeProfitFraction` fixed at 0.25, on 04-01 to 08-31 after
E001. Compare expectancy, maximum loss, drawdown and the worst losing week.

#### Related Historical Experiments

The change from 0.30/3.0 to 0.25/2.0 on 2026-11-29 was the user's decision, not a tested hypothesis.

### Diagnosis D003 — Model prices are about 1.7× real fills

- Category: PRICING_MODEL
- Severity: HIGH
- Status: SUSPECTED
- Confidence: MEDIUM

#### Observation

At the strikes and times of the user's 20 real trades, the model price is a median 1.71× the real fill (range
0.20–2.46).

#### Evidence

- Run ID: `20261130-013644-fd1ec3ed`, `details.realTrades`.
- Sample Size: 20 trades, April–July.

#### Hypothesis

The pricing model was calibrated on 2026-11-02 to 11-19 quotes and overstates premiums in April–July. The model's
credits at delta 0.10 (median 0.64) would then be closer to 0.35–0.40 in reality, and every stop and target level
moves with them.

#### Alternative Explanations

- Real fills are at the bid side while the model is close to mid.
- The real trades are a selected sample (the user's own choices of strike and time).
- The ratio varies widely (0.20–2.46), so one bad point can dominate a mean. The median is used here.

#### Impact

P&L levels, the credit filter (104 of 110 entries are below `minCredit` 0.75) and the exit triggers are all in
model units. Comparisons between runs stay valid only while the pricing is unchanged.

#### Verification Method

Collect real 0DTE quotes for April–August days, or more real fills, and re-measure the model-to-real ratio by
month. No strategy change.

#### Related Historical Experiments

The pricing calibration (`ivMultiplier` 0.65, then 0.42 with plan B) used 2026-11-02 to 11-19 quotes.

### Diagnosis D004 — Rule effects reverse between periods

- Category: RULE_WEIGHT
- Severity: MEDIUM
- Status: INCONCLUSIVE
- Confidence: LOW

#### Observation

The wall rules and score ≥ 6 separate good from bad trades in April–August, but not in September–November.
Positive gamma does the reverse.

#### Evidence

The period table in section 6: 68 trades in the first half and 42 in the second. All 36 trades with score ≥ 6 had
the wall rule TRUE.

#### Hypothesis

None yet. The effects are as large as the noise at these sample sizes.

#### Alternative Explanations

- The rules matter in some regimes only (D005).
- Pure noise: about 35–50 trades per group.

#### Impact

Unknown. Changing the weights on this evidence risks fitting noise.

#### Verification Method

Ablation runs for the wall rules and positive gamma on the development period, judged on data after 2026-11-24.
The 09-01 to 11-24 holdout has been seen in this analysis, so it cannot judge them.

#### Related Historical Experiments

None.

### Diagnosis D005 — Results depend on the period

- Category: MARKET_REGIME
- Severity: MEDIUM
- Status: SUSPECTED
- Confidence: LOW

#### Observation

April–August: 68 trades, 62% wins, −756. September–November: 42 trades, 81% wins, +761. June alone: −805.

#### Evidence

The monthly table in section 7.

#### Hypothesis

Trend days hurt a short-premium strategy that enters early on short-term confirmation. The facts measure position
against VWAP and the open, not the day's trend or realized volatility, so the score cannot tell trend days apart.

#### Alternative Explanations

- The pricing model fits the later months better (it was calibrated in November), so the second half may only
  look better.
- Chance.

#### Impact

Large: the full-period result is the sum of a losing half and a winning half.

#### Verification Method

Add descriptive facts (for example realized range by 10:00 and the opening trend) to the trace without scoring
them, and compare their distribution on losing and winning days. Only then propose a rule.

#### Related Historical Experiments

None.

### Diagnosis D006 — Entries crowd at 10:00

- Category: ENTRY_TIMING
- Severity: LOW
- Status: SUSPECTED
- Confidence: LOW

#### Observation

58 of 110 trades opened at 10:00, the first step of the window, with expectancy −3.5 against +4.0 for later
entries.

#### Hypothesis

The score often reaches 5 as soon as the window opens, on signals formed in the first 30 minutes, which are the
noisiest.

#### Alternative Explanations

The gap is 7.5 per trade on 58 against 52 trades, within noise.

#### Verification Method

`entryStart` 10:30, everything else unchanged, on the development period.

## 10. Improvement Candidates

### Candidate C001 — Reject implausible VIX values

- Related Diagnosis: D001
- Priority: 1
- Hypothesis: Rejecting impossible VIX prints removes the two fabricated exits and changes nothing else.
- Proposed Change: Mark a VIX point INVALID when it is outside a plausible range (for example 5–150) or differs
  from the last valid point by more than a set fraction (for example 50%). Only earlier points are used, so there
  is no look-ahead. Make the fraction a setting.
- Expected Benefit: Correct exits on 06-23 and 05-04, and a trustworthy baseline.
- Potential Risk: In a real volatility shock the check could reject a true jump. With a position open that blocks
  the stop. Accept the new level after it persists for 2 steps.
- Parameters Affected: a new setting, for example `maxVixStepChange`.
- Required Data: none.
- Implementation Effort: small (the VIX quality check in `MarketView` or `DayData`, tests, re-run).
- Verification Method: E001.
- Acceptance Criteria: exactly the 9 listed steps become INVALID; trades other than 06-23 and 05-04 are unchanged,
  unless a score at one of the 9 steps moves an entry, which is then listed and explained.
- Rejection Criteria: any other step or trade changes without a bad print behind it.

### Candidate C002 — Test the stop-loss level alone

- Related Diagnosis: D002
- Priority: 2. This needs the user's decision, because the user chose the 2.0 stop.
- Hypothesis: A wider stop (2.5 or 3.0) with take-profit fixed at 0.25 raises expectancy without raising the
  maximum loss beyond an agreed limit.
- Proposed Change: `stopLossMultiple` 2.0 → 2.5 and 3.0, as two candidates.
- Expected Benefit: fewer stop-outs on swings that reverse.
- Potential Risk: larger single losses and drawdown on trend days.
- Parameters Affected: `stopLossMultiple`.
- Required Data: none for development; data after 2026-11-24 for validation.
- Implementation Effort: config only.
- Verification Method: development 04-01 to 08-31, validation on new data.
- Acceptance Criteria: higher expectancy in the development period, maximum loss and drawdown within limits the
  user sets, and the same direction in validation.
- Rejection Criteria: expectancy not better, or tail risk beyond the limits.

### Candidate C003 — Wall rule and positive-gamma ablation

- Related Diagnosis: D004
- Priority: 3
- Hypothesis: The wall rules carry real information and positive gamma carries none.
- Proposed Change: one run without each rule (weight 0), everything else unchanged.
- Verification Method: development period, then new data.
- Acceptance / Rejection: the direction must agree in both periods. Otherwise the result is INCONCLUSIVE.

### Candidate C004 — Recheck the pricing model on spring quotes

- Related Diagnosis: D003
- Priority: 3 (data-dependent)
- Proposed Change: none to the strategy. Gather quotes or fills from April–August and re-measure model/real by
  month.

### Candidate C005 — Later window start

- Related Diagnosis: D006
- Priority: 4
- Proposed Change: `entryStart` 10:00 → 10:30.

## 11. Recommended Next Experiment

- Experiment ID: E001 (`experiments/E001-vix-sanity-check.md`)
- Baseline Strategy Version: 1 (run `20261130-013644-fd1ec3ed`)
- Candidate Strategy Version: 2 (version 1 plus the VIX check; no other change)
- Primary Hypothesis: impossible VIX prints decided two trades; rejecting them changes only those trades.
- Proposed Configuration Changes: the new VIX setting only.
- Parameters To Keep Unchanged: everything else in version 1, the pricing model and the dataset.
- Development Period: 2026-04-01 to 11-24 (this is a data fix, so the whole period is used).
- Validation Period: not applicable. The check is verified by its exact list of changed steps.
- Evaluation Metrics: changed steps, changed trades, net P&L, maximum loss.
- Acceptance Criteria: as C001.
- Rejection Criteria: as C001.

Before the run, commit the engine so the manifest has a clean commit (the user decides when to commit). The run
then becomes the baseline for C002 and C003.

The 09-01 to 11-24 holdout has now been looked at, so it can no longer validate hypotheses from this analysis.
Hold back data after 2026-11-24 for validation.

## 12. Historical Research Context

### Previously Tested Hypotheses

None as experiments. Exits were changed from 0.30/3.0 to 0.25/2.0 by decision (run `20261129-080017-fc70c966` →
`20261129-183949-5726dec2`).

### Previously Rejected Changes

None.

### Unresolved Questions

- How large is the model's pricing error by month?
- Is the candle timestamp the start or the end of the bar?
- Would a regime fact separate the losing months?

### Lessons Learned

See `../lessons-learned.md`.

## 13. Final Recommendation

**FIX_DATA_QUALITY**

### Reason

Two of 110 trades, including the largest loss, were decided by impossible VIX values. Every comparison from now
on should start from a baseline without them. Pricing (D003) is the next limit on what the backtest can show, and
the rule questions (D004) need data after 2026-11-24.

### Human Decision

PENDING
