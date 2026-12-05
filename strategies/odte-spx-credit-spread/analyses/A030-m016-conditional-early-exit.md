# A030 — M016: Conditional Early Exit & Loss Progression, one scoring

**Human decision: APPROVED (user, 2026-12-05).** M016 is **CLOSED — NO ADVANTAGE / NO JOINT VALUE**.
- **Accepted readings:**
  - A (condition only): NO ADVANTAGE;
  - B (loss only): NO ADVANTAGE;
  - C (combined): NO ADVANTAGE;
  - joint value: NO JOINT VALUE.
- **Also accepted:**
  - the implementation `c922fa1`, P1/P2, the coverage, the scoring and every provenance check;
  - the four scope explanations of §2;
  - all four pricing cells, kept without exclusion.
- There is no rerun of the coverage or the scoring. The decisions are in §11.

**The record:** all files are in `research/M016/` and are unedited.

| Step | File | SHA-256 |
|---|---|---|
| Parity (P1/P2) | [parity-c922fa1.md](../research/M016/parity-c922fa1.md) / `.json` | json `b8db7c10…` |
| Coverage, once | [coverage-c922fa1.md](../research/M016/coverage-c922fa1.md) / `.json` | json `009f00f8…` |
| Scoring, once | [score-c922fa1.md](../research/M016/score-c922fa1.md) / `.json` | json `3802e616…` |
| Probe requests / results | `probe-requests-c922fa1.json` / `probe-results-c922fa1.json` | `97b1e5f4…` / `05c34ffc…` |
| Descriptive report tables | [score-c922fa1-report-tables.md](../research/M016/score-c922fa1-report-tables.md) | md `e850922c…` |

- Parity, coverage and scoring were each produced once by `scripts/m016-conditional-early-exit.py`, from a clean clone
  of `c922fa1`.
- The report tables come from `score-c922fa1-report-tables.py`. It sums the scored per-trade records and reads each
  entry fill from the pinned run files. It recomputes no signal, mark or classification, and it adds no criterion.
- **Design:** [research/M016-conditional-early-exit.md](../research/M016-conditional-early-exit.md), revision 2
  (decisions M16-D0 to M16-D2 in its §15). Its bound SHA-256 is `707c4d82…`, and it is unchanged since the runs.

## 1. Metadata

- **Analysis ID:** A030.
- **Strategy:** `odte-spx-credit-spread`. v3 stays the official baseline.
- **Category:** RESEARCH (position risk). It is exploratory on opened data (2026-04-01 … 2026-11-24).
  - It is not a backtest and proposes no candidate.
- **Implementation:** `c922fa1`, a local commit that is not pushed.
- **Provenance:** one chain covers all three runs.
  - **Code:** commit `c922fa1` from a clean tree with `core.autocrlf=false`. The design is `707c4d82…` and the main
    script is `1581a903…`; 12 scripts are bound.
  - **JAR:** `45e6d830…`.
  - **Inputs:** the runs, configs and pricing configuration matched the pinned SHA-256 values (design §12a).
  - **Chaining:** the coverage run binds the parity JSON, and the scoring run binds the coverage JSON.
  - **Probe:** 7559 requests, with `--max-gap 0`.
  - **Data:** no sealed data was read.
- **Population:** the 111 v3 trades in four pricing cells: 1-1 (base), 0.6-0.6, 0.6-1.0 and 1.0-0.6.

## 2. Checks before scoring (review of 2026-12-04, §二)

1. **Tests on the final commit.** On a clean clone of `c922fa1`, all script tests pass: 1123 tests, OK. The tree was
   clean before and after. Coverage was not rerun.
2. **74 and 70 + 5 are different scopes. The record shows no error.**
   - **The 74** are trades with INVALIDATED on at least one **HOLD** step. The exit step is not a HOLD step.
   - **The 70** A triggers need a HOLD step with a loss, so they are all among the 74. The other 4 trades are
     2026-08-31, 09-08, 09-23 and 10-12. All 4 were v3 take-profits, and their INVALIDATED steps all had
     P&L ≥ 0.
   - **The 5** "same step as v3's exit only" trades fired no trigger, and A's raw condition first held at the exit
     step itself.
     - At a take-profit step the estimated P&L is positive, so these 5 are stops.
     - All 25 stops with an INVALIDATED HOLD step have an A trigger. The 5 are therefore among the 9 stops without
       one, and they are outside the 74.
     - Counting the exit step as well, 79 trades reach INVALIDATED.
