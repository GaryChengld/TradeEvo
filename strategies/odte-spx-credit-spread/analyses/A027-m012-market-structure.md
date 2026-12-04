# A027 — M012 market structure: one scoring of Q-A0, Q-A1, Q-B and Q-VA

The raw scoring output is [research/M012/score-9e07cf3.md](../research/M012/score-9e07cf3.md) and its `.json`. It
was produced once by `scripts/m012-structure.py score` from a clean clone of `9e07cf3`, is unedited, and is the
record. The design is [research/M012-market-structure-trend-risk.md](../research/M012-market-structure-trend-risk.md)
(revision 2, with the Phase 2 notes in §12, erratum E1 and the Q0 record in §13).

**Human decision: APPROVED — NO SIGNAL; M012 CLOSED** (user, 2026-12-04).
- The conclusion NO SIGNAL is approved.
- The post-run independent recomputation (§8) is accepted as a check. The original scoring and the five answers stand
  unchanged. Both raw scoring files match the SHA-256 values recorded in §1.
- M012 is CLOSED — NO SIGNAL. The structure code is kept for descriptive analysis.
- v3 stays the official baseline. The closure starts no candidate, parameter search or rerun.
- No strategy, candidate, rule, weight, entry time, strike or exit changes.

**Revision 1 (2026-12-04), after the user's review.** Three wording corrections; the results and answers are
unchanged:
1. §8 now states which means are compared and how the two averages weight days.
2. The momentum comparison is worded uniformly (§2, §4, §9 and the index): by the pre-specified comparison, structure
   could not be distinguished from 30-minute momentum. The negative point estimates are reported, but they do not show
   that structure is weaker. The meanings of a negative C and a negative A are now kept apart.
3. The Q0 summary's old statement about 10:00 and 10:30 is corrected (erratum in that file). The formal Q0 and scoring
   outputs are unchanged.

## 1. Metadata

- **Analysis ID:** A027.
- **Strategy:** `odte-spx-credit-spread`, v3 (official baseline). No strategy version is evaluated. M012 is a market
  structure diagnosis; Q-A1 and Q-B describe v3's existing trades.
- **Runs:**
  - the four A024 v3 runs:
    - `20261204-011356-60461730` (cell 1-1, base);
    - `-011406-c748fa3a` (0.6-0.6);
    - `-011415-c2146c24` (0.6-1.0);
    - `-011423-543ac7b8` (1.0-0.6);
  - D015 `20261202-184054-98cce0f1`.
  - No backtest was run.
- **Dataset:** `rawdata`, 2026-04-01 … 2026-11-24, 148 files (opened data, exploration only). Nothing after
  2026-11-24 was read.
  - The scoring's `readDates` ends at 2026-11-24.
  - Every raw file's SHA-256 equals the one Q0 bound. The overall hash is
    `90076494fa782c314d26a226cb68443f344929e21af3e08f13fa78422fefdbb2`.
- **Code and provenance:**
  - Separate clone (`core.autocrlf=false`) at `9e07cf317b9cd3a52523e8456588aa2390094d32`, with a clean tree. The
    report records `ok: true`.
  - `scripts/` is identical to Q0's commit `9c0951b`; both `git diff` and the script's own check confirm it.
  - The clone's 80 tests passed before the run.
