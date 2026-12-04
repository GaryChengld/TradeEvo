# E020 configs (M011 Phase 2, X1)

E020 is config version 20 under the strategy ID `odte-spx-credit-spread`. It runs with v3's own class,
`com.tradeevo.strategies.odtespx.OdteSpxCreditSpreadStrategy`.
- Design: `../../research/M011-v3-improvement-priorities.md`, §6.1 (X1), §6.3 (registration and runs) and §6.4
  (evaluation).
- Decision: A025 §7 (user, 2026-12-03 and 2026-12-04). E020 / X1 only; X2 does not run.
- Everything is exploratory. It does not enter formal forward validation.
- **Status: APPROVED FOR EXPLORATION** (user, 2026-12-04): the registration, the 8 runs and one scoring. v3 stays the
  official baseline. Whether E020 is adopted is not decided here.

## The rule

**E020 is v3 with one setting changed: `stopTrigger: "STRIKE_TOUCH"`.** All four config files differ from their v3
controls only in `version`, `description` and `settings.stopTrigger`. `E020ConfigTest` checks this.

| | v3 (`stopTrigger` absent = `MARK`) | E020 (`STRIKE_TOUCH`) |
|---|---|---|
| Stop | the scenario-scaled mark ≥ 2 × entry credit | a valid bar completed since entry reached the short strike (call: high ≥ short; put: low ≤ short) |
| Exit price of a stop | the mark at that evaluation + slippage | the same: the mark at that evaluation + slippage, never the strike |
| Take-profit (mark ≤ 0.25 × credit), TIME at 15:45, close rules, entries, strikes, credits, pricing model | — | unchanged |

**Timing (no look-ahead).**
- At an evaluation at time T, the engine sees only bars labelled at or before T − 5 (`candleRule`: `t <= T - 5min`).
- Only bars labelled at or after the entry time count. The bar that completes at the entry step is before the entry.
- A touch in the bar labelled L is therefore acted on no earlier than the evaluation at L + 5.
- If the mark is not valid at that evaluation (missing data or an invalid price), the spread is held. The stop fires
  at the first later evaluation with a valid mark. Every bar since entry is re-checked, so the touch is not
  forgotten.
- A bar is valid under `DiagnosticFacts.validBar`: finite, positive high, low and close, and low ≤ close ≤ high.

**Order of exit checks at one evaluation (unchanged from v3):**
1. after exitBy, every exit is a time exit (TIME, recorded as TIME_LATE);
2. the stop condition: the mark multiple for v3, the strike touch for E020;
3. take-profit;
4. the first matching CLOSE rule;
5. TIME at exitBy.

So when a touch is visible and the mark is at or below take-profit at the same evaluation, the stop wins, as in v3.
This choice was fixed before any run and does not favour E020.

**The manifest declares the rule.** E020 runs carry `assumptions.stopTrigger = "STRIKE_TOUCH"` and a one-line
`stopTriggerRule`. v3 manifests are unchanged.

## Files

| File | What it is |
|---|---|
| `../../odte-spx-credit-spread.json`, `../E004/a0.6-b0.6.json`, `../E004/a0.6-b1.0.json`, `../E004/a1.0-b0.6.json` | v3, the four pricing cells (control) |
| `odte-spx-credit-spread-v20.json` | E020, cell (1, 1), trace on (as v3) |
| `v20-a0.6-b0.6.json`, `v20-a0.6-b1.0.json`, `v20-a1.0-b0.6.json` | E020 cells, `trace` false (as the v3 cells) |

## Registration (§6.3)

The configs, the expected checks and the count are committed once, before any run. Nothing changes after a run.

- **Count:** 8 runs. That is v3 × 4 cells and E020 × 4 cells, each exactly once, over 2026-04-01..2026-11-24, from one
  clean registration commit.
