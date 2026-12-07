# MR028 verification and artifact schemas

Preregistration `e2861a42cf866db8569e9a838b5732bf3ae52759`. Market-only freeze `2c75aead57ffe428f75e015e8aab3fa12e89b48f`. Local branch, worktree, prior registry and remote were checked against `324d26942cef4076f4765c8bee410ad5e1a2e092`. The authorized date identities, market-only parent lineage and source-file hashes are retained in the reconciliation. No sealed dates or option outcomes enter Stage A.

| Stage | Primary run | Independent run | Identical output hashes |
| --- | --- | --- | ---: |
| Market-only | `20261207T020549Z-c8416220a4` | `20261207T020603Z-5bcfa6b294` | 9 |
| Archived correspondence and atlas | `20261207T020815Z-9a7ecb0209` | `20261207T020853Z-4bedf2038c` | 154 |

Stage B requires a committed, reproduced Stage A receipt and validates every declared market hash against it before accessing the selection and economic archives. The verifier independently checks the 148-date and exact side-clock identity set, entry anchor exclusion, SLR limits and missingness, required primary report gates, stable window rules, selected identities and all 148 daily HTML pages plus the atlas index. All 276 Track B tests passed. Ten focused MR028 tests extend existing tests for inherited feature, matching, chronology, date-block, identity and market availability behavior.

A pre-freeze draft treated a known SLR failure with an incomplete horizon as an uncensored neighbor when delimiting a window. The classifier was aligned to the frozen complete-window support requirement. An intervening PowerShell replacement failed and the module was restored before the successful production runs. The draft and final market runs had identical artifact hashes, so neither correction changed any observed labels, estimates or gate decisions.

## Reproduction

Run from the dedicated Track B checkout with the authorized archive mounted. The two stage commands each create a new external run ID. Stage B always authenticates the committed Stage A outputs and independent reproduction.

```powershell
$env:PYTHONPATH = 'market-research/strategies/odte-spx-credit-spread/src/opportunities'
$env:OPENBLAS_NUM_THREADS = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
python -c "import platform,runpy; platform.machine=lambda:'AMD64'; runpy.run_module('multi_horizon_market',run_name='__main__')"
python -c "import platform,runpy; platform.machine=lambda:'AMD64'; runpy.run_module('multi_horizon_correspondence',run_name='__main__')"
python market-research/strategies/odte-spx-credit-spread/studies/MR028-multi-horizon-market-risk/verify.py
python -c "import platform,unittest; platform.machine=lambda:'AMD64'; s=unittest.defaultTestLoader.discover('market-research/strategies/odte-spx-credit-spread/tests'); raise SystemExit(not unittest.TextTestRunner().run(s).wasSuccessful())"
```

External root `C:/Workspaces/sharedData/ODTE-SPX/market-research/MR028-multi-horizon-market-risk/runs/`.

| Artifact | Contract |
| --- | --- |
| `source-reconciliation.json` | Date and scheduled population, authenticated parent lineage, exact MR020 causal and price-path parity |
| `causal.jsonl.gz` | Scheduled day and entry identities with only decision-known market features |
| `future-risk.jsonl.gz` | Day, entry, side, supported horizon path objects, SLR/delayed labels, recurrence, path category and distinct original/later-anchor expansion |
| `matches.jsonl.gz`, `primary.json` | Fixed matching keys, paired support, range balance, E01–E06, uncertainty, tails, stability and every gate |
| `asymmetry.jsonl.gz`, `slr-windows.jsonl.gz`, `daily-opportunities.jsonl.gz` | Exact shared-clock risk states, source-contiguous retrospective windows and date-level summaries |
| `market-summary.json` | Risk/path distributions, context, frequency, missingness and stability support |
| `pcv2-links.jsonl.gz`, `correspondence.json` | Exact selected PCV2 geometry and original lifecycle sides, known payoff summaries and paired supported market/economic comparisons |
| `frozen-book-links.jsonl.gz`, `frozen-books.json` | Original exact book admissions with hindsight SLR window correspondence and original archived economics |
| `cases.json`, `atlas/index.html` | Deterministic representative case identities and links to 148 observed daily pages |

Null values remain unknown. All atlas pages separate entry-known market conditions, hindsight risk classification and original modeled economics. The atlas uses observed five-minute data and provides no intrabar-order claim.
