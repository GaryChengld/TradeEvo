# MR001 — Retrospective trading opportunity discovery

- Strategy and study — `odte-spx-credit-spread/MR001`
- Mode — Exploratory, retrospective.
- Research question — When did the historical SPX paths offer favorable model-estimated put or call credit spread entry windows under the prespecified configurations?
- Authorization — The Phase 1 instruction approves design, implementation, scoped read-only inventory, sample and full exploratory runs, and Track B Git delivery. The committed Track A seal applies until explicitly released for this work.
- Design — [Methodology](design.md), [configuration](../../config/phase-01.json), [output schema](../../schemas/phase-01.md).
- Evidence — [Data inventory](data-inventory.md), [calculator integration](pricing-integration.md), [validation](validation.md), and [Phase 1 report](report.md).

The operational entry point is `src/opportunities/run_phase1.py`. See the strategy README for reproduction instructions.
