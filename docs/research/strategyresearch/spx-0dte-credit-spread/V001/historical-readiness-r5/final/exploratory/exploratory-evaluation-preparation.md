# V001 r5 exploratory historical MODEL evaluation preparation

**V001_R5_EXPLORATORY_EVALUATION_PREPARED**
**OD-H05** PENDING_OWNER_APPROVAL
**Original qualified scope** C2 NOT_EVIDENCE_QUALIFIED and BACKTEST_READY NOT_READY
**Exploratory scope** EXPLORATORY_BACKTEST_READY PENDING_OD_H05_AND_FINAL_REVIEW

## Owner scope decision and baseline

The Owner confirmed that historical producer runtime logs are unavailable and selected the existing RADARS TradingView VIX archive over purchasing an independent historical source. The first evaluation is proposed as EXPLORATORY_HISTORICAL_MODEL_EVALUATION to collect preliminary evidence on Claude's original hypotheses. Further reconstruction of VIX capture times has stopped. This scope decision grants preparation only and leaves C2 and OD-H03 evidence status intact.

This proposal starts at TradeEVO 1380a8c7bd6b8f62b4c6b3c8c758fe6387d422c6 on strategy/strategyresearch-spx-v001. StrategyResearch design 86e93134bd6f8049b7bee9fe99409039dc88ebb0, V001 r5 implementation d02c1c409e7c75b14af2df212c215211178447ba and guarded runner 7b3d03a09b1196c6e119536a528758c61b7489a4 were verified. B2 remains ACCEPTED and B3 remains ENGINEERING_REVIEW_ACCEPTED. HC01–HC07 and OD-H01–OD-H04 retain their existing scopes, and the [prior VIX qualification report](../vix-source/vix-source-qualification-completion.md) remains unchanged.

## OD-H05 Owner decision request and proposed amendment

Approve the following bundle solely for the fixed exploratory MODEL evaluation. Approval would accept the research assumptions, with formal review, freeze and authorization to execute remaining separate decisions.

| Decision element | Proposed term |
| --- | --- |
| Source | Existing RADARS TradingView VIX archive under the byte-pinned fixed population. |
| Observation proxy | Original archived RADARS label on the session's dated America/New_York clock. OBSERVATION_PROXY = UNVERIFIED_RADARS_LABEL. Keep the original label and row identity. |
| Modeled availability | Original archived label **plus 90 elapsed seconds**. An archived 10:00:00 ET label has a 10:00:00 ET proxy and 10:01:30 ET assumed availability. AVAILABILITY = ASSUMED_EXPLORATORY. |
| Unknown facts | ACTUAL_OBSERVATION_TIME, ACTUAL_AVAILABILITY_TIME and ARCHIVE_VINTAGE are UNKNOWN. The 90 seconds are a stipulated assumption. They do not evidence capture, measure a provider delay, or bound historical availability. |
| Quality | Mark the exact 24 previously audited suspected ADD-shift rows SOURCE_UNUSABLE. Keep the two ambiguous in-range VIX/ADD matches available to the ordinary quality and selection rules, with explicit flags. No new threshold. No confirmed ADD shifts. |
| Selection | Apply the unchanged r5 observation windows, ruler, availability cutoff, staleness and conflict handling. The 10:00 row in the example is unavailable at the 10:01 evaluation cutoff, even though its proxy timestamp is inside the observation window. The selector may choose an earlier valid eligible point only at its original timestamp, age and modeled availability. No copying, interpolation, forward-fill, backdating or cross-session carry. |
| Scientific limit | Eligibility is tested against the stipulated clock. Historical misalignment and look-ahead bias remain possible. Results may describe the V001 MODEL evaluation under this assumption. They cannot establish independent validation, a fully qualified causal backtest, or historical executable profitability. |

This amendment is proposed only for the exploratory scope. It does not qualify the original OD-H03 capture-clock requirement. Every other contract input is inherited from the [pinned base candidate](../candidate-historical-configuration-final.json), including V001 r5 terms and windows, SPX timing, calendar, synthetic strikes, option pricer, execution rules and slippage, USD 1.50 per filled contract-leg, PM eligibility and official settlement.

## Quality sidecar, candidate configuration and coverage

The [exploratory candidate configuration](exploratory-candidate-configuration.json) pins the base configuration, prior VIX qualification, audit, calendar/population, runner baseline and proposed sidecar. It is PREPARATION_ONLY and is deliberately outside the release configuration schema. No release scope, frozen revision, run identity or grant was issued.

The Owner-review sidecar contains only date, pinned source SHA-256, zero-based row ordinal in other_indexes_history, and proposed quality disposition. It uses the previously documented ADD-compatible shape and producer-envelope screen solely through the frozen audit's exact row identities. The preparation derived the sidecar from that reviewed audit, with no new numeric screen and no archive writes. The 286 absent/null records remain missing. The 11,911 value-screen-passing records include the two flagged ambiguities. A future runtime must verify source hash, ordinal and sidecar digest against the authorized configuration and report the flags separately from clock and source usability. The sidecar does not claim any row is OD-H03-qualified.

| Prior source-only diagnostic under proposed assumptions | Covered | Total present-file windows |
| --- | ---: | ---: |
| Ruler | 144 | 148 |
| Decision | 3,561 | 3,700 |
| Adapter | 10,907 | 11,396 |

