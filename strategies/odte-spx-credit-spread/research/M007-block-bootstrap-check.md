# M007 — Checking the five-day block bootstrap primary test: design

- Status: **APPROVED for implementation, revision 2** (user, 2026-12-03, second review).
  - The main test, the stream, the scenario grids and the bounds are final.
  - Two self-checks in section 6.4 were corrected in the user's wording, with no further review needed: the pooled
    transition check with path residuals, and the C drop-reuse case.
  - The official run needs a clean commit, which is the user's call.
  - Revision 1 followed the first review.
- **From:** the user's decision on A021 (2026-12-03), which fixed the validation protocol for the next candidate:
  - the base-cell paired daily difference d_t;
  - a one-sided 5 % circular 5-day block bootstrap with 20,000 resamples and seed 20261203;
  - adoption only with p ≤ 0.05, an observed mean ≥ +8 USD per valid day, and all eight criteria;
  - 250 consecutive valid days;
  - C6 at 80–120 % and C8 with a zero increase.

  The protocol requires the block test's false-positive rate and power to be checked on the opened data before it
  is used.
- Category: METHOD (validation protocol check)

## 1. Questions

1. **False positives.** At a true Δ = 0 (and Δ = −3), how often does the frozen test give p ≤ 0.05?
2. **Power.** At true Δ = +3, +5, +8, +10 and +12 per valid day, how often does it give p ≤ 0.05?
3. **Joint adoption rate.** On each simulated 250-day path, three items are computed on the same P&L path:
   - the primary test;
   - the effect bar (observed mean ≥ +8);
   - the eight criteria.

   Each pass rate is reported, and so is the rate at which all three pass. The items are not multiplied together.
   At Δ = +8, the effect-bar rate is set against the "about one half" normal approximation.
4. **Consecutive market conditions.** Does the answer change when daily differences come in runs? M006 removed
   within-week correlation of the differences by design, so it cannot check the main reason for 5-day blocks.

M007 checks the frozen protocol. It does not tune it: block length, level, resample count, seed, +8, 250 days, C6 and
C8 stay as decided. Section 8 states in advance what is reported if a bound is not met.

## 2. Out of scope and data boundary

- **Read-only.** No backtest, no engine or strategy change, no candidate.
- **Opened material only, up to 2026-11-24.**
  - This means the 25 runs used by M006, plus the M006 result files for the anchors.
  - No raw candle data and nothing dated after 2026-11-24 is read.
  - M006's seal check is reused, and the script stops on any later date.
- **No alternative test.** No other block length or bootstrap variant is computed, even as a diagnostic, so that no
  alternative can be chosen after seeing results.

## 3. The test under check (frozen, as in A021)

For one 250-day path with differences d_1..d_250 in date order (base cell, candidate − v3, 0 when neither trades):

1. **Observed mean:** m = mean(d).
2. **De-meaning:** e_t = d_t − m.
3. **Block sums:** S_j = e_j + … + e_{j+4}, with indices mod 250, for j = 0..249.
4. **Resamples:** each resample takes 50 block starts from the frozen matrix. Its mean is
   (S_{j1} + … + S_{j50}) / 250. There are 20,000 resamples.
5. **p-value:** k = #(resampled mean ≥ m), with ties counted; p = (k + 1) / 20001.
   - **k is evaluated in exact arithmetic on the float64 values of d** (implementation review, 2026-12-03). Each
     resample covers exactly 250 day positions, so "resampled mean of e ≥ m" is the same as "the resampled raw total
     T_b ≥ 2·Σd".
   - A float comparison let summation order flip ties. The user's counterexample: +7 on days 1, 41 and 81, giving an
     exact k of 1,531, while chunked float sums gave 957–1,490.
   - The fast float product still decides the rows that are clearly above or below the threshold. Rows within a
     generous rounding bound are recomputed with exact integers.
   - This adds no tolerance to the test: k equals the literal definition computed in exact rational arithmetic.
6. **Decision:** the test passes when p ≤ 0.05, which is exactly k ≤ 999:
   - (999 + 1) / 20001 = 0.049998;
   - (1000 + 1) / 20001 = 0.050047.

**The frozen random stream** (agreed in the first review):

