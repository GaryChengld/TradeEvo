# Lessons learned

Record durable lessons from authorized work. Link each substantive research lesson to supporting evidence and describe where it applies.

## Entry template

- Date and title — <date and short description>
- Context — <strategy, study, and activity>
- Lesson — <observation and its practical implication>
- Supporting evidence — <versioned design, run, analysis, decision, or other record>
- Limits — <conditions, uncertainty, and unresolved questions>

## 2026-12-04 — Source labels and read scope

- Context — MR001 input inventory and preparation.
- Lesson — Read the study's data-access decisions before schema discovery. Date-filter archives before loading any file. Keep source bar time, completed bar time, and indicator capture separate, and mark partial opening ranges explicitly.
- Supporting evidence — [Inventory](studies/MR001-opportunity-discovery/data-inventory.md), [design](studies/MR001-opportunity-discovery/design.md), and [validation scope note](studies/MR001-opportunity-discovery/validation.md).
- Limits — The archived indicator labels establish approximate capture timing. They cannot establish a re-created tick-by-tick order of events.

## 2026-12-04 — Time-of-day coverage and liquidation clocks

- Context — MR002 morning timing, opportunity breadth and risk.
- Lesson — Count unique dates separately from configuration-specific windows. For capped exits, select an observable mark before the stated deadline and leave a missing mark unassessable. Compare both dollar and credit-normalized risks when entry credit and common holding durations differ by time.
- Evidence — [MR002 report](studies/MR002-morning-opportunity-analysis/report.md) and [timestamp audit](studies/MR002-morning-opportunity-analysis/timestamp-audit.md).
- Limits — The historical spread prices and risk shocks are model estimates built on sampled observations.

## 2026-12-04 - Matched support and data clocks

- Context - MR003 feature analysis on archived opportunity labels.
- Lesson - Compare matched feature effects with the full timestamp population. A strong within-stratum contrast can arise in a restricted sample even when aggregate differences are small. Verify bar completion and source receipt timing independently before treating a feature as observed.
- Evidence - [MR003 results](studies/MR003-post-opening-range-features/report.md) and [clock audit](studies/MR003-post-opening-range-features/design.md).
- Limits - The archive lacks actual indicator receipt timestamps. Modeled outcomes keep the parent pricing-clock assumption.

## 2026-12-04 - Label turnover and fixed horizons

- Context - MR004 replay and full opportunity population comparison.
- Lesson - Aggregate coverage can remain stable while individual outcomes and stable zones turn over. Compare retention on the scheduled grid and on common assessable support. Use fixed horizons to evaluate whether apparent risk differences also occur without realized policy exits.
- Evidence - [Clock review](studies/MR004-price-action-pattern-discovery/pricing-clock.md) and [MR004 results](studies/MR004-price-action-pattern-discovery/report.md).
- Limits - Timing scenarios are hypothetical. Matched and pricing-stratified effects have restricted support.

## 2026-12-04 - Identification and executable timing

- Context - MR005 chronological pattern experiments.
- Lesson - Measure raw opportunity coverage separately from realized variant coverage. Retained aggregate recall after delay can conceal turnover within the same original signal cohort. Relative P&L improvement over a losing control does not establish positive modeled expectancy.
- Evidence - [MR005 results](studies/MR005-market-pattern-signals/report.md).
- Limits - Opened historical data and model-based pricing, with the holdout seal preserved.

## 2026-12-04 - Exact capture and model stress

- Context - MR006 chronological failure diagnosis.
- Lesson - Trace raw alerts, exact-config entry, timestamp union and overlapping alternative configurations on their declared support. Use fixed marks to attribute model valuation effects and chronological replay to measure changed operational outcomes.
- Evidence - [MR006 findings](studies/MR006-opportunity-formation/report.md).
- Limits - Synthetic prices, observational labels and opened research data.

## 2026-12-04 - Exit capacity and exposure

- Context - MR006-S01 controlled exit-policy evaluation.
- Lesson - Report opportunity prevalence separately from non-overlapping capacity. A longer deadline can add robust labels and reduce same-day admission. Use fixed-entry comparisons for payoff changes and chronological books for changed admissions and drawdown.
- Evidence - [MR006-S01 report](studies/MR006-S01-realistic-exit-policy/report.md).
- Limits - Model-estimated fills and unresolved receipt times.

## 2026-12-04 - Underlying risk and option-policy labels

- Context - MR007 market-only analysis and frozen option stage.
- Lesson - Freeze observed-price endpoints and comparisons before joining modeled outcomes. Fixed adverse excursion and the probability of crossing a nearby boundary can move in opposite directions. Use actual second positions to measure second-trade outcomes, and keep selected afternoon survival separate from unconditional morning risk.
- Evidence - [MR007 findings](studies/MR007-underlying-market-behavior/report.md).
- Limits - Opened historical sessions, modeled option quotes and unresolved feed receipt times.

