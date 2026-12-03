# A022 — Check of the frozen five-day block bootstrap test (M007)

The full tables are in [research/M007/result-161bb08.md](../research/M007/result-161bb08.md) and its `.json`. They
were produced by `scripts/m007-block-bootstrap-check.py` in the official mode and are unedited. The design is
[research/M007-block-bootstrap-check.md](../research/M007-block-bootstrap-check.md) (revision 2 with its
implementation review).

## 1. Metadata

- Analysis ID: A022
- Strategy ID: `odte-spx-credit-spread`
- Strategy Version: 3 (official baseline). No candidate is judged.
- **Run:** one official run from the clean commit `161bb08`.
  - 4,000 paths per point, N = 250, Python 3.12.10, numpy 1.26.4.
  - Frozen stream SHA-256 `1aa08963…3f068c`, as recorded in the design.
  - 252 grid points; stages 1–4 PASS.
  - Result SHA-256: `.md` `cab0990c…4baa`, `.json` `f10c0a11…1fa3`.
- **Provenance:**
  - A background run started in this session was reported stopped by the operating environment for low memory.
    Right after that, no output directory existed.
  - The result files were later written at 2026-12-03 11:59:42 by a complete official run from `161bb08`, outside
    the tool calls recorded here. The user is asked to confirm that they started it.
  - They are the only official output. No second run was started: outputs are create-only, and the protocol allows
    one run.
- **Inputs:** the 25 existing runs used by M006, fingerprinted in the result. No backtest, no raw candle data, and
  no date after 2026-11-24.
- Research task: M007. Category: METHOD.
- Analysis Date: 2026-12-03
- Analyst / LLM Model: Claude Opus 5.5 (`claude-opus-5-5`)
- Previous Analysis IDs: A001–A021

## 2. Executive Summary

All numbers hold under the M007 scenarios:
- the library of 65 pairs from three rejected candidates;
- mechanisms A–D;
- the 146-day pool;
- N = 250.

They are not properties of a future candidate.

1. **Independent differences (Scenario I): the frozen test meets both preset bounds under A, B and C.**
   - **False positives at Δ = 0:** 133–206 of 4,000 (3.3–5.2 %) at all 18 A/B/C points, against the bound of 240.
   - **Power at +8** (p = 0.25):
     - A: 3,706 daily and 3,704 weekly (92.6 %);
     - B: 3,461 and 3,421 (86.5 % and 85.5 %);
     - C: 3,919 and 3,919 (98.0 %).

     The bound is 3,120.
2. **Mechanism D does not meet the false-positive bound** at any of its 6 Scenario I points: 254–321 of 4,000
   (6.4–8.0 %).
   - D draws only added trades, whose differences are skewed. A bootstrap mean test is known to be oversized for
     skewed data with few non-zero days. That is a likely explanation, not a verified one.
   - Under the full adoption rule D never passes, because C6 blocks every D path (eight criteria 0/4,000 at
     p = 0.25). So the test's oversize does not turn into false adoption there.
3. **Runs of differences (Scenario II):**
   - **At ρ = 0.5,** A, B and C meet the bound (192–204 of 4,000). D does not (346, 8.7 %).
   - **At ρ = 0.8,** no mechanism meets it (345–613 of 4,000, 8.6–15.3 %).
   - **What ρ = 0.8 means.** It makes the daily differences' lag-1 correlation about 0.64. The real paired series of
     E015–E017 show lag-1 autocorrelations of −0.07 to +0.07, and five-day variance ratios of 0.61–1.10. They show no
     sign of strong persistence, though these series are short.
4. **Effect bar and joint adoption.** In Scenario I at p = 0.25, true Δ = +8:
   - **The effect bar.** P(observed mean ≥ 8) is 0.478–0.511 across mechanisms, which confirms the "about one half"
     approximation.
   - **The SD of the 250-day mean.** It is 2.76 (A), 3.05 (B), 2.36 (C) and 1.48 (D), against the A021 approximation
     of 2.6–2.7.
   - **All three items on the same path** (daily):
     - A: 0.244 (977), limited by the eight criteria at about 0.36, mainly C8;
     - B: 0.481 (1,925);
     - C: 0.483 (1,932);
     - D: 0.000 (C6).
   - **Larger true effects:**

     | True Δ | A | B |
     |---|---|---|
     | +10 | 0.324 | 0.723 |
     | +12 | 0.347 | 0.882 |

   - **For B and C, the effect bar is the binding item.**
