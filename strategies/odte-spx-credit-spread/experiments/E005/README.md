# E005 configs

Version 3 is the official baseline (`../../odte-spx-credit-spread.json`, `entryStart` "10:00"). Version 4 is the candidate: the version 3 config with `version` 4 and `entryStart` "10:30", nothing else.

| File | What it is |
|---|---|
| `../../odte-spx-credit-spread.json` | version 3, identity pricing, trace on (control; not duplicated here) |
| `odte-spx-credit-spread-v4.json` | version 4, identity pricing, trace on (candidate) |
| `v3-a0.6.json`, `v3-a0.8.json`, `v3-a1.2.json` | version 3 with `trace` false and `priceScenario` a = b = 0.6 / 0.8 / 1.2 |
| `v4-a0.6.json`, `v4-a0.8.json`, `v4-a1.2.json` | version 4 with `trace` false and `priceScenario` a = b = 0.6 / 0.8 / 1.2 |

The a = b = 1.0 cell is the identity run. Make the eight runs from one clean commit, each exactly once:

```
java -jar tradeevo-app/target/tradeevo.jar backtest --config CONFIG --from 2026-04-01 --to 2026-11-24 --data-dir C:/Workspaces/sharedData/ODTE-SPX --out C:/Workspaces/sharedData/ODTE-SPX/backtest-results
```

with CONFIG each of the eight files above (the two identity configs plus the six cells). Then check the runs and build the tables and verdict:

```
python scripts/compare-entry-candidate.py --control V3.json --candidate V4.json --cell V3-A0.6.json --cell V4-A0.6.json ... [--candidate-entry-start 10:30]
```

See `../E005-entry-start-1030.md`.
