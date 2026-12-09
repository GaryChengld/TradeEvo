# Research plan

## Current allocation

The owner paused broad pattern-specific development after MR040 through MR043. Prioritize separately authorized questions tied to a specific Track A development or diagnosis need. The research owner reviewed and accepted the handoff. Track B remains independent and on standby pending explicit authorization for a targeted request. The study history and verdicts below retain their original scopes. [Track B research handoff](findings/track-b-research-handoff.md).

## Phase 1 — Retrospective trading opportunity discovery

[MR001](studies/MR001-opportunity-discovery/README.md) replaces the earlier daily-analysis direction. Scan both put and call credit spreads at supported historical entry times. Use the existing calculator and contemporaneous valuation inputs. Preserve the full candidate universe and characterize when favorable or unfavorable windows occurred. Full-session hindsight applies to outcome evaluation and descriptive selection.

Phase 1 proceeds through a scoped inventory, implementation, synthetic tests, representative sample-day validation, then a batch scan and review. Use the results as exploratory observations and model estimates. Keep Track A's strategy rules, calculator, and holdout ownership intact. Phase 2 requires separate instructions.

## Morning opportunity analysis

[MR002](studies/MR002-morning-opportunity-analysis/README.md) audits the existing timeline and compares morning opportunities against afternoon and full-session coverage. Test prescribed exit deadlines and pricing robustness while preserving the full opportunity dataset. Report the evidence for prioritizing morning market behavior in a separately authorized follow-up.

[MR002-S01](studies/MR002-morning-opportunity-analysis/MR002-S01/report.md) supports using post-Opening Range opportunities as the primary population for a separately authorized MR003.

## Phase 2 feature analysis

[MR003](studies/MR003-post-opening-range-features/report.md) completed the requested descriptive research on frozen MR002-S01 labels and completed-bar causal features. It compared the full population, matched unfavorable entries, and session-level Opening Range context without changing entry or exit criteria.

The [candidate MR004 hypotheses](studies/MR003-post-opening-range-features/hypotheses.md) preserve supporting and contradictory evidence. Follow-up scope, input access, and execution require separate instructions.

## Phase 2 price action patterns

[MR004](studies/MR004-price-action-pattern-discovery/report.md) completed price-clock sensitivity, full-population price patterns, dynamic Opening Range, risk and matching robustness on the frozen opened sample. Its proposed comparisons are call consolidation prevalence and put continuation as a low-prevalence comparison. Proceed with a subsequent study only under separate instructions.

## Phase 2 chronological signal experiments

[MR005](studies/MR005-market-pattern-signals/report.md) evaluated call consolidation, put symmetry, put continuation and delayed call entries under a frozen design. Only the put-continuation low-prevalence hypothesis met its preregistered evidence gates. Further study and independent validation require separate instructions. The holdout remains sealed.

## Phase 2 signal failure diagnosis

[MR006](studies/MR006-opportunity-formation/report.md) reconciled the MR005 opportunity funnel, examined causal market structure and setup-to-confirmation transitions, and decomposed hypothetical pricing stress. It proposes precise market-only and setup-context comparisons for separate preregistration. The existing holdout remains sealed.

## Phase 2 exit policy evaluation

[MR006-S01](studies/MR006-S01-realistic-exit-policy/report.md) evaluated the user-defined 15:00 policy against the original and intermediate controls. Future separately authorized option-based studies can use the user-defined primary policy with historical comparators and both pricing clocks. The holdout remains sealed and MR007 awaits separate instructions.

## Phase 2 underlying market behavior

[MR007](studies/MR007-underlying-market-behavior/report.md) completed the SPX-only risk analysis before joining policy outcomes. Future separately authorized option studies use `credit70-stop100-deadline1500` under the frozen 70% gross target, strict greater-than-100% gross loss stop, unlimited hold and 15:00 ET liquidation. Keep the original A and 75% legacy comparisons. The holdout remains sealed.

## Research consolidation and market-context readiness

[MR008](studies/MR008-context-data-readiness/README.md) pauses further price-pattern mining on the opened archive. That study identified verifiable per-symbol clocks and quote capture as prospective readiness work, subject to separate authorization. Preserve [Policy D, the one-trade primary evaluation and two-trade secondary evaluation](studies/MR008-context-data-readiness/parameters.md). The proposed validation cohort is future untouched data. Keep the existing holdout sealed.

## Phase 2 market context

[MR009](studies/MR009-market-context/README.md) applies the user-approved recorded-label availability assumption to ADD, TICK and VIX on the 148 opened sessions. It uses completed SPX bars, reports Gamma marker context separately, and compares observed price paths with frozen Policy D labels. Baseline pricing is primary and Conservative is the secondary stress. The 09:30 to 10:00 Opening Range, 10:00 to noon entry window, 10:00 to 11:00 core and one-trade primary cap stay in force. Defer MR008's proposed collection and calibration work. Further experiments require separate authorization.

## Phase 2 market context signal experiments