## 2026-12-04 - Archive provenance and prospective evidence

- Context - MR008 audit of generated profiles and committed 0DTE-Copilot source.
- Lesson - A provider label, poll schedule and per-symbol receipt timestamp answer different questions. Capture and retain all applicable clocks and versions, and use separate data for quote qualification and validation.
- Evidence - [Historical indicator audit](studies/MR008-context-data-readiness/indicator-audit.md).
- Limits - Historical per-session deployment and original goal-specific calibration remain unresolved.

## 2026-12-04 — Market context and directional risk

- Context — MR009 recorded-label market context and original-clock Policy D comparison.
- Lesson — An indicator can separate observed underlying risk without separating modeled option outcomes. Check Put and Call independently, preserve shared-path dependence, and compare pricing scenarios on the same assessable sample.
- Evidence — [MR009 findings and uncertainty](studies/MR009-market-context/report.md).
- Limits — Archived availability is an accepted exploratory assumption. Broad and tightly matched references have different common support. Gamma sign and levels lack verified collection provenance.

## 2026-12-05 — From raw opportunity labels to chronological admission

- Context — MR010 fixed Call signal experiments.
- Lesson — Raw favorable precision, observed directional risk and chronological expectancy can disagree. Compare fixed books on the full schedule and examine their common active days. A lower trade count can improve aggregate P&L through date selection even when performance on jointly active dates falls.
- Evidence — [MR010 results](studies/MR010-market-context-signals/report.md).
- Limits — Opened exploratory dates, historical indicator convention and model-estimated option pricing.

## 2026-12-05 — Date selection and within-day timing

- Context — MR011 diagnosis of fixed Consolidation and E04.
- Lesson — Reconcile the full scheduled difference to mutually exclusive admission cohorts before interpreting expectancy. Random count matching and same-date reuse ask different questions, especially when clock-stratum support is thin. Record actual observation cutoffs and unresolved date bounds.
- Evidence — [MR011 results](studies/MR011-day-selection-entry-timing/report.md).
- Limits — Opened sessions, assumed archived indicator availability and modeled option outcomes.

## 2026-12-05 — Observation scope and validation power

- Context — MR012 froze two archived research candidates and their proposed future observation protocol.
- Lesson — Use paired day-to-day variance and calendar denominators in power planning. Hundreds of scheduled sessions can yield useful coverage while leaving a practically important paired effect underpowered. Keep the distinction explicit before any enrollment.
- Evidence — [MR012 sample-size assessment](studies/MR012-candidate-freeze-readiness/sample-size.md).
- Limits — The planning estimate uses one opened archive and assumes future variability from that archive. No observation or validation cohort has started.

[MR013](studies/MR013-opening-range-breakout/report.md) showed why OR event clocks need their own reference populations. By the second outside close, only zero upper and one lower acceptance observation had an aligned caliper reference. Lower-side crude close-state associations also differed from first-break contrasts using exact candidate cells. Keep completeness, observation clocks, sustained states and transitions separate.

[MR014](studies/MR014-opening-range-market-states/report.md) showed that an outside-state advantage can reverse when same-session context is held comparable or when numerous overlapping candidates stop giving a session extra weight. Cross-date matches increased the number of pairs without equivalent control. Maintain date weighting, paired support and partial-range population boundaries in state studies.

[MR015](studies/MR015-daily-opportunity-structure-discovery/report.md) separated exact at-entry paths from hindsight windows and found that earliest, longest-window and oracle-P&L representatives summarize materially different preceding price paths. Preserve all ranks and session denominators. A 5-minute neighbor inside a retrospectively defined window measures historical persistence and cannot certify a causal timing rule.

## 2026-12-05 — MR016 displacement, confirmation and usable history

- Distinguish reduced additional directional risk from a predicted reversal. The registered Put displacement effect weakened on tighter comparisons, and directionally decelerating observations produced no incremental reduction. [Observed-market findings](studies/MR016-directional-displacement-exhaustion/market-findings.md)
- Match the feature support with the trading clock. Neither trailing 30-minute return nor the 15-minute RSI6 change is supported on the first decision, while the 15-minute price comparison preserves every decision. RVOL requires an independent prior-date warm-up. [Feature definitions](studies/MR016-directional-displacement-exhaustion/feature-dictionary.md)

## 2026-12-05 — MR017 candidate-level evidence and chronological admission

- Separate relative improvement from positive absolute payoff. E01 improved later admissions on dates shared with A, while unresolved schedule bounds, weaker results against the clock/range reference and unfavorable payoff asymmetry limited progression. [MR017 report](studies/MR017-put-displacement-chronological/report.md)
- Use the exact spread-specific candidate ID for matched comparisons across pricing scenarios and a common available-at timestamp to compare admissions across spreads. Authenticate the entry quote projection separately from the payoff evaluation. [Reproduction record](studies/MR017-put-displacement-chronological/verification.md)

