# M011 — Where v3 most needs improvement: diagnosis and one round of pre-specified exploration (design)

- **Status after Phase 1 (user, 2026-12-03):**
  - Phase 1 was scored once. A025 is APPROVED (user, 2026-12-04).
  - Phase 2 is approved as E020 / X1 only. X2 does not run, because no group qualified.
  - E020 takes 8 runs: v3 and X1 once per cell.
  - The §6.1 X1 definition, the pricing model and the §6.4 criteria are used unchanged. The results are exploratory.
  - The extra reporting items are listed in A025 §7.
  - The design text below is unchanged.
- **Status: COMPLETED and CLOSED** (user, 2026-12-04). Phase 1: A025 APPROVED. Phase 2: E020 / X1, NO ADVANTAGE, REJECTED (NO-GO), A026 APPROVED. X1 is not tuned on the opened 146 days.
- **Revision 2** (2026-12-03). The user approved the two-phase structure with the corrections below, and
  authorized Phase 1 Tasks 1–7 in this session, followed by one independent final review. Before the opened data
  is scored, the formal run list is sent for review. Phase 2 starts only after A025 and the experiment registration
  are approved. M010 revision 1 is unchanged; its registration order is decided after the Phase 1 result.
- **From: the user, 2026-12-03.** Before M010 is registered, use the existing records to find where v3 most needs
  improvement, and allow one round of strategy exploration on the opened 146 days.
- **Revision 1 (user, 2026-12-03):**
  - **The ranking is gone.** Revision 0 picked the first rule that held. A006 already shows the combined P&L changing
    sign across the pricing cells, so that order would have picked pricing calibration in advance. Revision 1 gives
    three separate verdicts instead, for pricing, execution and strategy, and any of them can be opened at the same
    time.
  - **Phase 1 adds three diagnostics:** stop-path reconciliation, a pricing and cost stress test, and P&L
    concentration and stability.
  - **Phase 2 allows at most two pre-specified exploration experiments,** each one fixed version: an exit experiment
    and an entry or risk experiment.
  - **"Measured entry gap" is renamed "model–fill difference".** `positions` holds fills but no executable bid/ask at
    fill time, so the only thing it can measure is the difference between the model price and the actual fill.
- **Revision 2 (user, 2026-12-03):**
  - Expiry is the contract close, not the last valid bar. Truncated days are not computable. The intrinsic value is
    a settlement proxy. The early-close table is sourced and checked against Cboe's SPXW rule. M means "no touch
    under complete observation and settlement proxy out of the money".
  - The fixed-list reconciliation is separated from the X1 gate. The gate classifies each cell's own stops at that
    cell's stop times.
  - Execution uses only adverse model–fill differences. 0DTE status comes from the contract expiry, not the file
    date. Grid-time fills are summarized separately.
  - X1: exit times can still differ across cells. X2: a veto of v3's final OPEN, with no side switch and a fixed tie
    order.
  - Phase 2 reports C6/C8. Paired days are the common valid dates. Both experiments take 12 runs.
- Category: DIAGNOSIS (P&L attribution, pricing and execution), then EXPLORATION (at most two fixed strategy
  variants).
- **Fixed:**
  - v3 stays the official baseline. The pricing model is unchanged.
  - Only the opened data (2026-04-01..11-24) and existing records are used. The data after 2026-11-24 stays sealed,
    and 2026-11-25..12-02 is never read.
  - **There is no parameter search.** Each Phase 2 experiment is one fixed version. Its rule is either written here
    or taken from the fixed Phase 1 groups by a rule written here.
  - E018 and E019 stay REJECTED (NO-GO). Their direction and expansion thresholds are not reused.
  - An exploration result is not a candidate. The best it can do is enter the next candidate review. Adoption still
    needs a freeze and an A021/A022 validation window.
  - M010's prospective sample stays independent. Its rules on opened data, and the pause on candidate freezes while
    M010 collects, are unaffected.
- **Authorized now:** implementing Phase 1 Tasks 1–7 (code and tests) and one independent final review. There is
  no scoring run before the run list is approved, no backtest, no commit and no access to sealed data.

## 1. What is already known (not re-derived as new findings)

