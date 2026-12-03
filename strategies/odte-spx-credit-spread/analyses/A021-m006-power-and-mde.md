# A021 — Statistical power, MDE and the acceptance gate (M006)

The full tables are in [research/M006/result-94c08b4.md](../research/M006/result-94c08b4.md) and its `.json`. They
were produced by `scripts/m006-power-mde.py` in the official mode and are unedited. The design is
[research/M006-power-and-mde.md](../research/M006-power-and-mde.md) (revision 2, approved for implementation after two
reviews).

- **Revision 1 of this analysis (2026-12-03),** after the user's review. Four corrections:
  - the 50-day false-acceptance range;
  - required validation length by mechanism and effect;
  - the short-week explanation;
  - the C1/C2/C3/C5 reading.

  The results and the recommendation are unchanged.

## 1. Metadata

- Analysis ID: A021
- Strategy ID: `odte-spx-credit-spread`
- Strategy Version: 3 (official baseline). No candidate is judged.
- **Run:** one official run from the clean commit `94c08b4`.
  - The script and every local module it loads were tracked and unchanged.
  - 2,000 replicates per batch, Python 3.12.10, numpy 1.26.4, 1,920 grid points.
  - Result SHA-256: `.md` `d7351f15…f691`, `.json` `1d2aabce…71c0`.
- **An earlier attempt was stopped by the operating environment:** low system memory, and Claude Code reaped the
  background process. It wrote nothing, so the run above is the only result.
