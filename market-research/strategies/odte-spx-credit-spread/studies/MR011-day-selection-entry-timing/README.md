# MR011 — Trading day selection and entry timing diagnosis

MR011 decomposes the archived MR010 difference between Call Consolidation (Control B) and the same signal with ADD divergence (E04). It uses recorded admissions, outcomes and market paths from the same 148 opened sessions, with no pricing calculations or new trading books. [Frozen specification](specification.md) · [Results and limitations](report.md)

## Reproduction

From the isolated Track B worktree with the existing Python, NumPy and SciPy environment:

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
$trackB = 'market-research/strategies/odte-spx-credit-spread'
python -B -m unittest discover -s "$trackB/tests" -p test_mr011.py -v
python -B "$trackB/src/opportunities/run_mr011.py"
```

The command checks the committed specification, MR010 parent manifests, generated session scope and input fingerprints. It writes a fresh run under `C:\Workspaces\sharedData\ODTE-SPX\market-research\MR011-day-selection-entry-timing\runs`. The market stages use the approved archived-label availability convention. Stage A at exactly 10:00 excludes a 10:00 nominal mark that is recorded available at 10:00:10. Python and NumPy suffice for sampling and summaries. No Java, option quotes, or external market-data request is needed.

## Artifacts

| Diagnostic | Files |
| --- | --- |
| Exact partition and inference | `date-decomposition.csv`, `decomposition-groups.csv`, `decomposition-effects.csv` |
| Within-date timing and repricing-free payoff | `shared-date-timing.jsonl.gz`, `timing-effects.csv`, `trade-performance.csv` |
| Observable stages and episode labels | `staged-features.jsonl.gz`, `episodes.jsonl.gz`, `formation-by-date.csv`, `episode-cell-evolution.jsonl.gz`, `episode-quality.csv`, `date-characteristics.csv`, `early-feature-tests.csv` |
| Frequency references and profit concentration | `frequency-summary.json`, `frequency-draws.csv.gz`, `profit-concentration.csv`, `profit-stresses.csv`, `daily-equity.csv`, `cumulative-equity.svg` |
| Raw opportunity quality, realized entries and observed risk | `raw-opportunity-quality.csv`, `actual-opportunity-capture.csv`, `signal-reduction.csv`, `raw-market-risk.csv`, `actual-market-risk.csv`, `matched-market-risk.csv`, `afternoon-exposure.csv` |
| Cases and study receipts | `cases.json`, `cases/*.svg`, `diagnostic-verdict.json`, `manifest.json` |

Timestamp fields are Eastern Time seconds after midnight. Modeled P&L is USD per one spread. Each book is independent. Signal, cell, selected position and date denominators are separate. A missing path or exit remains separately identified. Frequency draw CSV uses `inf` for a positive-profit draw without any loss and `nan` for an undefined payoff ratio. The summary explicitly records support for each prescribed sampling stratum.
