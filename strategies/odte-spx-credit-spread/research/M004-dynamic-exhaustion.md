# M004 — Dynamic exhaustion: replacing v3's SPX exhaustion rules (E016)

- Status: **APPROVED for an implementation plan** (user, 2026-12-03: revision 1; E016 the only candidate; fixed
  0.16, the three facts, the expectancy criterion and 56–82 trades kept). Plan:
  `docs/superpowers/plans/2026-12-03-m004-e016-dynamic-exhaustion.md`, which adds three points: the mechanism
  comparison is about entry identity only; all three facts are checked against the candles before any P&L; and
  the verdict table is in priority order, with the unresolved-trade rules. Nothing is implemented or run.
- From: the user's request of 2026-12-03, after A017.
  - A017 stays accepted and E015 rejected. Its veto points are not retuned and the experiment is not repeated.
  - The next candidate **replaces an existing entry rule** instead of adding a hard veto.
  - Priority: redesign the SPX exhaustion rule on dynamic price behaviour:
    - consecutive 10-minute momentum windows;
    - acceleration, deceleration, stall and reversal;
    - changes in trend, not absolute distance from VWAP, the day's high or low, or the gamma walls.
  - v3 stays the baseline. All other rules, weights, strike selection, exits and the simulated pricing stay
    unchanged.
  - The rule must be evaluable at the 10:00 logical step.
  - Entry identity is checked before outcomes are read.
  - The evaluation covers P&L, profit factor, win rate, expectancy, drawdown and the replacement-entry effects.
  - Development data only; the sealed periods stay sealed.
- Category: ENTRY_SIGNAL
- Candidate: **E016 / config version 16**, branching from version 3.
- Data: development dates only (2026-04-01..08-31). The reference period (09-01..11-24) and the data after
  2026-11-24 stay sealed.

## What is replaced

v3 has two exhaustion rules, 2 points each:

| v3 rule | Condition | Action |
|---|---|---|
| `call-up-exhaustion` | `rallyFromLowEm` ≥ 0.5 **and** `minutesSinceHigh` ≥ 20 | SCORE_CALL |
| `put-down-exhaustion` | `dropFromHighEm` ≥ 0.5 **and** `minutesSinceLow` ≥ 20 | SCORE_PUT |

Both are static. They use the distance from the day's low or high and the time since the extreme. E016 removes
them and adds two dynamic rules with the same sides and the same 2 points. Nothing else changes.

## Momentum facts

**New facts at the decision time T**, computed by the engine and used by the new rules only:

| Fact | Definition |
|---|---|
| `spxMom10mEm` (r1, the latest 10 minutes) | (close of the bar labelled T − 5 − close of the bar labelled T − 15) / `emDay` |
| `spxMomPrev10mEm` (r0, the previous 10 minutes) | (close of the bar labelled T − 15 − close of the bar labelled T − 25) / `emDay` |
| `spxMomChange10mEm` | r1 − r0 |

- **Lookup from T, exact labels, no fallback.**
  - The three bars are looked up by their exact labels T − 5, T − 15 and T − 25, counted from the decision time T.
  - Each must exist and be valid.
  - If the T − 5 bar is missing, the facts are absent, **even when the engine still marks an older SPX price as
    VALID**. No other bar is substituted.
  - `emDay` must be finite and positive. Otherwise the facts are absent.
- **At the 10:00 step** the bars are those labelled 09:55, 09:45 and 09:35. A 09:30 bar is not needed, and the 09:55
  bar completes at 10:00. The facts are available at the 10:00 step on **91 of 95** development days.
- `spxMom10mEm` also lets the trace be checked against the candles.

## Trend states and the scoring condition (kept separate)

**Threshold.** The rules use the fixed value **0.16**. r0 and r1 are already divided by `emDay`, and 0.16
approximates one 10-minute expected move, √(10/390) ≈ 0.1601. It is fixed by this unit argument, not by data.

**Trend states** (descriptive), with the direction d = +1 for an up-trend and −1 for a down-trend:

| State | Condition |
|---|---|
| (no trend) | d·r0 < 0.16 |
| not decelerating (acceleration or equal speed) | d·r0 ≥ 0.16 and d·r1 ≥ d·r0 |
| deceleration | d·r0 ≥ 0.16 and 0.16 ≤ d·r1 < d·r0 |
| stall | d·r0 ≥ 0.16 and −0.16 < d·r1 < 0.16 |
| reversal | d·r0 ≥ 0.16 and d·r1 ≤ −0.16 |

