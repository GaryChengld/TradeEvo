# Validation protocol

**PROPOSED — NOT IMPLEMENTED, NOT EXECUTED.** `IRACS-VALIDATION-0.1`. Parameters marked **[O]** are owner-adopted, **[P]** are proposals for owner decision. Nothing may change after any outcome is opened (§9).

## 1. Populations

All counts below are published census values (B / 1.00, SHARED, clocks); none is an outcome.

| # | Population | Unit | Definition | Census size |
|---|---|---|---|---|
| P0 | Full scheduled | clock | 148 dates × 24 clocks (10:00–11:55) | 148 / 3,552 |
| P1 | Feature-supported | clock, per model | current causal inputs available | REF 3,552; R0 3,212; R1 3,077; R2 3,077 |
| P2 | Prediction-supported | clock, per model | `SUPPORTED` after pool and comparability gates | REF 84/2,002; REF-ALL 84/2,002; R0 79/1,549; R1 80/1,464; R2 80/1,431 (dates/clocks) |
| P3 | Complete realized label | clock | all eight primary labels (2 sides × 15/30/60/120) COMPLETE | 3,544 of 3,552 clocks (8 NOT_COMPLETE, all July–September) |
| P4 | Pairwise common | clock | both models in P2 **and** P3, identical (date, clock) | R0/REF 79/1,549; R1/R0 79/1,387; R2/R1 80/1,364 |
| P5 | All-model common | clock | all five models in P2 and P3 | 79/1,295 |

Rules. OWN availability (operational diagnostic) is reported beside scores but never scored across models. Early-close sessions are not scored. Common populations are defined by availability, never by performance or any current outcome. The estimator never sees current-session support or magnitudes. A model-comparison result applies only to P4/P5 clocks: those with enough comparable history, so it says little about unusual sessions. Prediction coverage (P2/P0) accompanies every score. An improvement bought with lower coverage is not usefulness.

## 2. Estimand

Key `κ = (date d, clock c, side s ∈ {PCS, CCS}, horizon h ∈ {15, 30, 60, 120})`, level `p ∈ {P50, P80, P90}` (`α = 0.5, 0.8, 0.9`). Realized `y` and estimate `q̂` are basis-point excursions `mae/S·10000` of the IR004 joint label at the anchor, as in IR005. The point-unit secondary uses `y_pts = mae` and `q̂_pts = q̂·S_now/10000`.

Pinball loss `ℓ_α(y, q̂) = max(α(y−q̂), (α−1)(y−q̂))`.

**Primary scoring levels are P80 and P90. P50 is calibration and descriptive only.** Only COMPLETE labels are scored (IR004); a PARTIAL value is never an exact outcome.

### Primary estimand, per comparison (new model A against reference model B)

1. **Common clocks.** `C_d` = P4 clocks of date d for the pair. A date counts only if `|C_d| ≥ 6` **[P]** (a quarter of the 24 clocks); smaller dates are listed and excluded, and the all-dates variant is a sensitivity. Let `D` be the counted dates.
2. **Within-date.** For each cell `g = (s, h, α)` (2 × 4 × 2 = 16 cells) `L^M_{d,g} = mean over c ∈ C_d of ℓ_α` for model M. Equal clock weight inside a date. Overlapping clocks and 120-minute paths are never treated as independent.
3. **Reference scale.** `Λ_g = mean over d ∈ D of L^B_{d,g}` (equal-date). If any `Λ_g = 0` the comparison is INCONCLUSIVE (DEGENERATE_REFERENCE) and the cell is reported. Zero losses at individual clocks or dates are legitimate (MAE ties at 0) and need no special treatment, because the denominator is a mean over dates rather than a per-date ratio.
4. **Date score.** `Z_d = (1/16) Σ_g (L^B_{d,g} − L^A_{d,g}) / Λ_g`. Equal weight on sides, horizons and levels (no weighting by magnitude).
5. **Primary estimand.** `θ(A | B) = mean over d ∈ D of Z_d`: the average fractional reduction in pinball loss relative to the reference, equal-date. Positive is better. θ is scale-free and unit-free.

The primary unit is bp. The point-unit analogue `θ_pts` is a consistency check, not an alternative primary.

### One primary summary per comparison

