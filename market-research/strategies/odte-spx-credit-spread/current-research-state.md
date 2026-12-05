# Current research state

| Question | State |
| --- | --- |
| What is complete? | MR001 through MR010 and [MR011 trading day selection and entry timing diagnosis](studies/MR011-day-selection-entry-timing/README.md). |
| What did MR011 evaluate? | All 148 previously opened MR010 dates through 2026-11-24, 3,552 decision marks, 10,656 Call cells and the existing B/E04 books. |
| What did MR011 find? | The Baseline difference came from skipped B-only days. E04 entered later on 42 shared days and reduced observed adverse excursion without a shared-date P&L gain. Random count matching favored E04, exact clock matching lacked support, and no early characteristic advanced. [Results and limitations](studies/MR011-day-selection-entry-timing/report.md). |
| What is active? | No research run, data collection, pricing change, production integration or validation. |
| Which scope stays fixed? | Policy D `credit70-stop100-deadline1500`, the existing B/E04 definitions, one-trade primary and up-to-two secondary caps, morning entry scope, archived indicator clock assumption, and Baseline with Conservative stress. Preserve historical verdicts. |
| What assumptions carry forward? | Archived TradingView availability remains an accepted research assumption with unresolved historical receipt. Pricing is model-estimated. Observed risk and execution outcomes remain separate. |
| What is the next authorized task? | Await separate instructions. Questions about later episode development and time-of-day support remain exploratory. A causal early-day suitability experiment did not meet the MR011 evidence gate. |
| What restrictions apply? | Keep the holdout sealed and preserve prior runs, raw data, Track A, the production collector and pricing code. |

See the [research index](research-index.md) and [strategy instructions](AGENTS.md).
