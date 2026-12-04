# M010 — Side-specific Adverse Excursion & Incremental Information Research: research design

- **Status: DRAFT / DEFERRED** (user, 2026-12-03, after A025). It is not implemented. M011 is finished first, and
  E020's result decides the next strategy research direction. The design below is unchanged.
- **Earlier status: DRAFT revision 1, sent for review** (2026-12-03). The user has decided the design choices and kept the
  0.15 bar, N = 223 and the classification rules (section 12).
  - Registration and collection are **not** approved. Nothing is implemented, computed, registered or collected.
  - The M011 v3 diagnosis comes first, before registration.
- **From: the user, 2026-12-03, after A024.**
  - Narrow the research to side-specific adverse excursion, and avoid repeating M001/M002.
  - Use only 2–3 hypotheses, each shown to be new against the earlier work.
  - Do not assume that dynamic features are better than level features. Established level-based risk features are
    reference controls, and the test is whether a dynamic feature adds information beyond them.
  - Confirmatory testing uses independent prospective data only.
  - A research result does not by itself justify a candidate. A separate approval gate stands between them.
- Category: RESEARCH (market behaviour; price paths only, no option prices or P&L).
- **Fixed:**
  - v3 stays the official baseline. Neither v3 nor the pricing model changes.
  - E018 and E019 stay REJECTED (NO-GO). Earlier candidates are not retuned, and no new candidate is developed on the
    opened 146 days (2026-04-01..11-24).
  - **No candidate is frozen while M010 collects** (user decision, section 12).
  - The data after 2026-11-24 stays sealed, and 2026-11-25..12-02 is never read.
  - Gamma is deferred until the D013 collection fixes have passed acceptance.
  - Option pricing calibration stays deferred (D016 on hold; D003 and D011 open).
  - The A021/A022 validation protocol is unchanged.
- **Authorized now:** revising this design for review. There is no implementation, no backtest, no parameter search,
  no registration, no collection, no candidate freeze and no access to sealed data.

## 1. Question

**At fixed times of the session, does the coming SPX price path move further against one side than the other? And
does a dynamic feature carry information about that asymmetry beyond established level-based risk features and
direction benchmarks?**

Side-specific adverse excursion is not the same as the direction of the endpoint.
- Two paths can share the endpoint and the largest two-sided excursion, yet differ sharply in how far they went up
  and how far they went down.
- A call credit spread is exposed to the upward excursion, and a put credit spread to the downward excursion.

## 2. Research overlap and evidence (A001–A024)

