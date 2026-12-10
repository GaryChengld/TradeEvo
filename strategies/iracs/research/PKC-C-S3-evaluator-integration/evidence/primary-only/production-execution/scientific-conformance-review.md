# C-S4 PRIMARY scientific and protocol conformance review

**Review status:** bounded, read-only review of the existing sealed result. No outcomes were rescored and no bootstrap intervals were recomputed.

## Reviewed identities

- Result commit: `55f1891f178faa0146e147c31897b9838c84d044`
- Execution commit: `9ffaab66f0a7013ddb9bd606a61e08f543642025`
- Result identity: `820019f2c2c6fd38626294e4fb658c7cc0c37df9b455858c9d16b769f161dbce`
- Final seal: `c00bf03e24b12b02387dd8b708fe5d54721907bff2c82340010e11a887a37850`
- Existing separate-process seal verification: PASS; synthetic-only flag is false.
- Source report: `research-report.md` in this publication directory. Its sealed values and verdicts are unchanged.

## Bootstrap protocol conformance

**Verdict: NONCONFORMANT; no explicit pre-scoring owner approval for the executed shared-stream method was found.**

Amendment 002 (`strategies/iracs/research/PKC-package-c-research-design/amendment-002.md`) states that a combined side estimand is formed by estimating each side on its own eligible dates, averaging the side estimates equally, and bootstrapping the side date series independently using each side's frozen identity before averaging within each draw.

The executed implementation (`strategies/iracs/src/python/iracs/package_c.py`, `paired_two_side_relative_pinball` and `paired_two_side_brier`, introduced in commit `f699756da52c8eb50e43ae92f90f8613d30a3f79`) instead draws one block stream over the union date calendar, then applies the same date multiplicities to PCS and CCS where each side has support. The point estimate remains the equal-side average; the discrepancy is in the resampling/inference procedure.

Amendment 003 (`strategies/iracs/research/PKC-package-c-research-design/amendment-003-primary-only.md`), committed in `f91627ca88af3d0c8ba754686b25f5c08168f709`, records owner authorization of Option C. It expressly says that it changes condition scope and deferral reporting only and does not change inference; it asks to preserve paired cross-side dependence, but it does not identify or authorize replacing Amendment 002's independent side-specific bootstrap streams with a single shared union-date stream. The research index also records the earlier cross-side-dependence direction as “Planned only” and says no implementation or historical execution was authorized. No separate decision, amendment, receipt, or commit authorizing the shared stream before scoring was identified.

Accordingly, the published bootstrap intervals and resulting PC verdicts are preserved as executed, but the combined-estimand inference is not certified as conforming to the frozen Amendment 002 procedure. This finding is not retroactive approval and does not assert that the shared-stream estimate is numerically biased.

## Sealed scientific results

All ADR and Brier estimates below are the sealed equal-side point estimates and side components. Intervals and verdicts are copied from the sealed report and are not recalculated.

| Endpoint | Side-specific point estimates | Combined estimate and sealed interval | Sealed verdict and recorded reason |
| --- | --- | --- | --- |
| PC1, ADR vs REF | PCS 0.0453335602; CCS 0.1068537499 | 0.0760936550; [0.0396134571, 0.1178275961] | PASS; no recorded reasons. Both official P90 guards PASS. |
| PC2, ADR vs REF-ALL | PCS 0.0185171860; CCS 0.0689705154 | 0.0437438507; [-0.0043710034, 0.0978819237] | INCONCLUSIVE; `GUARD_OR_PRECISION`. Both official P90 guards PASS. |
| PC3, NSLR/Brier vs REF | PCS 0.0711005307; CCS 0.0586984960 | 0.0648995134; [0.0168059301, 0.1764513546] | INCONCLUSIVE; PCS false-event support is 13 dates, below the frozen floor of 15. CCS has 28 false-event dates. |
| PC4, NSLR/Brier vs REF-ALL | PCS 0.0375231956; CCS 0.0502320026 | 0.0438775991; [-0.0159607011, 0.2030756724] | INCONCLUSIVE; the interval includes zero and PCS false-event support is 13 dates, below the frozen floor of 15. CCS has 28 false-event dates. |

### NSLR calibration and discrimination

Calibration-in-large is `mean(NSLR) - observed pass rate`; AUC differences below are `R0 - reference`, as stored. Per-model diagnostics use each model's own eligible candidate population, not the common PC3/PC4 comparison population.

