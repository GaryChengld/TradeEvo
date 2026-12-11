# IR011-S2 independent protocol conformance audit (audit-001)

**Status: AUDIT_READY_FOR_REVIEW.** S2 remains `READY_FOR_REVIEW` and is not closed. No repair was started, no protocol amendment was made, no later stage was authorized or started.

| Item | Value |
|---|---|
| Branch | `strategy/iracs` |
| Pinned implementation commit | `3271de8b8e585b9092b0ff95fde287a9307a5585` |
| Registered protocol commit | `75bf96dd2ed1afecad98c55992ed4686c6cefa3a` |
| Protocol | `IRACS-SEQDECISION-0.1`, core hash `0f48fa7a496667fcf26f04c3e6a4328f3d8bb9d137ffea77e10f104f20818967` (recomputed independently by the audit) |
| Scope | The seven frozen core documents; `seqdecision_*.py` modules; `tests/test_ir011_s2.py` and helpers; `tests/reference_jdmb.py`; `tests/verify_ir011_synthetic_result.py`; the committed synthetic evidence, including Repair 001 |
| Not done | No historical artifact or outcome access, no scoring, matching, repricing or backtest, no rerun of the S2 test suite or the full synthetic experiment, no protocol or implementation change |

## Documents

- [Clause-level audit matrix](clause-audit-matrix.md) and its complete verbatim form [clause-audit-matrix.json](clause-audit-matrix.json) (sidecar SHA-256 beside it; the hash is of the LF-terminated bytes, so a checkout with `core.autocrlf=true` must be compared after LF normalisation).
- [Findings ranked by severity, with exact counterexamples](findings.md).
- [Existing evidence accepted and remaining verification gaps](accepted-evidence-and-gaps.md).
- [Bounded repair recommendations and the recommended S2 closure disposition](repair-recommendations.md).
- [probes/](probes/): the three probe scripts and their saved outputs, and the script that builds the matrix. The probes read committed code, the registered core documents and the committed synthetic result; they write nothing and use only invented states.

## Method

1. Read the seven core documents in full and extracted every registered requirement: the 122 identifiers in the S2 traceability matrix, 36 further normative units that carry no identifier (comparison floors, verdict rules, multiplicity, the variant registry, the controls, the confirmation plan), and SV-01 to SV-23.
2. Read every `seqdecision_*` module, the S2 test suite, the helpers, the reference resampler, the verifier and the matrix generator.
3. Wrote independent references from the protocol text and compared them with the production code on invented inputs (probes 1 to 3). Where the S2 tests compare production code with itself, the audit says so.
4. Tried small synthetic counterexamples for each of the owner's named concerns (A to E).
5. Assigned each unit one disposition from the evidence, then generated the matrix by script so that the requirement text is verbatim.

The matrix was not used as an input to any disposition.

## Dispositions

- **CONFORMANT**: the code location realises the clause and at least one specific assertion or independent probe verifies it, including a boundary or negative case where the clause has one.
- **PARTIALLY_VERIFIED**: implemented, with some evidence, but the evidence leaves a stated part of the clause unchecked or the clause is only partly realised. No counterexample.
- **NONCONFORMANT**: a counterexample or a code reading shows the clause is violated, or a behaviour it requires at S2 is absent.
- **UNVERIFIED**: no evidence exists for the unit (here, one dangling reference with no registered definition).
- **DEFERRED_TO_AUTHORIZED_LATER_STAGE**: the registered documents themselves assign the requirement to a later stage (S3, S4 or S5) and the matrix names the boundary. Nothing was deferred to raise coverage.

"Independent verification" means an independent recomputation: the existing separate-process verifier, the existing reference resampler, or an audit probe written from the protocol text. Code inspection is recorded but not counted as independent.

## Results

| Set | CONFORMANT | NONCONFORMANT | PARTIALLY_VERIFIED | UNVERIFIED | DEFERRED | Total |
|---|---|---|---|---|---|---|
| A. Identifiers in the S2 traceability matrix | 93 | 4 | 22 | 1 | 2 | 122 |
| B. Unnumbered normative units | 19 | 1 | 6 | 0 | 10 | 36 |
| C. SV-01 to SV-23 | 14 | 2 | 7 | 0 | 0 | 23 |
| **All** | **126** | **7** | **35** | **1** | **12** | **181** |

Of the 181 units, 125 have independent evidence (15 from existing S2 artifacts, 121 from audit probes, with overlap) and 56 have none. Of the 57 "inference" identifiers in the S2 matrix, 10 have existing S2 independent evidence (the matrix credits 1), 28 have audit-probe evidence, and 31 have either. These figures count evidence classes assigned by this audit. They are not a claim that the engine is 100% verified, and several of the CONFORMANT rows rest on the audit's own probes rather than on S2's evidence.

