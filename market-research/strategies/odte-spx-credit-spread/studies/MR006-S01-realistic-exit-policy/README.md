# MR006-S01 realistic exit policy evaluation

This study evaluates the user-defined 70% target, strict loss threshold and 15:00 ET deadline against controlled exit-policy changes and the original legacy policy. Morning entry logic, eligibility, strike grids, VIX clocks, pricing scenarios and opened data are inherited. The study evaluates independent per-configuration books and keeps a separate fixed-entry counterfactual.

[Preregistered specification](specification.md) · [Research report](report.md)

The specification was committed before execution in `ee1658be4937a0b27f1b09f2f7bab586a905056e`.

## Reproduction

Use the dedicated Track B checkout with Python, NumPy, SciPy and the existing Java 17 and Jackson pricing adapter setup. The unchanged production code is compiled under the external run directory. No raw or sealed data is a run input.

```powershell
$src = 'market-research/strategies/odte-spx-credit-spread/src/opportunities'
$env:OPENBLAS_NUM_THREADS = '1'
python -B -m unittest discover -s market-research/strategies/odte-spx-credit-spread/tests -v
python -B "$src/run_mr006_s01.py" --workers 5
$replayId = Read-Host 'Enter the completed exit-policy replay run ID'
python -B "$src/summarize_mr006_s01.py" $replayId
```

The replay accepts repeatable `--day YYYY-MM-DD` switches within the authorized generated archive. Each replay and analysis writes a unique external directory. Manifests identify source, preregistration, pricing code and generated files by SHA-256.

## Reviewed artifacts

```text
C:\Workspaces\sharedData\ODTE-SPX\market-research\MR006-S01-realistic-exit-policy\runs\20261205T011816Z-99d81cf6b6
```

| Location | Contents |
| --- | --- |
| `replay-manifest.json`, `replay-days/` | Full per-day generated candidate-policy outcomes, opportunity windows and zones, books and matched original-entry records. Opening observations are available via the fingerprinted parent profiles. |
| `analysis/20261205T012230Z-737b231465/opportunity-*.csv`, `candidate-payoffs.csv`, `strict-stop-audit.csv` | Full and core scope, label transitions, two-opportunity days, exit and SPX breach distributions, and the comparator. |
| `signal-identification.csv` | Cell and deduplicated directional-timestamp signal coverage, conditioning and uncertainty by policy and clock. |
| `chronological-books.csv`, `chronological-contrasts.csv`, `afternoon-risk.csv` | Independent variant books, payoff, equity, time-only comparisons, hold and exposure. Core rows restrict those books to entries before 11:00. |
| `fixed-entry.csv`, `fixed-entry-contrasts.csv` | Counterfactual results on identical original A entries and jointly assessed differences. These records may contain overlapping hypothetical positions. |
| `charts/`, `manifest.json` | Five visual summaries and output fingerprints. |

All dollars are modeled per spread. Times in source ledgers are seconds from New York midnight. Gamma is the centered difference of modeled signed spread value in dollars per squared SPX point.
