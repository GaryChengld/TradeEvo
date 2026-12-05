# A031 — M017: Late-session Risk Management, one scoring

**Human decision: APPROVED (user, 2026-12-05).** M017 is **CLOSED — NO ADVANTAGE / NO DYNAMIC VALUE**. Main
limitation: **INSUFFICIENT REACH**. It limits how far the result can be relied on and does not replace the formal
classification.
- **Accepted readings:** A (15:00 Existing-position Mandatory Exit) NO ADVANTAGE; B (Dynamic Late-session Risk Exit,
  Remaining EM, K = 1.0) NO ADVANTAGE; B vs A NO DYNAMIC VALUE.
- **Also accepted:** the implementation `724e876`, P1/P2, the one coverage, the one scoring, the 60-item provenance
  chain check, all four pricing cells and the A/B consistency check. No research phase is rerun; no definition,
  parameter or classification rule is changed.
- **Report tables verification:** FORMAL OUTPUT REPRODUCED; ONE KNOWN FAIL-CLOSED DEFECT ACCEPTED (§9a). The defect is
  recorded, not fixed.
- The decisions are in §11.

**Formal result (design §8, fixed in advance):** A **NO ADVANTAGE**; B **NO ADVANTAGE**; B vs A **NO DYNAMIC
VALUE**. The sample is very small: 4 affected trades in the base cell, 1 of them in the reference period, 6 distinct
original trades across the four cells. Every economic reading below is exploratory and descriptive.

**The record:** all files are in `research/M017/`, unedited.

| Step | File | SHA-256 |
|---|---|---|
| Parity (P1/P2 and supplementary checks) | [parity-724e876.md](../research/M017/parity-724e876.md) / `.json` | json `4ed233a1…`, md `182d9c8d…` |
| Coverage, once | [coverage-724e876.md](../research/M017/coverage-724e876.md) / `.json` | json `11d38a1f…`, md `59923554…` |
| Scoring, once | [score-724e876.md](../research/M017/score-724e876.md) / `.json` | json `df2a6303…`, md `dfbd6278…` |
| Probe (reused from M016) | `research/M016/probe-requests-c922fa1.json` / `probe-results-c922fa1.json` | `97b1e5f4…` / `05c34ffc…` |
| Descriptive report tables | [score-724e876-report-tables.md](../research/M017/score-724e876-report-tables.md) | md `ed0a921f…`, py `5dc0dbb8…` |
| Report tables verification | [score-724e876-report-tables-verification.md](../research/M017/score-724e876-report-tables-verification.md) / `.py` | py `6e7e8d33…` |

- Parity, coverage and scoring were each produced once by `scripts/m017-late-session-risk.py` from a clean clone of
  `724e876` (`core.autocrlf=false`), clean before and after every run, outputs written outside the clone.
- The report tables come from `score-724e876-report-tables.py`. It reads the scored per-trade records (pinned by
  SHA-256) and the actual strikes from the pinned run files. It recomputes no mark, signal or classification and adds
  no criterion. It stops on any material A/B difference; one invalid input stops it only through an uncontrolled
  exception (§9a).
- **Design:** [research/M017-late-session-risk-management.md](../research/M017-late-session-risk-management.md),
  revision 1 with decisions M17-D1 and M17-D2 (§15). Bound SHA-256 `f318a197…`, unchanged since the runs.

## 1. Metadata

- **Analysis ID:** A031.
- **Strategy:** `odte-spx-credit-spread`. v3 stays the official baseline.
- **Category:** RESEARCH (position risk near expiry). Exploratory, on opened data (2026-04-01 … 2026-11-24). It is not
  a backtest and proposes no candidate.
