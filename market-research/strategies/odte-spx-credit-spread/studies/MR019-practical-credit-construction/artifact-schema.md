# MR019 external artifacts and accounting

All times are Eastern seconds after midnight. Nominal times refer to the five-minute data slots. Entry times are the recorded availability clock. Positions carry an MR019/PCV1 or MR019/R3 namespace, deterministic identity hash and versioned configuration. Pricing appends a scenario suffix to the same frozen geometry identity. Every scenario uses its own adjusted credit, target, reference stop, fees and unchanged mark-driven lifecycle.

| Stage and artifact | Grain |
| --- | --- |
| Selection `construction.jsonl.gz` | All 14,208 scheduled attempts. Status, entry spot, VIX, search audit, diagnostic near miss, and optional frozen position. |
| Selection `strike-enumerations.jsonl.gz` | One evaluated grid per pricing-supported attempt, with 101 permitted grid locations at ordinary SPX levels and a separate inner-distance diagnosis. |
| Selection `r3-construction.jsonl.gz` | Unique original MR017 dates and timestamps for the 30-point minimum width-10 comparison without the practical credit band. |
| Selection `feasibility.json` | Counts and entry distributions by side and width, clock, core and VIX band. |
| Revaluation `revalued-positions.jsonl.gz` | Frozen position, modeled Baseline and Conservative outcomes, and observed fixed-horizon risk. Unresolved net and gross assessment fields are null, with the observed diagnostic exit separately available when supported. |
| Revaluation `model-valuation-paths.jsonl.gz` | Original-clock available time, nominal time, bounded debit at completed close and modeled low/high debit proxies. The proxies use the previous supported VIX and the same inherited chronology. There is no invented option tick. |
| `practical-opportunity-cells.jsonl.gz`, `practical-windows.jsonl.gz`, `practical-robust-zones.jsonl.gz` | All schedule cells and independent width-specific partitions, contextual inputs, outcome labels and window/zone identities. |
| `fixed-replay.jsonl.gz`, `fixed-exact-pairs.jsonl.gz` | One per original book/date/constructed configuration/pricing scenario and diagnostic exact-entry comparisons. The mark-to-market observation universe remains separate. |
| `population-report.json`, `market-and-clock-strata.json`, `fixed-replay-report.json` | Counts, candidate-weighted and equal-date comparisons, matched block intervals, market risk, stop accounting, pricing and opportunity turnover. |
| `foundation.json`, `parity.json`, `cases.json` | Frozen practical foundation gates, existing path validation sample and deterministic case IDs. |
| `atlas/index.html` | All sessions with separate width views, archived reference windows and original E01/A/B fixed entry comparisons. |

Explicit fees are charged once after gross adjusted payoff. Slippage is embedded in adjusted entry and exit. Stop overshoot is the amount by which observed gross loss exceeds the scenario's adjusted credit. Maximum contractual risk is width minus adjusted credit, in dollars. Price-only holding and fixed horizons require contiguous completed SPX observations and retain support separately. Option quotes, chain listings and historical receipt timestamps remain unverified.
