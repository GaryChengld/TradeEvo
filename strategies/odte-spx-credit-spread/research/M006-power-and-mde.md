# M006 — Statistical power, minimum detectable effect and the acceptance gate: design

- Status: **APPROVED for implementation (tasks 1–6), revision 2** (user, 2026-12-03, second review). The
  official grid runs only after the user has checked the self-test and had the script committed. Revision 1
  followed the first review: the direction and main grid were kept, and the simulation rules were revised.
- From: the user's decision on A020 (2026-12-03).
  - Approve A020: KEEP_CURRENT, E017 NOT VALIDATED, v3 stays the official baseline.
  - Pause incremental entry-rule experiments, and start with a power and MDE analysis.
  - Include the joint probability of passing all eight criteria.
  - Estimate false acceptance and false rejection under the current criteria.
  - When simulating, keep the dependence between daily P&L, trade frequency, price-path metrics and the four pricing
    cells.
  - Define how a true improvement of +X is introduced, with more than one mechanism.
  - Compare daily and weekly block bootstraps. The two historical periods are sensitivity scenarios, not an estimate
    of long-term regime variance.
  - Identify which criteria contribute most to rejecting genuinely improved candidates.
  - Keep M006 read-only: no new backtest, no strategy change, no architecture design, no data after 2026-11-24.
- Category: METHOD (research process)

## 1. Questions

1. **Detectable effect.** With N validation days and a candidate that draws a changed-day pair on a share p of
   them, how large a true improvement in base-cell net P&L can be detected?
   - **Statistical MDE:** for a paired test.
   - **Gate MDE:** for the current eight-criterion gate.
   - **Scope:** both are results **under the simulation scenarios set here** (the library, the mechanism, the
     source and the scheme). They are not properties of a future candidate.
2. **Error rates of the gate.**
   - False acceptance: the probability of VALIDATED when the true improvement is zero or negative.
   - False rejection: the probability of NOT VALIDATED when the true improvement is positive.
   - The full verdict split is also reported: INSUFFICIENT, NOT VALIDATED (by row 2 or row 3), VALIDATED and
     INCONCLUSIVE.
3. **Which criteria reject good candidates.** The criteria are ranked by how often they block a genuinely improved
   candidate.
4. **Required sample.** How many validation days the gate needs, per scenario.
5. **Sensitivity.** How the answers change with:
   - daily against weekly blocks;
   - development, reference or both periods as the source;
   - the improvement mechanism.

M006 gives numbers for a decision about the research process. It does not judge any candidate, and it does not
change the eight criteria; any change to them is the user's later decision. The results of different mechanisms
and sources are reported side by side. They are **not** combined into one validation length for future candidates.

## 2. Out of scope

- No backtest and no engine or strategy change.
- No new candidate rule, no tuning, no architecture design.
- No raw candle data is read. Every input is an existing run file.
- **No date after 2026-11-24.** The script refuses any input that contains a later date and stops.

## 3. Inputs (existing runs only, read-only)

All runs are in `C:\Workspaces\sharedData\ODTE-SPX\backtest-results`. Each is fingerprinted by SHA-256 in the
output. Only experiments with the same v3 baseline and the same four alignable pricing cells are used.

| Source | v3 runs (base, then 3 cells) | Candidate runs (base, then 3 cells) | Span | Commit |
|---|---|---|---|---|
| E015 | `20261203-030819-d036cd28`, `030848-78f935db`, `030914-f1f8891d`, `030935-b3670d04` | `20261203-030953-50237f07`, `031011-55cad4f8`, `031027-b7c2cbd9`, `031038-ac324e57` | 04-01..08-31 | `94f13a8` |
| E016 | `20261203-044107-9f628490`, `044115-f3d68098`, `044121-2d1d1e52`, `044130-16334e8e` | `20261203-044140-3a79ac4f`, `044150-1267eca4`, `044156-892d9829`, `044202-508cf6dc` | 04-01..08-31 | `d472f18` |
| E017 (A020) | `20261203-065711-97f6a2e8`, `065726-1372778f`, `065734-db1eafa5`, `065741-054d6b01` | `20261203-065749-c0dc6cde`, `065759-ffd9c7a2`, `065807-625ab44a`, `065815-7f59458a` | 04-01..11-24 | `8703472` |
| D015 | `20261202-184054-98cce0f1` (base cell only) | — | 04-01..11-24 | `1335c26` |