3. **BROKEN-TOWARD, 29 trades:**
   - relative to the first INVALIDATED: after 17, before 5, same step 5;
   - the remaining 2 **never** had an INVALIDATED HOLD step. They are 2026-06-09 (stop at 11:25, BROKEN-TOWARD from
     11:20) and 2026-08-13 (take-profit).
   - The coverage JSON records these 2 under "no firstThesisInvalidated"; the review summary left them out.
4. **A's 28 triggers in the 0–9 minute bucket** are all at **entry + 5 min**.
   - Held steps start at t0 + 5, and the entry evaluation is never a candidate step.
   - The minimum trigger delay over all 70 is 5 minutes.
5. **Not fully outcome-blind.** The coverage reported trigger counts by v3 exit reason (SL / TP), and that was seen
   before scoring.
   - No counterfactual P&L had been computed then.
   - **No definition, parameter or criterion was changed after the coverage.** The scoring used the same code and
     design hash as the coverage.

## 3. Formal result (design §9, fixed in advance)

| Signal | Classification |
|---|---|
| A — condition only | **NO ADVANTAGE** |
| B — loss only | **NO ADVANTAGE** |
| C — combined | **NO ADVANTAGE** |
| Joint value (read after C) | **NO JOINT VALUE** |

**Base cell (1-1), mean paired daily difference against v3** (USD per trading day; descriptive 95 % block-bootstrap
interval):

| Signal | Development | Reference | Combined | Net, combined (v3: 286.18) |
|---|---|---|---|---|
| A | −6.06 (−15.38 … 3.35) | −11.68 (−21.64 … −2.34) | −8.02 (−15.13 … −1.02) | −884.97 |
| B | −3.16 (−11.05 … 4.48) | −7.35 (−15.98 … 1.06) | −4.63 (−10.66 … 1.35) | −389.50 |
| C | −1.34 (−7.94 … 5.10) | −9.15 (−18.30 … −0.45) | −4.07 (−9.66 … 1.36) | −307.81 |

- **C is NO ADVANTAGE** because the base cell's combined mean is negative (−4.07). ADVANTAGE would need a positive
  mean in every cell and both periods, plus the drawdown condition. MIXED would need the base combined mean > 0.
- **Joint value:**
  - In the base cell, C − A is +3.95 per day and C − B is +0.56.
  - Only 1 of 4 cells has both positive: 0.6-0.6 has C − B −0.30, and 0.6-1.0 and 1.0-0.6 are negative. The rule
    needs at least 3, so the result is NO JOINT VALUE.
  - The winner early-exit rates are C 0.325 ≤ B 0.390 ≤ A 0.584.
- **Path label** (design §5.5, base cell): A, B and C are all **MARK-DEPENDENT**.
  - For B and C the ratio condition is met: every trigger is path-confirmed.
  - The label fails on the net condition: C's path-confirmed triggers sum to −593.99.

## 4. Answers to the review questions (interpretation only; no new criterion)

1. **Does C improve v3's risk and return? No.**
   - In the base cell:
     - net 286.18 → −307.81;
     - max drawdown 1058.46 → 796.04;
     - worst-10 sum −1217.69 → −1025.93;
     - worst-5 sum −742.13 → −661.42;
     - max loss unchanged at −189.82 (a 5-minute stop that C cannot reach).
   - C lowers the drawdown and the loss tail, but it gives up more profit than it saves.
2. **Loss reduction on v3's stops (base cell):**
   - C fired on 22 of 34 stops and reduced their losses by **1188.63** in total, or 54.03 per stop.
   - The largest 3 reductions sum to 287.28, and the largest 5 to 428.55 (36 % of the total).
3. **The 25 v3 winners C exited early (base cell):**
   - their v3 profit was **1068.19**;
   - after the early exit they lost **−714.43**;
   - the **P&L sacrifice** is **1782.62**, or 71.30 per winner.
   - Every early-exited winner became a loss. The "still profitable but reduced" count is 0, as designed.