- **Inputs checked before the run** (full SHA-256 equal to the recorded values; the scoring re-binds them in its
  report):

  | Input | SHA-256 |
  |---|---|
  | A024 cell 1-1 | `55c1a97a4464a612076a897fdfd58d132f2cf7ca4fadd2115aaa4da7515a3b60` |
  | A024 cell 0.6-0.6 | `e8da665d9fd8610f838971e25f3a4f974123783d10d4eb1b6d97ce3f0ce4b131` |
  | A024 cell 0.6-1.0 | `6c394e385560a21c078b3e2f6f3c300d2709c0b0e9e36c5b5a430e1c7600965a` |
  | A024 cell 1.0-0.6 | `a06591edb34b7e68c2cfe8e9a461ade189de9603c944df33639ec5f1a5970916` |
  | D015 | `b46a2e17aa32b272ee6440ff00d0bf0fd972bd591c509a5c8c2b7cd73d9f3237` |
  | Q0 report `q0-9c0951b.json` | `84014b779b28919c00968e85c17f76625bed0f7eb2e487d0883c7c19800b20e8` |
  | Q0 extraction `q0-input-9c0951b.json` | `67dfae107b7e91912036e8823ee33ea7f8acad987eaa1d14f531c4dbf8f8e7bd` |
  | A025 result `phase1-result-ad481a6.json` | `1264e8fee24fe09db514582803c485a467222bfeb857dde5af700376552e86b1` |
  | A026 result `result-8d8d083.json` | `35238f3be77c070f414870e1c93c459957d13bbac621dbccec4d97bc8febcdad` |

- **Output:** `score-9e07cf3.json` sha256 `58fbf883fe4e6e6e572fc0d5b08da6701f3373a1e34f5769a319456e232ced34`;
  `score-9e07cf3.md` sha256 `4e3c21cdab0eb54823068ece39b07a2d36f110090c0071d07afbcb9505a37213`.
- **Analysis date:** 2026-12-04. **Analyst:** Claude Opus 5.5 (draft); the decision is the user's.
- **Previous analyses:** A024 (v3 runs), A025 (M011 diagnosis; M/L classes), A026 (E020, rejected).

## 2. Executive summary

**The five SIGNAL tests** (fixed before the data; thresholds unchanged):

| Test | Answer | Development | Reference | Combined (95 % interval) |
|---|---|---|---|---|
| Q-A0-C (continuation) | WEAK | −0.024 (88 days) | −0.032 (51) | −0.027 (−0.071 … 0.019) |
| Q-A0-A (adverse asymmetry) | WEAK | −0.027 | −0.079 | −0.046 (−0.106 … 0.014) |
| Q-VA-C (VIX/ADD confirmation) | WEAK | −0.014 (48 days) | −0.102 (25) | −0.044 (−0.117 … 0.025) |
| Q-VA-A | WEAK | −0.023 | −0.128 | −0.059 (−0.166 … 0.039) |
| Q-A1 (breach, AGAINST vs WITH) | INSUFFICIENT EVIDENCE | 2 vs 2 entries | 0 vs 0 | — |

No test is a SIGNAL. WEAK means the two periods share a sign but the combined interval includes 0.

**The three conclusions the design keeps apart (§5.2):**
1. **Is structure related to future price movement?** Not shown.
   - Both Q-A0 tests are WEAK.
   - Both share a negative sign in the two periods, and both are small: about 3–5 % of a 60-minute expected move.
     - A negative **C** means that the 60-minute end point moved slightly against the structure's direction.
     - A negative **A** means that the largest excursion against the structure's direction was slightly larger than
       the largest excursion with it.
   - Neither reaches SIGNAL. The negative signs are not established, and they depend on how steps are weighted (§8).
2. **Is structure better than 30-minute momentum?** Not shown: by the pre-specified comparison, structure could not be distinguished from 30-minute momentum.
   - The paired differences C − C_mom and A − A_mom have combined intervals that include 0.
   - Their point estimates are slightly negative in both periods. They are reported, but they are not enough to judge
     structure weaker than momentum.
3. **Does structure have economic value for trading?** Not tested, as designed. Nothing here supports a candidate.

**Q-A1 and Q-B:**
- **Q-A1** is INSUFFICIENT EVIDENCE, as Q0 established. 100 of v3's 111 entries come before structure exists.
- **Q-B** keeps all 34 base stops: 19 UNKNOWN at the stop, 15 describable. No category separates L from M (all Fisher
  p ≥ 0.28). There is no SIGNAL and no exit rule, by design.