5. **Joint false adoption** (all three on one path) **at Δ = 0, p = 0.25:**
   - 0.2 % in Scenario I;
   - 1.2–1.5 % at ρ = 0.5;
   - 4.0–5.9 % at ρ = 0.8.

   The effect bar protects the joint rule in strong runs, but not fully.

## 3. Checks (stages 1–4, all PASS)

- **Stages 1–3 (reused from M006):**
  - inputs and the seal;
  - four-cell reconciliation;
  - the library: 7/18/27/13 pairs with the published sums;
  - historical scoring of A017–A020 reproduced exactly.
- **Stage 4:**
  - **The test:**
    - k equals the exact rational loop on integer, float and tie-rich series;
    - the two user counterexamples give k = 1,531 and 2,456 at chunk sizes 1, 7 and 500;
    - all-zero d gives k = 20,000;
    - circular indexing and constant shift are checked;
    - k = 999 passes and k = 1,000 fails;
    - the chunk size does not change k.
  - **The stream:** the SHA-256 matches.
  - **Scenario II:**
    - transitions and the reuse rate pass the path-residual checks at ρ = 0, 0.5 and 0.8;
    - fresh pair draws pass the chi-square test;
    - the injected effect is within 4 SE of +8 for all mechanisms and ρ;
    - C's drop decision is inherited on reuse and fresh on a new draw;
    - ρ = 0 equals Scenario I on every one of 4,000 paths per mechanism, through the formal entry.
- **Grid sanity:**
  - the draw rate and the changed rate are about 0.25 at p = 0.25. Under C at +8, the changed rate is 0.216, because
    dropped added losses are not changes;
  - the injected means are within 2.62 SE of Δ at all 219 reachable points, which is consistent with Monte Carlo
    error over that many points.

## 4. Results

### 4.1 Preset bounds (integer counts out of 4,000)

| Bound | Points | Met | Not met |
|---|---|---|---|
| False positives ≤ 240, Scenario I, Δ = 0 | 24 (A–D × 3 p × 2 schemes) | 18 (all of A, B, C) | 6 (all of D: 254–321) |
| False positives ≤ 240, Scenario II ρ = 0.5 | 4 | A 198, B 204, C 192 | D 346 |
| False positives ≤ 240, Scenario II ρ = 0.8 | 4 | — | A 364, B 409, C 345, D 613 |
| Power ≥ 3,120, Scenario I, p = 0.25, Δ = +8, A–C | 6 | all (3,421–3,919) | — |

As pre-declared, every point that does not meet its bound is reported here and returned to the user. The D and
ρ = 0.8 crossings are consistent across all their points, so they are not isolated Monte Carlo noise.

### 4.2 Test pass rate at p = 0.25, Scenario I daily

| Mechanism | Δ −3 | 0 | +3 | +5 | +8 | +10 | +12 |
|---|---|---|---|---|---|---|---|
| A | 0.003 | 0.044 | 0.301 | 0.592 | 0.926 | 0.987 | 0.998 |
| B | 0.003 | 0.045 | 0.258 | 0.521 | 0.865 | 0.957 | 0.986 |
| C | 0.003 | 0.048 | 0.298 | 0.640 | 0.980 | UNREACHABLE | UNREACHABLE |
| D | 0.001 | 0.070 | 0.551 | 0.902 | 1.000 | 1.000 | 1.000 |

In Scenario II the power falls with ρ. For B at +8 it is 0.862 at ρ = 0, 0.659 at ρ = 0.5 and 0.466 at ρ = 0.8.

### 4.3 The three items and their joint rate at p = 0.25, Δ = +8, Scenario I daily

| Mechanism | Test | Effect bar | Eight criteria | All three |
|---|---|---|---|---|
| A | 0.926 | 0.490 | 0.355 | 0.244 |
| B | 0.865 | 0.485 | 0.944 | 0.481 |
| C (idealized) | 0.980 | 0.485 | 0.964 | 0.483 |
| D | 1.000 | 0.511 | 0.000 | 0.000 |

