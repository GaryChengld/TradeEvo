# MR005 pre-registered market pattern signal experiments

MR005 evaluates completed-bar MR004 patterns in a chronological simulator over the same opened archive. Each spread, fixed exit policy, pricing book and daily cap has its own independent ledger. The simulator uses archived model entry credits and a separate timestamped exit tape. Fixed-policy pricing assumptions, cost, slippage, and 13:00 ET deadline come from MR002-S01 and the reviewed MR004 replay.

[Pre-registered specification](specification.md) · [Results](report.md)

Preregistration commit `8961a61f69b061cfa1ea7580cc11a974669eaa14`. The committed design and parameter file are both checked against that commit before execution.

## Reproduction

From the dedicated Track B checkout, use the existing Python environment with NumPy and SciPy and the approved generated MR004 and MR001 artifacts. Compatible entry paths are reused for all variants, including delayed entry. There is no fresh option pricing or raw data access.

```powershell
$opportunities = 'market-research/strategies/odte-spx-credit-spread/src/opportunities'
$env:OPENBLAS_NUM_THREADS = '1'
python -B -m unittest discover -s market-research/strategies/odte-spx-credit-spread/tests -v
python -B "$opportunities/run_mr005.py"
```

The runner also accepts repeatable `--day YYYY-MM-DD` for smoke tests on dates in the approved opened set. It writes to a unique output directory and fingerprints the preregistration, parent artifacts, code and generated outputs.

## Reviewed run

```text
C:\Workspaces\sharedData\ODTE-SPX\market-research\MR005-market-pattern-signal-experiments\runs\20261204T225937Z-4c5f8463c2
```

| Output | Content |
| --- | --- |
| `manifest.json` and `decisions.json` | Provenance, evidence gates and adjusted comparisons |
| `signal-identification.csv` and `signal-days.jsonl.gz` | Candidate and directional timestamp confusion matrices, coverage, block intervals, conditioning and chronology |
| `book-performance.csv` and `book-days.jsonl.gz` | Every independent variant's trades, zero-entry days, assessed P&L, unresolved bounds, daily equity and risk. Core rows are the same chronological books restricted to entries before 11:00. |
| `trade-ledger.jsonl.gz` and `attempt-ledger.jsonl.gz` | Exact entries, eventual outcomes, its own retrospective labels, blocked attempts, missing marks and delayed ordering |
| `raw-alerts.jsonl.gz` | Causal raw signals, re-armed episodes, scheduled execution clocks and persistence states |
| `delayed-common-origins.csv` and `common-origin-cells.jsonl.gz` | Raw and episode comparisons at common signal origins under the four pricing books |
| `continuation-direction.csv` and `continuation-alignment-cells.jsonl.gz` | Put continuation direction alignment, support and outcomes |
| `charts/` and `case-studies.json` | Representative assessed and failed signals, timing, precision and coverage, cumulative P&L, drawdown and pricing sensitivities |

All times in the datasets use seconds from New York midnight. Portfolio dollar amounts describe modeled spread outcomes. The sealed sample remains outside MR005.
