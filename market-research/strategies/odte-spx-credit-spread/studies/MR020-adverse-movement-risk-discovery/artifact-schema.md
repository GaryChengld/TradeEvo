# MR020 sources and artifact schema

The existing Track B guards authenticate opened market profiles against MR002, MR010 context against its market-only receipt, and MR016 causal and forward inputs against their Git-backed hashes and MR015-derived availability. MR017 timestamps are carried through the authenticated PCV2 fixed ledger. PCV2 uses the committed MR019-S01 selection and payoff receipts, and the original MR019 raw option-path archive where PCV2 reused geometry. Source hashes and the schedule are recorded in manifests. Every option price is archived.

| Artifact | Grain |
| --- | --- |
| Market causal and risk JSONL | Date, available-at second and, on the separate future tape, adverse side and horizon. The risk tape excludes the anchor candle. |
| Market pairs and primary tables | Exact exposed/reference IDs and balance, dates, inference, reuse, horizon support and stability. |
| Position linkage | Exact existing PCV2 identity and archived pricing in both scenarios, selected geometry and normalized risk. |
| Same-time and direction tables | Exact paired side positions and price/relative risk, named hindsight states, opportunity matrices and entry-known context. |
| Daily and window onset tapes | Date coverage, same-time overlap, stable and multi-mark windows, onset clocks and censoring. |
| Stop-buffer tape and summary | Archived adjusted debit headroom along the existing mark path, supported strike clearance, exit and observed post-exit risk. |
| Cohorts, context and correspondence | Side, stratum and pricing-specific estimates with unequal support kept explicit. |
| Cases and atlas | Deterministic cases linked to 148 session charts and original observation times. |

Clocks are seconds Eastern Time. All JSON artifacts are governed by the committed MR020 specification and stage manifest. Null, unavailable and unresolved are distinct from zero. Put and Call at one timestamp share the underlying path. Final-bar highs and lows inside one five-minute observation interval do not reveal event order.