These diagnostics used label +90 seconds and masked the 24 suspects. The audit population remains 2026-04-01 through 2026-11-24 inclusive, with 238 calendar dates, 165 scheduled normal sessions, 148 present SPX files, 17 absent scheduled files and 73 closed dates. Preserve unavailable, unresolved and unattempted counts. The coverage denominators shown use present files. They do not measure strategy outcomes. This preparation verified the existing evidence digests, cohort counts and documented totals without repeating the archive scan or producer investigation.

## Minimum runner change after OD-H05 approval

The current historical release path requires CAPTURE_MINUTE_QUALIFIED sidecar evidence and uses the qualified capture-minute label mode. The numerically equivalent minute-end delay does not make that mode applicable to OD-H05. An exploratory release will need a small, explicit scope branch at the guarded runner and VIX input adapter. Do not convert the existing qualified path into a configurable bypass.

1. Bind a distinct exploratory release scope and decision reference into the signed grant and released configuration. Verify the contract, version, configuration, population, sidecar and output binding before archive loading, MODEL valuation or evaluation. Keep qualified release authority and evidence requirements unchanged. A preparation configuration, mismatched scope or missing grant must fail closed.
2. Add a typed exploratory timestamp/provenance path. Use the archived label as proxy and its dated instant plus 90 seconds as modeled availability. Pass SOURCE_UNUSABLE for the 24 audited rows at their original positions. Preserve the two ambiguity flags and keep assumed availability separate from any reported actual-arrival evidence. Do not change the V001 selector or trading logic.
3. Carry exploratory scope, flags and timing limitations into the existing report metadata. Before release, verify with synthetic inputs that exploratory evidence is rejected by qualified mode, the safety gate rejects cross-scope and preparation grants, the 90-second boundary and observation window are independent, and excluded records cannot change the age, timestamp or provenance of earlier points. Check the dated ET conversion, pinned sidecar identity, missing files and no future observation under the stipulated clock.

This checkpoint adds no production code and no actual-run authorization. No synthetic runtime tests or Maven rerun were required for the documentation-only candidate. The prior 95 focused and 705 full passes, zero failures/errors/skips, and coverage of 30 complete normative examples remain prior engineering evidence. They do not verify a future exploratory branch.

## Reporting and hypothesis assessability

Use the [three-layer reporting contract](../../first-evaluation-reporting.md) and retain F15/F16. Layer 1 reports observed SPX and official archived settlement with their established provenance. Layer 2 describes strategy states, selection and order intent under the assumed VIX timing. Layer 3 isolates MODEL valuation, simulated fills, approved price adjustment and fees, settlement accounting and unresolved costs. Clearly label affected figures, dates and denominators as exploratory. Keep hindsight measures separate from evaluator inputs. Do not introduce success thresholds, compare alternate clock settings to optimize results, or present favorable results as validation.

| Hypothesis | Exploratory assessment |
| --- | --- |
| HYP-1 alignment | Describe observed underlying crossings and MODEL repricing. Treat their association with strategy activity as conditional on VIX timing. Independent option responses need option evidence. |
| HYP-2 proximity | Describe observed underlying excursions and conditional MODEL economics. Independent option evidence and qualified timing are required for stronger conclusions. |
| HYP-3 activity | Describe underlying activity directly. Associations with strategy states or later outcomes are conditional on assumed VIX timing and coverage. The earlier qualified causal interpretation is unavailable. |
| HYP-4 decay | MODEL consistency check only. Independent evaluation of market decay requires market option prices. |
| HYP-5 side overshoot | Describe only observed discrete monitoring and simulated effects. True intrainterval overshoot and execution require appropriate quotes and execution evidence. |
| HYP-6 selectivity | Describe selectivity in the stipulated clock, strike and MODEL scope. Actual as-of selectivity claims remain unsupported. |
| HYP-7 lambda | Show model-implied relationships as descriptive diagnostics. F15/F16 and the requirement for independent option evidence remain. |

## Candidate freeze inventory and remaining gates

| Candidate inventory | Review status |
| --- | --- |
| Strategy and Governance | Pinned StrategyResearch design and unchanged V001 r5 implementation. Existing Governance baseline comes from the pinned base candidate. |
| Existing historical evidence | Pinned qualified contract and prior supplements, calendar and population manifest, SPX/VIX archives, PM series/settlement records, MODEL pricing configuration, simulator, fees and reporting schema. All accepted evidence is retained. |
| Exploratory supplement | This proposed OD-H05 amendment, the pinned non-executable candidate, the quality sidecar and the source-only audit. OD-H05 acceptance and future exploratory runner and synthetic verification remain pending. |
| Frozen and executable release | Pending final Coordinator and Owner review, separate freeze, trusted deployment binding and separate signed run authorization. No frozen revision, valid grant or output destination is being prepared as executable. |

The immediate exploratory decision is OD-H05 as proposed above. Following its approval, complete and verify the narrow runner change and seek final acceptance. The lost capture-clock evidence remains a limitation of exploratory research and a blocker only to the original qualified path. PAPER_TRADING_READY and LIVE_TRADING_READY remain NOT_READY. The strategy is DRAFT / NOT_VALIDATED / NOT_FROZEN. Freeze, historical replay, first backtest, optimization and transfer to Claude remain unauthorized. No historical evaluation, valuation, signals, orders, fills, trades or P&L were generated. No push, merge, publication or transfer occurred.
