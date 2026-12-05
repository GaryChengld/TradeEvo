# M016 — Conditional Early Exit & Loss Progression: research design

- **Status: revision 2 — Implementation Review approved; Phase 2 (parity, then coverage) authorized.**
  - **Revision 0** was approved in principle (user, 2026-12-04), with the comments recorded in §15 (M16-D1).
  - **Revision 1** and the Phase 1 implementation were approved at the Implementation Review (user, 2026-12-04),
    with the confirmations and additions recorded in §15 (M16-D2) and folded into this revision.
  - **Authorized now:**
    - a local commit of this design, the script, the tests and the index rows (no push);
    - Phase 2 from a new clean clone: P1/P2 once on real data, then, only if both pass, coverage once (§12).
  - **Not authorized:**
    - scoring (§12 Phase 3) and every economic evaluation;
    - fixing a real-data parity difference and running again;
    - backtests; changing v3, the engine or the pricing model; changing 15:45;
    - new strategy versions; optimization;
    - M017–M019;
    - reading sealed data (after 2026-11-24);
    - committing the Phase 2 outputs before their review; push.
- **From:** M015's Q6 (A029 §4, D10).
  - 24 of 34 v3 stops were BROKEN-TOWARD at the stop step.
  - 11 of those 24 entered that state only at the stop step itself.
  - A state seen at a stop is therefore not an early warning.
- **Category:** RESEARCH (position risk). There is no candidate.
- **Fixed constraints:**
  - v3 stays the official baseline: entries, strikes, scoring, TP, SL, TIME and the VWAP rule are unchanged.
  - **Earlier only.** A new exit can only close a position strictly earlier than v3 does. It never delays, replaces
    or cancels v3's exits and never loosens the stop.
  - **No parameter search.** Every definition below is fixed before any data is read.
  - The A021/A022 protocol is unchanged. Sealed data is never read.
  - M017, M018 and M019 stay in the backlog. Track B is not affected.

## 1. Objective

**The primary aim is active control of position risk.** It is not a higher win rate, and it is not predicting
reversals.

> The trading principle: avoid risk rather than wait for a reversal.

- **When to study an early exit:** the market conditions that supported the trade are gone, the trade is losing, and
  the loss keeps getting worse. Then M016 asks whether leaving before v3's stop is warranted.
- **When there is no new exit:** the conditions are gone but the loss is improving.
- v3's TP, SL and TIME exits always stay in force.

**What M016 hopes to achieve:**
- fewer large losses;
- a lower average loss;
- a smaller tail;
- a lower max drawdown;
- as many of v3's winning trades kept as possible;
- a better risk-return balance overall.

The win rate is not a goal.

**The question.** Does the joint condition (C, §6) identify risk better than either part alone (A, B)?
- C is first compared with v3 itself (§9.1).
- Only then is its added value over A and B assessed (§9.2).
- C beating A and B does not mean C beats v3.

## 2. What is already known (not re-derived)

- **A025.**
  - Of v3's 34 base-cell stops, 22 are M: the short strike was never touched, and the loss came from the model mark.
    The other 12 are L: a touch came after the stop.
  - M and L are after-the-fact labels. They are never inputs to M016.
  - 22 stops without a touch do not make those stops wrong.
  - Pricing is a PRIORITY: the sign of v3's net P&L depends on the pricing scenario.
- **A026 (E020, REJECTED).** A later stop traded many small losses for a few large ones. An exit change is judged by
  the trades it makes worse, by the tail and by the drawdown, not only by the losses it removes.
- **A029 (M015 Q6).**
  - BROKEN-TOWARD was present at 24 of 34 stops, and 11 of those formed at the stop step.
  - Winning trades were not compared.
  - BROKEN-TOWARD is a descriptive companion only (§5.6).
- **Opened data.** 2026-04-01 … 2026-11-24 (146 usable days, 111 base-cell trades) has been used many times. Every
  M016 result on it is exploratory.

## 3. Population, timing and sources

### 3.1 Population and time grid

**Population: all 111 v3 trades** in each of the four pricing cells (§7).
- That is 34 STOP_LOSS and 77 other exits in the base cell (A024, A025). The split of the 77 is taken from the runs
  in a later, approved phase; this design does not read it.
- The entries, strikes and entry times are identical in all four cells. A025 checked this, and the implementation
  checks it again.

**Time grid.** v3's evaluation steps every 5 minutes.
- Entries lie on the grid: the step `t0`.
- A position is evaluated at `t0 + 5, t0 + 10, …` until it closes. Past 15:45 it is evaluated until the close
  (16:00), as in the engine.

**Look-ahead.** At step T, only what the engine can see at T is used:
- candles labelled ≤ T − 5;
- intraday points with time ≤ T;
- GEX published by T;
- the mark at T.

Nothing after T and nothing after the trade's exit enters a signal.

### 3.2 Sources (read only in later, separately approved phases)