| Item | Value |
|---|---|
| Library | NumPy 1.26.4, `numpy.random.default_rng(20261203)`, bit generator PCG64 |
| Call | one call: `integers(0, 250, size=(20000, 50), dtype=numpy.int64)` (endpoint excluded) |
| Use | the same matrix for every path |
| Hash | SHA-256 of the matrix as little-endian int64 in C (row-major) order: `1aa089637ba40321efd7baa8970dbe661b56bfaf36f0cac0f9e0d4c0aa3f068c` |

- **The hash is a check.** It was computed once when this design was written, and the script must reproduce it.
- **Why freeze it.** This makes the test a fixed function of d. It is the test code that the protocol freezes with
  the candidate, and M007 checks exactly this function.

**Implementation** (no change to the test):
- Each resample's mean is w_b · S / 250, where w_b counts the starts drawn.
- Many paths are computed at once as S @ Wᵀ / 250, in chunks.
- The chunk size must not change any path's k. A test checks this (section 6).

## 4. Simulated paths

M006's machinery is reused unchanged:
- the day pool (146 traced v3 days, 4 cells);
- the changed-day library (65 pairs);
- mechanisms A–D with their Δ / p calibration;
- the eight-criterion scorer with the reference verdict table.

**N = 250 throughout** (the protocol length).

**Reachability, as in M006:**
- Each point is first calibrated at δ = Δ / p.
- An unreachable point is marked **UNREACHABLE**. It stays in the tables with empty probabilities and no bound
  judgement. It is not skipped, set to 0 or extrapolated.
- Mechanism C at Δ < 0 uses mechanism B's results, labelled "B".

### 4.1 Scenario I — independent differences (M006, the comparison)

- **What is simulated:** as M006. Each day draws a pair independently with probability p.
- **Base path:** daily and weekly.
- **Grid:**
  - mechanisms A, B, C and D;
  - p ∈ {0.10, 0.25, 0.50};
  - Δ ∈ {−3, 0, +3, +5, +8, +10, +12}.

### 4.2 Scenario II — differences in runs (consecutive market conditions)

**The base path:** weekly blocks of real v3 days. This keeps v3's own serial structure.

**Two different events.** As in M006, *drawing* a pair is not the same as a *changed* day.
- The draw flag says a pair was drawn.
- A day is changed when the transformed entry identities differ.
- Example: under C, a drawn added losing trade can be dropped. Then the candidate's and v3's identities are equal and
  the day is not changed.

**The draw flag** follows a two-state Markov chain:
- the first day is drawn with probability p (a Bernoulli trial);
- P(drawn tomorrow | drawn today) = ρ + (1 − ρ)·p;
- P(drawn tomorrow | not drawn today) = (1 − ρ)·p.
- Its stationary rate is p and its lag-1 correlation is ρ.

**The pair:**
- On a drawn day that follows a drawn day, the previous day's pair is reused with probability ρ.
- Otherwise a fresh pair is drawn from the calibrated probabilities.
- Under C, a reused pair also reuses its drop decision. A fresh pair gets a fresh drop decision.

**The marginal distribution is unchanged.** The draw rate and the pair distribution keep their stationary values, so
the Δ / p calibration and the meaning of Δ are the same as in Scenario I. Only the dependence changes: differences
come in runs.

**Grid:**
- mechanisms A–D;
- p = 0.25;
- the same Δ values;
- ρ ∈ {0, 0.5, 0.8}.

### 4.3 Descriptive anchor for dependence (no tuning)

- **What is computed.** For the three real paired series (E015 and E016 over 95 days, E017 over 146 days):
  - the lag-1 to lag-5 autocorrelations of d_t;
  - the ratio Var(5-day sums) / (5·Var(d_t)).
- **Use.** These are reported beside the ρ grid. They do not change it. Series this short estimate dependence
  poorly, and the output says so.

## 5. Outputs (per reachable point; R = 4,000 independent paths)

The unit of Monte Carlo error is one independent 250-day path. Every probability is reported with its estimate,
its integer count out of R, and its SE √(x(1 − x)/R).

1. **The test:** P(p ≤ 0.05).
   - At Δ ≤ 0 this is the false-positive rate.
   - At Δ > 0 it is the power.
