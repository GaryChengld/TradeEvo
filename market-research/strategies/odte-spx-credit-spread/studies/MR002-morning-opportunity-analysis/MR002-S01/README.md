# MR002-S01 — Post-Opening Range opportunity analysis

The user-defined constraint reserves 09:30–10:00 ET for observing the Opening Range. MR002-S01 measures whether robust opportunities remain with actual available-at entries from 10:00 inclusive to noon exclusive. The extended case admits entries through 12:30 exclusive. Both preserve the 13:00 ET exit deadline and the same two fixed exit policies, spread configurations, pricing scenarios, and quality gates used by MR002 Scenario B.

## Data and clocks

MR002-S01 filters generated Scenario B fixed outcomes for the primary case. It replays only the six newly admitted entry slots in the extended case, using the generated MR001 paths and profiles with the same production calculator. This is a scoped supplemental replay. Archived output identities and their audit hashes are checked before use. No raw or sealed session contents are read. The original Scenario B counts and selector totals must reproduce before publishing the comparison.

Entries use the archived available-at clock. An entry at 10:00:10 is eligible. The model reflects completed candles and approximate ten-second indicator capture, with the existing limitation that precise capture seconds and executable quotes are unavailable. The last scheduled liquidation mark before 13:00 is 12:55:10 ET. A missing required mark remains unassessable under the existing rules. The generated SPX timelines retain observations before 10:00 for interpretation and charting.

## Windows, coverage, and selections

Rebuild favorable and robust windows and zones after each admission filter. Keep side-specific compatible spread/policy support and actual entry adjacency. A stable zone needs at least two adjacent supported entry observations. Retain standalone entries separately. Robust qualification requires both baseline and conservative outcomes to qualify for the same candidate and policy. Opportunity state after 10:00 is based solely on eligible entries.

Use the parent cohort of 145 opened analyzable sessions for all-day percentages. Retain the three unassessable opened dates in daily output. Conditional baseline and robust day percentages require at least one assessable or jointly assessable cell, respectively. Stable conditional coverage also requires at least two adjacent jointly assessable slots in the same side/spread/policy cohort. Two-trade conditional coverage requires two jointly assessable holding intervals that can fit consecutively. A day with no observed opportunity but missing assessment at some scheduled slots is marked insufficient for an absence conclusion. Segment rates use candidate-policy cells and report both scheduled and assessment denominators separately.

Earliest-first and quality-first use the parent ranking. Require robust entries from distinct zones and enforce non-overlap through the later of the baseline and conservative exits. Run both selectors with a one-trade and a two-trade cap. For comparisons of clock medians, relative differences use elapsed time from 09:30 ET. All charts and selected results are retrospective descriptions based on model estimates.

## Reproduce the supplemental run

From the repository root, use the existing Track B Java environment for the targeted replay.

```powershell
$opportunities = 'market-research/strategies/odte-spx-credit-spread/src/opportunities'
python -B -m unittest discover -s market-research/strategies/odte-spx-credit-spread/tests -v
python -B "$opportunities/replay_post_open.py" --workers 3
python -B "$opportunities/summarize_post_open.py" --run <targeted-replay-id>
```

The supplemental run is stored under `MR002-S01-post-opening-range/runs/` in the shared external market-research root. It contains the noon-only records and replay manifest. The unique analysis folder contains the chart set, analysis manifest, overview, daily and cumulative coverage, first-time and selector bins, segment statistics, and compressed windows, zones, and selections. Each execution keeps the earlier outputs.

The [supplemental report](report.md) records coverage, the original Scenario B comparison, and the recommended primary MR003 research population.
