# M003 — Dynamic market behaviour: one candidate rule against v3 (E015)

- Status: **APPROVED for an implementation plan** (user, 2026-12-02: revision 1 approved; E015 stays the only candidate; v3 and E015 each run in the four pricing cells; the day-by-day entry identity is checked before any P&L is read). Plan: `docs/superpowers/plans/2026-12-02-m003-e015-cross-divergence.md`. Nothing is implemented or run.
- From: the user's decision on A016 (2026-12-02).
  - Focus on dynamic behaviour rather than absolute levels or distances: trend continuation and acceleration,
    deceleration and exhaustion, and confirmation and divergence between SPX, VIX and ADD.
  - Do not repeat M002's directional change tests.
  - The aim is a new strategy rule: start with one promising candidate, test it independently against v3, and
    judge it by backtest (P&L, profit factor, win rate, average win and loss, drawdown).
  - Raw data, strike selection and the simulated pricing model stay unchanged.
  - The rule must be evaluable at 10:00 without delaying entry.
- Category: ENTRY_SIGNAL
- Candidate: **E015 / config version 15**, branching from version 3. Versions 10–14 are taken or reserved.
- Data: **development dates only** (2026-04-01..08-31, `--from`/`--to`). The reference period (09-01..11-24) and the
  data after 2026-11-24 stay sealed.

## How the candidate was chosen (entry-time counts only, no outcomes)

The counts below use the D015 diagnostic baseline `20261202-184054-98cce0f1` and development candles. They read
entry-time values only, and no outcome or P&L was looked at. Every read was at or before 2026-08-31.

- **First idea, dropped:** an SPX impulse toward the short strike. The idea was to veto a side when the last
  10 minutes moved at least 1 EM10 (0.16 emDay) toward its short strike, faster than the 10 minutes before.
  - It is evaluable at 10:00 on 91 of 95 days.
  - It fires on 279 window steps, but on **none** of v3's 69 development entry steps: v3's scoring already avoids
    those moments. It would change no trade, so it cannot be tested.
