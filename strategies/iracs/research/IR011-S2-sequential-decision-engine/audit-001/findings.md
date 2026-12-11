# IR011-S2 audit-001 findings

Findings are ranked by severity. Evidence tags (`A-*`) refer to the probes in [probes/](probes/); outputs are saved beside them. All probe inputs are invented synthetic states or the committed synthetic result. Nothing here touches historical artifacts or outcomes.

Severity scale used by this audit:

- **Critical**: the engine can silently emit a wrong scientific decision, label or sealed identity on realistic inputs.
- **High**: an assurance that S2 records as established does not provide the assurance claimed, or it can silently pass a wrong result.
- **Medium**: a registered rule is violated or left unimplemented in a way that can affect secondary results, reporting or later stages, or that blocks independent recomputation.
- **Low**: a label, a test-strength weakness, a documentation inconsistency or a reporting gap.

| ID | Severity | Title | Clauses |
|---|---|---|---|
| AF-01 | High | The independent verifier does not verify decisions, intervals, verdicts, identities or masks | SD-EST-6, SCMP2 to SCMP14, SV-13, SV-15 |
| AF-02 | High | The traceability matrix is not a valid conformance measure | VT-2, SD-HASH-1, SD-EVO-3, PRM-GATE |
| AF-03 | Medium | Structural `NOT_EVALUABLE` is lost in standalone reporting and can be masked as `NO_TRADE` | SD-STA-1, SD-EST-10, PCMP4 |
| AF-04 | Medium | Exact arithmetic is not exact: default 28-digit `Decimal` context and division in descriptors | SD-EVO-1, SD-EVO-3, SD-STA-2, SV-08 |
| AF-05 | Medium | P4 diagnostics are stored only for the gated descriptor kind; recovery lacks negative evidence | SD-EVO-5, SV-10 |
| AF-06 | Medium | The required guard status is read from an unvalidated configuration key | PRM-GUARD, CR-F6 |
| AF-07 | Medium | Stream-identity recomputation is not implemented and the `stream_id` byte convention is ambiguous | SM-18, SM-19, SM-20, SV-17 |
| AF-08 | Low | Side-restricted runs use their own stream, SM-11 says to reuse the comparison's index sequence | SM-11, SCMP11 |
| AF-09 | Low | The `INCONCLUSIVE` reason uses the 1/200 favourable ranks, the registry says PASS conditions at 1/100 | CR-V5 |
| AF-10 | Low | The comparison type and primary flag can be overridden by the caller | SV-21, CR-1 |
| AF-11 | Low | Several S2 tests are weaker than their SV requirement | SV-04, 06, 08, 15, 17, 18, 19 |
| AF-12 | Low | Inconsistencies inside the frozen protocol text (reported, not changed) | SD-GATE-6, PRM-GATE, PRM-SAFEN, SM-18, SD-HASH-1 |
| AF-13 | Low | Reporting-set gaps | CR-2.1, CR-R, SD-EST-10 |

Counts: Critical 0, High 2, Medium 5, Low 6.

No counterexample was found against the scientific decision logic itself. The independent differentials found zero mismatches in the admission gates (491,376 integer cases), the P1 to P4 policies and conflict rules (10,400 decisions), the outcome labels (20,000 cases), the resampler and order-statistic ranks, the bootstrap intervals and verdicts (12 comparisons recomputed from independent draws), the verdict truth table (1,250 cases) and the support floors (1,500 cases). The findings below concern assurance, exactness, structural-status handling, identity and reporting.

---

## AF-01 (High) The independent verifier does not verify decisions, intervals, verdicts, identities or masks

**Clauses.** SD-EST-6, SCMP2 to SCMP14, SV-13, SV-15, VT-5a. The S2 record states that the corrected result was "independently verified" and counts 26 estimand groups and 48 paired point-estimate outputs.

