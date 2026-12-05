# Current research state

| Question | State |
| --- | --- |
| What is complete? | MR001 through MR009 and [MR010 market context signal experiments](studies/MR010-market-context-signals/README.md). |
| What did MR010 evaluate? | 148 already opened generated dates through 2026-11-24, 3,552 scheduled timestamps, 10,656 Call cells and 96 independent original-clock Policy D books. Archived time-only and consolidation references reproduced. |
| What did MR010 find? | Higher raw ADD divergence precision did not improve chronological returns versus agreement. VIX contraction reduced observed 30-minute Call-side adverse SPX excursion and lost under modeled trading. Adding ADD divergence to Call Consolidation improved selected trade metrics and sharply reduced coverage. No experiment earned independent-validation status. [Results and verdicts](studies/MR010-market-context-signals/report.md). |
| What is active? | No active research, data capture, pricing change, integration or validation. |
| Which parameters govern subsequent authorized work? | Policy D `credit70-stop100-deadline1500`, one trade per day primary and up to two secondary. Preserve 09:30 to 10:00 ET Opening Range, 10:00 to noon entry window, 10:00 to 11:00 core, Baseline primary and Conservative joint stress secondary. Preserve earlier pricing clocks and historical experiment verdicts. |
| Which assumptions and limitations carry forward? | Recorded TradingView availability is an accepted exploratory assumption. Actual receipt, revisions, build lineage and Gamma provenance are unresolved. Approximate option valuation is accepted for research. Executable profitability and independent validity are untested. |
| What is the next authorized task? | Await separate instructions. E04's calendar selection versus timing is a possible future exploratory question. No MR011, collector work, pricer calibration or prospective validation is authorized here. |
| What restrictions apply? | Holdout remains sealed. Preserve raw data, Track A, the production collector and pricing code, and all prior runs. |

See the [research index](research-index.md) and [strategy instructions](AGENTS.md).
