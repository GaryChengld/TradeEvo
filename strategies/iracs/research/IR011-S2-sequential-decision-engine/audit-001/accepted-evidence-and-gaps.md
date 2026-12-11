# IR011-S2 audit-001 accepted evidence and remaining verification gaps

## 1. Existing evidence accepted by the audit

"Accepted" means the audit re-examined the evidence against the clause text and found it sufficient for the clauses named. Test counts quoted from the S2 record (29 S2 tests passed; 16 foundation tests run, 2 existing platform skips) were not rerun by the audit and are accepted only as recorded history; the audit's own probes cover the same ground independently where noted.

| Evidence | Accepted for | Basis |
|---|---|---|
| Registration record, core manifest and seven frozen documents | SD-HASH-1, PRM-AMEND, controls 6 to 8 | A-HASH recomputes the core hash independently (`0f48fa7a...8967`); A-GIT shows no change to the core documents, manifest or registration record since commit `75bf96d`, and that the registration commit precedes the implementation commit |
| `test_sv04` gate boundaries | SD-GATE-1 to SD-GATE-5, PRM-RANK, PRM-AD2, PRM-RHO1/2 | Confirmed by A-GATE: 491,376 integer cases (n = 1 to 100, every gate, one marginal varied over 0 to n, J at its thresholds), zero mismatches against a Fraction-ceiling reference |
| Policy tests `test_sv01`, `sv02`, `sv03`, `sv05`, `sv07`, `sv09`, repair tests | SD-POL-0 to SD-POL-4, SD-CON-1, SD-EVO-2, SD-EVO-4, SD-EVO-6, SD-EVO-7, SD-STA-3 to SD-STA-5, SV-01, SV-02, SV-03, SV-05, SV-07, SV-09, SV-11 | A-POL: an independent reference policy written from the protocol text agrees on 10,400 random decisions (400 days x 26 variants, 8,308 entries across P1, P2, P3, P4U, P4A and P4N); A-CAUS: 6,561 entries unchanged when every later record is poisoned; A-SIDE: 9,200 forced-side runs unchanged when the other side is replaced |
| Tie-break rule | SD-CON-2, PRM-TIE | A-TIE: 672 independent SHA-256 vectors, zero mismatches. The S2 test itself is circular (AF-11) |
| `test_sv12` outcome classification | SD-OUT-1 to SD-OUT-3, SV-12 | A-OUT: 20,000 random cases against an independent Decimal reference, zero mismatches, boundary equality included |
| Estimand tests and the separate-process verifier's arithmetic | SD-EST-1 to SD-EST-5, SM-10, SM-15, SV-13 | `test_repair_point_estimates_use_registered_pair_roles` (independently written expectations), the verifier's estimand and point-estimate recomputation, A-DRAW (1,200 draw x population checks including empty selections) and A-BOOT |
| Reference resampler parity | SM-4, SM-5, SM-6, PRM-BLK | S2 `reference_jdmb.py` (no production imports) plus A-RES at n = 148, 13, 5 and 10 for block lengths 5 and 10, ten thousand draws each, equal; uniformity over M = 5 in 50,000 draws within normal variation |
| Order-statistic ranks | SM-12, SM-13, CR-M2 | Constants asserted by `test_sv15_sv16`; A-RES; A-BOOT recomputes intervals at ranks 101/9,900 and 51/9,950 from the reference draws and matches the engine |
| Bootstrap intervals, verdict rules, floors | SM-9, SM-14, CR-V1 to CR-V4, CR-M1, CR-F1 to CR-F5, CR-F7, CR-F9, SV-14, SV-16, SV-22 | A-BOOT: 12 comparisons (Type I and Type F), intervals equal and verdicts equal; A-VERD: 1,250-case truth table with margin ties, zero mismatches (240 PASS-and-FAIL clashes raise); A-FLOOR: 1,500 floor cases, ordered reasons equal |
| Seal canonicalisation and publication | SV-19 (in part) | `test_sv19`; the verifier recomputes the seal from the published records; the corrected result hash (`8c0b1895...0094`) and decision seal (`034488e4...41aa`) were reconfirmed in the publication step |
| Guard function | SV-23 | `test_sv23` and `test_registered_support_floor_and_guard_reasons`: UNRESOLVED and NOT_RECORDED are never ADEQUATE and do not transfer (configuration key: AF-06) |
| Scope exclusion | SD-SCO-4, SD-EST-8, SD-CON-3 | A-SCOPE: no credit, premium, P&L, stop, cost or target logic in any seqdecision module |

## 2. Requirements needing further verification

Ordered by when they must be settled.

**Before any S2 closure (verification and reporting; bounded repair).**

1. Independent verifier coverage of decisions-to-results join integrity, registry comparison identities, stream identities, interval endpoints and ranks, verdicts, floors, guards and support masks (AF-01).
2. A multi-month synthetic run (the committed run is one month, 12 dates), to exercise `MONTH_` populations, SCMP14 inventory and the verifier's inventory logic.
3. An end-to-end run in which a P4U or P4A variant is `NOT_EVALUABLE`, with standalone estimands, availability decomposition and preflight reporting it as such (AF-03).
4. Executable evidence for exact descriptor arithmetic, including a static no-division/no-logarithm check (AF-04, SV-08).
5. Diagnostics for every P4 variant, path classes other than `SAME_PATHS`, and recovery negative cases (AF-05).
6. Guard configuration validation (AF-06).
7. Stream-identity recomputation and stop on mismatch (AF-07).
8. Tie-break fixed vectors, import-graph isolation test, repeated-run byte identity, comparison-type override test (AF-10, AF-11).

**Owner interpretation needed (no amendment implied unless the owner chooses one).**

9. SM-18: whether the `stream_id` hash input ends with LF (AF-07).
10. SM-11: whether side-restricted runs reuse the combined comparison's index sequence (AF-08).
11. SD-EVO-5: whether diagnostics must be stored for every P4 variant (AF-05).
12. PRM-SAFEN: A only or each policy (AF-12).

**At S3 (outcome-free structural inspection; not S2 requirements).**

13. Exact-decimal availability and digit counts of `Q(p,h)` in real prediction records; confirm the 28-digit limit cannot bind (AF-04).
14. Sealed per-cell guard evidence for REF and REF-ALL; until then PCMP1 and SCMP5 stay `INCONCLUSIVE GUARD`.
15. Schema compatibility of the inherited estimator, geometry, ADR-mapped, NSLR and label contracts, and the real-artifact production preflight (verification doc section 4).
16. Reconciling the capability flag with record-level quantile presence in real artifacts (AF-03).
17. Structural receipt, stream registry, scoring receipts, owner acceptance of the conformance review (VT-3, VT-4, VT-5b).

**Not exercised by S2 and not required of it (registered later stages).** Tier labelling on the 148 dates (CR-T, S4), the policy freeze and replacement rule (VR-3b, S5), the 120-session confirmation (PRM-NCONF, PRM-MISS, CP-3, S5).

## 3. Package C limitations preserved

The audit made no statement that changes the Package C record. Bootstrap NONCONFORMANT to Amendment 002 and the combined inference uncertified; DELAY5 and configuration robustness NOT_ASSESSABLE; PCS NSLR false-event support below its floor; the 76-date G4/G5 population outcome-conditioned; April to June without estimator support; PCS and CCS differences exploratory. The synthetic engine results remain labelled `SYNTHETIC`, `delay5` and `configuration_robustness` remain `NOT_ASSESSABLE`.
