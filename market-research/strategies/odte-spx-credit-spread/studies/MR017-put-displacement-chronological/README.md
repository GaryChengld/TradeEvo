# MR017 Put displacement chronological experiment

[Preregistered specification](specification.md) · [Entry-stage audit](entry-audit.md) · [Admission freeze](admission-freeze.json) · [Research report](report.md) · [Verdict and negative findings](verdict.md) · [External artifact schema](artifact-schema.md) · [Validation and reproduction](verification.md) · [Payoff receipt](payoff-receipt.json)

This study tests a single chronological Put admission condition on the previously opened archive. Baseline d10w10 and Control A designate the primary comparison. All books retain the frozen one-trade cap and archived Policy D outcomes.

## Reproduce

From the dedicated Track B worktree with existing research dependencies:

```powershell
$env:PYTHONPATH='market-research/strategies/odte-spx-credit-spread/src/opportunities'
$env:OPENBLAS_NUM_THREADS='1'
python -B -m chronological_entries
python -B -m chronological_payoff
python -B -m unittest discover -s market-research/strategies/odte-spx-credit-spread/tests
python -B market-research/strategies/odte-spx-credit-spread/studies/MR017-put-displacement-chronological/verify_reproduction.py
```

Each computation writes a unique run under `C:\Workspaces\sharedData\ODTE-SPX\market-research\MR017-put-displacement-chronological\runs\`. The payoff stage uses the committed admission receipt. Reproducing entry selection creates fresh output and does not change the frozen source. The verifier checks original and independent run hashes. Output manifests retain run-specific metadata separately from deterministic artifacts.
