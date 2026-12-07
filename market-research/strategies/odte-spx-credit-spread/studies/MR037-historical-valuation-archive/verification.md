# Reproduction and corrections

Run these commands in the authorized Track B worktree with `market-research/strategies/odte-spx-credit-spread/src/opportunities` on PYTHONPATH and the existing Track B Python environment.

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
python -m historical_archive_run A
python -m historical_archive_run A
```

Compare the independent manifests and every indexed partition hash. Run the strategy and common Track B unittest suites. Commit the verified pilot receipt before running `python -m historical_archive_run B` twice. A missing or failed receipt blocks Stage B in code. After independently reproducing and committing a passing full-scope receipt, `python -m historical_archive_run checkpoint` produces capacity accounting for MR034. Each command allocates a new external run directory. It uses no pricing calculator.

The outcome-independent archive writer and replay finish before the retrospective lifecycle tapes are loaded for comparison. The index, parity ledgers, calendar, source lineage and capability are deterministic. Runtime and allocation measurements are outside the matching hash family.

## Preserved correction history

| Run | Technical failure or disposition |
| --- | --- |
| `20261207T182616Z-c6cbbace31` | Published all pilot partitions. The retrospective verifier stopped unpacking the stored definition, records and provenance triple. The correction changed tuple unpacking only. The original run and failed manifest remain external. |
| `20261207T182700Z-0370000001`, `20261207T182700Z-0370000002` | Concurrent pilot attempts timed out waiting for the Windows reader at startup. The manifests and partitions remain external. |
| `20261207T182800Z-0370000003`, `20261207T182800Z-0370000004` | Superseded runs encountered a mixed worker/driver startup protocol because the checkout changed while their spawn phase was pending. Both failed before parity. Accepted runs use one committed implementation throughout. |

The storage reader now keeps one date partition in memory. A separate initialization handshake distinguishes process start from the first clock grant. Windows startup timeouts have no effect on which observations are released or how they are valued. The first isolated regression used the wrong assertion for a Conservative fixture that resolves after the Baseline ambiguity. The corrected test verifies both original statuses without changing the Policy D implementation.

A diagnostic reran the inherited direct evaluator against the first pilot's retained raw tape and compared it with the original archives. It reported 286 matching lifecycles and 4,617 exact observable comparisons. That diagnostic does not substitute for independent MR036 causal archive replay.
