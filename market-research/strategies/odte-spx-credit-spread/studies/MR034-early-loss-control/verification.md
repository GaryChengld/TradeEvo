# MR034 verification

Preregistration `998523904b1da9ad6ac2d68e1cb90bfc8a8f86e0`. Capability freeze `bec60b514ab63e648d7b1e75a7af302665b3e4bf`.

| Reproduced material stage | Primary run | Independent run | Identical artifact hashes |
| --- | --- | --- | ---: |
| Stage A capability, identities and sealed causal projection | `20261207T164110Z-407420922e` | `20261207T164110Z-a30935b995` | 5 |
| Capability-only publication and daily atlas | `20261207T164256Z-96cce14d3c` | `20261207T164257Z-b9e4a2bc0b` | 150 |

All **330 Track B tests** passed. Eight new tests cover the exact clock, inclusive boundary, original costs, adjusted mark identity and rounding, original exit precedence, absent prefixes, one-time consumption, disabled policy decision, and unsupported lifecycle and archive gates. The independent verifier separately checks both sets of artifact hashes, the identity census, exact observation timestamps, support reconstruction and each atlas path. Synthetic disabled-module fixtures were exercised. Historical D03 disabled-module payoff parity and paired loss/downside verification were unreached because of the Stage A stop. No failed material runs or post-capability technical corrections occurred.

Use the authorized Track B checkout and existing archive. Set `PYTHONPATH` to `market-research/strategies/odte-spx-credit-spread/src/opportunities`, `OPENBLAS_NUM_THREADS=1` and `PYTHONDONTWRITEBYTECODE=1`. Run `early_loss_capability` twice before committing its receipt. Run `early_loss_capability_atlas` twice after the capability freeze. On the inherited Windows numerical stack, `python -c "import platform,runpy; platform.machine=lambda:'AMD64'; runpy.run_module('early_loss_capability',run_name='__main__')"` selects the existing runtime workaround. Substitute the atlas module for publication. Run `verify.py` against committed receipts. The atlas generator reads only the frozen capability artifacts.

| Artifact | Contract |
| --- | --- |
| `source-reconciliation.json`, `entry-identity.jsonl.gz` | Parent lineage, 148 D01 book-days and exact 143 position keys |
| `capability.json`, `checkpoint-support.jsonl.gz` | All 286 scenario entries with original applicability, checkpoint availability and exact prefix status |
| `causal-lifecycle-observations.jsonl.gz` | Existing adjusted-debit observations through the checkpoint or prior original exit. A later exit and eventual payoff are absent from the record. |
| `cases.json`, `atlas/index.html` | Earliest deterministic capability cases and 148 date pages |

External root `C:/Workspaces/sharedData/ODTE-SPX/market-research/MR034-early-loss-control/runs`. Capability run `20261207T164110Z-407420922e`. Atlas `20261207T164256Z-96cce14d3c/atlas/index.html`. No economic or exit-decision receipt exists.
