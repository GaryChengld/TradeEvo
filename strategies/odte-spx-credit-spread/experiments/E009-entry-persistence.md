# E009 — Entry persistence

- Status: PROPOSED (both candidates approved for testing by the user, 2026-11-29)
- From: R002 §7, changed in the R002 response
- Category: ENTRY_SIGNAL
- Baseline: version 2, run `20261130-041421-81f7c529` (A004)
- Candidates: two independent versions, each branching from v2 and differing only in the window rule:

| Candidate | Version | `entryConfirmationSteps` | Can the step before `entryStart` (09:55) confirm? | Earliest entry |
|---|---|---|---|---|
| 9a (R002 response) | v9a | 2 | yes: it is evaluated and may count as the first confirmation, but never enters | 10:00 |
| 9b (R002 original) | v9b | 2 | no: confirmation resets outside the entry window | 10:05 |

9a tests persistence alone. 9b also moves every 10:00 entry later, so it mixes persistence with timing (compare it
with E005 as well). Running both shows how much of any effect is timing.

## Hypothesis

Requiring the entry signal to hold on two consecutive evaluation steps avoids entries on short-lived signals and
improves entry quality.

Evidence that it changes something: of the 110 v1 entries, 74 still had the same side eligible at the next step,
so about a third would not be confirmed straight away.

## Rules

- A step is eligible when the existing entry checks pass and a side is selected (the existing direction logic).
- The count rises when the selected side matches the previous step's eligible side, and the previous step is
  exactly `stepMinutes` earlier. Otherwise it restarts at 1.
- It resets when the step is not eligible for any reason: below the threshold, data missing or stale, a gate
  failed, a position open, the daily limit reached, outside the window (9b; 9a allows the one step before
  `entryStart`), or a new day.
- When the count reaches `entryConfirmationSteps`, strikes and credit are computed from the current step's data
  only. Nothing from the first step is reused.
- `entryConfirmationSteps` 1 (the default) reproduces v2 exactly.
- Real-time evaluation is one call with no memory: it recomputes the earlier step(s) from the same day's data cut
  at T − `stepMinutes`, which is causal and needs no stored state.

## Trace

Each step records `pendingEntryDirection`, `confirmationCount`, `requiredConfirmationSteps`, and a
`confirmationStatus` (`NOT_ELIGIBLE`, `PENDING`, `CONFIRMED` or `RESET`) with a `confirmationResetReason`. A new
decision reason, `AWAITING_CONFIRMATION`, separates a pending signal from no signal.

## Tests

The default reproduces v2; two consecutive call signals and two consecutive put signals; a side reversal; the score
falling below the threshold; missing and stale data; a missing step; the end of the window; the daily limit; a new
day; strikes recomputed at the confirmed step; 9a confirms on 09:55 + 10:00 and 9b does not; deterministic replay;
no look-ahead; real-time evaluation agrees with the backtest at the same T.

## Evaluation

Against v2, separately for 9a and 9b, on the development period (04-01 to 08-31) first:
- signals: initial, confirmed, expired, and the confirmation delay;
- entries: frequency, no-trade days, time and side distribution, score distribution;
- price-free quality: underlying MAE and MFE, minimum and full-horizon short-strike distance, breach rate (needs
  the diagnostic-capability work);
- price-dependent: expectancy per trade and per valid day, profit factor, maximum drawdown, stop-loss frequency,
  pricing sensitivity (E004);
- paired days: both enter, only v2, only the candidate, different time, different side.

## Acceptance criteria (set before the run)

- Better price-free entry quality (lower underlying MAE toward the short strike, or larger minimum distance) on the
  development period, without losing more than a third of the trading days.
- Expectancy per valid day not worse than v2, and the direction holds under E004's pricing scenarios.
- Validation on data after 2026-11-24 before the end state can be ACCEPTED; until then PENDING_VALIDATION.

## Rejection criteria

No improvement in price-free entry quality, or the improvement comes only from fewer trades, or it reverses under
pricing sensitivity.

## Result

Pending. Runs after the diagnostic-capability work and E004 (see research-index.md).