| Source | Gives |
|---|---|
| Base-cell run `20261204-011356-60461730` (`trace` true) | per step: `markPrice` while the base position is open, `ruleResults`, `callScore` / `putScore`, `facts` (spx, vwap, vix, add, `callWall`, `putWall`, …), `quality`, `decision`, `reason`; the trades |
| The other three cells' runs (A024, `trace` false) | their trades: entry fill, exit time, reason, exit fill, net P&L |
| `price-spreads` (`SpreadPriceProbe`) | the raw model price of a given spread at a given step (§7.2) |
| Raw candles 2026-04-01 … 2026-11-24 | M015's replay of the OR state (§5.6); the day's last candle, for a settlement at the close |
| v3 config, cell configs, `config/pricing-models.json` | rules, points, threshold, exits, slippage, commission, price scenarios, pricing |

## 4. v3's exit logic, replicated exactly

Every counterfactual is a replay of v3's own exit logic. These are the engine's rules, from `Evaluator.exit` and
`BacktestReplay`.

**At each held step T:**
1. **Mark validity.** If SPX or VIX is not VALID at T, v3 holds (`DATA_INSUFFICIENT`) and there is no mark.
   - Otherwise the raw model price m of the held spread is computed.
   - If m is not finite, m < 0 or m > width, v3 holds (`INVALID_PRICE`) and there is no mark.
2. **Scenario mark** (cells other than the base cell, §7.1).
3. **Exit order:**
   - (a) T > 15:45 gives TIME, recorded as `TIME_LATE` with the late minutes;
   - (b) mark ≥ 2.0 × entry fill gives STOP_LOSS;
   - (c) mark ≤ 0.25 × entry fill gives TAKE_PROFIT;
   - (d) a CLOSE rule (none in v3);
   - (e) T ≥ 15:45 gives TIME.
   - Otherwise v3 holds.
   - The engine's "entry credit" in the SL and TP tests is the position's entry fill, after slippage.
4. **Exit fill and P&L.**
   - The exit fill is max(0, mark + slippage).
   - Net P&L = (entry fill − exit fill) × 100 − 4 × commission.
5. **No priced step through the close.** The trade is settled at intrinsic against the day's last candle close
   (`SETTLED_AT_CLOSE`, 2 × commission, not scaled by the scenario). It is `UNRESOLVED` if no candle exists after
   the entry.

**Where the new exit sits.** It takes the place of (d), which is empty in v3.
- It is evaluated only at a step where v3 itself holds after (a)–(c), and only at T < 15:45.
- So an early exit is always strictly earlier than v3's actual exit.
- At a step where SL, TP or TIME fires, v3's result stands.
- At a step without a valid mark, nothing can fire.
- After an early exit there is no re-entry and no replacement trade.

## 5. Diagnostics

### 5.1 Entry Condition Snapshot (at the entry step t0)

- **Each score item for the held side** (`call-*` or `put-*`, and `positive-gamma`): its result (TRUE / FALSE /
  UNKNOWN) and its v3 points.
- **The entry score:** the trade's `callScore` or `putScore`.
- The threshold, 5.
- The entry facts, for description: spx, vwap, `spxVsVwapPct`, vix, `vixChange`, add, the walls, `rallyFromLowEm` and
  `dropFromHighEm`.
- The entry model price, the entry fill and `entryEmPts`.

### 5.2 Held-side rescoring (at each held step T)

**What is used.**
- v3's own rules and points, unchanged, for the **held side only**.
- **Non-wall items** (VWAP side, exhaustion, VIX change, ADD, gamma regime): the trace's `ruleResults` at T.
  - These depend only on the market at T, never on a position or a candidate.
  - A fact that the engine leaves out because its input is not VALID gives UNKNOWN, as in v3.
- **Wall items:** re-evaluated for the **held** short strike, with v3's comparison and data rules.
  - CALL: `shortStrike ≥ callWall`. PUT: `shortStrike ≤ putWall`.
  - The wall is used only when the engine's fact exists at T. That fact exists only when GEX was published by T and
    both walls are present (walls VALID).
  - Otherwise the item is UNKNOWN.
  - The trace's candidate strike is never used. No candidate strike is recomputed.
- **A rule that has no result in the trace at T is UNKNOWN, never FALSE.** No default creates INVALIDATED.
- **The source of every UNKNOWN is recorded** (revision 2):
  - `RULE_NOT_IN_TRACE`: the rule has no entry in `ruleResults` at T;
  - `RULE_UNKNOWN_IN_TRACE`: the engine evaluated it as UNKNOWN; the step's non-VALID inputs are listed with it;
  - `WALLS_NOT_VALID`: a wall item without the engine's wall fact;
  - `NO_TRACE_STEP`: a held step after 15:45, where the trace has no decision row.

**What is ignored.** The other side's score, the tie rule, the entry window, `maxEntriesPerDay`, credit checks and data
checks for entry. None of these is a holding condition.

**Three-valued score.**
- **Score_min:** UNKNOWN items earn nothing.
- **Score_max:** UNKNOWN items earn their points.
- **Thesis state at T:**
  - INVALIDATED if Score_max < 5;
  - HOLDS if Score_min ≥ 5;
  - otherwise UNKNOWN.
- A step where missing data could decide "< 5" is UNKNOWN. **UNKNOWN never triggers an exit.**

**Entry identity check (before any use).** For every trade, the recomputed held-side score at t0 must equal the
trade's entry score exactly.
- For this check UNKNOWN items earn nothing, as under v3's `onUnknown` NO_MATCH.
- Each recomputed item must also equal the trace's result at t0. There the candidate strike is the held strike.
- Any difference stops the run.

