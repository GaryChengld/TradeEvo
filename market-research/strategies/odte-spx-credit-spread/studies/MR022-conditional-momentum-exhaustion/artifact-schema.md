# MR022 archive schemas

All bulk outputs use unique external run directories. Market records use day, available-at Eastern second, side and an explicit scheduled-morning flag. Nominal completed-bar slots differ from availability by the recorded offset. Null denotes unknown or unassessed, with separate support states where relevant. Amounts are SPX points, basis points or modeled dollars as named. Entry-known features and future risk remain physically separate in the market stage.

| Stage | File | Grain |
| --- | --- | --- |
| A | causal-momentum.jsonl.gz | Directional causal snapshot. Running extrema, strict event, elapsed/frequencies, expansion, velocity, inherited RSI and SPY participation, exact episode and construction identity. Earlier available snapshots support onset research. |
| A | risk.jsonl.gz | Original directional MR020 future path by horizon, supported timestamps and retrospective taxonomy. |
| A | matches.jsonl.gz | Each frozen exposure/reference identity, hypothesis, layer, date, cost and covariate differences. |
| A | source-support.json | Exact calendars, L0–L4 and opening-support census. |
| A | market-findings.json | Registered estimates, primary gates, exploratory family, sensitivity, balance, risk duration and chronological strata. |
| A | mechanism-bins.json | Directional descriptive levels of elapsed time, frequency, extreme expansion, velocity and combined state. |
| A | episode-transitions.jsonl.gz and transition-risk.json | Consecutive observed supported state pairs within archived episodes, age, change and future-risk distributions. |
| A | episodes.jsonl.gz | Exact MR021 episode identity tape with original left-censoring. |
| B/C | pcv2-correspondence.jsonl.gz | Exact original lifecycle identities, scenario outcomes, archived opportunity label and buffer. |
| B/C | onsets.jsonl.gz | Archived favorable onset, censor status, preceding trajectories and compatible retrospective references. |
| B/C | admissions.jsonl.gz and later.jsonl.gz | Original MR021 candidate and first later favorable identity, support, feature and outcome diagnostics. |
| B/C | stop-behavior.jsonl.gz | Original authenticated modeled stop event and archived SPX/option path observations. |
| B/C | results.json and cases.json | Scenario-stratified correspondence, coverage, onset, diagnostic cohorts, and 20 deterministic case categories. |
| B/C | atlas/index.html and daily HTML pages | Separate entry-known observations, future risk, modeled exits, and hindsight labels. |

A favorable PCV2 window is a retained archive identity. Conditional favorable precision and recall describe overlap with market marks and never represent actual chronological strategy capture. Date bootstrap intervals are descriptive for secondary analyses. The primary classification comes only from the frozen market artifact.
