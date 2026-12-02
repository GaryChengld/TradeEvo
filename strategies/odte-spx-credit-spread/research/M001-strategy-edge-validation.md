# M001 — Strategy edge validation: research design

- Status: **APPROVED for an implementation plan** (second review, 2026-12-02; revision 2, with three execution rules
  unified and d60 ≤ 1.0 EM60 confirmed). Nothing is implemented or computed yet.
- From: the user's request of 2026-12-02. M001 comes first; the priorities of M002 (independent feature
  effectiveness) and M003 (market behaviour patterns) are reassessed after it.
- Category: ENTRY_SIGNAL (with ENTRY_TIMING)
- **Fixed:**
  - version 3 stays the official baseline, and neither v3 nor the pricing model is changed;
  - the existing raw data is used, with no new raw-data parameters;
  - data-quality corrections are handled separately (data policy of 2026-12-02);
  - the price-path outcomes come before simulated P&L.
- **Data:**
  - development dates only (2026-04-01..08-31);
  - the reference period is left for a separately designed confirmation;
  - data after 2026-11-24 stays sealed.
- **Run:** the v3 diagnostic baseline `20261202-184054-98cce0f1` (D015 window), with its trace and the raw candles.
  No new backtest is needed.

## Question

Does version 3 do better than simple benchmarks at the three decisions it makes?

| Decision | What v3 does | Benchmarks |
|---|---|---|
| **Direction** | At its entry step, it picks CALL (bear call) or PUT (bull put) from the scores | A random side; the VWAP side |
| **Timing** | Within the day, it enters at the first step that passes the threshold and the gates | A random observable step of the same day; the first eligible step |
| **No-trade** | It skips days on which the threshold or a gate is never met | One fixed trade every day, compared between traded and skipped days |

Each decision is measured on its own, with the other two held fixed. Earlier experiments changed or removed parts
of v3 (E003, E005, E007, E009, D012, D014); none of them compared v3 with simple benchmarks.

## What is known before M001 (entry-time counts only, development, checked 2026-12-02)

| Item | Value |
|---|---|
| Development days with trace rows | 95 |
| Days with an eligible step (spx, vix, add and walls VALID, both candidates present) | 84 (5,092 eligible steps) |
| Version 3 trades | 69, one per day (`maxEntriesPerDay` 1); 15 eligible days without a trade |
| v3 side equal to the VWAP side at entry | 62 of 69 (7 differ) |
| Entry hour | 10:xx 57, 11:xx 3, 12:xx 6, 13:xx 1, 14:xx 2. How many of them are the day's first eligible step is not yet known; the preview reports it |

So v3's direction is close to the VWAP direction on these entries, and the comparison with VWAP-only can show only
a large difference.

## Common definitions

**Hypothetical spread.** At a trace step, each side has the engine's candidate spread: the delta 0.10 rule, a
10-point width and the engine's model price. M001 evaluates it as if traded at that step, using the D010/D012 ports
and the step's own SPX and VIX. No exit, take-profit or stop-loss is simulated.

**Data-eligible step.** A step in the entry window (10:00–15:00) where spx, vix, add and walls are VALID and both
candidates exist. The counts 84 days and 5,092 steps are data-eligible counts, before any fill check.

**Side tradable.** A side is tradable at a step when its candidate passes the engine's fill check: candidate price −
slippage > 0, as in `Evaluator`. Each analysis requires only the sides it uses:

| Analysis | Required to be tradable |
|---|---|
| A (direction) | Both sides |
| B (timing) | v3's side only |
| C (no-trade) | The VWAP side only |

A step whose other side is untradable still counts for B or C. Exclusions for an untradable required side are
counted, and the preview lists them per analysis.

**VWAP side (one rule for every VWAP benchmark).** The VWAP side comes from `spxVsVwapPct` at the step: above 0 →
PUT, below 0 → CALL.
- When it is 0 or missing, there is no VWAP side, and that observation is excluded from every VWAP comparison.
- It is never filled with v3's side.
- The number of such ties and missing values is reported.

**Outcomes (price path only):**
- **M events** (A and C): breach of the short strike by `exitBy` (complete paths) plus near-strike at 60 minutes
  (the D012 measure: distance ≤ 0.5 EM-to-close at the 60-minute reference candle).
  - A spread can count twice.
  - Each component uses an observable set that is fixed per step and the same for every rule compared at that
    step.
  - Used only where the compared trades share the same entry time (A), or the same fixed time (C at 10:30).