- **Roles of the runs:**
  - the A020 v3 runs give the unchanged-day pool and the v3 distribution (146 days, four cells);
  - D015 reconciles the v3 base cell;
  - the pairs of runs give the changed-day library.
- **Cell order.** The cell of each run is read from its manifest, not from the order in the table above.
- **E017 development pairs** come from the A020 runs. A020 showed that they equal the scored development runs from
  `5413f53`, P&L included.
- **Excluded:**
  - E003–E009: their baseline is v2, or their pricing cells differ;
  - the discarded worktree batch `20261203-065404`..`065508`.

## 4. Records

### 4.1 The day record

A day is resampled as a whole, so the dependencies inside a day stay intact. One record per day and arm holds:
- day net P&L in each of the four cells (0 without a trade);
- whether there is a trade, and whether it is resolved;
- the entry identity (date, time, side, short and long strike);
- the 60-minute distance to the short strike, which is near when ≤ 0.5 EM (`NEAR_EM`, as in the E015–E017 scorers),
  or missing.

**What this keeps together:**
- the four pricing cells of the same trade;
- trade frequency, since a day either has a trade or not;
- the price-path metric of that trade.

**Drawdown** is computed on the simulated sequence of days, in order.

### 4.2 The changed-day library

**A pair** is one experiment × date on which the candidate's entry identity differs from v3's. It holds both arms'
day records. The library holds **65 experiment × date pairs**:

| Source | Pairs | Period |
|---|---|---|
| E015 | 7 | development |
| E016 | 18 | development |
| E017 | 27 | development |
| E017 | 13 | reference |
| **Total** | **65** | 52 development, 13 reference |

- **Distinct dates.** The output reports how many distinct dates there are, and the weight of each date that occurs
  in more than one experiment.
- **Weighting.** By default each pair has weight 1, so a date in three experiments weighs three times. The output
  shows these weights so the reader can see where the library repeats one day.
- **Class.** Each pair keeps its class: earlier, later, side switch, added or removed.

### 4.3 Validation days and calendar time

- **N** is the number of validation days **with usable records**.
- **The day pool** is the dates with a trace in the base-cell run.
  - Valid days without a trade are kept, with P&L 0.
  - D015 and A020's v3 run list 148 `dataDates`, but 2026-04-01 and 04-02 have data errors and no trace. The pool
    has 146 days: 95 in development and 51 in the reference.
  - The cell runs have no trace. Their `details.days` dates must equal the base run's trace dates.
- **Calendar time.** The historical usable ratio is 146 / 165:
  - 2026-04-01..11-24 has 170 weekdays;
  - five are NYSE holidays (04-03, 05-25, 06-19, 07-03, 09-07), as in the D013 calendar.
  - `missingDates` includes weekends and holidays without a file, so it is not used as the denominator.
  - N is converted to exchange trading days as N · 165 / 146, and the output says that the ratio is historical.

## 5. Simulating one validation sample

Given N days, a draw probability p, a bootstrap scheme, a source scenario and an improvement mechanism with size Δ:

1. **Base path.** Draw N v3 days from the unchanged-day pool.
   - **Daily scheme:** days are drawn independently, with replacement.
   - **Weekly scheme:** whole calendar weeks are drawn, with replacement and in their day order, until N days are
     reached. The last week is cut at N.
2. **Draws.** Each simulated day draws a pair independently, with probability p.
3. **Drawn days.** v3 takes the pair's v3 record, and the candidate takes the pair's candidate record after the
   mechanism's transformation (section 6).
4. **Other days.** The candidate equals v3.
5. **Changed days are recomputed** from the transformed records:
   - a day is changed when the candidate's entry identity differs from v3's, counting trade against no trade;
   - when both arms have no trade, or the identities are equal, the day is unchanged;
   - only these actual changed days enter the INSUFFICIENT minimum, C7 and the changed-day checks in C8;
   - the realized change rate is reported next to p.
6. **Scoring.** The sample is scored with the eight criteria and the verdict table (section 7).

**The effect size:**
- Δ is the expected base-cell improvement per validation day.
- δ = Δ / p is the target mean base-cell difference **per drawn pair**. It includes pairs whose difference becomes 0
  after the transformation.
- The total true improvement over the sample is X = N·Δ. Results are also given per 100 validation days.

**Why pairs and not shifted v3 days.** A real candidate changes days that v3 handles in a particular way. The
pairs keep v3's outcome on the days a candidate actually changed. This is the paired daily difference the user
asked for.