| Source | Question and outcome | Relevant features | Sample | Result | Bearing on M010 |
|---|---|---|---|---|---|
| M001, A015 | Does v3 beat simple benchmarks on direction, timing and no-trade? Price paths | v3's side, VWAP side | development | Direction: no edge over a random side (p 0.69). Timing and strike distance confounded | Direction from v3's side is not a hypothesis here |
| M002, A016 | Direction (endpoint R) and two-sided excursion (X = the larger side) at 10:30–13:00, 60 min and to 15:45 | SPX, VWAP, VIX, ADD, TICK, walls; levels and 15/30-minute changes | development, fixed times, about 91 days per cell | R: no CANDIDATE; −`vixChange30mPct` NONE, `spxChange30mEm` and `addChange15m` WEAK. X: six CANDIDATE (opening range 0.347, VIX 0.224, \|30-min move\| 0.200, \|30-min VIX change\| 0.200, \|VWAP deviation\| 0.121, \|ADD\| 0.121) | The endpoint question with these features is closed. The size results are the reference. U, D and A were not measured |
| D010, A012 (and `Horizon` in A005) | Realized volatility against the trades' adverse excursion; MAE and MFE per trade side, to `exitBy` | `realizedVol30m`, `realizedVsImplied30m` | development, **trade-selected** (actual and hypothetical entries) | INCONCLUSIVE; related to the distance travelled, not to the end | **Both excursions were computed before,** relative to a trade's side at its entry time. Realized volatility is a control here |
| D005, A013 | Day-level risk facts at 10:00 (gap, previous range, overnight VIX) against breach | day-level facts | development | INCONCLUSIVE. Put-side asymmetry for gap and VIX facts was descriptive only; the side question (K2) was INSUFFICIENT | Day-level and overnight facts are not used |
| D004, A001, A009, A016 | Walls and gamma as rules or risk features | walls, `gammaRegime` | development and reference | Wall rules kept as a whole. Positive gamma INCONCLUSIVE and reversed after a data fix. Nearest-wall distance NONE for X | Walls are not used; gamma is deferred |
| D012, A011 | Replacement entries after a block | — | four experiments | Replacements often worse (observational) | Not a research question here. It matters at the trading gate G4 |
| M003, E015, A017 | VIX and ADD 15-minute changes both against the side, as a −10 veto | `vixChange15mPct`, `addChange15m` | development, P&L | REJECTED (7 entries delayed). Deceleration, stall and same-direction acceleration left untested | The VIX/ADD veto is not retested |
| M004, E016, A018 | Momentum exhaustion on consecutive 10-minute windows, as score rules | `spxMomPrev10mEm`, `spxMomChange10mEm` | development, P&L | REJECTED; 81.7 % of activations were stalls | Tested only as a score rule judged through P&L |
| M005, E017, A019, A020 | Persistent-momentum continuation, as score rules | 10-minute momentum windows | development and reference, P&L | NOT VALIDATED (gain sat on late entries moved earlier) | As M004 |
| M008, E018, A023 | Move-away direction by the 30-minute move | `move30Em` | opened data, P&L | REJECTED; direction rules flipped between periods | The direction rule is not retested |
| M009, E019, A024 | Range and VIX change as a remove-only gate | `rangeEm`, `vixChange` | opened data, P&L | REJECTED; 6 of 7 removals were bear calls. The facts carry no direction | Motivates the side question; the gate is not retested |
| M006, M007, A021, A022 | Power, and the validity of the block bootstrap for the paired mean daily P&L difference | — | existing runs | Small effects need long samples; the 5-day circular block bootstrap is valid **for that statistic** | M010's rank statistic and controls need their own synthetic check (section 6.4) |

**What M010 adds, narrowly.**
1. It takes both excursions and their asymmetry A at **fixed times, not selected by any trade**.
2. It tests their association with a feature **after controlling for the established information**: levels and
   direction benchmarks.
3. It does this on **prospective data**, independent by design.

Two-sided excursion in itself is not new: D010 and the engine's `Horizon` computed MAE and MFE for trades.

## 3. Outcomes (all from the SPX price path)

**Timing** is M002's, unchanged.
- The signal is at T, from facts as of T. SPX at T is the close of the valid bar labelled T − 5, which must equal
  `facts.spx`.
- The start price S0 is the close of the bar labelled T, at T + 5. The high and low of that bar are **not** outcome
  values.
- **The outcome bars are exactly the 12 bars labelled T + 5, T + 10, …, T + 60.** H = 60 minutes. Every one of them
  must exist and be valid.

**Cells:** T ∈ {10:30, 11:30, 12:30, 13:30}, analysed separately and averaged. 10:00 is excluded, as in M002.

**Adjacent cells share a boundary time, not a bar.** For example:
- the 10:30 cell's outcome bars are labelled 10:35 … 11:30;
- the 11:30 cell starts at the close of the bar labelled 11:30 and uses the outcome bars labelled 11:35 … 12:30;
- so the bar labelled 11:30 is an outcome bar of the 10:30 cell, and only its close is used by the 11:30 cell, as
  its start price.

**Acceptance test (synthetic candles).** Each of the four cells uses exactly 12 outcome bars. No bar's high or low
enters two cells. The four start prices are the closes of the bars labelled 10:30, 11:30, 12:30 and 13:30.

**Outcomes per cell**, with EM_H = S0 × VIX_T / 100 × √(H / (252 × 390)):