[MR010](studies/MR010-market-context-signals/report.md) tested five exact Call signal conditions against time-only, consolidation, agreement or VIX expansion. None cleared the advancement gates. The strongest follow-up question concerns whether E04's apparent gain comes from selecting different dates versus improving timing within comparable dates. That question and any independent test require separate authorization. The VIX contraction result is directional SPX risk evidence. Preserve the holdout, Policy D, market clock assumptions and earlier verdicts.

## Phase 2 day selection and entry timing

[MR011](studies/MR011-day-selection-entry-timing/report.md) decomposed E04's modeled advantage, reproduced the exact MR010 books, and found that the aggregate gain came from omitted B-only days. Count-matched comparisons favored E04 descriptively, with insufficient exact clock support. No early-day feature passed the advancement criteria. Preserve the frozen signal, prior verdicts and the holdout. Additional exploratory study, if separately authorized, should keep B/E04 definitions fixed and address clock support and episode development on untouched observations.

## Candidate freeze and validation readiness

[MR012](studies/MR012-candidate-freeze-readiness/README.md) freezes C01 Call Consolidation and C02 Call Consolidation plus ADD Divergence with unchanged Policy D. The fixed future protocol covers 500 scheduled full sessions for model-based observation only, with no interim performance decisions. [Historical power planning](studies/MR012-candidate-freeze-readiness/sample-size.md) shows that confirmatory power for the $15 per-scheduled-session effect requires substantially more data under historical variability. The [late-morning diagnostic](studies/MR012-candidate-freeze-readiness/late-morning.md) has separate support gates. Await separate authorization for any enrollment or outcome access.

[MR013](studies/MR013-opening-range-breakout/report.md) completed the Opening Range behavior question from the independent backlog. Retain negative first-break comparisons and retest sensitivity as descriptive to-do items for possible replication with sufficient complete-range, same-clock controls. C01 and C02 remain frozen and their 500-session observation awaits separate authorization. No additional experiment is active.

[MR014](studies/MR014-opening-range-market-states/report.md) completed the observational extension on OR states and transitions. Retain the raw-versus-matched directional-risk reversal as an independently scoped replication question that needs complete Opening Ranges and adequate same-clock support. Neither the candidate observation nor a new trial is authorized.

[MR015](studies/MR015-daily-opportunity-structure-discovery/report.md) completed daily opportunity structure discovery. Retain one bounded hypothesis for a separately authorized MR016, with side-specific signed trailing 30-minute return, equal-date controls, and the unchanged Policy D framework. Preserve all prior candidates and stop before chronological testing or independent validation.

[MR016](studies/MR016-directional-displacement-exhaustion/report.md) assessed observable direction, deceleration, RSI and SPY relative volume before linking Policy D. Carry forward the distinction between a medium-horizon risk association and an exhaustion trigger. Preserve the two registered exploratory candidates. Any chronological experiment or new cohort requires separate authorization.

[MR017](studies/MR017-put-displacement-chronological/report.md) completed the authorized first-origin Put test. Retain its shared-date timing benefit against Time-only and its negative absolute and mixed reference sensitivity results. [MR018](studies/MR018-put-timing-payoff-diagnosis/report.md) completed that diagnostic. The proposed next study would use separately authorized dense quote observations around unchanged Policy D stop events to investigate debit jumps and observation cadence. [Scope and failure criteria](studies/MR018-put-timing-payoff-diagnosis/mechanism-register.md)

[MR019](studies/MR019-practical-credit-construction/report.md) assessed the practical 30-point buffer and 1.00–1.20 adjusted credit on the opened archive. The 10-point width meets the historical foundation gates as a proposed configuration, and 5-point feasibility is sparse. The follow-up proposal concerns the price-sensitive stop lifecycle at unchanged practical entries, subject to separate authorization.

[MR019-S01](studies/MR019-S01-unconstrained-target-credit/report.md) proposes dynamic strictly OTM PCV2 at the user's confirmed 10-point width and existing adjusted credit band. The recommended future research question concerns rapid adverse SPX movement relative to the actual selected buffer, with the fixed PCV2 admission record. The quote-backed stop observation remains a separate backlog item.

[MR020](studies/MR020-adverse-movement-risk-discovery/report.md) records PCV2 as the accepted configuration for subsequent Track B studies and proposes a narrow observable session-location comparison subject to separate authorization.

[MR021](studies/MR021-session-location-chronological/report.md) completed the separately authorized location experiment. The next proposed research question concerns new-low continuation within Put lower-quarter episodes. It requires separate authorization.

[MR022](studies/MR022-conditional-momentum-exhaustion/report.md) completed the conditional momentum discovery stage. No condition advances to a chronological book. [MR023 report](studies/MR023-price-movement-development/report.md) completed the authorized ordering diagnostic and closes Location + Momentum. [MR024 report](studies/MR024-call-displacement-chronological/report.md) completed the separately authorized chronological PCV2 test. E01 is V03 and no new admission condition advances. [MR025 report](studies/MR025-post-entry-risk-evolution/report.md) completed the authorized post-entry diagnostic. [MR026 report](studies/MR026-pricing-stop-sensitivity/report.md) completed the authorized archive-based isolation. The sole proposed follow-up is to evaluate whether independently authorized fixed-geometry valuation-path reconstruction would materially narrow lifecycle bounds.