**What the weekly scheme can and cannot show.**
- The weekly scheme only keeps the week order of the v3 base path. Draws and pairs are still independent of the
  week.
- So the sum of pair differences, and with it the statistical test, **has the same distribution under both
  schemes.**
- The comparison of the two schemes applies to drawdown, v3's trade count and the joint gate.
- It does not measure any correlation of the differences within a week.

**Replicates.** At least 2,000 per grid point, with fixed seeds. The Monte Carlo standard error is kept next to
every probability.

## 6. How a true improvement is introduced (four mechanisms)

The raw library is not neutral: its mean base-cell pair difference is negative, because it comes from three rejected
candidates. Each mechanism first moves the library to the target mean δ per drawn pair (δ = 0 for the null), then
samples from it. The mechanisms differ in which properties of the candidate change, so they can give different
gate results for the same Δ.

| Mechanism | How the library is moved to mean δ | What it changes |
|---|---|---|
| **A. Shift** (a sensitivity case) | Every candidate trade in a pair gets the same additive P&L change s, the same absolute amount in all four cells, with s set so the base-cell mean pair difference is δ | win and loss sizes, profit factor, expectancy, drawdown, the sign of some day differences (C7); not identities, trade count or near-strike |
| **B. Selection** (exponential tilting) | Pairs are drawn with weights proportional to w·exp(θ·d), where w is the pair weight and d the pair's base-cell difference, and θ is set so the weighted mean is δ; every pair stays a real, unedited pair | the mix of real outcomes, with all cells, frequency and path metrics jointly as observed |
| **C. Loss avoidance** (idealized) | Start from B at δ = 0. Each candidate trade with a base-cell loss is replaced by no trade (0 in all cells, no near-strike observation) with probability q, and q is set to reach δ | fewer losing trades, a lower trade count (C6), drawdown, the near-strike rate, and fewer actual changed days |
| **D. Added trades** | As B, but only pairs where v3 has no trade (class "added") | frequency-driven gains; C6 and the "no v3 trade" days |

**Mechanism C is idealized.** It uses the realized loss to decide which trade to drop, which no real rule can do.
- **Changed days under C:** when a dropped trade was an added trade (v3 had no trade), both arms now have no trade.
  That day is no longer changed. It leaves the INSUFFICIENT count, C7 and the C8 changed-day check, but stays in the
  drawn-pair mean as a pair with difference 0.
- **Negative Δ:** C cannot produce it, because q cannot be negative. The negative Δ rows under C are the results of
  mechanism B, and they are labelled "B" in the output.

**Reachability:**
- B and D reach δ only inside the range of the pairs they draw from.
- C reaches δ only up to the value where every loss is dropped.
- A grid point outside the reachable range is reported as **unreachable** and is not extrapolated.

**Calibration** is done per source scenario:
- **S-switch:** the development and reference libraries are each calibrated to the same δ. If either period cannot
  reach it, the grid point is unreachable.
- **Check:** the realized mean per drawn pair must equal δ within Monte Carlo error. This is part of the self-test
  (section 10).

**Grid for Δ** (base cell, per validation day): −6, −3, 0, 1, 2, 3, 5, 8, 12, 20.

**Anchors for reading the grid** (descriptive):

| Anchor | Per validation day |
|---|---|
| v3's mean daily P&L, combined | 1.96 |
| v3's mean daily P&L, development | −5.00 |
| v3's mean daily P&L, reference | 14.93 |
| E017 against v3, development | +3.32 |
| E017 against v3, reference | −5.57 |

## 7. Scoring a simulated sample (the current gate, unchanged)

- **The rules.** The eight criteria and the verdict table are those of `research/M005-E017-validation.md`
  section 4, the reference-period version.
- **INSUFFICIENT** applies with fewer than 5 actual changed days or fewer than 20 v3 trades.
- **Better and worse days (C7)** compare base-cell day P&L on the actual changed days. A tie counts as neither.
- **Unresolved trades stop the run.** If any input run, in any pricing cell, has an unresolved trade, stage 2
  stops and lists the run, the date and the cell. The vectorized scorer does not model unresolved trades. The
  published results show none in all four cells of E015, E016 and E017.
- **The minimums:**
  - the 20-trade minimum counts v3's trades over the whole sample;
  - the 5-day minimum counts the actual changed days after the transformation.
- **C8's denominators** count only days with a trade and a 60-minute observation.
- **Drawdown** starts from a peak of 0, so a loss on the first day counts.

