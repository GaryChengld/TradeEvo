# MR030 verification and artifact schemas

Authorized base `e93ac3cb04591373695f33992bf1bc4d5219dffd`. Preregistration `56b791508e04ecd55d39a531f507dfb848b42568`. Admission freeze `8468914520114777ca4bcaa1205d36f49db246c3`. The dedicated Track B checkout, registry and remote matched the authorized base. No completed MR030 existed at that base. Changes are limited to `market-research/`.

| Stage | Primary run | Independent reproduction | Byte-identical output hashes |
| --- | --- | --- | ---: |
| Outcome-blind admissions | `20261207T031058Z-39168fc19e` | `20261207T031341Z-867439af2a` | 5 |
| Frozen market and archived economic evaluation | `20261207T031956Z-a7db80e216` | `20261207T031955Z-3da3309f1a` | 159 |

Admission verifies the original MR021 eligible mark identity against the causal MR029 location and episode tape. MR028 historical label bytes are authenticated as an opaque compressed input. The guarded reader decodes exact same-date 48-side-clock rows only after that morning's complete admission sequence is supplied. Headers, label scope, and release date are checked before cumulative counts change. The outcome of a date can affect only strictly later decision days. The last authorized date is never released for training.

The independent verifier reconstructs date-level sufficient statistics, expanding state supports, exact rational probabilities, decision precedence, cap transitions, eligibility-boundary clocks and admitted position identities. It also reconstructs each of the four comparison-calendar precisions and captures from daily rows, verifies contractual binary capture bounds and archived unresolved payoff treatment, and checks all 148 atlas pages plus the index. All 294 Track B tests passed.

The first evaluation attempt reached the inherited MR021 verdict helper, which requires an old risk Holm field even when only its economic fields are retained. The MR030 adapter now supplies null for that unused field. The evaluation was then run twice. This affected evaluation execution and no rule, freeze, archive, estimand, support threshold or MR030 gate.

## Reproduction

From the dedicated Track B checkout with the authorized archive available:

```powershell
$env:PYTHONPATH = 'market-research/strategies/odte-spx-credit-spread/src/opportunities'
$env:OPENBLAS_NUM_THREADS = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
python -c "import platform,runpy; platform.machine=lambda:'AMD64'; runpy.run_module('sequential_selection_admission',run_name='__main__')"
python -c "import platform,runpy; platform.machine=lambda:'AMD64'; runpy.run_module('sequential_selection_evaluation',run_name='__main__')"
python market-research/strategies/odte-spx-credit-spread/studies/MR030-sequential-opportunity-selection/verify.py
python -c "import platform,unittest; platform.machine=lambda:'AMD64'; s=unittest.defaultTestLoader.discover('market-research/strategies/odte-spx-credit-spread/tests'); raise SystemExit(not unittest.TextTestRunner().run(s).wasSuccessful())"
```

Both phase commands write unique external run IDs. Evaluation reads the exact committed and reproduced admission freeze. External root `C:/Workspaces/sharedData/ODTE-SPX/market-research/MR030-sequential-opportunity-selection/runs/`.

| Artifact | Contract |
| --- | --- |
| `source-reconciliation.json` | Authorized dates, morning decision count, common eligibility and source hashes |
| `decisions.jsonl.gz`, `admissions.jsonl.gz` | All causal decisions and reason precedence, exact archived candidate/admitted IDs, and the frozen E03 daily schedule |
| `historical-state-estimation.jsonl.gz`, `released-daily-rates.jsonl.gz` | Six point-in-time state snapshots and historical eligible supported counts exposed only for a later date |
| `market-results.json`, `market-admission-ledger.jsonl.gz` | Fixed 128-date schedule, per-book support, precision resampling, market comparison and gate audit |
| `paired-capture-days.jsonl.gz` | Identical, shared different, candidate-only, reference-only, neither, or unsupported dates and binary bounds |
| `diagnosis.json`, `eligible-opportunity-outcomes.jsonl.gz`, `selection-dates.jsonl.gz` | Hindsight SLR labels for all eligible marks, timing and omission audit, state frequencies and descriptive calibration |
| `economics.json`, `economic-admission-ledger.jsonl.gz`, `paired-payoff-days.jsonl.gz` | Exact archived original position geometry and scenarios, support, known payoff, contractual bounds and economic progression |
| `cases.json`, `atlas/index.html` | Deterministic case identifiers and 148 distinct daily pages |

Null indicates unavailable support or an unknown outcome as specified per record. Known no-trade dates in the evaluation calendar contribute zero SLR captures and zero payoff. The atlas keeps decision-known information, retrospective market windows and archived economic outcomes separate.
