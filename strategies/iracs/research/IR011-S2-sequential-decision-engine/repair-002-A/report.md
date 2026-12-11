# IR011-S2 Repair 002-A — bounded implementation report

**Status: REPAIR_002_A_READY_FOR_REVIEW**  
**Branch baseline:** `bc9052c4f644b5d9f2588dd74a7b9c8434d159d9`  
**Registered protocol commit:** `75bf96dd2ed1afecad98c55992ed4686c6cefa3a`

## Scope and protocol compatibility

Audit 001 findings, recommendations, accepted evidence/gaps, clause matrix, and saved probe outputs were reviewed. The owner directions resolve ambiguities without changing admission predicates, comparison objectives, margins, support floors, bootstrap draws, block lengths, or policy variants. No formal scientific amendment is required. The seven frozen core documents and registered identities are unchanged.

| Direction | Disposition |
|---|---|
| SD-STA-1 | Compatible clarification: artifact capability is distinct from per-record availability. An explicitly permitted missing quantile is a local P4 WAIT; malformed or incomplete records without that permission fail preflight. Earlier decisions do not inspect future records. |
| SD-EVO-5 | Compatible clarification: every P4 variant stores U/A/N diagnostics. Recovery is diagnostic-only and uses the base admission-gate history; admission predicates are unchanged. |
| SM-18 | Compatible byte-framing clarification: stream identity is SHA-256 over canonical UTF-8 JSON with exactly one trailing LF. This resolves the audit’s LF/no-LF ambiguity and changes derived stream IDs only. |
| SM-11 | Compatible clarification: V03/V01 side runs use PCMP5’s exact draw indices; V06/V01 side runs use SCMP2’s exact draw indices. The source stream identity is recorded. |
| PRM-SAFEN / SD-GATE-6 | Existing comparison registry applies the SAFE-entry floor to A; implementation already did so. `PRM-GATE-*` remains a dangling frozen reference. SD-GATE-6’s non-redundancy statement is limited to its stated n=30 example; no gate was changed. |

## Implemented repairs

- **R3:** `NOT_EVALUABLE` is preserved by standalone estimands, entry-clock distributions, availability decomposition, and comparisons. Structural preflight verifies exact-quantile capability against exact-decimal record fields and the explicit missing-quantile contract.
- **R4:** Outcome threshold and ADR/geometry descriptor comparisons use exact `Fraction` arithmetic/cross-products. The audit’s high-precision ADR and geometry-sign counterexamples now produce the exact registered results.
- **R5:** Every P4 variant stores forecast, geometry, ADR, and NSLR path diagnostics at each evaluated clock. Recovery uses prior base-gate admissibility and has positive and negative tests.
- **R6:** Configuration validation and the comparison guard entry point reject any guard requirement other than `ADEQUATE`.
- **R7:** A stream registry is bound into the synthetic receipt; preflight recomputes and compares all expected identities. Evaluations fail closed on missing/mismatched expected stream IDs. The LF convention has an independent byte-level test.
- **R8:** Side-restricted evaluations accept the exact precomputed source index sequence and record `index_sequence_source_stream_id`; the source mapping follows PCMP5/SCMP2 as directed.
- **R9:** `UNKNOWN_OUTCOME_SENSITIVITY` uses favourable PASS-tail intervals. Comparison identity, pair, type, and primary/secondary designation are checked against registered comparison definitions.

No R1, R2, R10, or R11 work was undertaken except the stream-registry interface required for R7. No historical artifacts, outcomes, scoring, matching, repricing, backtest, or S3+ work occurred. Package C limitations are unchanged.

## Targeted verification

Approved Windows Python 3.12 venv was used. Eight focused tests passed (2.201 s), including the existing structural-comparison regression; `py_compile` passed for the six changed Python modules and the focused test module. Audit 001’s accepted large differential probes were reused as evidence and not repeated. No full synthetic experiment or full regression suite was run.

Focused tests:

- `test_repair002a_r3_structural_not_evaluable_reports_and_quantile_contract`
- `test_repair002a_r4_exact_rational_counterexamples`
- `test_repair002a_r5_all_descriptors_and_base_gate_recovery`
- `test_repair002a_r6_guard_configuration_is_frozen`
- `test_repair002a_r7_stream_lf_identity_and_fail_closed_registry`
- `test_repair002a_r8_side_comparison_reuses_registered_source_draws`
- `test_repair002a_r9_pass_tail_reason_and_registered_comparison_identity`
- `test_repair_structural_not_evaluable_propagates_to_comparison`

Raw targeted output and SHA-256 manifest are in `evidence/`. Repair 002-B owns the complete synthetic experiment and final regression verification. S2 remains open and is not closed by this report.
