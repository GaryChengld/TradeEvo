# E001 — Validate VIX centrally

- Status: PROPOSED (human decision pending). Revised after review R001; the first draft is in git history.
- From: A001 (D001), A003 (D007), R001
- Category: DATA_QUALITY
- Baseline: version 1, run `20261130-033108-8ec0c9cf` (clean, commit `e3d817e`)
- Candidate: version 2 = version 1 + central VIX validation. No other strategy or pricing parameter changes.

The goal is a more reliable backtest, not a more profitable one. Better P&L is not an acceptance criterion.

## Hypothesis

Impossible VIX values are used today: 9 intraday spikes (A001) and 3 bad opening values (A003). Validating every
VIX point once, before any fact is derived, removes them and changes only the steps and trades that depended on
them.

## Design

**Where.** In `DayData`, when `other_indexes_history` is read. Every VIX point gets a status (accepted, or
rejected with a reason), computed from that point and earlier points only. The raw value is kept. Everything
downstream uses accepted points only: the current `vix`, `vixOpen`, `vixChange`, `emDay`, strike selection, entry
pricing and exit pricing.

**Rules** (settings, raising `version` to 2):

| Setting | Proposed | Meaning |
|---|---|---|
| `vixMin` / `vixMax` | 5 / 100 | Outside this range a point is rejected (`OUT_OF_RANGE`). The highest VIX on record is about 90 |
| `maxVixStepChange` | 0.5 | A point that differs from the last accepted point by more than this fraction is rejected (`JUMP`) |

**Real jumps.** A `JUMP` point becomes accepted, with the new level as the reference, when the next point is
inside the range and within `maxVixStepChange` of it. A real move is therefore used one point late. Two identical
bad prints in a row would pass; none occur in the data, and a test documents this.

**First point of the day.** There is no reference, so only the range applies. An in-range bad first point is
caught when later points disagree with it and re-anchor. `vixOpen` is the first accepted point at or after 09:30,
and is missing if there is none.

**Bug fix included.** `vixChange` is computed only from an accepted `vixOpen` (A003, D007).

**Open positions.** A rejected point is skipped, and the latest accepted point is used with its own age. If that
point is older than `maxVixAgeMinutes`, VIX is `STALE`. The position then holds with
`DATA_INSUFFICIENT: vix=STALE` in the trace, as any missing input does now. After exitBy it closes as
`TIME_LATE`, or `SETTLED_AT_CLOSE` if it is never priced again. A rejection never silently removes a stop-loss
check: every hold step is in the trace and counted.

**Reporting.** `dataQuality.vix` gains a `REJECTED` count. A new `details.vixRejections` lists every rejected
point with its date, time, raw value, reference value and reason. A trade's `entryQuality` shows rejections near
entry.

## Tests

- An isolated upward spike (154 between 19.49 and 19.13) and an isolated downward spike (1.0).
- Two consecutive invalid points.
- A real sustained rise (for example 20 → 32 → 33), accepted on its second point, and a sustained fall.
- Missing and stale points around a rejection.
- An invalid opening VIX (478), so `vixOpen` comes from the next accepted point, and a negative opening value, so
  there is no `vixChange` from it.
- An invalid VIX while a position is open, and near exitBy: the latest accepted value is used, or the position
  holds as stale and is reported.
- Recovery after a run of invalid points.
- No look-ahead: a point's status does not change when later points are added.

## Run

Same dataset, period (2026-04-01 to 11-24) and pricing as the baseline. The whole period is used because this is
a data fix, judged on correctness. Commit the engine before the official run.

## Acceptance criteria

1. Every known implausible observation (A001 section 3, A003 section 3) is rejected.
2. Every other rejected observation is listed and reviewed in the follow-up analysis.
3. Validation uses no future data.
4. Raw observations are unchanged.
5. All VIX-derived facts use validated data, including `vixOpen`, `vixChange` and `emDay`.
6. Real sustained volatility changes stay usable.
7. Every changed entry or exit is traced to the validation change.
8. Changes caused by later strategy state (for example a different trade on the same day) are documented.
9. No unrelated strategy or pricing parameter changes.
10. Hold steps for missing prices, late exits, settled-at-close and unresolved trades are counted and reported.
11. The engine is committed before the official run.
12. Better P&L is not a criterion.

## Rejection criteria

Reject or revise the implementation if:
- a known invalid observation stays usable;
- real observations are rejected without justification;
- any look-ahead is introduced;
- VIX-derived calculations use inconsistent data;
- an entry or exit change cannot be explained;
- missing-price handling adds undocumented behavior;
- unrelated strategy behavior changes;
- the result cannot be reproduced from the recorded config, dataset and commit.

## Result

Pending.