- **Inputs:** 25 existing runs, all fingerprinted in the result:
  - E015, E016 and E017 (A020's runs), four cells each;
  - D015.

  No backtest was run and no raw candle data was read.
- **Data:** 2026-04-01..11-24, already opened, used here for method only. The data after 2026-11-24 stays sealed. The
  script's seal check found no later date anywhere in the inputs.
- Research task: M006. Category: METHOD.
- Analysis Date: 2026-12-03 (revision 1 the same day)
- Analyst / LLM Model: Claude Opus 5.5 (`claude-opus-5-5`)
- Previous Analysis IDs: A001–A020

## 2. Executive Summary

All numbers hold **under the simulation scenarios set in M006**:
- the library of 65 changed-day pairs from three rejected candidates;
- mechanisms A–D;
- the S-all source and the daily scheme, unless stated.

They are not properties of a future candidate.

1. **At 50 days, the current gate passes a candidate with no true effect in about 12–23 % of cases.**
   - **The scenarios:** Δ = 0, mechanisms A, B and C, p = 0.10 or 0.25, N = 50. The six rates are 11.55–23.05 %.
   - **Some longer samples are higher.** At 50 days the six scenarios give 11.55–23.05 %. In some scenarios with
     longer samples the rate is higher, up to 37.70 % (B, p = 0.25, N = 1,000). In others it falls, for example A at
     p = 0.25 goes from 20.35 % at 50 days to 14.80 % at 1,000. See 4.1.
   - **What this means:** a single 50-day VALIDATED is weak evidence on its own.
   - **What it does not mean:** these rates answer "how often does a no-effect candidate pass". They are not the
     probability that a candidate which has passed is false. That depends on how many real improvements are among the
     candidates tried.
2. **The required validation length depends on the mechanism and the target effect.** These are the first grid N with
   80 % power for the paired test at p = 0.25:

   | True gain per validation day | A | B | C (idealized) | D |
   |---|---|---|---|---|
   | +3 | not reached by 1,000 (0.731) | not reached by 1,000 (0.738) | not reached by 1,000 (0.702) | 1,000 |
   | +5 | 500 | 1,000 (0.7985 at 500) | 500 | 250 |

   - **+5 per day** first reaches 80 % at 250–1,000 days in these scenarios, about 13.5–54 months of exchange days.
   - **+3 per day** is not reached by 1,000 days under A, B or C. The grid gives no upper bound for it.
   - **B at +5** is at 79.85 % at 500 days, with a Monte Carlo SE of about 0.9 points. By the pre-set rule it is
     recorded as 1,000. The grid cannot place the threshold between 500 and 1,000 more precisely.
   - **For comparison:** E017's development gain was +3.32 per day, and v3's own mean is 1.96 per day.
3. **The 50-day statistical MDE differs by mechanism.**
   - A: 16.4. B: 17.9.
   - D: 9.7.
   - C: power stays at or below 31.7 % on its reachable grid.
4. **Two criteria act as constraints in a consistent direction.**
   - **C6 (trade frequency 80–120 %)** blocks gains that come from added trades. Under mechanism D, P(VALIDATED) is
     ≈ 0 at p ≥ 0.25, even at large Δ.
   - **C8 (near-strike rate not higher)** fails often when the gain does not change the library's path profile
     (mechanism A, p = 0.25). Its failure rate rises with N:
     - 54.0–56.8 % at N = 50;
     - 61.7–65.9 % at N = 250;
     - 73.5–75.6 % at N = 1,000.
5. **v3's own positive expectancy is not established by the data so far.** The combined mean is 1.96 per day with a
   standard deviation of 54.72. A test for a mean above 0 has power about 0.31 even at 1,000 days.
6. **Daily and weekly blocks give close results, but by construction this tells little.** The simulated candidate
   differences are drawn independently of the week, so the paired-difference sum has the same distribution under both
   schemes. Their agreement does not show that a real candidate keeps the same power in consecutive market
   conditions.

## 3. Checks (stages 1–4, all PASS)

- **Stage 1:**
  - 25 runs, all COMPLETED, with SHA-256 recorded;
  - seal: no date after 2026-11-24 anywhere in any input.
- **Stage 2:**
  - no unresolved trade in any run or cell;
  - every cell run has the base run's traced days and entry identities;
  - v3 equals D015 on every source span;
  - the day pool is 146 days.
  - The library has 7/18/27/13 pairs with base-cell sums of −234.634, −731.041, +315.460 and −284.323. The published
    sums are −234.64, −731.04, +315.46 and −284.32, within the one-cent tolerance. There are 65 pairs on 50 distinct
    dates.
- **Stage 3:** A017, A018, A019 and A020 are reproduced, criterion by criterion and verdict by verdict, each by its
  own rules.
- **Stage 4:**
  - at p = 0, every replicate is INSUFFICIENT;
  - calibration holds for all four mechanisms;
  - a dropped added loss under C leaves the changed days;
  - daily and weekly give identical per-sample difference sums;
  - the null size is 0.043–0.067 at R = 300.
- **Null size on the full grid** (independent batch, 2,000 replicates): 0.036–0.067 for every mechanism, N and p, in
  both schemes.

## 4. Results

### 4.1 False acceptance (P(VALIDATED) when the true effect is zero or negative; S-all, daily)

| Mechanism | p | N = 50, Δ 0 | N = 250, Δ 0 | N = 1000, Δ 0 | N = 50, Δ −3 |
|---|---|---|---|---|---|
| A | 0.10 | 0.123 | 0.20 | 0.15 | 0.02 |
| A | 0.25 | 0.204 | 0.20 | 0.15 | 0.12 |
| B | 0.10 | 0.116 | 0.25 | 0.28 | 0.04 |
| B | 0.25 | 0.231 | 0.32 | 0.377 | 0.11 |
| C | 0.10 | 0.137 | 0.23 | 0.28 | 0.04 (B) |
| C | 0.25 | 0.221 | 0.32 | 0.36 | 0.11 (B) |
| D | 0.10 | 0.07 | 0.09 | 0.04 | 0.01 |

- **Low rates are not selectivity.** At p = 0.5, or under D at p = 0.25, false acceptance is low because C6 blocks
  almost everything, not because the gate is selective.
- **Growth with N, under B and C only.** Under B and C the rate at Δ = 0 grows with N. Under A and D it does not: A
  at p = 0.25 falls from 20.35 % at 50 days to 14.80 % at 1,000. The P&L criteria are coin flips at Δ = 0, while
  the day-count and minimum rules block less often as the sample grows.

### 4.2 Gate pass rate when the effect is real (S-all, daily; first grid Δ with P(VALIDATED) ≥ 80 %)

| Mechanism | p | N = 50 | N = 100 | N = 250 | N = 1000 |
|---|---|---|---|---|---|
| A | 0.10–0.50 | below 80 % (max 0.39) | below | below | below |
| B | 0.10 | below (max 0.57) | 8 | 5 | 2 |
| B | 0.25 | 20 | 12 | 5 | 2 |
| B | 0.50 | below (max 0.49) | below | below | below |
| C (idealized) | 0.25 | below (max 0.69; Δ ≥ 12 unreachable) | 8 | 5 | 3 |
| D | 0.10 | below (max 0.34) | 5 | 5 | 3 |
| D | 0.25 / 0.50 | ≈ 0 | ≈ 0 | ≈ 0 | ≈ 0 |

- **The gate can reach 80 % at a smaller Δ than the statistical test.** For example, B at p = 0.25 and N = 250
  reaches it at Δ = 5, against a statistical MDE of 7.27.
- This comes from the same leniency that produces the false acceptance in 4.1. It is not extra sensitivity.

### 4.3 Which criteria reject genuinely improved candidates (p = 0.25)

Each criterion is ranked by the mean gain in P(VALIDATED) from removing it alone, over the reachable Δ > 0.

| Mechanism | N = 50 | N = 250 |
|---|---|---|
| A | C8 0.25, C4 0.04, C6 0.03 | C8 0.46, C4 0.03 |
| B | C8 0.08, C4 0.04, C7 0.04, C6 0.03 | C8 0.05, C4 0.04 |
| C | C8 0.10, C4 0.05, C7 0.04 | C8 0.08, C4 0.06 |
| D | C6 0.39 | C6 0.48 |

- **Removing C1, C2, C3 or C5 alone changes the pass rate little.** This does **not** show that the four criteria
  behave as one.
  - Their individual verdicts can differ substantially. Under D at N = 250, p = 0.25 and Δ = +1, C1 fails in 29.4 %
    of samples and C2 in 66.55 %, so the two disagree in at least 37.15 % of them.
  - Other criteria can block those samples, which hides the effect of removing one.
  - Treating the four as report-only would first need a joint removal of all four, or their pairwise disagreement
    rates. M006 did not compute either.
- **C7 matters at small N.** At N = 50, the early rejection on C7 (row 2) decides up to 15–26 % of improved samples.
  At N = 250 it decides 1–12 %.
- **Row 3 (C1) at small Δ.** It decides about a quarter to a third of the samples at Δ = 1, falling to 0 by
  Δ = 8–12.
- **C8 under A grows with N** (section 2, item 4). The library's candidates have a higher near-strike rate than v3,
  and more days make that difference consistently visible.

### 4.4 Statistical MDE and required sample (S-all, daily; power given the simulated distribution)

| Mechanism | p | MDE at N = 50 | 100 | 250 | 1000 | Normal approx. at 250 |
|---|---|---|---|---|---|---|
| A | 0.10 | 11.7 | 7.6 | 4.5 | 2.2 | 4.1 |
| A | 0.25 | 16.4 | 11.0 | 6.8 | 3.6 | 6.4 |
| B | 0.10 | 12.9 | 8.5 | 4.6 | 2.2 | 4.2 |
| B | 0.25 | 17.9 | 11.1 | 7.3 | 3.5 | 6.7 |
| B | 0.50 | above 20 | 16.8 | 10.4 | 4.8 | 9.4 |
| C | 0.25 | below 80 % (max 0.317, Δ 8) | below (max 0.57) | 6.7 | 3.7 | 6.7 |
| D | 0.10 | below (max 0.64 at 5) | 4.6 | 2.7 | 1.6 | 3.0 |
| D | 0.25 | 9.7 | 7.0 | 4.6 | 2.5 | 4.7 |

- **Units and interpolation.** Values are per validation day, interpolated between adjacent reachable grid points.
  Per 100 days they are 100 times larger.
- **The normal approximation** agrees within about 12 %.
- **Required length by mechanism and effect** is in section 2, item 2. The full table is in the result's "Required N"
  section.
- **The test is scenario-specific.** M006 uses each scenario's own simulated null critical value. A future candidate
  would need a test written down in advance: how it is built from the actual paired daily P&L, and when it is decided.

### 4.5 Sensitivity (p = 0.25, N = 50 and 250)

- **S-dev:** close to S-all.
- **S-ref:** only 13 pairs.
  - Its gate rates are much lower (B at most 0.13 at N = 50).
  - It is non-monotonic in Δ, because the tilt concentrates on the few large reference pairs.
  - This is flagged, not interpreted.
- **S-switch:** caps B at about 0.50 at N = 250. In this scenario, a validation sample that lands in one unknown
  period halves the pass rate. It is a scenario, not an estimate of how often regimes change.

### 4.6 v3 for reference (descriptive)

| Period | Base-cell mean per day | SD | Days to show the mean above 0 (80 %) |
|---|---|---|---|
| Combined (146 days) | 1.96 | 54.72 | not reached by 1,000 (power 0.31 daily; 0.33 weekly) |
| Development (95) | −5.00 | 57.24 | not applicable |
| Reference (51) | 14.93 | 47.53 | 100 (daily) / 50 (weekly) |

- **The reference-period gap between schemes is not explained by a higher mean.** The user's independent recursion
  over the implementation, at N = 50, gives these values:

  | Scheme | Expected mean | SE of the sample mean |
  |---|---|---|
  | Daily | 14.93 | 6.66 |
  | Weekly | 15.04 | 5.65 |

  - The weekly distribution is clearly narrower, and the same scheme also generates the de-meaned null.
  - So the gap is mainly about the spread of the weekly sample mean on this short pool, not about a shifted mean.

## 6. Data Quality & Reliability

- **Implementation: HIGH.**
  - Stages 1–4 passed, and the historical scoring reproduced exactly.
  - One independent review found no correctness bug, and its findings were fixed with tests.
  - The run is reproducible from `94c08b4` with fixed seeds. The user's review rechecked all 1,920 grid points, the
    hashes and the sampling.
- **Model: MODERATE to LOW.**
  - **The library** is 65 pairs from three rejected entry-rule candidates. A future candidate of another kind may
    change different days in a different way.
  - **The mechanisms are models.** C is idealized, because it drops trades by their realized loss. A keeps the
    library's path profile, which is why C8 dominates under A.
  - **The pool** is 146 days. Tails beyond those days are absent, and N = 1,000 is a resampled extrapolation.
- **The weekly scheme:**
  - **How it samples.** It draws whole weeks with equal probability, concatenates them, and cuts the last week at N.
    A complete short week and a complete five-day week each contribute every one of their days once. The per-day
    weight differences in a finite sample come from the final cut and from where days sit within weeks, so they are
    not a systematic upweighting of every short-week day.
  - **What it cannot show.** Candidate differences are drawn independently of the week, so the scheme cannot show
    whether a real candidate's power holds under consecutive market conditions (section 2, item 6).
- **Pricing** is simulated, with the same four cells as before.
- **The two periods** are sensitivity scenarios, not an estimate of regime variance.

## 9. Diagnosis

- **Detectable effects.**
  - The entry-rule changes tested so far had observed effects of about −8 to +3 per day.
  - At 50 days and p = 0.25, the paired test detects effects of about 16–18 per day under A or B (about 10 under D).
    That is roughly five to nine times v3's own mean daily P&L.
  - The validation step was underpowered for the effects it was asked to confirm.
- **The gate:**
  - **The P&L criteria are lenient together.** At 50 days and no effect, the six scenarios pass 11.55–23.05 % of
    candidates. Some scenarios with longer samples are higher, up to 37.70 % (B, p = 0.25, N = 1,000).
  - **C6 and C8 constrain consistently.** They reject frequency-changing and path-changing improvements in a
    consistent direction.
  - **Verdicts depend on how a candidate trades.** They depend on how it changes trading (frequency, path profile)
    as much as on how much it improves P&L.
- **v3's own edge.** 1.96 per day with an SD of 54.72 over 146 days does not establish a positive expectancy on this
  data and this pricing.

## 11. Recommended Next Step (for the user's decision)

1. **v3 stays the official baseline.** M006 changes nothing, and the eight criteria stay as they are until the user
   decides. Small entry-rule experiments stay paused.
2. **Treat a single 50-day VALIDATED with caution.** In these scenarios, a no-effect candidate passes the current gate
   in about 12–23 % of 50-day samples.
   - This is not the probability that a passed candidate is false.
3. **Decide the validation protocol before any new candidate or architecture design,** in this order:
   - **(a) The primary test.** Pre-specify a paired test and the smallest gain per validation day worth adopting.
     State how the test is built from the actual paired daily P&L and when it is decided.
   - **(c) The length.** Use the per-mechanism table (section 2, item 2) to judge whether the matching validation
     length is affordable.
   - **(b) The risk tolerances for C6 and C8.** This is a separate decision for the user: keep them as vetoes
     knowingly, or set stated tolerances.
   - **The other P&L criteria.** Before treating C1/C2/C3/C5 as report-only, compute their joint removal and pairwise
     disagreement (section 4.3).
   - **(d) Larger expected effects.** If the target is about +3 per day and the available window is about 50 days,
     the data supports (d) directly: research changes with larger expected per-day effects or a larger share of days
     changed, rather than small entry-rule tweaks.
4. **Data:** the data after 2026-11-24 stays sealed. The opened data serves exploration only.
5. **Records:** the result files stay unedited, and this analysis is not changed after approval.

## 13. Final Recommendation

**KEEP_CURRENT** (v3 unchanged, eight criteria unchanged, small entry-rule experiments paused).
- M006 shows that the current validation step cannot detect the effect sizes under study, and that its error rates
  are unbalanced.
- The next decision is the validation protocol (step 3), before the strategy architecture is reconsidered.

### Human Decision

**APPROVED: KEEP_CURRENT**, with the validation protocol for the next candidate (user, 2026-12-03). The three values
(+8 per day, 250 days, the C6/C8 tolerances) are the user's research choices for this round. They are not optimal
parameters computed by M006.

1. **Baseline:** v3 stays the official baseline.
2. **Primary metric:** the paired daily net P&L difference in the base cell (1.0, 1.0).
   - For each valid day, d_t = candidate net P&L_t − v3 net P&L_t.
   - Both arms use the same position unit and a cost model frozen in advance.
   - A valid day on which neither arm trades counts as 0. A day on which only one arm trades is included.
3. **Primary test:** one-sided, 5 % level, a paired block bootstrap testing whether the mean improvement is above 0.
   - Order d_t by date and subtract the sample mean.
   - Resample circularly in blocks of 5 consecutive valid days, concatenated to 250 days.
   - Fixed seed 20261203, 20,000 resamples.
   - With k the number of resampled means ≥ the observed mean, p = (k + 1) / 20001.
4. **Adoption** requires all three:
   - p ≤ 0.05;
   - an observed mean improvement ≥ +8 USD per valid day;
   - all eight current criteria passing.

   - **What M006's power does not give.** A true effect of exactly +8 can still show an observed mean below +8, so
     M006's 80 % power is not the final adoption rate.
   - **Reporting.** The report lists the three results separately, so that insufficient evidence, too small a gain
     and a failed risk constraint can be told apart.
5. **Validation period:**
   - **The sample:** the first 250 consecutive valid paired days after a start registered in advance. Validity is
     judged by data-quality rules frozen in advance.
   - **Start rule** (user, 2026-12-03):
     1. First, everything is frozen: the candidate rules, the configuration, the cost model, the test code and the
        data-quality rules.
     2. The commit hash and the freeze time are recorded.
     3. The sample starts at the first trading session that opens after the freeze, and takes the first 250 valid
        paired days in date order.
     - **Why the first opening session:** a freeze during a session leaves that day entirely out of the validation.
     - **The five sealed days are excluded.** 2026-11-25..12-02 stay sealed and are not among the 250 days.
     - **Why:** the user prefers to be able to show later that the candidate was designed before the whole
       validation period, over saving about a week.
     - **No start date is set now.**
   - **One decision at the end only.** There is no early pass on interim results, and no extension when the result
     narrowly misses.
   - **One candidate per sealed batch.** Each batch of sealed data formally judges one candidate frozen in advance.
   - **Calendar time.** At the historical usable ratio, 250 valid days take about 283 exchange trading days, about
     13.5 months.
   - **Basis:** at p = 0.25 and a true gain of +8, the M006 paired test first reaches 80 % power at 250 days under A,
     B and C, and at 100 days under D. M006 used each scenario's own null critical value, so the new five-day block
     test's false-positive rate and power still have to be checked on the opened data.
6. **C6, trade frequency:** kept at 80–120 % of v3's trades over the same period, both ends included.
   - Cost accepted: a candidate whose gain comes mainly from many more trades can be rejected even with a
     significantly better net P&L. This round studies improvements with a trade frequency comparable to v3's.
7. **C8, near the short strike:** the allowed increase over v3 is 0 percentage points.
   - It keeps the current definition: signed distance ≤ 0.5 EM at 60 minutes after entry, with the current
     denominators and missing-observation rules.
   - Cost accepted: a single extra near-strike observation can fail it. The constraint stays until there is
     independent evidence for pricing the risk increase.
8. **The other criteria.** The eight criteria keep issuing their gate result under the current rules. C1/C2/C3/C5
   keep their decision role for now.