| ID | A | B | Role |
|---|---|---|---|
| C1 | R0 | REF | primary (family of three) |
| C2 | R1 | R0 | primary |
| C3 | R2 | R1 | primary |
| C4 | REF | REF-ALL | reference diagnostic, outside the family |

C2 and C3 compare whole matching models. Group weights are equal, so adding groups dilutes the weight of time and volatility (R0 2/3 volatility, R1 2/5, R2 2/8). C3 measures R2 as a complete model, not the isolated value of the added inputs. REF is a rolling 30-date same-clock reference, REF-ALL a long-history one, so C1 and C4 differ in window as well as in similarity.

## 3. Inference

- **Date as the unit, block resampling.** Order counted dates by session. Moving-block bootstrap, block length 5 (MR028 precedent) **[P]**, 10,000 resamples, in each resample recompute `Λ_g`. Report block length 10 as a sensitivity. Gaps in the authorized calendar (for example 2026-11-09 to 2026-11-23) are not bridged by weighting; session order is used.
- **Determinism.** The resample index stream is a counter-mode SHA-256 stream keyed by the protocol ID, comparison ID and a fixed seed, so an independent implementation reproduces identical resamples.
- **Multiplicity.** C1–C3 form one family, Bonferroni **[P]**: one-sided bounds at 98.33 % (α = 0.05/3). C4, secondary breakdowns, sensitivity runs and the temporal split are descriptive, with unadjusted 95 % intervals and no claim.
- **Minimum statistical support** (counted dates, not clocks): at least 60 in total and at least 20 in each of July–September and October–November **[P]**. A failed floor gives INCONCLUSIVE (INSUFFICIENT_SUPPORT), never PASS or FAIL. At B / 1.00 the census gives 79–80 dates in total and 25–26 in October–November, so the floors are met but with little margin; the sensitivities B / 0.75 (63 dates ALL) and any 0.75 or C profile can fail them.
- **Expected precision.** About 79 dates, with serial dependence, support roughly 15 independent blocks. The achievable confidence interval is probably wide, so INCONCLUSIVE is a likely outcome. That is a legitimate result and is not read as success.

## 4. Diagnostics reported for every model and comparison

Equal-date, with within-date means first; per side, horizon, level, month and chronological period; also the P4/P5 versions.

| Diagnostic | Definition |
|---|---|
| Coverage | share with `y ≤ q̂` (inclusive) and with `y < q̂` (strict), reported both. Compared exactly by cross-multiplication against the recorded rank-neighbour (`mae_cur·S_j ≤ mae_j·S_cur`), never through a rounded ratio; mismatches with the binary64 ordering are counted |
| Nominal reference | `rank/(n+1)` (0.516, 0.806, 0.903 at n = 30). It holds only for exchangeable continuous values and is not a guarantee. MAE ties at 0 inflate inclusive coverage |
| Exceedance magnitude | mean of `y − q̂` over `y > q̂`, in bp and as a fraction of `q̂`, with the exceedance count |
| Tail underestimation | P90 inclusive coverage deficit `0.90 − C₉₀` and the magnitude of the misses, also per horizon |
| Directional separation | share of clocks where `sign(q̂_PCS − q̂_CCS) = sign(y_PCS − y_CCS)`, ties excluded, with tie counts. Secondary, no gate |
| Temporal stability | θ and coverage by July–September, October–November and by month. April–June has no support (§6) |
| Incomplete paths | counts of COMPLETE, PARTIAL (proven exceedance if `observedMae > q̂`), UNKNOWN. Coverage bounds `[covered/N, (covered+unknown)/N]`, with proven partial failures counted as failures in both. No imputation |
| 15:45 path | separate diagnostic only, null unless all neighbours are complete to 15:45, never in a primary quantity |
| Unit check | θ and coverage in points, with sign agreement flagged |
| Prediction availability | P2/P0 and P2 ∩ P3 / P2 by model and period |

## 5. Sensitivity plan

Preregistered, fixed; no search. Sensitivities never replace the primary configuration. A sensitivity that disagrees with the primary result labels it CONFIGURATION-SENSITIVE; it never converts a primary FAIL or INCONCLUSIVE into a PASS.

