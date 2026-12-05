# MR013 Opening Range breakout and acceptance

MR013 is an independent, exploratory study of the completed 09:30–10:00 ET SPX Opening Range. It covers first and repeat breakouts, confirmed returns inside, outside acceptance, retests and repeated boundary interaction. The market stage was committed before reading the archived Policy D outcome files. C01 and C02 keep their MR012 definitions and verdicts.

- [Preregistered design and decision criteria](specification.md)
- [Frozen observed-market findings](market-findings.md) and [market artifact receipt](market-freeze.json)
- [Final findings, Policy D associations and limitations](report.md)
- [Option join receipt](option-receipt.json)

## Reproduction

Run from the isolated Track B worktree. The archived profiles and outcomes are admitted by pinned manifests and date scope. The Python environment uses the existing NumPy and SciPy dependencies. Setting the OpenBLAS thread count limits overhead from the resampling workload.

```powershell
$mr13 = 'market-research/strategies/odte-spx-credit-spread'
$env:OPENBLAS_NUM_THREADS = '1'
python -B "$mr13/src/opportunities/run_mr013_market.py"
python -B "$mr13/src/opportunities/run_mr013_options.py"
python -B -m unittest discover -s "$mr13/tests"
```

Each command writes a unique run under `C:\Workspaces\sharedData\ODTE-SPX\market-research\MR013-opening-range-breakout\runs`. The option runner always uses the original market run named in the committed receipt. It checks the preregistration, freeze commit, reference code and every market output hash before opening the option manifest. A market reproduction creates a new run and leaves the receipt and originals in place.

| Artifact | Contents |
| --- | --- |
| `opening-coverage.json`, `market-summary.json` | Full 148-date coverage, missing OR bars, deadline and horizon availability, event counts. |
| `market-features.jsonl.gz` | Exact available-at seconds since ET midnight and nominal completion clocks, OR geometry and distances, known session highs/lows, observed price action, VWAP proxy, MR009 context and causal events. `U` means ORH and `L` means ORL. |
| `market-paths.jsonl.gz` | Separately keyed future outcomes by date/decision second and horizon, including risk exceedance and boundary visits. `deadline` is variable-duration. |
| `event-episodes.jsonl.gz`, `episode-summary.json` | Episode clocks, retained/retested outside marks, observed inside or opposite termination and censoring. |
| `market-primary.json`, `market-comparisons.json`, `market-matches.jsonl.gz` | Frozen matches, support counts, event/reference distributions, core and full window, fixed and deadline horizons, session-block effects and Holm family. |
| `breakout-context.json`, `retest-subtypes.json` | Descriptive indicator groups and both retest subtypes separated by horizon and OR side. |
| `market-observations.jsonl.gz`, `case-selection.json` | Completed SPX candles and recorded context, plus deterministic market-only cases. |
| `policy-d-exact-cells.jsonl.gz`, `policy-d-by-state.json`, `policy-d-matched.json` | Exact joined candidate cells, all fixed spreads and both pricing scenarios, state-level and matched option summaries. |
| `case-details.json`, `cases/*.svg` | Fourteen observable-event and contradictory cases, 30-minute SPX paths and separately labeled archived Policy D annotations. |
| `manifest.json` | Input and output lineage, run identifiers, source versions and stage gates. |