**What the verifier does** (`tests/verify_ir011_synthetic_result.py`). It recomputes (a) the decision-seal hash from the result's own `decision_records`, (b) each variant's date-level estimands from the result's own `date_results`, and (c) each comparison's four paired point estimates from the comparison's own `A`, `B` and population fields. It imports the production registration loader, the engine-config loader and `canonical_json_bytes`.

**What it does not do.** It does not recompute policy decisions, outcome labels, stream identities, bootstrap draws, interval endpoints, ranks, floors, guards or verdicts. It does not check that `date_results` agrees with the sealed `decision_records`. It does not check comparison identities against the registry. The supported and common support masks are read from `support_population_flags` inside the result under test.

**Counterexamples** (A-VER, probe 1, in memory on the committed `repair-001/synthetic-result.json`; no file was changed):

1. All five primary verdicts set to `PASS`, every interval replaced by `99/1`, every `stream_id` replaced by 64 zeros: `verify_object` returns `PASS`.
2. Variant V00 (P0, never trades) rewritten to enter on every date with outcome SAFE, and its estimands recomputed with the verifier's own function: `PASS`, although the sealed records say `NO_TRADE` on every date.
3. PCMP2 relabelled `V04` versus `V03` with point estimates recomputed with the verifier's own function: `PASS`.

**Latent defects, not visible in the committed run because it has one month and no `NOT_EVALUABLE` variant.**

- `len(secondary) != 38` is hard-coded; the SCMP14 count is five per calendar month, so a correct multi-month result is rejected.
- `MONTH_` populations are given an all-true mask (the `_mask_for` month branch is never called). A-MASK on a two-month synthetic calendar: the production month estimates (`dSEY_adverse` -1/4, `dUEY_adverse` 1/4) differ from the verifier branch (-5/23, 6/23), so a correct multi-month result would fail verification.
- `paired_point_estimates_independently_recomputed` is `len(all_comparisons)`, which also counts comparisons skipped as `NOT_EVALUABLE`.

**Impact.** The independent verification supports seal self-consistency, estimand arithmetic and point-estimate arithmetic only. It cannot detect a wrong verdict, interval, stream identity, comparison identity or mask. No scientific error was found, but the S2 record's description overstates what is independently established. The independent test the verification document requires for every inference clause (section 2, completeness rule) is therefore not supplied by the verifier for the interval, verdict, floor, guard and identity clauses.

---

## AF-02 (High) The traceability matrix is not a valid conformance measure

**Clauses.** VT-2, SD-HASH-1, SD-EVO-3, PRM-GATE.

- **Wrong mapping.** SD-HASH-1 (the protocol-core hash) is listed `VERIFIED` against `evl.seal_decisions` and `test_sv19_deterministic_decision_seal`. That function and test concern the decision seal, not the core hash (`prt.compute_protocol_core_hash` is the implementation; the audit recomputed the core hash independently and it matches).
- **Unsupported mapping.** SD-EVO-3 is listed `VERIFIED` against `test_sv08_...`. That test asserts only that the geometry sign `sG` is non-zero for an ISD step. It asserts no A-descriptor admissibility result, and the clause is violated (AF-04). Two of the eight `VERIFIED` rows (25%) therefore do not support their status.
- **Misattributed rows.** The generator takes the first occurrence of each identifier, so PCMP1 and SCMP5 are attributed to `parameter-register.md` and SM-19 to `protocol.md`. `PRM-GATE` is a dangling reference with no definition.
- **Coverage.** The 122 identifiers omit the comparison-registry floors, verdict rules, multiplicity and rank tables, the 26-variant registry, SV-01 to SV-23, the controls and the confirmation plan. The audit identified 36 further unnumbered normative units and the 23 SV requirements (59 in all).
- **Independence column.** The 57 "inference" clauses are chosen by identifier prefix. The matrix credits one with independent evidence; the audit finds ten with existing S2 independent evidence (SD-EST-1 to SD-EST-5, SM-4, SM-5, SM-6, SM-10, SM-15).
- **Manual evidence.** The evidence mapping is a hand-written dictionary. Nothing checks that a named test or function exists. The "unregistered inference code" check required by the verification document does not exist.

