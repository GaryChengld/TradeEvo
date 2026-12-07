# E023 Phase 1 — Regression Adjudication & Outcome-free Coverage Review

Date 2026-12-07. **Awaiting user review.** No candidate backtest, exit evaluation, P&L or economic read. Nothing committed
or pushed. v3 = OFFICIAL BASELINE; v25 = DEVELOPMENT BASELINE — UNVALIDATED.

All counts below are descriptive observations on 146 already-exposed days. No significance test was made.

## 1. Regression exception record and final status

Record: [regression-adjudication.json](regression-adjudication.json). The original stop report and outputs are unchanged.

| | |
|---|---|
| Original Regression Result | **8/8 FAIL** |
| Adjudicated Regression Result | **8/8 PASS — APPROVED NON-SEMANTIC EXCEPTION** |
| Exception | `metrics.daysWithDataErrors` (archived 2, current 0), these eight runs only |
| Acceptance Timing | **POST-RESULT HUMAN ADJUDICATION** (not declared before the runs) |
| Cause check | archived records list errors for 2026-04-01 and 04-02 only; no excluded raw file was read |
| Other differences | none |
| Step-level decision parity | base cells only: v3 10,220/10,220 and v25 10,220/10,220 |
| Trade and day parity | all four cells of both versions (8/8); non-base cells store no step trace |

Execution identity: implementation `4255d8bb6f699188714311dca1c232cd66f3cf54`; JAR
`aeec37ff52bc53b9f2e2e51ed5182aabe78da792893700ecf454a2a3b2941f0e`; design, configuration manifest, pricing file and
146-file input manifest as in `execution-provenance.json`.

## 2. Harness identity, tests and legacy parity

Sources in [harness/](harness/); frozen before any candidate run in [harness-freeze.json](harness-freeze.json)
(SHA-256 `1d45e1524879e7758688f33602e8730b1debd4e2c6428d07ea7b2423d2fd971e`); definitions and output schema in
[coverage-definitions.md](harness/coverage-definitions.md). It runs against the classes of the frozen JAR and changes no
production code. It only calls the `Evaluator` with a flat state.

- Synthetic tests: 36 Java checks (no entry, first entry, rejected candidate, missing data, incomplete search, direction
  tie, no fallback, daily cap, same entry as `BacktestReplay`, guards, valuation) and 8 analysis tests; all pass.
  The Java tests were run and failed before the harness existed; the analysis tests likewise.
- Mutations: 10 of 10 killed. Synthetic end-to-end smoke over 146 synthetic days passed.
- **Legacy entry parity** ([harness-verification.json](harness-verification.json)):

| | v3 | v25 |
|---|---|---|
| Entries reproduced (time, side, strikes, price, credit, scores, rules, delta, facts, quality) | 111/111 | 105/105 |
| No-trade days | 35 | 41 |
| Reachable steps, whole decision record identical | 2,790 | 3,259 |
| Later steps, state-independent fields identical | 6,116 | 5,647 |
| Entry fills of all four cells reproduced; identity equal across archived cells | yes | yes |

- On every candidate step, market facts, data quality and non-wall rule results equal v25's (0 mismatches); the new
  `CREDIT` facts satisfy their definitions (0 violations).

## 3. Contract construction coverage (direction-level)

| | v26 all | v26 reachable | v27 = v28 all | v27 = v28 reachable |
|---|---|---|---|---|
| Scheduled evaluations | 8,906 | 4,123 | 3,650 | 2,028 |
| Available (SPX and VIX) | 8,677 | 3,908 | 3,549 | 1,927 |
| Direction attempts | 17,812 | 8,246 | 7,300 | 4,056 |
| `FEASIBLE` (OK) | 10,644 (59.8%) | 5,154 (62.5%) | 5,496 (75.3%) | 3,100 (76.4%) |
| `SUPPORTED_NO_FEASIBLE_SPREAD` (NF1) | 6,710 (37.7%) | 2,662 (32.3%) | 1,602 (21.9%) | 754 (18.6%) |
| `MISSING_MARKET_DATA` (all MD2, VIX) | 458 (2.6%) | 430 (5.2%) | 202 (2.8%) | 202 (5.0%) |
| `INVALID_PRICING` (IP1–IP3) | 0 | 0 | 0 | 0 |
| `INCOMPLETE_SEARCH` (IC1–IC3), provisional candidates | 0 | 0 | 0 | 0 |
| MD1, MD3 | 0 | 0 | 0 | 0 |
| Admitted trades | 94 | 94 | 80 | 80 |