| Source | Finding | M011 adds |
|---|---|---|
| A005 (v3, 111 trades) | 34 stop-losses; 23 never touched the short strike through 15:45 | Per stop: aligned across the four cells, touch before the stop decision (completed bars only), touch after the stop up to the contract close, the settlement proxy and the maximum loss |
| A006 / E004 | The sign of the simulated P&L follows the mark error relative to the entry error. C1 (net positive) REVERSED. C3 (holding stopped trades to the close beats stopping) ROBUST, but the held stops are themselves negative in 9 cells. C5 and C7c: entry time and score effects | Which fixed groups change sign. Whether a rule that is **executable in advance**, applied to every trade, helps (Phase 2, X1), not the after-the-fact hold of C3 |
| A001 / D003 | Model about 1.71× the real fill at the user's 20 trades, April–July (entries only; median; range 0.20–2.46) | Entry and exit compared separately, against the model mid and the simulated fill, with a fixed matching rule and a count of unmatched records |
| D016 | `positions`: 21 real positions on 20 days, with fills and exits but no leg quotes; no quote source | Used here for diagnosis only (user, 2026-12-03). D016's own research still excludes them |
| M001 / A015 | Entry timing and strike distance are confounded | Entry-time groups are descriptive. An entry-time experiment (X2) reports its kept, removed and replaced trades |
| A024 | v3 base cell: 111 trades, net +286.18; −475.14 in development, +761.32 in the reference | Break-even extra cost per period |

## 2. Inputs (Phase 1)

- **The four v3 runs** from the clean commit `6974ee9` (A024; stage 5 confirmed that the base-cell trades equal
  D015's):

  | Cell (entry multiplier a, mark multiplier b) | Run |
  |---|---|
  | 1-1 (base) | `20261204-011356-60461730` |
  | 0.6-0.6 | `20261204-011406-c748fa3a` |
  | 0.6-1.0 | `20261204-011415-c2146c24` |
  | 1.0-0.6 | `20261204-011423-543ac7b8` |

- **The D015 run** `20261202-184054-98cce0f1` (horizon fields).
- **The raw candles and `positions`** of 2026-04-01..11-24 only. Every reader refuses any later date.
- **A read-only pricing call** (section 4.2). It prices a spread with the committed model and the engine's own market
  view at a given date, time, side and strikes. It is not a backtest.
- **Periods:** development 2026-04-01..08-31 and reference 2026-09-01..11-24, as in E017–E019.

## 3. Phase 1, part A — P&L attribution, concentration and stability

### 3.1 Fixed groups

| Dimension | Groups | Known before entry? |
|---|---|---|
| Exit reason | The **base cell's** exit reason (STOP_LOSS, TAKE_PROFIT, TIME, other), as fixed membership. Each cell's own exit reasons are also reported | No |
| Entry time | 10:00; 10:05–10:55; 11:00–11:55; 12:00 and later | Yes |
| Side | CALL, PUT | Yes |
| Entry score | The opened side's score: 5; 6 or more | Yes |

Entries are identical in the four cells (checked), so membership is the same trade set in every cell.

**Per group, cell and period** (development, reference, combined):
- count, net P&L, mean P&L and the largest single loss;
- **the sign flag:** the group's net P&L does not have the same sign in all four cells.

### 3.2 Concentration and stability

With one entry per day, each trade's P&L is its day's contribution. Per group, cell and period:
- **Top-loss shares:** the worst 1, 3 and 5 trades as a share of the group's gross loss, and the best 1, 3 and 5 as a
  share of its gross profit.
- **Leave-days-out:**
  - the group's net P&L after removing its single best day, and after removing its single worst day;
  - the same after removing the best two days and the worst two days.
  - A group is **one-day dependent** if removing one day changes the sign of its net P&L, and **two-day dependent**
    if removing two days does.
- **The "half of absolute P&L" rule is applied within one dimension at a time.** Groups inside a dimension do not
  overlap, so no trade is counted twice. A cell's "dominant groups" are the fewest groups of that dimension whose
  absolute net P&L adds up to at least half of the dimension's total absolute net P&L.

## 4. Phase 1, part B — Stops, pricing and costs

### 4.1 Contract close, settlement proxy and stop-path reconciliation

**The contract close is the expiry time** (revision 2).
- SPXW PM-settled options stop trading at 16:00 ET on the expiration day, or at 13:00 ET on a scheduled half day.
  They settle on the closing prices of the index components. Source: Cboe, S&P 500 Index Options Product
  Specifications, <https://www.cboe.com/tradable-products/sp-500/spx-options/spx-specifications/>, checked
  2026-12-03.
- **Scheduled early closes:**
  - The NYSE 2026 calendar has two early closes (13:00 ET): 2026-11-27 and 2026-12-24. Source: NYSE, Holidays &
    Trading Hours, <https://www.nyse.com/trade/hours-calendars>, checked 2026-12-03.
  - Neither falls in 2026-04-01..11-24, so every day in the window has a contract close of 16:00.
  - The script keeps this table, with its sources, as a constant.
- **The last valid bar is used for coverage only.**
  - A day whose last valid bar ends before the contract close is **truncated**.
  - On a truncated day the expiry value is **not computed**, and "no touch after the stop" is **not observed**. It is
    never recorded as "not touched".
  - A touch that is observed is still a touch.
- **The settlement proxy** is the close of the bar ending at the contract close (the bar labelled 15:55). The
  intrinsic value computed from it, clamped to [0, width], is labelled the **settlement proxy intrinsic**. It is not
  the official settlement value.

**Touch tests** (model-free; call: high ≥ short; put: low ≤ short).
- **Before the stop decision at T:** the bars completed at T, from the entry's first bar (D015's convention) through
  the bar labelled T − 5.
  - A stop at the first step after entry has no completed bar before the decision. That counts as a complete, empty
    observation.
  - The pre-stop observation is **complete** when every bar label in that span has a valid bar.
