# Strategy configuration

- [dataset-config.json](dataset-config.json) is the generic external-data template. An approved study has its own scoped read guard.
- [research-settings.json](research-settings.json) records study identification.
- [phase-01.json](phase-01.json) freezes MR001's session times, close overrides, entry cadence, strike grid, representative spreads, exit policies, quality criteria, and sensitivity scenarios. Absolute forced liquidation may be specified for regular sessions. The close-relative offset applies on early closes where the absolute time falls outside the session.
- The MR001 runner accepts `--config`, `--raw`, and `--output`. The two path options also accept the `TRADEEVO_RAW_DATA_DIR` and `TRADEEVO_RESEARCH_OUTPUT_DIR` defaults. The runtime validates the authorized raw root, output root, and read-date scope before opening files.

See the [MR001 design](../studies/MR001-opportunity-discovery/design.md) for definitions. Use the [data management guidance](../../../common/methodology/data-management.md) for new studies.

[morning-opportunities.json](morning-opportunities.json) records the requested segments, strict cutoffs, exit cases, and fixed-strike price shocks. MR002 inherits all spread, exit and opportunity quality assumptions from its frozen MR001 input manifest.
