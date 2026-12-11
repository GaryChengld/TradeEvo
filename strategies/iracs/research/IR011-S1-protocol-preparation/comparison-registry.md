# IRACS-SEQDECISION-0.1 comparison registry and verdict rules (PROPOSED)

Estimands are the date-level quantities of [protocol section 8](protocol.md#8-date-level-estimands-sd-est). Values come from the [parameter register](parameter-register.md). Statistical computation is in the [statistical method](statistical-method.md).

## 1. Why two comparison types

SafeEntryYield is non-decreasing in the number of entries. A stricter gate, a persistence rule, an evolution rule or any risk filter applied to an always-trade baseline can only lower safe entries relative to its parent, so a pure "safe yield must rise" test would fail them by construction, while a pure "unsafe must fall" test would reward abstention. The registry therefore fixes the comparison type per comparison before outcomes:

- **Type I (improvement)**: two alternatives of the same structure (same policy family and gate, different predictor). Safe entries must rise by a margin while unsafe entries are not allowed to rise materially.
- **Type F (filter)**: policy A is a stricter, delayed or conditioned version of comparator B, or B is an unconditional baseline. Unsafe entries must fall by a margin while safe entries may fall by at most a bound.

Both types use two separate conditions, not a weighted score. Abstention alone never passes: in Type I it earns no safe yield; in Type F the safe-loss bound limits how much can be given up. Coverage floors apply to both. Conditional risk-breach rate and TradeCoverage are always reported separately.

## 2. Primary family (m = 4, Bonferroni, per-comparison one-sided tail 1/80)

Population: full registered calendar. Block 5, 10,000 draws.

| ID | Comparison (A vs B) | Type | Question |
|---|---|---|---|
| PCMP1 | V03 (P2, R0, AD1) vs V11 (P2, REF-ALL, AD1) | I | Does R0 beat the long-history REF-ALL inside the same first-admissible policy? |
| PCMP2 | V06 (P2, R0, NS2) vs V03 (P2, R0, AD1) | F | Incremental value of NSLR beyond ADR. |
| PCMP3 | V17 (P3 k=2, R0, AD1) vs V03 | F | Incremental value of persistence. |
| PCMP4 | V21 (P4U, R0, AD1) vs V03 | F | Incremental value of bounded risk evolution (underlying-forecast non-deterioration). |

Designated variants may be replaced at policy freeze only as stated in the [variant registry](variant-registry.md).

## 3. Secondary comparisons (no multiplicity claim; descriptive two-sided 95% intervals; labelled SECONDARY)

| ID | Comparison | Type |
|---|---|---|
| SCMP1 | V03 vs V01 (gating value versus 10:00 fixed entry) | F |
| SCMP2 | V06 vs V01 | F |
| SCMP3 | V03 vs V02 (11:00 fixed entry) | F |
| SCMP4 | V03 vs V07 (R0 vs REF) | I |
| SCMP5 | V06 vs V14 (R0 vs REF-ALL, NS2) | I |
| SCMP6 | V04 vs V03 (AD2 vs AD1) | F |
| SCMP7 | V05 vs V03 (NS1 vs AD1) | F |
| SCMP8 | V18 vs V03; V19 vs V06; V22 vs V06 (persistence and evolution on other gates) | F |
| SCMP9 | V23 vs V03; V24 vs V06; V25 vs V06 | F |
| SCMP10 | V15 vs V03; V16 vs V06 (C2 versus C1) | I (two-sided, side-neutral check) |
| SCMP11 | V03 and V06 side-restricted runs (PCS-only, CCS-only) versus the corresponding P1 side-restricted run | F; exploratory side evidence |
| SCMP12 | Block-10 sensitivity of every primary comparison | same as primary |
| SCMP13 | Supported-population and common-population versions of every primary comparison | same as primary |
| SCMP14 | Period splits (by calendar month) | descriptive only, no verdict |

Everything else is EXPLORATORY with no claim. Side-restricted and period results never support a side preference or a side-specific trading rule (Package C PCS/CCS differences remain exploratory).

## 4. Floors and guards (evaluated before any verdict)

For a primary comparison all of the following must hold, otherwise the verdict is INCONCLUSIVE with the named reason:

| Check | Rule | Reason |
|---|---|---|
| Coverage | TradeCoverage of A >= PRM-COV = 0.15; the same for B unless B is P0 or P1 | `INSUFFICIENT_SUPPORT` |
| Discordant dates | dates where the two policy records differ >= PRM-DISC = 15 | `INSUFFICIENT_SUPPORT` |
| SAFE entries | SAFE entered dates of A >= PRM-SAFEN = 10 | `INSUFFICIENT_SUPPORT` |
| Unknown share | UNKNOWN entered dates / entered dates <= PRM-UNK = 0.10 for A and B | `UNKNOWN_OUTCOME_SENSITIVITY` |
| Guard | PRM-GUARD ADEQUATE for each predictor in A and B, both sides | `GUARD` |
| Degenerate draws | share of draws with a zero denominator or undefined statistic <= PRM-DEG = 0.01 | `DEGENERATE` |
| Side-restricted analyses | entered dates per side >= PRM-SIDEN = 12 | `INSUFFICIENT_SUPPORT` |

Failed checks are evaluated in the order of the table; the first failing reason is the primary reason and all failures are listed.

## 5. Verdict rules

Notation: `LB(.)` and `UB(.)` are the one-sided order-statistic bounds at tail 1/80 (primary) from the bootstrap distribution of the named statistic. `dSEY_adv`, `dUEY_adv` use the adverse treatment of unknown outcomes and `dSEY_fav`, `dUEY_fav` the favourable treatment ([protocol SD-EST-5](protocol.md#8-date-level-estimands-sd-est)).

**Type I.**
- PASS iff floors and guards pass, `LB(dSEY_adv) > +0.02` (PRM-DS) and `UB(dUEY_adv) <= +0.01` (PRM-NU).
- FAIL iff `UB(dSEY_fav) < +0.02` or `LB(dUEY_fav) > +0.01`.
- Otherwise INCONCLUSIVE: reason `UNKNOWN_OUTCOME_SENSITIVITY` if both PASS conditions would hold under the favourable treatment but not the adverse one; otherwise `PRECISION`.

**Type F.**
- PASS iff floors and guards pass, `UB(dUEY_adv) <= -0.02` (PRM-DU) and `LB(dSEY_adv) >= -0.03` (PRM-ES).
- FAIL iff `LB(dUEY_fav) > -0.02` or `UB(dSEY_fav) < -0.03`.
- Otherwise INCONCLUSIVE with the same reason rule.

The two PASS conditions form an intersection test at the same per-comparison tail, so no further multiplicity adjustment is needed inside a comparison. A verdict on the primary family is reported per comparison; there is no combined family verdict. INCONCLUSIVE is never converted by extra exploration.

**Tier labelling.** On the 148 existing dates all verdicts are labelled EXPLORATORY (for example `EXPLORATORY PASS`) and carry the line EXPLORATORY - NOT CONFIRMED. Only the prospective confirmation produces unlabelled-by-exploration verdicts, and a confirmation PASS speaks only about the frozen policy on those sessions (not predictor choice, DELAY5, configuration robustness or production readiness).

## 6. Reporting set for every comparison

TradeCoverage, SEY, UEY, unknown yield and their bounds for both policies; paired differences with adverse and favourable intervals; conditional risk-breach rate with bounds; entry-clock distribution; same-clock conflict count (C1 waits) per variant; taxonomy state counts; evolution diagnostics and attribution tables for P4; NSLR change classes; NON-EXECUTABLE hindsight section; support floors outcome; preflight and receipt identities.
