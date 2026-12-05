# MR007 — Underlying market behavior and directional risk

MR007 compares observed SPX price paths after repeated boundary tests and consolidation breaks. The primary horizon is 30 minutes. The market-only stage includes all sufficiently observed SPX paths. The separate option join describes how the same market information relates to A, D and legacy labels and to the unchanged chronological books.

[Preregistered specification](specification.md) · [Frozen market findings](market-findings.md) · [Market freeze receipt](market-freeze.json) · [Final report](report.md)

## Reproduction

Use the dedicated Track B branch with Python, NumPy and SciPy. Both stages read only fingerprinted generated research artifacts. The option stage authenticates the committed market freeze and refuses changed files. The market command reproduces the day records and tables in a fresh run. The option command consumes the committed original market run to keep the two stages pinned.

```powershell
$src = 'market-research/strategies/odte-spx-credit-spread/src/opportunities'
$env:OPENBLAS_NUM_THREADS = '1'
python -B "$src/run_mr007_market.py"
python -B "$src/run_mr007_options.py"
python -B -m unittest discover -s market-research/strategies/odte-spx-credit-spread/tests -v
```

The market runner accepts repeatable `--day YYYY-MM-DD` flags. All timestamps are New York time, expressed in seconds after midnight in row data. Basis points use observed spot as the path reference. Option payouts are modeled dollars per spread. The market risk horizon and a ledger position's holding time are distinct.

## External outputs

Root `C:\Workspaces\sharedData\ODTE-SPX\market-research\MR007-underlying-market-behavior\runs`.

| Run | Artifacts |
| --- | --- |
| `20261205T014442Z-eddee71c78` | `market-days.jsonl.gz` causal snapshots and path records, `market-comparisons.csv` matched effects, `market-coverage.csv`, `market-risk.csv`, `market-summary.json`, and `manifest.json`. |
| `20261205T014844Z-3e4409a56b` | `joined-cells.jsonl.gz`, `label-turnover.csv`, `market-contrasts-by-label.csv`, `option-association.csv`, `chronological-ledger.jsonl.gz`, `chronological-books.csv`, `afternoon-survivors.csv`, and `manifest.json`. |

The freeze was committed before MR007 opened the option artifact. The option stage uses archived MR006-S01 results without repricing. See each manifest for source and output fingerprints.
