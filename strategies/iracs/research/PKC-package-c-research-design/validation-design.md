# Package C — validation design

**PROPOSED — NOT IMPLEMENTED, NOT EXECUTED.** Inherits the IR009 amendment 001 / IRACS-VALIDATION-0.2 machinery (equal-date aggregation, moving-block date bootstrap, deterministic resample stream, frozen evaluator, two-stage run) unless stated. **[P]** marks a proposal for owner decision. Nothing changes after any outcome is opened.

## 1. Inputs and what is new

Package C does not rerun matching or forecasting. It reads the sealed IR010-001 selections, quantile witnesses and value ledgers (read-only) and adds one new input class: **candidate geometry** (strike distance `ISD`) from the unchanged Java pricer, produced from current SPX and VIX only and sealed before the date's outcomes open. Matching, the 148-date calendar, B / 1.00, ranks `ceil(p(n+1))` and the selected joint paths are unchanged. R0, REF and REF-ALL only.

## 2. Quantities

For candidate `κ = (date d, clock c, side s)` with a VALID geometry, `ISD` (points) and anchor `S`:

| Quantity | Definition |
|---|---|
| ADR quantile | `ADR_{p,h} = q̂_{p,h}·S / 10000 / ISD`, where `q̂` is the existing basis-point quantile of the mapped paths |
| Realized normalized excursion | `e_h = mae_h / ISD` (own candidate, same `ISD`) |
| NSLR | `J/n` over the selected paths: share whose mapped excursions satisfy all four limits at once (`mae_i,h·S_now ≤ a_h·ISD·S_i`, inclusive, exact decimal), limits `a = 0.40 / 0.50 / 0.80 / 1.00` for 15 / 30 / 60 / 120 minutes (IRACS-RLV-0.1, unfrozen) |
| Calibration target `E` | TRUE if today's complete path satisfies `mae_h ≤ a_h·ISD` at all four horizons; FALSE if any breach is proven (including on a partial path); UNKNOWN otherwise |
| Stored with each NSLR | `J`, `n`, `m_15..m_120`, vector version, ordered path identities |

Two facts that shape everything below:

1. Because `ISD` is known at decision time, `pinball(ADR) = pinball(points) / ISD`. **ADR validation is the IR010 score re-weighted by 1/ISD.** It is not a second confirmation of the forecast (IR006 amendment 002). It answers one question: does R0's advantage persist when low-strike-distance candidates count more?
2. Quantile coverage is invariant to dividing by `ISD`, so P50/P80/P90 coverage and the tail-understatement test are the IR010 results on the candidate-supported subset, not new evidence.

NSLR, by contrast, depends on `ISD` through the thresholds and uses the same selected paths as the magnitude estimate. Its result is correlated with IR010, not independent of it.

## 3. Populations

| # | Population | Definition |
|---|---|---|
| G0 | Scheduled | the IR010 3,552 clocks × 2 sides |
| G1 | Geometry-valid | pricer state VALID on that (clock, side) |
| G2 | Prediction-supported | model in IR010 P2 (SHARED, B / 1.00) |
| G3 | Outcome-complete | all four horizons COMPLETE (for `E`), else bounded, never imputed |
| G4 | Common evaluation | G1 ∩ G2 for R0 **and** the reference ∩ G3, identical keys |
| G5 | All-model common | G4 for R0, REF and REF-ALL |

Only G4 and G5 are scored. Availability (G1–G3 against G0) is shown beside every score. Dates need at least 6 common rows **on each side** to be counted (otherwise listed and excluded; all-dates variant is a sensitivity). Pricing never uses outcomes; support never uses outcomes.

## 4. Primary estimands (one summary per comparison)

Two references for R0, because REF-ALL is the stronger descriptive reference (IR010-D02):

| ID | Estimand | Comparison |
|---|---|---|
| PC1 | ADR relative pinball improvement (16 cells: 2 sides × 4 horizons × P80/P90, ADR units; equal cell, equal date; scale `Λ_g` = reference mean loss) | R0 vs REF |
| PC2 | same | R0 vs REF-ALL |
| PC3 | NSLR relative Brier improvement (per side, equal-date, scale `Λ_s` = reference mean Brier, equal side weight) on complete outcomes | R0 vs REF |
| PC4 | same | R0 vs REF-ALL |

Family of four, one-sided Bonferroni bounds at 98.75 %, using exact lower/upper tail probabilities `1/80` and `79/80` for PC1–PC4. Moving-block bootstrap, block 5 (10 as sensitivity). Brier contribution `(p−y)²`. Reference `n` differs (30 for REF, up to 143 for REF-ALL), so probability resolution differs; that is part of the comparison and is reported.

**Verdict rules** are those of IR009: INCONCLUSIVE when support or scale fails (below); FAIL (HARM) if the upper bound is below 0; PASS only if all of: lower bound > 0; `θ ≥ δ` with `δ = 2 %` **[P]**; both Jul–Sep and Oct–Nov point estimates > 0; all-model (G5) estimate > 0; block-10 lower bound > 0; for PC1/PC2 the points-unit estimate (IR010 score on G4) has the same sign; FAIL (NO PRACTICAL BENEFIT) if the upper bound is below δ; otherwise INCONCLUSIVE. A PASS means a practical, supported gain on G4 in this development-exposed sample, nothing more.

