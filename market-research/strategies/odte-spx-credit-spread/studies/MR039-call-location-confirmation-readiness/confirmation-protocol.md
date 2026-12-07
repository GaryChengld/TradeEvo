# Proposed fixed independent confirmation protocol

## Cohort and cutoff

Proposed cohort ID `MR028-C02-CALL-LOCATION-P720-v1`. Use **720 consecutive preannounced full regular U.S. SPX sessions**, beginning on the first such date in the first New York calendar month after signed authorization, protocol registration and the steward's audited-custody signoff. A material source version, timing or authority failure before launch leaves the protocol dormant. Record the exact authorization timestamp, first eligible day, version of this design, frozen code and method hashes, source credentials/roles, quality-contract and calendar manifest hashes before access. Use official published full-session calendars. Exclude announced holidays and short sessions based only on the preannounced calendar. Where a later annual calendar has yet to be published, append its official version and lock the next segment before those sessions occur. Do not pick or skip sessions by data, market behavior, matches or labels. [Cboe exchange calendar](https://www.cboe.com/about/hours/us-options) · [Cboe SPX and SPXW specifications](https://www.cboe.com/tradable-products/sp-500/spx-options/spx-specifications)

Once locked, each scheduled date keeps its slot. Emergency closures, interruptions, capture failure and absent session snapshots consume a slot without replacement. Keep explicit reason codes. Retain any eligible observed morning data and exact supported horizons from shortened sessions. A missing session is an unassessed slot with a quality flag; a valid date can have zero qualifying matches. The scientific observation cutoff is the final scheduled date's 13:55:10 ET clock under the inherited capture convention, the latest required 120-minute endpoint for the 11:55:10 decision. The steward may finalize ingestion and check metadata without changing eligibility or late input availability. Select no additional dates after slot 720. No interim outcome testing, comparative support searches, optional stop or extension. A material integrity failure can stop operations, but an interrupted cohort remains sealed and is ineligible for confirmatory inference.

## Source and roles

Use the existing SPX completed OHLC capture, audited timestamp normalization and immutable snapshot workflow. Pin the upstream symbol, session calendar, source identifier, export schema, normalized source and code hashes, nominal and actual availability provenance, physical input shard identity and logged access events. Demonstrate the existing source-to-normalized pipeline on synthetic or already opened records before authorization. The market fields and transformation are supported historically. The prospective isolation/access log remains to be verified by a custodian before any live assignment or reader access.

- **Custodian.** Writes immutable approved manifests, verifies role-restricted read logs, updates exposure registry and quarantines discrepancies. Has no analysis or method-change authority.
- **Causal matching service.** Gets release-limited decision inputs through the exact available-at clock, hashes each membership and matching ledger and never sees future-support labels while pairing. A date's completed causal tape can be processed chronologically in a separated service. Match choices depend only on original morning decision fields.
- **Outcome service.** Seals fixed-horizon SPX labels and lineage in a separate read domain. It may create frozen artifacts after observation, but only under distinct prospective authorization. Market analysts see schema, window-health and predeclared source integrity alarms while the outcome lock is held. Pair/condition success summaries, paths and outcome-derived support await the final lock.
- **Unblinding/analysis role.** Separate approval after the last scheduled slot, exact calendar and eligibility reconciliation, complete receipt and pinned pair tape. Confirm hashes, exposure attestations and zero out-of-scope access first. Run the registered analysis once and publish passing or negative evidence. Preserve discrepancies and reject claims after integrity breaks.

Include signed reconciliation of TradeEVO Track A and B, development accounts, paper trading, manual review and independently maintained access logs. Cross-track discovery or exposure is not a quality-only issue. Preserve its irreversible status and stop under G06. MR012 and its existing prospective protocol remain separate, with separate custody and no shared authorization.

## Data quality and support