## 2026-12-05 — MR018 payoff and exit attribution

- Verify the original trigger's credit basis before attributing stop losses. Bind the original raw mark digest and separate embedded slippage from explicit fees and threshold excess. [MR018 accounting basis](studies/MR018-put-timing-payoff-diagnosis/accounting-basis.md)
- Same-entry spread comparisons keep the entry and underlying path fixed while preserving each spread's archived exit and unresolved state. [MR018 report](studies/MR018-put-timing-payoff-diagnosis/report.md)
- An outcome-selected later opportunity can illustrate a timing problem. Changes to an entry rule need a causal, separately authorized design and a population that includes both missed and captured dates. [MR018 negative findings](studies/MR018-put-timing-payoff-diagnosis/negative-findings.md)

## 2026-12-06 — MR019 practical geometry and observed strike clearance

- Floor Puts and ceil Calls at the required actual buffer before quoting. Freeze the Baseline strike once, then compare the exact same legs under Conservative. [MR019 construction](studies/MR019-practical-credit-construction/specification.md)
- Practical payoff comparisons depend on feasibility selection and date weights. Keep infeasible, unresolved and assessable outcomes distinct. A smaller credit-based stop reduces the planned loss amount while the width-minus-credit risk can increase. [MR019 report](studies/MR019-practical-credit-construction/report.md)

## 2026-12-06 — MR019-S01 exact strike and risk support

- Authenticate the original outer strike limit when extending the grid inward. An exact superset keeps existing feasible selections and target proximity. The observed change came entirely from new position availability. [Selection freeze](studies/MR019-S01-unconstrained-target-credit/selection-freeze.json)
- A shorter absolute buffer can coincide with a larger ratio to trailing range. Keep absolute underlying movement, position-relative risk and modeled stops distinct. [Report](studies/MR019-S01-unconstrained-target-credit/report.md)

## 2026-12-06 — MR020 matched adverse risk

- Exact same-timestamp SPX exposures share a path. Keep absolute adverse movement, strike-relative buffers and modeled opportunity outcomes distinct. [Report](studies/MR020-adverse-movement-risk-discovery/report.md)
- Preserve matched date support and the uncertainty gates when a sparse pattern yields a large point estimate. [Frozen market findings](studies/MR020-adverse-movement-risk-discovery/market-findings.md)

## 2026-12-06 — MR021 first-feasible location

- A location condition can retain a Time-only price-risk advantage while losing practical separation against a causal clock/range reference. Report calendar contribution and within-date timing separately. [MR021](studies/MR021-session-location-chronological/report.md)
- Retain the gap between location knownness and common trailing-range eligibility. Hindsight opportunity capture can fall sharply after imposing one admission per date. [MR021](studies/MR021-session-location-chronological/report.md)

## 2026-12-06 — MR022 conditional momentum

- Pooled market marks and equal-date comparisons can differ in direction. Preserve both alongside support and reference reuse. [MR022 report](studies/MR022-conditional-momentum-exhaustion/report.md)
- First-feasible admitted trades and within-quarter conditional market marks are different populations. Hindsight-selected later favorable marks showed larger recent extreme expansion even when their later risk was lower. [MR022 evidence](studies/MR022-conditional-momentum-exhaustion/evidence-register.md)

## 2026-12-06 ? MR023 risk decomposition and observation alignment

- Separate the future extension beyond an observable extreme from the amount of adverse travel back toward that extreme. The second component can be smaller than the anchor distance.
- Reusing identical future bars leaves the effect of entry and extreme anchors in the comparison. Matched later favorable marks remain hindsight-conditioned. [MR023 report](studies/MR023-price-movement-development/report.md)

## 2026-12-06 — MR024 candidate-to-chronological conversion

- Relative same-date timing can improve while absolute expectancy is negative and omitted reference-only dates reduce the schedule advantage.
- Lower observed directional excursion can coexist with weak modeled option economics. Separate fixed-horizon risk from actual holding paths, stop behavior and the effect of pricing stress. [MR024 report](studies/MR024-call-displacement-chronological/report.md)

## 2026-12-06 — MR025 competing stops and modeled threshold sensitivity

- Keep the available-at SPX path, actual holding interval, archival price model and scenario credit-linked stop threshold distinct. A stop can occur with much of its geometric buffer intact.
- Estimate stop incidence only among positions at risk and retain competing target and deadline exits. Post-stop recovery and an earlier modeled stop can both be true on a price path. [MR025 report](studies/MR025-post-entry-risk-evolution/report.md)

## 2026-12-06 — MR026 same-mark arithmetic and competing events

- Additive stop-margin input effects can interact when discrete thresholds and competing targets determine the first exit.
- Original scenario exits can truncate the comparison clock before a synthetic exit. Preserve known early events and quantify the remaining identification width. [MR026 report](studies/MR026-pricing-stop-sensitivity/report.md)