**Recommendation:** NO SIGNAL (approved by the user, 2026-12-04). Record M012 as complete with no structure-based candidate. Keep the code and
the records as a descriptive tool only (§11).

## 3. Data quality and reliability

- **Days:**
  - 148 valid raw days. 2 days are excluded by D015 as engine data errors, which leaves the design's 146 (95
    development, 51 reference).
  - Q-A0 eligible days are 88 and 51: development loses the days or steps without `emDay`.
- **Exclusions (Q-A0 steps):** 35 without `emDay` and 2 with a missing outcome bar, all in development. None in
  reference. Nothing was imputed.
- **Momentum:** every eligible step had a non-zero `spxChange30mEm` (0 excluded).
- **Q-VA:** 5 trend steps had confirmation UNKNOWN and were excluded (4 in the fixed-window benchmark).
- **Q-A1:** the engine's `distanceAt60mEm` and the script's value agree on every entry (0 parity failures).
- **Structure coverage:** from Q0 (§13 of the design):
  - 10:00 is UNKNOWN on every day;
  - the first known state has a median of 11:20;
  - 77 days lack the 09:30 bar.
- **Implementations:** the second replay matched on every observation step (0 mismatches). An independent audit of
  the Q-A0 means also matched (§8).

**Reliability**
- **Data:** HIGH. Every input is hash-bound, and the counts and exclusions are small and explained.
- **Statistical confidence:** LOW to MEDIUM.
  - The day samples meet the minimums (88/51 for Q-A0; 48/25 for Q-VA).
  - The effects are small against their intervals.
  - Five tests and many descriptive tables were run on opened data (§6.3).
- **Q-A1:** not assessable.

## 4. Q-A0 — structure persistence (market level)

**Pooled UP/DOWN steps.** See §2. Both periods are negative, and both intervals include 0.
- C < 0: the 60-minute end point moved slightly against the structure's direction.
- A < 0: the largest excursion against the structure's direction was slightly larger than the largest excursion
  with it.
- Neither reaches SIGNAL.

**By direction** (interpretation reading, not a SIGNAL; day means):

| | UP: development / reference / combined (interval) | DOWN: development / reference / combined (interval) |
|---|---|---|
| C | −0.094 / −0.090 / −0.093 (−0.167 … −0.014) | −0.044 / −0.055 / −0.048 (−0.110 … 0.014) |
| A | −0.109 / −0.146 / −0.122 (−0.213 … −0.027) | −0.048 / −0.076 / −0.059 (−0.127 … 0.009) |

- **Reading:** "NOT ONE-SIDED". UP and DOWN have the same sign in both periods.
- **The UP intervals:** the combined UP intervals lie below 0, but the per-period intervals do not, and this is not
  one of the five tests.
  - Under §6.3, a pattern like this among the descriptive tables is expected by chance and is not promoted.
  - It does not give a SIGNAL for "UP structure reverts".

**Against 30-minute momentum:**
- C − C_mom: −0.011 / −0.019 (combined interval −0.053 … 0.024).
- A − A_mom: −0.002 / −0.040 (combined interval −0.053 … 0.021).
- Reading: by the pre-specified comparison, structure could not be distinguished from 30-minute momentum.
  - Both combined intervals include 0.
  - The point estimates are below 0. They are reported, but they are not enough to judge structure weaker than
    momentum.

**BROKEN steps** (break direction, reported separately as designed):
- C −0.032 / −0.027 (combined −0.030, interval −0.084 … 0.023).
- A −0.049 / −0.007.
- No reading follows.

**Per step** (11:00–12:00 may be discussed; no step is selected):
- 10:00 has no UP/DOWN observation.
- At 10:30 only 3 UP/DOWN days exist, so its values are noise.
- Combined C at 11:00, 11:30 and 12:00 is −0.147, −0.017 and +0.039, with no consistent pattern across the
  periods: at 11:30, development is +0.071 and reference −0.187.
