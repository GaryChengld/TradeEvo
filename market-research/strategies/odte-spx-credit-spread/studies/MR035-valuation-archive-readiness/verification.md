# MR035 verification

Authorized MR034 base `c13923d4c36a3b2a168fb5915ddbd3b000048511`. Preregistration `fc0c5c320a93b073b8b70dbfdacce0dc74555a02`. Historical capability freeze `a198c07aa8bebeb970172fa62e36376ed026b6b3`.

| Material stage | Run | Independent run | Byte-identical artifacts |
| --- | --- | --- | ---: |
| Historical observational audit | `20261207T165912Z-75f7658249` | `20261207T165912Z-18d5f734f2` | 4 |
| Schema-bound synthetic fixtures | `20261207T170603Z-c5a0da4fce` | `20261207T170613Z-2df8ec4f4d` | 4 |

All 340 Track B tests passed. Ten focused tests cover identity/immutability, validation, deterministic numeric encoding, early-close scope, close and interval support, source/config and uniqueness, causal reader and scenario isolation, late input, original supported Policy D exits/fees and unknown cause precedence. Independent verification checks committed receipt hashes, the four working and committed schema hashes, original counts, reason totals and synthetic parity. No historical strategy lifecycle parity is claimed.

The first two clean synthetic invocations preceded explicit schema hash binding in the synthetic manifest. They were superseded by the reproduced schema-bound runs above. Fixture outputs and scientific definitions did not change. No failed historical runs or historical pricing calls occurred.

Use the authorized branch and the existing read-only external sources. Set `PYTHONPATH=market-research/strategies/odte-spx-credit-spread/src/opportunities`, `OPENBLAS_NUM_THREADS=1`, and `PYTHONDONTWRITEBYTECODE=1`. Run `archive_readiness_audit` twice, commit its matching receipt, then run `valuation_archive_fixtures` twice and commit its receipt. On this Windows stack the inherited runtime uses `python -c "import platform,runpy; platform.machine=lambda:'AMD64'; runpy.run_module('archive_readiness_audit',run_name='__main__')"` with the corresponding module name for each run. Run `verify.py` after the receipts are committed. The prototype validator requires the local Python `jsonschema` package.

| Deterministic output | Content |
| --- | --- |
| `source-reconciliation.json` | Exact historical census and parent evidence fingerprints |
| `capability-matrix.json` | Every fixed landmark by cohort, scenario and original lifecycle scope |
| `root-cause-summary.json` | Per-scenario and deduplicated gaps by clock, position and date |
| `missingness-ledger.jsonl.gz` | 350,069 scenario slots with gaps, knownness and overlapping reason flags |
| `synthetic-fixtures.json`, `fixture-completeness.json` | Synthetic inputs and schema-validated manifests |
| `fixture-lifecycle-results.json`, `fixture-parity.json` | Synthetic-only lifecycle results and six verified inherited comparison pairs |

The external run root is `C:/Workspaces/sharedData/ODTE-SPX/market-research/MR035-valuation-archive-readiness/runs`. The historical Stage A MR034 atlas remains at `MR034-early-loss-control/runs/20261207T164256Z-96cce14d3c/atlas/index.html` relative to the Track B external research root. No new trading atlas was produced.
