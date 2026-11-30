# E001 — Reject implausible VIX values

- Status: PROPOSED (human decision pending)
- From: A001, diagnosis D001, candidate C001
- Category: DATA_QUALITY
- Baseline: version 1, run `20261130-013644-fd1ec3ed`
- Candidate: version 2 = version 1 + a VIX plausibility check. Nothing else changes.

## Hypothesis

Nine VIX values (75 to 568, and 1.0) pass as `VALID` today because `MarketView.status` only rejects values
≤ 0. Two of them decided trades: 2026-06-23/PUT/10:00 stopped out at −307, and 2026-05-04/PUT/10:20 took profit at
+46. Rejecting the implausible values changes those two trades and nothing else.

## Change

- Mark a VIX point `INVALID` when it is outside a plausible range or differs from the last valid point by more
  than `maxVixStepChange` (proposed 0.5, as a fraction). Only earlier points are compared, so there is no
  look-ahead.
- To avoid blocking a stop during a real shock, accept a new level once it has held for 2 consecutive points.
- Add the setting to the config, raise `version` to 2, and document it in the strategy README.
- Tests: each of the 9 shapes from A001 (a single spike up, a spike down to 1.0) becomes INVALID, and a sustained
  jump is accepted on its second point.

## Run

Same dataset, same period (2026-04-01 to 11-24), same pricing. This is a data fix, so the whole period is used and
there is no validation period. Commit the engine first so the manifest is clean (the user decides when).

## Acceptance criteria

- Exactly the 9 steps listed in A001 section 3 become INVALID, and no other step does.
- Trades other than 06-23 and 05-04 are unchanged. If a score at one of the 9 steps moves an entry, list it and
  explain it.

## Rejection criteria

Any other step or trade changes without a bad print behind it. Then the threshold is catching real moves: revise
it and repeat.

## Result

Pending.
