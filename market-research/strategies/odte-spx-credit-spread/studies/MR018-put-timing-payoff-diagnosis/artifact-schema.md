# MR018 external diagnostic artifacts

Trade, episode and opportunity IDs preserve parent archive identities. Distinct spread/pricing books never form a combined portfolio. Trading sessions are the uncertainty unit. Exact Eastern seconds and nominal completed-bar times remain separate.

| Artifact | Unit and interpretation |
| --- | --- |
| `trade-accounting-paths.jsonl.gz` | One versioned book-day record per original MR017 book-day. Frozen entry identity, original resolved exit, bridge components, unsupported markers, fixed/actual holding/post-stop SPX outcomes, first and peak movement, realized path taxonomy and original stop trigger context. |
| `accounting.json` and `reference-expectancy-asymmetry.json` | Separate book, date, period and month accounting, exact payoff reconciliation, stop and target deviation, fee/slippage attribution, win/loss and break-even arithmetic. |
| `market-paths.json` | Complete-case distribution support, fixed and variable horizons, strict adverse distances, cumulative stop clock, realized holding bands, path taxonomy, survivor and post-stop recovery/continuation. |
| `exact-entry-pairs.jsonl.gz` and `exact-entry-pair-summary.json` | Frozen spread/pricing pairs, geometry, change in resolved P&L, normalization, paired missingness and bounds, stop/target/deadline and win/loss transitions, date-block intervals and removal diagnostics. |
| `displacement-episodes.jsonl.gz` and `displacement-episode-summary.json` | Exact frozen episodes, mark ages, left-censored origins, assessed and unknown labels, and pooled/equal-date/equal-episode coverage. |
| `misplaced.jsonl.gz`, `opportunity-formation.json`, `selection-populations.jsonl.gz`, `compatible-context-pairs.jsonl.gz` | Earliest later window start with original candidate linkage. Actual and future context remain separate. The payoff contrast is hindsight timing opportunity cost. Fixed and shared path durations remain distinct. |
| `missed-opportunity-detail.jsonl.gz` and `missed-opportunity-summary.json` | Unchanged MR017 reasons and overlap flags for original window IDs, cap and position overlap, exact episodes and quotes, and descriptive 15-minute context for unavailable early history. |
| `shared-date-timing.jsonl.gz`, `shared-date-summary.json`, `skipped-date-detail.jsonl.gz` | Date and clock differences for A/B, original known contributions, compatible-control support and A-only skipped opportunity cost. |
| `market-context-strata.json` | All fixed observable descriptive strata and unknown levels, including complete/incomplete Opening Range. |
| `mechanism-evidence.json`, `case-selection.json` and `atlas/index.html` | Machine-readable materiality evidence, preregistered cases and the daily 10-panel diagnosis atlas. |
| `manifest.json` | Study provenance, approved dates and source/code/output fingerprints and cardinalities. |

Actual modeled lifecycle, observed subsequent SPX, hindsight windows and arithmetic sensitivities answer different questions. Missing optional market context and absent modeled outcomes remain null.