**Support floors.** At least 60 counted dates and at least 20 in each of Jul–Sep and Oct–Nov (IR010 had 76 dates, 52/24 in G4 terms, before geometry losses). Brier comparisons additionally need the event floor in §5.

## 5. Calibration and discrimination (R0 and each reference, per side)

| Item | Definition |
|---|---|
| Event floor | at least 15 counted dates with a complete FALSE and 15 with a complete TRUE per side; otherwise that side's calibration and discrimination are INCONCLUSIVE (INSUFFICIENT_EVENTS). The base rate is an outcome, so this is checked on the first and only outcome opening and reported, not tuned |
| Calibration in the large | `Δ = mean NSLR − observed pass rate` (equal-date, complete outcomes), 95 % block-bootstrap interval. OVERCONFIDENT (risk understated) if lower bound > +0.05; CONSERVATIVE if upper bound < −0.05; ADEQUATE if the interval lies within ±0.05 **[P]**; otherwise INCONCLUSIVE |
| Reliability table | observed pass rate by fixed NSLR bands `[0,0.5), [0.5,0.7), [0.7,0.85), [0.85,0.95), [0.95,1]` with date counts. Descriptive, no verdict |
| Discrimination | equal-date weighted AUC of NSLR for `E` TRUE (midrank ties, discrete NSLR), 95 % interval; discrimination demonstrated per side if the one-sided bound at 97.5 % (Bonferroni over two sides) exceeds 0.5. Paired AUC difference against each reference is descriptive |
| Incomplete outcomes | counts of complete, partial-proven FALSE and UNKNOWN; success and Brier bounds per IR006 amendment 002; no imputation |
| Stratification | by clock, month, period, opening-history cohort and `ISD` tercile (terciles from G1 `ISD` values, outcome-free). Descriptive; miscalibration that varies with `ISD` flags a forecast-geometry interaction, not a forecast failure |
| Not reported as gates | gate A/B/C admission rates, thresholds, any J cut-off (IR011); 15:45 path (diagnostic only) |

Directional separation is not evaluated here: it belongs to the separate direction component.

## 6. Sensitivity

Fixed, no search. **DELAY5 R0 vs REF and REF-ALL** at B / 1.00, labelled CONFIGURATION-ROBUST or -SENSITIVE; it uses the delayed VIX (T−5) for estimation **and** construction (T12, IR006 amendment 002), with SPX anchor, timing and labels unchanged. Analysis variants: block 10, all-dates, G5 population. B / 1.25 and B / 0.75 are not rerun (D-C7). The limit vector is fixed at IRACS-RLV-0.1: no alternative vector and no tuning of any limit, quantile level or horizon unless the owner registers one before outcomes (D-C3).

## 7. Interpretation limits

- R0's underlying gain was established by IR010 on the same dates. Package C can show whether it persists after normalization; it cannot confirm it independently.
- The limits cover 120 minutes only; the position can remain open to 15:45 (IR006). NSLR is not holding-period risk.
- ISD varies with VIX and time (the 1.10 premium target moves the strike closer later in the day), so ADR and NSLR change mechanically by clock. Report by clock, never pooled alone.
- Pricing model dependence: ISD comes from a model with put skew and no call skew, calibrated on November quotes inside the research period (IR003). NSLR calibration failures can originate in the geometry rather than the forecast; the `ISD`-tercile stratification and the IR010 coverage results are the diagnostics.
- Likely outcome with about 70 dates: wide intervals; INCONCLUSIVE is a legitimate and not-success result.

## 8. Freeze, stop and disposition

Freeze before any outcome: this design, evaluator code hash, bootstrap seed, calendar, configuration, limit vector, IR010 seal identities, pricer code and configuration hashes and the sealed geometry artifacts. Stop and preserve on: a read of current outcomes before the geometry seal; pricing inputs beyond current SPX and VIX; a pricer or bridge parity disagreement; a change of any hash; an unexplained ERROR; monotonicity or path-identity breaks; support below floor discovered at run time. Every verdict, including FAIL and INCONCLUSIVE, is preserved; no rerun to alter a result.

## 9. Open decisions

| ID | Decision | Recommendation |
|---|---|---|
| D-C1 | Practical threshold δ for PC1–PC4 | 2 % each |
| D-C2 | Family: R0 vs both REF and REF-ALL, Bonferroni over four | adopt |
| D-C3 | Limit vector fixed at IRACS-RLV-0.1; no alternative registered | adopt |
| D-C4 | Event floor 15 dates per class | adopt |
| D-C5 | Calibration tolerance ±0.05 | adopt |
| D-C6 | DELAY5 construction VIX = T−5 end to end | adopt |
| D-C7 | B / 1.25 and B / 0.75 not rerun | adopt |
| D-C8 | Optional pricer-free diagnostic: fixed basis-point distances in place of `ISD` to separate forecast calibration from pricer geometry | defer; owner to say whether to register distances now |
| D-C9 | Staging and separate authorizations (see [geometry and pricing design](geometry-and-pricing-design.md)) | adopt |
| D-C10 | Minimum credit (T10) and maximum premium deviation (T11) stay open; the geometry census reports them descriptively and cannot select them | adopt |
| D-C11 | Direction component objective and design | IR011, not Package C |
