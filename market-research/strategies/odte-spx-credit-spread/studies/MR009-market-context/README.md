# MR009 — Market Context Research

MR009 examines whether archived TradingView market internals add descriptive information beyond completed SPX price action. It is exploratory work for manual SPX 0DTE decision support using the 148 already-opened sessions. Observed SPX paths and archived Policy D modeled outcomes are separate. Policy D uses a 70% credit target, a loss stop strictly beyond 100% of credit, no maximum hold and mandatory liquidation by 15:00 ET.

- [Frozen specification](specification.md), committed at `8302701f94ac3e27202decd6e47efd9dfff8c26c`.
- [Findings, coverage and limitations](report.md).

## Reproduce

From the isolated Track B worktree, use Python with NumPy and SciPy. The runner checks its frozen specification, the exact authorized parent manifests, each generated day's fingerprint and the candidate join. It writes a fresh external run. It reads the pinned generated runs through 2026-11-24. Change neither the earlier archives nor their manifests.

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
$trackB = 'market-research/strategies/odte-spx-credit-spread'
python -B -m unittest discover -s "$trackB/tests" -p test_mr009.py -v
python -B "$trackB/src/opportunities/run_mr009.py"
```

Output root `C:\Workspaces\sharedData\ODTE-SPX\market-research\MR009-market-context\runs`. The manifest identifies both parent and output fingerprints, the fixed code, registered specification, policy, archived calculator and numerical library versions.

## Output guide

| Artifact | Use |
| --- | --- |
| `entry-features.jsonl.gz` | One record per scheduled decision. ET seconds after midnight, completed SPX/VWAP and OR features, exact-label indicator measurements, marker-eligible Gamma metadata and separate directional context flags. `spx_relation_15m` is the product of signs, with +1 agreement, −1 divergence, zero neutral and null unknown. |
| `observed-spx-paths.jsonl.gz` | Separate realized SPX path metrics at five fixed horizons, including reported level touches and crossings. Directional excursions are nonnegative basis-point magnitudes. |
| `policy-d-cells.jsonl.gz` | Separate original-clock archived option labels for each direction and spread. Preserve Baseline/Conservative assessability, adverse excursion, P&L and reason, plus joint robust labels. |
| `market-comparisons.csv`, `option-comparisons.csv`, `headline-family.csv` | Exposed and reference denominators, descriptive distributions, raw mean differences, time-only and price-conditioned estimates where prescribed, block intervals and periods. Headline table carries the Holm adjustment. Rates are proportions and modeled P&L and option MAE are US dollars per spread. |
| `spread-comparisons.csv`, `feature-and-population-coverage.csv` | Shared-assessment per-spread sensitivity and feature distributions with cell and deduplicated directional timestamp coverage. A timestamp may have different outcomes across spreads and appear in more than one population. |
| `gamma-level-paths.csv` | Post-entry OHLC ranges including a reported level, strict crossing and closing side against near or far recorded marker context. A gap across a level can register a crossing without an observed candle spanning that level. |
| `archived-books.csv`, `archived-positions-with-context.jsonl.gz` | Existing frozen Policy D books, entered positions and descriptive context joins, with one-trade and two-trade caps and actual first/second position ranks. Book-day distributions include zero-admission days and omit unresolved days. |
| `summary.json`, `manifest.json` | Dataset coverage and reproducibility metadata. |

The archived TradingView label convention is the accepted primary clock assumption. Provider publication, per-symbol receipt and historical collector version are unresolved. See the [historical indicator audit](../MR008-context-data-readiness/indicator-audit.md) for known source limitations and the [MR009 report](report.md) for how those limitations affect interpretation.
