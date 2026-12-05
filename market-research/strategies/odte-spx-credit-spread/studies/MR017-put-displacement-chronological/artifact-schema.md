# MR017 external artifact schemas

Eastern decision and nominal clocks are integer seconds after midnight. Spreads and prices remain separate books. Candidate IDs use the original Policy D archive identity. Dollar values are modeled net amounts per fixed spread.

| Stage and artifact | Unit and fields |
| --- | --- |
| Entry `market-signals.jsonl.gz` | Per scheduled decision. Exact and nominal timestamp, spot, knownness, signed 30-minute displacement, threshold flag, episode origin, left censor, clock and range stratum. |
| Entry `entry-quotes.jsonl.gz` | 21,312 authenticated Policy D entry records. Original-clock VIX, exact date/time/side/spread/spot/strikes/width and both adjusted entry credits. |
| Entry `book-admissions.jsonl.gz` | Every date/book/spread/scenario. Versioned causal record with template, quote attempts, cap/rejection, first-history and first-eligible timestamps, one admission or known no-admission. |
| Entry `daily-entry-counts.json` and `feature-clock-support.json` | First eligible clock census and counts, missing history, origins and causal template evidence. |
| Payoff `daily-books.jsonl.gz` | A joinable schedule-wide record with actual archived assessment and resolved event, or separately retained unresolved diagnostic, fixed and variable SPX forward risk, opportunity capture and bounds. Null payoff represents unresolved admission; zero indicates a known no-trade day. Candidate original labels attach only in this stage. |
| Payoff `paired-days.jsonl.gz` | Daily E01 minus control contributions, mutually exclusive date/timing categories, known paired values, unsupported cases, and payoff bounds. A shared unresolved outcome has exactly zero paired difference by identity, with separate unresolved support status. |
| Payoff `missed-windows.jsonl.gz` | Each uncaptured favorable fixed-spread window, exclusive primary classification, overlapping flags and descriptive early 15-minute displacement. |
| Payoff `books.json`, `paired-comparisons.json`, `stability.json` | Absolute and paired results, denominator-qualified equity and drawdown, exit counts, frequency and common-date diagnostics, periods, month and date deletions. |
| Payoff `market-risk.json`, `tail-cases.json` | Observed price-path coverage, directional excursion/range/returns, tails, strict exceedances, actual strike distance and largest adverse paths/losses. The archived realized position breach is separate. |
| Payoff `opportunity-capture.json`, `missed-opportunities.json`, `entry-clock.json` | Precision and recall with exact denominators, time placement, cap/criteria loss, core and fixed clock segments. |
| Payoff `context.json`, `concentration.json`, `sensitivity.json`, `verdict.json` | Fixed descriptive context, gross winning-day concentration, same-entry cost comparisons, risk and admission contrasts, practical and statistical gates. |
| Payoff `cases.json` and `atlas/index.html` | Frozen deterministic case labels and daily charts for all scheduled dates. |
| Both `manifest.json` files | Reference, input fingerprints, admitted dates, frozen software/source code, receipt provenance and every output SHA-256. |

Market risk at a fixed horizon uses all intervening observed bars, even when a modeled position has already exited. Strike penetration uses strict inequality. The pre-15:00 horizon has a separately stored actual duration. Conservative is a joint adverse-pricing and cost stress. A roughly 20% engineering tolerance does not establish historical quote error or attainable prices.