- **Implementation:** `724e876`, a local commit, not pushed.
- **Provenance (one chain):**
  - **Code:** commit `724e876`; design `f318a197…`; 13 project scripts bound, including `m016-conditional-early-exit.py`
    `1581a903…` and `m017-late-session-risk.py` `ad05d7a1…`.
  - **Inputs:** the four runs (1-1 `55c1a97a…`, 0.6-0.6 `e8da665d…`, 0.6-1.0 `6c394e38…`, 1.0-0.6 `a06591ed…`), the
    four configs and the pricing configuration `93245827…` (run `pricingHash` `c702a020…`, expiration 16:00) matched
    the pinned values.
  - **Probe:** M016's parity record `b8db7c10…`, requests `97b1e5f4…` and results `05c34ffc…` (unchanged), JAR
    `45e6d830…`; no Java probe, JAR build or backtest was run.
  - **Raw data:** 111 files, overall `9b105566…`, latest date 2026-11-24. No sealed data was read.
  - **Chaining:** coverage binds the parity JSON by SHA-256; scoring binds the coverage JSON. Before scoring, a
    separate check confirmed the whole chain (clone, 13 scripts, design, runs, configs, M016 probe files, both
    scratchpad and repository copies of the four parity/coverage files): no mismatch.
  - **Scoring's own guard:** the scoring run recomputed parity in memory and required it to pass, and re-ran the logic
    consistency checks (four groups = 111 per cell). No new parity or coverage file was written.
- **Population:** the 111 v3 trades in four pricing cells: 1-1 (base), 0.6-0.6, 0.6-1.0 and 1.0-0.6; 146 valid
  trading days (development 95, reference 51).

## 2. Coverage, as accepted (2026-12-05)

| Cell | CLOSED_BEFORE_1500 | ENTRY_1500 | V3_EXIT_AT_1500 | HELD_PAST_1500 |
|---|---|---|---|---|
| 1-1 | 107 / 111 (96.4 %) | 0 | 0 | **4 / 111 (3.6 %)** |
| 0.6-0.6 | 107 / 111 (96.4 %) | 0 | 0 | **4 / 111 (3.6 %)** |
| 0.6-1.0 | 111 / 111 (100 %) | 0 | 0 | **0** |
| 1.0-0.6 | 108 / 111 (97.3 %) | 0 | 0 | **3 / 111 (2.7 %)** |

- The four mutually exclusive groups use **all 111 trades** as their denominator.
- A and B statistics use the cell's **HELD_PAST_1500** trades as the conditional denominator: in every cell A executed
  on all of them at exactly 15:00 (EXACT_1500) and B triggered on all of them at 15:00 (D3 ≤ 1.0, every position
  `NEAR`). No DELAYED_VALID_STEP, no NO_VALID_EXIT, no invalid B step.
- **Coverage report display issue (recorded, not corrected).** In `coverage-724e876.md`, the group table also prints a
  "share of HELD_PAST_1500" for the other three groups (for example 107 / 4 = 2675 %). That percentage has no meaning
  and is not used anywhere in this analysis. It is a rendering issue only: the group assignment, the counts, the A/B
  coverage and the scoring do not use it (the scoring reads the per-trade group, not the rendered share). The coverage
  file, the bound code and the coverage run are left as they are. This report shows the correct denominators.

## 3. Formal result (design §8)

| Reading | Result |
|---|---|
| A vs v3 | **NO ADVANTAGE** |
| B vs v3 | **NO ADVANTAGE** |
| B vs A (read after both) | **NO DYNAMIC VALUE** |

**Mean paired daily difference variant − v3** (USD per valid trading day; 95 % block-bootstrap interval, descriptive
only). A and B are identical in every cell and period (§6), so one table serves both:

| Cell | Development (95 days) | Reference (51 days) | Combined (146 days) |
|---|---|---|---|
| 1-1 | −1.79 (−3.58 … 1.10) | −0.36 (−0.73 … 0.36) | **−1.29** (−2.49 … 0.59) |
| 0.6-0.6 | −0.26 (−0.65 … 0.30) | −0.22 (−0.44 … 0.22) | −0.25 (−0.53 … 0.16) |
| 0.6-1.0 | 0.00 (no affected trade) | 0.00 | 0.00 |
| 1.0-0.6 | +0.39 (−1.45 … 1.61) | 0.00 (no affected trade) | +0.26 (−0.87 … 1.05) |

- **Why NO ADVANTAGE and not MIXED:** MIXED needs the base cell's combined D > 0. It is −1.29, so the reading is NO
  ADVANTAGE for both A and B. ADVANTAGE was already unreachable (0.6-1.0 in both periods and 1.0-0.6 reference have
  D = 0 exactly, and ADVANTAGE needs D > 0 everywhere); the drawdown condition also fails: the base cell's reference max
  drawdown rises from 199.13 to 217.69.
- **0.6-1.0** has no affected trade. It stays in the comparison under the original rule. Its zero difference is not
  read as an improvement, and it is not excluded.