| Symbol | Definition | Role |
|---|---|---|
| U | max(0, highest high of the 12 bars − S0) / EM_H | upward excursion (the call spread's adverse side) |
| D | max(0, S0 − lowest low of the 12 bars) / EM_H | downward excursion (the put spread's adverse side) |
| X | max(U, D) | two-sided magnitude (M002's X); used for the positive control |
| R | (close of the bar labelled T + 60 − S0) / EM_H | endpoint direction (M002's R); descriptive only |
| **A** | **(U − D) / (U + D)** in [−1, 1] | **excursion asymmetry, the primary outcome** |

- **A cancels the scale.** It is the same in EM and in percent of SPX. U, D and X are also reported in percent of
  SPX.
- **U + D = 0** (no bar traded away from S0 in either direction): see the A-undefined rule in section 5.
- **Realized values are never predictors or controls.** The realized X and R are future values. They are used only
  in the descriptive decomposition (section 6.6).
- **Horizon to 15:45** (from 10:30) is reported descriptively only, because it is the holding period of an entered
  spread.

## 4. Hypotheses (two, fixed in advance)

**Controls.** Both hypotheses are tested against the same ex-ante controls.
- **Level reference set L:** `openingRangeEm`, `vix` and `realizedVsImplied30m`. These are M002's strongest
  adverse-move CANDIDATEs, plus its realized-volatility control.
- **Direction benchmarks B:** `spxVsVwapPct` (signed) and `spxChange30mEm` (signed). These are the endpoint
  benchmark and the momentum level.
- So each test controls 5 features, all known at T.

**Orientation.** Each effect is stated so that the **expected direction is positive**:

| | Feature | Effect θ | Expected |
|---|---|---|---|
| H1 | `vixChange30mPct` | **θ1 = −ρ̄**(`vixChange30mPct`, A \| L, B) | θ1 > 0 |
| H2 | `spxMomChange10mEm` = r1 − r0 | **θ2 = +ρ̄**(`spxMomChange10mEm`, A \| L, B) | θ2 > 0 |

### H1 — Controlled VIX change and the downside share of the excursion

- **Statement.** With the controls fixed, a higher 30-minute VIX change goes with a larger downside share of the
  coming 60-minute excursion (a lower A).
- **Mechanism hypothesis (not tested here).** Rising demand for downside protection, beyond what the SPX move alone
  implies, may signal a path that is skewed downward.
  - With `spxChange30mEm` controlled, the association concerns the part of the VIX change that the price move does
    not explain.
  - M010 tests the association only, not the mechanism.
- **Why it is new.**
  - M002 tested −`vixChange30mPct` against the endpoint R (NONE) and \|`vixChange30mPct`\| against the size X
    (CANDIDATE). It did not test how the excursion divides between the sides, at fixed times, with controls.
  - E015 used the 15-minute VIX change only jointly with ADD, as a veto through P&L. E019 used the change from the
    open as a gate through P&L.

### H2 — Signed 10-minute momentum difference and excursion asymmetry

- **Statement.** With the controls fixed, a higher signed momentum difference r1 − r0 goes with a larger upside share
  of the coming 60-minute excursion (a higher A).
  - `spxMomChange10mEm` is M004's fact: r1 and r0 are the latest and the previous 10-minute SPX moves, in `emDay`.
  - The difference is positive for upward acceleration, and also for the deceleration or reversal of a down-move. It
    is negative in the mirror cases. The hypothesis is about the signed difference across all these cases, not about
    acceleration alone.
- **Mechanism hypothesis (not tested here).** A change of momentum may reflect order flow building in one direction,
  extending the excursion that way even when the endpoint later reverts.
- **Why it is new.**
  - M003 listed same-direction acceleration as untested.
  - M004 and M005 used the 10-minute windows only as score rules judged through P&L, mostly firing on stalls.
  - M002 tested the 30-minute momentum level against R (WEAK) and its size against X (CANDIDATE), never the
    10-minute difference, and never against a side-specific outcome.

### Considered and not included

| Idea | Why not included |
|---|---|
| ADD deterioration or divergence from SPX | `addChange15m` was WEAK for the endpoint (M002) and was part of E015's rejected veto. There is no new evidence. Not included (user, section 12) |
| Gamma as a constraint on movement | Deferred until D013's collection fixes pass acceptance |
| Walls, TICK, VWAP direction, trend efficiency | NONE or WEAK in M002, with no new evidence |
| Deceleration, stall and reversal as separate states | Tested as rules in E016 and E017. H2 uses the continuous signed difference instead |
| Level features as predictors of A | They are the reference set L. Their own associations with U, D and A are reported (section 6.5), but not tested as hypotheses |

## 5. Registration, sample and data separation

**Registration (gate G1).**
- The registration commit freezes the scoring script, its tests, this design's decisions, N = 223, the bootstrap
  seed and the synthetic-validation results (section 6.4).
- The registration record states the commit hash, and the registration time with its time zone (ISO 8601 with
  offset, together with the time in America/New_York).
- **The M010 window starts at the first regular SPX session that opens after the registration time.**

**The registered interval.**
- The interval is every session from the first open after registration up to and including the session that
  completes the 223rd M010-valid day.
- **Every date in the interval is registered,** valid or not, with its status and reason. Days that are not valid
  stay in the record and are not replaced.
- There is no early stop and no extension.

**M010-valid day (decided before any outcome is computed).** A day is M010-valid when all of these hold in all four
cells:
- valid SPX and VIX at T;
- the SPX alignment (the T − 5 bar's close equals `facts.spx`);
- every feature and control of H1 and H2 finite;
- all 12 outcome bars present and valid.

This uses entry-time values and candle validity only. The day list is locked before scoring, and the scoring
computes outcomes only for the locked days. A test checks that the validity decision reads no price of an outcome
bar beyond its validity flag.

**The A-undefined rule (fixed before registration).**
- If U + D = 0 in a cell, A is not computable for that day and cell.
- The day stays M010-valid and stays in the sample. It is not replaced.
- That day–cell pair is left out of that cell's partial correlation, in the estimate and in every bootstrap
  resample. The day still enters the other cells.
- The count of undefined pairs per cell is reported.
- **If more than 5 % of the 223 days have A undefined in any one cell, both hypotheses are INCONCLUSIVE.** At 60
  minutes this signals frozen or stale prices, not a market outcome.

**Separation.**
- Data after 2026-11-24 and before the M010 window stays sealed. 2026-11-25..12-02 is never read.
- **The M010 interval and any later formal validation window do not overlap.** A validation window under A021/A022
  starts at the first open after both the end of the M010 interval **and** the candidate's freeze.
- No candidate is frozen while M010 collects (section 12).
- During collection, nobody reads the window's outcomes. Outcome-free data-quality monitoring is allowed: file
  presence and candle validity, which also determine when the 223rd valid day is reached.
- v3 forward collection continues as usual and does not count toward any validation.

**Use of the opened data (2026-04-01..11-24): outcome-free only.**
- implementation tests;
- coverage per cell and per day, to estimate the valid-day rate;
- feature–control collinearity: a feature with R² ≥ 0.90 on its five controls in any cell is INSUFFICIENT before
  registration.

No U, D, X, R or A is computed on the opened data. The outcome functions and the statistics are tested on synthetic
data only.

**Inputs.**
- The engine's trace facts, from a v3 diagnostic run over the window. No P&L field is read.
- The raw candles of the window's dates.
- The readers refuse any date outside the registered interval, and every date from 2026-11-25 up to the registration
  time.

## 6. Statistics

### 6.1 Estimate

- Per cell c, the partial Spearman correlation ρ_c between the feature and A, controlling for L ∪ B.
  - It uses that cell's days with A defined.
  - Ranks are average ranks for ties, taken within the cell.
  - The feature ranks and the A ranks are each regressed (OLS with an intercept) on the five control ranks.
  - ρ_c is the Pearson correlation of the two residual series.
- **ρ̄** is the mean of the four ρ_c. The oriented effect is **θ̂ = s · ρ̄**, with s = −1 for H1 and +1 for H2.

### 6.2 Resampling

- **Whole days, 5-day circular blocks.** The 223 locked M010-valid days are ordered by date and wrapped circularly.
  - A resample draws ⌈223 / 5⌉ blocks of 5 consecutive days with uniformly random start days, and keeps the first
    223 days.
  - Each drawn day brings its four cells together.
- In each resample, every ρ_c is recomputed from scratch: ranks, regressions and residuals. This gives θ*.
- B = 20,000 resamples, with the seed fixed at registration.
- **Discards.** A resample in which any cell's partial correlation is undefined is discarded. If more than 5 % are
  discarded, the hypothesis is INCONCLUSIVE.

### 6.3 Null tail probability and upper bound (centred, basic bootstrap)

With Δ* = θ* − θ̂ (the centred statistic):
- **one-sided p** (H0: θ ≤ 0) = (1 + #{Δ* ≥ θ̂}) / (B + 1);
- **one-sided 95 % upper bound** UB = θ̂ − q_0.05(Δ*), where q_0.05 is the 5 % quantile of Δ*.

These follow from the same centred distribution: θ̂ is significant at level α exactly when the one-sided 1 − α lower
bound, θ̂ − q_{1−α}(Δ*), is above 0.

- **Multiplicity:** Holm over H1 and H2, family-wise one-sided α = 0.05. The smaller p is compared with 0.025, and
  the other with 0.05 only if the first is rejected.
- **The opposite direction** is not tested. An estimate with θ̂ < 0 is reported as a descriptive flag, with its
  bound, and takes no part in the classification or the multiplicity.

### 6.4 Synthetic validation of the method (before registration; required)

M007 validated the block bootstrap for the paired mean daily P&L difference. M010's statistic is a different one: a
rank correlation with five controls, averaged over four cells and resampled by whole days. So it gets its own check,
on synthetic data only, with no market data read.
- **Data-generating cases:**
  1. Zero effect, with independent days.
  2. Zero effect, with day-to-day persistence: AR(1) at 0.5 in the features, the controls and the outcome.
  3. Zero effect, with within-day dependence across the four cells (c of 0.5 or more).
  4. Heavy ties: features rounded as in the raw data, and many zero momentum differences.
  5. A true θ of 0.15 under case 2 or 3.
- **Each case:** 2,000 synthetic studies of 223 days, run through the registered procedure.
- **Acceptance, fixed now:**
  - at zero effect, the rejection rate at one-sided 0.025 is at most 0.035, and at 0.05 at most 0.065;
  - the 95 % upper bound covers the true θ in at least 93 % of studies, in every case;
  - the rejection rate and the share of SUPPORTED results at θ = 0.15 are reported. They are not a gate.
- **If a check fails,** the method is revised and the check is repeated before registration, never after. Each
  revision is recorded.

### 6.5 Comparison against level-based predictors (reported for both hypotheses)

| Row | Outcome(s) | What it shows |
|---|---|---|
| Each feature of L, raw ρ̄ | X, U, D, A | Whether the level features predict size and, separately, a side |
| The hypothesis feature, raw ρ̄ | U, D, A, X | Its unadjusted association |
| The hypothesis feature, partial over L only | A | What it adds beyond levels alone |
| The hypothesis feature, partial over L ∪ B (**primary**) | A | What it adds beyond levels and direction benchmarks |
| The hypothesis feature, partial over L ∪ B | U and D separately | Whether the asymmetry comes from one side growing or the other side shrinking |

**Positive control (a conservative study gate).**
- `openingRangeEm` against X, with partial over `realizedVsImplied30m`. It uses the same cells, the same centred
  bootstrap, and one-sided p ≤ 0.05. M002 found ρ̄ 0.347 (partial 0.272).
- **If it fails,** the result reads: "the baseline association was not reproduced; the study is INCONCLUSIVE".

### 6.6 Descriptive decomposition (no criterion)

- The hypothesis feature's partial ρ with A, also controlling the realized R. This shows whether the asymmetry goes
  beyond the endpoint.
- The same within terciles of the realized X.
- Medians of U, D and A by tercile of the feature.
- The 10:30 → 15:45 horizon.

These use future values and are reported only to describe the result.

## 7. Sample size (planning approximation, no data read)

**Smallest effect of interest: θ = 0.15** (user decision). Choosing 0.20 would put effects between 0.15 and 0.20
outside the research target.

**Planning arithmetic.**
- Fisher z with the Bonett–Wright variance for Spearman, (1 + ρ²/2) / (n − 3 − k), with k = 5 controls.
- A single one-sided test at α = 0.025 (the stricter Holm level) with power 0.80 against a true 0.15 needs about
  **356 effective independent observations**.
- Each day contributes four cells. Their estimates are correlated by an unknown day-level correlation c, so a day
  gives 4 / (1 + 3c) effective observations.

| Planning c | 0 | 0.25 | **0.5** | 0.75 | 1 |
|---|---|---|---|---|---|
| M010-valid days for 356 effective observations | 89 | 156 | **223** | 289 | 356 |

**N = 223 M010-valid days** (planning value c = 0.5; user decision).
- c cannot be estimated without outcomes. The bootstrap uses the real dependence, so a larger c lowers precision
  but not validity.
- With a valid-day rate near 90 % (estimated outcome-free on the opened data before registration), the interval is
  about 250 sessions, roughly one year.

**The two headline numbers are single-test approximations, not classification probabilities.**
- **About 0.80:** the probability that the one-sided test against zero rejects when the true θ is 0.15.
- **About 0.88:** the probability that the single 95 % upper bound falls below 0.15 when the true θ is 0.

**Approximate classification probabilities (one hypothesis).** These assume a normal approximation in Fisher z, N =
223, c = 0.5 and significance at 0.025. They ignore the cell-sign condition, the positive control, the A-undefined
rule and the Holm step-down, so they are rough planning values only.

| True θ | SUPPORTED | SMALL | NOT SUPPORTED | INCONCLUSIVE |
|---|---|---|---|---|
| 0 | 0.00 | 0.00 | 0.88 | 0.12 |
| 0.05 | 0.03 | 0.00 | 0.60 | 0.38 |
| 0.10 | 0.17 | 0.00 | 0.24 | 0.59 |
| 0.15 | 0.50 | 0.00 | 0.05 | 0.45 |
| 0.20 | 0.83 | 0.00 | 0.01 | 0.17 |
| 0.25 | 0.97 | 0.00 | 0.00 | 0.03 |

- **At a true θ of exactly 0.15:**
  - the single one-sided test rejects zero with a planning probability of about 0.80;
  - the full SUPPORTED decision also needs θ̂ ≥ 0.15, so its planning probability is only about 0.50.

  Below that effect, the result is mostly INCONCLUSIVE, not a false success. The user kept the 0.15 bar, N and the
  classification rules on this understanding (section 12).
- **SMALL is practically unreachable at this N.** Significance needs θ̂ of about 0.105 or more, and such an estimate
  has an upper bound of about 0.19 or more. A significant estimate below 0.15 is therefore INCONCLUSIVE. SMALL stays
  defined, because it applies if the precision is better than planned (smaller c).

## 8. Criteria (fixed before registration)

**Preconditions, else INCONCLUSIVE:**
- the registered interval is complete with 223 M010-valid days;
- the positive control passes ("the baseline association was not reproduced" otherwise);
- every check passes: readers, alignment, observability, the locked day list and the bar-use test;
- the A-undefined share is within 5 % per cell;
- at most 5 % of resamples are discarded;
- the synthetic validation passed at registration.

**Per hypothesis** (θ oriented to be positive), the first matching row decides:

| Step | Result | Condition |
|---|---|---|
| 1 | INCONCLUSIVE | A precondition fails |
| 2 | **SUPPORTED** | Holm-significant, **and** θ̂ ≥ 0.15, **and** s · ρ_c > 0 in at least 3 of the 4 cells |
| 3 | SMALL | Holm-significant, and UB < 0.15 |
| 4 | **NOT SUPPORTED** | Not Holm-significant, and UB < 0.15 |
| 5 | INCONCLUSIVE | Otherwise |

- θ̂ < 0 is flagged descriptively as an estimate opposite to the expected direction. It is not a result category.
- **Study result:**
  - **success** if at least one hypothesis is SUPPORTED;
  - **failure** if both are NOT SUPPORTED or SMALL;
  - otherwise **inconclusive**.
- A SUPPORTED hypothesis is recorded as **a path association**, not as a trading result.
- A failed hypothesis is closed and not retested without new evidence.
- An INCONCLUSIVE result does not extend the interval. Any further test needs a new design and new data.
- No threshold, cell, control, horizon or rule is changed after registration.

## 9. Approval gates

1. **G0 — this design.** The design choices are approved (section 12). This revision is for review.
2. **G1 — the implementation plan, then registration.** The plan covers:
   - the script and its tests (synthetic candles, the bar-use test, the validity-before-outcome test);
   - the synthetic validation (section 6.4);
   - the outcome-free coverage and collinearity checks on the opened data;
   - the frozen N and seed.

   The registration commit and time are approved by the user. Before registration, nothing reads data after
   2026-11-24.
3. **G2 — collection** runs until the 223rd valid day, monitored outcome-free. The user then authorizes one scoring.
4. **G3 — the analysis** (A0xx) with the result, the decomposition and the limits, decided by the user.
5. **G4 — any use in trading** (separate, never automatic).
   - A SUPPORTED result is a path association, not a candidate.
   - A trading rule needs its own design and approval. That design must address strike distance, replacement cost
     (D012), pricing (D011) and C6/C8.
   - It then needs its own A021/A022 validation window, which starts after the M010 interval ends and after the
     candidate's freeze.

## 10. Limitations

- **One year, one sample.** A single prospective year may not cover every regime. The result applies to the
  interval observed.
- **Power at the boundary.** At a true θ of exactly 0.15, SUPPORTED is reached about half the time (section 7).
- **60-minute cells.** A spread held to 15:45 is reported only descriptively.
- **Data conventions.**
  - The engine's facts keep the current data format. On many days the first bar is 09:35 (D013a), which affects the
    opening range.
  - Gamma and walls are not used, because of D013.
- **Planning value c.** If the real day-level dependence exceeds 0.5, precision is lower than planned.
- **The asymmetry statistic.** A is bounded and scale-free. Very small excursions give noisy values, which ranks
  limit. U + D = 0 is handled by the pre-set rule.
- **Association, not mechanism.** The hedging-demand and order-flow explanations are not tested.

## 11. Design calls (decided; see section 12)

1. Primary outcome A = (U − D)/(U + D), with U, D, X and R. Realized R and X are descriptive only.
2. Two hypotheses, oriented positive: θ1 = −ρ̄ for the controlled VIX change, and θ2 = +ρ̄ for the signed
   10-minute momentum difference.
3. Controls: the levels `openingRangeEm`, `vix` and `realizedVsImplied30m`, plus the direction benchmarks
   `spxVsVwapPct` and `spxChange30mEm`.
4. Cells: four non-overlapping 60-minute windows from 10:30 to 14:35, with 12 outcome bars each. The horizon to
   15:45 is descriptive.
5. Inference:
   - whole-day 5-day circular block bootstrap, with the statistic recomputed;
   - centred p and basic upper bound;
   - Holm, one-sided 0.05;
   - synthetic validation before registration.
6. Smallest effect 0.15; N = 223 M010-valid days.
7. Criteria: SUPPORTED requires θ̂ ≥ 0.15. An opposite-direction estimate is a descriptive flag. The positive control
   gates the study.
8. Separation:
   - the registration record gives the commit, the time and the time zone;
   - the interval starts at the first open after registration and is registered in full;
   - no candidate freeze during collection;
   - validation windows start after both the M010 interval and a freeze.

## 12. Decisions (user, 2026-12-03)

| # | Decision |
|---|---|
| 1 | **Smallest effect \|ρ̄\| = 0.15.** 0.20 would exclude effects between 0.15 and 0.20 from the research target |
| 2 | **H1 and H2 kept; ADD not added.** |
| 3 | **Four 60-minute cells; 15:45 descriptive only.** The four cells share the day's market, so resampling is by whole days, keeping the four cells together |
| 4 | **No candidate is frozen while M010 collects.** |
| 5 | **N = 223 M010-valid days** accepted as the planning sample size |
| 6 | **Registration** records the commit hash, the time and the time zone. The interval starts at the first open after registration, and every date of it is registered, including dates that are not valid |
| 7 | **Later formal validation** starts at the first open after the end of M010 and after a candidate's freeze. The two windows do not overlap |
| 8 | **G4 stays a separate approval.** A SUPPORTED result is recorded as a path association; any trading use is designed and validated separately |
| 9 | **Approval scope:** the design choices only. Registration and collection are **not** approved. Revision 1 makes four changes: the power numbers become planning approximations; the test direction, bound and classification are unified; the sample and A rules become testable; and the novelty and mechanisms are narrowed |
| 10 | **Revision 1 accepted for review** (user, 2026-12-03). It keeps the 0.15 bar, N = 223 and the classification rules. At a true θ of 0.15, the about 0.80 is the single test's planning probability of rejecting zero, and SUPPORTED (which also needs θ̂ ≥ 0.15) has a planning probability of about one half. SMALL is kept for a precision better than planned |
| 11 | **Order:** before M010 is registered, M011 (the v3 diagnosis from existing records) is designed and reviewed first. M010's prospective sample and its rules on opened data are unaffected |