**Recorded at each held step:**
- Score_min, Score_max and the thesis state;
- **kept:** TRUE at entry and TRUE now;
- **lost:** TRUE at entry and FALSE now;
- **lost or unknown:** TRUE at entry and UNKNOWN now;
- **new:** not TRUE at entry and TRUE now;
- the UNKNOWN items;
- **Condition Loss Ratio:** CLR = (points lost) / (points TRUE at entry).
  - CLR is UNKNOWN when an entry-TRUE item is UNKNOWN now. Its bounds are reported.
  - CLR is descriptive only. There is no CLR threshold.

**Why both are reported.** Score < 5 is the operational definition, and it is not the same as "the entry thesis
failed":
- new items can keep the score at 5 or more while entry items are lost;
- an item that mattered only for timing, such as exhaustion, can drop out without any change in risk.

The kept, lost and new items show which case applies.

### 5.3 Current P&L (at each held step with a valid mark)

This is the net P&L v3's fill and cost model would realize by exiting at T.

**Five quantities are kept apart** (revision 2):

| # | Quantity | Definition | Used for |
|---|---|---|---|
| 1 | Raw Entry Model Price | the pricing model's value of the spread at t0 (the trade's `entryPrice`) | the source of 2 and 4 |
| 2 | Scenario Entry Price | base and a = 1: the raw price; otherwise min(width, a × raw) | the credit before slippage |
| 3 | Actual Entry Fill | Scenario Entry Price − slippage | P&L, SL (mark ≥ 2 × fill), TP (mark ≤ 0.25 × fill) |
| 4 | Scenario Entry Mark | `PriceScenario.mark` of the **raw** price with the intrinsic value at t0 | the first observation of §5.4 and the initial maximum |
| 5 | Scenario Current Mark | `PriceScenario.mark` of the raw mark at T with the intrinsic value at T | §5.3, §5.4, exits |

- Quantity 4 is never derived from 2 or 3. No multiplier is applied twice.

```
Estimated Exit Fill   = max(0, Mark_T + slippage)        Mark_T is quantity 5 (§7.1)
Estimated Net P&L     = (Entry Fill − Estimated Exit Fill) × 100 − 4 × commission
```

- **The loss state** means Estimated Net P&L < 0.
- These fields are recorded: the five quantities, the raw model mark, estimated exit fill and estimated net P&L.
- A raw model price difference is never treated as realizable P&L.

### 5.4 Persistent loss worsening (at each held step with a valid mark)

**Observations.** The marks on the cell's own scale (§7.1).
- **The first observation is the entry step t0:** the Scenario Entry Mark (§5.3, quantity 4), the raw entry model
  price on the cell's mark scale. In the base cell, and whenever b = 1, it is the raw entry model price itself. It is
  never the entry fill or the scenario entry price.
- A held step without a valid mark is a gap.

**Worsening at T** needs all of these:
1. **Three valid observations at consecutive steps:** Mark(T − 10) < Mark(T − 5) < Mark(T).
   - All three must exist.
   - A gap anywhere among them means no worsening at T.
   - The chain never bridges a gap.
2. **A new high:** Mark(T) > the highest valid observation at the steps **before** T, from t0 on.
   - The current mark is not part of that maximum.

**Details:**
- An equal mark is not a rise.
- A falling mark resets the count of consecutive rises.
- **Earliest possible step:** t0 + 10, using the entry observation, the mark at t0 + 5 and the mark at t0 + 10.
- No minimum size of a rise, no other number of steps, no loss percentage and no rolling window.

**Reported, descriptive only** (to show whether tiny moves trigger it):
- each rise Mark(T) − Mark(T − 5), in points and as a fraction of the entry fill;
- the total over the two rises.

**Signal B's loss condition** is Estimated Net P&L < 0 **and** worsening at T.

### 5.5 Price-path risk (independent check; not part of A, B or C)

**Per held step, from the trace's spx and vix at T:**
1. Raw signed OTM distance: CALL `short − spx`; PUT `spx − short`, in points.
2. That distance divided by the entry EM (`entryEmPts`).
3. That distance divided by the remaining EM:
   - EMrem(T) = spx × vix / 100 × √(max(1, minutes to 16:00) / (252 × 390)), as in the engine's trade EM.
4. SPX movement toward the short strike since entry: CALL `spx_T − spx_t0`; PUT `spx_t0 − spx_T`, in points and in
   entry EM.

**Two cautions:**
- EMrem shrinks as the close nears. The normalized distance changes even when SPX stands still, so a change in it is
  never read on its own as SPX approaching or leaving the strike.
- EM depends on VIX. The path lens does not use the option mark, but it is not fully independent of the risk
  estimate.

**Price Path Confirmation at a step T (fixed now):**
- the raw distance at T is strictly smaller than at T − 10, so SPX actually moved toward the short strike over the
  same 10 minutes as the mark's two rises;
- both spx values must exist; otherwise the confirmation is UNKNOWN.
- **Strict variant, descriptive only:** two consecutive decreases of the raw distance and a new minimum since entry.