**Leave-one-out (section 8.3):**
- Removing C1 also removes verdict row 3, the early rejection on C1.
- Removing C7 also removes verdict row 2, the early rejection on C7.
- The INSUFFICIENT row always stays.

## 8. Outputs

Every grid point keeps three things: its reachability, its probabilities, and the Monte Carlo standard error of
each.

### 8.1 Statistical MDE (paired test on base-cell net P&L)

- **Critical value:** for each N, p, mechanism and source, a batch of null samples (Δ = 0) sets it at the 95th
  percentile of the total difference.
- **Rejection rule:** reject "no improvement" when the total difference is strictly above the critical value.
- **Size check:** an independent null batch checks the actual rejection rate.
  - Ties or a degenerate null distribution can make the rate lower than 5 %.
  - At p = 0 the rate is 0.
  - The actual rate is reported.
- **Power** is the share of an independent batch at Δ above the critical value. It is **power given the simulated
  distribution** of that scenario.
- **Statistical MDE:**
  - the smallest Δ with power ≥ 80 %;
  - it may be interpolated between two adjacent **reachable** grid points, and the output marks it as
    interpolated;
  - it is never interpolated across an unreachable point.
- **Normal approximation,** shown alongside:
  - MDE ≈ (1.645 + 0.842)·σ₀ / √N per validation day;
  - σ₀ is the standard deviation of the daily difference under that mechanism's calibrated null distribution;
  - it is the same for both schemes (section 5).

### 8.2 The gate

- **For every grid point:** P(VALIDATED), P(NOT VALIDATED), split by row 2 and row 3, P(INCONCLUSIVE) and
  P(INSUFFICIENT).
- **False acceptance:** P(VALIDATED) at Δ ≤ 0.
- **False rejection:** P(NOT VALIDATED) at Δ > 0. P(not VALIDATED), which also counts INCONCLUSIVE and
  INSUFFICIENT, is shown beside it.
- **The gate's pass rate may not rise steadily with Δ or N.** So the gate MDE and the required N are each reported
  as **the first grid point that reaches 80 %**, with one of three states:
  - **reached**, with the grid point;
  - **effect unreachable:** the mechanism cannot produce that Δ in this scenario;
  - **reachable but below 80 %:** the effect is produced, but the pass rate stays below 80 % on the grid, and the
    highest rate is shown.

### 8.3 Which criteria reject improved candidates (Δ > 0)

