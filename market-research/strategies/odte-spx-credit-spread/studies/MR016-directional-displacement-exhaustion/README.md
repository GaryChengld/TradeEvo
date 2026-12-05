# MR016 directional displacement and trend exhaustion dynamics

[Preregistration](specification.md) · [Feature dictionary](feature-dictionary.md) · [Feature receipt](feature-freeze.json) · [Market-only findings](market-findings.md) · [Market receipt](market-freeze.json) · [Final report](report.md) · [Hypothesis and negative findings register](hypotheses.md) · [Verification](verification.md) · [Artifact schema](artifact-schema.md)

MR016 uses the opened April 1–November 24, 2026 archive. The primary market-risk unit is the equal-weighted supported session. Option comparisons reuse Policy D and the three fixed spread configurations. The option join is retrospective. No prices were recalculated and no chronological strategy book was generated.

## Reproduce

From the dedicated Track B worktree, using the existing Python research dependencies:

```powershell
$env:PYTHONPATH='market-research/strategies/odte-spx-credit-spread/src/opportunities'
$env:OPENBLAS_NUM_THREADS='1'
python -B -m displacement_source
python -B -m displacement_market
python -B -m displacement_options
python -B -m unittest discover -s market-research/strategies/odte-spx-credit-spread/tests
```

Each stage writes a unique run at `C:\Workspaces\sharedData\ODTE-SPX\market-research\MR016-directional-displacement-exhaustion\runs\`. A completed stage uses the already committed upstream receipts to verify the exact source and input fingerprints. Reproduction runs do not alter the receipts or prior outputs. The two independent computations of each stage compare hashes over deterministic outputs, excluding run-specific manifest metadata. The atlas index is inside the option run at `atlas/index.html`.