**Impact.** "8 of 122 verified, 114 unverified" is conservative in total but wrong in composition and is bound by the receipt design (control 4). It must not be read as a conformance count, and the audit's counts must not be read as 100% verification.

---

## AF-03 (Medium) Structural `NOT_EVALUABLE` is lost in standalone reporting and can be masked as `NO_TRADE`

**Clauses.** SD-STA-1, SD-EST-10, PCMP4, CR-2.1.

**Correct.** At comparison level, `evaluate_comparison` returns `status` and `verdict` `NOT_EVALUABLE` with zero draws when either side has a `NOT_EVALUABLE` date (`test_repair_structural_not_evaluable_propagates_to_comparison`). The result also lists `structurally_not_evaluable` dates per variant.

**Counterexample 1** (A-NE). `date_level_metrics` on five `NOT_EVALUABLE` rows returns exactly the same values as five `NO_TRADE` rows (coverage 0, SEY 0, UEY 0). The standalone `date_level_estimands`, `entry_clock_distribution` and `_availability_decomposition` use that function, so a structurally unevaluable variant is reported as one that never trades.

**Counterexample 2** (A-CAP). With the exact-quantile capability flag `True` but every R0 record lacking quantiles, V21 returns `NO_TRADE` / `NO_ADMISSIBLE_ENTRY` on the first date and `structural_preflight` returns `PASS`. The clause defines `NOT_EVALUABLE` only at artifact level, and per-clock absence is treated as clock-level inadmissibility with a trace reason (`EXACT_QUANTILE_UNAVAILABLE`). That reading is reasonable under SD-STA-5, but a mis-declared artifact then turns PCMP4 into an `INSUFFICIENT_SUPPORT` result instead of `NOT_EVALUABLE`. The error is conservative (no false PASS), not safe.

**Further gap.** No end-to-end run passes a `NOT_EVALUABLE` variant through `run_synthetic`; the committed run has none.

---

## AF-04 (Medium) Exact arithmetic is not exact

**Clauses.** SD-EVO-1, SD-EVO-3, SD-STA-2, SD-OUT-1 (latent), SV-08.

No `decimal` context is set anywhere in the seqdecision modules, so every `Decimal` product or quotient is rounded to 28 significant digits. SD-EVO-3 requires an exact comparison of `Q_t x S_t x ISD_{t-}` with `Q_{t-} x S_{t-} x ISD_t`. SD-EVO-1 requires descriptors with no division, but `ClockState.isdbp` divides `ISD x 10000` by `S` and feeds the `sG` diagnostic.

**Counterexample 1** (A-ADR). `Q_t = 1.00000000000000000000000000001`, `Q_{t-} = 1`, equal spot and ISD. Exactly, ADR_t > ADR_{t-}. The implementation reports the cross product as `0E-22`, `sA = 0` and descriptor A admissible; descriptor U on the same inputs is correctly not admissible.

**Counterexample 2** (A-SG). `ISD_{t-} = 1`, `ISD_t = 1.0000000000000000000000000000001`, spot 3. Exactly, `sG = +1`; the implementation reports `sG = 0` and attribution `NONE`.

**Impact.** The primary comparison PCMP4 uses descriptor U, which compares stored decimals without arithmetic, so it is unaffected. Descriptor A (V23, V24, secondary SCMP9a and SCMP9b), the sG diagnostics, and the outcome products `a_h x ISD` are exposed to products above 28 significant digits. Whether real exact decimals reach that size is unknown until the S3 structural inspection; a tie between two rounded values is improbable but the rule is registered as exact and the test suite proves nothing about it. `SV-08` also requires a static no-division, no-logarithm check; none exists.

---

## AF-05 (Medium) P4 diagnostics are stored only for the gated descriptor kind; recovery lacks negative evidence

**Clauses.** SD-EVO-5, SV-10.

SD-EVO-5 lists forecast, geometry and ADR signs with attribution, the NSLR path identity and change class, continuity and the recovery flag as "always-stored diagnostics (no gate)". In the committed evidence (A-DIAG):