For each criterion (C1–C8, with C2's three-of-four-cells rule as its own line):
- its fail rate;
- the rate at which it is the **only** failing criterion;
- P(VALIDATED) with it removed (leave-one-out, as in section 7);
- which verdict row decided.

The ranking is reported per mechanism, at N = 50 and 250, and at p = 0.25.

### 8.4 Required sample

- **What is reported:** the first N on the grid {50, 100, 150, 250, 500, 1000} at which the statistical test, and
  separately the gate, reach 80 %. It is given in days with records and in calendar time (section 4.3).
- **For which settings:** each Δ, p, mechanism and source.
- **Presentation:** the mechanisms and sources are reported side by side. No single number is given for future
  candidates.

### 8.5 v3 for reference (descriptive)

- v3's per-trade and per-day P&L: mean, standard deviation and quantiles, per period and cell.
- The number of days needed to show v3's own mean daily P&L above 0 at 80 % power, under each scheme.

## 9. Grid and sensitivity scenarios

**Main grid:**
- N ∈ {50, 100, 150, 250, 500, 1000};
- p ∈ {0.10, 0.25, 0.50};
- the 10 Δ values;
- mechanisms A–D;
- daily and weekly schemes;
- source scenario S-all.

**Sensitivity scenarios.** These run on the sub-grid N ∈ {50, 250}, p = 0.25, all Δ, all mechanisms, both schemes:

| Scenario | Unchanged-day pool | Library |
|---|---|---|
| S-all | all 146 days | all 65 pairs |
| S-dev | the 95 development days | the 52 development pairs |
| S-ref | the 51 reference days | the 13 reference pairs; small, and flagged |
| S-switch | per replicate, all N days from one period, chosen 50/50 | that period's pairs, each calibrated to the same δ |

- **S-switch models a validation sample that lands in an unknown regime.** It is a scenario, not an estimate of how
  often regimes change.
- **Daily and weekly** are reported side by side. A gap between them can only come from drawdown, v3's trade count
  or the gate (section 5).

## 10. Order of work

Each stage runs only when the previous one passes. A failure stops the run, and it is reported.

1. **Inputs.**
   - Every file exists, and its status is COMPLETED.
   - SHA-256 is recorded for every file.
   - Every date in every input is ≤ 2026-11-24; otherwise the script stops.
2. **Four-cell reconciliation.**
   - The base cell of every v3 run equals D015 on its span, in entry identity and net P&L.
   - Each cell run has the same entry identities as its own base run.
   - The library has the published counts and base-cell sums:

     | Source | Changed days | Base-cell sum | Analysis |
     |---|---|---|---|
     | E015 | 7 | −234.64 | A017 |
     | E016 | 18 | −731.04 | A018 |
     | E017, development | 27 | +315.46 | A019 |
     | E017, reference | 13 | −284.32 | A020 |

3. **Historical scoring, each experiment by its own rules at the time.**
   - **E015** (M003): seven criteria.
     - Trade frequency has only the 80 % lower bound.
     - There is no expectancy criterion.
     - Its verdict rules are PENDING_VALIDATION / REJECTED / INCONCLUSIVE, with INSUFFICIENT below 5 changed days.
     - It checks the shared metrics and the old verdict: REJECTED.
   - **E016 and E017 development** (M004/M005): the eight criteria and the development verdict table. They check
     the eight criteria against A018 and A019.
   - **E017 reference** (A020): the reference verdict table. It checks the gate M006 simulates.
   - **Scope:** this is the scorer M006 uses, run on the real day records. Each criterion and verdict must equal the
     published one.
4. **Small simulation self-test** (a few hundred replicates):
   - **At p = 0:** every replicate is INSUFFICIENT, the difference is 0, and the rejection rate is 0.
   - **The null:** the rejection rate of the independent batch is at most 5 % within Monte Carlo error. Its actual
     value is reported.
   - **Calibration:** under each mechanism, the realized mean per drawn pair equals δ within Monte Carlo error.
   - **Mechanism C:** a dropped added loss leaves the changed-day count.
   - **Schemes:** the sum of pair differences has the same distribution under the daily and weekly schemes, by a
     two-sample check, with the result reported.
5. **The full grid,** run only after stages 1–4 pass.

**No user preview gate.** Every input is opened data that has already been scored, and no candidate's outcome is at
stake.

## 11. Implementation (for the plan)

- **Script:** `scripts/m006-power-mde.py`, with tests in `scripts/test_m006_power_mde.py`. It uses numpy.
- **Criteria logic:** the existing scorers' definitions (`NEAR_EM`, the C6 bands, the verdict tables) are imported
  where possible. Stage 3 ties the vectorized scorer to the published results.
- **Output:**
  - one result file, `research/M006/result-<commit>.md`, unedited;
  - a JSON file with every grid point.
- **Analysis:** A021, written after the run. The user decides the next step.

## 12. Limitations

- **The library is small and selective.** It has 65 experiment × date pairs from three rejected candidates, all
  replacing or vetoing v3 entry rules, and some dates repeat. A future candidate of another kind, such as a
  direction or risk layer, may change different days in a different way.
- **The mechanisms are models.**
  - A–D bracket plausible cases, but they do not cover every way a real improvement could arise.
  - C is idealized, because it drops trades by their realized loss.
  - The gate's error rates depend on which mechanism applies.
- **Draws are independent of the day and the week.**
  - Real candidates choose days by market state, so their changed days may cluster in time.
  - The weekly scheme does not cover this. It does not measure any within-week correlation of differences.
- **Two periods do not estimate regime variance.** The period scenarios show sensitivity only.
- **The pricing is simulated.** The four cells differ widely in level, as before.
- **The sample is finite.**
  - Resampling 146 days cannot produce days unlike those seen, so tails beyond the observed range are missing.
  - N = 1000 is a resampled extrapolation, not new information.
  - The calendar conversion uses the historical record ratio.

## 13. Design calls for review

1. **The library:** E015–E017 only, as 65 experiment × date pairs with pair weight 1. The distinct dates and the
   repeated-date weights are reported.
2. **The mechanisms:** A–D. A is a sensitivity case with the same absolute amount in all cells. C is idealized. p is
   the draw probability, and the changed days come from the transformed identities.
3. **The statistical test:** a simulated null with an independent size check. Its power is power given the simulated
   distribution, with a normal approximation from each mechanism's calibrated null.
4. **The verdict table:** the reference-period version, with the minimums of 20 v3 trades and 5 actual changed days.
   Historical scoring uses each experiment's own rules.
5. **Power and level:** 80 %, with a one-sided 5 % test. The gate MDE and the required N are the first grid point
   reaching 80 %, in three states.
6. **No user gate.** Stages 1–4 must pass before the full grid.
7. **Grids:** as in sections 6 and 9. Results are kept per grid point and reported side by side, never merged.

## Second review (2026-12-03) — approved for implementation, with corrections

The two rulings are approved:
- unresolved trades stop the run at stage 2 (section 7);
- before the commit, only `--self-test-only` runs.

Corrections:
1. **The day pool and the calendar.**
   - The pool is the 146 traced days (section 4.3), with valid no-trade days kept.
   - The historical usable ratio is 146 / 165, from the D013 calendar.
   - The seal check also covers the trace, the `details.days` dates and the `dataErrors` dates.
2. **The scorer.**
   - C8 counts only days with a trade and an observation. A trade mask keeps "no trade" apart from "observed, not
     near".
   - Drawdown starts at a peak of 0.
   - The 20-trade minimum uses v3's trades over the whole sample, and the 5-day minimum the transformed changed days.
3. **Reachability and the null are separate.**
   - A grid point whose effect is reachable is scored on the gate even when the mechanism's null (δ = 0) cannot be
     calibrated. Its power and statistical MDE are then "not estimable".
   - For B and D, a target is unreachable only when it lies outside the open range of the pair differences (or the
     pool is empty). A failure of a fixed θ bracket is not unreachability, so the bracket is widened until it holds
     the target.
4. **The self-test checks the implementation.**
   - Daily and weekly batches share the draw flags, the pair draws and the C drop draws. Their per-sample difference
     totals must be identical.
   - The independent null rejection rate is accepted within Monte Carlo error: at most 0.05 + 3·√(2·0.05·0.95/R).
     The factor 2 is an implementation ruling (2026-12-03). The critical value is itself estimated from an
     independent null batch of R, which adds about the same variance as the size batch.
   - **v3's own days to mean > 0:** the weekly version uses a matched null, built by block-resampling the de-meaned
     pool, and not an independent t-test.
5. **Traceability.** Before the official run, the entry script and every local module it imports must be tracked
   by HEAD and unchanged from it.

## First review (2026-12-03) — findings and changes

The direction and the main grid are kept. The revisions:
1. **Library.** It is now counted as 65 experiment × date pairs, and the distinct dates and repeated-date weights
   are reported. N means validation days with usable records, and the calendar conversion accounts for missing
   days (sections 3, 4.2, 4.3).
2. **Mechanisms.**
   - p is the draw probability, and changed days are recomputed from the transformed identities (section 5).
   - A dropped added loss under C is no longer a changed day, and it leaves C7 and C8, while δ = Δ / p stays the
     mean per drawn pair, zero pairs included.
   - C is marked idealized. C's negative-Δ rows are labelled B.
   - A is a sensitivity case.
   - S-switch calibrates each period to the same δ, and a point is unreachable if either period cannot reach it
     (section 6).
3. **Statistical test.**
   - An independent null batch checks the size, which can be below 5 % with ties and is 0 at p = 0.
   - "Slightly optimistic" is replaced by "power given the simulated distribution".
   - The normal approximation uses each mechanism's calibrated null.
   - Under this design, the pair-difference sum has the same distribution under the daily and weekly schemes. The
     scheme comparison therefore concerns drawdown and the joint gate, not within-week correlation of differences
     (sections 5, 8.1).
4. **Verdict and history.**
   - The reference table is kept, including the two minimums on actual changed days.
   - Historical reproduction uses each experiment's own rules: E015's seven criteria with only the 80 % lower bound,
     E016–E017 for the eight criteria, and A020 for the reference table.
   - Leave-one-out removes the matching early-rejection row for C1 or C7, and keeps INSUFFICIENT (sections 7, 10).
5. **Thresholds.**
   - The statistical MDE is interpolated only between adjacent reachable points, marked.
   - The gate MDE and the required N are the first grid point that reaches 80 %, with "effect unreachable" kept
     apart from "reachable but below 80 %" (section 8).
6. **Order.** There is no user gate. Inputs, dates, four-cell reconciliation and historical scoring come first, then
   a small simulation self-test, and only then the full grid. The draft wrongly placed the self-test before any
   simulation (section 10).
7. **Reporting.** Each grid point keeps its reachability, probabilities and Monte Carlo error. Mechanisms and
   sources are reported side by side and not merged into one validation length (sections 1, 8.4).
