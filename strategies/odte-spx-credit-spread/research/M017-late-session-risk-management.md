# M017 — Late-session Risk Management: research design

- **Status: DESIGN revision 1, with the Implementation Review confirmations (M17-D2).** It is bound from the first
  formal run on and is not changed after it.
  - **Authorized** (user, 2026-12-05):
    - M17-D1: revision 1; the implementation and synthetic tests (§11 phase 1);
    - M17-D2: the confirmations below; the final tests; a local commit; a clean clone; reuse of M016's probe; one
      real-data P1/P2; and, if it passes, one formal coverage (§11 phase 2).
  - **Not authorized:**
    - formal scoring or any counterfactual economic evaluation; regenerating the probe; backtests;
    - changing v3, the engine, the pricing model, the entry time window, K, the 15:00 start or the 15:45 mandatory
      exit;
    - parameter search, including any K other than 1.0; a new strategy version;
    - starting M018–M021;
    - reading sealed data (after 2026-11-24);
    - push, or committing the parity and coverage results before their review.
- **From:**
  - the Dynamic Position Risk Management backlog (user, 2026-12-04);
  - the direction registered at the M016 Implementation Review;
  - the M016 closure (A030);
  - the revision 0 review (M17-D1, §15).
- **Category:** RESEARCH (position risk, late session). There is no strategy candidate. "Candidate" below names an
  exit variant compared with v3.
- **Fixed constraints:**
  - v3 stays the official baseline: entries, strikes, scoring, TP, SL, pricing and the entry window are unchanged.
  - **Earlier only.** A variant can only close a position strictly earlier than v3 does, at a step where v3 holds. It
    never delays, replaces or cancels v3's exits, never changes an exit reason and never loosens the stop.
  - **The entry set is fixed:** the same 111 v3 trades, with the same identity, entry time, strikes, entry fill and
    costs. There is no re-entry after an early exit.
  - M017 is independent of M016: no M016 signal, score or mark-worsening condition is used.
  - The A021/A022 protocol is unchanged. Sealed data is never read. M018–M021 stay in the backlog. Track B is not
    affected.

## 1. Question

Does keeping a v3 position's risk after 15:00 earn enough extra return? The study does not try to predict the market's
direction after 15:00, and it does not assume an earlier exit is better.

- **Positions in profit at 15:00:** is the remaining credit worth the near-expiry risk?
- **Positions at a loss at 15:00:** is it worth carrying the late-session risk at all?

| | Exit rule from 15:00 on |
|---|---|
| **Baseline — Original v3** | v3 unchanged: SL, TP and the 15:45 mandatory TIME exit, with TIME_LATE, settlement or UNRESOLVED as in the engine |
| **Candidate A — 15:00 Existing-position Mandatory Exit** | every position already held at 15:00 (opened at or before 14:55) that v3 still holds at the 15:00 step is closed there (§4.2) |
| **Candidate B — Remaining-EM Near-strike Exit** | a position already held at 15:00 is closed at the first step from 15:00 to 15:40 where its signed short-strike distance is at most 1.0 remaining EM (§4.3); otherwise v3's exits |

- **Candidate A's name is exact.** A does not close v3's 15:00 entries (§4.1). It therefore does **not** guarantee that
  no position is open after 15:00. A strict 15:00 flat-account rule would need an entry cutoff, which is M018's
  question and is not combined here.
- **The economic trade-off:**
  - A gives up the last time decay of every late position to avoid all of its near-expiry risk.
  - B tries to give up only the positions where SPX is close to the short strike relative to the move still possible.
  - The study measures both sides: the continuation value kept or lost, and the near-expiry tail avoided.

**Lessons carried over from M016 (A030):**
- **Loss reduction and profit sacrifice are reported per trade**, together. An early exit that cuts losses can still
  cost more on the winners.
- **Distance and the option mark reflect the same SPX move.** B uses one price lens (distance) and adds no second
  confirmation of the same move.
- **A rule's reach is stated before testing.** A 5-minute rule cannot act inside a step. A 15:00 rule cannot act on
  positions that v3 has already closed, or on positions opened at 15:00.

## 2. What is already known (not re-derived)

- **The v3 settings** that matter here:
  - `entryStart` 10:00, `entryEnd` 15:00, `exitBy` 15:45, `stepMinutes` 5, `maxEntriesPerDay` 1;
  - SL at mark ≥ 2 × entry fill, TP at mark ≤ 0.25 × entry fill;
  - slippage 0.05, commission 0.