| Side | Model | Calibration-in-large (sealed 95% interval) | Calibration disposition | AUC (sealed interval) | Discrimination disposition |
| --- | --- | --- | --- | --- | --- |
| PCS | R0 | -0.01785146 [-0.04465051, 0.01518538] | INCONCLUSIVE / ADEQUATE | 0.37538859 [0.24712865, 0.46592296] | INCONCLUSIVE (event support floor) |
| PCS | REF | -0.02229938 [-0.05821614, 0.02051967] | ASSESSABLE / INCONCLUSIVE | 0.54543679 [0.41554223, 0.64928250] | NOT_DEMONSTRATED |
| PCS | REF-ALL | -0.04722325 [-0.08336315, -0.01039589] | ASSESSABLE / INCONCLUSIVE | 0.59915685 [0.52469160, 0.66993040] | DISCRIMINATION_SUPPORTED |
| CCS | R0 | 0.00784357 [-0.02912559, 0.03682430] | ASSESSABLE / ADEQUATE | 0.58171595 [0.50640821, 0.67595570] | DISCRIMINATION_SUPPORTED |
| CCS | REF | -0.02864902 [-0.06965865, 0.00793304] | ASSESSABLE / INCONCLUSIVE | 0.49483198 [0.39093474, 0.58463215] | NOT_DEMONSTRATED |
| CCS | REF-ALL | -0.04381384 [-0.08416830, -0.01223803] | ASSESSABLE / INCONCLUSIVE | 0.47989008 [0.34836776, 0.59037034] | NOT_DEMONSTRATED |

Paired AUC differences (`R0 - reference`) are descriptive and have no inferential interval in this output:

| Side | Comparison | Difference | Estimable paired dates |
| --- | --- | ---: | ---: |
| PCS | R0 - REF | -0.14067810 | 14 |
| PCS | R0 - REF-ALL | -0.21255478 | 14 |
| CCS | R0 - REF | 0.10757835 | 28 |
| CCS | R0 - REF-ALL | 0.09452672 | 28 |

The limited paired AUC date counts reflect dates where both per-date AUCs were estimable. They should not be read as the broader NSLR calibration or PC comparison support counts.

### Model-specific and common populations

- The NSLR calibration/reliability/discrimination records are model-specific. On each side, complete outcomes were 1,543 for R0 and 1,926 for each of REF and REF-ALL; diagnostic date counts were 79 for R0 and 84 for each reference. Candidate-row counts include unknown outcomes: reliability counts sum to 1,549 for R0 and 1,934 for each reference.
- PC1/PC2 common G4/G5 comparison support is 1,535 rows over 76 dates per side. PC3/PC4 use a common 76-date G4/G5 comparison support per side; their model-specific calibration diagnostics must not be mistaken for that comparison population. PCS has 13 false-event dates versus the 15-date floor, while CCS has 28.
- In the reliability tables, no PCS model placed any records below probability 0.70; CCS had only 3 REF records in [0.50, 0.70) and none below 0.50 for the other models. Across all side/model combinations, most forecasts were at or above 0.85, with substantial mass at or above 0.95. The high probability concentration is descriptive and makes calibration and support limitations material; it does not define a new threshold or trading rule.
- DELAY5 and Package C configuration robustness remain `NOT_ASSESSABLE`. Within-PRIMARY sensitivity labels do not establish cross-configuration robustness.

## Implications for subsequent research design

This result may inform descriptive planning only. Its combined bootstrap intervals should not be presented as confirmation under the Amendment 002 inference rule. Before any future IR011 outcomes are accessed, the protocol should explicitly specify whether the inferential target is independent side-specific resampling or cross-side paired resampling, state the exact date support and stream identity rules, and reconcile that choice with the equal-side estimand. Any change to the frozen Package C method requires prospective owner approval; this review grants none. No IR011 work was started.

## Owner decisions required

1. Decide whether to close C-S4 PRIMARY with the result and verdicts preserved but the combined bootstrap inference formally recorded as nonconformant, or keep final closure pending a separately authorized resolution. This review does not amend or replace the result.
2. Before IR011 outcome access, approve a prospective resampling protocol and its exact implementation identity. No retroactive approval of the C-S4 shared-stream method is requested or recorded here.