2. **The effect bar:** P(observed mean ≥ 8).
3. **The eight criteria:** P(all eight pass), that is the reference verdict VALIDATED. INSUFFICIENT counts as not
   passing.
4. **All three:** P(test ∧ effect bar ∧ eight criteria). The pairwise rates are also reported.
5. **Rates and injected effect:**
   - the draw rate;
   - the changed rate (transformed identities differ), separately;
   - the injected improvement, which is the mean over paths of each path's mean d. It is reported with its
     path-level SE against Δ.
6. **The SD of the 250-day mean.**
   - In Scenario I only, it is compared with the A021 approximation of about 2.6–2.7 per day, which was derived for
     independent differences.
   - In Scenario II, its own simulated SD is reported, with no such comparison.
7. **Normal-approximation fit.** Φ((Δ − 8) / SD) is printed next to the simulated effect-bar rate for every Δ, using
   the simulated SD of that point. It measures how well the normal approximation fits the effect-bar pass rate.
8. **Descriptive:** the realized lag-1 correlation of d in the simulated paths.

**Size of the run:**
- About 168 points for Scenario I and 84 for Scenario II, minus the unreachable ones.
- Simulation seeds are keyed by point and role as in M006, and are distinct from the test's frozen stream.

## 6. Order of work and self-checks (before any reported number)

1. **M006 stages 1–3, reused:**
   - inputs and the seal;
   - four-cell reconciliation and the library;
   - historical scoring.

   Any failure stops the run.
2. **The test implementation:**
   - **Against a direct loop.** On fixed hand-made series, the vectorized k equals a direct loop implementation of
     section 3 exactly.
   - **Edge cases:**
     - all-zero d gives k = 20000 and p = 1;
     - a wrap-around case checks the circular indexing;
     - a constant shift of d leaves the resampled distribution unchanged.
   - **The boundary:** a constructed k = 999 passes and k = 1000 fails.
   - **Chunking:** chunk sizes 1, 7 and 500 give identical k for every path.
3. **The random stream:** the regenerated matrix has dtype int64, shape (20000, 50), values in [0, 249], and the
   SHA-256 in section 3. A mismatch, for example from a different NumPy version, stops the run.
4. **Scenario II mechanics.** These run at each ρ, p = 0.25, Δ = +8, under all four mechanisms, with 4,000 paths.
   Tolerances use path-level SEs, never day counts treated as independent.
   - **Draw-flag transitions** (revised in the second review):
     - The first-day draw rate is p within 4 SE.
     - For each starting state s (drawn, or not drawn):
       - Y_i is the number of transitions from s to "drawn" on path i, and M_i is the number of transitions out of
         s on path i.
       - q is the target probability.
       - **Shown:** the pooled estimate ΣY_i / ΣM_i.
       - **Checked:** the path residual U_i = Y_i − q·M_i, which must satisfy |mean(U)| ≤ 4·sd(U)/√4000.
     - This keeps a path-level SE, and a path with no transition out of s simply contributes U_i = 0.
     - **Why not average per-path ratios:** that estimator is biased. At p = 0.25, ρ = 0.8 and N = 250, its expectation
       is about 0.838 against a target of 0.85, about 14 SE away.
   - **Reuse of C's drop decision** (added in the second review): a fixed hand-made case with two consecutive drawn
     days.
     - **Reuse case.**
       - On day 2 the chain is forced to reuse day 1's pair, an added losing trade.
       - Day 2 is given a drop uniform that would give the opposite decision if it were wrongly used.
       - Day 2 must inherit day 1's drop decision, transformed identity and daily difference.
     - **Fresh case.** The same inputs, but with a fresh draw forced on day 2. Day 2's own uniform must now decide.
   - **Fresh pair draws.**
     - Only fresh draws are counted (reuse events excluded). Given the chain, fresh draws are independent draws from
       the calibrated probabilities, so a chi-square test on them is valid.
     - Pairs with probability 0 are excluded from the test, and their count must be exactly 0.
     - Categories with an expected count below 5 are pooled into one bin.
     - Pass when p > 0.001.
   - **Injected effect.** The mean over paths of each path's mean d equals Δ within 4 path-level SE. This checks the
     Δ / p calibration, C's drop decisions and their reuse together.
   - **ρ = 0 against Scenario I, path by path.**
     - Both implementations get the same inputs: the base index, draw flags, pair indices and drop uniforms.
     - Every path must give identical d, test decision, effect-bar decision, eight-criterion verdict and joint
       decision.
