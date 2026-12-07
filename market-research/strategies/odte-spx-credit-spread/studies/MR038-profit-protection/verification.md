# MR038 verification and reproduction

- Preregistration `44fc3bf88563d7c7540c674788b7c078c721a796`.
- Exact disabled-module parity freeze `72a36211e8146901e427dfd80f6680896430f98e`. Two independent runs matched all 286 complete Policy D scenario lifecycle objects, including unresolved outcomes.
- Exit-decision freeze `bc97211b9fd059222db368323014024135cf529c`. Two independent isolated worker sessions per run reproduced every decision and causal observation hash. The worker used only raw reader commands for the archived scenario's adjusted current observation. The trusted supervisor released each scheduled clock. Original outcome frames were confined to the retrospective verifier.
- [Evaluation receipt](evaluation-receipt.json). The two accepted evaluation executions reproduced the complete 157-file output hash map. This includes all 148 daily atlas pages, index, ledgers, source reconciliation, cases and complete results. The exact same historical inputs were used in each independent run. MR037's pilot partitions were authenticated and rechecked after replay.

## Reproduce

Set `PYTHONPATH` to the strategy's `src/opportunities`. Run `python -m profit_protection_run parity`, `python -m profit_protection_run decisions`, and `python -m profit_protection_run evaluation` in that order. The decision and evaluation commands authenticate the applicable committed freeze and both predecessor manifests. Each execution writes a separate external run ID. Verify `outputs_sha256` equality from both manifests and hash each referenced file. Compare manifests against the committed receipt rather than comparing run-dependent IDs.

The root is `C:\Workspaces\sharedData\ODTE-SPX\market-research\MR038-profit-protection\runs`. The accepted evaluation is `20261207T230459Z-aafb0b724d`. Open `atlas/index.html` within that run. The reproduction is `20261207T230517Z-5f322dc2fd`. Raw inputs and the MR037 valuation archive are read-only.

## Technical corrections and retained attempts

The first retrospective evaluation aborted before opening the outcome sources because the inherited key validator requires a sized row sequence. Materializing the compressed ledger iterator resolved the interface error without changing the frozen causal artifacts. The two initial successful evaluation runs remain external with their manifests. The accepted reporting runs add explicit activation/intervention and unsupported-history ledgers and identify the reported 49 captures by their SLR name. Paired ledger, giveback, cases and atlas hashes are preserved across these reporting revisions. Initial focused tests omitted inherited quality keys in three synthetic exit cases. The fixture was completed and rerun with unchanged decision, cost and Policy D code. An inherited NumPy import waited on a Windows WMI query. For the final test execution, the runner marked the optional _wmi module unavailable before importing unittest. This selected Python's standard platform fallback without changing any test or research computation. Full suite results are recorded in [the test receipt](test-receipt.json).
