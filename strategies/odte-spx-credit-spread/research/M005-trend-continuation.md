# M005 — Trend continuation: replacing v3's exhaustion rules with persistent momentum (E017)

- Status: **APPROVED for an implementation plan** (user, 2026-12-03: the five design calls kept; E017 the only
  candidate; wording and two acceptance details revised, see "First review"). Plan:
  `docs/superpowers/plans/2026-12-03-m005-e017-trend-continuation.md`. Nothing is implemented or run.
- From: the user's decision on A018 (2026-12-03).
  - E016 is rejected. Its threshold, weight and state conditions are not retuned on this data.
  - The next experiment prioritizes **trend continuation** instead of trend exhaustion: one replacement entry rule,
    based on persistent directional momentum or on trend resumption after a pullback.
  - It looks at dynamic price behaviour, not absolute levels or distances.
  - All other v3 rules, weights, strike selection, exits and simulated pricing are unchanged.
  - Development data only; the reference and validation periods stay sealed.
- Category: ENTRY_SIGNAL
- Candidate: **E017 / config version 17**, branching from version 3.
- Data: development dates only (2026-04-01..08-31).

## What is replaced, and why this slot

E017 replaces the same two v3 rules as E016, the static exhaustion rules, with continuation rules. The sides keep
their meaning, and the points stay at 2 each:

| v3 rule (removed) | E017 rule (added) | Action | Points |
|---|---|---|---|
| `call-up-exhaustion` (`rallyFromLowEm` ≥ 0.5 and `minutesSinceHigh` ≥ 20) | `call-down-continuation`: a persistent **down**-move, so sell the call spread with the trend | SCORE_CALL | 2 |
| `put-down-exhaustion` (`dropFromHighEm` ≥ 0.5 and `minutesSinceLow` ≥ 20) | `put-up-continuation`: a persistent **up**-move, so sell the put spread with the trend | SCORE_PUT | 2 |

- **Why this slot:**
  - it keeps the comparison with E016 direct: the same slot, the opposite hypothesis;
  - the rest of v3 stays as it is.
- **Not this slot: the VWAP rules.** v3's entry side agrees with the VWAP side on 62 of 69 entries (M001), and 239
  of P20's 263 activations point the same way as the VWAP rule. E017 therefore evaluates the overall effect of
  adding these momentum points to the existing v3, not a direction signal on its own. Replacing the VWAP rules would change
  side selection broadly and mix two effects.

## Momentum facts

The rule uses E016's facts, which are already in the engine. They are looked up from the decision time T, with the
exact labels T − 5, T − 15 and T − 25 and no fallback:
- `spxMomPrev10mEm` (r0) and `spxMom10mEm` (r1);
- **one new fact:** `spxMom20mEm` = (close of the bar labelled T − 5 − close of the bar labelled T − 25) / `emDay`,
  the net 20-minute move.
  - It needs the same three bars, so it is present exactly when the other three facts are, and absent together with
    them.
  - It is needed because the rule types compare a field with a constant, and the rule tests the sum r0 + r1.
- **At the 10:00 step** the bars are those labelled 09:55, 09:45 and 09:35. They are available on 91 of 95
  development days, and no 09:30 bar is needed.

## The continuation rule (persistent directional momentum)

With the direction d = +1 for up and −1 for down, the rule for direction d holds when all three of these hold:
- d·r0 > 0: the previous 10 minutes moved with the trend;
- d·r1 > 0: the latest 10 minutes moved with the trend;
- d·`spxMom20mEm` ≥ 0.23: the net 20-minute move (computed directly from the two outer endpoints, as in Java
  and Python), in absolute value, is at least one 20-minute expected move. The
  two window conditions are strict; the 20-minute condition is inclusive.

**Threshold.** 0.23 is an approximation of √(20/390) ≈ 0.2265, fixed in advance. It comes from the unit argument,
like E016's 0.16, and not from
data.

**Rules (existing core rule types):**
- `put-up-continuation`: `All`(`spxMomPrev10mEm` > 0, `spxMom10mEm` > 0, `spxMom20mEm` ≥ 0.23) → SCORE_PUT;
- `call-down-continuation`: `All`(`spxMomPrev10mEm` < 0, `spxMom10mEm` < 0, `spxMom20mEm` ≤ −0.23) → SCORE_CALL;
- `onUnknown` is the default, NO_MATCH: missing facts give no points and no wait;
- the boundaries: both windows strictly with the trend, the 20-minute move inclusive.

**What it does and does not use.**
- **It uses:** direction persistence (two consecutive windows the same way) and the size of the net move, in emDay
  units.
- **It does not use:** distance from VWAP, the day's high or low, or the walls.
- **The two windows need not accelerate.** A move that keeps its direction counts whether it speeds up or slows down.

### Why not "trend resumption after a pullback"

