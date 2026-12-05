# A029 — M015: Opening Range boundary behaviour, one scoring

**The record:**
- The raw scoring output is [research/M015/score-761807a.md](../research/M015/score-761807a.md) and its `.json`.
  - It was produced once by `scripts/m015-or-boundary.py score` from a clean clone of `761807a`.
  - It is unedited.
- **Coverage it is bound to:** [research/M015/coverage-repro-761807a.md](../research/M015/coverage-repro-761807a.md).
  - This is the Provenance Repair / Reproducibility Verification run.
  - It is identical in research content to the formal coverage of `e096ea0`
    ([research/M015/coverage-repro-761807a-compare.md](../research/M015/coverage-repro-761807a-compare.md)).
- **Descriptive day influence** (review question 9; not pre-registered, no test):
  [research/M015/score-761807a-day-influence.md](../research/M015/score-761807a-day-influence.md).
- **Design:** [research/M015-opening-range-boundary-behaviour.md](../research/M015-opening-range-boundary-behaviour.md),
  revision 1 with C1. Decisions D1–D9 are in its §13.

**Human decision: APPROVED in principle (user, 2026-12-04), revision 1.** M015 is **CLOSED — NO SIGNAL**.
- **Accepted readings:**
  - H1 REJECTION: NO SIGNAL;
  - H2 PRESSURE: NO SIGNAL;
  - H3 HOLD: INSUFFICIENT EVIDENCE;
  - H4 FAILED_BREAKOUT: NO SIGNAL;
  - shrinking pullbacks: INSUFFICIENT OBSERVABLE EVIDENCE.
- No formal rule or candidate is supported.
- **Revision 1:**
  - the scoring-rule check (§3a), which passed;
  - the user's decisions (§8): Phase 4 NOT EXECUTED / DEFERRED, Phase 5 NO CANDIDATE, Q3 not evaluated;
  - H2 recorded as the future candidate hypothesis "Boundary Pressure Beyond Proximity";
  - the Q6 split, 11 / 13.
- The provenance repair (`761807a`) and the IDENTICAL reproducibility result are accepted.
- Every record is kept: the original and repaired coverage, the comparison, the scoring and the day-influence
  check. There is no further rerun or rescoring.

## 1. Metadata

- **Analysis ID:** A029.
- **Strategy:** `odte-spx-credit-spread`. v3 stays the official baseline.
- **Category:** RESEARCH (market behaviour, exploratory on opened data, 2026-04-01 … 2026-11-24).
  - It is not a backtest and proposes no candidate.
- **Implementation:** `e096ea0` (Phase 1–2) and `761807a` (provenance repair only).
  - Both commits are local and not pushed.
- **Scoring commit:** `761807acf87e3cb0c6c8a2afb11d94a2c76c38c6`.
  - The run used a clean clone with `core.autocrlf=false`. The porcelain status was empty before and after.
  - Tests in the clone passed: M015 70, M012 61 + 19, E021 11, M011 50, M007 31. All 1060 script tests passed in
    the working copy before the commit.
- **Code binding:** the design (sha256 `4464229d…`) and 12 scripts, each with path and full SHA-256 in the score
  report.
  - They are identical to the coverage run's.
  - The 11 helpers have the same hashes as those added to the `e096ea0` coverage summary. Only
    `m015-or-boundary.py` changed (provenance code).
- **Inputs:**

  | Input | Identity |
  |---|---|
  | Base run | `20261204-011356-60461730`, sha256 `55c1a97a…7515a3b60`. Checked against the coverage input's source. |
  | Coverage input | `coverage-input-e096ea0.json` `7596a84b…2aa3c210`. A fresh `extract` from `761807a` gave the same bytes. |
  | Raw files | 148, overall `90076494…2fefdbb2`. The latest date read is 2026-11-24, and no sealed file was opened. |
  | Coverage report | `coverage-repro-761807a.json` `44c3c11e…6d175c32`. |
  | Score report | `score-761807a.json` `b7bac01f…16a4a3`. |

