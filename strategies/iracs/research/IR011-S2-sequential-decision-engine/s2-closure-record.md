# IR011-S2 Formal Closure Record

Status: **IR011-S2 CLOSED** (2026-12-11), by owner decision. S3 is not authorized and requires separate owner authorization.

## Identities

| Item | Value |
|---|---|
| Accepted implementation commit | `4ebc55d0fcbe89be306d6f04b58e2e9b845d57de` |
| Evidence commit (delta audit 001 and SM-16 supplement) | `458271d60958371b63e080908a1331b453970bb2` |
| Registered protocol | IRACS-SEQDECISION-0.1 revision 1, commit `75bf96dd2ed1afecad98c55992ed4686c6cefa3a` |
| Protocol core hash | `0f48fa7a496667fcf26f04c3e6a4328f3d8bb9d137ffea77e10f104f20818967` |
| Branch | `strategy/iracs` |

## Owner acceptance decisions

- The final S2 review, Delta Audit 001 and the SM-16 verification are accepted.
- SV-01 through SV-23 are accepted as CONFORMANT for the S2 synthetic implementation.
- The resolution of all seven previously NONCONFORMANT requirements is accepted.
- SD-SCO-3 is accepted as CONFORMANT (verified independently by Delta Audit 001).
- SM-16 is accepted as CONFORMANT within the documented bounded verification scope and limitations.
- The designed SM-16 fixture is branch-coverage evidence, not scientific performance evidence.
- Owner clarifications and frozen-text limitations are accepted: the PRM-GATE dangling reference; PRM-SAFEN following the A-side floor in the comparison registry; the SD-GATE-6 non-redundancy statement limited to its registered n=30 example.

## Final clause dispositions

| Disposition | Units |
|---|---|
| CONFORMANT | 162 |
| PARTIALLY_VERIFIED | 6 |
| NONCONFORMANT | 0 |
| UNVERIFIED | 1 |
| DEFERRED | 12 |
| **Total** | **181** |

Derivation: Repair 002-B totals (160 / 8 / 0 / 1 / 12) with SD-SCO-3 and SM-16 each moving from PARTIALLY_VERIFIED to CONFORMANT (`delta-audit-001/sm16-verification/clause-matrix-supplement.json`). No other unit was upgraded, and none is upgraded without supporting evidence.

## Accepted verification limitations (SM-16)

1. One comparison (PCMP5, Type F) and one direction (PASS versus INCONCLUSIVE) ran end to end; other directions and Type I rest on the delta audit's expression probe.
2. Non-PCMP5 comparisons were not run in the bounded run.
3. The independent verifier does not recompute policy decisions from predictor states (Audit 001 probe A-POL is that evidence).
4. The fixture is designed and says nothing about how often real data would show block sensitivity.

## Remaining later-stage requirements (not waived)

- SD-SCO-2, SM-19, VT-2 and VT-5a stay open.
- PRM-GATE stays UNVERIFIED (no such parameter unit exists in the frozen register).
- All 12 registered deferrals are preserved.
- The S4 traceability and independent-verification completeness requirements remain binding. S2 closure does not waive them.

## S3 prerequisites (carried forward)

- Real-artifact identity and lineage checks.
- Exact-decimal quantile availability.
- Historical schema compatibility.
- REF per-cell guard UNRESOLVED; REF-ALL guard NOT_RECORDED.
- Structural inspection and census receipts.
- Outcome-free production preflight.
- All Package C scientific limitations.
- DELAY5 and configuration robustness NOT_ASSESSABLE.

No historical scoring authorization exists.

## Closure boundary

This record closes the S2 synthetic implementation and verification only. Frozen core documents, production implementation, tests and previously published evidence are unchanged. No experiment, test rerun, historical artifact or outcome access, scoring, matching, repricing, backtest or S3 execution was performed for closure.
