# MR004 — Price action pattern discovery and opportunity robustness

The study uses frozen post-Opening Range fixed-policy candidates from MR001, MR002, MR002-S01, and MR003. It replays the pricing clock first, then tests descriptive full-population pattern comparisons and audits the earlier matches. The primary interval is 10:00 ET inclusive to noon exclusive, with 10:00–11:00 core and a separate noon-to-12:30 comparison.

[Results](report.md) · [Design and definitions](design.md) · [H04 clock review](pricing-clock.md)

## Reproduction

From the isolated Track B checkout, use the existing Python environment with NumPy and SciPy and the existing Java 17 and Jackson dependencies used by the parent pricing adapter. Set `OPENBLAS_NUM_THREADS` locally for the shell. All generated paths are under the same approved external research root.

```powershell
$src = 'market-research/strategies/odte-spx-credit-spread/src/opportunities'
$env:OPENBLAS_NUM_THREADS = '1'
python -B -m unittest discover -s market-research/strategies/odte-spx-credit-spread/tests -v
python -B "$src/run_mr004_clock.py" --workers 5
$clockId = Read-Host 'Enter the clock run ID'
python -B "$src/summarize_mr004_clock.py" $clockId
$reviewId = Read-Host 'Enter the H04 review ID'
python -B "$src/analyze_mr004_patterns.py" $clockId $reviewId
$analysisId = Read-Host 'Enter the pattern analysis ID'
python -B "$src/summarize_mr004_controls.py" $clockId $analysisId
```

The clock runner accepts repeatable `--day YYYY-MM-DD` options within the already opened date list. Verify the H04 summary before interpreting later stages. Each operation uses a new run or analysis ID and records source hashes in its manifest. Chart examples are selected deterministically.

## Reviewed artifacts

```text
C:\Workspaces\sharedData\ODTE-SPX\market-research\MR004-price-action-pattern-discovery\runs\20261204T193609Z-52471317d3
```

- `clock-manifest.json`, `pricing-clock/`, and `clock-zones.jsonl.gz` contain four separate fixed-policy clock scenarios, including the reproduced original, plus the rebuilt zones, label statuses, pricing marks audit, and common-horizon modeled marks.
- `clock-review/20261204T193947Z-8f0a618976/` contains the H04 label transitions, paired pricing changes, date coverage, and price-action comparisons by delay.
- `pattern-analysis/20261204T194430Z-43444f7dd8/` contains population return distributions, patterns, the complete and partial Opening Range comparisons, risk data, matching audits, and supportive and losing case charts.
- Entry feature and observed forward SPX payloads are separate gzip JSONL datasets keyed by `feature_id`. Candidate outcomes use `candidate_id`. The CSV tables retain baseline and paired denominators and the date-level uncertainty where specified.
- The pattern analysis contains a `control-analysis/20261204T195127Z-3869c3c7bf/` subdirectory with trend-aligned forward paths and full-population pricing-control comparisons.
