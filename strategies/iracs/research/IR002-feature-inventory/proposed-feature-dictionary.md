# IRACS feature dictionary

**PROPOSED — NOT FROZEN**

Design choices proposed by IR002. Nothing here is implemented, calculated or validated.

## Common rules

| Rule | Proposal | Origin |
|---|---|---|
| Decision times | T = 10:00, 10:05 … 11:55 ET (24) | Owner (D5) |
| Bar naming | A bar is named by its completion time; `C(T)` is the close of the bar labelled T−5 | Track B grid |
| Availability | A bar is usable when its completion ≤ T; a VIX/ADD/TICK row when its label ≤ T | Replay contract; D1 |
| Current session only | Bars and rows of the trading date from 09:30; no premarket or previous session | D7 |
| Valid bar | o, h, l, c finite and `0 < l ≤ min(o,c) ≤ max(o,c) ≤ h`. A missing `vwap` or `v` does not invalidate the price bar | Track B `phase1/data.py` |
| Duplicate label | That slot is missing | Track B |
| Out-of-order rows | Index by label; record a data-quality flag | Track B behaviour, flag added (O6) |
| Exact window `W_h(T)` | Every completion slot T−h, T−h+5, …, T has a valid bar. Otherwise UNKNOWN | D2 |
| Missing value | UNKNOWN. Never zero, never a shorter window, never the nearest bar | D2 |
| Spot | `S = C(T)` | Track B |
| Price unit | SPX points. Where a relative unit is needed, basis points of `S` | O8 |
| Sign | Signed so that positive means up (or higher). Side-adverse signs are applied by the model, not the feature | Proposal |
| Normalization | None. No expected-move scaling (it ties the feature to the opening VIX) | Proposal |

## R0, R1, R2 candidates

| ID | Name | Definition | Requires | UNKNOWN when |
|---|---|---|---|---|
| F01 | `timeOfDay` | minutes from 09:30 to T | clock | never |
| F02 | `vixLevel` | accepted VIX of the row labelled exactly T | row T | row absent, value absent or rejected |
| | companions | `vixLastValid`, `vixLastValidTime`, `vixAgeMinutes`, `vixStatus` | earlier rows | recorded for diagnosis; **not** a fallback (D4) |
| F03 | `range15m` | `max H − min L` over the bars completing T−10, T−5, T | `W_15` | window incomplete. A zero range is 0 |
| F04 | `range30m` | same over the six bars after T−30 | `W_30` | window incomplete |
| F06 | `sessionLocationObserved` | `(S − Lo) / (Hi − Lo)`; Hi and Lo over all valid bars completing ≤ T | bar T, one other bar or the same | S missing, or `Hi = Lo` |
| | flags | `openingComplete` (09:30-labelled bar present), `missingSlotCount` | — | — |
| | `sessionLocationComplete` | the same value, only when no slot from 09:35 to T is missing | all slots | any slot missing, including every incomplete-opening day |
| F09 | `displacement15m` | `C(T) − C(T−15)` | `W_15` | window incomplete |
| F10 | `displacement30m` | `C(T) − C(T−30)` | `W_30` | window incomplete |
| F12 | `segments30m` | `seg1 = C(T−20) − C(T−30)`, `seg2 = C(T−10) − C(T−20)`, `seg3 = C(T) − C(T−10)` | `W_30` | window incomplete (all three together) |
| F13 | `acceleration15m` | `[C(T) − C(T−15)] − [C(T−15) − C(T−30)]` | `W_30` | window incomplete |
| F16 | `rangeEvolution` | `range15m(T) / range15m(T−15)` | `W_30` | window incomplete, or denominator 0 |
| F19 | `minutesSinceHigh` | T minus the completion time of the **first** bar that reached the current observed high | bar T | no bar |
| F19 | `highExtension15m` | `max(0, max H over T−10..T − max H over all valid bars completing ≤ T−15)` | `W_15` | window incomplete |
| F20 | `minutesSinceLow`, `lowExtension15m` | mirror of F19 | same | same |

F13 alternative: `seg3 − seg2` (the Java form). See O3 and the
[dependency map](feature-dependency-map.md).

F19/F20 use no swing points or future confirmation.

### Anchor requirement (open, O1)

`range15m`, `range30m` and `rangeEvolution` do not use the close at T−h in their arithmetic. The proposal still
requires that slot, because it is the Track B convention used by MR016, MR020, MR028 and MR039. Track B's pattern
code computes the range ratio from the six bars alone.

### Earliest decision time

| Feature set | Complete opening | Incomplete opening |
|---|---|---|
| F01, F02, F06 | 10:00 | 10:00 |
| F03, F09, F19/F20 | 10:00 | 10:00 |
| F04, F10, F12, F13, F16 | 10:05 | 10:10 |
| Whole R0, R1 or R2 | **10:05** | **10:10** |

## Deferred features (definitions kept for later)

| ID | Name | Proposed definition | Note |
|---|---|---|---|
| F05, F11 | `range60m`, `displacement60m` | as F04, F10 with h = 60 | |
| F07 | `vwapDistance` | `S − vwap(T)` | SPY-volume-weighted proxy, not SPX VWAP |
| F08 | `displacement5m` | `C(T) − C(T−5)` | |
| F14 | `efficiency30m` | net change / sum of absolute bar changes, signed; UNKNOWN if no movement | |
| F15 | `persistence30m` | (up closes − down closes) / 6 | new proposal, no source |
| F17, F18 | `expansion`, `compression` | `rangeEvolution > 1`, `< 1` | functions of F16 |
| F21 | `retracement` | `Hi − S`, `S − Lo` | |
| F22 | `reversal` | `seg3 × seg2 < 0` | no thresholds |
| F23, F24 | `distanceFromRecentHigh/Low` | window not set; also "change in rolling high/low" = `range`-window high now minus 15 minutes earlier | O4 |
| F25, F26 | `addChange15m/30m` | `ADD(T) − ADD(T−h)`, every row present | |
| F27 | `tickChange15m` | same for TICK | snapshot, not an average |
| F28 | `relativeVolume` | none: its baseline needs previous sessions (D7) | SPY volume |
| F29, F30 | `vixChange15m/30m` | `VIX(T) − VIX(T−h)` in points, accepted rows, every row present | |
| F31 | `priceBreadthRelation` | `sign(displacement15m) × sign(addChange15m)` | |
| F32, F33 | `distanceToCallWall/PutWall` | `callWall − S`, `S − putWall`, points | excluded from R0–R2 (D8) |
| F34 | `gammaRegime` | none: two incompatible sources | D8 |
| F35 | `gammaSnapshotAge` | none: observation time unknown | |

Under the Track B grid the first row is 09:35, so 30-minute row changes (F26, F30) start at 10:05 even though a
09:30 row may exist in the file.