4. **Extra value over A and B:**
   - C does better than A and B against v3 in the base cell (−593.99 against −1171.15 and −675.67), but it is still
     negative.
   - B's 8 triggers outside C (3 losers, 5 winners) net −132.92. A's 23 outside C (20 winners) net −983.17.
   - So, compared with B, the thesis condition mainly drops a few more winners. The base-cell gain over B is
     +0.56 per day, and it is not repeated in the other cells.
5. **Do a few large losses drive the improvement?**
   - The reductions are spread out: the top 5 give 36 % of the total.
   - Among v3's worst 5 trades, C reaches only 1 (2026-06-01, −171.30 → −43.28).
   - Among the worst 10 it reaches 5, with a combined reduction of 398.22.
   - The improvement does not reach the tail's worst trades, because these are fast stops (§5).
6. **Exits from trades that recovered:** yes, many.
   - 25 of C's 47 early exits (53 %) were trades that v3 held to a take-profit.
   - Among C's 47 trades, the score recovered to HOLDS after its first invalidation in 31 (22 take-profit,
     9 stop).
7. **Development against reference:**
   - Both periods are negative for C in the base cell: development −1.34 and reference −9.15. The reference interval
     excludes 0.
   - C's net effect is −127.56 in development and −466.43 in reference. In the reference period it exits 11 winners
     and 6 losers.
8. **The four cells:** the results are not consistent.

   | Cell | C combined mean | Note |
   |---|---|---|
   | 1-1 | −4.07 | |
   | 0.6-0.6 | −2.06 | |
   | 0.6-1.0 | +0.65 | 4 triggers, all stops, no winner |
   | 1.0-0.6 | +0.19 | development +2.65, reference −4.38 |

   - The sign follows the scale of the mark against the entry price, not a stable signal effect (§7).
9. **Does the SPX path support the mark's worsening? Yes, at every trigger.** It still does not separate good exits
   from bad ones.
   - In every cell, all B and C triggers have SPX moving TOWARD the short strike over the same 10 minutes. In the
     base cell the median move is 9.72 points.
   - VIX rose at 21 of C's 47 base triggers, a co-observation only; the median VIX change is −0.01.
   - The path-confirmed exits are the same exits that net −593.99.
