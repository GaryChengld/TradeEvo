# MR022 source authentication and reproduction

The authorized parent was `6e7950c9e821cc7fb16baa58f724e1d907483be7`. Preregistration is `abe8ae768a8a4da8041baa711a50df9b98f1c4da`. The market-only freeze is `508316f84b467973a1caf597afb7913e296e5184`.

| Source | Authentication |
| --- | --- |
| MR015 completed-market input and MR016 RSI, SPY proxy, displacement and history | Inherited source receipts and independent recomputation. The directly authenticated MR015 run was `20261205T203439Z-bd8fd4237b`, freeze `ac28bedf6f8d6ded74a558a5180324fe836f9d1e`; both agree with the MR016 parent manifest and date set. |
| MR017 | Frozen causal admission receipt and original 148-date identity. |
| MR019-S01 | Committed selection freeze and separate revaluation receipt. Reconcile geometry, position ID, scenario, target and exact stop/lifecycle accounting. |
| MR020 | Committed market-only location/risk receipt and separate stop-buffer receipt. Recompute completed-bar location and extrema. |
| MR021 | Committed admission freeze and reproduced analysis receipt. Preserve original admission, outcome, location episode and later mark identities. |

The market stage reads no option-payoff, lifecycle or opportunity archive. When opening new option comparisons the B/C driver first verifies the exact committed MR022 market receipt, both runs, source code and stage isolation. All earlier input receipts remain unchanged. Source identities and data hashes are retained in the external manifests and [market freeze](market-freeze.json). The source readers were scoped to the authorized archive cohort.

Root outside Git is `C:/Workspaces/sharedData/ODTE-SPX/market-research/MR022-conditional-momentum-exhaustion/runs/`.

| Stage | Primary run | Independent run | Deterministic artifacts |
| --- | --- | --- | ---: |
| A market only | `20261206T185655Z-21213b7baf` | `20261206T185658Z-40470bc998` | 9 |
| B/C complete | `20261206T190114Z-b201169d65` | `20261206T190114Z-8884e2a60c` | 156 |

The full Track B suite passed **227 tests**. The [verification program](verify_reproduction.py) checks all deterministic hashes, all 5,195 archived position lifecycles, 196 original admissions, 60 original later diagnostics and 148 daily atlas links against the committed receipts. It retains the market-only causal and projected-observation separation. [Completed analysis receipt](analysis-receipt.json)

The first Stage A attempt in both invocations stopped before producing any results. The inherited identity-index helper requires a sized sequence, and the code had passed a generator. Materializing that same filtered sequence fixed the error. The correction preserves every selected identity, registered definition, match, threshold and statistical procedure. Both completed Stage A and both B/C invocations match exactly within their respective stages.

## Reproduce from the Track B branch root

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONPATH = 'market-research/strategies/odte-spx-credit-spread/src/opportunities'
python -m momentum_market
python -m momentum_outcomes
python market-research/strategies/odte-spx-credit-spread/studies/MR022-conditional-momentum-exhaustion/verify_reproduction.py
python -m unittest discover -s market-research/strategies/odte-spx-credit-spread/tests
```

Keep the already committed receipts intact when rerunning. The commands generate unique external output directories. Compare the new manifest output map with the corresponding receipt. In the locked Windows research shell, the inherited process-local `platform.machine` override can provide the known AMD64 architecture if the host probe is denied.
