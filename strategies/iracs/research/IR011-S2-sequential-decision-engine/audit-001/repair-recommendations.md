# IR011-S2 audit-001 bounded repair recommendations and S2 closure disposition

These are recommendations only. The audit started no repair, changed no implementation and made no protocol amendment. No repair below changes a registered scientific rule. R3, R5, R7 and R8 need an owner reading of an ambiguous clause first; the owner can record the chosen reading as a clarification without amending the core documents, or decide that an amendment is wanted.

## Recommended bounded Repair 002

| ID | Repair | Findings | Clauses restored | Needs owner decision |
|---|---|---|---|---|
| R1 | Strengthen the independent verifier: derive the comparison inventory and identities from the registered tables (not from the result), check `date_results` against the sealed `decision_records`, recompute support masks from outcome-free per-date flags in the sealed records, recompute stream identities, bootstrap draws (using the reference resampler) and interval endpoints at the registered ranks, floors, guards and verdicts, handle `MONTH_` populations and a variable SCMP14 count, count only comparisons it actually recomputed, and use no production helper for hashing or canonical bytes | AF-01 | SD-EST-6, SCMP13, SCMP14, SM-9 to SM-14 independence, SV-15 | No |
| R2 | Repair the matrix generator: verify that every named function and test exists, correct SD-HASH-1 and SD-EVO-3, attribute each identifier to its defining row, drop `PRM-GATE`, extend coverage to the unnumbered units and SV requirements (the audit's `clause-audit-matrix.json` can seed this), and report conformance by evidence class instead of a single `VERIFIED` count | AF-02 | VT-2 | No |
| R3 | Carry `NOT_EVALUABLE` through `date_level_metrics`, the standalone estimands, the entry-clock distribution and the availability decomposition as its own status; add a preflight cross-check that the capability flag agrees with the presence of exact quantiles in the records; add one end-to-end synthetic run with a `NOT_EVALUABLE` variant | AF-03 | SD-STA-1, SD-EST-10, PCMP4 | Confirm that per-clock quantile absence under a True capability flag is a structural inconsistency (preflight failure), not ordinary `NO_TRADE` |
| R4 | Make descriptor and outcome arithmetic exact: use `Fraction` (or a context with sufficient precision and the Inexact trap) for the ADR cross products, the `sG` sign (cross-multiplied, no division) and `a_h x ISD`; add the SV-08 static check and the missing sign-table cases | AF-04 | SD-EVO-1, SD-EVO-3, SD-STA-2, SV-08 | No |
| R5 | Store all SD-EVO-5 diagnostics for every P4 variant; add negative recovery cases and tests that exercise `PARTIAL_OVERLAP`, `DISJOINT` and `SAMPLE_SIZE` in a run | AF-05 | SD-EVO-5, SV-10 | Confirm the reading that diagnostics are stored for every P4 variant, and which admissibility defines the recovery flag |
| R6 | Validate `guard_status_required == "ADEQUATE"` in `validate_engine_config` or remove the parameter | AF-06 | PRM-GUARD, CR-F6 | No |
| R7 | Add the evaluator-side stream-identity check against a supplied registry or receipt that stops on any mismatch, with a test; add an executable acyclicity and amendment-invalidation test | AF-07 | SM-20, SV-17 | Fix the `stream_id` byte convention (LF or no LF) first |
| R8 | Align side-restricted runs with the owner's reading of SM-11 | AF-08 | SM-11, SCMP11 | Yes |
| R9 | Compute the favourable PASS conditions at the PASS tail for the `INCONCLUSIVE` reason; read comparison type and primary flag from the registry inside `evaluate_comparison` | AF-09, AF-10 | CR-V5, SV-21 | No |
| R10 | Test hardening: fixed tie-break vectors, import-graph isolation, repeated-run byte identity of result files, path-set recomputation of `m` and `J`, rank parity inside the independent resampler, a second resampler authored separately from the implementation | AF-11 | SV-04, 06, 15, 18, 19 | No |
| R11 | Reporting: label the primary result as the combined effect, add guard sources, C1 wait aggregates, taxonomy state counts and hindsight content assertions | AF-13 | CR-2.1, CR-R, SD-HIND-1 | No |

The frozen core documents need no change for R1 to R6, R9 to R11. The text inconsistencies in AF-12 (a dangling `PRM-GATE-*` reference, the "every n" statement in SD-GATE-6, "per policy" versus A in PRM-SAFEN) can be recorded as clarifications. Whether any of them warrants a formal amendment is an owner decision; the audit does not recommend one.

## Work that is not a repair

These belong to S3 and are listed so they are not mistaken for S2 defects: exact-decimal `Q(p,h)` availability and digit counts, REF and REF-ALL guard evidence, schema compatibility of inherited contracts, the real-artifact production preflight, structural receipts and owner acceptance of the conformance review.

## Recommended S2 closure disposition

**REPAIR_REQUIRED_BEFORE_CLOSURE.** S2 should stay `READY_FOR_REVIEW`, not be closed, and S3 should not be authorized yet.

Reasons:

1. The verification document says S2 cannot close with any SV requirement unmet. SV-17 is unmet (no stream-identity recomputation or acyclicity test) and SV-21 is not met as written; SV-08 lacks its static check; seven further SV requirements are only partially evidenced.
2. The independent verification record overstates its reach (AF-01) and the traceability matrix mis-states its own evidence (AF-02). Both feed the receipt design, so they should be fixed before the S4 conformance review relies on them.
3. Registered rules for exactness (SD-EVO-1, SD-EVO-3), for diagnostics (SD-EVO-5), and for the guard configuration (PRM-GUARD) are violated or unprotected, although no current synthetic result is wrong.

What the audit found sound: the admission gates, the P1 to P4 policies, conflict handling, outcome labels, estimand arithmetic, the resampler, the bootstrap intervals and ranks, the verdict rules and the support floors all agreed with independent recomputation with zero mismatches. The needed work is therefore hardening, verification and reporting, not redesign, and it should be small enough for one bounded Repair 002 followed by a delta re-audit limited to the changed clauses (R1 to R11, plus the owner readings for R3, R5, R7 and R8). If the owner prefers to proceed to S3 earlier, the minimum the audit would want settled first is R1, R3 (including the preflight cross-check), R4 and R6, because S3 reads real artifacts and depends on the verifier, the structural status handling, exact digits and the guard rule.

The audit does not recommend closing S2 on the strength of the matrix counts. The totals in the [clause-level matrix](clause-audit-matrix.md) are evidence classes assigned by this audit, not a claim of full verification.