- **Why NO DYNAMIC VALUE:** B − A = 0.00 with interval [0, 0] in every cell and period. The rule needs the base
  combined B − A > 0 and B − A > 0 in at least 3 of 4 cells.

**Strategy-level metrics, combined (all 111 trades; v3 → A = B):**

| Cell | Net | PF | Expectancy | Max DD | Max loss | Worst 5 | Worst 10 | Losses | Loss reduction | Profit sacrifice |
|---|---|---|---|---|---|---|---|---|---|---|
| 1-1 | 286.18 → 97.76 | 1.10 → 1.03 | 2.58 → 0.88 | 1058.46 → 1058.46 | −189.82 = | −742.13 = | −1217.69 = | 34 → 35 | 0.00 | 188.42 |
| 0.6-0.6 | −437.13 → −473.09 | 0.79 → 0.77 | −3.94 → −4.26 | 774.74 → 774.74 | −117.89 = | −434.36 = | −742.30 = | 38 → 39 | 6.11 | 42.07 |
| 0.6-1.0 | −3611.86 = | 0.15 = | −32.54 = | 3632.35 = | −211.54 = | −608.81 = | −963.27 = | 81 = | 0.00 | 0.00 |
| 1.0-0.6 | 2201.83 → 2239.27 | 2.34 → 2.43 | 19.84 → 20.17 | 482.22 → 411.28 | −165.28 = | −605.67 = | −1036.45 = | 19 = | 70.94 | 33.50 |

Development and reference metrics are in `score-724e876.md`. (That file prints `-0.00` for a zero profit sacrifice in
two rows; it is a negative-zero rendering of 0.)

## 4. Continuation value, trade by trade (design §5; report tables §3–§5)

Continuation value = v3 net − A net: positive means holding past 15:00 earned more than leaving at 15:00. Values come
from the original v3 path only.

| Date | Cell | Side | Entry / fill | Short / long | SPX / VIX 15:00 | Mark 15:00 | Est. net 15:00 (band) | Raw dist. | EMrem | D3 | Remaining potential | v3 exit | v3 net | A = B net | Continuation |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 04-15 | 1-1 | CALL | 10:00 / 0.7068 | 7030 / 7040 | 7020.39 / 17.96 | 1.2537 | −59.69 (LOSS) | 9.61 | 31.15 | 0.308 | 125.37 | 15:45 TP | 58.62 | −59.69 | **+118.31** |
| 07-23 | 1-1 | PUT | 12:30 / 0.5683 | 7370 / 7360 | 7394.46 / 19.58 | 0.4541 | 6.42 (BE) | 24.46 | 35.77 | 0.684 | 45.41 | 15:25 TP | 44.07 | 6.42 | +37.65 |
| 08-04 | 1-1 | CALL | 14:10 / 0.4710 | 7765 / 7775 | 7744.90 / 16.38 | 0.1767 | 24.44 (PROFIT) | 20.10 | 31.35 | 0.641 | 17.67 | 15:30 TP | 38.34 | 24.44 | +13.90 |
| 10-07 | 1-1 | CALL | 10:00 / 0.7169 | 7820 / 7830 | 7803.89 / 15.12 | 0.2907 | 37.62 (PROFIT) | 16.11 | 29.15 | 0.553 | 29.07 | 15:05 TP | 56.17 | 37.62 | +18.55 |
| 04-15 | 0.6-0.6 | CALL | 10:00 / 0.4041 | 7030 / 7040 | 7020.39 / 17.96 | 0.7522 | −39.82 (LOSS) | 9.61 | 31.15 | 0.308 | 75.22 | 15:10 SL | −45.93 | −39.82 | **−6.11** |
| 07-23 | 0.6-0.6 | PUT | 12:30 / 0.3210 | 7370 / 7360 | 7394.46 / 19.58 | 0.2725 | −0.15 (BE) | 24.46 | 35.77 | 0.684 | 27.25 | 15:25 TP | 22.44 | −0.15 | +22.59 |
| 08-04 | 0.6-0.6 | CALL | 14:10 / 0.2626 | 7765 / 7775 | 7744.90 / 16.38 | 0.1060 | 10.66 (PROFIT) | 20.10 | 31.35 | 0.641 | 10.60 | 15:30 TP | 19.01 | 10.66 | +8.34 |
| 10-07 | 0.6-0.6 | CALL | 10:00 / 0.4101 | 7820 / 7830 | 7803.89 / 15.12 | 0.1744 | 18.57 (PROFIT) | 16.11 | 29.15 | 0.553 | 17.44 | 15:05 TP | 29.70 | 18.57 | +11.13 |
| 05-06 | 1.0-0.6 | CALL | 12:55 / 0.4898 | 7365 / 7375 | 7352.57 / 17.13 | 0.4546 | −1.49 (BE) | 12.43 | 31.12 | 0.399 | 45.46 | 15:15 SL | −72.43 | −1.49 | **−70.94** |
| 07-23 | 1.0-0.6 | PUT | 12:30 / 0.5683 | 7370 / 7360 | 7394.46 / 19.58 | 0.2725 | 24.58 (PROFIT) | 24.46 | 35.77 | 0.684 | 27.25 | 15:25 TP | 47.17 | 24.58 | +22.59 |
| 08-11 | 1.0-0.6 | PUT | 10:00 / 0.4993 | 7705 / 7695 | 7723.57 / 15.36 | 0.1741 | 27.52 (PROFIT) | 18.57 | 29.31 | 0.634 | 17.41 | 15:15 TP | 38.44 | 27.52 | +10.91 |