- V21 to V24 store signs and attribution at all four horizons but no path identities, change class or continuity (`nslr_path_change_class_counts` is `{}`, `nslr_continuity` is empty).
- V25 stores path identities, classes and 24 continuity records but no sQ, sG, sA or attribution (`horizon_sign_attribution_counts` is `{}`).

The clause does not say per variant kind, and a stratified attribution table across the five P4 variants would be incomplete. An alternative reading (store what the descriptor uses) is possible; the owner should confirm, so the disposition is NONCONFORMANT on the literal text.

Other observations: the committed run contains only `SAME_PATHS` (synthetic paths are constant) and no recovery events, so the other path classes and the recovery flag are covered only by function-level tests. The recovery flag is asserted once with a positive case. The flag is derived from the final admissibility of each variant (including persistence, evolution and side restriction); SD-EVO-5 does not say which admissibility. The "preceded by an admissible clock" wording is equivalent under the implemented "any earlier admissible clock" reading. Continuity is stored as a reduced fraction (`0/1` for 0 of 2), so the denominator cannot be read back from the fraction alone.

---

## AF-06 (Medium) The required guard status is read from an unvalidated configuration key

**Clauses.** PRM-GUARD, CR-F6, SV-23.

`validate_engine_config` checks every other registered key against a fixed table but not `guard_status_required`. `_guard_ok(..., required)` accepts any string. A-GCFG: a configuration with `guard_status_required = "UNRESOLVED"` is accepted, and `_guard_ok` then returns true for REF whose cells are `UNRESOLVED`. This bypasses the owner clarification that UNRESOLVED and NOT_RECORDED are never ADEQUATE and that synthetic fixtures cannot upgrade guard status. The shipped configuration says `ADEQUATE`, and SV-23's own test passes, so no current result is wrong; the protection depends on nobody editing a file that is outside the core hash.

---

## AF-07 (Medium) Stream-identity recomputation is not implemented and the `stream_id` byte convention is ambiguous

**Clauses.** SM-18, SM-19, SM-20, SV-17, VT-5a.

- **SM-20 and SV-17** require the evaluator to recompute every stream identity and stop on a mismatch with the receipt. `evaluate_comparison` derives the identity but never compares it with a registry or receipt, and no test does. SV-17 is an S2 requirement; the stream registry is a later artifact, but an S2-level mismatch check against a supplied registry is required and absent. The amendment-invalidation and acyclic-graph parts of SV-17 are also untested (the acyclicity test reads a Markdown sentence).
- **SM-18** says `stream_id` is the SHA-256 of "the canonical JSON (sorted keys, compact separators, UTF-8)". The implementation hashes `canonical_json_bytes`, which appends one LF (the SM-19 registration-record convention). A-RES: for one invented stream the literal reading gives `721a6b14...3413b34` and the implementation gives `75256e58...85a59c`. Any independent S3 or S4 recomputation will disagree unless the convention is fixed. The reference resampler takes the identity as an input, so it does not test this.
- The implementation adds a `SYNTHETIC` tier to SM-18's two tiers; this is acceptable for S2 but is not registered.
- The synthetic receipt binds only the core and registration hashes. Binding the stream registry, matrix and implementation commit belongs to later receipts and is not a defect at S2.

---

## AF-08 (Low) Side-restricted runs use their own stream

SM-11 says side-restricted runs "reuse the same index sequence restricted to the side-restricted records". `run_synthetic` evaluates them with their own comparison and population identifiers (`SIDE_PCS`, `SIDE_CCS`), so they get different draws from the combined V03 versus V01 comparison (PCMP5). SM-18 puts the population identifier into the stream identity, so the two clauses can be read to conflict. Owner interpretation is needed; no verdict is attached to SCMP11.

---

## AF-09 (Low) The `INCONCLUSIVE` reason uses the wrong favourable ranks

