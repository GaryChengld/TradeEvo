# A035 — M021: Dual-baseline Rapid Loss Development & Stop Overshoot

**Human decision: closing APPROVED in principle (user, 2026-12-07).** M021 is **CLOSED — DIAGNOSTIC STUDY**. It is an
observational risk diagnosis, not an experiment: no candidate economic classification (no ADVANTAGE or similar label)
is assigned, no strategy version is produced, the Development Baseline is unchanged (v3 = Official Baseline; v25 =
Development Baseline, UNVALIDATED), E008 stays CLOSED, E022 stays CLOSED — MIXED / INSUFFICIENT REACH, A021 / A022 and
Track B are unchanged. Paper Trading stays DEFERRED.

## 1. Metadata

- **Analysis ID:** A035 (A034 was the last used). **Design:** revision 1, FROZEN
  ([design](../research/M021-rapid-loss-development-stop-overshoot.md), SHA-256
  `84bc2f86b3c5e7c249d9cca897a144f65a9bb90b4d8923fd628b8b2c36cb24d3`), executed under the Standard Research Execution
  Protocol with no STOP.
- **Inputs (verified by full SHA-256 before parsing):** E022 r3 bindings `9e4bb7e2…`, r3 storage manifest `6fb9d14a…`, the
  eight run records (v3 and v25 x four pricing cells), the eight configurations, the 148 raw files up to 2026-11-24 (verified,
  not parsed), the 146 valid days (development 95, reference 51). No sealed or later file was opened; no backtest, no engine
  run, no E022 rescoring.
- **Implementation identity (disclosed):** no implementation commit was authorized for M021. The code ran from the working
  tree and is bound by **file SHA-256** (`scripts/m021-rapid-loss.py` `6c63f587…1ed1`, `scripts/test_m021_rapid_loss.py`
  `60932c5f…58b4`), recorded in `provenance.json` and `runtime.json`; it was **not** run from a clean implementation commit
  or a fresh clone, and must not be described that way. The closing re-verified both file hashes against the recorded values:
  identical.
- **Outputs and hashes:** `research/M021/integrity-manifest.json` (SHA-256 recorded in the closing review) lists every formal
  output with its full SHA-256; the large `diagnostic.json` is in sharedData only.
- **Cell roles:** base `a1.0-b1.0` is the main analysis; `a0.6-b0.6`, `a0.6-b1.0`, `a1.0-b0.6` are sensitivity only. The four
  cells re-price the same decisions and are not independent samples. Path measures exist only for the base cell.

## 2. Descriptive numerical check (Base, combined 146 valid days; unrounded values)

| | v3 | v25 |
|---|---|---|
| Trades | 111 | 105 |
| Stops | 34 | 29 |
| Stop rate (stops / trades) | 30.63% | 27.62% |
| Gross stop overshoot, total (USD) | 843.04 | 708.11 |
| Overshoot per stop | 24.80 | 24.42 |
| Overshoot per trade | 7.60 | 6.74 |
| Overshoot per valid day | 5.77 | 4.85 |
| Rapid stops within 5 min | 4 | 3 |
| Rapid stops within 10 min (includes the 5-min ones) | 6 | 5 |
| 5-min rapid / all trades; / all stops | 3.60%; 11.76% | 2.86%; 10.34% |
| 10-min rapid / all trades; / all stops | 5.41%; 17.65% | 4.76%; 17.24% |

- **Total overshoot fell 16.0% (-134.93), but per stop only 1.5% (-0.38).** Exact split of the -134.93:
  `(29 - 34) x 24.80 = -123.98` from **fewer stops** and `29 x (24.42 - 24.80) = -10.96` from **lower severity per stop**.
  The improvement comes mainly from fewer stop events; it is **not** evidence that a stop, once it happens, loses
  clearly less. Per trade the fall is 11.2%, because both the stop count and the trade count fall.
- **5- and 10-minute windows overlap:** the 10-minute count includes the 5-minute one. Stops that exit after more than 5
  and at most 10 minutes: 2 in v3, 2 in v25.
- **The 5 rapid-10 days common to both versions** are all COMMON IDENTITY with identical results:
  2026-05-18, 06-17, 09-25 (exit within **5 minutes** in both) and 2026-06-05, 06-09 (exit at **10 minutes** in both).
  The only v3-only rapid day is 2026-05-07 (entry-time change; v3 stopped within 5 minutes, v25 entered at 12:55 and
  took profit). v25 has no rapid day that v3 lacks.

