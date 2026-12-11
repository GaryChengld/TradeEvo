# IR011-S2 Final Delta Conformance Audit

**Status: DELTA_AUDIT_READY_FOR_REVIEW**  
**Pinned implementation:** `4ebc55d0fcbe89be306d6f04b58e2e9b845d57de` (`strategy/iracs`, matches `HEAD`)  
**Audit 001 baseline:** `bc9052c4f644b5d9f2588dd74a7b9c8434d159d9`  
**Registered protocol:** `75bf96dd2ed1afecad98c55992ed4686c6cefa3a`  
**Protocol core hash:** `0f48fa7a496667fcf26f04c3e6a4328f3d8bb9d137ffea77e10f104f20818967`

This is a bounded delta audit, not S2 closure, S3 authorization, or a protocol amendment. No historical artifact or outcome, historical score, matching, repricing, backtest, or real artifact was accessed. No production implementation, frozen protocol, Package C evidence, or unrelated Track B file was modified. Only invented inputs and committed S2 materials were reviewed.

## Result

Repair 002-A and 002-B close AF-01 through AF-11 and AF-13; AF-14 is fixed in 002-B. AF-12 records frozen-text inconsistencies, which remain documentation inconsistencies and do not change the implementation or core hash. The verifier materially closes AF-01: its separate-process check joins sealed decisions to results, uses registered identities, recomputes outcome-free population flags and monthly populations, validates stream identity and source indices, computes intervals/floors/verdicts independently, handles structural `NOT_EVALUABLE`, and rejects the recorded corruption classes. The recorded two-fixture verifications report PASS (58 comparisons and 580,000 draws for main; 43 comparisons and 430,000 draws for small).

The seven Audit 001 NONCONFORMANT units are resolved with specific code, test and/or verifier evidence: SD-EVO-1, SD-EVO-3, SD-EVO-5, SM-20, CR-V5, SV-17 and SV-21. No new counterexample was found in changed behavior. The 34 changed clause dispositions are improvements; their complete identifiers and individual bases are in [changed-clause-dispositions.md](changed-clause-dispositions.md).

The targeted SD-SCO-3 probe rejects unregistered R1/R2 predictor IDs and altered registered comparison identities. This delta audit upgrades SD-SCO-3 from PARTIALLY_VERIFIED to CONFORMANT. The SM-16 probe confirms the implementation rule returns `BLOCK_SENSITIVE` for unequal verdicts, but does not produce unequal verdicts from a statistical end-to-end fixture. SM-16 remains PARTIALLY_VERIFIED and is the sole remaining S2 evidence blocker identified here. Smallest corrective action: add one invented fixture whose block-5 and block-10 primary verdicts differ, then have the independent verifier recompute and confirm the flag.

## Remaining open units and owner clarifications

The Repair 002-B matrix lists nine open units. This audit closes SD-SCO-3 as above; eight remain open:

- **Frozen-text inconsistencies (not implementation failures):** PRM-GATE is a dangling frozen reference and stays UNVERIFIED; PRM-SAFEN conflicts with the comparison registry, which the code follows; SD-GATE-6 is false for some small `n`, while the owner clarification limits the relevant assertion to its registered `n=30` example. These need no protocol edit for this review; any future text change requires the registered amendment process.
- **S2 verification evidence still incomplete:** SM-16 lacks a statistical fixture with differing block verdicts. This blocks a fully conformant delta disposition; the corrective action is stated above.
- **Requirements whose evidence boundary is a later stage:** SD-SCO-2 real-artifact schema compatibility is the registered S3 structural preflight; SM-19 receipt binding is for S3/S4 receipts; VT-2's 100% completeness condition is explicitly an S4 authorization condition; VT-5a's later receipt bindings belong to later receipts. No real-artifact compatibility evidence, later-stage receipt, or 100% later-stage coverage is required for S2.

No unmet S2 requirement is waived. Open dispositions and boundaries are detailed in [remaining-findings.md](remaining-findings.md).

## SV-01 through SV-23

The Repair 002-B clause matrix provides clause text, code/test references and evidence basis for all 23. This audit accepts all 23 as CONFORMANT based on retained Audit 001 evidence and 002-A/B evidence; no SV clause is claimed solely from a coverage percentage. SV-16's exact undefined-statistic treatment is retained from Audit 001; SV-17's repaired stream identity and hash-layer behavior is newly tested; SV-15 retains the independent reference resampler and adds verifier interval/rank checks, with the same-series authorship limitation recorded. The unit-by-unit evidence references and qualifications are in [sv-assessment.md](sv-assessment.md).

## Evidence reuse and limits

Audit 001's accepted independent policy, causality, side-independence, outcome, exact-gate, resampling, interval, verdict, floor and scope probes remain applicable where the relevant algorithm and predicates did not change. Changed arithmetic, structural-status, diagnostic, guard, identity, stream reuse, reason, comparison identity and reporting behaviors are supported by Repair 002-A tests and Repair 002-B tests/verifier evidence. The new verifier uses the retained independent resampler for draws and provides its own identity/statistical recomputation. No full 181-unit audit, full synthetic experiment, or large accepted differential was repeated.

The verifier does not reimplement P0-P4 decisions, P4 descriptors/taxonomy, or side-restricted V03/V06 decisions; it records these limits. Audit 001 A-POL, integer cross-product tests, taxonomy/state-count tests, and A-SIDE remain the specific retained evidence for those areas. These limitations and S3 prerequisites are retained in [remaining-findings.md](remaining-findings.md).

## Registered later-stage deferrals

The 12 registered deferrals remain in force: PRM-MISS, PRM-NCONF, VR-3b, CR-T, VT-3, VT-4, VT-5b, VT-5d, CP-1, CP-2, CP-3 and CP-4. They are S3/S4/S5 requirements at their registered boundaries and are not S2 failures. No later-stage receipt or artifact compatibility evidence was required or sought.

## Integrity and worktree

The registered protocol commit is an ancestor of the pinned implementation, and the frozen S1 protocol directory has no diff against the pinned implementation. Existing worktree deletions are confined to four Package C synthetic evidence files and predate this audit; they were preserved. Audit deliverable files are limited to this `delta-audit-001/` directory.

## Recommended disposition

**Keep S2 open; do not close S2 and do not authorize S3.** Record this package as `DELTA_AUDIT_READY_FOR_REVIEW`. Resolve the SM-16 S2 evidence gap with the single targeted unequal-verdict fixture, then obtain the required owner review for any later closure decision. This audit itself neither closes S2 nor authorizes S3.