The seven NONCONFORMANT units are SD-EVO-1, SD-EVO-3, SD-EVO-5, SM-20, CR-V5 (the `INCONCLUSIVE` reason), SV-17 and SV-21.

## Findings

Critical 0, High 2, Medium 5, Low 6. See [findings.md](findings.md).

| ID | Severity | Summary |
|---|---|---|
| AF-01 | High | The independent verifier checks seal, estimand and point-estimate arithmetic only. It accepts altered verdicts, intervals, stream identities, comparison identities and decision-to-result joins, uses result-supplied support masks, and has a hard-coded inventory and a wrong month mask that a multi-month run would expose |
| AF-02 | High | The traceability matrix maps SD-HASH-1 to the wrong function and SD-EVO-3 to a test that asserts nothing about it (2 of 8 `VERIFIED` rows), misattributes three identifiers, and omits 59 normative units |
| AF-03 | Medium | `NOT_EVALUABLE` propagates to comparisons but is reported as `NO_TRADE` in standalone estimands, and a mis-declared capability flag turns it into an ordinary no-trade |
| AF-04 | Medium | Default 28-digit `Decimal` context rounds the ADR cross products and `sG`; descriptor A admits an exactly deteriorating case; division is used in a descriptor |
| AF-05 | Medium | SD-EVO-5 diagnostics are stored only for the gated descriptor kind; recovery lacks negative evidence |
| AF-06 | Medium | `guard_status_required` is not validated; a weakened configuration lets UNRESOLVED pass |
| AF-07 | Medium | No evaluator-side stream-identity recomputation (SM-20, SV-17); the `stream_id` byte convention (LF) is ambiguous in SM-18 |
| AF-08 to AF-13 | Low | SM-11 stream reuse, `INCONCLUSIVE` reason ranks, comparison-type override, weak tests, inconsistencies inside the frozen text, reporting gaps |

The audit found no counterexample against the scientific decision logic. The gates, the P1 to P4 policies and conflict handling, causality and side independence, the outcome labels, the resampler and ranks, the bootstrap intervals, the verdict rules and the support floors agreed with independent recomputation with zero mismatches (see [accepted evidence](accepted-evidence-and-gaps.md)).

## Answers to the owner's named concerns

| Concern | Audit result |
|---|---|
| A. Evolution diagnostics | Exact cross-product ADR comparison is used but is not exact under the default context (AF-04). Rational geometry sign is computed by division (AF-04). Path continuity uses `min(n_t, n_{t-})`, which equals n when n is equal, as registered; it is stored as a reduced fraction. Recovery follows the literal clause but has no negative test and one admissibility reading (AF-05). Diagnostics are incomplete by variant kind (AF-05) |
| B. Structural `NOT_EVALUABLE` | Comparison-level propagation is correct; standalone estimands, availability reporting and distribution treat it as `NO_TRADE`; capability versus per-clock absence is unreconciled (AF-03) |
| C. Independent verifier | Does not verify masks, joins, identities or most inference; the committed run is single-month and has no `NOT_EVALUABLE` variant; the recomputation counts (26 groups, 48 comparisons) are accurate for that run but describe a narrower check than the record implies (AF-01) |
| D. Causality | Future-record poisoning and missing future quantiles leave decisions unchanged (6,561 entries); same-clock side independence holds (9,200 runs). Artifact capability is a date-level input, per-clock absence a clock-level state (AF-03) |
| E. Statistical implementation | Point estimates, unknown bounds, joint date-block resampling, ranks, PASS and FAIL rules, floors, degenerate draws and population restrictions agree with independent recomputation. Stream identity (AF-07, AF-08) and the `INCONCLUSIVE` reason (AF-09) need repair. Guards: AF-06 |

## Recommended S2 disposition

**REPAIR_REQUIRED_BEFORE_CLOSURE.** Keep S2 at `READY_FOR_REVIEW`, do not close it and do not authorize S3 until a bounded Repair 002 (verifier, matrix, `NOT_EVALUABLE` reporting, exact arithmetic, diagnostics, guard configuration, stream-identity check) has been made and re-audited on the changed clauses. See [repair-recommendations.md](repair-recommendations.md).

## Evidence tag legend