- **Exit order** (the engine's `Evaluator.exit`):
  - invalid SPX or VIX → HOLD `DATA_INSUFFICIENT`;
  - an invalid raw price → HOLD `INVALID_PRICE`;
  - then the scenario scaling;
  - then T > `exitBy` → TIME (recorded TIME_LATE), SL, TP, a CLOSE rule, and T ≥ `exitBy` → TIME.
- **Exit and settlement fills:**
  - exit fill = max(0, mark + slippage); net P&L = (entry fill − exit fill) × 100 − 4 × commission;
  - settlement is the intrinsic value at the day's last candle close, at 16:00 (2 × commission);
  - UNRESOLVED when no candle follows the entry.
- **Timing of an entry:**
  - An OPEN at step T is first checked for an exit at T + 5. So a 15:00 entry cannot be closed at 15:00.
  - Setting `exitBy` to 15:00 would close a 15:00 entry at 15:05 as TIME_LATE. M017 therefore does **not** model
    candidate A as `exitBy = 15:00`.
- **Expiration:**
  - The engine takes the expiration time of day from the pricing configuration (`time.expiration` in
    `config/pricing-models.json`, 16:00), the same for every day. It has no per-day early-close handling.
  - The trace's `minutesToClose` fact is the minutes from T to that expiration.
  - M017 uses the same expiration and adds no special-day rule (§4.4).
- **Pricing:**
  - The default model is Black-Scholes, with a VIX-based IV multiplier that depends on the time to expiration.
  - Late-session marks are therefore the model's, with its time handling (§10). The pricing model is not changed.
- **M016 (A030):**
  - The reconstruction (the base trace, `SpreadPriceProbe` at the held strikes with `--max-gap 0`, and
    `PriceScenario.mark` per cell) reproduced every cell's original exits exactly (P1/P2).
  - That infrastructure is reused here (§6). M016's parity is **not** taken as proof that M017 is correct: M017's own
    replay must pass its own P1/P2.
  - The number of v3 positions still open at 15:00 is **not** known yet and is not read in this phase.

## 3. Population, cells, periods and groups

- **Population:** the 111 v3 trades of the four A024 runs (2026-04-01 … 2026-11-24), in all four pricing cells:
  1-1 (base), 0.6-0.6, 0.6-1.0 and 1.0-0.6.
  - No cell is excluded. Each cell uses its own marks and its own v3 exits.
- **Periods:** development 2026-04-01 … 08-31; reference 09-01 … 11-24; combined.
- **Groups**, per cell (each trade is in exactly one):

| Group | Definition | A and B |
|---|---|---|
| `CLOSED_BEFORE_1500` | v3 exits before 15:00 | v3 unchanged |
| `ENTRY_1500` | opened at the 15:00 step | v3 unchanged (§4.1); reported separately |
| `V3_EXIT_AT_1500` | opened at or before 14:55; v3 exits at the 15:00 step (SL or TP) | v3 unchanged (§4.5) |
| `HELD_PAST_1500` | opened at or before 14:55; v3 holds at the 15:00 step (with or without a valid mark) | A and B may act |

- **"Held at 15:00"** = `V3_EXIT_AT_1500` ∪ `HELD_PAST_1500`: the position is open at the 15:00 evaluation.
- An entry after 15:00 cannot occur under v3 (`entryEnd` 15:00). One would stop the run.

## 4. Variants

### 4.1 Positions opened at 15:00 (M17-Q1, decided)

- Both A and B keep v3's exits for a 15:00 entry. There is no same-step OPEN / CLOSE, no forced exit at 15:05 and no
  exclusion. The entry window is unchanged.
- The group is reported on its own (count, v3 outcome).

### 4.2 Candidate A — 15:00 Existing-position Mandatory Exit

- **Applies to:** `HELD_PAST_1500` only.
- **Scheduled exit:** the 15:00 step.
  - If the cell's mark at 15:00 is valid, the position is closed there: exit fill = max(0, cell mark + slippage); net
    P&L as in §2. The reason is `EARLY_A`.
- **No valid mark at 15:00** (M17-Q8, decided):
  - A closes at the first later step before 15:45 where v3 holds and the mark is valid (15:05 … 15:40).
  - If v3 exits first (SL or TP at a step with a valid mark), or no such step exists, v3's result is kept and A is
    recorded as not executed.
  - **Recorded per trade:** the scheduled exit time (15:00), the actual eligible exit time, the delay in minutes, the
    15:00 missing-mark reason (`DATA_INSUFFICIENT` or `INVALID_PRICE`), and whether the variant exit was finally not
    executed (with the reason `V3_EXIT_FIRST` or `NO_VALID_STEP_BEFORE_1545`).
  - A later mark is never used to fill in the 15:00 price, and a fill at 15:00 is never assumed.
- A has no parameter.

### 4.3 Candidate B — Remaining-EM Near-strike Exit (M17-Q3 and Q4, decided)

- **Applies to:** `HELD_PAST_1500` only.
- **Condition at step T:**
  - 15:00 ≤ T < 15:45 (checked at 15:00, 15:05, …, 15:40);
  - v3 holds at T (§4.5);
  - the step is valid (below);
  - **D3(T) = signed distance / EMrem(T) ≤ K, with K = 1.0** (inclusive).
- **Exit:** at the first step where the condition holds, with the fill and P&L of §4.2. The reason is `EARLY_B`.
  - No second step of confirmation, no wait for recovery.
  - If the condition never holds, v3's exits apply, including the 15:45 mandatory exit.
- **Validity (M17-Q8, decided).** A step is valid for B only if all of these hold:
  - the cell's mark is valid;
  - SPX is a finite positive number as of T;
  - VIX is a finite positive number as of T;
  - EMrem(T) is a finite positive number.
  - Otherwise B does not act at that step (recorded with its reason) and judges again at the next step. UNKNOWN is not
    "no risk".
- **ATM / ITM:** a touched strike (D1 = 0) or an ITM position (D1 < 0) gives D3 ≤ 0 and always meets the condition.
- **Nothing else is required:** no P&L < 0, no entry score, no mark worsening, no BROKEN-TOWARD, no VIX rise, no ADD
  confirmation.
- **K = 1.0 is the only formal threshold.** It is a simple prior on a stated risk scale (the remaining one-sigma move),
  not a fit to historical returns. No other K (0.5, 0.75, 1.25, 1.5, 2.0 or any other) is computed or tested. K is not
  changed after coverage, whatever the sample size; a small sample is reported as a limitation.

### 4.4 The distance measure (M17-Q2, decided)

**Inputs at step T:** SPX and VIX as of T, from the engine's market view at T (the base trace's facts where a trace
step exists, otherwise the probe's, which uses the same market view and validity rules). No later bar is used.

| Quantity | Definition |
|---|---|
| D1, raw signed distance | CALL: short strike − SPX; PUT: SPX − short strike. Positive = OTM, 0 = ATM, negative = ITM |
| D2, entry-EM distance | D1 / entry EM (`entryEmPts`) |
| Remaining minutes | expiration − T, with the expiration from the pinned pricing configuration (16:00) |
| EMrem(T) | SPX_T × VIX_T / 100 × √(remaining minutes / (252 × 390)) |
| **D3, remaining-EM distance** | D1 / EMrem(T) — B's measure |

- The **actual held short strike** is always used. No candidate strike is recomputed.
- **Expiration.** The engine has no per-day expiration, so 16:00 applies to every day, as in the engine. The
  replay stops if the pinned pricing configuration's expiration is not 16:00. In parity, every trace step used must
  have `minutesToClose` equal to the remaining minutes (§6).
- **What D3 is not:**
  - EMrem is a risk proxy, not the option's implied volatility and not an exact probability.
  - EMrem shrinks as time passes, so with SPX and VIX unchanged an OTM position's D3 grows. D3 is not a gamma measure
    by itself, and a larger D3 does not guarantee a lower actual risk.
- **Reported for every checked step and at 15:00:** D1, D2, D3, the remaining minutes and the current VIX.

### 4.5 Exit priority (M17-Q7, decided)

- v3's own handling comes first at every step, unchanged: pricing validity (DATA_INSUFFICIENT, INVALID_PRICE),
  TIME_LATE, SL, TP, TIME at 15:45, missing data and settlement.
- A or B can trigger only where v3's action at that step is HOLD, and only strictly before v3's own exit.
- If v3 exits at the 15:00 step (SL or TP), v3's result and reason are kept (`V3_EXIT_AT_1500`).
- The variant exit sits where a CLOSE rule sits in the exit order: after SL and TP, before the 15:45 TIME exit.
- No re-entry after a variant exit.

## 5. Diagnostics (per trade held at 15:00, each cell; scoring phase only)

### 5.1 State at 15:00

For each `HELD_PAST_1500` and `V3_EXIT_AT_1500` trade:
- entry fill, entry time, holding duration to 15:00;
- the 15:00 estimated exit fill and estimated net P&L (when the 15:00 mark is valid);
- the original exit time, exit reason and final net P&L;
- D1, D2, D3, the remaining minutes (60), EMrem and the current VIX;
- the **remaining profit potential** (M17-D2): (current estimated exit fill − zero-mark estimated exit fill) × the
  contract multiplier (100), both with the same fill, slippage and cost model as the net P&L (so the cost terms
  cancel). It is the theoretical extra return from the current valid mark down to a zero mark.
  - It does not mean that this return would be earned, or that a real market would let the spread be closed at zero.
  - When the current mark is already low, it can be very small.
  - It is an important descriptive measure for this study and never part of candidate B's condition.

### 5.2 Continuation value

- **Continuation value = original final net P&L − estimated net P&L at the 15:00 exit.**
  - > 0: holding added return; < 0: holding cost return; v3 exits at 15:00 give exactly 0.
  - None when v3's result is UNRESOLVED.
- **Three labels, kept apart** (M17-D2); the same labels give candidate A's status on a `HELD_PAST_1500` trade:
  - **`EXACT_1500`:** the 15:00 mark is valid.
  - **`DELAYED_VALID_STEP`:** the 15:00 mark is missing and the first valid exit step comes later. The value is
    computed at that step and labelled with it: it is the extra return or loss of holding on **from the delayed
    step**, never an exact 15:00 continuation value.
  - **`NO_VALID_EXIT`:** no variant exit can be made before 15:45 (v3 exits first, or no valid step). There is no
    continuation value.
- **The missing interval is recorded:** the steps from 15:00 without a valid mark, with their reasons, and the
  unvalued minutes before the delayed step. A missing 15:00 mark does **not** mean there was no risk between 15:00 and
  the delayed exit. No later price is used to fill it in.
- If the sample allows, the exact and delayed samples are reported separately, for the continuation value and for the
  risk proxy (§5.4).

### 5.3 Pre-defined descriptive groups at 15:00 (exact sample)

These are descriptive only. They add no trading condition.

| Family | Groups |
|---|---|
| P&L at 15:00 | `LOSS`: estimated net P&L < −10 USD; `BREAKEVEN` (near breakeven): −10 USD ≤ P&L ≤ +10 USD; `PROFIT`: P&L > +10 USD. The ±10 USD band is v3's round-trip slippage cost (2 × 0.05 × 100) |
| Distance at 15:00 | `ITM_OR_ATM`: D1 ≤ 0; `NEAR`: D1 > 0 and D3 ≤ 1.0; `FAR`: D3 > 1.0; `UNKNOWN`: no valid D3 |

Per group: count, sum, mean, worst and best continuation value, and v3's exit reasons.

- **The P&L band is descriptive only** (M17-D2). It is not the economic breakeven: a net P&L of exactly 0 remains the
  true economic breakeven. The band is never part of an exit condition, and no other band is tested.

### 5.4 Realized Late-session Risk Proxy

There is no real gamma data. The observed changes are a **realized late-session risk proxy**, not a measured option
gamma: they describe only the observed price and mark changes. They use only the **original holding path**: from the
anchor step (15:00 for `EXACT_1500`, A's first valid step for `DELAYED_VALID_STEP`) to v3's own exit step. Prices
after v3's exit are not position risk and are never used. For a delayed anchor, the unvalued minutes before it are
reported with the proxy, and the exact and delayed samples are summarized apart.

- the maximum adverse mark change (mark − anchor mark, highest), in USD;
- the maximum favorable mark change (anchor mark − mark, highest), in USD;
- the largest single 5-minute adverse mark change (between consecutive valid steps), in USD;
- the largest raw adverse SPX move toward the short strike (anchor D1 − D1, highest), in points;
- whether SPX reached the actual short strike at a step (D1 ≤ 0), on the 5-minute steps only;
- the realized extra gain or loss of the actual exit (the continuation value).

### 5.5 The candidates on each trade

- A: executed or not, exit time, delay, P&L; B: trigger time, D3 at the trigger, the checks before it and their
  validity, P&L; each candidate's minutes before v3's exit.

## 6. Method and parity (M17-Q6, decided)

- **Offline counterfactual replay, as in M016:** v3's exit logic is replayed on each cell's own marks, and the
  variant is placed as in §4.5. There is no new backtest and no engine change.
  - **Marks:** the base trace's `markPrice` while the base position is open. After the base exit, or for steps the
    trace lacks, the marks come from `SpreadPriceProbe` at the held strikes, with `--max-gap 0`, the v3 config and
    `config/pricing-models.json`.
  - `PriceScenario.mark` is applied once per cell. All four cells are included.
- **Probe source (decided, M17-D2): M016's committed parity record, probe requests and probe results are reused.**
  Java is not rerun, the JAR is not rebuilt and no backtest is run. A fresh probe would need a separate approval; the
  script keeps that path, but it is not used. Any hash mismatch, missing or duplicate result, or a step that cannot
  be reproduced stops the phase with a report: no probe is generated and no other step's data fills a gap. Line
  endings are never normalized and no recorded hash is changed. The probe results must still have their original
  SHA-256 `05c34ffcf249f20ba40711d6674ef16f4799dc99db901f5f1073904bf301d40a` after the provenance repair. The checks
  run before any price is used:
  - the content SHA-256 of M016's parity record (`b8db7c10…`), probe requests (`97b1e5f4…`) and probe results
    (`05c34ffc…`), pinned in the script;
  - M016's record names the same runs, configs and pricing configuration (pinned SHA-256), the same run
    `pricingHash`, and the JAR that produced the probe (`45e6d830…`);
  - **data source:** the raw-data binding of the days M017 reads equals M016's (`9b105566…`, 111 files);
  - **coverage:** every probe step M017 needs (each trade's entry step and every step to 16:00, at the held side and
    strikes) is among the requests and has exactly one result.
  - The record states which source was used.
- **P1/P2 parity first,** with M016's tolerances (price 1e-9, P&L 1e-6 USD). It must reproduce, in all four cells:
  - every base-trace mark and reason, every entry price, SPX where trace and probe overlap;
  - every entry fill and every exit-step mark (rebuilt from the raw price);
  - every trade's identity, entry time, strikes, entry fill, exit time, reason, late minutes, exit fill and net P&L,
    including settlement and UNRESOLVED;
  - the expiration: the pricing configuration's `time.expiration` is 16:00, and `minutesToClose` = expiration − T at
    every trace step used; 15:45 is never the expiration reference for EMrem;
  - **as-of inputs** (M17-D2), at every trace step from the entry to 15:45: the facts' time is T; SPX and VIX are in the
    facts exactly when their data-quality status is VALID; no input's age is negative (no source after T); VIX
    equals the probe's wherever both exist (SPX is compared by M016's P1);
  - **the held strikes:** the trace's entry step opened the trade's side, short strike and long strike;
  - **EMrem:** on every `HELD_PAST_1500` trade at every step 15:00–15:40 with a trace step, the replay's SPX and VIX are
    the trace's, and EMrem rebuilt from the trace's own SPX, VIX and `minutesToClose` equals the replay's;
  - the logic consistency below.
- If the configuration, the trace or the expiration differs from what is expected, the phase stops and reports. No
  historical data, engine behavior or research definition is changed to pass.
- **Logic consistency** (checked in parity and in every later phase that replays; these are checks, not economic
  criteria):
  - the four groups are mutually exclusive and together hold all 111 trades in each cell; each trade's group is
    recomputed from the v3 trade alone;
  - every A or B exit is at a v3 HOLD step with a valid mark, at or after 15:00, before 15:45 and strictly before v3's
    exit (so no SL, TP or TIME exit is delayed), on a `HELD_PAST_1500` trade; every B trigger is at or before 15:40
    and has D3 ≤ 1.0;
  - A and B never act on `ENTRY_1500`, `CLOSED_BEFORE_1500` or `V3_EXIT_AT_1500`: those trades are identical to v3;
  - if B executes, A executes, no later than B. Each variant is built on its own copy of the original holding path:
    A's earlier exit never shortens the path B is judged on;
  - A's status (`EXACT_1500`, `DELAYED_VALID_STEP`, `NO_VALID_EXIT`) matches its exit;
  - every trade without a variant exit is identical to v3.
- **Stop rule:** any failure stops the phase with a difference report. There is no fix-and-rerun, and no coverage
  after a failed parity.
- **Limit:** the three non-base cells have no trace, so their intermediate marks are not verified step by step. A
  pass verifies what can be checked and the original exits.

## 7. Measures (fixed now; exploratory)

**Variants:** Original v3, Candidate A, Candidate B. All on the same valid trading days; a day without a trade counts
0; trades without a variant exit are identical to v3.

**Per variant, cell and period (development, reference, combined):**
- net P&L; the mean paired daily difference against v3, with a descriptive block-bootstrap interval;
- profit factor (gross profit / gross loss); expectancy (mean net P&L per resolved trade); win rate;
- max drawdown; average loss; maximum single-trade loss; worst-5 and worst-10 sums;
- mean holding time;
- loss reduction (on v3's losers) and profit sacrifice (on v3's winners), per trade, summed (A030 §11);
- the number of trades each variant closed early, with their v3 outcomes.

**Populations reported:**
1. all 111 trades (the strategy-level effect);
2. the trades held at 15:00;
3. A's and B's actual trigger groups;
4. trades that A closes early and B keeps;
5. trades that B closes after 15:00 (trigger later than 15:00);
6. the 15:00 entries (v3 only).

**B against A:** paired daily B − A per cell and period.

**Tail near expiry:** the 10 trades with the worst continuation value per cell, each with its 15:00 state and what A
and B did.

Effect sizes and sample counts are always reported with any label.

## 8. Classification (M17-Q5, decided)

Each variant is classified against Original v3 separately, with M016 §9.1 (M011 §6.4) unchanged. D(cell, period) is
the mean paired daily difference variant − v3.

- **ADVANTAGE:** D > 0 in every cell (1-1, 0.6-0.6, 0.6-1.0, 1.0-0.6) in both development and reference, **and** the
  base cell's max drawdown under the variant is not larger than v3's in either development or reference.
- **MIXED:** not ADVANTAGE, and the base cell's combined D > 0.
- **NO ADVANTAGE:** otherwise (including a base combined D ≤ 0 or not computable).

**B against A, read only after both classifications against v3:**
- **DYNAMIC VALUE:** the base cell's combined mean paired daily B − A > 0, **and** B − A > 0 in at least 3 of the 4
  cells, combined;
- otherwise **NO DYNAMIC VALUE**.
- B better than A does **not** mean B is better than v3. The dynamic value is interpreted only next to both
  classifications against v3.

**Reading rules:**
- Development and reference results, effect sizes and sample counts are reported, not only the labels.
- If few positions are held at 15:00, the uncertainty is stated. A small sample is never handled by lowering the
  criteria.
- A reading allows no adoption. An ADVANTAGE would at most allow an engine experiment, registered separately (§13).

## 9. Confounders

- **Pricing scale.** The cells differ in how the mark relates to the fill, which changes the stop and TP distances
  (A030 §7). Results are read per cell, and scale effects are not read as market effects.
- **Selection.** Positions still open at 15:00 are survivors: neither TP nor SL fired for hours. They may differ in
  distance, side and entry time from the rest.
- **Entry time.** Late entries have little time to reach TP and less time value. The 15:00 group (§4.1) is kept
  apart.
- **VIX.** D3 and the marks depend on VIX. A VIX change is co-observed, never given as a cause.

## 10. Expected limitations

- **Model prices.** Model marks, not quotes (D003, D011). Near expiry the model's time handling and IV multiplier
  (Black-Scholes with `timeSlope`) decide much of the mark, and real late-session spreads (wider bid/ask, pin effects)
  may differ most there.
- **Granularity.** The 5-minute evaluation leaves moves within a step out of reach. A strike touch is seen only at a
  step. No intrabar order is inferred from OHLC.
- **Small samples.** The group held at 15:00 may be small, especially per period and cell. The intervals are
  descriptive.
- **Opened data.** The study is exploratory on opened data. K = 1.0 was fixed before any distance at 15:00 was seen.
- **D3 is a proxy.** See §4.4.
- **Settlement.** Positions left open settle at the last candle's close. This is the engine's convention, not a real
  settlement process.
- **Candidate A's reach.** A cannot close a 15:00 entry (§4.1), so it is not a flat-account rule.

## 11. Phases (each approved separately)

0. **Design.** Revision 0 (reviewed), this revision 1.
1. **Implementation and synthetic tests** (authorized, M17-D1):
   - `scripts/m017-late-session-risk.py`, reusing M016's replay, probe and provenance code;
   - provenance pinned from the start;
   - synthetic data only. Required cases: a 14:55 entry, a 15:00 entry, SL or TP at 15:00, a missing mark at 15:00, a
     first B trigger at 15:40, the 15:45 mandatory exit, ATM / ITM / OTM, D3 exactly 1.0, an UNKNOWN VIX, EMrem
     shrinking with time, the CALL / PUT mirror, the four cells, and unchanged trades without a new exit.
   - Then the Implementation Review (approved, M17-D2).
2. **Parity, then coverage, once** (authorized, M17-D2), from a clean clone of the implementation commit (§12), with
   M016's probe (§6).
   - One P1/P2 run first (§6). If it passes, one formal coverage without a further approval; if it fails, stop.
   - **Then outcome-free coverage, reporting only** (each count with its denominator, as a share of all trades of the
     cell and of `HELD_PAST_1500`):
     1. per cell: `CLOSED_BEFORE_1500`, `ENTRY_1500`, `V3_EXIT_AT_1500`, `HELD_PAST_1500`;
     2. data at 15:00: valid marks, SPX, VIX, EMrem and D3, with the missing and invalid reasons; the same validity at
        every B step, with the steps skipped as invalid;
     3. candidate A: exact 15:00 exits, delayed exits and their delay minutes, `NO_VALID_EXIT`, and v3 exiting first;
     4. candidate B: triggers at 15:00, triggers 15:05–15:40, never triggered (checks to 15:40, or v3 exiting first),
        and the trigger times;
     5. A and B: both, A without B, B without A, neither, the same step, B later than A, and the B − A minutes;
     6. the sample by period (development, reference), by side (CALL, PUT) and by cell; the distance groups at 15:00
        as counts.
   - **Not in coverage:** the 15:00 P&L groups, remaining profit potential, continuation value, counterfactual net
     P&L, loss reduction, profit sacrifice, profit factor, max drawdown, tail improvement, ADVANTAGE / MIXED / NO
     ADVANTAGE or DYNAMIC VALUE. Parity's P&L comparison of the original trades is replay verification, not scoring,
     and neither parity nor coverage is used to compare A and B economically.
   - A small sample at 15:00 is reported as it is. K, the 15:00 start and the period are not changed by anything
     coverage shows.
3. **Scoring, once** (not authorized yet). §5 and §7–§8, from a clean clone with full provenance.
4. **Analysis**, then the user's decision.

## 12. Provenance (from the first run on)

As M016 §12a (A030):
- **Run environment** (M17-D2): a clean clone of the implementation commit with `core.autocrlf=false`; the clone stays
  clean before and after each run, and the outputs are written outside it. Only opened data (to 2026-11-24) is read.
- **Code and inputs:**
  - the implementation commit, a clean tree and `core.autocrlf`;
  - the design and every loaded script and helper module, by SHA-256: the M017 script, the M016 helper and every
    other project module they load (not the M017 script alone);
  - each run file and config, and `config/pricing-models.json`, pinned by SHA-256 before any data is read;
  - the raw-data hashes;
  - the JAR and the probe requests and results (and, for a reused probe, M016's parity record);
  - the chain parity → coverage → score, each record naming the previous one by SHA-256.
- **Checks:**
  - every check runs before data is read, and the code binding is checked again at the end;
  - outputs are create-only.
- **Byte-for-byte records** (A030 lesson):
  - new JSON and Markdown outputs are written by the script as UTF-8 with LF line endings, sorted keys and a two-space
    indent; the format is fixed before the first write and the SHA-256 is taken of those bytes;
  - the existing `.gitattributes` protection is kept;
  - before a commit of bound records the staged bytes are checked, and after it they are verified from a fresh clone.
  - No general infrastructure is developed for this.

## 13. After M017 (not part of this design)

- If a variant reads ADVANTAGE, the user may register one engine experiment for it, as a separate decision:
  - **A** needs an exit-time setting that exempts 15:00 entries (§4.1);
  - **B** needs a held-strike distance fact for a CLOSE rule.
  - A strict 15:00 flat-account rule would need coordination with an entry cutoff (M018).
- Adoption would need a freeze and validation on data not used before. Sealed data stays sealed until that protocol
  opens it.
- M018 (14:00 entry cutoff) stays a separate study and is not combined with M017's result.

## 14. Decisions

| ID | Question | Decision (M17-D1) |
|---|---|---|
| M17-Q1 | Treatment of 15:00 entries | v3's exits in both variants; a separate group; no same-step OPEN / CLOSE, no 15:05 exit, no exclusion, no change to the entry window (§4.1) |
| M17-Q2 | B's distance measure | D3 = signed short-strike distance / EMrem, with the actual short strike and the engine's expiration (§4.4) |
| M17-Q3 | B's threshold K | **K = 1.0**, inclusive, the only formal threshold; no other K, no search, no change after coverage (§4.3) |
| M17-Q4 | B's monitoring | every 5 minutes from 15:00 to 15:40; exit at the first valid step that meets the condition; no confirmation (§4.3) |
| M17-Q5 | Classification | M016 §9.1 per variant against v3; DYNAMIC VALUE for B − A, read after both (§8) |
| M17-Q6 | Evaluation method | offline replay with M016's infrastructure, own P1/P2 at 1e-9 / 1e-6; M016's probe reusable only after the checks in §6; no backtest |
| M17-Q7 | Variant priority | v3's handling first; a variant only at a v3 HOLD step strictly before v3's exit (§4.5) |
| M17-Q8 | Missing data | A: the first later valid HOLD step before 15:45, otherwise v3, all recorded; B: no action at an invalid step, judged again at the next (§4.2, §4.3) |

**Descriptive definitions, confirmed at the Implementation Review** (M17-D2; no effect on A, B or the
classification):
- the 15:00 P&L groups of §5.3: LOSS < −10 USD, BREAKEVEN −10 to +10 USD inclusive, PROFIT > +10 USD (v3's round-trip
  slippage); descriptive only, net P&L = 0 stays the economic breakeven;
- the remaining profit potential to a zero mark under the same fill, slippage and cost model (§5.1);
- `EXACT_1500`, `DELAYED_VALID_STEP` and `NO_VALID_EXIT` (§5.2); the realized risk proxy of a delayed sample starts at
  A's first valid step, with the unvalued minutes recorded (§5.4).

**Probe source** (M17-D2): M016's committed probe, after the checks of §6; no fresh probe without a separate approval.

## 15. Decisions recorded

| ID | Decision |
|---|---|
| M17-D0 | **Registration and design authorization** (user, 2026-12-04 and 2026-12-05, A030). M017 Late-session Risk Management is the next research focus.<br>- **Baseline:** v3's 15:45 mandatory exit. **Candidate A:** an unconditional 15:00 exit. **Candidate B:** an exit after 15:00 when SPX is near the held short strike; v3's exits otherwise.<br>- **Study first:** positions held at 15:00, profit or loss so far, short-strike distance, remaining EM, extra gain and extra risk of holding, near-expiry tail losses and gamma risk, fixed against dynamic exit.<br>- **Handling:** the treatment of 15:00 entries must be explicit, with no same-step OPEN / CLOSE; no 14:00 entry cutoff (M018 is separate); no ATM threshold fixed before review and no parameter search.<br>- **Authorization:** Research Design only, kept as a DRAFT and not committed.<br>- **Unchanged:** v3 is the baseline; A021/A022 are unchanged; no sealed data; Track B is unaffected; M018–M021 stay BACKLOG. |
| M17-D1 | **Revision 0 review; revision 1 and implementation authorized** (user, 2026-12-05).<br>- **Accepted:** the provenance repair `af3f542` and the fresh-clone check (35 of 35 SHA-256); the infrastructure lesson; M016 stays CLOSED — NO ADVANTAGE / NO JOINT VALUE and A030 APPROVED; no M016 phase is rerun; `.gitattributes` is not widened and no repository-wide conversion is made.<br>- **Objective:** whether carrying risk after 15:00 earns enough extra return; no direction forecast; no assumption that an earlier exit is better.<br>- **Decisions:** Q1–Q8 as in §14. Candidate A is named "15:00 Existing-position Mandatory Exit" and does not guarantee a flat account after 15:00. K = 1.0 only.<br>- **Scoring content:** continuation value (exact and deferred apart), the pre-defined 15:00 groups, remaining profit potential, the realized late-session risk proxy on the original holding path only, the measures and populations of §7.<br>- **Coverage and scoring are separated** (§11).<br>- **Authorized:** revision 1; the implementation of A, B, the replay, P1/P2, coverage, scoring and provenance verification; synthetic tests.<br>- **Not authorized:** real price paths or P&L, real-data parity, formal coverage or scoring, backtests, changes to v3, the pricing model or the entry window, parameter search, M018–M021, commit or push, sealed data.<br>- **Unchanged:** v3 is the baseline; A021/A022 are unchanged; Track B is unaffected. |
| M17-D2 | **Implementation Review approved; parity and coverage authorized** (user, 2026-12-05).<br>- **Accepted:** revision 1 (updated in place from revision 0, which had no bound run), the implementation architecture, the 55 synthetic M017 tests, the 63 M016 tests still passing, the reuse of M016's verified infrastructure without changing it, the separation of coverage and scoring, the provenance chain, create-only outputs, mutation testing, UTF-8 + LF.<br>- **Confirmed definitions:** the 15:00 P&L groups (§5.3, descriptive; net P&L = 0 stays the economic breakeven; no other band); the remaining profit potential under the same fill and cost model (§5.1; never a B condition); `EXACT_1500` / `DELAYED_VALID_STEP` / `NO_VALID_EXIT`, with the delayed continuation value read from the delayed step and the missing interval recorded, not filled (§5.2, §5.4).<br>- **Confirmed:** the four mutually exclusive groups (all 111 trades per cell; A and B act only on `HELD_PAST_1500`; `ENTRY_1500` unaffected; `V3_EXIT_AT_1500` keeps v3's result; the entry window unchanged; M018 separate); candidate A's definition (no fill is created at 15:00 and none is assumed; not a flat-account rule); candidate B's only definition (K = 1.0, every 5 minutes, first step, nothing else); the expiration handling (16:00, never 15:45; parity checks `time.expiration`, `minutesToClose`, SPX and VIX as-of availability, EMrem and the held short strike; EMrem is a VIX-based proxy, not 0DTE IV or gamma).<br>- **Probe source:** M016's committed parity record, requests and results, after the full checks of §6; no Java probe, JAR build or backtest; any mismatch stops; a fresh probe needs a separate approval.<br>- **P1/P2:** M017's own, at 1e-9 / 1e-6; any difference stops; a pass does not verify the non-base cells' intermediate marks.<br>- **Logic consistency:** as in §6, including the group counts and A's and B's independent original paths.<br>- **Final tests before the commit:** M017, M016, every test under `scripts/`, a Python compile check and `git diff --check`; pyflakes does not run on this machine, so no full lint is claimed.<br>- **Authorized:** these confirmations and the supplementary synthetic tests; the final tests; a local commit (the M017 design, script and tests, the research-index M017 row and the approved lessons-learned entry); a clean clone; one real-data P1/P2; one formal coverage if it passes. The parity and coverage results stay uncommitted until reviewed.<br>- **Not authorized:** formal scoring or counterfactual economics; regenerating the probe; backtests; parameter search; changing K, the 15:00 start or the 15:45 mandatory exit; changing v3; a new strategy version; M018–M021; sealed data; push.<br>- **Unchanged:** v3 is the baseline; A021/A022 are unchanged; Track B is unaffected. |