- The later steps move between about −0.04 and +0.05.

**Two-sided excursion by state** (descriptive; mean max(X_up, X_down) in EM60):
- UP 0.45, DOWN 0.52, RANGE-COMPRESSION 0.53, RANGE-EXPANSION 0.52, BROKEN 0.48, UNKNOWN 0.72.
- UNKNOWN steps sit mostly at 10:00–11:00, so their larger excursion is mostly the early session, not a property of
  "no structure".

## 5. Q-VA — VIX/ADD confirmation, after Q-A0

- **Result:** both tests are WEAK. CONFIRMED minus NOT CONFIRMED is negative in both periods: confirmed trend steps
  continued slightly less.
  - In development it is close to 0 (−0.014 for C, −0.023 for A).
  - In reference it is larger (−0.102, −0.128), and the reference-only intervals lie below 0.
  - The SIGNAL rule uses the combined interval, which includes 0.
- **Fixed-window benchmark** (M002's `vixChange30mPct` / `addChange15m`): C WEAK (−0.011 / −0.029), A NONE (the signs
  differ).
- **Levels:** VIX is about 17.2 in both confirmation groups. Confirmed steps were 133 of 494 (anchored) and 178 of
  494 (fixed window).
- **Scope:** per §5.5, even a SIGNAL would only show a conditional association. There is none, and nothing about
  independent information follows.

## 6. Q-A1 — v3's entries

- **Answer:** INSUFFICIENT EVIDENCE at the original thresholds (at least 10 resolved per group per period).
  - WITH has 2 entries (development; 0 breaches) and AGAINST has 2 (development; 1 breach). Reference has none in
    either.
  - The descriptive combined Fisher p is 1.0.
- **Other groups:** BROKEN-AWAY 4, BROKEN-TOWARD 1, RANGE-COMPRESSION 1, RANGE-EXPANSION 1, and UNKNOWN (insufficient
  swings) 100, with a 12.0 % breach rate.
- **Coverage, not a result:** the groups are too small for the covariate table or the four cells' P&L to support any
  reading. These numbers are in the raw output only.
- **Why the sample is so small:** v3 enters mostly at 10:00–10:20, before structure can form (theoretical earliest
  10:15; observed earliest 10:25).
  - This is a coverage fact about v3's entry times. It is not evidence for or against structure.
  - It is not a reason to move entries later; the user's principle is more reliable entries, not later entries.

## 7. Q-B — v3's stops (descriptive only)

