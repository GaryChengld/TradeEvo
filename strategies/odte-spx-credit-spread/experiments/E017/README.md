# E017 configs

Version 3 is the official baseline (`../../odte-spx-credit-spread.json`). E017 is the version 3 config with
`version` 17 and the two exhaustion rules replaced in place: `call-up-exhaustion` becomes `call-down-continuation`,
and `put-down-exhaustion` becomes `put-up-continuation`. The sides and the 2 points are unchanged, and nothing else
changes. Each new rule requires both 10-minute windows strictly with the trend (`spxMomPrev10mEm`, `spxMom10mEm`)
and the net 20-minute move `spxMom20mEm` at least 0.23 in absolute value. Design:
`../../research/M005-trend-continuation.md`.

| File | What it is |
|---|---|
| `../../odte-spx-credit-spread.json` | v3, cell (1, 1), trace on (control and identity run) |
| `../E004/a0.6-b0.6.json`, `../E004/a0.6-b1.0.json`, `../E004/a1.0-b0.6.json` | v3 cells (reused) |
| `odte-spx-credit-spread-v17.json` | E017, cell (1, 1), trace on (identity run) |
| `v17-a0.6-b0.6.json`, `v17-a0.6-b1.0.json`, `v17-a1.0-b0.6.json` | E017 cells, `trace` false |

## 1. Preview (candles and entry identities only, before the runs)

```
python scripts/e017-trend-continuation.py --preview --control C:/Workspaces/sharedData/ODTE-SPX/backtest-results/20261202-184054-98cce0f1.json --raw-dir C:/Workspaces/sharedData/ODTE-SPX/rawdata --identities-out IDS.json
```

## 2. The 8 runs (development dates only), from one clean commit, each exactly once

```
java -jar tradeevo-app/target/tradeevo.jar backtest --config CONFIG --from 2026-04-01 --to 2026-08-31 --data-dir C:/Workspaces/sharedData/ODTE-SPX --out C:/Workspaces/sharedData/ODTE-SPX/backtest-results > LOG 2>&1
```

The CLI prints P&L, so its output goes to a log file, which is not read. Only the run id line is taken from it.

## 3. Checks first, then scoring (one run of the script)

```
python scripts/e017-trend-continuation.py --baseline D015.json --raw-dir C:/Workspaces/sharedData/ODTE-SPX/rawdata --identities IDS.json --v3 V3.json --e017 E17.json --v3-cell ... (x3) --e017-cell ... (x3)
```

The script regenerates the preview once from the development candles. It uses that same data for three checks:
v3 step parity (every fact except the four momentum fields), the four momentum facts in both traces,
and the entry identities. It reads P&L only after all of them pass.

Note on real time: the facts use the exact labels T − 5, T − 15 and T − 25. A real-time evaluation whose T is not on
the 5-minute grid (for example 10:02:17) therefore has no momentum facts, and the two new rules do not score there.
This follows the design.