- **Variants counted on v3's 69 entry steps** (a side is "against" when the move goes against its direction; a put
  spread is the bullish side; in brackets, entries at 10:00):

  | Dynamic condition at v3's entry step | Entries | at 10:00 |
  |---|---|---|
  | VIX 15-minute change against the side | 21 | 9 |
  | ADD 15-minute change against the side | 22 | 10 |
  | **Both against the side (non-confirmation)** | **7** | **3** |
  | Either against the side | 36 | 16 |
  | SPX decelerating (last 10 min slower than the 10 before, in the side's direction) | 25 | 12 |
  | SPX stall after a strong 10 minutes (≥ 1 EM10, then flat or back) | 5 | 5 |
  | SPX accelerating in the side's direction | 11 | 4 |

- **Chosen: non-confirmation by both VIX and ADD.** Reasons:
  - It is the user's third priority, cross-market confirmation, stated as one rule.
  - It affects a limited share of v3's entries (7 of 69). It is neither a no-op nor a rule that mostly trades less.
  - It needs no new fact and no engine change.
  - It can be judged at v3's 10:00 logical step.
- **Other conditions, not chosen now:** "either" and "decelerating" fire on a third or more of the entries, so they
  would mostly remove trades. "Stall" fires 5 times. They stay listed for a later candidate if this one is rejected.
- **How it differs from M002:** M002 tested each 15-minute change alone, as a predictor of the SPX direction at
  fixed times. VIX was NONE and ADD was WEAK. Here the hypothesis is different: when **both** cross-market signals
  disagree with the side v3 has chosen, that entry is fragile. M002's results give this no prior support, and it is
  a hypothesis to test.

## The rule

Two score rules are added to v3, built only from existing core rule types and existing facts:

| Rule | Condition (as of the step) | Action | Points |
|---|---|---|---|
| `put-cross-divergence` | `vixChange15mPct` > 0 **and** `addChange15m` < 0 | SCORE_PUT | −10 |
| `call-cross-divergence` | `vixChange15mPct` < 0 **and** `addChange15m` > 0 | SCORE_CALL | −10 |

- **Effect:**
  - −10 puts that side's score below the threshold (the maximum is 9 and the threshold is 5), so the side cannot be
    entered at that step.
  - The other side is scored as in v3 and may still be entered if it passes on its own.
  - At a later step the veto is evaluated again.
- **Missing values: no veto.**
  - When one fact is missing and the other condition is false, the All rule is FALSE. When it cannot be decided,
    it is UNKNOWN, and the default `onUnknown` NO_MATCH applies. Either way the veto does not fire.
  - The rule never waits for data.
  - A zero change does not veto (strict inequalities).
- **At 10:00: the logical step, not the clock time.**
  - The veto is judged at v3's 10:00 logical step, with the facts as of that step. When a value is missing, the step
    does not wait.
  - Both facts are available at the 10:00 step on 86 of 95 development days.
  - **Arrival time.** At 10:00 the facts use the VIX and ADD points labelled 10:00, and those are captured about
    10 seconds later (README, "Timestamp conventions"). The design therefore does **not** claim that the rule can
    be decided at exactly 10:00:00; the decision is available once the 10:00 points have arrived.
  - An entry is delayed only when the veto fires. That is the rule's intended effect, not a wait for data.
- **Real time** applies the same rule. Real time and the backtest decide alike only when their inputs and their
  position state are the same.
- **Everything else is unchanged:**
  - the other rules, weights and threshold;
  - the entry window 10:00–15:00 and `maxEntriesPerDay` 1;
  - strike selection (delta 0.10, width 10);
  - exits, pricing and VIX validation.

  The configs differ only in `version`, the two rules and their two points, plus `trace` and `priceScenario` for the
  runs.

### What the veto can and cannot do (by construction)

- On a day where v3's entry step is not vetoed, the candidate takes the same trade, unless an earlier step was tied
  for v3 and the veto broke the tie (see the next point).
- **Tie breaking:** a veto lowers one side's score. At a step where both sides passed with equal scores (v3:
  `TIED_SCORES`, no entry), the candidate can enter the other side. This can add an earlier entry, or a trade on a
  v3 no-trade day. Such entries are counted and reported separately.
- **On a vetoed day,** the candidate can:
  - enter the other side at the same step;
  - enter later, on either side;
  - not trade at all.
- **Expected from the entry trace** (user's replay of the development entry trace, 2026-12-02; entry-time values
  only, no outcome or P&L):
  - still 69 trades;
  - the 7 vetoed entries are all delayed by 5–20 minutes, 5 on the same side and 2 on the other side;
  - no added and no earlier entry, so no tie break.

  The official replay is checked against this expectation (see Checks).

## Runs

- **From one clean commit.** The tree is empty before and after the build, with the same data and pricing hash.
- **Runs: 8 in total**, v3 (control) and E015, each in the four pricing cells below. The two (1, 1) base runs
  have trace on and also serve as the identity runs; there is no separate identity run.
- **Dates of the inputs:**
  - The D015 baseline `20261202-184054-98cce0f1` is a historical run covering the full period. The preview and
    the reconciliation use only its development-dated records.
  - The 8 new backtest files must cover exactly 2026-04-01..2026-08-31. A file with any other date range is
    refused.
- **Pricing cells**, fixed in advance as (entry-credit factor, holding-valuation factor):
  - **(1, 1)**, the base cell;
  - (0.6, 0.6);
  - (0.6, 1);
  - (1, 0.6).

  A006 showed that the relative error between the entry credit and the holding valuation changes the simulated
  result materially. The two asymmetric cells cover that; a symmetric set would cover only proportional scaling.
- **Control:** on development dates, its trades must equal the D015 baseline's (date, time, side, strikes, P&L).

## Three-way decomposition (D012 method)

The changes are split so that avoiding the original entry and the replacement entry can be told apart:

