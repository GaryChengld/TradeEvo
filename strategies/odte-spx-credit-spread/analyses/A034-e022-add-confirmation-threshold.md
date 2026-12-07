# A034 — E022: ADD Confirmation Threshold & Neutral Zone, one scoring

**Human decision: APPROVED (user, 2026-12-07).** E022 is **CLOSED — MIXED**, with **INSUFFICIENT REACH**.
- The formal primary candidate is **arm C, version 23, ADD threshold ±150**. Failed criteria: **R3** and **R8a**.
- Versions 23, 24 and 25 are **EXPERIMENTAL / NOT ADOPTED**. v3 stays the official baseline; the ADD rules, the score
  threshold and the ADD weight are unchanged.
- E008 stays CLOSED; A021 / A022 and Track B are unchanged.
- Not rerun: coverage, parity, any backtest, the scoring. No formal output was modified or overwritten; nothing from
  the two stopped attempts (r1, r2) entered the scoring.

This report separates four kinds of statement. **Formal primary candidate result** (§4): arm C against the frozen
criteria. **Sensitivity analysis** (§5): arms D, E and B, never a replacement for arm C. **Observational
diagnostics** (§6): small groups and twelve individual days, described, not generalized. **Future research
hypotheses** (§9): not results.

## 1. Metadata

- **Analysis ID:** A034. **Experiment:** E022 ([design](../experiments/E022-add-confirmation-threshold.md), revision
  2 with §22.1–§22.12, SHA-256 `60cb15f335cf0fa94aa1e1142c3adfeddb032f6554897d43061a7c66730a4fbd`).
- **Category:** RULE_INFORMATION, exploratory, opened data (2026-04-01..2026-11-24; 146 valid days: development 95,
  reference 51; 148 raw files). No sealed data was read.
- **Formal source:** implementation commit `7ff4af7f371e056ecfc5056a0e07ffb4d90737f9` (third local commit; first
  `e31eb92fd1055bac31899b6deb2f9bff6226da91`, second `3ffa7ccbc4de50eb62fbc079ae4835210a556f73`), run from a clean
  clone with `core.autocrlf=false`; JAR SHA-256
  `935c08a4d70323b66a67b5f87e69e48296f7fb6e0f33a427b8d763ac4291940d`; execution directory `E022/phase2-r3/`.
