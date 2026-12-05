# MR015 Daily Opportunity Structure Discovery

This study describes where inherited Policy D favorable opportunities occur within each opened session, then compares their pre-entry paths with same-day unfavorable observations. Discovery is retrospective. The feature stage was frozen before the analysis accessed the modeled outcome archive. The primary estimates weight trading dates equally.

- [Preregistered design](specification.md)
- [Feature dictionary](feature-dictionary.md) and [feature freeze](feature-freeze.json)
- [Daily profile and artifact schema](schema.md)
- [Final report](report.md), [hypothesis register](hypotheses.md) and [negative findings](negative-findings.md)
- [Validation and reproduction](verification.md) and [discovery receipt](discovery-receipt.json)

The external daily atlas begins at `atlas/index.html` in the final discovery run. It lists all 148 dates, the opportunity count in each direction and complete/incomplete Opening Range status. Opportunity labels in the atlas refer to hindsight and the separate market panels show archived observations.

Run from the isolated Track B worktree with the existing Python, NumPy and SciPy dependencies.

```powershell
$mr15 = 'market-research/strategies/odte-spx-credit-spread'
$env:OPENBLAS_NUM_THREADS = '1'
python -B "$mr15/src/opportunities/run_mr015_features.py"
python -B "$mr15/src/opportunities/run_mr015.py"
python -B -m unittest discover -s "$mr15/tests"
```

Each command writes a new external run. The discovery runner uses the committed original feature run and refuses to read Policy D artifacts if the preregistration, feature freeze, source files or feature hashes differ. It verifies the dated Policy D archives and keeps original zones separate from the new window IDs. See the [reproduction report](verification.md) for the exact output locations.
