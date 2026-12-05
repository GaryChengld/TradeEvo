# MR014 Opening Range market states and transitions

This follow-up separates the observable state and its age from the transition that produced it. It compares observed SPX risk before joining existing Policy D candidate outcomes. The 148 previously opened dates are reused from MR013. MR014 preserves C01/C02 and evaluates no new chronological book.

- [Preregistered definitions, support and verdict rules](specification.md)
- [Frozen market findings](market-findings.md) and [market-stage hashes](market-freeze.json)
- [Final report](report.md) and [option-stage hashes](option-receipt.json)

## Reproduction

Run from the dedicated Track B worktree with the existing Python, NumPy and SciPy setup.

```powershell
$mr14 = 'market-research/strategies/odte-spx-credit-spread'
$env:OPENBLAS_NUM_THREADS = '1'
python -B "$mr14/src/opportunities/run_mr014_market.py"
python -B "$mr14/src/opportunities/run_mr014_options.py"
python -B -m unittest discover -s "$mr14/tests"
```

Each command writes to a new run under `C:\Workspaces\sharedData\ODTE-SPX\market-research\MR014-opening-range-market-states\runs`. The option runner verifies the original market stage named in the committed receipt before opening any Policy D outcome file. A market reproduction leaves that receipt and the original outputs in place.

| Artifact | Contents |
| --- | --- |
| `coverage.json`, `market-summary.json` | The 148-date ledger, missing opening bars, state and transition counts, path coverage. |
| `state-features.jsonl.gz`, `episode-ends.jsonl.gz` | Causal available-at state history and separate realized episode endings. U means above ORH, L means below ORL. Times are ET seconds since midnight. |
| `state-forward.jsonl.gz`, `full-state-risk.json`, `transition-risk.json` | Observed future SPX paths, risk distributions, persistence and close-state outcomes for all six transitions. |
| `partial-state-*.json*` | Fixed 25-minute range features, forward paths and descriptive comparisons on the complete and incomplete date groups independently. |
| `primary.json`, `comparisons.json`, `matches.jsonl.gz` | Four preregistered tests, unchanged references, secondary analyses and the exact 30-minute match ledger. |
| `market-context.json`, `retest-risk.json` | Observed environment and inherited MR013 retest distributions by state age. |
| `case-selection.json`, `cases/*.svg` | Ten deterministic figures using completed SPX candlesticks, the Opening Range, VWAP, ADD, TICK, VIX and separately marked forward SPX paths. |
| `policy-d-by-state.json`, `policy-d-partial-sensitivity.json`, `policy-d-matched.json`, `policy-d-cells.jsonl.gz` | Existing Policy D candidate outcomes with exact joins, adjusted credit and pricing/assessment coverage. |
| `below-call-concentration.json`, `case-policy-d-outcomes.json` | Session-weight and concentration diagnostics plus a separate modeled outcome table for the frozen cases. |
| `manifest.json` | Input and output hashes, freeze provenance and run identifiers. |
