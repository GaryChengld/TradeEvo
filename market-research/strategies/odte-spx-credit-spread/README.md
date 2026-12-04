# SPX 0DTE Credit Spread market research

The strategy ID is `odte-spx-credit-spread`. This Track B workspace covers the strategy type across implementation versions. Track A owns the corresponding `strategies/odte-spx-credit-spread/` directory. [Track A references](findings/track-a-references.md) link to its committed knowledge base.

| Path | Purpose |
| --- | --- |
| [config/](config/README.md), [schemas/](schemas/README.md) | Configuration templates and strategy-local data contracts |
| [src/](src/README.md), [tests/](tests/README.md) | Strategy-local Python source and tests |
| [studies/](studies/README.md) | Versioned records for authorized studies |
| [findings/](findings/README.md) | Consolidated knowledge and Track A references |
| [published/](published/README.md) | Controlled, versioned knowledge sharing |

The knowledge base is maintained in the [plan](research-plan.md), [index](research-index.md), [research log](research-log.md), [decision log](decision-log.md), [lessons](lessons-learned.md), and [current state](current-research-state.md). Use the common [research workflow](../../common/methodology/research-workflow.md) for any separately authorized study and read [agent instructions](AGENTS.md) before starting work.

The [dataset configuration](config/dataset-config.json) describes external read-only inputs and external outputs. The user supplies locations and approval separately. The [publication catalog](published/catalog.json) will index reviewable, versioned materials that can be shared without the Python runtime.

The workspace is initialized with empty study and publication registries. The [current research state](current-research-state.md) records the verification and approval boundaries.
