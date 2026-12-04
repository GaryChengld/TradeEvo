# E021 configs (M014)

E021 is config version 21 under the strategy ID `odte-spx-credit-spread`. It runs on its own class,
`com.tradeevo.strategies.odtespx.OpeningRangeGuardOdteStrategy`. Design: `../../research/M014-opening-range-structure.md`.

**E021 is v3 with two added rules.** v3's settings and rules are unchanged, and the two guard rules follow v3's rules:

| Rule | Condition | Action |
|---|---|---|
| `or-mid-block-call` | `spxVsOr1000Mid > 0` (SPX above OR Mid) | `OR_MID_BLOCK_CALL` |
| `or-mid-block-put` | `spxVsOr1000Mid < 0` (SPX below OR Mid) | `OR_MID_BLOCK_PUT` |

**The guard acts only on v3's final `OPEN`.**
- A CALL `OPEN` is cancelled when the call rule is TRUE, and a PUT `OPEN` when the put rule is TRUE. The decision
  becomes `NO_TRADE` with reason `OR_MID_GUARD`.
- After that, every later `OPEN` on that day becomes `NO_TRADE` with reason `OR_MID_DAY_CLOSED`. There is no
  replacement and no side switch.
- FALSE leaves v3's decision unchanged. This includes SPX exactly at Mid, where both rules are FALSE.
- UNKNOWN also leaves v3's decision unchanged; the facts give the reason. So does every other kind of decision.

**Facts** (`OpeningRange1000`)
- These facts are separate from the existing `openingRange*` facts of `DiagnosticFacts`, which are unchanged.
- `or1000Type`: FULL (09:30–09:55, 6 bars) or SHORT (no 09:30 bar in the file; 09:35–09:55, 5 bars).
- `or1000Status`: COMPLETE, UNKNOWN or NOT_YET. NOT_YET applies before 10:00.
- `or1000Reason`: NO_OPENING_BAR, MISSING_BAR, INVALID_BAR, ZERO_WIDTH or NO_SPX.
- `or1000High`, `or1000Low`: the range's highest high and lowest low.
- `or1000Mid`, `or1000Width`: exact decimals.
- `spxVsOr1000Mid`: SPX − Mid, exact.
- `or1000Position`: ABOVE, UPPER, MID, LOWER or BELOW. It is descriptive only.

| File | What it is |
|---|---|
| `../../odte-spx-credit-spread.json` and `../E004/a0.6-b0.6.json`, `../E004/a0.6-b1.0.json`, `../E004/a1.0-b0.6.json` | v3 in the four pricing cells (control) |
| `odte-spx-credit-spread-v21.json` | E021, cell (1, 1), with trace on |
| `v21-a0.6-b0.6.json`, `v21-a0.6-b1.0.json`, `v21-a1.0-b0.6.json` | E021 cells, with `trace` false |

## Phase 3 commands (approved in principle; the formal run waits for the Pre-run Review; nothing has been run)

The paths below stand for:
- RAW = `C:/Workspaces/sharedData/ODTE-SPX/rawdata`;
- COV = `strategies/odte-spx-credit-spread/research/M014/coverage.json`.

1. **Clean clone of the implementation commit.**

   ```
   git clone -c core.autocrlf=false <repo> <clone>
   git checkout <commit>
   ```

   Build there with `./mvnw -q package` (tests on). The jar loads `config/pricing-models.json` from the clone.

2. **The eight runs** over 2026-04-01..11-24, each exactly once:
   - v3: `odte-spx-credit-spread.json` and the three E004 cells;
   - v21: `odte-spx-credit-spread-v21.json` and the three `v21-*` cells.

   The CLI output goes to log files, which are not read.

   ```
   java -jar tradeevo-app/target/tradeevo.jar backtest --config CONFIG --from 2026-04-01 --to 2026-11-24 --data-dir C:/Workspaces/sharedData/ODTE-SPX --out C:/Workspaces/sharedData/ODTE-SPX/backtest-results > LOG 2>&1
   ```

3. **Identity gate.** It must PASS before any P&L is read. On FAIL, stop and check the cause.
   - The output is PASS / FAIL with mismatches named by date. It never reports P&L.
   - `--run` is given eight times. LABEL is `v3` or `v21`, and CELL is `1-1`, `0.6-0.6`, `0.6-1.0` or `1.0-0.6`.

   ```
   python scripts/e021-identity.py --coverage COV --commit COMMIT --run LABEL:CELL=RUN.json ... --out strategies/odte-spx-credit-spread/experiments/E021/identity-<commit>
   ```

4. **One scoring**, under the pre-specified evaluation (design §6, operational definitions §12) and the fixed group
   analysis (design §10).
   - The script refuses unless the identity gate passed on the same eight files.
   - The output is create-only.

   ```
   python scripts/e021-score.py --coverage COV --identity strategies/odte-spx-credit-spread/experiments/E021/identity-<commit>.json --run LABEL:CELL=RUN.json ... --out strategies/odte-spx-credit-spread/experiments/E021/result-<commit>
   ```