- **Second replay:** 0 mismatches on 146 days in coverage and again in scoring.
- **Stop classes:** {M 22, L 12}, equal to A025's.

## 2. Provenance repair and reproducibility (D9)

**The defect.**
- `e096ea0`'s coverage report bound only the main script.
- The helpers are loaded with `importlib` and are not in `sys.modules`, so the binding could not see them.
- The executed code was still fixed by the commit and the clean clone, so this was a gap in the provenance record,
  not an error in the results.
- The original coverage record is kept unchanged: input, JSON, Markdown, and the summary with the 12 added hashes.

**The fix.** `761807a` changes provenance code and its tests only (§14 of the design).

**The check.** One reproducibility run was made from a new clean clone. Both commits' code then recomputed the full
research content on the same raw files and input, and the two were compared.

| Compared | Result |
|---|---|
| Report keys (all except `code`, `provenance`, `provenanceRecord`) | equal |
| Markdown from "## 1. Opening range" | equal byte for byte |
| Day classes, dropped records, missing bars, ranges | equal |
| 2032 events with their times; 10658 step records (states, location, events, TWO_SIDED) | equal |
| Pullbacks, TWO_SIDED, 111 entry states | equal |
| 15940 observations; skipped steps | equal |
| Tercile cutpoints, medians | equal |
| Matched sets with every control (H1 72 / 704, H2 56 / 596, H3 26 / 106, H4 71 / 716); counts; redundancy | equal |
| Coverage aggregates (eligibility, Q5 strike distance, Q6 stop-time states); stop-state rows; read dates; raw hashes | equal |
| Two planted differences | both detected |

Verdict: **IDENTICAL**. Phase 3 then ran once, as authorized.

## 3. Primary results (H1–H4, Holm m = 4, family one-sided α = 0.025)

θ is the mean over event days of (event − mean of matched controls).
- **Units:** H1, H3 and H4 measure U60 in EM60 units. H2 measures B60 as a probability difference.
- **Direction:** a negative θ is the hypothesized direction for H1 and H4; a positive θ for H2 and H3.

| H | Event | θ dev / ref / combined | 95 % interval (combined) | p raw / Holm | Minimum | Event days dev / ref | Reading |
|---|---|---|---|---|---|---|---|
| H1 | REJECTION | −0.046 / −0.119 / −0.070 | −0.182 … 0.011 | 0.040 / 0.120 | 0.10 | 40 / 19 | **NO SIGNAL** (direction consistent, not established) |
| H2 | PRESSURE vs matched controls | 0.159 / 0.137 / 0.151 | 0.025 … 0.267 | 0.0097 / 0.039 | 0.15 | 31 / 18 | **NO SIGNAL** (direction consistent, not established) |
| H3 | HOLD | — | — | — / 1 | 0.10 | 17 / 9 | **INSUFFICIENT EVIDENCE** (coverage, D9) |
| H4 | FAILED_BREAKOUT | 0.024 / −0.000 / 0.018 | −0.089 … 0.102 | 0.589 / 1 | 0.10 | 50 / 17 | **NO SIGNAL** |

**Readings**
- No hypothesis is SUPPORTED.
- H2 meets the minimum effect by its point estimate: 0.151 against 0.15. It fails the Holm criterion: 0.039 is
  above 0.025.
- H1 fails both the minimum effect and Holm.
- H4's estimate is about zero, against the hypothesized direction.
- **H3:** the pipeline still computes its estimate as part of the fixed procedure, and it is in the raw record. It is
  not interpreted: H3 cannot be evaluated by this study (D9).

### 3a. Scoring-rule check (revision 1; the approved design against the existing record, no rescoring)

**The approved rule** (design §9.1, revision 1, approved before any data was read):