| Arm | What it is | Source |
|---|---|---|
| **v3** | the control | its run |
| **v3 − vetoed** | v3 without the trades whose entry step was vetoed, **with no replacement** | the v3 run, with those trades removed |
| **E015** | the full candidate, with its replacement entries | its run |

- v3 → v3 − vetoed shows the value of **avoiding** the original entries.
- v3 − vetoed → E015 shows the value of the **replacement** entries.
- All three arms are reported with the same metrics in every pricing cell.

## Outputs

**Backtest performance, per run and pricing cell (the user's metrics):**
- net P&L, trades, win rate, average win, average loss, expectancy;
- profit factor, maximum drawdown, maximum losing streak;
- exits by reason (take-profit, stop, time);
- per side (call / put).

**Day classification (base cell), from the day summaries:**
- unchanged;
- vetoed then:
  - other side at the same step;
  - later entry on the same side;
  - later entry on the other side;
  - no trade;
- added by tie breaking;
- earlier by tie breaking.

  Each changed day gets a row with v3 and E015 time, side, strikes, exit reason and P&L.

**Price-path guard (base cell):** the near-strike count at 60 minutes (`distanceAt60mEm` ≤ 0.5) and in the money at
the close. For each, the report gives the events, the observable denominator and the missing count, as exact
fractions.

**10:00:**
- entries at 10:00 in each run;
- the steps where the veto fired at 10:00;
- the days on which the veto was evaluable at 10:00.

## Acceptance criteria (fixed before the run; development; E015 against v3)

1. **Net P&L, base cell (1, 1):** E015 > v3.
2. **Robust to pricing:** E015's net P&L ≥ v3's in at least 3 of the 4 fixed pricing cells.
3. **Profit factor, base cell:** E015 ≥ v3.
4. **Maximum drawdown, base cell:** E015 ≤ v3, in absolute value.
5. **Trade frequency:** E015 trades ≥ 80 % of v3's development trades. The rule must not work mainly by trading
   less.
6. **Changed days (base cell).**
   - **Which days count:** a day is changed when its entry identity differs between v3 and E015 (entry time,
     side or strikes, including trade against no trade).
   - **Day P&L:** the net P&L of that day's trade, or 0 on a day without a trade.
   - **Unresolved trades:** a trade without a resolved P&L is not counted as no trade. Its day is listed as
     unresolved and left out of the comparison.
   - **Pass:** among the resolved changed days, E015 is better than v3 on more days than it is worse (ties
     excluded), **and** no changed day is unresolved.
7. **Path guard (base cell):**
   - E015's near-strike rate at 60 minutes is not higher than v3's, compared as exact fractions over the observable
     trades.
   - The report lists events, the observable denominator and the missing count.
   - **If any trade on a changed day (in either run) lacks the 60-minute observation, criterion 7 does not pass.**

**Minimum:** if fewer than 5 days change, the result is INSUFFICIENT. The entry trace expects 7 changed days, and
the run gives the actual number.

**Verdict:**
- **PENDING_VALIDATION** if criteria 1–7 all hold. This is the best possible outcome on this data, because
  validation needs data after 2026-11-24, which stays sealed until the user decides. An unresolved changed day
  (criterion 6) or a missing 60-minute observation on a changed day (criterion 7) therefore rules this verdict
  out.
- **REJECTED** if criterion 1 fails, or criterion 6 has more worse days than better.
- **INCONCLUSIVE** otherwise.
- **The decomposition is reported, not judged.** It says whether a pass or a failure comes from avoiding the
  original entries or from the replacement entries.

No threshold, point value or condition is changed after the run, and no other variant is tried on the same data
without a new design.

## Checks (the run is invalid if any fails)

- The control reproduces the D015 baseline's development trades.
- Every run is from one clean commit, with the same valid dates, data hash and pricing hash. The configs differ
  only as stated.
- **Each pricing run matches its own (1, 1) base run** (entry date, time, side and strikes).
- **On every day whose v3 entry step is not vetoed and that has no tie break before it,** E015's trade equals v3's.
- **Tie breaks:** every tie broken by the veto is listed (date, step, side entered). The entry trace expects none.
- **Entry-trace expectation:** before scoring, the E015 base run's changed days are compared with the trace replay
  (69 trades; 7 delayed by 5–20 minutes, 5 same side and 2 other side; none added or earlier). A difference stops
  the work for investigation before any P&L is read.
- In the traced E015 run, every vetoed step shows the rule TRUE and the side's score below the threshold.
- No read after 2026-08-31.

## Implementation (for the plan)

- **No engine change:** the rules are configuration only. A config test validates the E015 file and checks that the
  veto actually lowers the side's score at a synthetic step.
- **Comparison script:** day classification and the metrics table, reusing the D015 / E009 comparison helpers and
  the M001 development guard.
- **Preview before the run:** entry-time counts only (vetoed steps, v3 entry steps vetoed, tie breaks, 10:00
  availability), with no P&L.

## Limitations

- **Small effect size.** About 7 of 69 entries change, so the P&L difference rests on a handful of days. Even a pass
  is weak evidence. That is why the best verdict is PENDING_VALIDATION.
- **The P&L is simulated** on the model prices (no option-quote API). The four fixed pricing cells test sensitivity
  to the price level and to the gap between the entry credit and the holding valuation. They do not test the model
  itself.
- **Timing.** The 10:00 decision is available once the points labelled 10:00 have arrived, about 10 seconds after
  10:00.
- **Seen data.** The development period was used before. The choice among the variants used entry-time counts only,
  not outcomes.
- **One rule only.** A rejection says nothing about the other dynamic conditions in the table.

## Design calls for review

1. **The candidate:** non-confirmation by both VIX and ADD over 15 minutes, as a −10 side veto. The SPX
   impulse-toward-strike idea is dropped (0 of 69 entries affected).
2. **Veto, not a weight:** −10 rather than a smaller negative weight. A smaller weight would interact with the other
   points and make the effect harder to read.
3. **The 10:00 handling:** judged at v3's 10:00 logical step; missing values give no veto and no wait. The decision
   is available once the points labelled 10:00 have arrived, about 10 seconds after 10:00.
4. **P&L-based criteria**, as the user requested:
   - pricing robustness over four fixed cells, two of them asymmetric;
   - a trade-frequency floor;
   - changed days defined by entry identity, with unresolved days excluded and blocking;
   - a path guard with explicit denominators.

   The P&L remains simulated.
5. **Three-way decomposition** (v3, v3 − vetoed, E015): avoiding the original entries is separated from the
   replacement entries.
6. **Development only.** The reference period and the data after 2026-11-24 stay sealed, so the best verdict is
   PENDING_VALIDATION.

## First review (2026-12-02) — findings and changes

| # | Finding | Change |
|---|---|---|
| 1 | The veto and the replacement entry must be reported separately; the trace replay expects 69 trades, 7 delayed 5–20 min (5 same side, 2 other), none added or earlier | Three-way decomposition (v3, v3 − vetoed with no replacement, E015); the trace expectation and the tie breaks are replay checks |
| 2 | 10:00 is a logical step; the points labelled 10:00 arrive about 10 s later; real time matches the backtest only with the same inputs and position state | Wording changed: judged at the 10:00 logical step, no wait on missing values, no claim of 10:00:00; real-time parity stated conditionally |
| 3 | Symmetric pricing cells cover only proportional scaling (A006) | Fixed cells (1, 1), (0.6, 0.6), (0.6, 1), (1, 0.6); at least 3 of 4 not below v3 |
| 4 | Criteria boundaries | Changed days by entry identity, no-trade day P&L 0, unresolved trades listed and blocking; criterion 7 in the base cell with events, denominator and missing count; a missing 60-minute observation on a changed trade blocks the pass |
| — | Missing-value wording | "No veto when a value is missing": the All rule is FALSE when the other condition is false and UNKNOWN only when undecidable |
