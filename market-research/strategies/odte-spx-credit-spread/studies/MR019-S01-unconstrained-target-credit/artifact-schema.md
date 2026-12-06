# PCV2 artifacts

| Artifact | Grain and provenance |
| --- | --- |
| `construction.jsonl.gz` | All 7,104 scheduled cells, exact market clock, original and selected position identities, bounds and selection status. G01–G06 map to the specification. |
| `expanded-strike-grid.jsonl.gz` | Entire independently reconstructed causal grid on pricing-supported marks, from nearest strictly OTM short through the unchanged PCV1 outer boundary. Quotes bind to the authenticated MR019 width-10 causal input. |
| `feasibility.json` | Scheduled and pricing-supported denominators, construction transitions, selected credit and strike distributions. |
| `positions.jsonl.gz` | Exact PCV2 geometry, each scenario's original or recalculated lifecycle, fixed markets and holding diagnostics. G01 identifies its original archived raw path and payoff by ID. |
| `new-valuation-paths.jsonl.gz` | Raw path only for newly selected geometry, with available-at and nominal marks and inherited bounded debit proxies. |
| `opportunity-cells.jsonl.gz`, `opportunity-windows.jsonl.gz`, `robust-zones.jsonl.gz`, `opportunity-transitions.jsonl.gz` | Coverage, causal context, hindsight labels, contiguous windows, and exact PCV1 transition. |
| `same-mark-pairs.jsonl.gz`, `comparison.json` | Both scenarios, unchanged and changed strikes, common support, target deviation and severity accounting. An absent candidate reference has null payoff. |
| `fixed-replay.jsonl.gz`, `fixed-replay-pairs.jsonl.gz`, `fixed-replay-summary.json` | Original 148-date E01/A/B schedules, original times and exact geometry, daily bounds, PCV1 and historical reference comparisons, contributions and leave-out results. |
| `market-and-outcomes.json`, `descriptor-associations.json` | Equal-date and pooled market and modeled outcome summaries by frozen strata, including relative and expected-move buffers and both pricing scenarios. |
| `foundation.json`, `recalculation-parity.json`, `representative-cases.json`, `atlas/index.html` | Registered gates, deterministic unchanged-path checks, case support and 148-date index. |

The original nominal and available-at clocks are seconds Eastern Time. The current distance ratio uses only causal completed bars. Fixed market horizons may extend beyond the candidate's modeled exit. Underlying OHLC cannot establish intrabar ordering. Planned stops use actual adjusted scenario credit. Actual stop overshoot and net payoff use inherited mark and explicit fee accounting. Missing observations and unresolved payoffs remain distinct.
