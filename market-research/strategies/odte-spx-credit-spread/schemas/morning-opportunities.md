# MR002 morning opportunity output contract

The replay directory holds `manifest.json`, `timestamp-audit.json`, `run.log` and one `replays/<date>.jsonl.gz` file per opened session. The manifest records the source study and run, approved dates, settings, pipeline and calculator hashes, and positional replay checks. Each candidate row joins the original MR001 record by date, entry time, side and spread. Its values include remaining time, strike and optional shock metrics, case-specific policy results and all five scenario statuses. Identical cases are encoded using `case_aliases`. Early results include baseline and conservative full outcome records and per-scenario net P&L. Times are ET and option point changes are converted with the inherited contract multiplier.

Each analysis directory stores its own manifest, charts and the following `summary/` outputs.

| Artifact | Grain and meaning |
| --- | --- |
| `overview.json` and `daily-coverage.json` | Study summary and individual opened-date coverage by case and mode |
| `segment-stats.csv` | Case, time segment, direction, spread and policy counts, distributions, rates and cohort zones |
| `time-bins.csv` | Fifteen-minute Case E candidate rates with scheduled, assessable and jointly assessable denominators |
| `cumulative.csv` and `first-bins.csv` | Unique-date counts by mode, quality, direction or stable window and cutoff or time bin |
| `opportunity-zones.jsonl.gz` | Compatible side-specific zones, robust cores, outcomes and constituent references |
| `matched-risk.csv` | Morning or late fixed-policy cohorts compared by side, spread, policy and hold duration |
| `representative-earliest.csv` and `representative-quality.csv` | Up to two non-overlapping robust Scenario B opportunities per day |

A segment zone contributes to each constituent cohort shown in the segment table. Use direct zone records for unique zone totals. Zero and null are distinct outcomes. Null rates have no assessable denominator. Run IDs and separate analysis IDs preserve all earlier outputs.