5. **The full grid,** only after 1–4 pass.

**Output:**
- One result file, `research/M007/result-<commit>.md`, plus a `.json`. They are written create-only from a clean
  commit, as in M006.
- Analysis A022 follows.

## 7. Bounds (fixed now; judged on integer counts out of R = 4,000)

1. **False positives.** At every reachable Scenario I point with Δ = 0, at most 240 of 4,000 paths reject (6.0 %).
2. **Power.** At Scenario I, p = 0.25, Δ = +8, under A, B and C, at least 3,120 of 4,000 paths reject (78.0 %).
   - **What meeting this bound means.** It means the M007 preset bound is met. It does not mean 80 % power was
     shown.
3. **Dependence.** At Scenario II, Δ = 0, ρ = 0.5 and 0.8, the same 240-of-4,000 bound is reported as met or not
   met.
4. **The joint adoption rate has no bound.** It is reported, not judged.

**Wording:** each point is reported with its estimate, count and SE, and summarised as "meets / does not meet the
M007 preset bound".

**Many points are judged,** so a crossing at one point can be Monte Carlo noise. Every crossing is still reported as
it is and returned to the user, with the raw results kept. It is not explained away.

## 8. What happens if a bound is not met (fixed now)

Within M007 there is no change to block length, level, resample count, the frozen stream, the +8 bar, 250 days, C6,
C8 or the verdict rules. The decision returns to the user:

| Finding | Reported as |
|---|---|
| More than 240/4,000 rejections at Δ = 0 at any reachable Scenario I point | "Does not meet the M007 false-positive bound at these points." The count, estimate and SE are given for each point. |
| Only in Scenario II | "Does not meet the bound when differences come in runs." It is listed by ρ, with the real-series anchors beside it. |
| Fewer than 3,120/4,000 at Δ = +8 under A, B or C (Scenario I, p = 0.25) | "Does not meet the M007 power bound for +8 at 250 days in these scenarios." It is given for each mechanism. |
| A bound point that is unreachable | "Not evaluable (UNREACHABLE)", with no judgement. |
| The joint adoption rate | No judgement. The three items, the pairs and all three are listed. |

Any change to the protocol is a new design, reviewed before it is run on the same opened data.

## 9. Implementation (for the plan)

- **Script:** `scripts/m007-block-bootstrap-check.py`, with tests in `scripts/test_m007_block_bootstrap_check.py`.
- **Reuse:** it loads `m006-power-mde.py` with `_load` for the inputs, the library, the calibration and the scorer.
- **Traceability:**
  - Before the official run, the dependencies are enumerated **from the M007 entry script**, with
    `local_modules(start=<M007 script>)`. M006's `trace_problems()` starts from its own file and would miss the new
    entry.
  - Every file found must be tracked by HEAD and unchanged.
- **Memory:** the bootstrap is computed in chunks of no more than about 500 paths × 20,000 resamples. The previous
  background run was stopped by low system memory.

## 10. Limitations

- **The library** has 65 pairs from three rejected entry-rule candidates. A future candidate may change other days
  in other ways.
- **The dependence model** is a simple Markov persistence with three preset strengths. Real dependence may be
  stronger, longer or tied to market regimes. Two short periods cannot estimate it.
- **The pool** has 146 days. Tails beyond them are absent.
- **Pricing** is simulated, with the same base cell as the protocol.
- **"USD per valid day"** is the run files' net P&L per position unit. The protocol's frozen position unit and cost
  model must match these units, or the +8 bar has to be restated before use.

## 11. Design calls (agreed in the first review, kept)

1. The frozen stream, now fully specified in section 3.
2. Scenario I grid: p ∈ {0.10, 0.25, 0.50}, both base schemes, Δ ∈ {−3, 0, 3, 5, 8, 10, 12}.
3. Scenario II: Markov persistence on the draw flag and pair reuse, ρ ∈ {0, 0.5, 0.8}, p = 0.25, a weekly base
   path.
