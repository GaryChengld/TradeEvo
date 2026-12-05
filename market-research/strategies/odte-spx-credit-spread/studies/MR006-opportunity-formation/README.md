# MR006 opportunity formation and signal failure diagnosis

MR006 reconciles the MR005 outcomes, audit reasons, and model price paths with ordered completed SPX observations from the same 148 opened sessions. The research keeps MR005's verdicts, the frozen pricing parameters and the holdout boundary. The reference is `576a997b6490f70363c86e8593c7abc2e7709145`.

[Diagnostic design](design.md) · [Results](report.md)

## Reproduction

Run from the dedicated Track B checkout with the existing Python NumPy and SciPy environment and Java 17 pricing adapter and dependencies. All inputs are existing generated artifacts. The first command fingerprints unchanged production pricing and verifies both endpoint scenarios against MR005. Both stages write unique directories.

```powershell
$src = 'market-research/strategies/odte-spx-credit-spread/src/opportunities'
$env:OPENBLAS_NUM_THREADS = '1'
python -B -m unittest discover -s market-research/strategies/odte-spx-credit-spread/tests -v
python -B "$src/run_mr006_friction.py" --workers 5
$frictionId = Read-Host 'Enter the completed MR006 friction run ID'
python -B "$src/run_mr006.py" $frictionId
```

The pricing runner accepts repeatable `--day YYYY-MM-DD` options within the approved scope. The diagnosis inherits the dates from the verified pricing manifest.

## Reviewed run

```text
C:\Workspaces\sharedData\ODTE-SPX\market-research\MR006-opportunity-formation-diagnosis\runs\20261205T005425Z-3fa050534f
```

- `friction-days/` holds the six component chronological trade and session books, fixed-mark pairs, and original clock chart marks. The revision, price fingerprints and all per-day hashes are in `friction-manifest.json`.
- `diagnosis/20261205T005627Z-2240fd619a/` contains full and conditioned formation, observed return and excursion tables, exclusive capture reasons, disaggregated trade exits, setup confirmation comparisons and component effects.
- The diagnosis directory includes audit, candidate-policy, ordered candle context, observed horizon, original trade and confirmation ledgers in JSONL gzip. Join a market observation using `day` and `entry` and a trade using the exact `candidate_id` and book parameters.
- `charts/` shows observed candles and VWAP, completed Opening Range levels, then-available confirmed swings, model marks and separate hindsight annotations. `cases.json` records all selected case types, including any absent classes.

All clocks are seconds from New York midnight. Monetary outcomes are synthetic model estimates. Same-mark counterfactual and chronological path effects have separate rows and denominators.
