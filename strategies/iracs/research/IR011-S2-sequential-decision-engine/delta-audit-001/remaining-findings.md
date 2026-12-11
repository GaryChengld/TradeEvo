# Remaining findings, evidence limits and later-stage boundaries

## Remaining S2 findings

### AF-12: frozen-text inconsistencies (Low; not protocol-amended)

These are found in the unchanged registered text and were preserved, not silently rewritten:

- **PRM-GATE / SD-GATE-5:** frozen SD-GATE-5 cites `PRM-GATE-*`, absent from the frozen parameter register. PRM-GATE stays UNVERIFIED because no such parameter unit exists.
- **PRM-SAFEN:** parameter register says SAFE-entry floor applies “per policy”; comparison registry says A. The implementation follows the registered comparison registry. This remains a text inconsistency.
- **SD-GATE-6:** “for every n” is false for some small feasible n; owner clarification scopes the example to n=30. Frozen wording remains inconsistent with that clarification.

These are documentation defects, not evidence of an S2 implementation mismatch under the recorded owner directions. A protocol text change is outside this audit and requires the registration amendment process.

### SM-16: positive BLOCK_SENSITIVE fixture (Low; S2 verification gap)

Production computes the block-5 and block-10 primary verdicts, then assigns `BLOCK_SENSITIVE` exactly when they differ. The independent verifier recomputes the flag and rejects corruption. Neither retained end-to-end fixture generates different verdicts across the two block lengths, so empirical branch coverage is still missing. The audit probe verifies the source rule with invented unequal verdict pairs but does not substitute for the requested run-level probe. Smallest action: add a minimal invented result fixture with unequal verdicts and have the independent verifier recompute the flag.

### Supplemental SD-SCO-3 closure

The new audit probe exercises both unregistered predictor IDs (R1 and R2) and rejects comparison type/primary overrides for registered PCMP1. All four cases reject as required. The partial evidence gap recorded by 002-B is closed for this audit.

## Open units that are not S2 blockers

| Unit | Current status | Boundary and interpretation |
|---|---|---|
| SD-SCO-2 | PARTIALLY_VERIFIED | Real estimator/geometry/ADR/NSLR/label schema compatibility is demonstrated by S3 outcome-free structural preflight. Synthetic S2 inputs cannot establish it; no real artifact access is required here. |
| SM-19 | PARTIALLY_VERIFIED | Hash layers 1–3/acyclicity are covered; binding matrix, stream registry and implementation commit into later receipts is S3/S4. |
| VT-2 | PARTIALLY_VERIFIED | The matrix is function-level and AST-checked; 100% mapping is required for S4 authorization, not S2 closure. Do not treat 100% later-stage coverage as an S2 criterion. |
| VT-5a | PARTIALLY_VERIFIED | S2 verifier is code-independent from production and runs separately. Matrix/commit binding belongs to later receipts. The resampler/verifier's same-series authorship is recorded as an inherited independence limit, not hidden. |

The residual limitations for SV-15 and the independent verifier are not erased: `reference_jdmb.py` was authored in the S2 series; verifier does not reimplement policy decisions, P4 descriptor values/taxonomy, or side-restricted V03/V06 decisions. The retained independent policy, integer cross-product, taxonomy and side-independence probes are the evidence for those specific clauses.

## Registered deferrals retained (12)

| Unit | Registered later boundary |
|---|---|
| PRM-MISS | S5 confirmation sample inventory |
| PRM-NCONF | S5 confirmation sample size |
| VR-3b | S5 policy-freeze replacement rule |
| CR-T | S4/S5 tier labelling on registered result dates |
| VT-3 | S3 structural and S4/S5 scoring receipts |
| VT-4 | Real-artifact production preflight before S4/S5 scoring |
| VT-5b | Owner-accepted written review before a scoring receipt |
| VT-5d | Receipt binding at later registered stages |
| CP-1 | S3–S5 track labels |
| CP-2 | S3/S4 boundary |
| CP-3 | S5 confirmation |
| CP-4 | Before S5 freeze |

No later receipt, historical record, real artifact schema, or compatibility evidence was demanded or accessed.

## S3 prerequisites and inherited limits

S3 requires an authorized, outcome-free structural inspection and its separate structural receipt. It must establish artifact identities and schemas, join/calendar coverage, exact-decimal quantile availability and capability consistency, and per-cell REF/REF-ALL guard evidence without computing outcome-dependent statistics. The S3 preflight must assess real schema compatibility for estimator, geometry, ADR mapping, NSLR and labels. REF/REF-ALL guards currently remain unresolved/not recorded in synthetic evidence; guarded comparisons stay inconclusive unless later authorized evidence resolves them. Any structural receipt remains distinct from and cannot authorize scoring.

Inherited limitations: synthetic fixtures do not establish real artifact compatibility, digit-count bounds, guard adequacy, or outcome quality. The verifier's retained scope limits above remain. No S3 action or authorization is taken by this report.