- **Checks before scoring** (`scripts/m011-exploration.py`). Nothing is written when one fails.
  - Every manifest: status COMPLETED, the span, `engineCommit` equal to the registration commit, `engineDirty` false,
    the cell's price scenario, and `dataHash`, data files, `dataDates`, closed and missing dates and `pricingHash`
    all equal to D015's. No date after 2026-11-24.
  - Every run's embedded strategy config equals its committed config file.
  - `assumptions.stopTrigger` is absent for v3 and `STRIKE_TOUCH` for E020.
  - **The v3 runs equal A024's v3 trades** in each cell (entry, fill, exit time, reason and net P&L).
  - **E020's entries equal v3's** in each cell: date, time, side, strikes, model price and entry fill.
  - **The touch timing, recomputed independently from the raw candles.** Labels are compared to the second, as the
    engine compares them. The touch is visible at the first 5-minute step T with label ≤ T − 5 min.
    - No E020 stop happens before its touch is visible (look-ahead).
    - No stop happens without a touch.
    - No take-profit, close-rule or TIME exit happens at or after a visible touch. A time exit is allowed when the
      touch became visible only after exitBy.
    - These exits are listed when they come later than the touch's first visible step: a stop, TIME_LATE,
      SETTLED_AT_CLOSE or UNRESOLVED. Where a trace exists (the base cell), every traced step in between must be a
      HOLD for missing data or an invalid price; otherwise the scoring stops.
    - A late exit in a cell without a trace counts as verified only when the base cell has the same entry leaving at
      the same time for the same reason, verified by its trace. Every other late exit is **UNVERIFIED**. It is
      reported and never counted as passed.
  - **X1 stop times agree across the four cells.** The touch and the validity of the mark do not depend on the price
    scenario. This also checks the late stops in the cells without a trace against the base cell's.
  - **Unchanged where X1 cannot act:** when v3 did not stop and no touch was visible by v3's exit, E020's exit equals
    v3's exactly.
  - **A stop at the same time as v3's** has the same exit fill and net P&L: the same mark plus slippage, never the
    strike.
- **Evaluation:** §6.4 unchanged.
  - Net P&L by cell and period.
  - The paired daily difference over the common valid dates, with no-trade days at 0. Its mean has a 95 % interval
    from the 5-day circular block bootstrap (M007's scheme; basic interval, B = 20000, seed 20261203; descriptive).
  - Max drawdown, the worst trade, the worst-5 sum, the stop count, the changed trades, and C6 and C8.
  - The classification: ADVANTAGE, MIXED or NO ADVANTAGE.
  - **When UNVERIFIED exits exist** (user, 2026-12-04): the classification is computed a second time with each
    UNVERIFIED E020 trade replaced by v3's trade on the same entry (X1 assumed not to act on it). If the two
    classifications differ, the classification is **WITHHELD (manual review)**. Both values are reported. The
    criteria themselves are unchanged.
- **Extra reporting** (A025 §7; descriptive, it does not change the classification):
  - the P&L change by v3 stop class (M, L and the others, each cell's own v3 stops);
  - how many original stops were cancelled, delayed or moved earlier, and how many new stops appeared;
  - the mean loss and the largest single loss;
  - the mean holding time and the total exposure minutes;
  - the max drawdown and the losing streak;
  - the sign of the mean difference in each cell and period;
  - per-trade gains and losses, the worst three differences, E020 losses beyond v3's worst trade, and a flag for many
    small gains offset by a few large losses.
- **Further diagnostics** (user, 2026-12-04; descriptive):
  - the loss change on M trades and on L trades;
  - v3's winning trades: how many changed, how many became losses, and the net change;
  - the worst five trades of each side with the other side's result on the same entry;
  - trades held longer or shorter: the extra minutes and what the longer hold did to the result;
  - the total difference without the three largest gains;
  - every trade's paired change (all cells in the JSON, the base cell in the report) and a class x exit-change
    summary.

## Commands

The paths below stand for:
- RAW = `C:/Workspaces/sharedData/ODTE-SPX/rawdata`;
- RESULTS = `C:/Workspaces/sharedData/ODTE-SPX/backtest-results`.

1. **Clone and build the registration commit** with `git clone -c core.autocrlf=false`. Then run, from the clone's
   root:

   ```
   ./mvnw -q verify && ./mvnw -q -pl tradeevo-app -am package -DskipTests
   ```

2. **The 8 runs**, each exactly once, from the clone's root, so that the clone's `config/pricing-models.json` is
   loaded.
   - Only the `Run` line (run id and status) is read from each log.

   ```
   "C:/Program Files/Java/jdk-25.0.4.1/bin/java.exe" -jar tradeevo-app/target/tradeevo.jar backtest --config CONFIG --from 2026-04-01 --to 2026-11-24 --data-dir C:/Workspaces/sharedData/ODTE-SPX --out RESULTS > LOG 2>&1
   ```

3. **Checks, then scoring** (once), from the clone's root.
   - `--run` is repeated 8 times. LABEL is v3 or E020; CELL is one of 1-1, 0.6-0.6, 0.6-1.0 and 1.0-0.6.
   - `--commit` is the registration commit as the manifests carry it (7 characters).

   ```
   python scripts/m011-exploration.py --run LABEL:CELL=RESULTS/RUN.json ... --results-dir RESULTS --raw-dir RAW --commit COMMIT --out <main repo>/strategies/odte-spx-credit-spread/experiments/E020/result-<commit>
   ```
