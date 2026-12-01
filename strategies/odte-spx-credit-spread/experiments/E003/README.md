# E003 configs

Version 3 is the official baseline (`../../odte-spx-credit-spread.json`). Both candidates are the version 3 config with `version` and the zeroed score weights changed, nothing else. 3a zeroes `positive-gamma`; 3b zeroes `call-short-above-wall` and `put-short-below-wall`.

| File | What it is |
|---|---|
| `../../odte-spx-credit-spread.json` | version 3, identity pricing, trace on (control; not duplicated here) |
| `odte-spx-credit-spread-v7-3a.json` | 3a: version 7, `points.positive-gamma` 0, identity pricing, trace on |
| `odte-spx-credit-spread-v8-3b.json` | 3b: version 8, `points.call-short-above-wall` 0 and `points.put-short-below-wall` 0, identity pricing, trace on |
| `../E005/v3-a0.6.json`, `../E005/v3-a0.8.json`, `../E005/v3-a1.2.json` | version 3 with `trace` false and `priceScenario` a = b = 0.6 / 0.8 / 1.2 (reused, not copied) |
| `v7-a0.6.json`, `v7-a0.8.json`, `v7-a1.2.json` | 3a with `trace` false and `priceScenario` a = b = 0.6 / 0.8 / 1.2 |
| `v8-a0.6.json`, `v8-a0.8.json`, `v8-a1.2.json` | 3b with `trace` false and `priceScenario` a = b = 0.6 / 0.8 / 1.2 |

The a = b = 1.0 cell is the identity run. Make the twelve runs from one clean commit, each exactly once:

```
java -jar tradeevo-app/target/tradeevo.jar backtest --config CONFIG --from 2026-04-01 --to 2026-11-24 --data-dir C:/Workspaces/sharedData/ODTE-SPX --out C:/Workspaces/sharedData/ODTE-SPX/backtest-results
```

with CONFIG each of the twelve files above (the three identity configs plus nine cells). First confirm that the control reproduces the archived version 3 run (Regression Result PASS; the E003 script does not check this itself):

```
python scripts/compare-diagnostic-runs.py C:/Workspaces/sharedData/ODTE-SPX/backtest-results/20261201-032900-a25a579d.json V3.json
```

Then check the runs and build the tables, criteria and verdicts:

```
python scripts/e003-rule-ablation.py --control V3.json --candidate V7.json --candidate V8.json \
  --cell V3-A0.6.json --cell V3-A0.8.json --cell V3-A1.2.json \
  --cell V7-A0.6.json --cell V7-A0.8.json --cell V7-A1.2.json \
  --cell V8-A0.6.json --cell V8-A0.8.json --cell V8-A1.2.json
```

See `../E003-rule-ablation.md`.