**Scoring condition** (separate from the states):
- d·r0 ≥ 0.16, **and**
- d·(r1 − r0) ≤ −0.16, that is, momentum fell by at least 0.16.

**A state is not a score.** For example, r0 = 0.16 and r1 = 0.10 is a stall, but momentum fell only 0.06, so it does
not score. Each threshold boundary is an equality that scores.

**States over the development window steps, from the design counts (total steps / steps where the rule scores):**

| State | Up-trend (call rule) | Down-trend (put rule) |
|---|---|---|
| not decelerating (acceleration or equal) | 7 / 0 | 12 / 0 |
| deceleration | 8 / 3 | 10 / 0 |
| stall | 131 / 90 | 119 / 80 |
| reversal | 9 / 9 | 26 / 26 |

The run reports the same table from the traced runs.

## The replacement rules

| Rule | Condition (as of the step) | Action | Points |
|---|---|---|---|
| `call-up-momentum-exhaustion` | `spxMomPrev10mEm` ≥ 0.16 **and** `spxMomChange10mEm` ≤ −0.16 | SCORE_CALL | 2 |
| `put-down-momentum-exhaustion` | `spxMomPrev10mEm` ≤ −0.16 **and** `spxMomChange10mEm` ≥ 0.16 | SCORE_PUT | 2 |

- An exhausted up-move favours the call spread and an exhausted down-move the put spread, as in v3.
- No distance from VWAP, the day's high or low, or the walls is used. `emDay` only sets the unit.
- **Missing values:** the default `onUnknown` NO_MATCH, as for v3's exhaustion rules, so no points and no wait.

## Entry-time counts (design, development only; entry identities only, no outcome or P&L)

**Source.** The D015 baseline `20261202-184054-98cce0f1` (development records) and the development candles, through
the M001 guard; every read was at or before 2026-08-31.

**Replay check.** Without a change, the replay reproduces all 69 v3 development entries.

**Rule activity over the window steps:**
- v3's rules are TRUE on 689 call and 470 put steps; the new rules on 102 call and 106 put steps.
- At v3's own entries, the entered side's exhaustion rule was TRUE on 4 entries under v3; the new rule would be
  TRUE on 2.

**Two replays separate the mechanisms:**

| Class | Remove v3's rules only | E016 (remove and add) | E016 change already produced by removal alone |
|---|---|---|---|
| unchanged | 91 | 77 | — |
| earlier entry | 0 | 6 | 0 |
| added trade (v3 no trade) | 0 | 6 | 0 |
| later, same side | 1 | 4 | 0 |
| later, other side | 0 | 1 | 0 |
| removed (no trade) | 3 | 1 | 1 |
| tie breaks | 0 | 0 | — |

- **E016 changes 18 days.** On 17 of them, E016's final entry identity differs from the removal-only replay's.
  None of the 6 earlier or 6 added entries appears in the removal-only replay.
  - **What follows:** adding back the dynamic rules' points changed the decision on those days.
  - **This is about entry identity only.** The formal report keeps the day-by-day identities (v3, removal-only,
    E016).
- **Removal alone changes 4 days.** On 3 of them E016 either keeps v3's entry or changes it through the new rule.
- **Expected:** 74 trades. Entry time shifts: −65, −25, −25, −20, −15, −15, 5, 5, 5, 10 and 15 minutes.
- **Both replays** are regenerated in the formal check. Only the E016 replay is checked against the runs; no extra
  formal run is needed.

## Runs

- **8 development runs** (`--from 2026-04-01 --to 2026-08-31`) from one clean commit: v3 and E016, each in the cells
  (entry, mark) (1, 1), (0.6, 0.6), (0.6, 1.0) and (1.0, 0.6).
  - The (1, 1) runs are traced and serve as the identity runs.
  - The v3 cells reuse E004's configs.
- **CLI output** goes to log files, unread.
- **The engine change adds the three facts only. v3 parity is checked step by step, not only on the 69 trades.**
  The v3 (1, 1) run must equal the D015 baseline on every development trace step in:
  - decision, reason, side, candidate, call and put scores;
  - every existing rule result;

  and on every trade, P&L included. The new fact fields are the only allowed difference.

## Order of checks (P&L only after identity)

1. **Runs:**
   - period, `dataDates`, trade and trace dates all within the development period;
   - one clean commit, with the same data and pricing hashes;
   - configs differ only as allowed;
   - at most one trade per date.