| Quantity | Contract |
| --- | --- |
| Observed location | Use finite decision SPX close, finite observed completed session high and low and positive width. The decision bar's high/low may contribute to the session extrema once available. No post-clock or full-session hindsight extrema. |
| Decision slots | 10:00:10 to 11:55:10 ET in five-minute steps. The original six segment boundaries are 10:00, 10:15, 10:30, 10:45, 11:00, 11:30 and 12:00 ET. |
| Trailing range | Exact completed 15/30-minute window with the original boundary/anchor availability check. Use extrema over the following three/six bars in the trailing window, excluding the oldest boundary bar's range. Missing or late requisite bar gives unknown. |
| Opening history | All six 09:35 through 10:00 nominal opening candles for the complete stratum. An absent opening bar stays absent. Incomplete opening is retained when the required feature/horizon signals are otherwise supported. |
| Future horizon | From decision SPX close to the exact 15/30/60/120-minute completed endpoints. Exclude the anchor candle's intrabar high from outcome. Require observed contiguous bars, no forward-fill, substitution or use of data after an emergency cutoff. Report each horizon's support. |
| SLR and pairs | Limit exceedance on any supported horizon yields FALSE. Four within-limit supported horizons yield TRUE. Otherwise UNKNOWN. Keep already matched identities even when either leg lacks common four-horizon support. Partial known failures stay visible and do not enter the primary complete-pair comparison. |
| Market-quality date | At least 18 of the 24 scheduled marks have known location, known trailing 15 and 30 and all four supported paths. Count all locations, including the lower quarter. At least 576 of 720 days must meet this contract. |

## Proposed endpoints and decision gates

Primary is the equal-date average of upper-quarter minus matched middle-half SLR rate. Use the frozen matcher and reference reuse, with the deterministic first pre-outcome pair per reference as a sensitivity. For secondary diagnostics report each horizon's mean upward adverse excursion difference, incremental peak expansion at 15–30/30–60/60–120, MR028 conditional and unconditional delayed expansion, and common-support tails. Report the nominal 95% circular five-session date-block interval (2,000 deterministic draws) and the inherited directional block-normal p. Bootstrap the full ordered 720 scheduled slots, including unknowns and no-match slots, averaging only supported matched date effects in each draw. The historical Holm value remains descriptive; the proposed future test is one primary contrast.

| Gate | Prospective requirement |
| --- | --- |
| G01 — Support | ≥50 supported matched pairs and ≥30 distinct supported dates. The fixed cohort also requires ≥252 supported matched dates (35%) and ≥576 market-quality dates (80%). |
| G02 — Effect | Equal-date SLR improvement ≥10 percentage points. |
| G03 — Evidence | Nominal 95% confidence lower bound strictly >0 and directional p<.05. Report .05/6 solely as the prospectively labeled family-continuity sensitivity; it is not the gate. |
| G04 — Tails | Common-support 60- and 120-minute p95 deterioration each <5 SPX points. Difference in strict >30-point 120-minute frequency <5 pp. |
| G05 — Stability | Positive point estimate in at least two of three scheduled-order 240-slot blocks. Count only assessed blocks with positive estimates and list unsupported blocks explicitly. Two assessed positive blocks satisfy the gate. |
| G06 — Integrity | Exact condition, matcher, path and support semantics, verified untouched custody, frozen cohort and outcome lock, zero future leakage, selection after evaluation or parameter optimization. |

For the future analysis, any material integrity breach is **INVALID**. Missing required support or unassessable required endpoints is **INCONCLUSIVE**. Adequate support with a failed scientific gate is **NOT CONFIRMED**. All gates passing is **CONFIRMED** for the registered market association. The estimand describes Call-direction upward adverse movement following upper-quarter versus middle-half location. It establishes neither a causal trade effect nor executable spread profitability, predictions, reversal shape, entry timing, exit rules or live readiness. No option pricing, PCV2 restrictions, strike selection or P&L belong to the study.

**Current status.** Proposed design only. Calendar dates, participants, access approvals and prospective enrollment were not activated by MR039.
