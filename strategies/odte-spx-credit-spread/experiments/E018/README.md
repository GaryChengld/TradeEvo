# E018 configs (M008)

E018 is config version 18 under the strategy ID `odte-spx-credit-spread`, run by its own class
`com.tradeevo.strategies.odtespx.ModularOdteStrategy`. Design:
`../../research/M008-strategy-architecture.md`.

**Settings:** v3's, with `entryEnd` "12:00" and no score points.

**The entry decision is four modules, as core rules with E018 actions:**

| Rule | Action | Condition |
|---|---|---|
| `state-stressed` | `STATE_BLOCK` | `rangeEm` ≥ 2.5 |
| `direction-put` | `DIRECTION_PUT` | `move30Em` > 0 |
| `direction-call` | `DIRECTION_CALL` | `move30Em` < 0 |
| `risk-put-impulse` | `RISK_BLOCK_PUT` | `putImpulseTowardEm` ≥ 1.0 |
| `risk-call-impulse` | `RISK_BLOCK_CALL` | `callImpulseTowardEm` ≥ 1.0 |

Entry Timing is the window 10:00–12:00, both ends included.

| File | What it is |
|---|---|
| `../../odte-spx-credit-spread.json`, `../E004/a0.6-b0.6.json`, `../E004/a0.6-b1.0.json`, `../E004/a1.0-b0.6.json` | v3, the four pricing cells (control) |
| `odte-spx-credit-spread-v18.json` | E018 (A0), cell (1, 1), trace on |
| `v18-a0.6-b0.6.json`, `v18-a0.6-b1.0.json`, `v18-a1.0-b0.6.json` | E018 cells, `trace` false |
| `v18-A1.json` + 3 cells | A1: no `state-stressed` rule |
| `v18-A2.json` + 3 cells | A2: direction from `spxVsVwapPct` (v3's VWAP side) |
| `v18-A3.json` + 3 cells | A3: direction rules swapped |
| `v18-A4.json` + 3 cells | A4: no risk rules |
| `v18-A5.json` + 3 cells | A5: `entryEnd` "15:00" |

The arms are diagnostics, not candidates.

## Commands (Task 6 of the plan, only after the user approves the preview and the commit)

1. **Preview** (outcome-free, before any run):

   ```
   python scripts/m008-modular-architecture.py --preview --baseline C:/Workspaces/sharedData/ODTE-SPX/backtest-results/20261202-184054-98cce0f1.json --raw-dir C:/Workspaces/sharedData/ODTE-SPX/rawdata --out strategies/odte-spx-credit-spread/experiments/E018/preview-<commit>
   ```

2. **Check the clean commit against the approved preview:**

   ```
   python scripts/m008-modular-architecture.py --check-commit --preview-file PREVIEW.json --preview-sha SHA --baseline D015.json --raw-dir RAW
   ```

3. **The 28 runs** over 2026-04-01..11-24, each exactly once, from the clean commit. The CLI output goes to log
   files, which are not read.

   ```
   java -jar tradeevo-app/target/tradeevo.jar backtest --config CONFIG --from 2026-04-01 --to 2026-11-24 --data-dir C:/Workspaces/sharedData/ODTE-SPX --out C:/Workspaces/sharedData/ODTE-SPX/backtest-results > LOG 2>&1
   ```

4. **Checks, then scoring** (one run). The `--run` argument is repeated 28 times, with LABEL one of v3 and A0..A5,
   and CELL one of 1-1, 0.6-0.6, 0.6-1.0 and 1.0-0.6:

   ```
   python scripts/m008-modular-architecture.py --baseline D015.json --raw-dir RAW --preview-file PREVIEW.json --preview-sha SHA --run LABEL:CELL=RUN.json --out strategies/odte-spx-credit-spread/experiments/E018/result-<commit>
   ```
