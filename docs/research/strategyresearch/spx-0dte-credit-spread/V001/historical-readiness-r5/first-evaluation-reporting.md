# V001 r5 first evaluation reporting contract

Schema v001-r5-first-evaluation-1. PREPARATION_ONLY. No result content is included.

| Layer | Required record fields |
| --- | --- |
| 1 Historical Market Evidence | Date, census status and exclusion reasons, source file and row identities, raw and normalized labels, occurrence, availability source and time, quality, vintage, calendar and dated series qualifier. Keep documented hindsight measurements in a separately keyed analysis dataset with no evaluator path. |
| 2 Strategy Behavior | Date, session slot, nominal and processing times, initPath, f, bar1Status, bar2Status, missing-opening diagnostic event, ruler status, pivot index basis and evidence, eligibility, valuation/listing provenance, rejections, entry/exit reason, and order status/timestamps including cancel and finality. |
| 3 MODEL Economics | MODEL source/snapshot identity and inputs, simulated order and fill IDs and separate match and report times, filled quantities, signed ledger, adverse adjustment embedded in fill, execution fee, residual positions, settlement value/availability provenance, gross, fill-fee-adjusted and qualified full net, economics completeness, unresolved reason. |

Keep 238 dates, 165 scheduled sessions, closed, missing, unavailable, excluded, attempted, unattempted, initialized, analyzable and unresolved classifications, with explicit reasons and denominators. Classify initialization once at the 10:01 cut, group BAR1, BAR2_FALLBACK and NOT_INITIALIZED, and show ruler-unavailable subgroups. Keep periods with incomplete coverage in the census. A missing or unattempted session never enters the strategy-selected no-trade count. Unresolved economic outcomes do not enter a completed zero-exposure or zero-P&L group. For future summaries state each metric denominator and all excluded/unresolved counts or scope limitations.

Use the original HYP-1–HYP-7 definitions and the approved assessability table in the [reviewed proposal](../historical-evaluation-contract-proposal-r5.md). HYP-1 and HYP-2 partial, HYP-3 and HYP-6 assessable in their declared domains, HYP-4 model check only, HYP-5 discrete monitoring only, HYP-7 independent option evidence required for independent assessment. Preserve F15/F16. Neither MODEL output nor generated strikes or atomic simulated fills establish market profitability or independent validation. Record any model-internal test as such.

Reproducibility fields include design, governance, strategy, adapter and bridge revisions, contract digest, calendar, census and complete archive hash, optional arrival sidecars and digests, date-level PM and settlement manifest digests, MODEL config and engine, simulator settings, costs and unresolved cost scopes, application/runtime version, input and result schema versions, actual separate authorization reference and output hashes. The output destination is external for any future authorized run.
