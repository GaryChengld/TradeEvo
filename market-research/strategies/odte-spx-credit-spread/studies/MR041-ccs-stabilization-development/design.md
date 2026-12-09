# MR041 — CCS Stabilization Development Study
## Research Design Revision 0 — DRAFT

The research owner assigned CCS Stabilization first priority for exploratory planning. The official MR040 recommendation remains NONE. CCS Pullback stays next in the planning queue. [MR040 closure preparation](../MR040-archived-opportunity-pattern-prioritization/closure-preparation.md)

## First research question

At the first causally observable CCS Stabilization mark, does stabilization after an upward move correspond to a different probability of Sustained Low Risk than stabilization after a comparably sized downward move?

This single two-sided contrast tests whether the direction of the move into a newly observable pause helps explain subsequent upward risk. Either sign is plausible. A result can motivate research into pause or exhaustion mechanisms. It cannot diagnose either mechanism by itself.

## Proposed population and recognition

If separately authorized, reuse the exact 148 exposed SPX mornings, completed-bar availability contract and inherited MR006 Stabilization definition. It requires a prior 25-minute move of at least 10 bp in magnitude ending five minutes before the mark, followed by a five-minute move below 5 bp in absolute magnitude. Use the original normalization and unchanged thresholds. Use all supported Call-side market observations regardless of option feasibility.

Anchor each comparison at the first true mark immediately following a supported false mark. Record the known prior-move sign at that anchor. A session boundary, gap or prior unknown leaves onset censored and excludes it from the primary comparison. An uninterrupted run with a polarity change does not create a fresh Stabilization onset. Require no future persistence. Use the earliest later supported false mark to describe observed invalidation. A missing or unavailable observation censors persistence. Report episode duration and recognition relative to existing MR028 SLR window onset descriptively, including exact overlap and recognition after expiration. Never move the decision clock back to an earlier event or use later duration to qualify a mark.

## Comparison and endpoints

- Match upward-prior onsets to downward-prior onsets within the same date and inherited morning segment. Propose inclusive calipers of 0.10 observed Session Location, 5 SPX points each for trailing 15- and 30-minute ranges, and 5 bp for the difference in absolute prior 25-minute displacement. Minimize the sum of scaled gaps, then clock distance and earlier reference time. Audit reference reuse and balance. Fix pairs before reading future risk and keep the pair IDs through missingness. Location serves as a continuous balance variable.
- Primary outcome is post-up minus post-down equal-date SLR probability on complete paired 15/30/60/120-minute market paths. Reuse exact MR028 limits and anchor handling. Use a two-sided nominal 95% interval and inherited 2,000 circular five-session date-block draws. Report delayed expansion, incremental adverse expansion and longer-horizon tails descriptively. Use no supporting indicators.
- Propose a minimum of 50 supported pairs on 30 dates and a 10 pp absolute point-estimate reference alongside an interval excluding zero. Check the causal overlap ceiling first. If support is inadequate, retain the finding without changing the onset or calipers. Report period and opening-history support, unknown onset exclusions and exact pair counts. Wide intervals or contradictory tails limit any follow-up recommendation. Reused sessions keep the result exploratory.

## Duplication and scope

- [MR006](../MR006-opportunity-formation/report.md) defined the tag and studied missed opportunities and timed confirmation. [MR015](../MR015-daily-opportunity-structure-discovery/report.md) reported stabilization at window starts and polarity-conditioned candidate outcomes. [MR040](../MR040-archived-opportunity-pattern-prioritization/report.md) reported polarity-specific attribution. None of those documented comparisons is the proposed matched, market-only contrast between opposite prior moves at fresh Stabilization onset.
- [MR016](../MR016-directional-displacement-exhaustion/market-findings.md) found no supported reduction from continued deceleration under its registered contrast. [MR023](../MR023-price-movement-development/report.md) found limited incremental support for Location-based event ordering and episode development. [MR029](../MR029-call-location-slr-opportunity-formation/report.md) documented survivor selection and insufficient support for a fixed later anchor. Keep those verdicts. Persistence and invalidation remain descriptive, without a new age or confirmation trigger.

## Decisions for review

1. Approve the fresh-onset polarity contrast and confirm the proposed causal treatment of gaps and uninterrupted polarity changes.
2. Approve matching calipers, support floors and practical effect reference. Exact common support is unmeasured.
3. Decide what evidence could justify a subsequent study of causal confirmation or invalidation. Any such study, independent confirmation or Track A development needs separate approval.

Design only. Implementation, execution, new data access, pricing and backtesting remain outside this authorization. Keep MR039's condition, cohort and custody boundary separate.