All dates are 2026; 10-07 is the only reference-period trade. P&L in USD per one-lot spread; band: LOSS < −10,
BREAKEVEN −10 … +10, PROFIT > +10 (descriptive only).

**Gains and losses of holding past 15:00, per cell (not pooled across cells):**

| Cell | Holding gained (count, USD) | Holding lost (count, USD) | Net continuation |
|---|---|---|---|
| 1-1 | 4, +188.42 | 0, 0.00 | +188.42 |
| 0.6-0.6 | 3, +42.07 | 1, −6.11 | +35.95 |
| 0.6-1.0 | 0 | 0 | 0.00 |
| 1.0-0.6 | 2, +33.50 | 1, −70.94 | −37.43 |

- **Positions in profit at 15:00: the remaining profit was limited.** In every case the remaining profit potential was
  10.60 to 29.07 USD. Holding realized 8.34 to 22.59 USD of it (about 63 % to 83 %), and all of these holds ended
  positive. The small amount is arithmetic: the most a short spread can still earn is its mark at 15:00, and these
  marks were 0.11 to 0.29.
- **Positions at a loss at 15:00: one trade, two different outcomes.** 2026-04-15 was at a loss in two cells. In 1-1
  it recovered fully: −59.69 at 15:00, a take-profit at 15:45 for +58.62, so continuation +118.31, the largest
  value in the study. In 0.6-0.6 the same market path hit that cell's stop at 15:10: −45.93, a further loss of 6.11.
  On the same historical market path, different simulated pricing assumptions, with their corresponding exit
  thresholds, produced different trade outcomes. This shows that the evaluation is sensitive to the pricing
  assumptions; it neither confirms real-market P&L nor shows that the pricing model alone decides the result.
- **Near breakeven at 15:00:** 2026-07-23 gained in both cells where it was in the band (+37.65, +22.59).
  2026-05-06 (1.0-0.6 only) was at −1.49 and stopped at 15:15 for −72.43, a continuation of −70.94, the largest
  late loss in the study.
- Holding was not uniformly harmful or beneficial: the gains were many and small, the losses rare and in one case
  large, and the base cell had no late loss at all.

## 5. Realized late-session risk proxy (design §5.4; original v3 path only)