10. **A more sensitive price stop, or extra information?** On this evidence, **mainly a more sensitive price stop.**
    - Every C trigger is a loss with two rising marks, a new high and SPX moving toward the strike.
    - 39 of the 56 items lost at C's triggers are the VWAP-side items (put-above-vwap 20, call-below-vwap 19). These
      follow the same SPX move.
    - So the "thesis" part largely restates the price move.
    - The rest of the thesis part removes few exits (8 of B's 55), and that does not hold up across the cells.

## 5. Tail risk (design §8.4; the full tables are in the report tables §7–§9)

**Why C gave no exit before v3's stop** (base cell: 12 of 34 stops; a trade can have several reasons):

| Reason | Stops |
|---|---|
| held-side score never < 5 on a held step (5 of these turn INVALIDATED only at the stop step) | 9 |
| no persistent worsening with a loss before the stop | 9 |
| held 10 minutes or less, so no worsening step was possible | 6 |
| the loss reached the stop in one 5-minute step | 4 |

**v3's worst 5 trades (base cell):**

| # | Trade | v3 | What happened |
|---|---|---|---|
| 1 | 2026-06-17 CALL 14:05 | stop 14:10, −189.82 | one step; no signal possible |
| 2 | 2026-06-01 CALL 10:00 | stop 13:45, −171.30 | INVALIDATED 10:05; worsening and C at 10:10; C exits 215 minutes earlier at −43.28 (−128.03 of loss saved); BROKEN-TOWARD from 11:35 |
| 3 | 2026-06-09 PUT 11:15 | stop 11:25, −150.27 | held 10 minutes; score ≥ 5; BROKEN-TOWARD from 11:20 |
| 4 | 2026-07-02 PUT 10:00 | stop 10:30, −123.87 | B at 10:25 (−38.40); the score stayed ≥ 5, so no A or C |
| 5 | 2026-09-28 CALL 10:55 | stop 11:10, −106.88 | B at 11:05 (−40.80); the score stayed ≥ 5, so no A or C |

- In two of v3's worst five, B fired but the market score stayed at 5 or more. There the condition **blocked** an
  earlier exit.
- **C's own worst five trades** are unchanged v3 trades (fast stops or no signal) in every cell. In the base cell they
  sum to −661.42, and C's worst ten to −1025.93.
- A's and B's worst five include some of their own early exits in 1.0-0.6 (report tables §9).
- In 1.0-0.6, C keeps v3's worst trade, 2026-09-28 (−165.28). The invalidation came at 12:20 and the worsening at
  11:05, but they never fell on the same step. A (−65.10) and B (−1.44) cut that trade.

## 6. Entry thesis invalidation (design §5.2; CLR descriptive)

INVALIDATED (held-side score < 5) is on at 940 of 1843 held steps (51 %) and in 74 of 111 trades.

- **Entry conditions really lost:**
  - At A's 70 triggers, the lost items are mostly timing and direction items: VWAP side 48, VIX direction 19, ADD 9,
    exhaustion 2.
  - The wall items and positive gamma were never lost at a trigger.
  - Median CLR is 0.40 (0.20–0.60).
- **New conditions becoming TRUE:** at only 6 of 70 A triggers. A score < 5 almost always comes from lost items, not
  from a shift of the score's composition.
- **A short-term drop followed by recovery:**
  - Of the 74 invalidated trades, 54 recovered to HOLDS during v3's holding (43 take-profit, 11 stop).
  - 20 did not recover (14 stop, 6 take-profit).
- **Changes that matter only for entry timing:** 28 A triggers came at entry + 5 min (18 take-profit, 10 stop). The
  VWAP and VIX-direction items flip with five-minute moves.
- **Is v3's entry score fit to monitor a position?** On this evidence, not as it stands.
  - It mixes slow structure (walls, gamma), which barely changes, with fast timing items, which change with
    every move.
  - So "score < 5" mostly tracks short-term direction.
- The threshold, a CLR threshold and the definition are not changed (user, 2026-12-04).

## 7. Pricing scenarios

**Early-exit opportunity and fast-stop limits:**

| Cell | Stops | Stops at +5 / +10 min | Stops held > 10 min | C before the stop | C trades | v3 winners |
|---|---|---|---|---|---|---|
| 1-1 | 34 | 4 / 2 | 28 | 22 | 47 | 77 |
| 0.6-0.6 | 38 | 4 / 3 | 31 | 24 | 47 | 73 |
| 0.6-1.0 | 81 | 43 / 9 | 29 | 4 | 4 | 30 |
| 1.0-0.6 | 19 | 1 / 1 | 17 | 13 | 32 | 92 |

- **Timing:** C fires 10 minutes or more after entry in every cell. Its earliest trigger is 10:10, except 10:30 in
  0.6-1.0. The distributions are in coverage §2–3.
- **Agreement across cells:** C's triggered trades match closely between 1-1 and 0.6-0.6 (46 shared, 1 and 1 unique).
  They match partly between 1-1 and 1.0-0.6 (27 shared, 20 and 5 unique). 0.6-1.0 shares at most 4 with any cell.
  Only 1 trade triggers C in all four.
- **Market movement:** every B and C trigger, in every cell, has SPX moving toward the strike.
- **VIX co-movement:** VIX rose at about half the C triggers, and the median change is near 0. VIX is not the
  driver of these exits.
- **Mechanics of the pricing scale:**
  - In 0.6-1.0 the fill uses a = 0.6 but the marks use b = 1. The mark starts near the 2 × fill stop, so 43 of 81
    stops come at +5 minutes, before B or C can exist.
  - In 1.0-0.6 the marks are scaled down. That gives fewer stops (19) and more winners (92), and the benefit and
    cost of the same exits change size.
  - These are effects of the pricing model, not of the market (D003, D011). No cell is excluded.

## 8. BROKEN-TOWARD (descriptive companion only)

- **Trades:** 29 in the base cell (14 stops, 15 take-profits). It ended during the trade in 19 of them.
- **Timing against the other events:**
  - first INVALIDATED: after 17, before 5, same step 5, never 2;
  - first worsening loss and first C: after 10, before 7, same step 8, never 4 (identical counts).
- **Minutes from the first BROKEN-TOWARD to the stop** (14 stops): 5, 5, 5, 10, 20, 30, 35, 55, 60, 75, 80, 105,
  115, 130.
- It is not added to C, and no Opening Range exit rule is developed.

## 9. Limitations (to keep with the result)

- **Model prices.** The marks and fills are model prices, not real quotes (D003, D011). The cells bound the effect of
  the scale, but they do not identify real P&L.
- **Parity scope.** P1/P2 verify the base trace's marks, every entry, every cell's exit-step mark and the original
  exits. The other three cells' intermediate marks are not independently verified step by step.
- **Opened data.** The data is opened and the study is exploratory. The four cells, three signals and two periods are
  read under the fixed §9 rules only. The intervals are descriptive.
- **Coverage was seen first.** The coverage, with its SL/TP grouping, was seen before scoring. Nothing was changed
  after it (§2.5).
- **Post-hoc tables.** The report tables are sums over the scored records, made for the review questions. They are
  not additional tests.
- **Signals are evaluated only at five-minute steps.** Moves inside a step (the fast stops) are outside what any
  signal of this design can address.

## 10. What this does not change

- v3 stays the official baseline: TP, SL, the 15:45 TIME exit, entries and the pricing model are unchanged.
- The A021/A022 protocol is unchanged. Sealed data stays sealed, and Track B is not affected.
- M017 (direction registered), M018 and M019 stay BACKLOG.
- No new exit condition, parameter, backtest or version follows from this analysis.

## 11. Decision (user, 2026-12-05)

**1. The result and how to read it.**
- C improved part of the risk profile:
  - max drawdown 1058.46 → 796.04;
  - worst-5 −742.13 → −661.42;
  - worst-10 −1217.69 → −1025.93;
  - 1188.63 less loss on the 22 stops it reached.
- It also exited 25 v3 winners early. They had made 1068.19, lost 714.43 after the early exit, and so gave up
  1782.62 in total. The net effect is −593.99.
- **The current exit definition cannot lower risk at a reasonable cost.**
- **What the study supports and does not support.** It shows that *the current exit definitions have no economic
  advantage*. It does **not** show that *active risk management has no value*.

**2. Entry score and holding a position** (recorded in lessons-learned):
- **The evidence:**
  - 74 trades reached INVALIDATED, and 54 of them recovered to HOLDS.
  - 39 of the 56 lost items were VWAP-side items.
  - In some large losses B fired but C did not, because the score was still at 5 or more.
- **What it suggests:** "held-side score < 5" may track short-term price changes too often rather than a real loss
  of the entry case. Used as a holding condition, the current score may both end trades that would have won and
  block useful early exits.
- **The limit:** this does not show that every entry condition is unfit for managing a position.

**3. Information overlap.**
- Every C trigger came with SPX moving toward the held short strike, and the lost items were mostly VWAP-side.
- The score's drop and the mark's rise may therefore reflect the same price move.
- The evidence does not establish that using the two together adds information. This is an association, not a
  proven cause.

**4. Large losses and fast stops** (findings only; not used to retune this exit):
- C reduced only 1 of v3's worst 5 losses.
- Some losses grew within a single 5-minute step.
- The persistent-worsening confirmation takes time, and v3's stop sometimes came before the joint condition.
- The current score can block a useful early exit.

**5. Closing M016.**
- **Status:** CLOSED — NO ADVANTAGE / NO JOINT VALUE.
- No candidate strategy is developed from the M016 definitions.
- **Not retested:**
  - the score threshold;
  - a CLR threshold;
  - the number of worsening steps;
  - the historical-maximum mark condition;
  - other mark-increase thresholds;
  - other combinations of the conditions.
- There is no parameter search. The research code is kept as a descriptive diagnostic tool.

**6. New backlog** (registered only; no design, implementation or experiment):
- **M020:** Entry Eligibility vs Position Holding Conditions.
- **M021:** Rapid Loss Development & Stop Overshoot.

**7. Next research.** M017 Late-session Risk Management, Research Design only.

**Unchanged:**
- v3 stays the official baseline, and the A021/A022 protocol is unchanged.
- No sealed data is read, and Track B is not affected.
- M018 and M019 stay BACKLOG.
- The design revision 2 bound by the runs (`707c4d82…`, commit `c922fa1`) is not modified. The closure is recorded in
  this analysis and the index.