- **Fixed 60-minute outcome** (B): defined below, because timing compares different entry times.
- **Secondary:** minimum distance in EM (complete paths) and ITM at the close.
- **Not used for criteria:** model credit and simulated P&L (D011). The total model credit is reported as context.

**Results.**
- **EDGE:** p ≤ 0.10.
- **NO EDGE:** p > 0.5. This reads "this sample shows no edge", not "there is no value".
- **INCONCLUSIVE:** otherwise.
- **INSUFFICIENT:** when there are no comparable observations, no alternative times, or fewer than the minimum
  counts stated per analysis.

These are exploratory thresholds; a finding is confirmed only by a separately designed check.

**Tail share (ties included).** p = (1 + #{draws whose statistic is at least as good for the benchmark as v3's}) /
(draws + 1). There are 2,000 draws with seed 20261202.

## A. Direction (entry day and step fixed at v3's entries)

At each v3 entry, the other side's candidate at the same step is the counterfactual. Both sides share the entry
time, so M is horizon-fair.
- **Sample:** v3's 69 entries where both sides are tradable and the M components are observable.
  - Fewer than 30 entries gives INSUFFICIENT.
- **A1, against random direction:** each draw picks every entry's side at random, with equal chance.
  - The statistic is total M.
  - p_A1 = the share of draws with M_random ≤ M_v3.
- **A2, against VWAP-only (descriptive):** M of the VWAP side at the same entries, excluding entries without a VWAP
  side. On the discordant entries (7 before exclusions), the per-entry M is compared: v3 better, equal or worse.
  - A2 only describes how v3 and VWAP differ on these entries.
  - If A1 shows EDGE and A2 is close, it means only that v3 and VWAP perform alike on these entries. It does not
    attribute the edge to VWAP.
- **A3, descriptive:** v3's side against the opposite side on all entries.

## B. Timing (day and side fixed at v3's)

**Fixed 60-minute observation.**
- For an entry step T, the 60-minute observation is the close of the candle labelled T + 55, the one closing at
  T + 60, which must exist and be valid. There is no fall-back to an earlier candle.
- The scale is the **fixed 60-minute EM**: EM60 = SPX_T × VIX_T / 100 × √(60 / (252 × 390)).
- d60 = (distance from the short strike at T + 60, positive = out of the money) / EM60.
- **The near event:** d60 ≤ 1.0. It is the primary B outcome; the mean of d60 is secondary.
  - 1.0 is an **exploratory threshold chosen in advance** (user, 2026-12-02).
  - At 10:00 the M threshold of 0.5 EM-to-close equals about 1.225 EM60, and that relation changes with the time of
    day.
  - 1.0 is fixed for this round and is not adjusted after scoring.

**Locked candidate times (before scoring; entry conditions and candle validity only).** For each development day
with a v3 entry, the locked set holds every step that meets all of these:
- it is a data-eligible step up to 14:45;
- v3's side is tradable at it;
- its T + 55 candle exists and is valid.

The set is fixed in the preview, before any outcome is computed. Checking that a candle label exists and is valid
reads the candles through the date-guarded loader, but it computes no distance, breach or event.
- A day enters B only if **v3's entry step is in its set and the set has at least one other step**. Otherwise the
  day is excluded and the reason counted.
- Fewer than 30 days gives INSUFFICIENT.
- **B1, against random time:** each draw takes one random step from each included day's locked set, keeping the
  same days.
  - The statistic is the count of near events.
  - p_B1 = the share of draws with a count ≤ v3's.
- **B2, against the earliest locked step (descriptive):** the earliest step of each day's locked set, that is, the
  earliest step where v3's side is tradable and an exact 60-minute observation exists.
  - The near events and the mean d60 are compared on the days where it differs from v3's entry.
  - **Two "first steps" are named apart:**

    | Name | Meaning | Use |
    |---|---|---|
    | Earliest locked step | The first step of the locked set | B2's comparable benchmark |
    | First data-eligible step | The day's first data-eligible step | The preview's count of v3 entries that coincide with it. It answers whether v3 usually enters at the first step; it is not a benchmark |

## C. No-trade (day selection)

**Primary benchmark: the VWAP-side candidate at 10:30 on every development day.** A common fixed time gives every
day the same breach window.
- A day is in C only if:
  - the 10:30 step is data-eligible;
  - it has a VWAP side;
  - the VWAP side is tradable;
  - both M components are observable.

  Observability depends only on whether the required candles exist and are valid: every horizon candle for the
  breach, and the 60-minute reference candle for near-60. It never depends on their values.
- Excluded days are counted by reason: 10:30 not eligible, VWAP tie or missing, untradable, outcome not observable.
- **Groups:** days v3 traded, and eligible days v3 did not trade.
  - INSUFFICIENT if the traded group has fewer than 30 days or the skipped group fewer than 8.
- **The statistic:** the mean M of the skipped group minus the mean M of the traded group. A larger value means
  that v3 skips riskier days.
  - The day labels are permuted, keeping both group sizes.
  - p_C1 = (1 + #{permutations with a statistic ≥ the observed one}) / 2001, ties included.
- **Reading:** C1 answers one question: are the days v3 skipped riskier under the same fixed benchmark? It does
  not measure the value of skipping on its own terms.
- **C2, descriptive:** the VWAP side at each day's first eligible step, with the same split. The first steps may sit
  at different times on different days, so C2 is not compared on M as a test.

Days without any eligible step (95 − 84 = 11) are data-insufficient. They are excluded and listed; they belong to
D013, not to v3's decisions.

## D. Whole benchmark strategies (descriptive)

For each benchmark, over the development days:
- **v3**;
- **random direction at v3's entries** (expected values over draws);
- **VWAP-only at v3's entries**;
- **VWAP-only at the first eligible step every day**;
- **VWAP-only at 10:30 every day**.

The table reports:
- per day, a status: traded, not traded, or traded but outcome missing (per component);
- the number of actual trades, and for each event its observable denominator;
- per trade: M, breach rate, near-60 rate and ITM-at-close rate.

Entry times differ between rows, so D is a summary and not a test.

## Overall reading (fixed before the run)

| Pattern | Reading |
|---|---|
| A1 EDGE | On these entries, v3's side has fewer risk events than a random side |
| A1 EDGE and A2 close | v3 and the VWAP side perform alike on these entries; the source of the edge is not identified |
| A1 NO EDGE | This sample shows no direction edge over a random side |
| B1 EDGE | v3's entry times have fewer 60-minute near events than random observable times of the same days |
| B1 NO EDGE | This sample shows no timing edge over random times |
| C1 EDGE | The days v3 skipped are riskier under the same 10:30 benchmark |
| C1 NO EDGE or INCONCLUSIVE | This sample does not show that v3 skips riskier days |
| Any INSUFFICIENT | Not enough comparable observations; no reading |

M001 changes nothing in v3. Its findings feed M002 and M003. Any change to v3 is a separate experiment with its own
design.

## How it is computed

- **Script:** `scripts/m001-strategy-edge.py` and its tests. It reuses:
  - the D010/D012 ports;
  - the D014 conventions for M and observable sets;
  - a new exact 60-minute observation with EM60 for B.
- **Development guard** (part of acceptance):
  - The D015 run holds both periods. The script first builds a development-only copy of the trades and trace, and
    only that copy reaches any outcome function.
  - Both candle loaders, D010's (`d10.load_candles`) and D012's (`d12.load_candles`), are wrapped for the whole run.
    They reject any date after 2026-08-31 with a read-guard error and record every read.
  - Tests:
    - a reference-dated trade or trace row never reaches an outcome function;
    - a read after 2026-08-31 through either loader raises;
    - `--preview` computes no outcome: the outcome calculations (`d10._unit`, `d10.full_horizon`, `d10.measures`,
      `d12.measures` and the 60-minute distance) are patched to raise. The guarded loaders stay usable, so the
      preview can check candle labels and validity.
- **Checks:**
  - eligibility counts equal the design's (84 days, 5,092 steps before the fill check), and the fill check exclusions
    are reported;
  - v3's entries reproduce from the trace (69, sides as recorded);
  - port parity on v3's development trades;
  - the observable sets agree across the compared rules;
  - every read is at or before 2026-08-31.
- **`--preview`** (entry conditions and candle validity only):
  - data-eligible counts, and per analysis the exclusions for an untradable required side;
  - VWAP ties and missing values;
  - v3 entries coinciding with the **first data-eligible step**, and with the **earliest locked step**;
  - per-day locked B sets and the days excluded from B, with reasons;
  - the C inclusion counts per group, with reasons; observability comes from candle validity only;
  - the D day statuses that do not depend on outcomes.
- **Output:** `research/M001/result-<commit>.md`, then an analysis with findings, evidence, limitations and rejected
  hypotheses, plus a lessons entry for future sessions.

## Limitations

- **Small samples:**
  - about 69 entries and about 24 M events (D014);
  - 7 direction-discordant entries;
  - at most 15 skipped days in C.

  Most results can only be INCONCLUSIVE unless an effect is large.
- **Seen data.** v3's development trades were analysed before, but not against these benchmarks.
- **Hypothetical spreads** use the engine's candidates. Price-path outcomes do not depend on the model's price level,
  but the strike does, because delta comes from the model.
- **One trade per day.** Timing and no-trade are measured at day level.
- **Data issues** (D013a, D013b) stay as they are, under the data policy.

## Design calls for review

1. **Three separate analyses** (A, B, C), plus a descriptive D.
2. **Time scales:**
   - M where entry times are equal (A) or fixed (C at 10:30);
   - B uses an exact 60-minute observation with no fall-back, on a fixed EM60 scale.
3. **B's near threshold: d60 ≤ 1.0 EM60, confirmed** (user, 2026-12-02). It is an exploratory threshold chosen in
   advance, fixed for this round and not adjusted after scoring.
4. **Benchmarks and rules:**
   - one VWAP rule for all VWAP benchmarks (a tie or missing value is excluded and never filled with v3's side);
   - the engine's fill check applies to every benchmark;
   - B samples only from locked observable times on the same days;
   - C's primary benchmark is 10:30, with group minimums of 30 and 8.
5. **Results:**
   - p ≤ 0.10 gives EDGE and p > 0.5 gives "this sample shows no edge", as exploratory thresholds;
   - INSUFFICIENT where observations or alternatives are missing;
   - A2 and B2 are descriptive.
6. **Data scope:**
   - development only, with the guard tested at both candle loaders;
   - the reference period is left for a separate confirmation;
   - dates after 2026-11-24 stay sealed.

## First review (2026-12-02) — findings and changes

| # | Finding | Change |
|---|---|---|
| 1 | B mixed horizons and scales (the D012 60-minute distance uses EM-to-close and allows a candle 5 minutes early); candidate times not locked; the first-step coincidence unknown | Exact T + 60 observation, no fall-back, fixed EM60; observable times locked per day before scoring; same days in every draw; the preview reports the coincidence |
| 2 | C's first-step benchmark has different breach windows between groups | 10:30 is the primary benchmark; exclusions defined; group minimums; the statistic is the skipped minus traded mean M, with ties; the first step becomes the descriptive C2 |
| 3 | The VWAP tie rule and the engine's fill check were not fixed; D's denominators were unclear | One VWAP rule for all benchmarks; the fill check applies to benchmarks, with counts in the preview; D separates not traded from outcome missing and gives denominators |
| 4 | Conclusions too broad | A2 descriptive only; no attribution to VWAP; "this sample shows no edge" for p > 0.5; INSUFFICIENT defined |
| — | Development guard | Development-only copy before any outcome function; both candle loaders guarded at 2026-08-31; the preview calls no outcome function; all tested |

## Second review (2026-12-02) — confirmed; three execution rules unified

The reviewer confirmed d60 ≤ 1.0 EM60 and the overall layout. The design may go to an implementation plan without
another strategy review.

| # | Point | Change |
|---|---|---|
| 1 | Data-eligible vs side-tradable | 84 days and 5,092 steps are data-eligible counts; A needs both sides tradable, B only v3's side, C only the VWAP side |
| 2 | Preview vs tests | The preview may read candle labels and validity through the guarded loaders; only the outcome calculations are blocked in the test; C's inclusion depends only on entry conditions and candle validity |
| 3 | Two "first steps" | The earliest locked step is B2's benchmark; the first data-eligible step is only a coincidence count in the preview |