| ID | Run | Status | Reason |
|---|---|---|---|
| S1 | B / 1.25 | **essential** | one-parameter change, same pool and k; 80 dates (ALL), 1,617 clocks; tests whether a looser similarity limit changes the decision |
| S2 | B / 0.75 | **essential** | tighter similarity; fewer supported dates (63 ALL, 677 clocks), so a precision test as well |
| S3 | B / 1.00 under **DELAY5** | **essential, separately identified** | VIX availability only. SPX anchor and timing and all underlying labels unchanged. Affects R0–R2, and SHARED pool membership through R2 qualification, so REF/REF-ALL change slightly. The census ran only under IRACS-DATA-0.2, so **DELAY5 support is unmeasured** and needs a value-free support census first (owner decision D5) |
| S4 | A / 1.25 | **deferred** | changes pool (40), k (40), minimum comparable dates (40) and the limit together, so differences cannot be attributed. Largest support (87 ALL). Run only if the owner wants a support-versus-precision reading after the primary result; labelled exploratory |
| S5 | analysis variants | free | block length 10; all dates (no 6-clock floor); points unit; ALL-model common population; Holm in place of Bonferroni reported. No new estimator run |

T12 (construction VIX under the delay) does not arise: the underlying study has no construction. It remains open for Package C.

## 6. Support interpretation from the census

April–June has zero common support in every model and family. This is a **historical-pool limitation, not a market-regime failure**: 57 scheduled April–June dates cannot supply 60 prior supported dates, and the 61st scheduled date (2026-07-07) is the first OWN date that can be supported. The census reports the same date (OWN REF first supported 2026-07-07, 88 supported dates = 148 − 60). SHARED first support is 2026-07-14, the 65th date, because SHARED also needs R2-qualified candidates. Report **July–September** (54 supported dates ALL; 851 clocks) and **October–November** (25 dates; 444 clocks) separately. The authorized October–November calendar has 30 dates and a gap between 2026-11-09 and 2026-11-23.

Opening-history cohorts (71 complete, 77 incomplete dates) are retained. The census did not publish a cohort-by-period table, so cohort differences are confounded with chronology (plausible, but not established by the published tables). Package B reports period × cohort descriptively; no cohort claim without that stratification.

R1 and R2 retain the same 80 supported dates; R2 has 33 fewer clocks (1,431 vs 1,464), exactly the excess of INSUFFICIENT_COMPARABLE_DATES (385 vs 352), with FEATURE_UNAVAILABLE identical (475). The difference is small, so both models are preserved; scores use the pairwise common population C3, not each model's own support.

## 7. Model progression

| Result (primary comparison) | Action |
|---|---|
| C1 FAIL | reconsider the basic matching representation before any further feature work |
| C1 INCONCLUSIVE | REF stays the operating baseline; no feature value claimed; the owner decides whether more support or a different design is warranted |
| C2 not PASS | do not automatically retain location and displacement, whatever MR028 associated with them |
| C3 not PASS | do not automatically retain the additional market-behaviour features |
| C2 or C3 PASS | the larger model is carried forward as **exploratory** only |
| any | no automatic move to a larger model. Prefer the simpler model absent demonstrated practical benefit. INCONCLUSIVE is not success. Negative and insufficient-support results are preserved |

A later comparison is evaluated whatever an earlier one returned (all are preregistered), but the progression above governs what is carried forward. All 148 dates have been exposed to earlier research and the R1 inputs were chosen knowing MR028 results, so the study can reject a model; it cannot independently confirm one.

## 8. Statistical claim boundary

Association, predictive accuracy, trade selection and economic advantage are four different claims. This protocol addresses only the second, on the underlying path. Normalized risk, ADR, NSLR probability calibration and Brier score are deferred to separately authorized Package C work.

## 9. Information barrier and freeze

1. Freeze before any outcome: this protocol, the acceptance criteria, the evaluator code hash, the bootstrap seed, the calendar, the configuration and the source manifest. Record their SHA-256 values in the IR010 authorization.
2. Two-stage run. Stage 1 is the walk-forward run; each date's DECIDE seals before its OPEN, and OPEN reads only that date's outcomes under the evaluation role. Stage 2 is the frozen evaluator, run once the prediction ledger tip is sealed. The estimator role never receives current labels, evaluation outputs or the evaluator.
3. No protocol or threshold change after outcomes are opened. A needed change creates a new protocol version, re-labelled exploratory, with the exposure recorded.
4. Evaluation runs under the Package A role isolation, on persistent native Linux storage. Existing IR009-S01 artifacts remain immutable and are read-only inputs.
