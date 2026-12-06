# MR019-S01 Practical Credit Configuration V2

[Specification](specification.md) · [PCV2 configuration](pcv2.json) · [Selection freeze](selection-freeze.json) · [Research report](report.md) · [Negative evidence](negative-findings.md) · [Artifact schema](artifact-schema.md) · [Verification](verification.md) · [Revaluation receipt](revaluation-receipt.json)

The user confirmed 10-point SPX 0DTE spreads, a 1.10 target, the 1.00–1.20 adjusted Baseline band and dynamic strictly OTM strikes. Thirty points describes a typical distance. The completed supplement preserves MR019 as the width-10 PCV1 comparison and retains MR017 E01's Not Practically Supported status.

## Reproduction

From the Track B worktree, use the existing research Python environment and Java calculator. PCV2 authenticates the MR019 construction and payoff manifests and existing MR010, MR016 and MR017 receipts.

```powershell
$env:PYTHONPATH='market-research/strategies/odte-spx-credit-spread/src/opportunities'
$env:OPENBLAS_NUM_THREADS='1'
python -B -m unconstrained_selection
python -B -m unconstrained_study
python -B -m unittest discover -s market-research/strategies/odte-spx-credit-spread/tests
python -B market-research/strategies/odte-spx-credit-spread/studies/MR019-S01-unconstrained-target-credit/verify_reproduction.py
```

The selection process calculates a fresh census using the authenticated parent grid. The guarded payoff stage consumes the committed selection and checks exact reused-path parity. Open `atlas/index.html` under the verified payoff run.
