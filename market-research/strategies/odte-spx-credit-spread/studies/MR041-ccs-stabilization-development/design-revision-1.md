# MR041 — CCS Stabilization Development Study
## Research Design Revision 1 — DRAFT for final human approval

This revision clarifies [Revision 0](design.md). The research owner approved the fresh-onset polarity contrast in principle. CCS Stabilization is the separate human planning priority. [MR040 closure record](../MR040-archived-opportunity-pattern-prioritization/closure-preparation.md)

### Fresh onset

Use the exact inherited completed-bar Stabilization definition. A fresh onset is a supported TRUE mark immediately after a supported FALSE mark on the same session's exact five-minute grid, with both observations available by the onset clock. The first observed TRUE after unavailable history, a gap or a boundary is left-censored. It remains descriptive until an observed FALSE resets the sequence and a new TRUE qualifies. A polarity change during an uninterrupted TRUE run is a descriptive transition. Primary polarity is the sign of the inherited prior 25-minute move at onset. Later persistence, apparent confirmation, an eventual opportunity or later risk cannot create an onset or change its polarity.

### Exact matching

Use one reference per upward-prior onset, chosen from downward-prior fresh onsets on the same date and in the same fixed morning segment. The inherited segment boundaries are 10:00, 10:15, 10:30, 10:45, 11:00, 11:30 and 12:00 ET, left-inclusive and right-exclusive. Preserve the completed-bar available-at convention and the 10:00–12:00 morning scope.

| Variable | Inclusive maximum absolute difference |
| --- | ---: |
| Current observed Session Location | 0.10 |
| Trailing 15-minute SPX OHLC range | 5.00 SPX points |
| Trailing 30-minute SPX OHLC range | 5.00 SPX points |
| Magnitude of the inherited prior 25-minute move | 5.00 basis points |

For the last caliper, take the difference between the magnitudes of the two signed 25-minute moves ending five minutes before each onset. Preserve direction as the contrast. All matching inputs must be known at their respective anchors. Minimize the sum of the four absolute gaps divided by their calipers. Break ties by the smaller absolute available-at time gap, earlier reference available-at, then lexicographically earlier exact reference key. Reference reuse is allowed and audited. Report compatible references, unmatched reasons, balance and reference reuse.

Select and freeze pairs before opening future outcomes. Stop the comparison before outcome attachment if fewer than 50 pairs or 30 distinct dates can qualify even with complete future paths. Once paired, retain identities when outcomes are missing. Require at least 50 fully supported pairs on 30 distinct dates for the primary analysis. Keep thresholds, calipers and comparators fixed after inspecting either support or outcomes.

### Risk and interpretation

The signed primary estimate is **upward-prior minus downward-prior CCS SLR probability**, averaged within date and then equally across supporting dates. A positive estimate means upward-prior onsets showed more SLR and hence less subsequent upward risk by this definition. Run the one proposed two-sided comparison with a nominal 95% percentile interval using the inherited 2,000 circular five-session date-block draws over all 148 scheduled slots.

Use exact MR028 upward adverse excursions relative to the onset close. The inclusive limits are 5, 10, 15 and 20 SPX points at 15, 30, 60 and 120 minutes. Inherit entry-anchor exclusion, completed-bar continuity and partial-known failure semantics. Require all four horizons for both members of each primary pair.

Report absolute risk for each polarity on the supported onset population and on common matched support. Show SLR rates and denominators, all four adverse-excursion distributions, delayed expansion, incremental peak increases, 60/120-minute p95 and the strict 120-minute above-30-point rate. Report paired differences for those diagnostics with applicable common support. Show support and effects across April–June, July–September and October–November, with incomplete opening history and reference reuse visible. Persistence, first observable invalidation and opportunity recognition timing stay descriptive. Censor on interrupted observation and never re-anchor the primary outcomes at a later mark.

- **Supported exploratory polarity separation.** Both support floors pass, the absolute SLR effect is at least 10 pp, the nominal 95% interval excludes zero, and integrity checks pass. Report the observed sign and any tail or chronological conflicts.
- **Inconclusive polarity separation.** With sufficient support, either effect reference is missed. If the entire interval lies inside +/-10 pp, report that the matched sample rules out a practically material difference at the nominal interval level. Otherwise report the remaining uncertainty.
- **Insufficient comparable support.** Either support floor fails, before or after outcome attachment. Preserve the causal census and the specific coverage limitation.
- **Descriptive group risk.** Report each group's risk on its own supported observations separately from the matched polarity verdict. A failed contrast leaves other Stabilization mechanisms open to separate review.

Stop on unexplained source, clock, scope, matching or reproduction failure. No reference may be replaced after outcome attachment. Any confirmation, invalidation or strategy-development follow-up needs separate human authorization.

### Final review

Approve the exact matching and tie-break contract, stopping and acceptance criteria, and descriptive role of tail and stability findings. Separately authorize implementation, scoped historical access and execution. No outcome files were reopened for this revision. MR041 remains SPX-only and market-only. MR039's confirmation boundary remains separate.