The registry gives `UNKNOWN_OUTCOME_SENSITIVITY` when "both PASS conditions would hold under the favourable treatment but not the adverse one". The PASS conditions use tail 1/100 (ranks 101 and 9,900). `evaluate_comparison` computes the favourable intervals only at the FAIL tail (ranks 51 and 9,950), and `verdict_from_intervals` tests the favourable PASS conditions on them, a stricter test. A-REASON: 10,000 favourable SEY draws with rank 51 = 0.015 and rank 101 = 0.03, adverse draws all 0: the implementation returns `PRECISION`; the registered rule gives `UNKNOWN_OUTCOME_SENSITIVITY`. The verdict (`INCONCLUSIVE`) is unchanged; only the reason label differs.

---

## AF-10 (Low) The comparison type and primary flag can be overridden

SV-21 requires the comparison type to be read from the registry and not overridable. `evaluate_comparison` accepts any `Comparison` the caller builds, so `Comparison("PCMP1", "V03", "V11", "F", True)` yields a Type F verdict. The engine itself uses the registry tuples, so no current result is affected; the guarantee is by convention, and the test only asserts the set of kinds.

---

## AF-11 (Low) Several S2 tests are weaker than their SV requirement

- **SV-06.** The tie-break test compares `conflict_tiebreak` with itself and has no fixed expected vector. The audit supplied 672 independent SHA-256 vectors (A-TIE, 0 mismatches).
- **SV-04.** The path-set recomputation of `m_h` and `J` is not performed (the gates take counts as inputs).
- **SV-08.** Positive-to-zero, spot-change and ISD-step cases and the static no-division check are absent.
- **SV-15.** The reference resampler (`tests/reference_jdmb.py`) imports no production code but was written in the same implementation commit as the engine. It computes block starts and index sequences, not order statistics or ranks, so rank parity is not between two implementations. The audit extended the parity check to n = 148, 13, 5 and 10 (A-RES) and recomputed whole intervals and verdicts for 12 comparisons from the reference draws (A-BOOT).
- **SV-17.** See AF-07.
- **SV-18.** The static dependency test checks that the policy file does not contain the substring `seqdecision_evaluation`; it is not an import-graph test. The audit read the imports: `seqdecision_policy.py` imports only `seqdecision_inputs`.
- **SV-19.** There is no repeated-run or process-order byte-identity test of the result file.

---

## AF-12 (Low) Inconsistencies inside the frozen protocol text

The audit cannot change the frozen documents, so these are reported.

- **SD-GATE-5** cites `PRM-GATE-*`; the parameter register has no such row (the gate parameters are PRM-RLV, PRM-QLV, PRM-RANK, PRM-AD2, PRM-RHO1, PRM-RHO2).
- **SD-GATE-6** says the ADR+NSLR arm differs from the ADR-only arm "for every n". A-GATE6, using the feasibility bound `J >= n - sum(n - m_h)`: AD1 implies NS1 for every feasible n from 9 to 18, and AD1 implies NS2 for n = 10 to 13. At n = 30, the registered example, the statement holds. This has no effect at the sample sizes the gates are tested at, and no effect on the implementation.
- **PRM-SAFEN** says SAFE entries "per policy"; the comparison registry (CR-F4) says A. The code follows the comparison registry.
- **SM-18** is silent on the final LF (AF-07).
- **SD-HASH-1** says exactly one final LF is required; the implementation normalises a missing final LF instead of rejecting it. The registered documents end with exactly one LF, so the hash is unaffected.
- **SD-EST-6** defines the supported population by causal availability; the implementation also requires valid geometry (consistent with SD-EST-10).

---

## AF-13 (Low) Reporting-set gaps

The comparison registry (section 2.1) says the primary full-calendar result "is labelled" as the combined effect. The result has no such label. The reporting set (section 7) also names guard sources, C1 wait counts and taxonomy state counts; the result carries C1 waits per decision record but no aggregate, taxonomy state counts only in the preflight, and guard statuses without their sources. The hindsight diagnostic (SD-HIND-1) is produced per date with counts and earliest clock but no test asserts its content.
