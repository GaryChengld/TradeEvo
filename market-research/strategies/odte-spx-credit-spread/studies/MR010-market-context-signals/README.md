# MR010 — Market Context Signal Experiments

MR010 tests whether MR009's descriptive ADD and VIX associations translate into chronological modeled Call Credit Spread outcomes. The [MR009 reconciliation](mr009-reconciliation.md) documents which parent questions were tested and the chronology of its freeze. The [MR010 specification](specification.md) was frozen in `6973940033ce253c4859df7c0ecab7a475164692`. The [market-only receipt](market-freeze.json) was committed at `140408736be81a610d090d05261662dd623f717e` before opening options. See the [final report](report.md) for the verdicts, estimates and limits.

## Reproduce

From the isolated Track B worktree, with existing Python/NumPy/SciPy, Java and Jackson dependencies, run:

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
$trackB = 'market-research/strategies/odte-spx-credit-spread'
python -B -m unittest discover -s "$trackB/tests" -p test_mr010.py -v
python -B "$trackB/src/opportunities/run_mr010_market.py"
python -B "$trackB/src/opportunities/run_mr010.py"
```

The market command recreates the authenticated market outputs in a new run. The chronological command consumes the original pinned market freeze. It checks all parent and source fingerprints, then uses stored Policy D entry credits and outcomes. It invokes the unchanged production pricer only to recover missing afternoon risk marks for compatible selected positions. It does not use recovered data for entry or exit. Java classes are compiled in the external run directory.

## Artifact guide

Root `C:\Workspaces\sharedData\ODTE-SPX\market-research\MR010-market-context-signals\runs`.

| Artifact | Meaning |
| --- | --- |
| `market-days.jsonl.gz`, `market-risk.csv` | Market-only raw signal states, entry snapshots, exact observed SPX paths and matched risks. Durations for the variable cutoff are separately tabulated. |
| `cells.jsonl.gz`, `opportunity-identification.csv`, `same-context-opportunities.csv` | Full eligible Call universe, precision and recall by fixed spread or directional timestamp, and matched descriptive contrasts. |
| `trades.jsonl.gz`, `daily-books.jsonl.gz`, `attempts-and-robust-audit.jsonl.gz`, `opportunity-capture.csv` | Actual chronological admissions, daily zero/unresolved records and exhaustive fixed-spread robust opportunity disposition. |
| `performance.csv`, `paired-performance.csv`, `verdicts.json` | Independent book, window and position summaries, paired effects and frozen promotion gates. |
| `strike-penetration.csv`, `afternoon-exposure.csv`, `first-second-trades.csv`, `pricing-sensitivity.csv`, `entry-environments.csv` | Observed strike crossings and selected afternoon exposures, actual second-position outcomes, pricing/admission differences and descriptive market regimes. |
| `control-reconciliation.csv`, `manifest.json` | Exact archived A/B book-day reproduction, MR007 ledger checks and reproducibility metadata. |
| `cases.json`, `cases/*.svg` | Objective case selection with observations and separate modeled exit and retrospective label annotations. |

Times in machine-readable records are Eastern Time seconds after midnight. Segment codes `36000`, `36900`, `37800`, `38700`, `39600` and `41400` correspond to 10:00, 10:15, 10:30, 10:45, 11:00 and 11:30. P&L is estimated USD per one spread. Rows with different spreads, caps, or scenarios are separate books.
