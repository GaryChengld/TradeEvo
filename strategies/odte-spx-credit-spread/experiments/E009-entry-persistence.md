# E009 — Entry persistence

- Status: run on 2026-12-01 from commit `3623d42`; both candidates **REJECTED** by the criteria below (A008); rejection
  accepted by the user (2026-12-01). Design revised and corrected after R008 and the strategy review (see "Design review"). E009 was approved in
  principle by the user on 2026-12-01 (A006) and approved for design by R008. The first version (2026-11-29,
  baseline v2, a P&L criterion) is in git history.
- From: R002 §7 and its response; A006; R008
- Category: ENTRY_SIGNAL
- Baseline: version 3 (official), run `20261201-032900-a25a579d` (clean, commit `55d93eb`)
- Candidates: two, each branching independently from version 3, evaluated separately, never combined with each
  other or with E005:

| Candidate | Config version | `entryConfirmationSteps` | `entryConfirmationPreWindow` | Earliest entry |
|---|---|---|---|---|
| 9a | 5 | 2 | true: the step before `entryStart` (09:55) is evaluated and may count as the first confirmation; it never enters | 10:00 |
| 9b | 6 | 2 | false: confirmation starts inside the entry window | 10:05 |

Every other setting is unchanged: `entryStart`, `entryEnd`, threshold, weights, side selection, delta, width,
strike selection, exits, pricing, VIX validation, `maxEntriesPerDay`. The number of steps is not varied.

## Hypothesis

Requiring the same entry signal on two consecutive steps filters out short-lived signals and so improves entry
quality: entries that SPX threatens less afterwards. This is about signal reliability, not about the clock (E005
rejected a fixed later start). It is a hypothesis to test, not an expectation.

## How persistence interacts with timing

Version 3 opens at its **first** eligible step of the day (it starts flat and `maxEntriesPerDay` is 1). So the step
before a version 3 entry was never eligible, except at 10:00, where the step before is outside the window. Hence:

- A candidate entry on a version 3 trade day is at least one step later than version 3's, except for 9a when the
  09:55 step was eligible on the same side, where it is the same 10:00 entry.
- 9b never enters at 10:00.
- A day without a version 3 trade cannot get a candidate trade: confirmation needs eligible steps, and version 3
  had none in the window. A candidate trade on such a day invalidates the run (checked).

So both candidates also delay entries, by construction. The comparison 9a / 9b separates part of the window effect
(9a can keep 10:00 entries, 9b cannot), but persistence and a one-step delay cannot be fully separated. The
analysis reports the confirmation delay of every matched trade.

## Rules

- A step is **eligible** when the entry checks of version 3 would open: in the window, below the daily limit, data
  valid, no gate failed, score ≥ threshold, no tie, a side selected, a valid candidate price. For 9a, the step at
  `entryStart − stepMinutes` is evaluated with only the window-start check relaxed, and never opens.
- The confirmation count rises when the step is eligible on the same side as the previous step and the previous
  step is exactly `stepMinutes` earlier; an eligible step on the other side restarts it at 1.