**Path direction over the same 10 minutes** (revision 2; replaces revision 1's disagreement reasons):
- `TOWARD`: raw distance(T) < raw distance(T − 10); this is the confirmation;
- `UNCHANGED`: the two are exactly equal (no size threshold, no new parameter);
- `AWAY`: raw distance(T) > raw distance(T − 10); SPX moved away from the strike, which is never described as "no
  movement";
- `UNKNOWN`: either spx is missing (insufficient data).
- A missing confirmation is therefore one of UNCHANGED, AWAY or UNKNOWN, and is reported as which.

**At every trigger, reported separately:**
- whether the mark was persistently worsening, and the path direction;
- the actual changes over the 10 minutes: SPX, VIX, the raw distance and the EMrem-normalized distance, with the
  levels at T;
- **the VIX change is a co-observation only.** It is never given as the reason the mark rose.

**Robustness label** (per signal, base cell, combined period; a label, not a classification; independent of §9;
the ratio below is fixed now, before any result is read; computed only in the scoring phase):
- **PATH-CONSISTENT** if at least half of the signal's triggers are path-confirmed, **and** the Net Improvement
  (§8.3) summed over the path-confirmed triggered trades is > 0;
- otherwise **MARK-DEPENDENT**.

The trades whose losses had a path-confirmed trigger are reported apart from the rest.

### 5.6 BROKEN-TOWARD (descriptive companion only)

- **The source:** M015's state machine, unchanged, on the threatened side (CALL: OR High; PUT: OR Low).
- **The state at T** is the record as of step T, from bars labelled ≤ T − 5. No event confirmed later is used.
- **BROKEN-TOWARD** means BREAK_PENDING or HELD. Without a complete range, or without the current bar, it is UNKNOWN.
- **Reported:**
  - its first appearance during the trade;
  - the time from it to v3's exit, and to v3's stop;
  - its timing relative to the first thesis invalidation and to the first worsening;
  - how often it appears in winning trades;
  - whether it ends during the trade (recovery).
- It is not part of A, B or C. There is no Opening Range exit rule, and M015's definitions are unchanged.

## 6. Signals and the counterfactual

### 6.1 Signals (at a held step T < 15:45 where v3 holds and the cell's mark is valid)

| | Condition at T |
|---|---|
| Baseline | v3's exit logic (§4) |
| **A — condition only** | Estimated Net P&L < 0 **and** thesis INVALIDATED |
| **B — loss only** | Estimated Net P&L < 0 **and** persistent worsening |
| **C — combined** | Estimated Net P&L < 0 **and** thesis INVALIDATED **and** persistent worsening |

- All three share the same loss precondition.
- A and B are research controls that separate the added value. They are not recommended exit rules.
- **If the thesis is UNKNOWN**, A and C do not trigger at T, and the step is counted.

### 6.3 Logic consistency (revision 2; checked in every phase that computes signals)

- On every step, C = A ∧ B.
- A trade with a C trigger has A and B triggers, and C's first trigger is not earlier than A's or B's.
- Every trigger is a HOLD step strictly before 15:45 and before v3's exit, with an estimated loss.
- In scoring, the "still profitable but reduced" count must be 0 (§6.2).
- Any violation stops the run; it is an implementation error, not a result.

### 6.2 The counterfactual

**For each cell, trade and signal, v3's exit logic is replayed with the signal in slot (d):**
- the same entries, strikes, pricing, costs and exit priority;
- the exit comes at the **first** step where the signal holds;
- **exit fill** = max(0, cell mark + slippage); **P&L** = (entry fill − exit fill) × 100 − 4 × commission;
- the trade's result is that exit if there is one, and otherwise exactly v3's result.

**A consequence of the shared loss precondition:** every early exit realizes a loss, because its estimated net P&L
is below 0.
- A v3 winner that is exited early always becomes a loss.
- The "still profitable but reduced" count is therefore expected to be 0. It is reported anyway.

**First-appearance diagnostics** are recorded for every trade, whether or not an exit fires:
- the first step with thesis INVALIDATED;
- the first worsening step with P&L < 0;
- the first C step;
- the first BROKEN-TOWARD.

**Persistence or recovery after a first appearance** is described over the steps that v3 actually held:
- whether the condition is still on at the last held step before v3's exit;
- the first step at which it ended:
  - thesis back to HOLDS;
  - two consecutive mark falls;
  - BROKEN-TOWARD ended.

## 7. Pricing scenarios and parity

### 7.1 The marks

| Quantity | Definition |
|---|---|
| Raw model mark m(T) | the pricing model's value of the held spread at T (the engine's `pricer.price`), validated as in §4 step 1 |
| Cell mark | base cell (no scenario) and b = 1: m(T); otherwise clamp(I + b × (m − I), 0, width), with I the intrinsic value at the trace's spx at T. This is the engine's `PriceScenario.mark` |
| Entry fill | §5.3, the cell's own |
| Counterfactual exit fill | max(0, cell mark + slippage) |

**Each cell uses its own marks.** The base cell's mark is never used as another cell's exit price.

The scenario multiplier is applied once, to the raw model mark. The probe returns raw model prices only and refuses a
scenario.

### 7.2 Where the raw model marks come from

- **Base cell:** its own trace, which is the only cell with one. `markPrice` at every step while the base position
  is open (b = 1, so it is the raw mark).
