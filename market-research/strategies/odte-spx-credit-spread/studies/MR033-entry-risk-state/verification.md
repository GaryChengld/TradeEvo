# MR033 verification

Preregistration `e4f2667f163cf7f7935347e3ad12a20436a0ae9a`. Admission freeze `b7fab322ca1f00f81c0a676afade7eb8b9f1c033`. The archive was opened in stages. The [implementation note](implementation-note.md) documents the two invalid pre-freeze attempts, the replacement of whole-day profile reads with causal-tape parity, and the archived-decimal geometry correction. The successful admission and evaluation runs below are independently reproduced. All 322 Track B tests passed.

| Stage | Primary run | Independent run | Byte-identical outputs |
| --- | --- | --- | ---: |
| Causal admission | `20261207T121145Z-5a44425413` | `20261207T121233Z-d122582c5c` | 6 |
| Outcome evaluation and atlas | `20261207T121351Z-3e038be5c8` | `20261207T121352Z-7a32338110` | 161 |

Use the dedicated branch and authorized external archives. Configure `PYTHONPATH` as `market-research/strategies/odte-spx-credit-spread/src/opportunities`, `PYTHONDONTWRITEBYTECODE=1` and `OPENBLAS_NUM_THREADS=1`. Run `entry_risk_admission` and then `entry_risk_evaluation` twice each, with admission receipts committed before evaluating. On this Windows Python runtime the inherited scientific dependencies use `python -c "import platform,runpy; platform.machine=lambda:'AMD64'; runpy.run_module('entry_risk_evaluation',run_name='__main__')"`; use the corresponding admission module name for the causal phase. Run `verify.py` against committed receipts. Its independent selection logic checks the disabled-veto identity, exact risk-admissible choice, paired payoff totals, SLR decomposition and atlas paths.

| Artifact | Contract |
| --- | --- |
| `source-reconciliation.json`, `integrity.json` | Authorized census and committed lineage, original and new admission counts, integrity flags |
| `causal-entry-risk.jsonl.gz`, `decisions.jsonl.gz` | Full side-clock causal features and exact construction keys, warning states, direction lock, cap and actions |
| `admission-ledger.jsonl.gz`, `disabled-veto-parity.jsonl.gz` | 444 book-days and 148 original schedule equality records |
| `market.json`, `market-ledger.jsonl.gz`, `market-paired-days.jsonl.gz` | Assessed admissions, scheduled-day capture, paired binary bounds, bootstrap precision and risk plus strata |
| `economics.json`, `economics-ledger.jsonl.gz`, `economic-paired-days.jsonl.gz` | Exact archive outcomes, distinct scenario metrics, contractual bounds and disjoint daily partitions |
| `warning-diagnosis.json`, `warning-marks.jsonl.gz`, `deferral-days.jsonl.gz` | Retrospective state support, episode, timing, omission, cap and prohibited direction accounting |
| `gates.json`, `historical-A-B.json`, `cases.json`, `atlas/index.html` | Registered progression, unchanged single-side context, examples and 148-session atlas |

Null means missing or inapplicable as indicated by each record. Known no-entry has zero capture and payoff. Unresolved admitted payoffs remain unknown. External root `C:/Workspaces/sharedData/ODTE-SPX/market-research/MR033-entry-risk-state/runs`. Atlas relative path `20261207T121351Z-3e038be5c8/atlas/index.html`.