- **Arms:** A v3; B v22 (ADD removed; E008's four runs, reused); C v23 (±150, primary); D v24 (±300) and E v25 (±500),
  sensitivity only. `call-add-weak` scores only when ADD < −T and `put-add-strong` only when ADD > T (strict), the
  weights stay 1, the score threshold stays 5, the valid-ADD gate and every other rule are v3's. Four pricing cells
  a1.0-b1.0 (base), a0.6-b0.6, a0.6-b1.0, a1.0-b0.6 re-price the same decisions and are not independent samples.

## 2. The record

Formal outputs are in `C:/Workspaces/sharedData/ODTE-SPX/backtest-results/E022/`. Small records are kept byte for byte
in [research/E022/](../research/E022/) (§10).

| Step | File (under `E022/`) | SHA-256 |
|---|---|---|
| Bindings (Phase 2A) | `phase2-r3/bindings.json` | `9e4bb7e2a7838bede19f66ac78bbcb69696a6512a6fa8510c6cd3a062e3c48b3` |
| Outcome-free coverage | `phase2-r3/coverage.json` | `9f90440c472e135323da9ee5c360ad2a5c419ef46193eec2c4a943cdfe1796fd` |
| r2 / r3 coverage reproduction (19 sections, 0 differences) | `phase2-r3/coverage-reproduction.json` | `21dafca3db4e3ebbdcbdb6e9d16d870594f1eb5dd6f8a964a3f8a8183dc8ecce` |
| Parity (G0, P1–P7, candidateRuns 12/12) | `phase2-r3/parity.json` | `b238666bfb5c5a74cfd7330fe8beee09ccbbf6ffd55acece33b160c670977370` |
| Artifact-contract audit (24 runs) | `phase2-r3/artifact-audit.json` | `cc7c570683947dc4435cb97f0028d6542fa460b3b06f10aeab8f29853c279930` |
| r3 storage manifest (every r3 file) | `phase2-r3-storage.json` | `6fb9d14a77bce59358bc5b0a54e2545ffd8100f208864114e0bb62efd3b05f59` |
| Formal score | `phase3/score.json` | `44fc33f78cc22b35d7b4d35c9ac2ba84b8bd49a8778db93dbdc1d0f6981b242f` |
| Score summary | `phase3/score-summary.json` | `2784233ddb510362944dbcd970491a13175a0ff6c6bc83e6a29c73af116b21cd` |
| Descriptive analysis (pre-registered) | `phase3/descriptive.json` | `9bf46e89271dfb56f0cc2426433e6e3ae493e4181ec71d50728cb25a56cf367d` |
| Runtime record | `phase3/runtime.json` | `6324d9d85f8f0c2355ecb0303263879665deeeef3d3ee4024a0a146fde15dd50` |
| Phase 3 storage manifest | `phase3-storage.json` | `e3472461d46c3f46f4ca31d2aa3ea85b9ecfe980fd9f56b48ec2433389625f0d` |
| r1 failure record (bindings STOP) | `phase2-failure-record.json` | `98dfa308050e805a8a832dabfbb49913712269986b73aff2389d7fc402d46644` |
| r2 STOP record (parity STOP) | `phase2-r2-stop-record.json` | `29bc622dcf92486c1ee58871b1b4952024a4393618f3e6b6aadad17c165c965d` |
| r2 artifact audit (24 runs, pre-fix) | `phase2-r2-artifact-audit.json` | `3779fa0176fc92366b3c2ef4569cbedd2928fab271c25feaeb723d2d77308b11` |
| Numerical consistency check (closing, new) | `closing/consistency-check.json` (and [research/E022/closing/](../research/E022/closing/)) | `ad6c42a2889d6bf808b5f56840d498173be3347e8f3602ef9aed3b622b34e90c` |

Inputs bound by full SHA-256 in `bindings.json`: the four pinned v3 runs, E008's four v22 runs, E008's coverage
(`3dfa234d…`), manifest (`585206a6…`) and provenance (`d4c66899…`), the raw-data overall hash (`90076494…`), the
valid-day list (`02bd591a…`), the frozen design, the thirteen loaded scripts, the four reference and twelve candidate
configs. The r3 run records (4 v3 regression runs, 12 candidate runs) are listed with their SHA-256 in
`phase2-r3-storage.json`.

## 3. Process and integrity

- **Two formal STOPs and one script defect, all disclosed.** The implementation tests, 90 mutants and a 1468-test
  regression passed at every commit, and still two interfaces to historical artifacts were wrong:
  - **r1 (bindings STOP, second commit `3ffa7cc` fixes it):** the code looked E008's storage manifest up under a
    `phase2/` prefix its paths do not have; the test fixture shared the assumption. No bindings or coverage existed.
  - **r2 (parity STOP, third commit `7ff4af7` fixes it):** the engine writes a 7-character commit in
    `manifest.engineCommit`; `verify_run` demanded the full 40-character commit (candidateRuns failed 12/12); the
    end-to-end test took its expected commit from the run under test. r2 coverage DONE, candidate execution COMPLETED,
    parity STOP; it is **not** described as a pass.
  - **Clone script:** `java -jar … --version` starts the service and never exits (about three hours until it was
    stopped; no other process touched). Replaced by reading the JAR manifest. This is an execution-script defect, not a
    formal STOP.
- **r3 (formal source): Overall Phase 2 PASS.** Coverage and the r2 coverage agree in every research field (only the
  provenance fields differ). G0, P1–P7 PASS, candidateRuns 12/12 PASS, artifact audit PASS (24 runs), P8 (daily
  identity X − A = (F − A) + (X − F)) PASS in all 12 arm × cell combinations.
- **Tests at the final commit:** 98 unit tests, 5 synthetic end-to-end tests (including the real-engine tie-break
  tests), mutation 90/90 killed (baseline checked first; 1 skipped test in the mutation copies has an always-executed
  replacement), `scripts/` 1468 tests OK with 0 skipped. The hex-format check alone is an equivalent mutant of the
  exact-prefix check and is not counted.
- **The formal scoring ran exactly once** (23 s). No backtest, coverage or parity was rerun in Phase 3. r1 and r2
  economic results were not read and not used.
- **Limitations disclosed:** the wiring in `main` of the commit and HEAD checks is covered by the real r3 run, not by
  a unit test; the descriptive script `scripts/e022-phase3-descriptive.py` was written after the scoring (it decides
  nothing and its SHA-256 is bound in `runtime.json`).

## 4. Formal primary candidate result: arm C (v23, ±150)

**Classification: MIXED. INSUFFICIENT REACH** (arm C changed 12 days: development 10, reference 2; the frozen
standard needs 3 in each period). The reach was fixed before any economics and does not change with the result.

| Criterion | Result | Values (base cell unless stated) |
|---|---|---|
| R1 integrity | PASS | all gates, P8 |
| R2 combined improvement | PASS | +85.15 USD |
| R3 both periods improve | **FAIL** | development +91.97, **reference −6.82** |
| R4 pricing, ≥ 3 of 4 including base | PASS | 3 of 4 positive (below) |
| R5 maximum drawdown | PASS | combined 1058.46 → 998.42; development 1058.46 → 998.42; reference 199.13 → 199.13 |
| R6 trades 89–133 | PASS | 111 |
| R7a gross stop overshoot ≤ 105 % | PASS | 843.04 → 845.31 |
| R7b worst 10 trades not worse by > 5 % | PASS | −1217.69 → −1215.57 |
| R8a leave-one-out | **FAIL** | largest day 2026-05-04 +134.17; without it −49.02 |

Base cell, combined: net 286.18 → 371.32 USD (paired difference **+85.15**, unrounded 85.1459…); trades 111 → 111;
5-minute stops 4 → 4; 10-minute stops 6 → 6; stops 34 → 33. Bootstrap (5-day circular block, basic 95 %, 20,000
resamples, seed 20261203; descriptive): **+0.58 USD per valid day, 95 % interval [−2.32, 3.26]**.

The four pricing scenarios, arm C against v3 (combined; a1.0-b1.0 is the base):

| Cell | v3 net | C net | Paired difference | Development | Reference | v3 drawdown | C drawdown |
|---|---|---|---|---|---|---|---|
| a1.0-b1.0 | 286.18 | 371.32 | **+85.15** | +91.97 | −6.82 | 1058.46 | 998.42 |
| a0.6-b0.6 | −437.13 | −372.61 | +64.52 | +68.93 | −4.40 | 774.74 | 755.26 |
| a0.6-b1.0 | −3611.86 | −3803.92 | **−192.06** | −130.21 | −61.85 | 3632.35 | 3824.41 |
| a1.0-b0.6 | 2201.83 | 2297.62 | +95.79 | +102.00 | −6.21 | 482.22 | 409.44 |

**Conclusion.** The ±150 improvement has neither cross-period consistency (reference is negative in all four cells)
nor concentration robustness (the top three contribution days, +249.94, are more than the whole +85.15). It does not
reduce quick stops or gross stop overshoot. Version 23 is **not** advanced as a formal candidate.

## 5. Sensitivity analysis (arms D, E, B; no label, none replaces arm C)

Base cell, combined:

| Arm | Trades | Net P&L | Max drawdown | Gross overshoot | Stops | 10-min stops |
|---|---|---|---|---|---|---|
| v3 | 111 | 286.18 | 1058.46 | 843.04 | 34 | 6 |
| ±150 (C) | 111 | 371.32 | 998.42 | 845.31 | 33 | 6 |
| ±300 (D) | 109 | 478.74 | 869.25 | 801.31 | 31 | 6 |
| ±500 (E) | 105 | 635.30 | 672.15 | 708.11 | 29 | 5 |
| ADD removed (B, v22) | 87 | 794.24 | 322.95 | 352.96 | 23 | 1 |

- **D (±300):** descriptive checks R2, R4–R8a met, **R3 not met** (reference −6.82, the same two days as C). Paired
  difference +192.56.
- **E (±500):** descriptive checks R2–R8a all met; paired difference +349.13 (development +251.22, **reference
  +97.91**, 7 changed reference days); all four pricing scenarios improve (+349.13, +235.93, +128.22, +188.13); trade
  retention 105/111 = **94.6 %**. Marked **PROMISING EXPLORATORY FINDING — REQUIRES INDEPENDENT VALIDATION**. This is
  not a formal classification, not an ADVANTAGE judgment, not an approved candidate; E is not promoted to primary, no
  threshold is added and no best historical parameter is chosen. The 146 days were used once for the formal scoring;
  scoring them again is not an independent validation.
- **Trend:** from ±150 to ±500 to B, net, drawdown and overshoot improve step by step while trades fall; the trend is
  consistent with E008's finding that the ADD-binding trades are the weaker ones, and it is monotone in the five
  points only (no mechanism test).
- **Improvement capture against removing ADD** (corrected, §7): (arm net − v3 net) / (B net − v3 net) with unrounded
  Base combined values: **C 16.8 %, D 37.9 %, E 68.7 %**. B's improvement is 508.06, E's 349.13.

## 6. Observational diagnostics (descriptive only)

**ADD strength, the 57 decision-binding v3 trades** (strength S = −ADD for CALL, +ADD for PUT; base cell):

| Group | Trades | Net P&L | Per trade | Win rate | Stops |
|---|---|---|---|---|---|
| 0 < S ≤ 150 | 12 | −196.73 | −16.39 | 50 % | 6 |
| 150 < S ≤ 300 | 3 | +5.25 | +1.75 | 67 % | 1 |
| 300 < S ≤ 500 | 12 | −178.93 | −14.91 | 58 % | 5 |
| 500 < S ≤ 1000 | 17 | −426.25 | −25.07 | 53 % | 8 |
| S > 1000 | 13 | +265.62 | +20.43 | 85 % | 2 |

There is **no proven monotonic relation** between ADD strength and trade quality: the 500–1000 group is the worst, not
the weakest; the S > 1000 group is positive but has only 13 trades; the 150–300 group has 3 trades and is a
description only. **POST-HOC DESCRIPTIVE AGGREGATION** (a merge of the groups above, not a new test; no ±1000
threshold was tested): S ≤ 1000, 44 trades, net −796.66 USD; S > 1000, 13 trades, +265.62 USD. This does not prove a
causal advantage of strong ADD. The groups reverse between periods in part (500–1000: development −460.39, reference
+34.14), which is consistent with E008's cross-period reversal but does not explain it.

**Arm C, the twelve changed days.** All are later entries; none was cancelled, added or earlier. 9 same-side
replacements, 3 opposite-side replacements. Original 12 trades −196.73 USD (mean −16.39, win rate 50 %, 6 stops, none
within 10 minutes); the 12 replacement trades −111.58 (5 stops). Filter effect **+196.73**, reselection effect
**−111.58**, total **+85.15**. Mean delay about 49 minutes.
- **Same-side later (9 days):** v3 +17.64 → candidate −113.60, difference **−131.25**: a later entry in the same
  direction cost money here (an entry-reselection cost, consistent in kind with D012's replacement diagnostics).
- **Opposite side (3 days: 2026-05-04, 2026-06-30, 2026-07-21):** v3 −214.37 → +2.02, difference **+216.39**. The
  improvement comes from these three days, not from the same-side delay. Three cases do not support a rule of
  trading the other direction, and none is proposed.
- Quick stops: none before or after within 10 minutes. The two largest contributions (2026-05-04 +134.17,
  2026-07-21 +103.90) are opposite-side replacements.
- Reference: the two changed days (2026-10-27, 2026-10-28) are same-side delays, −2.05 and −4.77; the reference result
  rests on these two days only and R3's failure cannot be read as evidence of cross-period robustness or its absence.

**Contamination (L1 9 days, L2 7, L3 1: 2026-06-30).** On 2026-06-30 v3 −61.47, every candidate −83.15, paired
difference **−21.68**: a negative contribution (−25 % of C's combined improvement). The caveat POTENTIAL
DATA-CONTAMINATION MITIGATION EFFECT is **not** triggered; C's combined improvement without that day would be
+106.82. This does not show that the contaminated records had no economic effect. No day was excluded or repaired.

**Filter / reselection for D and E** (base): D lost 15 original trades (−191.48), reselection +1.08, total +192.56;
E lost 27 (−370.41), reselection −21.28, total +349.13. The daily identity X − A = (F − A) + (X − F) held on all
days.

## 7. Numerical consistency check

`research/E022/closing/consistency-check.py` recomputed the quoted descriptive figures from the frozen records with
exact fractions: **57 claims checked, 0 mismatches** (tolerance 0.005 USD; retention 0.1 %). One correction: the Phase
3 review said E captured "about 78 %" of arm B's improvement. That figure has no such definition and was a
recollection error (78.4 % is E008's trade retention of arm B, 87/111). The defined ratio, (arm net − v3 net) / (B net
− v3 net), is **68.7 % for E, 37.9 % for D, 16.8 % for C**.

## 8. Limitations

- **INSUFFICIENT REACH** (arm C reference changed days 2): a combined improvement that rests on few days says little
  about robustness, and the reference test has almost no power.
- Twelve observational days and the 150–300 group (3 trades) are not a basis for a rule.
- One opened history of 146 days; development and reference are one sample with a calendar boundary; no multiple
  testing adjustment; ranks and intervals are descriptive, not forward guarantees.
- The pricing scenarios re-price the same decisions; one scenario (a0.6-b1.0) is negative for arm C.
- Two STOPs from wrong assumptions about historical artifacts, one script defect (§3); the formal source is r3 only.
- Backup: the E022 outputs and E008's unique formal data copy exist only on drive C:. **BACKUP NOT AVAILABLE**
  remains a known risk; no backup is claimed.

## 9. Future research hypotheses (not results)

- **±500 independent validation:** E is a promising exploratory finding; any further work needs a revised hypothesis
  and new, unused data. No new ADD threshold search, no ±1000, no dynamic or asymmetric threshold, no ADD strength
  gate from these groups.
- **Priority 1: M021 Rapid Loss Development & Stop Overshoot.** E022's strength groups can serve as pre-registered
  diagnostic groups there.
- **Priority 2: Positive Gamma Randomized Control** (E008's method on another 1-point rule).
- **Direction vs eligibility:** whether deciding to trade and choosing the direction should use different mechanisms
  (the opposite-side days hint at it; nothing is proved). M019 and M020 stay in the backlog.

## 10. Decisions and storage

- **Decision (user, 2026-12-07):** E022 **CLOSED — MIXED, INSUFFICIENT REACH**; v23, v24, v25 **EXPERIMENTAL / NOT
  ADOPTED**; v3 unchanged; no push; E008 CLOSED.
- **Small records** are kept byte for byte (`-text`) in [research/E022/](../research/E022/): bindings, parity, audit,
  reproduction, STOP records, storage manifests, score summary, runtime record, the closing consistency check and the
  descriptive script's record. Large files (coverage, score, descriptive, the 16 run records, E008's data) stay in
  sharedData only.
- **Storage verification:** r3 and phase3 storage manifests verified; r1/r2 files unchanged (STOP records
  re-hashed); the repository copies were compared with the sharedData originals at closing; see the final review.