**Base cell** (34 stops; A025's classes reproduced: M 22, L 12):

| Category at the stop | L / M with | L / M without | Fisher p |
|---|---|---|---|
| UNKNOWN | 5 / 14 | 7 / 8 | 0.29 |
| AGAINST | 2 / 2 | 10 / 20 | 0.60 |
| BROKEN-TOWARD | 2 / 2 | 10 / 20 | 0.60 |
| RANGE | 2 / 1 | 10 / 21 | 0.28 |
| WITH while price moved toward the strike | 1 / 1 | 11 / 21 | 1.00 |
| counter-swing since entry (may indicate a pause) | 2 / 5 | 10 / 17 | 1.00 |
| RECOVERY or REVERSAL during the hold | 1 / 2 | 11 / 20 | 1.00 |

- 19 stops are UNKNOWN, so only 15 can be described by a known structure.
- No category separates L from M.

**The other three cells' distinct stop events** (100; L 27, M 73), reported once each as designed:
- "RECOVERY or REVERSAL during the hold": 6 / 3 against 21 / 70 (p 0.011).
- "UNKNOWN at stop": 14 / 57 against 13 / 16 (p 0.014).
- "AGAINST at stop": 5 / 4 against 22 / 69 (p 0.057).

These are not evidence for an exit rule:
- **Not independent.** The events share entries, days and price paths with each other and with the base cell; they
  differ mainly in the exit multiples.
- **Many comparisons.** Seven flags were compared in two samples.
- **Time of day.** "UNKNOWN at stop" means structure had not yet formed, which is largely an early-session flag.
- **The design rules.** No SIGNAL, no exit rule, and the largest-loss dates are not used to design conditions.
- **The base cell does not show them.**

M and L remain after-the-fact labels (A025, A026).

## 8. Verification of the reported numbers

- **Second replay:** matched on every observation step.
- **Input checks:**
  - every raw file and every bound input matched its hash before the run;
  - the scoring checked the commit and `scripts/` against Q0;
  - the base classes matched A025.
- **Q-A0 audit** (after the run; same clean clone and inputs; writes nothing; not a second scoring):
  - C and A were recomputed from the bars with separate code, and the day means were aggregated independently.
  - All 18 reported means and day counts (pooled, UP and DOWN; C and A; three periods) were reproduced exactly.
  - **Why the audit was run:** development's Q-A0-C day mean (−0.024) lies outside both of development's direction
    means (UP −0.094, DOWN −0.044). The two periods combined give −0.027.
  - **The explanation is weighting.** The two averages weight days differently:
    - **Pooled:** each day's UP and DOWN observations are first averaged together, and every eligible day then gets
      equal weight.
    - **By direction:** each direction's mean is taken over the days on which that direction occurs.
    - Because the weights differ, the pooled value can lie outside both direction means. 63 of the 139 eligible days
      have both directions.
  - **Equal-weight observations (post-run description):** with every one of the 494 eligible observations weighted
    equally, the mean C is +0.002. This is a post-run description, not a test. It shows that the negative sign of the
    day-weighted mean is not robust to the weighting, which is one more reason no direction is claimed.

## 9. Diagnosis

- **Q-A0:** on these 146 days, a k = 2 swing structure on 5-minute bars gave no reliable information about the next
  60 minutes.
  - It showed no persistence and no established reversion (C) or adverse asymmetry (A). Neither reaches SIGNAL.
  - Momentum: by the pre-specified comparison, structure could not be distinguished from 30-minute momentum. The negative point estimates do not show that structure is weaker.
- **Q-VA:** dynamic VIX/ADD confirmation added no reliable conditional association.
- **For v3:**
  - Structure cannot be assessed at its entries, because it does not exist yet.
  - At its stops, it does not separate M from L.
- These are results of one pre-specified scoring on opened data. They do not show that market structure is useless
  in general, for other bar sizes, k values, horizons or instruments. No such variant was computed, and none should
  be searched on these days.

## 10. Known limits

- **Data:**
  - opened data only, with 51 reference days;
  - five tests plus many descriptive tables;
  - basic bootstrap intervals (M007 scheme), descriptive.
- **Fixed design choices:** k = 2, 5-minute bars, 60-minute horizon and the ten fixed steps. No alternatives were
  tried, by design.
- **Missing 09:30 bar:** 77 days lack it, which delays the earliest possible structure by 5 minutes. The descriptive
  note found a 0.7-minute mean difference in first-known time, not attributed to the bar.
- **Samples of v3's trades:** Q-A1 and Q-B are bound to v3's trades. A future strategy could enter at other times,
  which is why Q-A0 is market-level.

## 11. Next step

**Decided by the user (2026-12-04):** option 1. M012 is CLOSED — NO SIGNAL. The closure starts no candidate,
parameter search or rerun.

1. **Recommended (chosen):** close M012 with NO SIGNAL. Keep the structure code, Q0 and this scoring as the research record
   and as a descriptive tool. Build no structure-based candidate or rule, and make no change to v3.
2. Revisit market structure only through a new, separately approved design. Any variant (k, bar size, horizon)
   would need prospective data, not the opened 146 days.
3. M013 (Gamma Wall validity) stays BACKLOG / DEFERRED, as recorded.

v3's rules, scores, filters, weights, entry time, strikes and exits are unchanged. No v21 exists. Any strategy change
needs separate approval.