## 3. Risk-event comparison (Base)

- **Stop days:** 25 common + 9 removed = 34 (v3); 25 common + 4 new = 29 (v25). Reconciles.
- **Three things kept apart:** *trade identity removed* (27 of the 111 v3 trade days have a different or no v25 trade: 21 replaced or re-timed, 6 not traded), *stop event
  removed* (9 days) and *loss magnitude reduced* (a stop in both versions with a smaller loss: 1 day).
- **The 9 removed stop days:** 5 are days on which v25 does not trade (no-trade, economic result 0 on that day), 4 are
  replacement trades (2 opposite-side, 1 same-side, 1 entry-time change) that did not stop.
- **The -408.86:** = sum over all 146 valid days of (v25 observed loss - v3 observed loss), where a day's observed loss is
  `max(0, -net P&L)` of that day's trade (0 on a no-trade day). **Negative means v25 lower.** Denominator 146 days
  (16 days have a non-zero difference). It equals exactly the difference of the two versions' total stop losses
  (2574.34 - 2983.20), because no non-stop trade lost money. By day group: removed stop days -685.65, common stop days
  -15.87, new stop days +292.66, all other days 0.
- **Overshoot -134.93** is the same kind of daily paired sum (v25 minus v3, 146 days).
- **The 4 new stop days** (all SAME_SIDE_REPLACEMENT after a v3 take-profit):

| Date | v3 trade (take-profit) | v25 replacement (stop) | Delay | v25 own net | Paired net diff | v25 overshoot |
|---|---|---|---|---|---|---|
| 2026-04-15 | CALL 7030 10:00, +58.62 | CALL 7025 10:05, held 25 min | +5 min | -74.57 | -133.19 | 0.96 |
| 2026-04-23 | CALL 7185 10:00, +46.61 | CALL 7130 14:05, held 30 min | +245 min | -74.78 | -121.39 | 10.95 |
| 2026-05-01 | PUT 7210 10:00, +32.48 | PUT 7220 10:20, held 20 min | +20 min | -67.53 | -100.01 | 2.03 |
| 2026-07-20 | CALL 7530 10:15, +45.90 | CALL 7515 11:00, held 25 min | +45 min | -75.78 | -121.67 | 4.56 |

  - The **new trades' own net** is **-292.66**; the original v3 trades on the same four days made **+183.61**; the
    **Daily Paired Economic Difference** (v25 minus v3 on those days) is **-476.27**. The earlier report's "-476.26" is this
    paired difference, not the new trades' own net.
  - **Overshoot 18.50:** the new trades' total gross overshoot; v3 had 0 on those days, so it is also the paired
    increment. It is a total, not a per-stop value.
  - **Two COMMON but worse cases** (the stop exists in both, magnitude larger in v25): 2026-06-01 (entry-time change
    10:00 -> 10:30, net -171.30 -> -171.75, overshoot +0.89) and 2026-06-30 (opposite-side replacement PUT 10:35 ->
    CALL 10:55, net -61.47 -> -83.15, overshoot +10.84, v25 held 20 min).
- **Identical identity, identical result:** in each of the four pricing cells the 84 COMMON IDENTITY days have equal entry
  fill, exit fill, exit time, exit reason and net P&L in the two versions.

## 4. ENTRY RESELECTION RISK (observed facts only)

Registered as an observed risk, not a rule. Raising the ADD threshold prevented some original entries; the entry that
**replaced** an original sometimes lost where the original would have won. Base cell, per identity class (v3 -> v25,
the same days):

| Class | Days | v3 net | v25 net | v3 / v25 stops | v3 / v25 overshoot |
|---|---|---|---|---|---|
| SAME_SIDE_REPLACEMENT | 12 | +416.73 | +38.09 | 1 / 4 | 1.59 / 18.50 |
| OPPOSITE_SIDE_REPLACEMENT | 6 | -248.11 | +33.56 | 4 / 2 | 98.65 / 19.98 |
| ENTRY_TIME_CHANGE | 3 | -183.50 | -92.94 | 2 / 1 | 108.50 / 109.34 |
| NO_TRADE_AFTER_REMOVAL | 6 | -355.53 | 0 | 5 / 0 | 74.01 / 0 |

