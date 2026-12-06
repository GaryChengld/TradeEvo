# MR019 Practical Credit Spread Construction and Historical Opportunity Revaluation

[Preregistration](specification.md) · [PCV1 configuration](pcv1.json) · [Committed selection freeze](selection-freeze.json) · [Research report](report.md) · [Artifact schema](artifact-schema.md) · [Source authentication](source-authentication.md) · [Revaluation receipt](revaluation-receipt.json) · [Verification](verification.md)

PCV1 uses short strikes at least 30 SPX points from the observed entry spot, and Baseline adjusted credit between 1.00 and 1.20 points. The existing calculator, pricing scenarios and Policy D determine model feasibility and subsequent modeled outcomes. The 10-point width is provisional. Five-point positions are a separate research configuration, and the study reproduces frozen MR017 entries without shifting them. MR017's original verdict remains Not Practically Supported.

## Reproduce

Use the Track B worktree, its existing Python research dependencies, Java compiler and the same MR001/MR002/MR006-S01/MR010/MR015/MR016/MR017 authenticated artifacts. The required Jackson dependency hashes and exact calculator version are recorded in the run manifest.

```powershell
$env:PYTHONPATH='market-research/strategies/odte-spx-credit-spread/src/opportunities'
$env:OPENBLAS_NUM_THREADS='1'
python -B -m practical_selection
python -B -m practical_study
python -B -m unittest discover -s market-research/strategies/odte-spx-credit-spread/tests
python -B market-research/strategies/odte-spx-credit-spread/studies/MR019-practical-credit-construction/verify_reproduction.py
```

The selection command computes a new independent census. The revaluation command consumes the committed selection artifact, checks its separately completed selection reproduction, and verifies the old-path parity audit before opening new paths. Outputs land in unique directories under `C:\Workspaces\sharedData\ODTE-SPX\market-research\MR019-practical-credit-construction\runs\`. Open `atlas/index.html` in the verified revaluation run.