- **The other three cells** have no trace (`trace` false in their configs). New runs to make one are not
  authorized.
  - Their scores and facts are the base trace's, because the market at T does not depend on the price scenario.
  - Their raw marks are the base trace's while the base position is open.
  - Where a cell's position stays open after the base cell's exit, its raw marks come from `price-spreads`.
- **Probe requests:**
  - each trade's actual short and long strikes;
  - the step time exactly, with `--max-gap 0`, so there is no fallback to an earlier step;
  - the probe's own market view at T: candles ≤ T − 5, the latest accepted VIX, the same validity rules;
  - the committed v3 config (no scenario) and `config/pricing-models.json`, so the pricing configuration and the time
    to expiry are the same;
  - `--to 2026-11-24`.
- **Probe results:**
  - a result at a step other than T, or no result, counts as "no valid mark" (`DATA_INSUFFICIENT`);
  - a refused or out-of-range price counts as `INVALID_PRICE`;
  - the cell scaling (§7.1) is applied afterwards, once.

### 7.3 Parity verification (in a later phase, before any diagnostic)

Fixed now; it runs only after separate approval.

**P1: probe against the base trace.** The probe prices every base-held step and the entry step of all 111 trades.
- At every base-held step with a mark:
  - the probe's step equals T;
  - its spx equals the trace's spx;
  - |probe price − trace `markPrice`| ≤ 1e-9.
- At every base-held step without a mark: the probe gives no valid mark, with the same reason as the trace
  (`DATA_INSUFFICIENT` or `INVALID_PRICE`).
- At t0: |probe price − the trade's entry model price| ≤ 1e-9, and the trace's entry candidate price equals it too
  (the initialization of quantities 1 and 4 in §5.3).

**P1 per cell: the scenario transforms** (revision 2), all four cells, all 111 trades:
- the entry fill rebuilt from the raw entry price (§5.3, quantities 2 and 3) equals the engine's (|Δ| ≤ 1e-9);
- at each SL, TP, TIME or TIME_LATE exit, the cell mark rebuilt at the exit step from the raw price (trace or
  probe) by `PriceScenario.mark` equals the engine's exit fill − slippage (|Δ| ≤ 1e-9).

**P2: replay against each cell's actual trades.** v3's exit logic is replayed without any new exit, in all four
cells, for all 111 trades. It must reproduce each trade's:
- identity: date, side, short and long strike, entry model price;
- entry time;
- entry fill (|Δ| ≤ 1e-9);
- exit time and exit reason, exactly;
- late minutes, exactly;
- exit fill (|Δ| ≤ 1e-9);
- net P&L (|Δ| ≤ 1e-6 USD).

- settlement value and settlement time, or UNRESOLVED, exactly as the engine.

**Stop rule.** Any difference beyond these tolerances stops the phase: a difference report is written, coverage does
not run, and no difference is fixed and run again. In that case no counterfactual result is claimed to be exact.

**What a pass does not show.** The base trace's marks and every cell's entry and original exit are verified. The three
other cells have no trace, so each intermediate mark of theirs is not verified on its own step by step. This limit is
stated in the parity report.

**Probe freshness.** `--max-gap 0` only stops the probe from answering a request with an earlier step. The market
view at T is built exactly as in the backtest (`MarketView.at`, the same parsing and validity and freshness rules),
so it changes nothing about data freshness.

The tolerances allow only for the JSON round trip of doubles. Python repeats the engine's double arithmetic in the
same order.

## 8. Measures (fixed now; exploratory)

### 8.1 Per signal, cell and period (development 2026-04-01 … 08-31; reference 2026-09-01 … 11-24; combined)

- Net P&L.
- **Paired daily difference (signal − v3):**
  - the days are v3's valid dates (`dataDates` without data errors);
  - a day without a trade counts as 0;
  - its mean and a 95 % interval from M007's 5-day circular block bootstrap (basic interval, B = 20000, seed
    20261203; descriptive).
- **Tail:**
  - maximum single-trade loss;
  - average loss;
  - the number of losses larger than one entry credit (loss > entry fill × 100);
  - worst 5 and worst 10 sums;
  - max drawdown.
- Mean holding time.
- Triggers by v3 exit reason, and triggers per held step.

Development and reference are always shown side by side. The combined figure never replaces them.

### 8.2 Winners (denominator: the cell's v3 winning trades, net P&L > 0)

- **Winner early-exit rate** = v3 winners exited early / all v3 winners. This is the primary rate.
- **Descriptive:**
  - winners exited early;
  - winners turned into losses;
  - winners still profitable with less profit (expected 0, §6.2);
  - the share of v3 winners among all early exits.

### 8.3 Benefit and cost (per signal and cell)

For each trade, ΔP&L = counterfactual net − v3 net.

```
Total Benefit   = Σ ΔP&L over trades with ΔP&L > 0
Total Cost      = Σ |ΔP&L| over trades with ΔP&L < 0
Net Improvement = Total Benefit − Total Cost
```

- **Loss Reduction:** Σ ΔP&L over v3 losing trades.
- **Profit Sacrifice:** Σ (−ΔP&L) over v3 winning trades.
- Each is reported separately for v3's winning and losing trades.

### 8.4 Tail-risk analysis (descriptive; selects nothing)

