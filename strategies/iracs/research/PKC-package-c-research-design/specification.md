# Package C — specification

**PROPOSED.** Authorized 2026-12-09 on `strategy/iracs` after IR010 and IR010-D02 were accepted and closed. All official IR010 verdicts and exploratory findings are preserved unchanged.

## Starting position (from accepted evidence)

| Fact | Source |
|---|---|
| R0 beat REF: PRIMARY B / 1.00 +7.20 % (76 dates, 1,535 clocks, block-5 bound [+3.73 %, +10.78 %]); PASS in all four conditions | [IR010](../IR010-risk-prediction-validation/report.md) |
| R1 vs R0 INCONCLUSIVE; R2 vs R1 FAIL (no practical benefit) | IR010 |
| REF-ALL beat REF descriptively (−2.81 % for REF vs REF-ALL); R0 beat REF-ALL descriptively (+3.49 % pairwise, +4.55 % all-model), no inference | [IR010-D02](../IR010-risk-prediction-validation/ir010-d02-report.md) |
| P90 coverage ADEQUATE in every primary aggregate (R0 90.68 %) | IR010 |
| P90 directional agreement about 49–52 % | IR010 |
| Mapped ADR and NSLR defined, limits and gates PROPOSED, not frozen | [IR006](../IR006-adr-nslr-specification/README.md) |
| Candidate geometry (1.10 short-leg, width 10) PROPOSED, pricer unchanged | [IR003](../IR003-pricing-construction/README.md), [IR004](../IR004-risk-label-architecture/README.md) |

## Leading candidate

**R0 PRIMARY B / 1.00** (IRACS-DATA-0.2, 60 / 30 / 30, limit 1.00) is the leading *research* candidate, not an approved production model. REF (30 most recent same-clock dates) and REF-ALL (all prior dates) remain references. R1 and R2 are not redesigned or tuned. DELAY5 R0 is the only registered sensitivity condition; B / 1.25 and B / 0.75 are not re-run unless the owner asks (D-C7).

## Scope

1. **ADR predictive validation**: does R0's advantage survive normalization by candidate strike distance?
2. **NSLR calibration**: do joint-path NSLR values match realized pass frequency under the proposed limit vector?
3. **Risk discrimination**: does NSLR separate candidates that stay within limits from those that do not?
4. **Support requirements**: what must be available before each of these can be evaluated.
5. **Candidate spread geometry**: validity, strike distance, credit structure and pricer dependence, before and separately from any outcome.

## Out of scope (deferred)

Feature attribution, parameter tuning, R1 and R2 redesign; direction selection (IR011); admission gate and threshold (IR011); minimum credit and premium deviation (IR011/IR012); lifecycle, profit and loss, costs, stops, targets and backtests (IR013/IR014); production decisions.

## Magnitude and direction stay separate

IR010 supports calibrated magnitude estimates per side. Its directional agreement (about 49–52 %) gives no basis to choose PCS or CCS. Package C therefore:

- evaluates PCS and CCS separately, never as a difference, ratio, rank or choice between them;
- reports no cross-side comparison of ADR or NSLR, because the pricer's put skew and absent call skew make strike distance differ by side for reasons unrelated to risk;
- treats any side preference as a separate component with its own objective, population and uncertainty method, to be designed under IR011.

## Boundaries of this task

Allowed: reading IRACS specifications, reports and the published IR010 evidence; design; IRACS documentation. Not done and not allowed: raw data, archived values, historical MAE, forecasts, pricing, ADR/NSLR computation, evaluation, implementation, backtests, protected data. Track A, Track B and `main` untouched. All 148 dates are development-exposed, so nothing in Package C can be independent confirmation.
