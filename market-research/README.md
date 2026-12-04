# Track B — Market Research

Track B is TradeEvo's independent market research environment, maintained by Codex. Track A, maintained by Claude Code, owns strategy development, implementation, backtesting, performance evaluation, diagnosis, and evolution. The two tracks follow **Independent Development, Shared Knowledge, Controlled Integration**. Track B owns `market-research/`, has its own Python configuration, and has no Maven or runtime integration with Track A. Track A integration requires separate approval.

## Layout

| Path | Purpose |
| --- | --- |
| [research-catalog.md](research-catalog.md) | Registry of strategy research environments |
| [common/](common/README.md) | Shared methodology, templates, and space for reusable research infrastructure |
| [strategies/odte-spx-credit-spread/](strategies/odte-spx-credit-spread/README.md) | Initial strategy research workspace |
| [AGENTS.md](AGENTS.md) | Track B operating instructions |
| [pyproject.toml](pyproject.toml) | Standalone Python project configuration |

Each strategy uses the corresponding Track A identifier and has its own configuration, code, tests, studies, knowledge base, and publication catalog. The identifier represents the strategy type across implementation versions. The strategy README links to its plan, index, logs, lessons, current state, and findings. Read the applicable agent instructions and current state before resuming work.

The [research workflow](common/methodology/research-workflow.md) defines lifecycle states and separates design, implementation, data access, and execution approvals. The [data management policy](common/methodology/data-management.md) covers read-only external inputs and external storage for large or generated outputs. Actual locations and access scope require separate instructions.

Versioned documents, schemas, and test cases can be shared through each strategy's publication area. Committed Track A knowledge can be referenced from the strategy's findings area. The [knowledge-sharing policy](common/methodology/knowledge-sharing.md) describes publication and integration.

## Python

`common/src/tradeevo_research/` is the shared import package and currently contains only a package marker. Strategy directories use repository identifiers, and future strategy code can use valid Python module names within its own source tree. Use Python 3.11 or later for the standalone project. The scaffold has zero runtime dependencies and requires no installation to inspect or verify.

## Status

Track B initialization is complete. See the [strategy catalog](research-catalog.md) and [current research state](strategies/odte-spx-credit-spread/current-research-state.md) for the verified scaffold and handover. Research design, implementation, data access, and execution require separate authorization.