That would need a trend reference before the pullback. With two 10-minute windows, "against, then with" cannot be told
apart from a V-shaped reversal. A longer reference, 30 minutes or more, is not available at the 10:00 step on days
without a 09:30 bar. For the record, the entry-time counts give that form 35 window steps and 7 changed days, of which
4 are removed or added.

## Entry-time counts (design, development only; entry identities only, no outcome or P&L)

**Source.** The D015 baseline `20261202-184054-98cce0f1` (development records) and the development candles, read
through the E016 exact-label loader with its guard. Every read was at or before 2026-08-31. The replay is v3's
entry checks, with the two exhaustion rules' points replaced.

**Variants counted** (to choose the form; no outcome was read):

| Form | Window steps TRUE (call / put) | At the 10:00 step | Changed days | Trades |
|---|---|---|---|---|
| **P20: both windows with the trend, net 20 min ≥ 0.23 (chosen)** | 133 / 130 | 5 / 9 | 27 | 79 |
| P10: both windows ≥ 0.16 with the trend | 22 / 15 | 1 / 0 | 5 | 68 |
| R: pullback ≥ 0.16, then resumption ≥ 0.16 | 9 / 26 | 1 / 1 | 7 | 69 |

**Why P20:**
- it is the persistent-momentum form;
- P10 changes 5 days, just at the scoring minimum (INSUFFICIENT is fewer than 5);
- R is not a clean resumption signal (see above).

**Expected activations (P20), also checked by the preview:** CALL / PUT window steps 133 / 130; at the 10:00
step 5 / 9; agreeing with the VWAP side 239 of 263.

**Expected entry identity changes (P20):**

| Class | Days |
|---|---|
| unchanged | 68 |
| earlier entry | 16 (9 same side, 7 other side; corrected, see below) |
| added trade (v3 no trade) | 10 |
| later, other side | 1 (05-18, +115 minutes) |
| removed | 0 |
| tie breaks | 0 |

- **27 changed days, 79 trades.** Entry time shifts: −245, −200, −185, −155, −125, −40, −35, −30, −25, −15, −15, −15,
  −5, −5, −5, −5 and +115 minutes.
- **Removal-only replay:** 4 changed days, as in E016 (3 removed, 1 later on the same side). All 27 of E017's
  changed days differ from the removal-only replay's identity.
- **Agreement with v3's VWAP side:** 239 of the 263 activations point to the side the VWAP rule already scores.
  - The rule mostly adds 2 points to a side v3 already leans towards.
  - That makes entries earlier or adds them, rarely delays them.
- **The E016 lesson applies.** E016's added and earlier entries did worse. E017's effect will also come mostly from
  added and earlier entries, so the decomposition reports them separately.

## Runs, checks and decomposition (as E016)

**Runs:**
- **8 development runs** (`--from 2026-04-01 --to 2026-08-31`) from one clean commit: v3 and E017 in the cells
  (entry, mark) (1, 1), (0.6, 0.6), (0.6, 1.0) and (1.0, 0.6).
  - The (1, 1) runs are traced.
  - The v3 cells are E004's configs.
- **CLI output** goes to log files, unread.

**Engine change:** one fact, `spxMom20mEm`.
- Tests:
  - its presence together with the other three facts;
  - a missing or invalid endpoint;
  - an invalid emDay;
  - the threshold boundary.
- v3 parity is checked step by step against the D015 baseline, which predates E016. The allowed fact-field
  differences are exactly the four momentum fields: `spxMom10mEm`, `spxMomPrev10mEm`, `spxMomChange10mEm` and
  `spxMom20mEm`. Each of the four is then checked separately against the independent candle preview.
- `spxMom20mEm` is computed directly from the two outer endpoints, (close T − 5 − close T − 25) / emDay, in both Java
  and Python, keeping the validity check of all three exact labels. Both sides use the same expression for the
  threshold.

**Checks, in order, with P&L only after the identity checks:**
1. Runs: period, dates, commit, hashes, configs, one trade per date.
2. Trace alignment and v3 step parity.
3. Fact parity: all four facts in both (1, 1) traces against the exact-label candle preview, in presence and value.
4. The preview is regenerated and checked against the identities file and the expectation above, including the
   removal-only replay and the entry-time shifts.
5. Entry identities:
   - the (1, 1) runs against the preview;
   - each cell against its own (1, 1) run;
   - the E017 rule results against the facts, with the old rules absent.
6. The two P&L reconciliations:
   - the control against the baseline;
   - the unchanged days in every cell.
7. Scoring.

**Decomposition:**
- the three arms: v3; v3 without its trades on the changed days; E017;
- per class, the removal and addition contributions, in every cell;
- the added trades on their own, with their share of the total difference ("not applicable" at 0);
- side switches marked in the daily detail;
- earlier entries split into **earlier, same side** and **earlier, other side** in the description (the criteria are
  unchanged). In A018, E016's three same-side earlier days were slightly better and the losses of the earlier
  group sat on the side-switch days; E017 keeps this split;