- **v3's worst 5 and worst 10 trades** in each cell, and **each scheme's own worst 5 and worst 10**.
- **For each of v3's worst 10 trades in the base cell:**
  - the entry score;
  - the first thesis invalidation;
  - the first worsening with a loss;
  - the first C;
  - v3's stop or exit time;
  - the minutes gained by each signal's exit;
  - the estimated net P&L at that exit;
  - the loss actually reduced.

  If a signal never fires before v3's exit, the record says so ("no earlier exit available").
- **Fast stops.** For every v3 stop:
  - the number of priced held steps with a loss before the stop;
  - the last pre-stop mark as a fraction of the stop level;
  - **one-step stop:** the previous valid step had estimated net P&L ≥ 0;
  - **fast stop:** there was a loss before, but worsening never held before the stop.

  These stops cannot be caught by persistent worsening, and they are counted.
- **For all winners:** how often each signal appears, and the profit it would give up.
- Successes and failures are reported alike. Worst 5 and worst 10 never choose a parameter and add no scoring
  threshold.

## 9. Classification and joint value (fixed now)

### 9.1 Signal against v3 (M011 §6.4, applied to A, B and C each)

Notation: D(c, p) = the mean paired daily difference (signal − v3) in cell c and period p. DD(p) = the base cell's max
drawdown in period p, of the signal and of v3, over that period's trades in date order.

| Result | Condition |
|---|---|
| **ADVANTAGE** | D(c, p) exists and is > 0 for **all four cells** and **both** p = development and p = reference, **and** in the base cell DD_signal(p) ≤ DD_v3(p) for both periods |
| **MIXED** | not ADVANTAGE, and D(base, combined) exists and is > 0 |
| **NO ADVANTAGE** | otherwise, including D(base, combined) ≤ 0 or not computable |

- D does not exist when a day of the period has an unresolved trade (no net P&L) in either series.
- The worst trade, the worst-5 and worst-10 sums, and the winner early-exit rate are always printed next to the
  classification.
- A larger tail is stated as a risk, even under ADVANTAGE.

### 9.2 Joint value (after §9.1)

**JOINT VALUE** holds only if all of these hold:
1. In the base cell's combined period, the mean paired daily difference C − A is > 0 **and** C − B is > 0.
2. Both differences are > 0 in at least 3 of the 4 cells (the base cell included).
3. In the base cell, C's winner early-exit rate is ≤ A's and ≤ B's.

Otherwise the reading is **NO JOINT VALUE**.

**Reading the two together:**
- The joint-value reading is always printed with C's §9.1 classification.
- JOINT VALUE together with NO ADVANTAGE means C beats its controls but not v3, and it supports nothing.

### 9.3 What any reading allows

- At most, a proposal to register one engine experiment (§13).
- Nothing on opened data is adopted. Nothing here may be used to tune any of these:
  - the score threshold, a CLR threshold, the number of rises or a rise threshold;
  - exit times;
  - new market-condition combinations;
  - the pricing model.

## 10. Confounders

| Confounder | Handling |
|---|---|
| Longer holdings give more chances to trigger | Triggers per held step; timings by exit reason |
| The mark is a model; 22 of 34 stops were mark-driven | Path lens and its robustness label (§5.5); four cells; M/L used only to describe, never as inputs |
| Winners often pass through a loss before TP | The winner early-exit rate with v3 winners as the denominator; profit sacrifice; recovery after a first appearance |
| A score item can flip with the adverse move itself | Items kept, lost and new; CLR; A against C |
| Exit slippage makes every early exit cost money | Included in the estimated net P&L and in the paired difference |
| Fast stops cannot be seen in advance | Counted (§8.4) |
| Small sample (111 trades, 34 stops), opened data | Day as the unit; descriptive intervals; no test; no SUPPORTED claim; definitions fixed now |

## 11. Expected limitations

- The work is exploratory, on opened data, with small samples that are split again by period and cell.
- P&L progression depends on the pricing model (A025). The path lens limits that but does not remove it, because EM
  uses VIX.
- **One trade per day.** The counterfactual is exact for v3's own trades, but it says nothing about trading after an
  early exit.
- Real exit fills can differ from mark plus slippage. A025 found real exit costs often below the simulated ones.
- A different reasonable definition could give a different answer. That is accepted rather than searched.

## 12. Phases (each approved separately)

0. **Design.** Revision 2 (this document).
1. **Implementation and synthetic tests. Done** (Implementation Review approved, M16-D2).
   - `scripts/m016-conditional-early-exit.py` and `scripts/test_m016_conditional_early_exit.py`.
   - The phase delivers every function in §4–§9, the parity checks of §7.3, the provenance of §12a, and the
     subcommands for the later phases.
   - Tests use synthetic data only. No real data, run file or probe output is read.