| Date | Cell | Minutes held after 15:00 | Max adverse mark (USD) | Max favorable mark (USD) | Max single-step adverse (USD) | Max adverse SPX move (pts) | Touched short strike | Continuation |
|---|---|---|---|---|---|---|---|---|
| 04-15 | 1-1 | 45 | 10.18 | 118.31 | 27.20 | 3.82 | no | +118.31 |
| 07-23 | 1-1 | 25 | 3.22 | 37.65 | 3.22 | 4.25 | no | +37.65 |
| 08-04 | 1-1 | 30 | 60.51 | 13.90 | 37.01 | 9.72 | no | +13.90 |
| 10-07 | 1-1 | 5 | 0.00 | 18.55 | 0.00 | 0.00 | no | +18.55 |
| 04-15 | 0.6-0.6 | 10 | 6.11 | 2.00 | 8.11 | 1.97 | no | −6.11 |
| 07-23 | 0.6-0.6 | 25 | 1.93 | 22.59 | 1.93 | 4.25 | no | +22.59 |
| 08-04 | 0.6-0.6 | 30 | 36.31 | 8.34 | 22.20 | 9.72 | no | +8.34 |
| 10-07 | 0.6-0.6 | 5 | 0.00 | 11.13 | 0.00 | 0.00 | no | +11.13 |
| 05-06 | 1.0-0.6 | 15 | 70.94 | 0.00 | 27.45 | 8.33 | no | −70.94 |
| 07-23 | 1.0-0.6 | 25 | 1.93 | 22.59 | 1.93 | 4.25 | no | +22.59 |
| 08-11 | 1.0-0.6 | 15 | 0.00 | 10.91 | 0.00 | 0.33 | no | +10.91 |

- Positions were held 5 to 45 minutes past 15:00, every step had a valid mark (0 unvalued minutes), and no position
  touched its actual short strike on the observed original paths. The largest adverse SPX move was 9.72 points
  against distances at 15:00 of 9.61 to 24.46. Not touching the strike does not mean the positions carried no risk:
  05-06 lost 70.94 after 15:00 without touching it.
- The largest adverse mark excursion in the base cell (08-04, 60.51 USD, 37.01 in one step) was recovered before the
  take-profit: a temporary adverse mark move did not necessarily end in a failed trade. The only adverse excursion
  that ended as a realized late loss is 05-06 in 1.0-0.6, which shows that late-session risk can be real; the sample
  is too small to build an exit rule on.
- Only the original holding path is used; no move after v3's exit is counted, and the order of prices inside a
  five-minute candle is not inferred. This is a realized proxy, not a measured option gamma, and the pricing model may
  have its largest errors this close to expiry.

## 6. A and B consistency (review §八)

Confirmed by the report-table script, which stops on any material difference: in every cell A and B executed on the
same trades, at the same exit time, with identical net P&L per trade. With the same entry fill, fees and fill model,
identical net means identical exit fills; A's net also equals the 15:00 estimated net, so both exit at the 15:00
estimated fill. All metrics, paired daily differences (146 / 95 / 51 days), benefit/cost figures, early-exit lists and
populations are identical; B − A = 0 everywhere. Only the exit reason and the variant label differ. The formal B vs A
reading was still made under the original rule (§3).

## 7. Answers to the review questions (interpretation only; no new criterion)

1. **Economic effect of a fixed 15:00 exit on v3.** In the base cell it lowered net P&L by 188.42 (286.18 → 97.76,
   −1.29 per day), because all 4 positions it closed went on to v3 take-profits. It lowered net P&L in 0.6-0.6 by
   35.95, did nothing in 0.6-1.0 and raised it in 1.0-0.6 by 37.43. Every interval includes zero.
2. **Large late losses.** The base cell had none to reduce: loss reduction 0.00, and max loss, worst 5 and worst 10
   are unchanged in every cell. A would have avoided one late loss of size, 2026-05-06 in 1.0-0.6 (−72.43 → −1.49),
   and 6.11 of a stop in 0.6-0.6.
3. **Profit given up.** Yes: 188.42 in the base cell (4 of 4 closed trades were v3 winners), 42.07 in 0.6-0.6 and
   33.50 in 1.0-0.6. Per trade it was small, because the profit left at 15:00 was small (§4), except 2026-04-15 in
   1-1, where a position at a loss recovered by 118.31.
4. **Risk and return of holding.** In this sample holding past 15:00 earned many small gains (8 to 38 USD, plus one
   118) and incurred two losses, one negligible and one of −70.94, both outside the base cell. Positions held 5 to 45
   minutes, none touched the short strike. Holding was favorable in two cells, neutral in one and unfavorable in one.
   Too few trades to estimate the relation between the two.
5. **A and B identical?** Yes, in exit trades, times, fills, P&L and every aggregate (§6).
6. **Extra value of the dynamic exit?** None in this sample: NO DYNAMIC VALUE. Every position still open at 15:00
   was already near its strike (D3 0.31 to 0.68 ≤ K = 1.0), so B could not behave differently from A. This says
   nothing about dynamic exits in other strategies or samples.