4. R = 4,000 independent paths per point.
5. Bounds in integer counts: 240/4,000 and 3,120/4,000. There is no bound on the joint rate.
6. No alternative test or block length.
7. The eight criteria pass only on the reference verdict VALIDATED; INSUFFICIENT counts as not passing.

## Implementation review (2026-12-03) — the user's review and one independent reviewer

The official grid waits for the user. Fixes:
1. **Ties (blocking).** k is now exact (section 3).
   - Regression tests: the tie path gives 1,531 for every row at chunk sizes 1, 7 and 500. The exact-rational loop
     and an independent integer count give the same value. Tie-rich fractional series also agree.
   - The self-check now includes both the tie path and tie-rich series.
2. **The ρ = 0 check goes through the formal entry.** Both scenarios are built by `simulate_point` from the same raw
   random inputs: base index, draw uniforms, reuse uniforms, fresh pairs and drop uniforms.
   - At ρ = 0, every path is identical (4,000 paths per mechanism), and ρ = 0.8 on the same inputs differs.
   - A conditional reuse-rate check, P(reuse | drawn after drawn) against ρ with path residuals, was added. A chain
     that never reuses fails it.
3. **No overwriting in self-test mode.**
   - Both modes refuse an existing output file.
   - Both refuse the same path for the Markdown and the JSON.
   - Both write create-only.
4. **Minor findings from the independent review, fixed:**
   - the drop-reuse check also compares the identity;
   - a constant-shift self-check was added;
   - the report no longer crashes on a zero-variance anchor series;
   - the normal-fit table covers every reachable Δ and shows the A021 SD reference for Scenario I only;
   - two tests were strengthened, and a test was added for an official name without the commit.
5. **The user's second review: a near-threshold row was missed.**
   - The "above" and "near" branches used different float expressions, so a row could fall in neither.
     Counterexample: d[0] = 8.0, d[40] = 0.00002000999999952; the exact k is 2,456, while the script gave 2,267.
   - Now one difference decides above, below and near, which are exclusive and exhaustive, and every near row is
     recomputed exactly.
   - Regression test and self-check: 2,456 at chunk sizes 1, 7 and 500, equal to the exact rational loop. The
     earlier 1,531 case is kept.
6. **Minor findings deferred:**
   - the k = 999/1000 boundary is tested on constants, not on a constructed series;
   - Monte Carlo SEs and pairwise rates beyond Δ = +8 are in the JSON only;
   - bounds are absolute counts, which is right only at R = 4,000, and the script fixes R = 4,000;
   - the writes are not atomic, as in M006.

## First review (2026-12-03) — findings and changes

1. **A draw is not a change.**
   - The Markov chain controls the draw flag, with the first day a Bernoulli(p) trial.
   - The draw rate and the changed rate are reported separately, and only the draw rate is checked against p.
   - The injected effect is checked per path against Δ. This also checks C's drop decisions and their reuse
     (sections 4.2, 5, 6.4).
2. **The self-checks use the path as the unit.**
   - The day-level chi-square is replaced by checks with path-level SEs: the two transition probabilities, and the
     fresh pair draws only (reuse excluded, zero-probability pairs excluded, sparse categories pooled).
   - The ρ = 0 check now compares the two implementations path by path on the same inputs, including the eight
     criteria and the joint decision (section 6.4).
3. **Reachability.**
   - Unreachable points are marked UNREACHABLE, with empty probabilities and no judgement. C's negative Δ uses B,
     labelled.
   - The 2.6–2.7 SD comparison is limited to Scenario I.
   - Φ((Δ − 8) / SD) uses the simulated SD, as a fit of the normal approximation (sections 4, 5, 8).
4. **Bounds** are judged on integer counts, 240/4,000 and 3,120/4,000. The wording is "meets / does not meet the M007
   preset bound", and every crossing is returned with the raw results (section 7).
5. **The stream** is now fully specified:
   - NumPy 1.26.4, PCG64, int64;
   - little-endian C-order bytes, with the expected SHA-256 recorded;
   - boundary tests at k = 999 and 1000;
   - chunk-invariance tests (sections 3, 6.2–6.3).
6. **Traceability** enumerates from the M007 entry script (section 9).