2. **v3 step parity (no P&L):** the v3 (1, 1) trace equals the D015 baseline's development trace on every step
   (decision, reason, side, candidate, scores, rule results).
3. **Preview:** both replays are regenerated from the baseline and the candles. They must equal the identities file
   and the expectation above (18 changed days by class, 74 trades, 0 tie breaks; removal-only 4 changed days).
4. **Fact parity and entry identities (no P&L):**
   - r1, r0 and r1 − r0 in the Java traces (v3 and E016 (1, 1)) equal the candle preview at every development
     window step: the same presence (all three present or all three absent) and values within 1e-9;
   - both (1, 1) runs equal the preview, trade by trade;
   - each other cell equals its own (1, 1) run;
   - in the traced E016 run, the new rules' results agree with the facts, the old rules are absent, and
     `spxMom10mEm` agrees with the candles.
5. **Reconciliations (these read P&L):**
   - the v3 trades equal the D015 baseline's, P&L included;
   - on the unchanged days, v3 and E016 are equal in entry fill, exit time, exit reason and net P&L, in every cell.
6. **Scoring** starts only after all checks have passed.

## Decomposition (replacement effects)

| Arm | What it is |
|---|---|
| **v3** | the control |
| **v3 − changed** | v3 without its trades on the 18 changed days (the original entries that the replacement moves or removes), with nothing added |
| **E016** | the full candidate |

- **Removal contribution** (v3 → v3 − changed): minus the P&L of v3's original trades on the changed days.
- **Addition contribution** (v3 − changed → E016): the P&L of E016's trades on the changed days.
- **Per class** (earlier; later, same side; later, other side; added; removed), in every pricing cell, the report
  gives:
  - the number of days;
  - the removal contribution and the addition contribution;
  - their sum.

  An added day has a removal contribution of 0, and a removed day has an addition contribution of 0.
- **The 6 added trades** are also listed on their own, with their P&L and their share of the difference, to show
  whether an improvement comes from trading more.

## Outputs

**Per arm and pricing cell:**
- net P&L, trades, unresolved trades, win rate, average win, average loss, expectancy;
- profit factor, maximum drawdown, maximum losing streak;
- exits by reason and per side.

**Changed-day table (base cell):** v3 and E016 entry identity, class, exit reason and P&L, with the removal-only
replay's identity for comparison.

**Path guards (base cell):** near-strike at 60 minutes and in the money at the close, each with events, observable
denominator and missing count.

**10:00:**
- entries at 10:00 in each run;
- 10:00 steps where each new rule is TRUE;
- availability of the facts at 10:00.

**States:** the state table, total steps and scoring steps.

## Acceptance criteria (fixed before the run; development; E016 against v3)

**Definitions:**
- **Expectancy per trade** = net P&L of the resolved trades / the number of resolved trades.
- **Unresolved trades:**
  - **In the base cell (either run):** criteria 1, 3, 4 and 5 do not pass. Unresolved trades are not counted as
    zero. The verdict can then be at best INCONCLUSIVE, and REJECTED only through criterion 7.
  - **In another cell (either run):** that cell counts as "not ≥ v3" for criterion 2.
  - All unresolved trades are listed.

**Criteria:**
1. **Net P&L, base cell (1, 1):** E016 > v3.
2. **Pricing:** E016's net P&L ≥ v3's in at least 3 of the 4 cells.
3. **Profit factor, base cell:** E016 ≥ v3.
4. **Maximum drawdown, base cell:** E016 ≤ v3.
5. **Expectancy per trade, base cell:** E016 ≥ v3. v3's base net P&L is negative, so when E016 trades more with a
   higher total, its expectancy also rises. That is why the added trades are reported on their own (decomposition).
6. **Trade frequency:** E016's trades are within 80 %–120 % of v3's. With v3's 69 trades, that is **56 to 82**.
7. **Changed days (base cell):**
   - entry identity defines the changed days;
   - the day P&L is 0 without a trade;
   - unresolved trades are listed, and they block this criterion;
   - pass: better than v3 on more days than worse.
8. **Path guard (base cell):** E016's near-strike rate at 60 minutes is not higher than v3's.
   - Both denominators must be positive.
   - A missing observation on a changed-day trade blocks this criterion.

**Minimum:** fewer than 5 changed days gives INSUFFICIENT. 18 are expected.

