# E009 configs

Version 3 is the official baseline (`../../odte-spx-credit-spread.json`, no confirmation settings). Both candidates are the version 3 config with `version`, `entryConfirmationSteps` and `entryConfirmationPreWindow` changed, nothing else.

| File | What it is |
|---|---|
| `../../odte-spx-credit-spread.json` | version 3, identity pricing, trace on (control; not duplicated here) |
| `odte-spx-credit-spread-v5-9a.json` | 9a: version 5, `entryConfirmationSteps` 2, `entryConfirmationPreWindow` true, identity pricing, trace on |
| `odte-spx-credit-spread-v6-9b.json` | 9b: version 6, `entryConfirmationSteps` 2, `entryConfirmationPreWindow` false, identity pricing, trace on |
| `../E005/v3-a0.6.json`, `../E005/v3-a0.8.json`, `../E005/v3-a1.2.json` | version 3 with `trace` false and `priceScenario` a = b = 0.6 / 0.8 / 1.2 (reused, not copied) |
| `v5-a0.6.json`, `v5-a0.8.json`, `v5-a1.2.json` | 9a with `trace` false and `priceScenario` a = b = 0.6 / 0.8 / 1.2 |
| `v6-a0.6.json`, `v6-a0.8.json`, `v6-a1.2.json` | 9b with `trace` false and `priceScenario` a = b = 0.6 / 0.8 / 1.2 |

The a = b = 1.0 cell is the identity run. Make the twelve runs from one clean commit, each exactly once:

```
java -jar tradeevo-app/target/tradeevo.jar backtest --config CONFIG --from 2026-04-01 --to 2026-11-24 --data-dir C:/Workspaces/sharedData/ODTE-SPX --out C:/Workspaces/sharedData/ODTE-SPX/backtest-results
```

with CONFIG each of the twelve files above (the three identity configs plus nine cells). Then check the runs and build the tables, criteria and verdicts:

```
python scripts/e009-entry-persistence.py --control V3.json --candidate V5.json --candidate V6.json --cell V3-A0.6.json --cell V3-A0.8.json --cell V3-A1.2.json --cell V5-A0.6.json ... (nine cell files)
```

See `../E009-entry-persistence.md`.
