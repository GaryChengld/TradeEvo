# SPX 0DTE Credit Spread market research

The strategy ID is `odte-spx-credit-spread`. This Track B workspace covers the strategy type across implementation versions. Track A owns `strategies/odte-spx-credit-spread/`. [Track A references](findings/track-a-references.md) link to the committed knowledge base.

| Path | Purpose |
| --- | --- |
| [config/](config/README.md), [schemas/](schemas/README.md) | Research configuration and output contracts |
| [src/](src/README.md), [tests/](tests/README.md) | Strategy-local code and tests |
| [studies/](studies/README.md) | Designs, reports, and validation records |
| [findings/](findings/README.md), [published/](published/README.md) | Consolidated knowledge and controlled sharing |

The [plan](research-plan.md), [index](research-index.md), [research log](research-log.md), [decision log](decision-log.md), [lessons](lessons-learned.md), and [current state](current-research-state.md) are the handover record. See the [agent instructions](AGENTS.md) and [research workflow](../../common/methodology/research-workflow.md) before resuming work.

## MR001 retrospective opportunity discovery

MR001 prices observational put and call spreads through historical sessions using the existing calculator. The [study](studies/MR001-opportunity-discovery/README.md) defines eligibility, separate oracle and fixed exits, and window assembly. [Output schema](schemas/phase-01.md) documents the external datasets.

From the repository root, use Python 3.11+ and a JDK. The documented run used JDK 25 with its directory in `JAVA_HOME`. The bridge reuses the cached Jackson 2.21.4 databind/core and 2.21 annotations jars, or paths supplied by `TRADEEVO_JACKSON_CLASSPATH`. It compiles only the calculator dependencies and bridge into the external run folder.

```powershell
$runner = 'market-research/strategies/odte-spx-credit-spread/src/opportunities/run_phase1.py'
python -B -m unittest discover -s market-research/strategies/odte-spx-credit-spread/tests -v
python -B $runner --inventory-only
python -B $runner --sample
python -B $runner --day 2026-06-01 --chart-date 2026-06-01
python -B $runner --start 2026-04-01 --end 2026-11-24
python -B $runner
```

Use a day or date range for incremental runs. Every invocation creates a separate run ID and preserves prior outputs. [Configuration](config/README.md) lists path overrides and the checked-in research assumptions.

## MR002 morning opportunity analysis

MR002 audits the approved generated MR001 data and preserves its full-session results. It reprices deadline-limited trajectories and introduces no entry rule. See the [methodology](studies/MR002-morning-opportunity-analysis/design.md) and [output contract](schemas/morning-opportunities.md).

From the repository root, with the same Java and Jackson environment used for MR001:

```powershell
$opportunities = 'market-research/strategies/odte-spx-credit-spread/src/opportunities'
python -B "$opportunities/audit_morning_source.py"
python -B "$opportunities/run_morning.py" --workers 3
python -B "$opportunities/summarize_morning.py" --run <replay-run-id>
```

The runner prints the replay ID and verifies the timestamp audit before replay. The summarizer assigns a separate analysis ID. The approved generated MR001 source must exist at its original external location. All outputs go under `market-research/morning-opportunity-analysis/runs/` in the shared external data root.