**Verdict, in priority order; the first matching row decides** (implementation plan, point 3):

| Order | Condition | Verdict |
|---|---|---|
| 1 | Fewer than 5 changed days | INSUFFICIENT |
| 2 | Every changed day is resolved in both runs **and** criterion 7 has more worse days than better | REJECTED |
| 3 | The base cell has no unresolved trade in either run **and** criterion 1 fails | REJECTED |
| 4 | Criteria 1–8 all pass | PENDING_VALIDATION |
| 5 | Otherwise | INCONCLUSIVE |

- **An unresolved trade in the base cell** makes criteria 1, 3, 4 and 5 not evaluable. Criterion 1 then cannot
  trigger REJECTED.
- **Criterion 2:** a cell where either run has an unresolved trade does not count towards the 3 cells needed.
- **The added trades' share** of the total difference is shown as "not applicable" when the total difference
  is 0.
- PENDING_VALIDATION is the best outcome on this data, because the sealed periods stay sealed.

No threshold, point value or condition is changed after the run, and no variant is tried on the same data without a
new design.

## Implementation (for the plan)

- **Engine: `DiagnosticFacts` gains the three facts**, looked up from T. Tests cover:
  - a day without a 09:30 bar but with the three endpoints, which is available at 10:00;
  - one endpoint missing, with no fallback even when an older SPX price is VALID;
  - an invalid endpoint bar;
  - `emDay` ≤ 0 or not finite;
  - the threshold equalities (r0 = 0.16 and r1 − r0 = −0.16 score; just inside does not).
- **Config:** `experiments/E016/`, with the v16 base and three cells. A config test checks that E016 = v3 with
  exactly the two rules replaced (same sides and points), with the threshold 0.16.
- **Script:** a generalization of the E015 script.
  - The v3 step parity check.
  - Both preview replays, with the momentum facts computed from development candles through the M001 guard.
  - The per-class removal and addition decomposition, and the separate added-trade table.
  - The eight criteria and the unresolved-trade rules.

## Limitations

- **18 changed days.** This is more than E015, but a few days can still dominate the difference.
- **The P&L is simulated.** The cells cover proportional and asymmetric pricing errors, not the model itself.
- **Seen data.** The development period was used before. The rule's form and threshold were fixed by the unit
  argument before any outcome. The counts use entry identities only.
- **One form only.** Acceleration is reported but not scored, and other thresholds are not tried. A rejection says
  nothing about other momentum forms.
- **Real-time timing.** The 10:00 decision uses the bar labelled 09:55, which completes at 10:00, and the engine's
  usual candle arrival applies.

## Design calls for review

1. **Replacement, not addition:** v3's two static exhaustion rules are removed, and two momentum-exhaustion rules
   with the same sides and 2 points are added.
2. **States and scoring are separate.** The score needs a previous window of at least 0.16 in the trend and a drop
   in momentum of at least 0.16. Equal speed counts as "not decelerating".
3. **The fixed 0.16** approximates √(10/390). It is fixed by the unit.
4. **Three engine facts, looked up from T with exact labels and no fallback.** v3 parity is checked step by step.
5. **Two replays** (removal only, and E016) separate the mechanisms. The decomposition gives removal and addition
   contributions per class, and the added trades are listed on their own.
6. **Criteria:** E015's criteria plus expectancy per trade (over resolved trades) and a two-sided frequency band of
   56–82 trades, with explicit rules for unresolved trades.
7. **Development only;** the sealed periods stay sealed.

## First review (2026-12-03) — findings and changes

| # | Finding | Change |
|---|---|---|
| 1 | Trend state and scoring condition mixed; equal speed; threshold as a fixed value | States and scoring separated, with total and scoring steps per state; equal speed is "not decelerating"; fixed 0.16 ≈ √(10/390) |
| 2 | Exact-label lookup from T; v3 parity beyond the 69 trades | No fallback when T − 5 is missing, even if an older price is VALID; tests listed; v3 step parity on decision, reason, side, candidate, scores and rule results, plus the trades |
| 3 | Separate the effect of removing v3's rules from that of the new rules | Removal-only replay: 4 changed days, no earlier or added entry; 17 of E016's 18 changes need the new rule; decomposition per class with removal and addition contributions |
| 4 | Expectancy denominator, unresolved trades, contribution of the added trades | Expectancy over resolved trades; unresolved rules per cell; band 56–82 trades; the 6 added trades reported on their own |