- **After the stop, through the contract close:** the bars labelled T through the contract close − 5. This
  observation is complete when every label has a valid bar.

**Classes** (from the path only; in this order):

| Class | Definition | Reading |
|---|---|---|
| T (touched) | A touch observed before the stop decision | The price path confirmed the stop |
| L (late touch) | Complete pre-stop observation with no touch, and a touch observed after the stop | The stop fired early, but holding would have carried real tail risk |
| **M** | **No touch under complete observation, before and after the stop, and the settlement proxy out of the money** | The loss came from the model mark, not from the price path |
| N (held, ITM proxy) | Complete observation with no touch, but the settlement proxy in the money (possible only through a gap at the close) | Listed for completeness |
| U (incomplete) | Any other case: a missing bar where no touch was observed, or a truncated day | Listed separately, never counted as M |

**Fixed-list reconciliation** (a per-trade comparison, separate from the X1 gate).
- The list is the base cell's STOP_LOSS trades, aligned by date across the four cells.
- For each trade:
  - in each cell, the exit reason, exit time and P&L;
  - its class, from the base-cell stop time;
  - the hold-to-expiry P&L, (entry fill − settlement proxy intrinsic) × 100, per cell, or "not computable" if the day
    is truncated;
  - the maximum loss of the spread, (width − entry fill) × 100, per cell.

**The X1 gate** (section 6.1) uses each cell's **own** stops, classified with **that cell's** stop times.
- Per cell and period: the class totals of stop losses.
- **Denominator:** the sum of the losses of all that cell's stops in that period, class U included.
- **M share:** the M losses divided by that denominator. U is listed separately.
- A cell and period with no stops (denominator 0) is **UNDECIDABLE**.

### 4.2 Pricing against real fills (`positions`)

**Inventory first.** For every position in a file up to 2026-11-24, record:
- the type and strikes, and the entry time, price and quantity;
- each exit's time, quantity and price, if a price field exists;
- **the contract expiry,** if any field states it.

**0DTE status comes from the contract expiry** (revision 2).
- A position is a 0DTE vertical only when a stated expiry equals the trade date.
- If no field states the expiry, the position is **"0DTE unverified"**. The entry date is not used as a proxy.
- Unverified positions are still matched and reported, flagged. Every summary is given for all matched records and
  for verified 0DTE records only. The verdicts use all matched records and state the unverified count.

