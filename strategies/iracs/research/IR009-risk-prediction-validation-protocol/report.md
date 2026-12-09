# IR009 report

**READY_FOR_REVIEW. PROPOSED — NOT IMPLEMENTED, NOT EXECUTED.** Design only, from reviewed commit `a60b4e316b4dc7c3310540f6e593d74f54d16726` on `strategy/iracs`. No data, outcome or prediction was produced.

## Summary

IR009-S01 is accepted and closed: **technical estimator feasibility PASS, predictive performance NOT ASSESSED**. The protocol below tests, under B / 1.00, whether R0, R1 and R2 each estimate directional adverse movement better than the model before them, using one preregistered primary number per comparison. The likely honest outcome is INCONCLUSIVE for at least one comparison, because roughly 79 dates with serial dependence give wide intervals. That outcome is defined as not-success and leads to retaining the simpler model.

## Proposed primary estimand

For comparison A against B: the equal-date mean, across counted dates, of the average fractional reduction in pinball loss across 16 cells (2 sides × 4 horizons × P80/P90), each cell normalized by the reference's mean loss in that cell, in basis points. Within a date, clocks are averaged first. Confidence from a moving-block date bootstrap, Bonferroni over the three primary comparisons. Details: [protocol §2–3](validation-protocol.md).

## Acceptance (summary)

PASS needs a statistical bound above zero, a point improvement of at least 2 %, the same sign in points, in both July–September and October–November, on the all-model common population and with block length 10, and no tail understatement. FAIL means credible harm or an excluded practical benefit. Everything else, including too little support, is INCONCLUSIVE. Details: [criteria](statistical-acceptance-criteria.md).

## Independent review of the census

I re-derived what the published numbers permit, without opening data.

1. **Arithmetic is consistent.** For each model, 3,552 minus supported clocks equals the sum of UNKNOWN reasons (REF 1,550; R0 2,003; R1 2,088; R2 2,121). The all-model set (1,295) is no larger than any pairwise set. R0/REF equals R0's own support (1,549) because REF supports a superset.
2. **April–June zero support is mechanical.** The calendar has 57 April–June dates, and the 61st date is 2026-07-07, the first OWN date with 60 prior dates; the census reports exactly that date. OWN REF supports 88 dates = 148 − 60, so it is limited only by the pool floor. SHARED starts on 2026-07-14 (65th date) because it also needs R2-qualified candidates. This is a historical-pool limit, not evidence about market regimes.
3. **R1 vs R2.** Same 80 dates; R2 has 33 fewer clocks, exactly the excess of insufficient-comparable-date outcomes (385 vs 352); feature unavailability is identical (475). Both models are preserved.
4. **Period and cohort.** July–September has 54 common dates (ALL, 851 clocks) and October–November 25 (444). The census did not publish cohort × period, so opening-history cohort differences are confounded with chronology and are not interpreted.
5. **What the census cannot say.** The floor (30 dates, both late periods) is a feasibility test, not a precision test. About 25 October–November dates is thin for a temporal-stability claim. The census used only IRACS-DATA-0.2; **DELAY5 support is unmeasured.**
6. **Selection effect.** Common populations contain clocks with enough comparable history. Results apply to those clocks only, and availability is reported beside every score.
7. **Incomplete paths.** 8 of 3,552 clocks (all July–September) lack complete primary labels; they are excluded from scoring and bounded, never imputed.

## Decisions for the owner

| ID | Decision | Recommendation |
|---|---|---|
| D1 | Practical threshold δ | 2 % of pinball loss [P]; a judgment, fixed before outcomes |
| D2 | Minimum 6 common clocks per counted date | adopt; all-dates variant as a sensitivity |
| D3 | Bonferroni over C1–C3 with block length 5 (10 as a sensitivity) | adopt |
| D4 | Minimum support 60 dates, 20 per late period | adopt |
| D5 | Value-free DELAY5 support census before S3 | recommend; it needs its own authorization, and IR010's DELAY5 run depends on it |
| D6 | Sensitivities: S1 B / 1.25, S2 B / 0.75, S3 DELAY5 essential; A / 1.25 deferred | adopt |
| D7 | PASS requires no P90 tail understatement (UNDERSTATED status) | adopt |
| D8 | Whether Package B is built before or after D5 | owner; no Package B work is authorized |

## Limitations

The protocol is untested on data. Its thresholds are proposals. Intervals will be wide. Nothing here is independent confirmation. The statistical parameters cannot be tuned after outcomes are opened.

## Next

Owner review of IR009. Package B: NOT AUTHORIZED. IR010: NOT AUTHORIZED. Track B preservation is separate and still outstanding.
