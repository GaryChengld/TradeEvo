# IRACS research index

Append-only. One line per research task.

| ID | Date | Task | Result | Status | Documents |
|---|---|---|---|---|---|
| IR001 | 2026-12-08 | Existing Data Readiness Audit | Data readiness CONDITIONAL; 35 features: 4 READY, 30 CONDITIONAL, 1 UNKNOWN; no data accessed after 2026-11-24 | READY_FOR_REVIEW | [README](research/IR001-data-readiness/README.md), [specification](research/IR001-data-readiness/specification.md), [report](research/IR001-data-readiness/report.md), [evidence register](research/IR001-data-readiness/evidence-register.md) |
| IR002 | 2026-12-08 | Existing Feature Inventory | 35 features, no exact Java/Python match; reuse: 10 adapter, 2 new, 22 deferred, 1 unknown; 146/148 resolved; definitions proposed, not frozen | READY_FOR_REVIEW | [README](research/IR002-feature-inventory/README.md), [report](research/IR002-feature-inventory/report.md), [inventory](research/IR002-feature-inventory/feature-inventory.md), [dictionary](research/IR002-feature-inventory/proposed-feature-dictionary.md), [dependency map](research/IR002-feature-inventory/feature-dependency-map.md), [evidence](research/IR002-feature-inventory/evidence-register.md) |
| IR003 | 2026-12-08 | Option Pricing and Spread Construction Audit | Pricer usable unchanged; short-leg target needs a new selector; PCV2 not compatible; no exact archive reuse; contracts proposed, not frozen | READY_FOR_REVIEW | [README](research/IR003-pricing-construction/README.md), [report](research/IR003-pricing-construction/report.md), [inventory](research/IR003-pricing-construction/pricer-inventory.md), [construction](research/IR003-pricing-construction/proposed-construction-contract.md), [valuation](research/IR003-pricing-construction/proposed-valuation-contract.md), [archives](research/IR003-pricing-construction/archive-reusability-matrix.md), [evidence](research/IR003-pricing-construction/evidence-register.md) |
| IR004 | 2026-12-08 | Directional Risk Label Architecture | Layered design proposed; underlying labels independent of pricing; MR020/MR028 15–120 minute excursions conditionally reusable, 15:45 not covered; nothing implemented | READY_FOR_REVIEW | [README](research/IR004-risk-label-architecture/README.md), [report](research/IR004-risk-label-architecture/report.md), [architecture](research/IR004-risk-label-architecture/research-data-architecture.md), [features](research/IR004-risk-label-architecture/causal-feature-schema.md), [labels](research/IR004-risk-label-architecture/directional-risk-label-schema.md), [construction](research/IR004-risk-label-architecture/spread-construction-schema.md), [ADR](research/IR004-risk-label-architecture/normalized-risk-label-schema.md), [joins](research/IR004-risk-label-architecture/data-join-and-leakage-contract.md), [fixtures](research/IR004-risk-label-architecture/proposed-parity-fixtures.md), [evidence](research/IR004-risk-label-architecture/evidence-register.md) |

## Status updates

| Date | ID | Update |
|---|---|---|
| 2026-12-08 | IR001 | ACCEPTED by the owner and CLOSED. The row above keeps its status at submission |
| 2026-12-08 | IR002 | ACCEPTED by the owner and CLOSED; dictionary stays PROPOSED; later changes in [amendment 001](specifications/feature-definitions-amendment-001.md) |
| 2026-12-08 | IR003 | ACCEPTED by the owner and CLOSED; readiness CONDITIONAL; later decisions in amendments |