The engine's parser reads exit times and quantities but no exit price, so whether exit prices exist is part of the
inventory.

**The read-only pricing tool** (a CLI command; JSON in and out).
- **Input:** a list of requests (date, time, side, short strike, long strike).
- **Output, per request,** either:
  - the step used, the time gap, the step's SPX and VIX, and the model price; or
  - the reason it could not be priced.
- **It uses the engine's own market view and pricer** with the v3 config, so it shares v3's age limits and VIX
  validation.
- **It refuses any date after a required `--to` bound.** M011 passes 2026-11-24.
- **Reproduction check, before any real position is priced:** pricing every base-cell v3 trade at its entry step must
  reproduce that trade's `entryPrice` exactly. If any trade differs, Phase 1 stops.

**Matching rule (fixed now).**
- **Times.**
  - Positions' times are New York time. Exit times carry a "Z" that does not mean UTC; this is the engine's existing
    reading.
  - The model is priced at the **latest valid 5-minute step at or before the fill time**.
- **The time gap** is the fill time minus the step time.
  - **At most 10 minutes are allowed.** A larger gap leaves the fill unmatched.
  - The gap is reported for every record.
  - **Fills at a grid time (gap 0) are also summarized separately.**
- **Strikes and side:** the position's own.
- **Entry:** the real credit against the **model mid** (the model price) and against the **simulated fill** (the model
  price − 0.05).
- **Exits, including partial closes.**
  - Each exit record is matched separately, at its own time, against the model mark and against the simulated exit
    fill (the model mark + 0.05).
  - Summaries are given per exit record and weighted by quantity.
  - The entry is matched once.
- **Unmatched records,** counted by reason:
  - not a vertical;
  - time missing or unparseable;
  - exit price missing;
  - quantity held to expiry with no closing fill;
  - no valid step within 10 minutes;
  - the pricing tool refused.
- **Report**, separately for entry and exit:
  - the model–fill difference in points;
  - the ratio real ÷ model;
  - the **adverse-oriented difference against the simulated fill:**
    - at entry, simulated − real (positive when the real credit was lower than simulated);
    - at exit, real − simulated (positive when the real debit was higher than simulated);
  - median, range and per-record values, by month;
  - matched and unmatched counts.
- **If no exit is matched,** the conclusions are limited to the entry credit.

### 4.3 Cost stress test (existing simulated trades; no re-run)

**Extra round-trip cost per spread, fixed grid:** 0.05, 0.10, 0.15, 0.20, 0.25 and 0.30 points.
- A trade closed by a fill pays the full amount.
- A trade settled at the close pays half, because it has the entry fill only.
- UNRESOLVED trades are excluded and counted.

**Per cell and period:**
- the net P&L at each grid point;
- the **break-even extra cost** x* = net P&L ÷ (100 × (closed trades + ½ × settled trades)), in points.

## 5. Phase 1, part C — Three verdicts (rules fixed now; evaluated independently)

Each line gets its own verdict and its own list of missing data. **None excludes another.**

| Line | PRIORITY when | OPEN when | Otherwise |
|---|---|---|---|
| **Pricing** (D003, D011, D016) | The base cell's net P&L, or the dominant groups of any dimension (section 3.2), change sign across the four cells; **or** the median real ÷ model-mid entry ratio lies outside [0.80, 1.25] on at least 10 matched entries. A large **favourable** difference also counts here | A smaller group changes sign | NOT INDICATED |
| **Execution and cost** | The base cell's combined x* is below 0.10; **or**, on at least 10 matched entries, the median **adverse-oriented** entry difference is positive and at least x*/2 | x* is below 0.10 in one period only, or the adverse median is positive on fewer than 10 matched entries | NOT INDICATED |
| **Strategy** | X1 or X2 qualifies (sections 6.1 and 6.2) | — | NOT INDICATED, and no experiment is run |

- **Only adverse differences are evidence of extra execution cost**: a real credit below the simulated fill, or a real
  debit above it. A real fill better than simulated is never counted as an execution cost. A large favourable
  difference supports the pricing check instead.