| Item | Approved definition |
|---|---|
| Test direction | **One-sided**, in each hypothesis's stated direction (H1, H4 negative; H2, H3 positive) |
| p-value | Centred block bootstrap, B = 20000: p = (1 + #{s·(θ*_b − θ) ≥ s·θ}) / (B_valid + 1) |
| Multiplicity | Holm over H1–H4, **m = 4 always**; a stopped hypothesis enters with p = 1 |
| Significance level | **Family-wise one-sided α = 0.025** |
| Rejection rule (criterion a of SUPPORTED) | **Holm-adjusted p ≤ 0.025**, together with criteria b–d (minimum effect, both periods in direction, no side conflict) |

**The record.**
- Raw p from `score-761807a.json`. Holm recomputed by hand from those raw p, equal to the recorded values.
- In step-down form, the i-th smallest raw p is compared with 0.025 / (m − i + 1).

| Step | H | Unadjusted p (one-sided) | Step-down threshold on raw p | Raw p ≤ threshold | Holm-adjusted p | Adjusted p ≤ 0.025 |
|---|---|---|---|---|---|---|
| 1 | H2 | 0.00970 | 0.025 / 4 = 0.00625 | no | 4 × 0.00970 = **0.0388** | **no** |
| 2 | H1 | 0.04010 | 0.025 / 3 = 0.00833 | no | max(0.0388, 3 × 0.0401) = 0.1203 | no |
| 3 | H4 | 0.58897 | 0.025 / 2 = 0.0125 | no | 1 | no |
| 4 | H3 | 1 (stopped) | 0.025 | no | 1 | no |

**Result.**
- Each adjusted p is compared once with α = 0.025. That is equivalent to the step-down comparison of raw p with
  0.025 / (m − i + 1).
- The adjusted p is not compared with a stepwise threshold a second time, which would apply the correction twice.
- Both forms give the same answer: no hypothesis passes criterion (a).
- For H2: 0.0388 > 0.025. Equivalently, raw 0.0097 > 0.00625. H2 would have needed a raw p ≤ 0.00625.
- **The scoring agrees with the approved design. No conflict.** The readings stand.

**Benchmarks** (§6.3). Day-level means of the event and the matched controls (static location):

| H | Event mean | Control mean | Mean distance to the boundary at T, EM60 (events / controls) | 30-minute move toward the boundary, EM60 (events / controls) | VWAP deviation (events / controls) |
|---|---|---|---|---|---|
| H1 (U60) | 0.303 | 0.373 | 0.301 / 0.297 | −0.128 / 0.069 | −0.058 / 0.073 |
| H2 (B60) | 0.735 | 0.584 | **0.105 / 0.182** | 0.130 / 0.121 | 0.160 / 0.123 |
| H4 (U60) | 0.345 | 0.327 | 0.100 / 0.174 | 0.171 / 0.112 | 0.187 / 0.135 |

- Inside the same distance tercile, PRESSURE events sit closer to the boundary than their controls on average:
  0.105 against 0.182 EM60.
- Part of H2's raw difference may therefore still be proximity. The tercile matching cannot remove that, and the
  design states it as a limit (§11).
- The same holds for H4, whose estimate is nonetheless about zero.

**Robustness** (§9.2). H1, H2 and H4 are all **NOT ROBUST**: at least one stratum with 5 or more event days has the
opposite sign.

| H | Strata against the overall sign (θ, event days) |
|---|---|
| H1 | FULL range (+0.011, 26) |
| H2 | 11:00–12:55 (−0.141, 9); close at or away from VWAP (−0.028, 12) |
| H4 | 13:00–14:40 (−0.143, 12); 30-minute move away or flat (−0.048, 22); close at or away from VWAP (−0.017, 13); VIX low (−0.011, 34) |

**H2 descriptive companion: PRESSURE against REJECTION** (not claimable, C1).
- B60 rate: PRESSURE 0.737 (57 days) against REJECTION 0.422 (64 days), a difference of 0.315.
- It has no reading, no p-value and no part in Holm.
- It is confounded by distance, since a rejection has already moved away by construction.

## 4. Answers to the review questions

1. **Do H1, H2 and H4 meet SUPPORTED?** No. All three read NO SIGNAL.
   - H1 and H2 are "direction consistent, not established".
   - H3 stays INSUFFICIENT EVIDENCE.
2. **Does REJECTION identify states with lower risk toward the boundary?** Not established.
   - **Effect:** U60 is 0.070 EM60 lower than in matched controls. That is below the 0.10 minimum, and the Holm p is
     0.12.
   - **Concentration:** most of it is on the low side, and the reference estimate depends heavily on one day.
   - **Consistency:** the reading is NOT ROBUST.
3. **Does PRESSURE significantly increase breakout risk?** Not by the fixed criterion.
   - **Effect:** the breakout probability within T + 5 … T + 60 is 0.15 higher than at comparable moments without a
     PRESSURE. Both periods are positive and the combined interval excludes 0.
   - **Significance:** after Holm over the four hypotheses, p is 0.039, above 0.025.
   - **What this does and does not show:** "PRESSURE adds information beyond proximity" is not established. Residual
     proximity inside the tercile may explain part of the difference. Nothing here compares PRESSURE with REJECTION
     as a risk claim.
4. **Does FAILED_BREAKOUT lower the later risk in the original breakout direction?** No.
   - θ is +0.018 EM60, about zero and against the hypothesized sign.
   - **Day pattern:** 61 % of event days lie in the hypothesized direction, but a few large adverse days offset them.
   - By the fixed metric, a failed breakout does not make the failed direction safer than comparable moments.
5. **Does behaviour carry practical information beyond static location?** Not established for any of the four
   events.
   - The redundancy screen did not trigger (max |ρ| 0.22 / 0.08 / 0.13 / 0.15). That only means each event is not a
     restatement of VWAP or momentum. It does not mean it carries information (D9).
   - The one difference with an effect at the minimum size (H2) is not significant after correction. It also has a
     residual distance imbalance.
6. **Are development and reference consistent?**
   - **By sign:** H1 is negative in both (−0.046 / −0.119) and H2 is positive in both (0.159 / 0.137).
   - **H4:** 0.024 / 0.000.
   - **Uncertainty:** every reference interval includes 0. Reference has 17–19 event days, so its estimates are wide.
7. **Are OR High and OR Low consistent?**
   - **H1:** low side −0.134 (38 days), high side −0.005 (34 days). The direction comes almost entirely from the low
     side.
   - **H2:** high +0.085 (26), low +0.128 (30). Both are positive and each is below 0.15.
   - **H4:** high −0.010 (40), low +0.020 (31).
   - **Side conflict:** the rule did not trigger for any of them, since no side is opposite by the minimum effect.
8. **Do the effects reach the minimum practical effect?**
   - **H2:** only by its point estimate (0.151 against 0.15). Without the 5 most favourable days it is 0.092.
   - **H1:** no (0.070 against 0.10).
   - **H4:** no.
9. **Do a few days dominate?** Partly. This is a descriptive check, not pre-registered and without a test; each θ
   equals the scored θ.
   - **H2 combined:** no single day dominates (leave-one-day-out 0.136 … 0.169). The size above the minimum does
     depend on the most favourable days: without the top 3 it is 0.113, and without the top 5 it is 0.092.
   - **H2 reference:** 0.137 falls to −0.023 without its 5 most favourable days.
   - **H1 reference:** one day (2026-10-01, −1.108) moves θ from −0.119 to −0.064. Without the top 3 it is −0.022.
   - **H4:** the near-zero mean comes from a few large adverse days against a majority of mildly favourable days.
10. **Findings that may suit future Entry Timing research** (interpretation only; no rule proposed):
    - **PRESSURE on the threatened boundary** is the only behaviour with an effect near the practical size. A future
      registered hypothesis could ask whether entering on the side that faces a fresh PRESSURE should be avoided or
      delayed.
    - **It barely concerns v3 as it is.** At 10:00 no event is usable yet (59 of 111 entries). An own-side PRESSURE
      was usable at only 4 of the 52 later entries.
    - **Any such study would need** v3's real execution path, with the bar labelled T included, and its own
      hypothesis and correction.
    - **REJECTION** is too weak and too concentrated to motivate entry timing on its own.
11. **Findings that may suit future Position Risk Management** (interpretation only; registered as M016 questions in
    D9):
    - **Stop-time states (Q6):** 24 of 34 stops are BROKEN-TOWARD.
    - **Timing:** 11 of those 24 entered their current state at the stop step itself (9 BREAK_PENDING and 2 HELD at
      age 0). The other 13 were already in it before the stop. BROKEN-TOWARD is therefore not a reliable
      early-stop signal by itself.
    - **M against L** is descriptive only: BROKEN-TOWARD M 17 / L 7, other M 5 / L 5, Fisher p 0.27.
    - **Event Age (descriptive, not location-matched):** mean U60 after HELD falls with the state's age: 0.404 at
      0–25 minutes, 0.328 at 30–85, 0.263 at 90 or more.
    - **What M016 must answer before any exit rule:** when BROKEN-TOWARD first appears, the P&L at that moment, and its
      frequency in winning trades.

## 5. Descriptive questions (no reading)

**Q1, boundary behaviour.**
- **TEST cycles:** they resolved by BREAK 143 times, by REJECTION 126 times, and 7 stayed unresolved.
  - After a single test: BREAK 99, REJECTION 86.
  - After two tests: BREAK 33, REJECTION 25.
  - After three or more: BREAK 11, REJECTION 15.
- **After a BREAK:** HOLD 358, FAILED_BREAKOUT 141, unresolved 5. About 71 % held.
- **Median state durations:**

  | State | Median (minutes) |
  |---|---|
  | REJECTED | 60 |
  | UNTESTED | 40 |
  | HELD | 35 |
  | the other states | 5 |

**Q2, side-specific risk.**
- **B60 day means** by event type:

  | Event | B60 |
  |---|---|
  | HOLD | 0.95 |
  | BREAK | 0.90 |
  | RETEST_HELD | 0.80 |
  | PRESSURE | 0.74 |
  | TEST | 0.71 |
  | FAILED_BREAKOUT | 0.70 |
  | BREAKOUT_REVERSAL | 0.65 |
  | REJECTION | 0.39 |

- These are not matched comparisons. Full U / D / R / B at 15, 30 and 60 minutes and to 15:40 are in the raw
  record.

**Shrinking pullbacks: INSUFFICIENT OBSERVABLE EVIDENCE** (D9).
- 0 SHRINKING, 1 NOT_SHRINKING, 36 UNKNOWN and 87 NOT_APPLICABLE.
- The confirmed pullbacks (15) have median depths of 0.15–0.38 EM60, depending on the test count.
- Nothing is read from them.

**TWO_SIDED:** 47 of 146 days, never marked before it was known.

**Q5, strike protection.** k = 0.6975 (standardized) and k_pts = 51.94, fixed in Phase 2.
- **(a) v3 entries:**
  - stop rate: protected entries 29 / 99, unprotected 5 / 12;
  - the cells by tercile, side and time hold 1–19 entries;
  - descriptive, confounded and too small to read.
- **(b) Market level:**
  - nearly every observation is "protected": 408 against 8 (standardized);
  - so protected against unprotected cannot be compared;
  - the standardized strike was reached within 60 minutes in 6 of 408 cases, and by 15:40 in 30 of 408.
- **Q5(a) and Q5(b) have different starting points.**
  - Q5(a) follows the engine's trade path, from the bar labelled T.
  - Q5(b) follows §8's window, from T + 5.
  - They cannot be compared as equivalent.

**VIX / ADD** (§9.3). Matched differences by the confirmation class are in the raw record.
- The classes hold 1–44 events.
- No relationship is read, and none is registered here.

## 6. Limitations (to keep with the result)

**Outcome window** (D9).
- The window is T + 5 … T + 60, fixed before any result and the same for events and controls.
- These results do not represent the full 60-minute risk after an entry: the first 5 minutes (the bar labelled T)
  are excluded.
- Q5(a) and Q5(b) start their price paths at different points and are not equivalent.
- A future entry or exit experiment must use the full price path that matches the trade's execution time.

**Scope**
- **Market behaviour, not P&L:**
  - U60 and B60 are SPX moves relative to the OR boundary, not spread outcomes;
  - a close beyond OR High is usually well short of the short strike (k ≈ 0.70 EM of the remaining session);
  - more breakouts therefore do not mean more losses, and trend continuation is not a good or a bad trade by itself
    (D8).
- **Opened data, exploratory:**
  - the period 2026-04-01 … 2026-11-24 has been studied before;
  - the reference period is not out of sample in the A021 / A022 sense.
- **Residual distance inside the terciles** (H2, H4).
- **Small samples:**
  - the reference period has 17–19 event days;
  - several strata have 9–13 days;
  - H3 could not be evaluated.

**Method**
- The two replays and the tests have the same author.
- The implementation was not written test-first.

## 7. What this does not change

- v3 stays the official baseline. The VWAP rule stays. A021 / A022 are unchanged.
- No definition, parameter, window or comparison was changed after a result. No hypothesis was rescored.
- **Not started:**
  - the Track B join (Phase 4);
  - Phase 5;
  - M016, M017, M018 and M019.

## 8. Decision (user, 2026-12-04)

**M015: CLOSED — NO SIGNAL.** Each hypothesis keeps its own reading:
- H1 NO SIGNAL;
- H2 NO SIGNAL;
- H3 INSUFFICIENT EVIDENCE;
- H4 NO SIGNAL;
- shrinking pullbacks INSUFFICIENT OBSERVABLE EVIDENCE.

**H1 (REJECTION).**
- Direction consistent, but below the minimum effect.
- OR High and OR Low are unbalanced, the reference result rests on one day, and the strata are not stable.
- No Boundary Rejection Rule follows.
- OR Low is not selected on its own, and the rejection definition is unchanged.

**H2 (PRESSURE): the most promising future hypothesis, recorded as "Boundary Pressure Beyond Proximity".**
- **In favour:** both periods are in direction, the combined point estimate reaches the minimum, and the correlation
  with VWAP and momentum is low.
- **Against:**
  - it does not meet the formal standard (§3a);
  - the minimum effect depends on a few favourable days;
  - it is NOT ROBUST;
  - residual distance remains after matching: PRESSURE 0.105 EM60 against controls 0.182 EM60.
- So it is not shown that repeated testing carries information independent of distance to the boundary.
- **No new study is opened.** On these 146 days nothing may be done to look for a significant result:
  - no change to the distance strata or the matching;
  - no change to PRESSURE;
  - no search for test-count thresholds;
  - no change to the horizon;
  - no recomputation.
- A future study needs an independent design and new research data that is not reserved for sealed validation.

**H3 (HOLD).** INSUFFICIENT EVIDENCE. This does not show that HOLD is ineffective.

**H4 (FAILED_BREAKOUT).** NO SIGNAL. No rule is built on the share of favourable days: a few large adverse moves can
outweigh many small favourable ones, which matters especially for a credit spread.

**Q6 → M016.**
- BROKEN-TOWARD is candidate diagnostic information, not an approved exit condition.
- M016 must study all 111 v3 trades, not only the 34 stops.

**Phase 4: NOT EXECUTED / DEFERRED. Phase 5: NO CANDIDATE.**
- Q3 (through the Track B join) was **not evaluated**.
- Other research results are not combined in search of support.

**Unchanged.**
- No E022 or other experiment based on M015.
- v3 unchanged, VWAP rule unchanged.
- Other Opening Range directions may stay open, but this result does not show that they work.
- M015's code and records are kept as a descriptive market-analysis tool.
