# MR027 verification and artifact schema

Preregistration `f2b07f79d5d82b9c79643bca1ea2135cb8b31631`. Authenticated archive support STOP freeze `22afa78ba20f72eca0a3ea0ee7dfc561320bf714`. The permitted Track B checkout, remote base and registry were checked before work. The separate main checkout held unrelated changes and was left untouched.

The source validator authenticates the exact MR026 Stage A tapes and independent reproduction, MR026 analysis and book links, MR025 market and lifecycle manifests, MR019-S01 revaluation, MR019 parent paths, and the inherited pricing parameter blob. The MR020 original adjusted trace and historical Policy D and book receipts were authenticated before registration. No new option valuation was calculated.

The independent support runs `20261207T010530Z-37baecbc0f` and `20261207T010539Z-c474fa4564` have identical compressed ledgers and summaries. The verifier independently rechecks all 5,195 ledger rows against the expected grid, close and range clocks, date scope, gate denominators and decision. All 266 Track B tests passed. During implementation, tuple-key lookups and the book population field were aligned to existing schema before successful execution. The duplicate-source membership guard was then corrected to use the same tuple key, and both outputs were verified byte-for-byte against the first run. No scientific criteria or results changed.

External root `C:/Workspaces/sharedData/ODTE-SPX/market-research/MR027-fixed-geometry-valuation-reconstruction/runs/`. Each run contains:

| File | Contents |
| --- | --- |
| `manifest.json` | Run identity, authorized dates, source fingerprints, Stage A decision, code and artifact hashes |
| `capability-summary.json` | Side and transition coverage, exact gate tests, missing-data census and frozen-book support |
| `capability-ledger.jsonl.gz` | One row per selected identity with complete geometry, exact raw source identity, expected grid, archived close and interval clocks, missing clocks, window prefix, deadline and post-exit support |

No adjusted price tape, parity ledger, mixed replay or valuation atlas was generated after STOP. The external MR026 atlas and prior reports remain available under their original authenticated runs.

Run from the dedicated Track B checkout:

```powershell
$env:PYTHONPATH = 'market-research/strategies/odte-spx-credit-spread/src/opportunities'
$env:OPENBLAS_NUM_THREADS = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
python -c "import platform,runpy; platform.machine=lambda:'AMD64'; runpy.run_module('valuation_reconstruction_audit',run_name='__main__')"
python market-research/strategies/odte-spx-credit-spread/studies/MR027-fixed-geometry-valuation-reconstruction/verify.py
python -c "import platform,unittest; platform.machine=lambda:'AMD64'; s=unittest.defaultTestLoader.discover('market-research/strategies/odte-spx-credit-spread/tests'); raise SystemExit(not unittest.TextTestRunner().run(s).wasSuccessful())"
```
