# IR011-S1 decisions requiring final owner approval

Nothing below is approved. Approving the protocol means a separate owner act that registers `IRACS-SEQDECISION-0.1` (computing `protocol_core_hash`) and authorizes no further stage by itself.

| ID | Decision | Proposed | Where |
|---|---|---|---|
| F-01 | Admission gate definitions | AD1, AD2 (ADR-only); NS1 = AD1 and J >= ceil(0.80 n), NS2 = AD1 and J >= ceil(0.90 n) | [protocol SD-GATE](protocol.md#3-admission-gates-sd-gate), PRM-AD2, PRM-RHO1, PRM-RHO2 |
| F-02 | Variant registry and cap | 26 variants; designated primaries V03, V06, V11, V17, V21 | [variant registry](variant-registry.md) |
| F-03 | Primary family and comparison types | PCMP1 Type I; PCMP2-PCMP4 Type F; m = 4, tail 1/80. Gating-versus-P1 comparisons are secondary because a safe-yield improvement over an always-trade baseline is impossible by construction | [comparison registry](comparison-registry.md) |
| F-04 | Margins | Type I: +0.02 safe gain, +0.01 unsafe non-inferiority. Type F: -0.02 unsafe reduction, 0.03 maximum safe loss | PRM-DS, PRM-NU, PRM-DU, PRM-ES |
| F-05 | Support floors and guards | Coverage 0.15; discordant dates 15; SAFE entered 10; unknown share 0.10; degenerate draws 1%; side floor 12; predictor guard ADEQUATE | PRM-COV, PRM-DISC, PRM-SAFEN, PRM-UNK, PRM-DEG, PRM-SIDEN, PRM-GUARD |
| F-06 | Conflict handling | C1 default; C2 sensitivity with the SHA-256 tie-break rule; fixed side priority and cross-side ranking not registered | protocol SD-CON |
| F-07 | Risk evolution | One-clock lookback; descriptors U, A, N; sign-only comparisons with explicit zero handling; no thresholds; diagnostics stored but not gated | protocol SD-EVO |
| F-08 | Persistence | k = 2 and 3 | PRM-K |
| F-09 | Resampling | `IRACS-JDMB-1`: non-circular moving blocks over the ordered calendar, counter-based SHA-256 index generation, truncation to N, block 5 primary and 10 sensitivity, 10,000 draws, order-statistic ranks 126 and 9,875 | [statistical method](statistical-method.md) |
| F-10 | Verdict rules | Adverse and favourable unknown treatments; PASS, FAIL, INCONCLUSIVE with named reasons | comparison registry section 5 |
| F-11 | Confirmation plan | Freeze document; 120 sessions after freeze; single analysis; no interim outcome access; no extension; `CONFIRMATION_PENDING` | [confirmation plan](confirmation-plan.md) |
| F-12 | Structural versus scientific authority | Two receipt classes; structural receipts can never authorize scoring | [verification](verification-and-traceability.md) section 3 |
| F-13 | S3-informed amendment window | One amendment, limited to PRM-COV and primary-variant designation, using outcome-free S3 only | PRM-AMEND |
| F-14 | Hindsight diagnostic content | Missed-opportunity counts and earliest SAFE clock, NON-EXECUTABLE section | protocol SD-HIND |
| F-15 | Exact decimal quantile dependency | If exact `Q(p,h)` is not available, P4U and P4A are marked NOT_EVALUABLE and not approximated | protocol SD-STA-1 |
| F-16 | Final registration | Approve, amend or reject the protocol; authorize S2 (synthetic implementation) separately | all |

## Unchanged owner directions applied

D-S1 to D-S18 from the S0 acceptance are applied as stated; none of them is reopened.

## Not decided here

Minimum credit, premium deviation, economic viability and anything in IR012-IR014; side priority; cross-side comparability; P5 and P6; R1 and R2; DELAY5 and configuration robustness.