7. **Is the sample enough for a candidate?** No. 4 base-cell trades, 1 in reference, 6 distinct original trades. The
   same trade appearing in several cells is one market observation, not several. No exit rule is proposed.
8. **Lessons for future strategy design** (observations, not findings):
   - Under v3's TP and stop, very few positions are still open at 15:00 (≤ 3.6 %), so any late-session rule has
     little reach on v3. The coverage phase showed this before scoring, at no economic cost.
   - The profit still available at 15:00 on a winning short spread is bounded by its mark and was small here; the
     cost of a late exit on winners is therefore small per trade but certain, while its benefit depends on rare late
     losses.
   - Near expiry, different simulated pricing assumptions can give different exit outcomes on the same market path
     (2026-04-15: TP in one cell, stop in another). Future late-session work should read the model mark together with
     the raw SPX path, the actual short-strike distance, the remaining-EM distance and several pricing scenarios. The
     pricing model and the scenarios are not changed here.
   - A distance threshold such as K = 1.0 cannot separate positions if every survivor is already inside it; a future
     design would have to check the distance distribution of the survivors first.

## 8. Discussion: possible survivor selection (not tested)

Positions far from their short strike may have reached the take-profit before 15:00, so the positions still open at
15:00 may be concentrated near the strike. That would explain why every survivor was `NEAR`. The study did not test
this mechanism and adds no hypothesis or test for it; it is kept as an observation for future research.

## 9. Limitations (to keep with the result)

- **INSUFFICIENT REACH (main limitation).** Under v3's entry, TP and stop, few positions are still open after 15:00:
  4 of 111 in the base cell (1 in reference), 6 distinct original trades across the four cells. This limits both the
  total improvement any late-session exit can deliver on v3 and how far this result can be relied on. It does not
  replace the formal NO ADVANTAGE classification, and none of 15:00, K, the monitoring frequency, the periods or the
  minimum effect is adjusted for it. The intervals are descriptive, and the cells are not independent samples.
- **Model prices.** Marks and fills are model prices, not quotes; errors are likely largest near expiry.
- **Parity scope.** P1/P2 verify the base trace's marks, every entry and every cell's original exits; the other three
  cells' intermediate marks are not independently verified. The parity report lists problems, not comparison counts.
- **Coverage seen first.** The coverage, which already showed A ≡ B and that ADVANTAGE was unreachable, was seen
  before scoring. Nothing was changed after it: not the rules, the minimum effect, the cells, K, 15:00, the 15:45
  exit, the five-minute monitoring or the sample.
- **Five-minute steps.** Moves inside a step are not seen.
- **Post-hoc tables.** The report tables are extractions from the scored records for the review questions, not
  additional tests.
- **Rendering.** The coverage group-share column (§2) and the `-0.00` in the score report are display issues only;
  they do not affect any calculation or classification. The original bytes are kept.
- **Lint.** pyflakes was not run for the implementation (it hangs on this machine); tests, compile and diff checks
  passed (1187 tests at `724e876`).
- **Known report-script defect** (§9a).

## 9a. Report tables verification (user decision 2026-12-05: Option 1, record without fixing)

**Result: FORMAL OUTPUT REPRODUCED; ONE KNOWN FAIL-CLOSED DEFECT ACCEPTED.** Full record:
[research/M017/score-724e876-report-tables-verification.md](../research/M017/score-724e876-report-tables-verification.md).

- **Formal research verification: PASS.** The recorded report script, run on the unmodified formal score file,
  reproduced the recorded tables byte for byte (`ed0a921f…`).
- **Synthetic invalid-input verification: 17 of 18 PASS, 1 FAIL.** The SHA-256 pin, create-only output and 15
  synthetic A/B differences all stopped through the script's own checks with no output. An A/B exit attached to a
  trade outside HELD_PAST_1500 stopped through an **uncontrolled TypeError**.
- **Root cause:** the report script reads `state1500.estPnl` before checking that the trade belongs to
  HELD_PAST_1500; a trade with no 15:00 state has `state1500` = None. This is an error-handling order defect in the
  report verification code, not a display issue.
- **Expected:** check the group first, then the group's 15:00 state, then compare values, with a controlled message.
  **Actual:** an unexpected exception stops the program; no report output is written.
