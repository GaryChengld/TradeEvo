# Changed-clause dispositions

Source matrix: `repair-002-B/clause-matrix-002-B.json`; baseline: `audit-001/clause-audit-matrix.json`. The 34 changed units and their implementation/evidence bases follow. The disposition was accepted after inspecting the cited repair reports/tests and independent verifier evidence; Audit 001 evidence is retained where the affected rule did not change.

| Clause | Audit 001 | Delta | Basis |
|---|---|---|---|
| PCMP4 | PARTIALLY_VERIFIED | CONFORMANT | R3 and the small structural `NOT_EVALUABLE` and main evaluable end-to-end fixtures; independent verifier covers both. |
| PRM-GUARD | PARTIALLY_VERIFIED | CONFORMANT | R6 fixes required status to ADEQUATE; verifier recomputes registered statuses and rejects upgrades. |
| PRM-SIDEN | PARTIALLY_VERIFIED | CONFORMANT | Independent floor recomputation across support fixtures, including passing and failing side-entry cases. |
| SCMP11 | PARTIALLY_VERIFIED | CONFORMANT | R8 source stream mapping/reuse; verifier checks source identity, side restriction and source index sequences; Audit 001 A-SIDE retained for decision restriction. |
| SCMP13 | PARTIALLY_VERIFIED | CONFORMANT | Verifier derives support populations from sealed flags, cross-checks flags against outcome-free inputs, recomputes all 15 populations. |
| SCMP14 | PARTIALLY_VERIFIED | CONFORMANT | Two- and three-month fixtures; inventory derives from calendar and monthly masks are recomputed; corruption rejected. |
| SD-EST-10 | PARTIALLY_VERIFIED | CONFORMANT | R3 preserves structural status; independent decomposition/reporting checks, combined effect label and explicit NOT_EVALUABLE reporting. |
| SD-EST-6 | PARTIALLY_VERIFIED | CONFORMANT | Independent support flags from sealed records and outcome-free inputs, including population counts/masks. |
| SD-EVO-1 | NONCONFORMANT | CONFORMANT | R4 exact rational arithmetic; boundary/cross-product tests; no division/logarithm static check (SV-08). |
| SD-EVO-3 | NONCONFORMANT | CONFORMANT | Exact ADR cross-products and descriptor signs; R10 independent integer cross-product checks. |
| SD-EVO-5 | NONCONFORMANT | CONFORMANT | R5 stores all U/A/N diagnostics for each P4 variant and tests recovery positive/negative cases. |
| SD-HASH-2 | PARTIALLY_VERIFIED | CONFORMANT | Verifier recomputes protocol/registration identity and seal; identity mismatch/corruption tests. |
| SD-HIND-1 | PARTIALLY_VERIFIED | CONFORMANT | Verifier recomputes all hindsight variants and non-executable reporting. |
| SD-HIND-2 | PARTIALLY_VERIFIED | CONFORMANT | Verifier checks hindsight diagnostics and result report contents. |
| SD-POL-4 | PARTIALLY_VERIFIED | CONFORMANT | Audit 001 policy differential retained; repair diagnostics are verified by the new result verifier. |
| SD-STA-2 | PARTIALLY_VERIFIED | CONFORMANT | R4 exact arithmetic and recorded exact-boundary tests. |
| SM-11 | PARTIALLY_VERIFIED | CONFORMANT | R8 and independent registered source-stream/source-index checks for V03→PCMP5 and V06→SCMP2. |
| SM-18 | PARTIALLY_VERIFIED | CONFORMANT | R7 byte-level LF convention test and independent identity recomputation. |
| SM-20 | NONCONFORMANT | CONFORMANT | R7 fail-closed expected stream registry; verifier recomputes every stream identity and rejects mismatch. |
| SM-21 | PARTIALLY_VERIFIED | CONFORMANT | Synthetic/confirmatory tier separation tests and result identity verification. |
| CR-2.1 | PARTIALLY_VERIFIED | CONFORMANT | R11 label/reporting; verifier independently checks reporting sections and rejects corruption. |
| CR-F6 | PARTIALLY_VERIFIED | CONFORMANT | R6 validates/fixes ADEQUATE guard requirement; retained guard evidence and verifier recomputation. |
| CR-F8 | PARTIALLY_VERIFIED | CONFORMANT | Verifier recomputes support floors and guards on all registered comparisons. |
| CR-V5 | NONCONFORMANT | CONFORMANT | R9 uses favourable PASS-tail ranks for UNKNOWN_OUTCOME_SENSITIVITY; focused regression and independent verdict recomputation. |
| CR-R | PARTIALLY_VERIFIED | CONFORMANT | R11 report requirements added and independently recomputed; corruption tests cover report sections. |
| SV-04 | PARTIALLY_VERIFIED | CONFORMANT | R10 independently counts path sets for m and J over 1,200 cases. |
| SV-06 | PARTIALLY_VERIFIED | CONFORMANT | R10 fixed expected tie-break vectors from independent SHA-256 plus verifier rule. |
| SV-08 | PARTIALLY_VERIFIED | CONFORMANT | Exact rational boundary cases, independent integer cross-products and static forbidden arithmetic scan. |
| SV-10 | PARTIALLY_VERIFIED | CONFORMANT | R5 diagnostics for each P4 kind and positive/negative recovery tests. |
| SV-15 | PARTIALLY_VERIFIED | CONFORMANT | Verifier recomputes ranks and interval endpoints; retained independent reference resampler/draw parity. Same-series authorship limitation recorded. |
| SV-17 | NONCONFORMANT | CONFORMANT | R7 and R10 identity mismatch, acyclic layer, amendment invalidation and registry tests. |
| SV-18 | PARTIALLY_VERIFIED | CONFORMANT | R10 traverses import graph and asserts outcome-free policy dependency. |
| SV-19 | PARTIALLY_VERIFIED | CONFORMANT | Repeated small result byte identity plus main decision seal recomputed independently. |
| SV-21 | NONCONFORMANT | CONFORMANT | R9 registered comparison identity/type/primary checks reject overrides; truth-table and override tests. |

### Supplemental delta disposition

`SD-SCO-3` was PARTIALLY_VERIFIED in the repair matrix because the exclusion had no assertion. The new audit probe tests R1 and R2 rejection and two invalid comparison identities. Supplemental delta disposition: **CONFORMANT**. This closes one of the matrix's nine open rows; it does not change the 34 historical disposition changes above.

`SM-16` remains **PARTIALLY_VERIFIED**. The code's unequal-verdict mapping is verified by the audit source-coupled synthetic probe, but no statistical end-to-end fixture has unequal block-5 and block-10 verdicts. No production change is indicated; the smallest evidence addition is one invented fixture with differing block verdicts and an independent flag recomputation.
