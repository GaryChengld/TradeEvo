# IR011-S1 owner decision register

The decision proposals below are preserved as reviewed. The owner explicitly approved F-01 through F-17 and authorized registration plus S2 synthetic implementation and verification under the scope and clarifications in `registration_record.json`. This authorization does not extend to S3 or any historical access or scoring.

| ID | Decision | Proposed | Where |
|---|---|---|---|
| F-01 | Admission gate definitions | AD1, AD2 (ADR-only); NS1 = AD1 and J >= ceil(0.80 n), NS2 = AD1 and J >= ceil(0.90 n) | [protocol SD-GATE](protocol.md#3-admission-gates-sd-gate), PRM-AD2, PRM-RHO1, PRM-RHO2 |
| F-02 | Variant registry and cap | 26 variants; designated primaries V03, V06, V11, V17, V21 | [variant registry](variant-registry.md) |
| F-03 | Primary family, comparison types and error control | m = 5: PCMP1 Type I; PCMP2-PCMP5 Type F; PASS tail 1/100 (intersection), FAIL tail 1/200 (union; alternative 1/100 with familywise false-FAIL 0.10). Types are prospectively assigned objectives, not consequences of filtering, and cannot be switched after outcomes | [comparison registry](comparison-registry.md) |
| F-04 | Margins | Exploratory design hypotheses, not economically optimal: Type I +0.02 safe gain, +0.01 unsafe non-inferiority; Type F -0.02 unsafe reduction, 0.03 maximum safe loss | PRM-DS, PRM-NU, PRM-DU, PRM-ES |
| F-05 | Support floors and guards | Coverage 0.15; decision-discordant 15; outcome-discordant 10; SAFE entered 10; unknown share 0.10; any undefined statistic gives INCONCLUSIVE; side floor 12. Guards use the exact sealed D02 source; REF per-cell and REF-ALL guard statuses are UNRESOLVED / NOT_RECORDED, which makes PCMP1 and SCMP5 INCONCLUSIVE `GUARD` unless the owner supplies a sealed source or amends | PRM-COV, PRM-DISC, PRM-ODISC, PRM-SAFEN, PRM-UNK, PRM-DEG, PRM-SIDEN, PRM-GUARD |
| F-06 | Conflict handling | C1 default; C2 sensitivity with the SHA-256 tie-break rule; fixed side priority and cross-side ranking not registered | protocol SD-CON |
| F-07 | Risk evolution | One-clock lookback; descriptors U, A, N; sign-only comparisons with explicit zero handling; no thresholds; diagnostics stored but not gated | protocol SD-EVO |
| F-08 | Persistence | k = 2 and 3 | PRM-K |
| F-09 | Resampling | `IRACS-JDMB-1`: non-circular moving blocks over the ordered calendar, exact SHA-256 rejection sampling for block starts, truncation to N, block 5 primary and 10 sensitivity, 10,000 draws preserved, ranks 101/9,900 (PASS), 51/9,950 (FAIL), 251/9,750 (secondary) | [statistical method](statistical-method.md) |
| F-10 | Verdict rules | Adverse and favourable unknown treatments; PASS, FAIL, INCONCLUSIVE with named reasons | comparison registry section 5 |
| F-11 | Confirmation plan | Freeze document; 120 sessions after freeze; single analysis; no interim outcome access; no extension; `CONFIRMATION_PENDING` | [confirmation plan](confirmation-plan.md) |
| F-12 | Structural versus scientific authority | Two receipt classes; structural receipts can never authorize scoring | [verification](verification-and-traceability.md) section 3 |
| F-13 | Post-S3 changes | A change to a coverage floor or primary designation is a formal protocol amendment (new core hash, exact old/new values, separate owner approval before scoring); it is not claimed to leave inference unchanged | PRM-AMEND |
| F-14 | Hindsight diagnostic content | Missed-opportunity counts and earliest SAFE clock, NON-EXECUTABLE section | protocol SD-HIND |
| F-15 | Exact decimal quantile dependency | If exact `Q(p,h)` is not available, P4U and P4A are marked NOT_EVALUABLE and not approximated | protocol SD-STA-1 |
| F-16 | Final registration | Approve, amend or reject the protocol; authorize S2 (synthetic implementation) separately | all |
| F-17 | Hash binding | Core documents (protocol, statistical method, variant registry, parameter register, comparison registry, verification requirements, confirmation plan) form `protocol_core_hash`; owner approval is a separate registration record; later layers acyclic | [statistical method SM-19](statistical-method.md#5-stream-identity-and-hash-binding-acyclic) |

## Unchanged owner directions applied

D-S1 to D-S18 from the S0 acceptance are applied as stated; none of them is reopened.

## Not decided here

Minimum credit, premium deviation, economic viability and anything in IR012-IR014; side priority; cross-side comparability; P5 and P6; R1 and R2; DELAY5 and configuration robustness.