Tests in `tests/test_ir011_s2.py`: `T_ID` `test_sv17_registered_identity_recomputes_without_core_mutation`; `T_REC` `test_sv17_receipt_scope_rejects_unauthorized_or_historical_scoring`; `T_GATE` `test_sv04_exact_gate_boundaries_for_all_gates_and_sample_sizes`; `T_TAX` `test_sv11_taxonomy_priority_and_adapter_exact_decimal_full_paths`; `T_SIDE` `test_sv03_side_independence_and_sv05_first_admissible`; `T_CAUS` `test_sv01_causal_truncation_p1_to_p4_and_c1_c2`; `T_RQ` `test_repair_p4_future_quantile_truncation_and_clock_wait`; `T_NE` `test_repair_structural_not_evaluable_propagates_to_comparison`; `T_PAIR` `test_repair_point_estimates_use_registered_pair_roles`; `T_SUP` `test_repair_support_decomposition_is_outcome_free_and_p1_uses_fixed_clock`; `T_ONE` `test_sv02_one_entry_and_sv07_persistence_restart`; `T_CONF` `test_sv06_conflict_c1_waits_c2_digest_and_p1_one_side`; `T_EVO` `test_sv08_evolution_zero_equal_sign_tables_and_geometry_change`; `T_UNAV` `test_sv09_evolution_unavailable_is_p4_local`; `T_PATH` `test_sv10_full_path_identity_attribution_and_digest_conflict`; `T_OUT` `test_sv12_outcome_truth_table_exact_decimal_unknown_and_equality`; `T_EST` `test_sv13_estimand_bounds_identities_and_no_entry_conditional`; `T_VERD` `test_sv14_sv21_verdict_boundaries_registered_type_and_nonoverlap`; `T_FLOOR` `test_registered_support_floor_and_guard_reasons`; `T_RES` `test_sv15_sv16_all_draws_rejection_adversarial_and_ranks`; `T_REF` `test_sv15_independent_reference_resampler_parity`; `T_HASH` `test_sv17_hash_layers_stream_bind_protocol_but_not_matrix`; `T_ISO` `test_sv18_decision_outcome_role_separation_and_preflight_has_no_outcomes`; `T_DET` `test_sv19_deterministic_decision_seal`; `T_PRE` `test_sv20_structural_preflight_rejects_calendar_grid_mismatch`; `T_DISC` `test_sv22_decision_and_outcome_discordance_are_distinct`; `T_GUARD` `test_sv23_unresolved_guard_never_passes_and_does_not_transfer`; `T_E2E` `test_production_format_synthetic_end_to_end_publish_and_separate_verifier`; `T_VERC` `test_z_repair_verifier_rejects_seal_point_and_draw_corruption`.

Audit probes (`probes/probe-1-...`, `probe-2-...`, `probe-3-...` and their `-output.json`): `A-HASH` core-hash recomputation; `A-TIE` tie-break vectors; `A-GATE` gate differential; `A-POL` policy differential; `A-ADR` and `A-SG` exactness counterexamples; `A-NE` standalone `NOT_EVALUABLE`; `A-GCFG` guard configuration; `A-VER` verifier tamper tests; `A-MASK` month mask; `A-RES` and `A-UNIF` resampler parity, ranks, stream identity and uniformity; `A-OUT` outcome differential; `A-DRAW` restricted-population draw differential; `A-VERD` verdict truth table; `A-BOOT` independent bootstrap and verdict recomputation; `A-FLOOR` floor differential; `A-GATE6` gate non-redundancy; `A-CAP` capability versus records; `A-SCOPE` scope scan; `A-GIT` registration and core-document history; `A-ERR` error paths; `A-REASON` `INCONCLUSIVE` reason; `A-CAUS` future poisoning; `A-SIDE` side independence; `A-DIAG` diagnostics inventory. Output keys in `probes/*-output.json`: `P01` A-HASH, `P02` A-TIE, `P03` A-GATE, `P04` A-POL, `P05` A-ADR, `P06` A-SG, `P07` A-NE, `P08` A-GCFG, `P09` A-VER, `P10` A-MASK, `P11` A-RES and A-UNIF, `P12` A-OUT, `P13` A-DRAW, `P14` A-VERD, `P14b` A-BOOT, `P15` A-FLOOR, `P16` A-GATE6, `P17` A-CAP, `P18` A-SCOPE, `P19` A-GIT, `P20` A-ERR, `P22` A-REASON, `C1` A-CAUS, `C2` A-SIDE, `D1` A-DIAG.

## Limits of the audit

- The audit author also drafted the S1 protocol text. Where a clause is ambiguous the audit records the ambiguity and asks for an owner reading; it does not resolve it silently.
- The S2 suite results (29 passed) were not rerun. The audit's probes run the production code on invented inputs, so they exercise the same behaviour independently of the recorded runs.
- Probes use invented states. Real-artifact behaviour (digit counts, schema, guards, capability) is an S3 matter.
- A matrix disposition of CONFORMANT is not a certification of the engine for scoring; scoring needs the receipts and the owner-accepted conformance review described in the verification document.
