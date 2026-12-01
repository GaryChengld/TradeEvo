# E007 configs

Version 3 is the official baseline (`../../odte-spx-credit-spread.json`). The candidate is the version 3 config with `version` and the two zeroed VIX confirmation score weights changed, nothing else: `points.call-vix-rising` and `points.put-vix-falling` are 0. The `call-vix-rising` and `put-vix-falling` rules themselves stay in the config; only their score weight is zero.

| File | What it is |
|---|---|
| `../../odte-spx-credit-spread.json` | version 3, identity pricing, trace on (control; not duplicated here) |
| `odte-spx-credit-spread-v9.json` | candidate: version 9, `points.call-vix-rising` 0 and `points.put-vix-falling` 0, identity pricing, trace on |
| `../E005/v3-a0.6.json`, `../E005/v3-a0.8.json`, `../E005/v3-a1.2.json` | version 3 with `trace` false and `priceScenario` a = b = 0.6 / 0.8 / 1.2 (reused, not copied) |
| `v9-a0.6.json`, `v9-a0.8.json`, `v9-a1.2.json` | candidate with `trace` false and `priceScenario` a = b = 0.6 / 0.8 / 1.2 |

The a = b = 1.0 cell is the identity run. Make the eight runs from one clean commit, each exactly once:

```
java -jar tradeevo-app/target/tradeevo.jar backtest --config CONFIG --from 2026-04-01 --to 2026-11-24 --data-dir C:/Workspaces/sharedData/ODTE-SPX --out C:/Workspaces/sharedData/ODTE-SPX/backtest-results
```

with CONFIG each of the eight files above (the two identity configs plus six cells). First confirm that the control reproduces the archived version 3 run (Regression Result PASS; the E007 script does not check this itself):

```
python scripts/compare-diagnostic-runs.py C:/Workspaces/sharedData/ODTE-SPX/backtest-results/20261201-032900-a25a579d.json V3.json
```

Then check the runs and build the tables, criteria and verdict:

```
python scripts/e007-vix-ablation.py --control V3.json --candidate V9.json \
  --cell V3-A0.6.json --cell V3-A0.8.json --cell V3-A1.2.json \
  --cell V9-A0.6.json --cell V9-A0.8.json --cell V9-A1.2.json
```

See `../E007-vix-confirmation-ablation.md`.