Per-day rows (entry time, delay, direction, entry rule combination, short strike distance and its ratio to the expected
move, exit reason, net P&L, overshoot) are in `research/M021/consistency-check-r2.json`. **Not concluded:** that every
delayed entry is worse; that an opposite-side trade is better; that same-side replacements should be forbidden. The groups
are small (3-12 days), the sample is opened data, and the paired differences are one market sample. No wait time,
cooldown or entry threshold was searched. (Candidate follow-up: M024.)

## 5. Risk concentration

- **ADD strength (500,1000]** (S = -ADD for CALL, +ADD for PUT; each version grouped by its own trades; groups not
  re-optimized; no +-1000 test):

| | Trades | Stops | Stop rate | Overshoot (total) | Per stop | Per trade |
|---|---|---|---|---|---|---|
| v3 | 23 | 9 | 39.13% | 283.34 | 31.48 | 12.32 |
| v25 | 33 | 13 | 39.39% | 410.21 | 31.55 | 12.43 |

  The group's **total** overshoot is larger in v25 because **10 more trades** are in the group; the **unit risk** (stop
  rate, per stop, per trade) is essentially unchanged. Concentration of total risk is not elevated risk per trade.
- **June 2026:** v3 15 trades, 7 stops, overshoot 364.71 (43.3% of 843.04), 52.10 per stop; v25 15 trades, 6 stops, 353.39
  (49.9% of 708.11), 58.90 per stop. The share rose mainly because the total shrank elsewhere. A calendar month is
  not a future filter.
- Top 3 stops hold 39.4% (v3) and 47.0% (v25) of overshoot.

## 6. Loss decomposition (observed model-based loss of the stop trades)

Denominator: the summed observed loss (-net P&L) of the stop trades of the stated version (v3: 34 trades, 2983.20 USD;
v25: 29 trades, 2574.34 USD), Base, combined.

| | Threshold loss | Gross overshoot | Exit slippage | Commission |
|---|---|---|---|---|
| v3 | 66.04% | 28.26% | 5.70% | 0 |
| v25 | 66.86% | 27.51% | 5.63% | 0 |

- Development / reference and all four pricing cells are in the JSON. Maximum absolute residual of the identity
  `loss = threshold + overshoot + slippage` is 3e-14 USD in every cell and period (floating-point representation of the
  recorded values; tolerance 1e-6).
- The theoretical threshold is **not** a fill price that is guaranteed; the model-price overshoot is not the whole of
  avoidable loss, and not all overshoot can be called avoidable.
- **Pricing cell a0.6-b1.0 is kept:** v25 overshoot **+16.59 higher** (v3 1149.52, v25 1166.11), per stop 14.19 -> 15.34;
  stops 81 -> 76, rapid-10 52 -> 50, net -3611.86 -> -3483.64. In the other three cells v25 overshoot is lower (-95.83,
  -92.72, -134.93).

## 7. Unanswerable questions (and their limits)

- **Short-strike distance:** in the Base cell **109 of 111 v3 trades** and **103 of 105 v25 trades** are in the same
  0.5-1.0 expected-move band (the rest are in 1.0-1.5). There is no spread to relate distance to risk. "Unanswerable" does
  **not** mean "no relationship".
- Path measures (step model values, SPX / VIX after entry) for the three sensitivity cells; the order of prices inside a
  5-minute bar; causal attribution of any group; real fills; independent validation. No backtest was rerun to fill gaps.

## 8. Corrections to the Final Research Review's wording
1. The paired -476.27 is the Daily Paired Economic Difference; the new trades' own net is -292.66 (section 3).
2. "Loss on a stop = threshold 66% + overshoot 28% + slippage 6%" is for **v3**, base, combined, 34 stops (v25: 66.9 / 27.5 / 5.6).
3. The final report's section 6 did not list full hashes; the integrity manifest does (the report text is unchanged).
4. `consistency-check.json` is superseded by `consistency-check-r2.json` (one boolean flag compared the wrong sign; every
   number is identical).

## 9. Limitations
BACKUP NOT AVAILABLE (GitHub holds only small records and hashes); v25 UNVALIDATED; cumulative overfitting risk; shared-data
statistical dependence; option pricing simulator limitations (model prices, not fills); observational diagnosis (no
causation); file-hash, not commit, binding of the executed code; small groups; Paper Trading DEFERRED.

## 10. Future research (hypotheses, not results)
M024 Entry Reselection Risk; a pre-registered study of late entries and the (500,1000] group on forward data; the pricing
sensitivity of overshoot (a0.6-b1.0); M022 (positive gamma) design; no stop rule, threshold or parameter is proposed here.
