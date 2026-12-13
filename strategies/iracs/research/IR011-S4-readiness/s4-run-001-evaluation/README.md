# IR011-S4 S4-RUN-001: result verification and scientific evaluation

**EXPLORATORY - NOT CONFIRMED.** Status: analysis ready for the owner's scientific review. No economic backtesting, no rerun of scoring, bootstrap or census, no merge into `main`.

Start with [scientific-evaluation-report.md](scientific-evaluation-report.md).

| Item | Purpose |
|---|---|
| [scientific-evaluation-report.md](scientific-evaluation-report.md) | Verification of the run, all registered results with exact numbers, verdict reasons, negative and inconclusive findings, assessment of the hypothesis and of economic backtesting |
| [result-aggregates.json](result-aggregates.json) (+ `.sha256`) | The registered aggregate sections of `result.json`, copied unchanged. Per-date rows, decision records, per-date hindsight lists and path identities are omitted (`_extract.omitted_sections`) |
| [independent-verification-output.txt](independent-verification-output.txt) | 22 of 22 independent checks of the released seal, manifest, receipt, verification report and ledger |
| [result-key-scan-output.txt](result-key-scan-output.txt) | Key-name scan of the full `result.json`: no never-released field name; per-date `outcome` holds classification labels only |
| [aggregate-extract-output.txt](aggregate-extract-output.txt) | Output of the extraction script |
| `evidence/run-files/` | The five review-publishable run files and the completion ledger, byte-identical to the owner's release, with `SHA256SUMS` |
| `evidence/owner-reports/` | The owner's refresh, assemble, launch and verify-release reports, and the read-only release script |
| `tools/` | `verify_release.py`, `make_aggregates.py`, `scan_result_keys.py` (read released copies only; read no value file) |

## Not in the repository

`result.json` (46,906,256 bytes, sha256 `84fe072879b68c05554d210168f912d80f40112189e3ccbda869716568c6b5ae`) stays in the owner's release folder `~/s4-release/S4-RUN-001/`. It contains no never-released field, but it holds per-date decision and outcome-class rows. `verifier-inputs.json` (restricted, outcome-free) and `verifier-outcomes.json` (protected) stay in the sealed run directory and were not opened; only their hashes are cited. The protected run artifacts remain in `/srv/iracs-s4/runs/S4-RUN-001`.

## Known gap

`evidence/owner-reports/verify-release-1.txt` records that the launcher's `verify_published_run` refused to run as uid 0 (a defect of the release script, not of the run). The launcher-based authentication therefore is not part of this evidence. The independent checks in `independent-verification-output.txt` cover the seal, digests, ledger, receipt and bindings.
