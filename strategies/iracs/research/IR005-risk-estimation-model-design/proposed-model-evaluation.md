# Proposed model evaluation

**PROPOSED — NOT IMPLEMENTED. NOT EMPIRICALLY VALIDATED.**

Input to the IR009 validation protocol. No acceptance threshold is set here.

## Populations

| Population | Unit | Definition |
|---|---|---|
| Full | clock | the authorized calendar |
| Feature-supported | clock, per model | current inputs available |
| Label-supported | side-clock | realized 15–120 minute labels COMPLETE |
| Estimation-supported | clock, per model | `ESTIMATED` |
| **Common comparison** | side-clock | REF, R0, R1, R2 all `ESTIMATED` with SHARED pool, and labels complete |
| **Model-specific** | side-clock | one model `ESTIMATED` with OWN pool, and labels complete |

View A (common) isolates the effect of features. View B shows how often each model can answer. Scores from different
populations are not compared. The common population is defined by availability and comparability, never by
performance; it excludes 10:00 and leans towards ordinary days, because unusual days are those without comparable
history. Early-close sessions are not scored. Nothing is conditioned on option pricing.

Historical warm-up (sessions) and intraday lookback (bars) are reported separately.

## Metrics

With realized `y` and estimate `q̂` at level α, in bp, and again in current-anchor points:

| Metric | Definition | Role |
|---|---|---|
| Pinball loss | `max(α·(y − q̂), (α − 1)·(y − q̂))` | **primary candidate**: one proper score for a quantile |
| Coverage | share with `y ≤ q̂`, and with `y < q̂` | calibration; reported both ways because of ties at 0 |
| Exceedance magnitude | mean `y − q̂` where `y > q̂` | how bad the misses are |
| Tail underestimation | P90 exceedance share minus 0.10, with its magnitude | one-sided risk guard |
| Prediction coverage | `ESTIMATED` / eligible scheduled | mandatory beside every score |
| Temporal stability | the above by month and by chronological third | detects a single-period result |
| Directional separation | agreement of the sign of `q̂_PCS − q̂_CCS` with that of `y_PCS − y_CCS`, ties excluded | whether sides are told apart |

## Aggregation

- **The date is the unit.** Average over a date's clocks first, then over dates (equal-date). Pooled clock figures are
  shown only beside these.
- The 24 clocks of a day overlap, and 120-minute paths overlap heavily; they are not independent observations.
- Comparisons are paired: per date, mean loss difference over the common clocks.
- Dates are serially dependent, so resampling should use blocks of consecutive dates (MR028 used 5-session blocks).

## Comparisons

R0 vs REF, R1 vs R0, R2 vs R1, each per side, horizon and level (P80 and P90 proposed as primary). With 4 horizons,
2 sides and 2 levels there are 16 cells per comparison, so IR009 must name one primary summary per comparison in
advance (candidate: mean over cells of the ratio of losses) and handle multiplicity.

## Progression and negative results

| If | Then |
|---|---|
| R0 does not meaningfully improve on REF | reconsider the basic representation |
| R1 does not improve on R0 | drop location and displacement, whatever MR028 associated with them |
| R2 does not improve on R1 | do not adopt behaviour inputs |

No automatic move to a larger model. An improvement bought with lower prediction coverage is not usefulness. Negative
and insufficient-support results are recorded and kept. Association, predictive accuracy, trade selection and economic
advantage are four claims; this study can address only the second.

## Independence

All 148 sessions were opened by earlier research, and the R1 inputs were chosen knowing MR028 results on those same
sessions. A walk-forward split removes look-ahead inside the estimator, not this prior knowledge. The study can reject
a model; it cannot independently confirm one.

NSLR probability calibration and the Brier score belong to IR006 and IR009.