- Zero incomplete search is a property of the model pricer, which values every strike. It says nothing about real quotes.
- **Availability falls through the day** (v26 feasible share of valued attempts): 10h 82%, 11h 73%, 12h 64%, 13h 53%,
  14h 37%, 15:00 35%.
- By VIX group (v26, all attempts): LOW 721/1,390 (52%), MEDIUM 9,608/15,626 (61%), HIGH 315/338 (93%). CALL 54%, PUT 66%.
- The frozen outputs do not separate "maximum credit below 1.00" from "grid skips the band" inside NF1.

Final admission on reachable steps (v26): OPEN 94, BELOW_THRESHOLD 3,317, DATA_INSUFFICIENT 700, INVALID_PRICE 12 (all
NF1). **`INVALID_PRICE` understates construction failure**, see section 5.

No fallback direction: on 11 reachable v26 steps (6 for v27) the side chosen by score had no spread while the other had
one; none was admitted. Every admitted side equals the score choice (94/94, 80/80, 80/80).

## 4. Credit, delta, distance and VIX

### 4.1 Matched construction (same date, time, side; medians, v25 → candidate)

| v26 | pairs | adjusted credit | \|dev from 1.10\| | \|short delta\| | distance, points | distance / EM |
|---|---|---|---|---|---|---|
| Combined | 10,644 | 0.531 → 1.096 | 0.569 → 0.049 | 0.087 → 0.163 | 42.7 → 30.4 | 0.67 → 0.47 |
| CALL | 4,772 | 0.558 → 1.099 | 0.542 → 0.050 | 0.083 → 0.152 | 40.1 → 30.1 | 0.62 → 0.47 |
| PUT | 5,872 | 0.520 → 1.094 | 0.580 → 0.048 | 0.089 → 0.170 | 45.5 → 30.6 | 0.70 → 0.48 |
| VIX LOW | 721 | 0.478 → 1.094 | 0.622 → 0.053 | 0.082 → 0.171 | 35.6 → 24.6 | 0.62 → 0.43 |
| VIX MEDIUM | 9,608 | 0.532 → 1.096 | 0.568 → 0.049 | 0.087 → 0.163 | 42.9 → 30.6 | 0.67 → 0.47 |
| VIX HIGH | 315 | 0.608 → 1.100 | 0.492 → 0.033 | 0.095 → 0.157 | 83.1 → 63.4 | 0.99 → 0.75 |

- In **every** matched pair (v26 and v27) the candidate's credit is closer to 1.10, its short strike is closer to spot,
  and **\|short delta\| > 0.10 (100%)**. Maximum \|short delta\| 0.246.
- Research question (low VIX): yes, low VIX needs a larger delta and a nearer short strike, but so does every VIX group.
  The delta rise is largest in LOW (about 2.1 times) and smallest in HIGH (about 1.65 times). In points, LOW has the
  nearest strikes.

### 4.2 Admitted trades (medians; different samples, not a pure contract effect)

| | entries | credit | \|dev\| | \|short delta\| | \|long delta\| | distance | EM | distance / EM | VIX | minutes to close | delta > 0.10 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| v25 | 105 | 0.593 | 0.507 | 0.091 | 0.058 | 50.6 | 73.9 | 0.69 | 16.8 | 355 | 0 |
| v26 | 94 | 1.112 | 0.042 | 0.156 | 0.097 | 36.0 | 72.9 | 0.49 | 16.6 | 342 | 94 |
| v27 | 80 | 1.108 | 0.044 | 0.155 | 0.105 | 36.3 | 73.7 | 0.50 | 16.3 | 350 | 80 |
| v28 | 80 | same entries as v27 | | | | | | | | | 80 |

Admitted entries by VIX are few outside MEDIUM: v26 LOW 8, MEDIUM 85, HIGH 1; v25 LOW 7, MEDIUM 96, HIGH 2. Full
tables (mean, median, P10, P25, P75, P90, min, max, n; combined, development, reference, CALL, PUT, three VIX groups):
[coverage-summary.json](coverage-summary.json).

## 5. Gamma Wall interaction

v26 against v25, reachable steps (all scheduled in brackets):

- Selected strike changed on every side with both spreads: 5,154 of 5,154 (10,644).
- Side score: lower 484 (2,039) times, never higher. Only the wall rules can differ.
- Wall fact: true → false 165 (442); true → absent because there is no spread 319 (1,597); wall data missing 1,342.
- Eligibility lost 112 (1,124), gained 0 (42, from broken ties). Same-step switch to the opposite side: 0.

**Supplementary split, added after the summary was seen** ([coverage-supplement.json](coverage-supplement.json)): a side
with no spread has no wall fact, so it loses the wall points and shows as `BELOW_THRESHOLD`. Of the 112 reachable steps
where v25 would open and v26 would not: **71 wall points lost** with a feasible spread inside the wall, **41 NF1**.

