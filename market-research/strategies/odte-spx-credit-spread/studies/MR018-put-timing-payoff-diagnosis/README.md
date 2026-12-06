# MR018 Put opportunity timing and payoff mechanism diagnosis

[Preregistration](specification.md) · [Accounting basis](accounting-basis.md) · [Report](report.md) · [Mechanism evidence register](mechanism-register.md) · [Negative findings](negative-findings.md) · [Artifact schema](artifact-schema.md) · [Validation](verification.md) · [Reproduction receipt](diagnosis-receipt.json)

MR018 diagnoses the 18 frozen MR017 books on the authorized 148-session archive. The study uses exact admissions, stored option model marks, market paths and opportunity labels. The designated d10w10 Baseline verdict from MR017 remains Not Practically Supported.

## Reproduce

From the dedicated Track B worktree with the existing Python research dependencies:

```powershell
$env:PYTHONPATH='market-research/strategies/odte-spx-credit-spread/src/opportunities'
$env:OPENBLAS_NUM_THREADS='1'
python -B -m mechanism_study
python -B -m unittest discover -s market-research/strategies/odte-spx-credit-spread/tests
python -B market-research/strategies/odte-spx-credit-spread/studies/MR018-put-timing-payoff-diagnosis/verify_reproduction.py
```

Each run lands under `C:\Workspaces\sharedData\ODTE-SPX\market-research\MR018-put-timing-payoff-diagnosis\runs\`. It verifies the committed MR017 and MR016 stage receipts and MR015 membership, then checks original generated MR001 candidate-path fingerprints against MR002 admission. Option debit observations come from those archived model marks. The new atlas index is `atlas/index.html` in the verified run. Study results and atlas assets are external.
