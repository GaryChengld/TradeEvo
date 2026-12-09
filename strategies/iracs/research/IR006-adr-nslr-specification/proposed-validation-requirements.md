# Proposed validation requirements

**PROPOSED — NOT IMPLEMENTED. NOT EMPIRICALLY VALIDATED.**

Inputs to IR009. No metric is calculated here, no acceptance gate is frozen, no backtest.

## Four evaluations, not one

| Evaluation | Question | Population |
|---|---|---|
| underlying estimator | are excursion quantiles right | [IR005 design](../IR005-risk-estimation-model-design/proposed-model-evaluation.md); no pricing condition |
| conditional ADR | the same, where a candidate exists | valid construction |
| joint probability | is NSLR calibrated | valid construction, estimate, complete outcome |
| trading admission | does a gate help | later (IR011 onwards) |

## ADR

Pinball loss, coverage, exceedance magnitude and tail underestimation in ADR units, plus construction coverage.

**ADR evaluation adds little new evidence.** For one candidate, `realized ADR ≤ estimated ADR quantile` holds exactly
when the realized excursion is within the underlying quantile: both sides are scaled by the same `S / ISD`. So ADR
coverage is underlying coverage restricted to clocks with a valid construction, and ADR pinball loss is the underlying
loss re-weighted by `1 / ISD`. Do not count the two as separate confirmations.

## NSLR

- Brier score `BS = mean((p − E)²)`, equal-date: average over a date's clocks, then over dates; per side.
- **Reference probability:** the NSLR of REF, and of REF-ALL, mapped onto the same candidate distance under the SHARED
  pool. Report paired per-date differences and, if wanted, `1 − BS_model / BS_ref`.
- Calibration in the large: mean estimate against observed success rate.
- Calibration bins: at most three, fixed in advance (by J), with the number of distinct dates in each; none reported
  below a pre-declared date count. With at most about 85 evaluation dates, finer bins would be noise.
- Coverage: estimates produced / eligible scheduled side-clocks; joint event support; partial and unknown outcomes with
  the bounds in the [probability contract](nslr-probability-contract.md).
- The date is the unit. Overlapping clocks, and PCS and CCS at one clock, are not independent.

## Synthetic worked examples (not implemented, not run as fixtures)

Today `S = 5000`; PCS short 4975 (ISD 25); CCS short 5020 (ISD 20); limits 0.40 / 0.50 / 0.80 / 1.00. A path is given as
its anchor `S_i` and excursions at 15/30/60/120 minutes.

| # | Case | Inputs | Expected |
|---|---|---|---|
| 1 | valid PCS | S_i 4000; 4, 8, 12, 16 | 10/20/30/40 bp; mapped 5/10/15/20 points; ADR 0.2/0.4/0.6/0.8; pass |
| 2 | valid CCS | same path, ISD 20 | ADR 0.25/0.5/0.75/1.0; pass, both equalities inclusive |
| 3 | different current distances | cases 1 and 2 | same underlying values, different ADR |
| 4 | different historical levels | S_i 4000 with 8, and S_i 6000 with 12 | both 20 bp, same mapped value |
| 5 | ADR 0 | all excursions 0 | ADR 0; pass |
| 6 | ADR 1 | case 2 at 120 | reaches the short strike; pass at limit 1.00 |
| 7 | ADR above 1 | PCS, 120-minute excursion 60 bp | mapped 30 points, ADR 1.2; not capped |
| 8 | exact equality under floating point | S_i 4001, excursion 6.4, S 5001.25, ISD 20, limit 0.40 | **pass** by the exact test, although the binary ratio reads 0.4000000000000001 |
| 9 | missing current VIX | — | construction UNKNOWN; normalized UNKNOWN; REF underlying may be ESTIMATED; R0–R2 are not |
| 10 | invalid construction | geometry INVALID | normalized UNKNOWN `CONSTRUCTION_NOT_VALID`; underlying kept |
| 11 | unsupported prediction | 29 comparable dates | underlying and normalized UNKNOWN |
| 12 | joint passing path | case 1 | counted in J and in every `m_h` |
| 13 | joint failure at one horizon | PCS, excursions in ADR 0.2/0.4/0.6/1.2 | fails only 120; counted in m15, m30, m60, not J |
| 14 | partial path proving failure | outcome: observed 12 points at 15 min, rest missing, ISD 25 | 0.48 > 0.40: E = FALSE |
| 15 | partial path, unknown | observed values within limits, 120 partial | E = UNKNOWN |
| 16 | zero probability | all 30 paths fail | J = 0 of 30; 0.0 |
| 17 | full probability | all 30 pass | J = 30 of 30; 1.0; not a guarantee |
| 18 | own-candidate versus mapped | path S_i 4000, excursion 12, own ISD 20 | own ADR 0.6; mapped 15 points on ISD 40 gives 0.375 |
| 19 | scenario-infeasible credit | raw credit 0.05 | Conservative INFEASIBLE; geometry VALID; ADR and NSLR produced |
| 20 | quantile-gate equivalence | 30 paths, 27 within 0.40 at 15 min | P90 (28th value) exceeds 0.40, `m15 = 27 < 28`: both say fail |

No option price is needed: strikes are given.

## Parity

Identical in Python and Java: path identities and order; exact transformation decimals; every threshold test and its
inclusiveness; each path's classification; `J`, `n`, `m_h`; ADR quantile ranks; all states. ADR floats within the
stated diagnostic tolerance.
