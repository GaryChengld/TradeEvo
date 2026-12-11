# SV-01 through SV-23 assessment

Each disposition below has a specific recorded basis in the Audit 001 accepted-evidence record and/or Repair 002-A/B tests and independent verifier. All 23 are assessed CONFORMANT for S2 on the retained and changed evidence; this does not certify real-artifact compatibility or scoring readiness.

| SV | Delta disposition | Specific evidence retained/added |
|---|---|---|
| SV-01 | CONFORMANT | Audit 001 A-POL policy differential and A-CAUS future-record poisoning; repair end-to-end sealed decision/result join. |
| SV-02 | CONFORMANT | Audit 001 A-POL and `test_sv02_one_entry_and_sv07_persistence_restart`; decision record structural checks. |
| SV-03 | CONFORMANT | Audit 001 A-SIDE forced-side independence; SCMP11 decision limitation is explicitly not recomputed by verifier. |
| SV-04 | CONFORMANT | `test_r10_gate_decisions_from_independently_counted_path_sets`, 1,200 cases, plus gate reference. |
| SV-05 | CONFORMANT | Audit 001 A-POL/A-SIDE and registered side restriction tests. |
| SV-06 | CONFORMANT | 20 fixed expected independent tie-break vectors and verifier's own digest rule; Audit 001 A-TIE retained. |
| SV-07 | CONFORMANT | `test_sv02_one_entry_and_sv07_persistence_restart` and Audit 001 policy differential. |
| SV-08 | CONFORMANT | 800 independent integer cross-product sign checks, exact boundaries and static no-division/log check; AF-04 counterexamples repaired. |
| SV-09 | CONFORMANT | `test_sv09_evolution_unavailable_is_p4_local`; structural capability/missing record contract tests. |
| SV-10 | CONFORMANT | R5 all-kind diagnostic records; positive and negative recovery assertions. |
| SV-11 | CONFORMANT | Existing taxonomy priority test and verifier-recomputed taxonomy state counts from inputs export; descriptor taxonomy classifier itself is not recomputed by verifier. |
| SV-12 | CONFORMANT | Audit 001 A-OUT, 20,000 independent outcome cases including equality boundaries. |
| SV-13 | CONFORMANT | Verifier independently recomputes estimand groups, bounds, masks and point estimates; structural NOT_EVALUABLE branch in small fixture. |
| SV-14 | CONFORMANT | Audit 001 A-VERD exhaustive truth table/margin ties; Repair 002-B designed PASS, FAIL and inconclusive cases field-by-field. |
| SV-15 | CONFORMANT | Independent reference resampler, adversarial rejection/uniformity and draw parity; verifier recomputes registered ranks and interval endpoints. The reference resampler is same-series authored, retained as a limitation. |
| SV-16 | CONFORMANT | Audit 001 A-DRAW and resampler tests preserve undefined statistics across B draws and verify DEGENERATE treatment. |
| SV-17 | CONFORMANT | R7 stream registry; R10 acyclic layer/amendment invalidation and missing/extra/mismatch rejection; verifier recomputes identities. |
| SV-18 | CONFORMANT | R10 AST import-graph test demonstrates policy imports inputs only; join-after-seal test. |
| SV-19 | CONFORMANT | Deterministic small fixture byte identity and independent repeated main-fixture decision-seal recomputation. |
| SV-20 | CONFORMANT | `test_sv20_structural_preflight_rejects_calendar_grid_mismatch`; preflight stops before scoring/writes. |
| SV-21 | CONFORMANT | Registry identity override rejection for every registered comparison; Audit 001 truth table and Repair 002-B independent verdict recomputation. |
| SV-22 | CONFORMANT | Audit 001 A-FLOOR plus distinct decision/outcome discordance test and verifier recomputation. |
| SV-23 | CONFORMANT | Required guard fixed to ADEQUATE; unresolved/not-recorded cannot pass or transfer; verifier recomputes guard results. |

### Limitations affecting interpretation

- SV-03 evidence for side-restricted decisions is the independent Audit 001 probe, not a new verifier recomputation.
- SV-11 verifier checks state-count exports but does not recompute taxonomy classification; retained taxonomy tests provide the specific evidence.
- SV-15's resampler was produced within the S2 implementation series, despite separate code and parity evidence.
- SV-17 confirms synthetic identity integrity and invalidation logic only; receipt requirements at later stages remain deferred.

The sole S2 evidence blocker is the positive SM-16 end-to-end verdict sensitivity case. SV-01..23 disposition does not waive that separate clause-level blocker.