- **Impact:** the message does not state the input violation and the explicit group check does not run. The program
  still fails closed, and no wrong report file is produced. The formal scoring, the classification and the report
  tables are not affected. This invalid case did not occur in the formal research inputs, and the upstream coverage
  and scoring logic checks confirmed the formal trade groups. That is not a claim that the input can never occur.
- **Kept as it is:** `score-724e876-report-tables.py` (`5dc0dbb8…`) and its output are not fixed or regenerated. A
  future reuse of this logic fixes the check order in a new implementation, with a synthetic test (lessons learned).

## 10. What this does not change

- v3 stays the official baseline: TP, SL, the 15:45 Mandatory Exit, entries and the pricing model are unchanged.
- The A021/A022 protocol is unchanged. Sealed data stays sealed, and Track B is not affected.
- No candidate, exit rule, parameter, backtest or version follows from this analysis.

## 11. Decision (user, 2026-12-05)

**1. Result.** A NO ADVANTAGE; B NO ADVANTAGE; B vs A NO DYNAMIC VALUE. M017 is **CLOSED — NO ADVANTAGE / NO
DYNAMIC VALUE**, main limitation **INSUFFICIENT REACH**. The paired results are accepted: 1-1 −1.29, 0.6-0.6 −0.25,
0.6-1.0 0.00 and 1.0-0.6 +0.26 USD per day. No phase is rerun, and no definition, parameter or classification rule is
changed.

**2. How to read it.** In the base cell all 4 affected trades reached v3's take-profit. The early exit reduced no
loss and gave up 188.42 (net 286.18 → 97.76); max loss, worst 5 and worst 10 did not improve; the reference max
drawdown rose. The study therefore does **not** support moving the 15:45 Mandatory Exit to 15:00, nor adding a
dynamic late-session exit at remaining-EM distance 1.0. This holds for the current v3, the current definitions and
the opened sample only. It does **not** show that late-session risk does not exist, that a 15:00 exit has no value in
any strategy, that remaining EM has no value for risk analysis, or that gamma risk management has no value.

**3. Reach.** HELD_PAST_1500 was 4 of 111 in the base cell and similarly rare elsewhere; the 6 distinct trades are
not independent samples across cells. INSUFFICIENT REACH is the main limitation and does not replace the
classification. Nothing is adjusted for the sample size.

**4. Dynamic exit.** A and B were identical in trades, exit times, prices and P&L, because every position held at
15:00 had D3 ≤ 1.0. The data gave no variation that could separate a fixed from a dynamic exit. NO DYNAMIC VALUE does
not show that dynamic exits have no value in other market states or strategies. K is not changed to create an A/B
difference.

**5. Continuation value** (kept as descriptive findings; no new exit signal): the remaining profit of positions in
profit at 15:00 was small (10.60–29.07 USD) and partly realized; 2026-04-15 recovered in one cell and lost further in
another under different pricing assumptions; 2026-05-06 (1.0-0.6) lost a further 70.94, so late-session risk can be
real, but the sample cannot support an exit rule; 2026-08-04 had a 60.51 USD adverse mark move and still reached the
take-profit, so a temporary adverse mark move does not necessarily end in a failed trade; no observed original path
touched the short strike, which does not mean the positions carried no risk.

**6. Pricing.** Different simulated pricing assumptions and exit thresholds can give different outcomes on the same
market path. This is not confirmed real-market P&L, and the pricing model is not claimed to decide results alone. It
supports reading model marks with the raw SPX path, the actual short-strike distance, the remaining-EM distance and
several pricing scenarios in future work. No pricing model or scenario is changed or added; M016 and M017 are not
rerun.

**7. Display issues and the report-script defect.** The coverage share column and the score report's `-0.00` are
accepted as display issues. The report-script defect is accepted as a known fail-closed implementation limitation
(§9a). All original bytes are kept.

**8. What follows.** No candidate from M017; v3 and its 15:45 Mandatory Exit are unchanged; no other start time,
remaining-EM threshold or parameter search. The M017 implementation and diagnostic tools are kept for research on
future strategy versions. The research focus moves to **M018 — 14:00 Entry Cutoff**, Research Design revision 0 after
the closing commit and its fresh-clone verification. M019–M021 stay BACKLOG. The A021/A022 protocol is unchanged and
Track B is not affected.
