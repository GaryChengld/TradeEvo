# E015 configs

Version 3 is the official baseline (`../../odte-spx-credit-spread.json`). E015 is the version 3 config with
`version` 15, two added score rules (`put-cross-divergence`, `call-cross-divergence`) and their points (−10 each),
nothing else. Design: `../../research/M003-dynamic-behaviour.md`.

| File | What it is |
|---|---|
| `../../odte-spx-credit-spread.json` | v3, cell (1, 1), trace on (control and identity run) |
| `../E004/a0.6-b0.6.json`, `../E004/a0.6-b1.0.json`, `../E004/a1.0-b0.6.json` | v3 cells (0.6, 0.6), (0.6, 1.0), (1.0, 0.6) (reused; they differ from v3 only in `trace` and `priceScenario`) |
| `odte-spx-credit-spread-v15.json` | E015, cell (1, 1), trace on (identity run) |
| `v15-a0.6-b0.6.json`, `v15-a0.6-b1.0.json`, `v15-a1.0-b0.6.json` | E015 cells, `trace` false |

## 1. Preview (entry-time only, before the runs)

```
python scripts/e015-cross-divergence.py --preview --control C:/Workspaces/sharedData/ODTE-SPX/backtest-results/20261202-184054-98cce0f1.json --identities-out IDS.json
```

It replays the D015 baseline's development trace and writes the day-by-day entry identities. No P&L is read.

## 2. The 8 runs (development dates only), from one clean commit, each exactly once

```
java -jar tradeevo-app/target/tradeevo.jar backtest --config CONFIG --from 2026-04-01 --to 2026-08-31 --data-dir C:/Workspaces/sharedData/ODTE-SPX --out C:/Workspaces/sharedData/ODTE-SPX/backtest-results > LOG 2>&1
```

with CONFIG each of the eight files above. The CLI prints P&L, so its output goes to a log file, which is not read;
only the result file path is taken from it.

## 3. Identity first, then scoring

```
python scripts/e015-cross-divergence.py --baseline D015.json --identities IDS.json --v3 V3.json --e015 E15.json --v3-cell ... --v3-cell ... --v3-cell ... --e015-cell ... --e015-cell ... --e015-cell ...
```

The script checks the runs and the entry identities (the (1, 1) runs against the preview, trade by trade, then each
cell against its own (1, 1) run) before it reads any P&L. If a check fails, it exits 1 and shows no P&L.
