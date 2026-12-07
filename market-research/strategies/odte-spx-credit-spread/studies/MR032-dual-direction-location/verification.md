# MR032 verification and artifact contracts

Authorized base `cce4487a64d4f25904d812a1437d468530d60a5d`. Preregistration `abad41e1d62ddda259cf06580722324d4593b728`. Admission freeze `eedfe097b89ab73951bf9f92c1dc0838d2b3414b`.

| Stage | Run | Independent run | Identical artifact hashes |
| --- | --- | --- | ---: |
| Outcome-blind admission | `20261207T064420Z-9fd56cb229` | `20261207T064420Z-4af50fbdb1` | 5 |
| Market, economic and atlas evaluation | `20261207T064739Z-12907ccdf4` | `20261207T064739Z-abc645de4c` | 160 |

Both stages succeeded without technical corrections to code, archived inputs, freeze contents or research definitions. All 313 Track B tests passed. The independent verifier checks receipt contents, both copies of each output, exact A/B parity and alternate chronological selection, signed economic decomposition, coverage identity, and all 148 atlas pages.

Run the modules `dual_location_admission` and `dual_location_evaluation` twice from the dedicated authorized checkout. Set `PYTHONPATH` to `market-research/strategies/odte-spx-credit-spread/src/opportunities`, `OPENBLAS_NUM_THREADS` to `1` and `PYTHONDONTWRITEBYTECODE` to `1`. The evaluation module requires the committed admission receipt. On Windows if inherited numeric libraries reject the runtime machine type, use `python -c "import platform,runpy; platform.machine=lambda:'AMD64'; runpy.run_module('dual_location_evaluation',run_name='__main__')"` with the corresponding module for each stage. Run `verify.py` against the committed receipts. Generated files are separate from source artifacts and each run uses a new ID.

| Output | Contents |
| --- | --- |
| `source-reconciliation.json`, `integrity.json` | Calendar, eligibility and original construction lineage and admission integrity |
| `decision-ledger.jsonl.gz`, `admission-ledger.jsonl.gz`, `parity.jsonl.gz` | Exact causal side-clocks, cap state/action, 592 book-days, archived schedule parity |
| `market.json`, `market-ledger.jsonl.gz`, `market-paired-days.jsonl.gz` | Fixed-calendar captures, support, daily bounds and structural comparisons, precision and risk strata |
| `economics.json`, `economic-ledger.jsonl.gz`, `economic-paired-days.jsonl.gz` | Archived outcomes and identities, standalone performance, paid and unknown schedule amounts, paired bounds and reconciliation |
| `opportunity-diagnosis.json`, `opportunity-marks.jsonl.gz`, `opportunity-days.jsonl.gz` | Hindsight eligible Location opportunities, exclusions and exit ordering |
| `progression.json`, `cases.json`, `atlas/index.html` | Every gate, deterministic representative cases and daily atlas |

External root `C:/Workspaces/sharedData/ODTE-SPX/market-research/MR032-dual-direction-location/runs`. Main atlas `20261207T064739Z-12907ccdf4/atlas/index.html`. Null indicates unknown or inapplicable data as defined by each record status. No-admission dates have zero contribution. An unresolved admission remains unknown for contractual accounting.
