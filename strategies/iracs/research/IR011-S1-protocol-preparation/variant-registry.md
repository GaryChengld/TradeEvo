# IRACS-SEQDECISION-0.1 policy-variant registry (REGISTERED revision 1)

Registered cap: **26 variants**. A variant is added only by amendment before outcome access. Naming: `P<family>-<predictor>-<gate>-<conflict or k>`. Predictors: R0, REF, RALL. Gates: see [protocol SD-GATE](protocol.md#3-admission-gates-sd-gate). Conflict default C1.

| ID | Family | Predictor | Gate | Setting | Role |
|---|---|---|---|---|---|
| V00 | P0 | none | none | never trade | anchor |
| V01 | P1 | none | none | clock 10:00 | primary comparator |
| V02 | P1 | none | none | clock 11:00 | secondary comparator |
| V03 | P2 | R0 | AD1 | C1 | **core; designated primary ADR-only** |
| V04 | P2 | R0 | AD2 | C1 | ADR-only stricter |
| V05 | P2 | R0 | NS1 | C1 | ADR+NSLR baseline |
| V06 | P2 | R0 | NS2 | C1 | **designated primary ADR+NSLR** |
| V07 | P2 | REF | AD1 | C1 | plug-in comparator |
| V08 | P2 | REF | AD2 | C1 | plug-in comparator |
| V09 | P2 | REF | NS1 | C1 | plug-in comparator |
| V10 | P2 | REF | NS2 | C1 | plug-in comparator |
| V11 | P2 | RALL | AD1 | C1 | **primary predictor comparator** |
| V12 | P2 | RALL | AD2 | C1 | plug-in comparator |
| V13 | P2 | RALL | NS1 | C1 | plug-in comparator |
| V14 | P2 | RALL | NS2 | C1 | plug-in comparator |
| V15 | P2 | R0 | AD1 | C2 | conflict sensitivity |
| V16 | P2 | R0 | NS2 | C2 | conflict sensitivity |
| V17 | P3 | R0 | AD1 | k = 2 | **designated primary persistence** |
| V18 | P3 | R0 | AD1 | k = 3 | persistence sensitivity |
| V19 | P3 | R0 | NS2 | k = 2 | persistence on NSLR gate |
| V20 | P3 | R0 | NS2 | k = 3 | persistence on NSLR gate |
| V21 | P4U | R0 | AD1 | U, lookback 1 | **designated primary evolution** |
| V22 | P4U | R0 | NS2 | U, lookback 1 | evolution on NSLR gate |
| V23 | P4A | R0 | AD1 | A, lookback 1 | ADR-evolution variant |
| V24 | P4A | R0 | NS2 | A, lookback 1 | ADR-evolution variant |
| V25 | P4N | R0 | NS2 | N, lookback 1 | NSLR-evolution variant |

26 variants including the anchor V00. P5 (wait-for-improvement) and P6 (deadline-relaxed) are deferred (D-S3), R1 and R2 are excluded (D-S12). Side-restricted runs (PCS-only, CCS-only) are derived secondary analyses of these variants, not extra variants; a side-restricted run forces the other side's admissibility to FALSE and uses the same stored records.

## Selection and freezing

- Designated primary variants (bold) are fixed in this registry before any outcome access and define the primary comparisons.
- The owner may, at the policy freeze for the prospective confirmation (see [confirmation plan](confirmation-plan.md)), replace a designated variant by another registered variant of the same family in the same comparison, recording the reason before the confirmation window opens. A replacement is an exploratory selection and confirmation then tests it on fresh sessions only.
- No variant is selected from confirmation outcomes.

## Provenance of each setting

All gate parameters are in the [parameter register](parameter-register.md). P1 clocks, k and the lookback are GRID_REGISTERED or OWNER_FIXED there. No variant uses a PRIOR_SESSION_LEARNED parameter.