- the state of each activation reported: E016's state table (previous window ≥ 0.16 in the trend) plus a group
  **previous window with the trend but below 0.16** (for example 0.08 + 0.16 = 0.24 scores under P20). The groups'
  scoring counts must sum to P20's total activations (checked), so it is known which momentum states the rule
  fires on.

## Acceptance criteria (fixed before the run; as E016)

| # | Criterion |
|---|---|
| 1 | Net P&L, base cell (1, 1): E017 > v3 |
| 2 | Net P&L ≥ v3 in at least 3 of the 4 cells; a cell with an unresolved trade in either run does not count |
| 3 | Profit factor, base cell: E017 ≥ v3 |
| 4 | Maximum drawdown, base cell: E017 ≤ v3 |
| 5 | Expectancy per resolved trade, base cell: E017 ≥ v3 |
| 6 | Trades within 80 %–120 % of v3's: 56–82 (79 expected) |
| 7 | Changed days by entry identity, day P&L 0 without a trade, unresolved days listed and blocking; better than v3 on more days than worse |
| 8 | Near-strike rate at 60 min not higher than v3's; both denominators positive; a missing observation on a changed-day trade blocks it |

**Verdict, in priority order; the first matching row decides:**

| Order | Condition | Verdict |
|---|---|---|
| 1 | Fewer than 5 changed days | INSUFFICIENT |
| 2 | All changed days resolved **and** C7 has more worse days than better | REJECTED |
| 3 | No unresolved trade in the base cell **and** C1 fails | REJECTED |
| 4 | C1–C8 all pass | PENDING_VALIDATION |
| 5 | Otherwise | INCONCLUSIVE |

- With an unresolved trade in the base cell, C1, C3, C4 and C5 are not evaluable.
- No threshold, point value or condition is changed after the run.

## Limitations

- **The effect comes mostly from earlier and added entries** (26 of 27 changed days), the kind that did worse in
  E016. The entry time shifts reach −245 minutes, so the 79 trades sit near the top of the 56–82 band.
- **Overlap with the VWAP rule.** 91 % of the activations agree with the VWAP side. A rejection or a pass therefore
  says little about direction in itself; it concerns adding persistent-momentum points to v3's existing lean.
- **The P&L is simulated,** and the development period was seen before. The form and the threshold were fixed before
  any outcome, and the variant counts used entry identities only.
- **One form only.** Resumption after a pullback is not tested (see above).

## Design calls for review

1. **The slot:** replace v3's exhaustion rules, the same slot as E016, rather than the VWAP rules.
2. **The form P20:** both 10-minute windows with the trend, and a net 20-minute move ≥ 0.23 (√(20/390)).
3. **One new fact,** `spxMom20mEm`, looked up from T with the same exact-label rule.
4. **Resumption after a pullback is not chosen.** With two windows it cannot be told apart from a reversal.
5. **E016's checks, decomposition and criteria are reused unchanged,** with the band 56–82.
6. **Development only;** the reference and validation periods stay sealed.

**Correction (2026-12-03, before implementation was committed):** the original design count put all 8 side-switch days under "earlier, other side", including 05-18, which is later (+115 minutes) on the other side; corrected with the user's approval, 2026-12-03. 8 days switch side in all: 7 earlier and 1 later. The preview's stop check caught it. Nothing else in the counts changed, and the classification, rule and criteria are unchanged.

## First review (2026-12-03) — findings and changes

| # | Point | Change |
|---|---|---|
| 1 | Slot kept; VWAP wording | "v3's entry side agrees with the VWAP side on 62 of 69 entries"; 239 of 263 activations agree with it; E017 evaluates the overall effect of adding the momentum points to v3 |
| 2 | P20 and 0.23 kept | Both windows strictly with the trend; the net 20-minute move in absolute value ≥ 0.23, an approximation of √(20/390) fixed in advance; P10's 5 changed days are just at the scoring minimum |
| 3 | One new fact | `spxMom20mEm` from the two outer endpoints in Java and Python, with the three exact-label validity checks; tests for ±0.23, a zero window, and a missing middle endpoint removing all four momentum fields |
| 4 | No pullback-resumption form | Kept: two windows show only "against, then with", with no evidence of the trend before the pullback; P20 needs only the three existing bars at the 10:00 step |
| 5 | E016's checks, cells, decomposition and criteria kept | v3 parity's allowed fact-field differences list all four momentum fields, each checked against the candle preview; the state table gains a "previous window with the trend but below 0.16" group, and the groups' scoring counts must sum to P20's total; earlier entries described as same side or other side |