- **The missing data is listed for each line.** For example:
  - leg quotes while a position is held (D016);
  - exit fills with prices;
  - stated expiries;
  - real fills at v3's own strikes;
  - fills after 2026-11-24, which are sealed.

## 6. Phase 2 — at most two exploration experiments (each one fixed version)

### 6.1 X1: an exit experiment (fixed now)

**Rule.** The stop trigger changes from the model mark to the price path. Everything else is v3, including the rule
priority.

| | v3 | X1 |
|---|---|---|
| Stop | mark ≥ 2 × entry credit | a bar completed since entry has reached the short strike (call: high ≥ short; put: low ≤ short); the stop fires at the first evaluation with a valid mark after that |
| Take-profit (mark ≤ 0.25 × credit), TIME at 15:45, close rules, their order, entries and strikes | — | unchanged |

**Exit times can still differ across the cells** (revision 2).
- The touch signal is the same for a trade that is still open in every cell.
- But the take-profit is judged on the model mark, so it can fire at different times in different cells. A trade
  can take profit in one cell and still be open, and later stopped by a touch, in another.

**When X1 runs** (rule fixed now):
- The M share (section 4.1, each cell's own stops) is at least 0.5 **in both periods**.
- This must hold in **the same set of at least 3 of the 4 cells**: a cell counts only if it passes in both periods.
- An UNDECIDABLE cell and period does not pass.

**What it answers.** When an executable, path-based stop is applied to every trade, what happens to the return, the
drawdown and the tail? This is not the after-the-fact hold of A006 C3.

### 6.2 X2: an entry or risk experiment (rule fixed now; the group comes from Phase 1)

**X2 qualifies only if** a group known before entry passes all of these:
- **The groups:** the entry-time, side and entry-score groups of section 3.1. Both score groups, 5 and 6+, are
  eligible; A006 C7c is the reason for including the score dimension, but each group must still pass both periods on
  its own.
- **Size:** at least 10 trades.
- **Sign:** net P&L negative in all four cells, in both periods.
- **Stability:** not one-day dependent in either period.

**If several groups qualify,** the one with the largest combined net loss in the base cell is chosen.
- **Ties** are broken by this fixed order: the entry-time buckets in clock order, then CALL, PUT, then score 5, 6+.

**Implementation: a veto of v3's final OPEN** (revision 2).
- v3 decides as usual. When its final decision is OPEN and the proposed trade falls in the chosen group, the OPEN is
  turned into no trade.
- The group is judged on the proposed trade's entry time, its side, or the proposed side's score.
- The engine's existing per-day `OpenFilter` hook (M009) does this.
- **No side switch in the same step.**
- A later qualifying entry the same day is allowed. It is a **replacement**, and its cost is reconciled day by day.
- This gives a defined implementation for every group, including 6+.
- E018/E019 direction and expansion thresholds, any other fact or cut point, and combinations of groups are not
  allowed.

### 6.3 Registration and runs (each after approval)

- **Registration.**
  - After A025 (Phase 1) is approved, the user decides which qualifying experiments run.
  - Their configs, the expected identity checks and the count are committed once, before any run: this is the
    registration.
  - Nothing is changed after a run.
- **Runs**, from one clean registration commit:
  - the v3 control in each of the four cells, once;
  - each chosen variant in each of the four cells.

  That is 8 runs for one experiment, and **12** for both.
- **The v3 runs must equal A024's trades.**
- **Checks.**
  - X1's entries equal v3's (date, time, side, strikes) in every cell.
  - X2's kept trades equal v3's; every removed trade is in the chosen group.
  - Every manifest names the registered commit, has a clean engine, and has the same `dataHash` and pricing hash.

### 6.4 Evaluation (fixed now; exploratory)

**Per experiment, cell and period** (development, reference, combined):
- net P&L;
- the **paired daily P&L difference** (variant − v3) and its mean;
  - **the paired days are the valid dates common to both runs;** a day without a trade counts as 0;
  - a 95 % interval for the mean from the 5-day circular block bootstrap. M007 validated it for exactly this
    statistic; here it is descriptive;
- max drawdown, the worst trade, the sum of the worst 5 trades, and the stop count;
- the number of trades that changed;
- **C6 and C8** as defined in A021/A022, in the same table, for the candidate review.

**Extra detail:**
- X1: a per-trade comparison grouped by the stop classes T, L, M, N and U.
- X2: kept, removed and replaced trades, and a daily reconciliation of each replacement.

**Classification:**

| Result | Condition |
|---|---|
| **ADVANTAGE** | The mean paired daily difference is > 0 in both periods in all four cells, **and** in the base cell the max drawdown is not larger than v3's in either period |
| MIXED | The base cell's combined difference is > 0, but ADVANTAGE fails |
| NO ADVANTAGE | Otherwise |

- The worst trade, the worst-5 sum, C6 and C8 are always reported next to the classification. A larger tail is
  stated as a risk, even under ADVANTAGE.
- **ADVANTAGE allows at most entry into the next candidate review.** Adoption needs a freeze and an A021/A022
  validation window.
- **The order with M010 is a user decision.**
  - No candidate is frozen while M010 collects.
  - A validation window cannot overlap the M010 interval.
- The opened 146 days have been used many times, so every Phase 2 result is exploratory.

## 7. Outputs, checks and limits

**Outputs:**
- `research/M011/phase1-result-<commit>.md` and `.json`, from one scoring;
- for Phase 2, `experiments/E020/` (X1) and `E021/` (X2) with configs, a count, and `result-<commit>.md` and `.json`;
- A025 for Phase 1, and one analysis per Phase 2 experiment;
- lessons entries;
- index rows that only ever gain rows.

**Phase 1 checks:**
- the four runs' manifests: commit `6974ee9`, a clean engine, and `dataHash` and pricing hash equal to D015's;
- the base-cell trades equal D015's;
- entry identity across the four cells;
- every reader refuses dates after 2026-11-24;
- the pricing tool reproduces every base-cell entry price;
- the matching rule, the touch tests, the truncation rule and the cost arithmetic, tested on synthetic inputs.

**Before scoring, a formal run list is sent for review** (revision 2). It names:
- the commit;
- the input runs and their hashes;
- the commands;
- the output paths.

The opened data is then scored once.

**Limits:**
- **Real fills are few and chosen by the user,** about 21 positions with a mix of times and strikes. Statements about
  them are descriptive.
- **Model–fill difference, not pricing error.** Without quotes, the model's error and execution friction cannot be
  separated.
- **The four cells bracket the pricing error, not measure it.**
- **Group contrasts and Phase 2 results are exploratory.**
- **X1 still exits at model prices.** Its trigger is model-free, but its exit fills are not.
- **The settlement proxy** is the SPX close of the last bar, not the official SPXW settlement value.

## 8. Design calls (revision 2)

1. **Three independent verdicts** (pricing, execution, strategy). Execution uses adverse-oriented differences only.
2. **Groups:** exit reason (base-cell membership), entry time (four buckets), side, and entry score (5, 6+).
   Concentration uses top-k shares and leave-one/two-days-out. "Half of absolute P&L" is counted within one dimension.
3. **Expiry is the contract close** (16:00; 13:00 on a scheduled half day; none in the window). Truncated days are
   not computable. The intrinsic value is a settlement proxy. The stop classes are T, L, M, N and U; M requires
   complete observation.
4. **The fixed-list reconciliation is separate from the X1 gate.** The gate uses each cell's own stops and stop
   times, with all stop losses as the denominator, and UNDECIDABLE when there are none.
5. **Matching:** the latest valid step at or before the fill, at most 10 minutes, with grid-time fills summarized
   separately. Partial exits are matched per record. 0DTE status comes from a stated expiry, otherwise "unverified".
6. **Cost grid** 0.05–0.30 points per round trip. Settled trades pay half.
7. **X1 = the strike-touch stop.** Take-profit, TIME and the rule order are unchanged. Exit times can differ across
   cells.
8. **X2 = a veto of v3's final OPEN** for one qualifying pre-entry group: no side switch, later replacements allowed,
   and a fixed tie order.
9. **Phase 2:** ADVANTAGE, MIXED or NO ADVANTAGE. The v3 control runs once per cell, so both experiments take 12
   runs.