2. **Parity and coverage (authorized, M16-D2).** From a new clean clone, once.
   - P1 and P2 first. Any failure stops the phase (§7.3).
   - **Then coverage, once.** It may use holding times, marks and the estimated P&L internally. It reports:
     - **data:** held steps per cell; valid marks and their source (trace or probe) and the reasons for missing
       ones; thesis states and the UNKNOWN counts by item and source (§5.2); the trace's VIX, ADD and wall facts;
       spx and the path direction; the OR state;
     - **signals:** INVALIDATED and worsening frequency; A, B and C trigger trades and steps by v3 exit reason,
       period and side; trigger times after entry and by clock hour; overlap of triggered trades across cells;
     - **early-exit availability:** the earliest trigger; minutes before v3's exit; trades whose first raw
       condition falls only at v3's exit step; trades with no condition before the exit;
     - **v3 stop timing:** stops 5 and 10 minutes after entry; stops with no worsening loss before or at them; stops
       whose first worsening loss is the stop step; stops with a worsening loss before them; stops with a C trigger
       strictly before them;
     - **BROKEN-TOWARD:** steps with the state, its first available time, and its timing relative to the first
       invalidation and the first worsening loss;
     - **the logic checks of §6.3.**
   - **Not in coverage:** counterfactual net P&L, loss reduction, profit sacrifice, PF, expectancy, max drawdown,
     worst-5 / worst-10 changes, winner versus loser early-exit comparisons, the classification and the joint-value
     economics. No signal definition changes after coverage.
   - The other cells' held steps after the base exit use the base trace's market rows (scores, walls, VIX/ADD) and
     the OR records, which do not depend on the position. Their availability is counted; where a row or fact is
     missing it is UNKNOWN and recorded as a data limitation, never filled.
3. **Scoring, once (later approval).** §5–§9 from a clean clone, with full provenance.
4. **Analysis**, then the user's decision.

### 12a. Provenance (from the first run on)

Every output records the following, as M015's repair established (A029 lessons):
- **Commit and tree:** the implementation commit, a clean tree, and `core.autocrlf=false`.
- **Code:** the design document's path and SHA-256, and every script file the run loads, in sorted order:
  - the main script;
  - helpers loaded with importlib, found by following module references transitively.
- **Inputs:** each run file's runId and SHA-256 (the base and three cells), and each config's SHA-256 (v3 and the
  cell configs).
- **Pricing:** `config/pricing-models.json` SHA-256, and each run manifest's `pricingHash`, which must agree.
- **JAR and probe:** the JAR's SHA-256, and the probe request and result SHA-256 values.
- **Raw data:** the SHA-256 of each file read, and one overall hash.
- **Pinned before any real data is read** (revision 2; a mismatch stops the run before a run file is parsed):

  | Input | SHA-256 |
  |---|---|
  | run 1-1 `20261204-011356-60461730.json` | `55c1a97a4464a612076a897fdfd58d132f2cf7ca4fadd2115aaa4da7515a3b60` |
  | run 0.6-0.6 `20261204-011406-c748fa3a.json` | `e8da665d9fd8610f838971e25f3a4f974123783d10d4eb1b6d97ce3f0ce4b131` |
  | run 0.6-1.0 `20261204-011415-c2146c24.json` | `6c394e385560a21c078b3e2f6f3c300d2709c0b0e9e36c5b5a430e1c7600965a` |
  | run 1.0-0.6 `20261204-011423-543ac7b8.json` | `a06591edb34b7e68c2cfe8e9a461ade189de9603c944df33639ec5f1a5970916` |
  | v3 config | `7051c9138fa8a87f53f978f3d652955119a27beb86c06ea6c5792362a40e6913` |
  | E004 `a0.6-b0.6.json` | `3acfa61f636d8350021bdc6883af2576de03c9198c39f7a04681647878631dc9` |
  | E004 `a0.6-b1.0.json` | `18827cdba4abddd13d4a2ae5613ff53def09d227279130c37f7551b26dc379f9` |
  | E004 `a1.0-b0.6.json` | `e3696ee9ed3590ad731968d268dcca401c594476b8967a8e93e8b8335b386518` |
  | `config/pricing-models.json` (LF, commit blob) | `932458277ec0ab178bdc57680235cbc46d5dcce2e34372d643bf443cfe3815ce` |

  The run hashes are A025's; the config hashes are the commit blobs at `2755f0d`.
- **Checks:**
  - every provenance check runs before any data is read;
  - the code binding is checked again at the end, and a change stops the run with no output;
  - outputs are create-only.

## 13. After M016 (not part of this design)

If C reads ADVANTAGE, the user may register one engine experiment.
- **The experiment:** v3 plus one CLOSE rule with C's fixed definition.
- **The checks:** 8 runs, under M011 §6.3 and §6.4, with the A021/A022 C6 / C8 table.
- **Prerequisite:** an engine change for the mark history, reviewed separately.
- **Adoption** would need a freeze and a validation window on data not used before. Sealed data stays sealed until
  that protocol opens it.

- **M017 (Late-session Risk Exit)** is registered as a direction only: 15:45 against an unconditional 15:00 exit
  against an exit after 15:00 near the short strike. It stays BACKLOG, as do M018 and M019, and none is mixed with
  M016. TIME stays 15:45 here.

## 14. Implementation notes

- **Documentation Clarification (M16-D2).** The engine's "entry credit" in the SL and TP tests is the entry fill,
  after slippage: SL when mark ≥ 2 × fill, TP when mark ≤ 0.25 × fill. Where the strategy README says "entry
  credit", it means this fill. Only the wording is clarified; v3 is unchanged.
- **The Scenario Entry Mark** (§5.3, quantity 4) is approved (M16-D2): every observation of §5.4, the first
  included, is on the same cell's mark scale.