- It resets to 0 on any ineligible step (below threshold, tie, data missing, stale or invalid, gate failed, invalid
  price, position open, daily limit reached, outside the window apart from 9a's pre-window step) and at the start
  of each day.
- When the count reaches `entryConfirmationSteps`, the spread is opened with strikes and credit computed from the
  current step's data only; nothing from the earlier step is reused, and nothing after the step is used.
- `entryConfirmationSteps` 1 (the default) reproduces version 3 exactly, including the trace.
- **Confirmation only on the replay grid.** With `entryConfirmationSteps` > 1, an entry can confirm only at a step
  time of the backtest grid (`entryStart` + k × `stepMinutes`, plus 9a's pre-window step as a first confirmation).
  Real-time evaluation accepts any time (e.g. 11:32); off the grid it does not open and reports
  `OFF_GRID_CONFIRMATION`, because the previous step there (11:27) is a pair the backtest never evaluates. Exit
  evaluation of a held position is unchanged and stays available at any time.
- **Real-time evaluation** is one call without memory. On the grid it recomputes the earlier step(s) from the same
  day's data cut at T − `stepMinutes` (and earlier if needed), with the position state and daily entry count at that
  time taken from the request's positions, as the backtest saw them before deciding. Parity tests give both the
  same pre-decision state at each timestamp: a request that already contains a fill at T has a different state
  from the backtest just before that fill, and is not a parity case.

### Trace (only when `entryConfirmationSteps` > 1)

Each entry-side step records `confirmationCount`, `requiredConfirmationSteps`, `pendingEntryDirection`,
`confirmationStatus` (`NOT_ELIGIBLE`, `PENDING`, `CONFIRMED`, `RESET`) and `confirmationResetReason`. A pending
signal has the decision reason `AWAITING_CONFIRMATION`. 9a's pre-window step is in the trace with reason
`PRE_WINDOW_CONFIRMATION`. With the default, none of these appear, so version 3's output is unchanged.

## Outcomes

Price-path outcomes are primary; simulated P&L is secondary and never a criterion (A006, D011). The E005 method is
reused (`scripts/compare-entry-candidate.py`), extended to all valid days.

| Group | Metric |
|---|---|
| Fixed-horizon risk (primary) | signed distance at 30, 60, 120 minutes in EM and points; near-strike exposure at 60 minutes (`distanceAt60mEm` ≤ 0.5 among observed trades); coverage per horizon |
| Close | in the money at the close; close distance |
| Full horizon (secondary) | breach, MAE, MFE, minimum distance, near-short bars; read with care, since later entries have shorter horizons |
| Frequency | trades, days with a trade, by period; entries by time; per valid day |
| Initial strike distance | points and entry EM; short delta |
| Confirmation | signals that confirmed, expired or reset (with reasons); confirmation delay of each entry |
| Simulated P&L (secondary) | net, expectancy per trade and per valid day, profit factor, max drawdown, stops; under the four symmetric pricing cells a = b ∈ {0.6, 0.8, 1.0, 1.2} |

### Day classification and matched trades

Every valid day is classified from the runs' day summaries (`details.days`), and all arms must have the same valid
dates: **matched trade** (both trade, at any time), **removed trade** (version 3 only), **added trade** (candidate
only; must be 0), **no trade**. Unlike E005, every date on which both trade is paired, whatever the entry times;
a later candidate entry is the expected effect, not an error (e.g. version 3 at 11:00 and the candidate at 11:05
is one matched trade with a 5-minute delay). For matched trades: same or changed side, entry-time difference,
initial-distance difference, and the paired differences candidate − version 3 at 30, 60, 120 minutes and at the
close, in EM and points, with better / worse / tie counts and medians, complete pairs only.

**Removed trades** are analysed with their version 3 outcomes against the kept trades (near-strike rate, close in
the money, 60-minute distance): did confirmation remove riskier trades or just fewer trades? Near-strike trades per
valid day are reported next to the per-trade rate. A lower trade count alone is never counted as an improvement.

## Data periods

Decisions use the development period (04-01 to 08-31; version 3: 95 valid days, 69 trades). The reference period
(09-01 to 11-24) is reported and can downgrade but not confirm. The best outcome on this data is
PENDING_VALIDATION; data after 2026-11-24 stays reserved for validation.

## Acceptance criteria (fixed before the run; each candidate separately; development period)

The E005 principles are kept; thresholds are reconsidered for this hypothesis. Rates are compared as exact
fractions (cross-multiplication); missing fixed-horizon values are never counted as safe.

1. **Less near-strike exposure at 60 minutes:** the candidate's near-strike rate is strictly lower than version
   3's (13 / 69). Equal is neither a pass nor a rejection.
2. **Matched trades, EM and points:** among complete 60-minute pairs, better on more days than worse (ties
   excluded), median paired EM difference > 0, and median paired point difference > 0.
3. **No worse at the close:** in-the-money-at-close rate not higher than version 3's (5 / 69); equal passes.
4. **Trade frequency:** at least 75 % of version 3's development trades (≥ 52 of 69). Persistence is expected to
   remove some trades; it must not work mainly by trading less. (E005 used 70 % for a change that was not meant to
   remove trades; 75 % is stricter because removal is part of this mechanism and must stay limited.)
5. **Initial distance:** median initial distance within ±0.05 EM of version 3's (0.693).
6. **Removed trades are not safer than kept ones:** the version 3 near-strike rate of the removed trades is not
   lower than that of the kept version 3 trades. If confirmation removed mainly safe trades, an improvement of the
   rest would not be a persistence effect. (Not testable with fewer than 5 removed trades; then it does not block.)

**Missing data:** INCONCLUSIVE if, in development, fewer than 90 % of either run's trades have a 60-minute distance,
or there are fewer than 25 complete 60-minute pairs.

**Verdict per candidate:** PENDING_VALIDATION if 1–6 hold; REJECTED if criterion 1 is strictly worse, or criterion 2
has more worse than better pairs in EM; otherwise INCONCLUSIVE. The reference period downgrades a development pass
to INCONCLUSIVE if its near-strike rate is strictly higher than version 3's reference rate (3 / 42) or its
60-minute EM pairs are worse more often than better; a negative point median alone is reported only.

The two candidates get separate verdicts. If both reach PENDING_VALIDATION, neither is preferred on this data;
choosing between them needs validation data.

## Checks (the run is invalid if any fails)

- Control (no confirmation settings) reproduces the archived version 3 run (compare script PASS).
- All runs from one clean commit (`git status --porcelain` empty before and after the build), same data and
  pricing hash; strategy configs differ only in `version`, the two confirmation settings, `trace` and
  `priceScenario`; each strategy/cell combination exactly once.
- The same valid dates in every run; the full 12-run matrix is required before either verdict is issued.
- No candidate trade on a version 3 no-trade date; on every matched date the candidate entry is not earlier than
  version 3's; 9b has no 10:00 entry.
- In the two traced candidate identity runs (9a, 9b): every entry's step is `CONFIRMED`, the previous step is in
  the trace, eligible on the same side, and exactly `stepMinutes` earlier.
- Every pricing run matches its own identity run (same strategy) on entry date, time, side and strikes, so no
  pricing run drops, adds or moves a trade.
- **9a / 9b consistency:** on every day on which 9a does not open at 10:00, 9a and 9b have the same trade (date,
  time, side, strikes) or both stay flat, within the same pricing cell. After the 10:00 evaluation their
  confirmation state is identical, so a difference would mean pre-window state leaking into later entries.

## Tests (Java and script)

Default reproduces version 3 (whole suite unchanged; trace unchanged); two consecutive call steps and two put
steps confirm; a side reversal restarts the count; below threshold, tie, gate, missing/stale/invalid data and an
invalid price reset it; a missing step (gap larger than `stepMinutes`) resets; the end of the window; the daily
limit; a new day; strikes and credit recomputed at the confirmed step; 9a confirms on 09:55 + 10:00 and never
enters at 09:55; 9b cannot confirm with 09:55; deterministic replay; no look-ahead (appending later data does not
change a decision); real-time evaluation equals the backtest decision at the same grid T given the same
pre-decision position and entry count, including a held position before T; an off-grid real-time request (11:32)
does not open and reports `OFF_GRID_CONFIRMATION`, while exits off the grid still work; settings validation (steps
≥ 1 integer; pre-window only with steps > 1). Script: every check above; the day classification from day
summaries; a fixture where version 3 enters at 11:00 and the candidate at 11:05 counts as one matched trade with a
5-minute delay; removed-trade criterion 6; no verdict without the full matrix; the verdict rules.

## Runs

Twelve runs from one clean commit: control, 9a and 9b at identity pricing (trace on), and each under a = b ∈
{0.6, 0.8, 1.2} (trace off).

## Limitations

- Persistence delays almost every entry by at least one step; 9a/9b do not fully separate persistence from delay.
- 69 development trades; exploratory even if every criterion passes.
- Pricing (D011) and the candle time convention (A005) affect both arms the same way.

## Design review (2026-12-01)

Strategy review of the revised design (external model): worth testing; three corrections and one added check,
all accepted:

| Finding | Response |
|---|---|
| P1: real-time accepts off-grid times (a test uses 11:32); looking back 5 minutes pairs 11:27 with 11:32, which the backtest never evaluates | Entry confirmation only on the replay grid; off-grid requests report `OFF_GRID_CONFIRMATION`; exits unaffected. Parity tests use the same pre-decision state |
| P1: the E005 script pairs only control trades before the candidate start and requires later trades to be identical; for E009 that gives zero pairs and flags normal delays | Days classified from day summaries, same valid dates required, every date where both trade is paired; 11:00 vs 11:05 fixture |
| P1: a CONFIRMED trace cannot be checked in the six untraced pricing runs | Checked in the two traced identity runs; each pricing run must match its identity run on entries; the full 12-run matrix is required before a verdict |
| Added check: 9a and 9b must agree on every day 9a does not open at 10:00 | Added, per pricing cell |

## Result

Twelve runs from clean commit `3623d42` (`git status --porcelain` empty before and after the build); all 19 script
checks PASS; the version 3 run reproduces the official run. Tables: [E009/result-3623d42.md](E009/result-3623d42.md).

| Criterion (development) | 9a | 9b |
|---|---|---|
| 1 near-strike at 60 minutes | wrong direction: 18/68 vs 13/69 | wrong direction: 19/68 vs 13/69 |
| 2 matched trades | wrong direction: 21 better, 28 worse, 19 ties; medians 0 | wrong direction: 28 better, 40 worse; −0.036 EM, −2.5 pt |
| 3 in the money at the close | fail: 5/68 vs 5/69 | pass: 4/68 vs 5/69 |
| 4 trade frequency | pass: 68 of 69 | pass: 68 of 69 |
| 5 initial distance | pass: 0.684 vs 0.693 EM | pass: 0.686 vs 0.693 EM |
| 6 removed vs kept | not testable (1 removed) | not testable (1 removed) |

Reference period: both downgrade conditions met for both candidates. Verdicts: **9a REJECTED, 9b REJECTED**.
Confirmation removed only one trade per period and mainly delayed entries by 5 minutes. Interpretation: A008.
