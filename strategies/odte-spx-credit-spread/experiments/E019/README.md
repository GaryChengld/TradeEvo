# E019 configs (M009)

E019 is config version 19 under the strategy ID `odte-spx-credit-spread`, run by its own class
`com.tradeevo.strategies.odtespx.ExpansionGateOdteStrategy`. Design: `../../research/M009-market-behaviour-thesis.md`.

**E019 is v3 with one added rule:** v3's settings and rules, unchanged, plus the gate rule `expansion-gate` (action
`EXPANSION_BLOCK`) after v3's rules.

**The gate acts only on v3's final `OPEN`.**
- When the gate rule is TRUE at that step, the entry is cancelled (`NO_TRADE`, reason `EXPANSION_GATE`). Every later
  `OPEN` that day becomes `NO_TRADE` with reason `EXPANSION_DAY_CLOSED`.
- FALSE, UNKNOWN or an absent result leaves v3's decision unchanged.
- An expanding step without a v3 `OPEN` does not close the day. HOLD and CLOSE always pass.

| Label | Gate rule `expansion-gate` |
|---|---|
| E019 | `All[ rangeEm >= 1.6, vixChange > 0 ]` |
| A1 | `rangeEm >= 1.6` |
| A2 | `vixChange > 0` |

Fact definitions:
- `rangeEm`: M008's `ModularFacts` value. It is (max high − min low over the valid grid bars from the first valid bar
  F to T − 5) / (emDay · √((T − F) / 390)).
- `vixChange`: v3's fact, VIX now − the validated opening VIX.

| File | What it is |
|---|---|
| `../../odte-spx-credit-spread.json`, `../E004/a0.6-b0.6.json`, `../E004/a0.6-b1.0.json`, `../E004/a1.0-b0.6.json` | v3, the four pricing cells (control) |
| `odte-spx-credit-spread-v19.json` | E019, cell (1, 1), trace on |
| `v19-a0.6-b0.6.json`, `v19-a0.6-b1.0.json`, `v19-a1.0-b0.6.json` | E019 cells, `trace` false |
| `v19-A1.json` + 3 cells | A1: the gate on `rangeEm` only |
| `v19-A2.json` + 3 cells | A2: the gate on `vixChange` only |

The arms are diagnostics, not candidates.

**Known real-time limit.** `rangeEm` exists only on the 5-minute grid. At an off-grid real-time `asOf` (10:02, say),
the E019 and A1 gate rules cannot be TRUE. The gate then acts only through the earlier grid steps that the real-time
call replays. Backtests and the count run on the grid only and are not affected.

The user's decision (2026-12-03):
- D3 uses the current implementation and the approved count.
- If D3 passes and D4 is reviewed, the freeze candidate first adopts an entry-limited refusal. At an off-grid
  real-time `asOf` where the decision would be `OPEN`, it returns an explicit `NO_TRADE` naming the next
  evaluable grid step. `HOLD` and `CLOSE` for a held position are unchanged.
- The count is then bound again to that implementation, and freezing is decided separately.

`--commit` (step 4) is the abbreviated commit id that the run manifests carry (7 characters).

## Commands

The paths below stand for:
- D015 = `C:/Workspaces/sharedData/ODTE-SPX/backtest-results/20261202-184054-98cce0f1.json`;
- RAW = `C:/Workspaces/sharedData/ODTE-SPX/rawdata`.

1. **Count (D2)** (outcome-free, before any run; Task 5 of the plan):

   ```
   python scripts/m009-expansion-gate.py --count --baseline D015 --raw-dir RAW --out strategies/odte-spx-credit-spread/experiments/E019/count-<HEAD>-worktree
   ```

**Steps 2–4 are Task 6.** They run only after the user confirms the count and its SHA-256 and asks for the commit.

2. **Check the clean commit against the approved count.** COUNT.json is the committed blob (`git show
   <commit>:<count>`), not a checkout:

   ```
   python scripts/m009-expansion-gate.py --check-commit --count-file COUNT.json --count-sha SHA --baseline D015 --raw-dir RAW
   ```

3. **The 16 runs** over 2026-04-01..11-24, each exactly once, from the clean commit, which loads
   `config/pricing-models.json` from that clone. The CLI output goes to log files, which are not read.

   ```
   java -jar tradeevo-app/target/tradeevo.jar backtest --config CONFIG --from 2026-04-01 --to 2026-11-24 --data-dir C:/Workspaces/sharedData/ODTE-SPX --out C:/Workspaces/sharedData/ODTE-SPX/backtest-results > LOG 2>&1
   ```

4. **Checks, then scoring** (one run).
   - `--run` is repeated 16 times. LABEL is one of v3, E019, A1 and A2, and CELL is one of 1-1, 0.6-0.6, 0.6-1.0 and
     1.0-0.6.
   - `--commit` is the approved E019 implementation commit. Every run's `engineCommit` must equal it.

   ```
   python scripts/m009-expansion-gate.py --baseline D015 --raw-dir RAW --count-file COUNT.json --count-sha SHA --commit COMMIT --run LABEL:CELL=RUN.json --out strategies/odte-spx-credit-spread/experiments/E019/result-<commit>
   ```