## 6. Entry reselection

Changed days by class (146 days):

| | v26 vs v25 | v27 vs v26 | v27 vs v25 | v28 vs v27 |
|---|---|---|---|---|
| Unchanged entry | 0 | 80 | 0 | 80 |
| No trade in both | 41 | 52 | 41 | 66 |
| Same side, strike only (geometry) | 62 | 0 | 56 | 0 |
| Same side, time changed | 27 | 0 | 21 | 0 |
| Opposite side | 5 | 0 | 3 | 0 |
| Removed | 11 | 14 | 25 | 0 |
| New | 0 | 0 | 0 | 0 |

- No v25 entry keeps its identity in v26. 43 of the 105 v25 entry days also change time, side or existence.
- Cause at v25's entry time for those 43: wall points lost 19 (9 removed, 8 later, 2 opposite); NF1 24 (2 removed, 19
  later, 3 opposite). Supplementary split.
- All 14 days v27 drops from v26 are entries after 12:00.

## 7. Decision reach (frozen E6, v26 vs v25)

Combined **105** (≥ 10), development **63** (≥ 3), reference **42** (≥ 3): **REACH ADEQUATE**.
It is met trivially: the contract differs on every entry day, so reach does not discriminate here.

## 8. Four-scenario identity

- Base fixes date, time, side and strikes. The other cells were not re-decided; the cell files differ only in
  `priceScenario` and `trace` (the trace output switch), and entry code reads neither. This is identity **by
  construction**, not an observation of four separate historical decision runs.
- Frozen-identity entry valuation: all evaluable (v26 94/94, v27 and v28 80/80 in every cell).
- Entry fill range: `a=1.0` cells 1.00 to 1.199; `a=0.6` cells 0.58 to 0.70, all outside the Base band (expected, not
  re-checked).
- v27 and v28: identical entries and identical step records.
- G4 disclosure: the archived v3 and v25 cells also happen to have identical entry identities across the four cells.

## 9. Preliminary G2 (entry side only; not a risk or economic judgment)

| | v26 | v27 | v28 |
|---|---|---|---|
| Adjusted credit in [1.00, 1.20] | 94/94 | 80/80 | 80/80 |
| Width 10, strictly OTM, 5-point grid | 94/94 | 80/80 | 80/80 |
| At most one entry a day; inside the window | 94/94 | 80/80 | 80/80 |
| Verdict | PASS | PASS | PASS |

## 10. Runtime (observation only; another session was using the machine)

| | v26 | v27 | v28 |
|---|---|---|---|
| Harness wall time, s | 11.4 | 8.1 | 8.3 |
| Candidate evaluation, s | 4.3 | 2.2 | 1.8 |
| v25 evaluation in the same process, s | 1.2 | 1.6 | 1.2 |

The candidate is evaluated first on each day, so warm-up is not balanced. `CREDIT` cost is small at this data size. No
optimization was made.

## 11. Track B and PCV2 identity

`df5fb9b` (previous) → `c13923d` (MR034) was reported; during this round the branch moved again to `a198c07` (MR035).
All are external commits; their results were not read. The frozen dependencies are unchanged: both selection source files
(same blobs; `unconstrained_selection.py` SHA-256 `a3334817…`), the ten pricing classes and `pricing-models.json` (same
blobs at `e3d817e6`, Track A and the Track B tip). E023 keeps the pinned `df5fb9b` identity. Nothing in Track B was
written.

## 12. Failure records

Kept from the earlier round: the raw-versus-canonical hash check error, the wrong working directory run, the broken
heredoc. This round, all before any candidate run: the first mutation attempt did not start (wrong bash path); the first
freeze stopped because my cell check did not allow the `trace` difference (condition and definition text corrected, then
frozen). No candidate result, frozen file or unauthorized data was affected.

## 13. Storage

Complete SHA-256 of every output and repository file: [storage-manifest.json](storage-manifest.json). External outputs:
`C:/Workspaces/sharedData/ODTE-SPX/backtest-results/E023/`. Candidate outputs contain no exit, mark, P&L or metric
field (scanned). **BACKUP NOT AVAILABLE.**

## 14. Limitations

- Prices and deltas are model estimates; coverage rates are rates of the model, not of a market.
- 146 exposed days; shared-data dependence and cumulative overfitting risk remain.
- Harness and tests were written by the same author; parity with the archived v3 and v25 records is the independent check,
  and it exercises `DELTA`, not `CREDIT`.
- The cross-Track items of final design section 4 stay UNVERIFIED; PCV2 Level 1 was not run.
- No lifecycle reach, G3 or G4.