- **The items are not independent.** For B, all three pass in 0.481 of paths, while the product of the three rates
  would be about 0.40.
- **Where the joint rate comes from.** The effect bar sets the joint rate for B and C, the eight criteria for A, and
  C6 for D.

### 4.4 Normal approximation of the effect bar

- **In Scenario I,** Φ((Δ − 8) / SD) with the simulated SD fits the effect-bar rate within 0.04 at every reachable point, and within about 0.02 for A
  and B at p = 0.25.
  For A at +10 it gives 0.761 against an observed 0.745, and at +12 it gives 0.914 against 0.919.
- **"About +10.2 for 80 %" (A021)** holds for SDs near 2.7. With B's SD of 3.05, the 80 % point is nearer +10.6.
- **In Scenario II,** the SD grows with ρ: 3.9–4.4 at ρ = 0.5 and 5.8–7.1 at ρ = 0.8. The bar's pass rate at +10
  falls accordingly, for example to 0.556 for B at ρ = 0.8.

## 6. Data Quality & Reliability

- **Implementation: HIGH.**
  - All stage checks passed. The test is exact, with two user counterexamples as regressions.
  - One independent review and two user reviews were made, and their findings were fixed with tests.
  - The run is reproducible from `161bb08`.
- **Model: MODERATE to LOW.**
  - **The library** has 65 pairs from three rejected entry-rule candidates.
  - **The mechanisms are models.** C is idealized. D is the only frequency-driven case, and the only one with
    strongly skewed differences.
  - **The pool** has 146 days.
  - **The dependence model** is a simple Markov persistence. The real anchors are short and cannot pin down
    dependence.
- **Pricing** is simulated, in the base cell, as in the protocol.

## 9. Diagnosis

- **Comparable to past candidates (A, B, C; independent or moderately persistent differences).** The frozen test
  holds its 5 % level and has at least 85 % power at +8.
- **Skewed, frequency-driven differences (D).** The test is oversized by 1.4–3 percentage points. The current
  adoption rule still never adopts D-type candidates, because of C6, so this is a property of the test that the
  rule currently masks.
- **Strong persistence (ρ = 0.8).**
  - Five-day blocks are too short for runs this long. False positives roughly double, and power at +8 drops to
    0.47–0.87.
  - The effect bar limits joint false adoption to 4.0–5.9 %.
  - Past candidates' paired differences show no such persistence.
- **Adoption at the minimum target is a coin flip, by construction.** A candidate whose true gain is exactly +8 is
  adopted about half the time under B and C, and a quarter under A. This is what the user chose: +8 is a floor for
  the observed mean, not the true effect the rule is calibrated to detect.

## 11. Recommended Next Step (for the user's decision)

M007 changes nothing in the protocol, as pre-declared in its section 8. The findings return to the user:
1. **Keep the frozen protocol for the next candidate (recommended).**
   - In the scenarios closest to past candidates, it meets both preset bounds.
   - The two cases that do not meet the false-positive bound are covered differently:
     - **D:** the adoption rule blocks it through C6;
     - **ρ = 0.8:** a level of persistence not seen in past candidates, where the effect bar holds joint false
       adoption at 4.0–5.9 %.
   - Record these as known limits of the frozen test.
2. **Optionally, pre-register a descriptive dependence report for the validation period.** Report the lag-1
   autocorrelation of d and the five-day variance ratio, so that a reader can see whether the validation period
   looked like Scenario II. It would not change the decision rule. Adding it is the user's call, before any freeze.
3. **If the user wants a dependence-robust or skew-robust test instead,** that is a new design: for example a longer
   block, or a test adjusted for skewness. It would be reviewed before being run on the same opened data. It cannot
   be chosen from these results without that step.
4. **Data:** the data after 2026-11-24 stays sealed, and the five sealed days stay excluded from the 250.
5. **Records:** the result files stay unedited, and this analysis is not changed after approval.

## 13. Final Recommendation

**KEEP_PROTOCOL** (the frozen test, the +8 bar, 250 days, C6 and C8 unchanged).
- The bounds are met for A, B and C with independent or moderately persistent differences.
- The bounds are not met for D and for strong persistence. Both are recorded as known limits and returned to the
  user, as pre-declared.

### Human Decision

PENDING.