- **Signals never fire at T ≥ 15:45.** At 15:45 v3's TIME exit comes at the same step. After it, any priced step is
  v3's own TIME_LATE exit.

## 15. Decisions recorded

| ID | Decision |
|---|---|
| M16-D0 | **Registration** (user, 2026-12-04, after A029). M016 "Conditional Early Exit & Loss Progression" is the next research focus.<br>- The hypothesis: thesis invalidated ∧ P&L < 0 ∧ loss persistently worsening. An improving loss gives no trigger.<br>- TP, SL and TIME are always kept; a new exit can only be earlier.<br>- Controls A, B and C on all 111 trades.<br>- Design only at that point. M017–M019 stay in the backlog. v3 is official; A021/A022 are unchanged; no sealed data. |
| M16-D2 | **Implementation Review approved** (user, 2026-12-04), with these confirmations and additions, now in revision 2:<br>- **v3 exit logic:** entry credit = the entry fill after slippage; SL mark ≥ 2 × fill, TP mark ≤ 0.25 × fill; mark validity, TIME_LATE / SL / TP / TIME, settlement and UNRESOLVED kept; a new exit only at a v3 HOLD before 15:45; a same-step v3 exit keeps v3's result. README wording registered as a Documentation Clarification; v3 unchanged (§14).<br>- **Entry mark:** five quantities kept apart; the Scenario Entry Mark comes from the raw price with the entry intrinsic, applied once; tests in all four cells, a ≠ b included (§5.3, §5.4).<br>- **Three-valued score:** approved; a missing rule result is UNKNOWN, never FALSE; no default creates INVALIDATED; UNKNOWN sources counted; wall items use the held strike; CLR descriptive (§5.2).<br>- **Worsening:** accepted as defined; v3 stop-timing counts added to coverage (§12).<br>- **Path:** fixed confirmation accepted; direction TOWARD / UNCHANGED / AWAY / UNKNOWN; VIX co-observed only, never a cause; actual changes kept; ratio criteria fixed before results; not part of A/B/C (§5.5).<br>- **Four cells:** base trace + probe + `PriceScenario.mark` approved, no new traces or backtests; `--max-gap 0` limits request matching only; position-independent market rows after the base exit, gaps recorded, never filled (§7.3, §12).<br>- **P1/P2:** tolerances 1e-9 price and 1e-6 P&L; entry initialization, scenario transforms, exit-step marks, trade identity and settlement added; any failure stops with a difference report and no rerun; the limit of a pass is stated (§7.3).<br>- **A/B/C:** unchanged; logic consistency checks are hard stops (§6.3).<br>- **Coverage:** once after P1/P2 pass, contents and exclusions fixed (§12). Tail analysis stays in scoring.<br>- **Scope:** TIME 15:45; M017 registered as a direction (§13); M017–M019 BACKLOG.<br>- **Authorization:** local commit of design, script, tests and index rows; then Phase 2 from a clean clone. Not authorized: scoring, economics, backtests, new versions, changing v3 or pricing, optimization, M017–M019, sealed data, committing Phase 2 outputs before review, push. |
| M16-D1 | **Revision 0 approved in principle** (user, 2026-12-04), with these comments, now in revision 1:<br>- **Objective:** risk control, not the win rate (§1).<br>- **Q1:** held-side score < 5 is the operational definition. Kept, lost, new and UNKNOWN items and CLR are recorded, CLR descriptive only. v3's rules and points, the held side and the held strike are used; no candidate strike; no comparison with the other side; entry restrictions are not holding conditions. The entry identity check applies. UNKNOWN never triggers (§5.2).<br>- **Q2:** P&L is measured from the entry fill, with v3's exit fill and costs (§5.3).<br>- **Q3:** two strict consecutive rises over three consecutive valid marks, plus a new high above the previous maximum (current mark excluded, starting from the entry model mark). The rise sizes are reported. No search (§5.4).<br>- **Q4:** the path lens is an independent check with four measures. The confirmation rule, the disagreement reasons and the robustness label are fixed now, and EM's VIX dependence is stated (§5.5).<br>- **Q5:** wall items are re-evaluated for the held short strike with v3's wall rules unchanged; no wall data gives UNKNOWN.<br>- **Q6:** each cell uses its own marks. The probe uses the held strikes with no fallback step and the multiplier applied once. P1 and P2 parity with fixed tolerances, and any difference stops (§7).<br>- **Q7:** A, B and C share the loss precondition, and A and B are controls. The classification is spelled out, and C is compared with v3 first. Winners use v3 winners as the denominator. The benefit and cost decomposition is fixed. Days are paired, and the periods are shown separately (§8, §9).<br>- **Q8:** BROKEN-TOWARD is descriptive only, using the state as of T, with M015 unchanged (§5.6).<br>- **Original exit logic:** replicated completely (§4).<br>- **Tail analysis:** §8.4.<br>- **Limits:** §9.3, §11.<br>- **Authorization:** revision 1 and Phase 1 (implementation and synthetic tests) only; provenance from the start; no real data, parity runs, coverage, scoring, backtest, engine change, new version, sealed data, commit or push. M017–M019 stay in the backlog; v3 is the baseline; Track B is unaffected. |
