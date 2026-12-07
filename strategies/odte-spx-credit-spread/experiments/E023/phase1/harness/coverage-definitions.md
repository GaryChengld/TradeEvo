# E023 entry-only coverage: definitions and output schema (frozen before the candidate runs)

## Execution
- `E023Coverage` calls the unchanged `Evaluator` with a FLAT state on every grid step of the configuration's entry window.
  No position exists, so no exit, post-entry mark, holding path, payoff or P&L is computed.
- Inputs: the 146 files 2026-04-06..2026-11-24, each checked against the canonical-JSON hash of the archived manifest
  before anything is evaluated.
- Base cell (`a1.0-b1.0`) only is evaluated. The other three cells keep the Base identity and only value the entry:
  `min(width, a * modelPrice) - slippage`; a value `<= 0` is **not evaluable** (identity kept, nothing substituted).
  That the four cells would decide alike rests on the configurations differing only in `priceScenario` and `trace`
  (the output switch for the step trace), checked at freeze, and on entry code that reads neither; non-Base decisions
  are **not** recomputed.

## Scopes and denominators
| Term | Definition |
|---|---|
| Scheduled evaluation | one date and grid time in the entry window (146 × 61 for 10:00–15:00; 146 × 25 for 10:00–12:00) |
| Reachable evaluation | scheduled and no earlier admission that day (the live strategy would still be flat) |
| Available evaluation | scheduled with usable SPX and VIX |
| Direction-level attempt | one side (CALL or PUT) of a scheduled evaluation |
| Executable candidate | a direction-level attempt with status `FEASIBLE` |
| Admitted trade | the first `OPEN` of a day; later `OPEN` results are potential candidates only |
| Construction status / reason | the selector's `<side>SelectionStatus` / `<side>SelectionReason`, never the display reason `INVALID_PRICE` |

`allScheduled` is the full-day construction scan; `reachable` is the live entry evaluation. They are never added.

## Comparisons
- **Matched construction:** same date, time and side where both v25 and the candidate have a spread. Pure contract effect.
- **Admitted trades:** each version's own entries. Sample, time and direction may differ.
- Adjusted credit = Base entry fill. Distance = short strike minus spot (CALL), spot minus short (PUT). Expected move =
  `spx * vix/100 * sqrt(max(1, minutes to 16:00) / (252*390))`, as the engine. Deltas are reported as absolute values.
- `Delta > 0.10` is strict, on |short delta|.
- Percentiles: linear interpolation between order statistics (type 7). Groups are marginal: combined, development
  (<= 2026-08-31), reference, CALL, PUT, VIX LOW (< 15), MEDIUM (15 to < 25), HIGH (>= 25).

## Entry identity and reach
Identity = side, entry time, short strike, long strike; a day without entry is its own status. Day classes: UNCHANGED,
NO_TRADE_BOTH, REMOVED, NEW, SAME_SIDE_STRIKE_ONLY (contract geometry), SAME_SIDE_TIME_CHANGED, OPPOSITE_SIDE.
Changed days = every class except the first two. E6 (v26 against v25 only): combined >= 10, development >= 3,
reference >= 3.

## Preliminary G2 (Base entries)
Adjusted credit in [1.00, 1.20] exactly; width 10; short strictly out of the money; strikes on the 5-point grid; at most
one entry a day; entry time inside the version's window. All must be 100 %. No entry: `NOT ASSESSED`. Entry-side checks
only; no risk or economic judgment.

## Output schema (`e023-entry-coverage/1`)
`mode, config, configSha256, strategyHash, reference, referenceSha256, cellSha256, input, scheduledEvaluations,
checks{marketFactMismatchSteps, definitionViolations}, timing, noEntryDates, entries[], referenceEntries[], steps[]`.
- `entries[]`: date, time, side, strikes, model price, spot and VIX at entry, scores, rule results, quality, facts,
  geometry, `cells{<cell>: {entryFill, evaluable}}`.
- `steps[]` (coverage mode): date, time, reachable, admitted, vixGroup, data flags, decision, reason, chosenSide, scores,
  rule results, `call` / `put` (status, reason, counts, provisional, candidate, wall fact, geometry), and `ref` (v25, same
  shape). **No spot level, strike or VIX value is written at step level.**
- `checks`: per step, market facts, quality and non-wall rule results must equal v25's; every CREDIT fact must satisfy
  its definition. Any mismatch fails the run.

## Not produced
Exit reasons, exit times, post-entry marks, P&L, expectancy, profit factor, drawdown, stop rates, lifecycle reach.
