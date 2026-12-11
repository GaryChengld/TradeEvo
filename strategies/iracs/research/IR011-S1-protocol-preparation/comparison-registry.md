# IRACS-SEQDECISION-0.1 comparison registry and verdict rules (REGISTERED revision 1)

Estimands are the date-level quantities of [protocol section 8](protocol.md#8-date-level-estimands-sd-est). Values come from the [parameter register](parameter-register.md). Computation is in the [statistical method](statistical-method.md). Revision 1 follows the owner's CONDITIONAL ACCEPT of `15c9cb9e26a7f7348af49df4ce0648fd6c1fc88a`; see the [revision record](revision-record.md).

## 1. Two prospectively assigned comparison types

Type I and Type F are **distinct, prospectively assigned research objectives**. They are not mathematical consequences of filtering. A sequential policy can change the entry clock, the selected side and the trade outcome, and a conflict rule can make a stricter predicate enter earlier (for example by removing a same-clock conflict that a looser predicate would wait on). Any policy pair can therefore move SafeEntryYield and UnsafeEntryYield in either direction, and the registry makes no claim about which direction occurs.

- **Type I (improvement objective)**: the research question is whether A delivers more safe entries than B without materially more unsafe entries.
- **Type F (filter objective)**: the research question is whether A, a risk-conditioned, stricter or delayed version of B (or B an unconditional baseline), delivers materially fewer unsafe entries while giving up at most a bounded amount of safe entries.

The type of every comparison is fixed in this registry before outcomes, is part of the core protocol hash, and **cannot be switched after any outcome access**. Both safe and unsafe yield changes, TradeCoverage and the conditional risk-breach rate are reported for every comparison regardless of type. Two separate conditions, never a weighted score, define each objective; abstention alone cannot pass Type I (it earns no safe yield) and is limited in Type F by the safe-loss bound.

The margins below (+0.02, +0.01, -0.02, 0.03) are **exploratory design hypotheses** about what is a practically noticeable change in yield per calendar date. They are not economically optimal values, were not derived from outcomes or economics, and say nothing about profitability.

## 2. Primary family (m = 5, Bonferroni)

Population: full registered ordered calendar (primary analysis). Block 5, 10,000 draws. Family level 0.05 one-sided; per-comparison tail **1/100** for PASS conditions.

| ID | Comparison (A vs B) | Type | Question |
|---|---|---|---|
| PCMP1 | V03 (P2, R0, AD1) vs V11 (P2, REF-ALL, AD1) | I | Does R0 beat the long-history REF-ALL inside the same first-admissible policy? |
| PCMP2 | V06 (P2, R0, NS2) vs V03 | F | Incremental value of NSLR beyond ADR. |
| PCMP3 | V17 (P3 k=2, R0, AD1) vs V03 | F | Incremental value of persistence. |
| PCMP4 | V21 (P4U, R0, AD1) vs V03 | F | Incremental value of bounded risk evolution. |
| PCMP5 | V03 vs V01 (P1 fixed clock 10:00) | F | Risk-based entry versus fixed-clock entry. |

PCMP5 was promoted from the secondary list. The family therefore addresses: risk-based versus fixed-clock entry (PCMP5), R0 versus REF-ALL (PCMP1), NSLR increment (PCMP2), persistence increment (PCMP3), risk-evolution increment (PCMP4). Designated variants may be replaced at policy freeze only as the [variant registry](variant-registry.md) states.

### 2.1 Operational availability versus risk-based decision quality

A full-calendar comparison combines two things: **operational availability** (a risk-based policy cannot trade on dates where its predictor has no causal input availability, for example April-June, whereas P1 needs only valid geometry) and **risk-based decision quality** (what the policy does when it can decide). The primary full-calendar result is the combined effect and is labelled as such. For every primary comparison a **common-support secondary analysis** (dates on which every compared policy's predictor has causal input availability, determined outcome-free in S3) is mandatory and reported beside the primary, with an availability decomposition: number and share of dates unsupported for A, the coverage and yields on those dates, and the same quantities on the common-support dates. The common-support analysis is secondary and is not a substitute for the primary family. No claim of decision quality is made from the full-calendar result alone.

## 3. Secondary comparisons (no confirmatory claim; descriptive two-sided 95% intervals; labelled SECONDARY)

| ID | Comparison | Type |
|---|---|---|
| SCMP1 | (promoted to PCMP5) | - |
| SCMP2 | V06 vs V01 | F |
| SCMP3 | V03 vs V02 (11:00 fixed entry) | F |
| SCMP4 | V03 vs V07 (R0 vs REF) | I |
| SCMP5 | V06 vs V14 (R0 vs REF-ALL, NS2) | I |
| SCMP6 | V04 vs V03 (AD2 vs AD1) | F |
| SCMP7 | V05 vs V03 (NS1 vs AD1) | F |
| SCMP8 | V18 vs V03; V19 vs V06; V22 vs V06 | F |
| SCMP9 | V23 vs V03; V24 vs V06; V25 vs V06 | F |
| SCMP10 | V15 vs V03; V16 vs V06 (C2 versus C1) | I (two-sided, side-neutral check) |
| SCMP11 | V03 and V06 side-restricted runs versus the corresponding P1 side-restricted run | F; exploratory side evidence |
| SCMP12 | Block-10 sensitivity of every primary comparison | same as primary |
| SCMP13 | Common-support and supported-population versions of every primary comparison, with the section 2.1 decomposition | same as primary |
| SCMP14 | Period splits (by calendar month) | descriptive only, no verdict |

Everything else is EXPLORATORY with no claim. Side-restricted and period results never support a side preference or a side-specific rule.

## 4. Floors and guards (evaluated before any verdict)

| Check | Rule | Reason |
|---|---|---|
| Coverage | TradeCoverage of A >= PRM-COV = 0.15; the same for B unless B is P0 or P1 | `INSUFFICIENT_SUPPORT` |
| Decision-discordant dates | dates where the two policies' **decision records** (action, clock, side) differ >= PRM-DISC = 15 | `INSUFFICIENT_SUPPORT` |
| Outcome-discordant dates | dates where the two policies' **outcome class vectors** differ, that is `(S_A, U_A, K_A) != (S_B, U_B, K_B)`, >= PRM-ODISC = 10 | `INSUFFICIENT_SUPPORT` |
| SAFE entries | SAFE entered dates of A >= PRM-SAFEN = 10 | `INSUFFICIENT_SUPPORT` |
| Unknown share | UNKNOWN entered dates / entered dates <= PRM-UNK = 0.10 for A and B | `UNKNOWN_OUTCOME_SENSITIVITY` |
| Guard | each predictor in A and B has a guard status ADEQUATE for all eight side x horizon cells, from the exact source in the parameter register; UNRESOLVED or NOT_RECORDED is not ADEQUATE | `GUARD` |
| Undefined statistic | any registered draw has an undefined required statistic | `DEGENERATE` |
| Side-restricted analyses | entered dates per side >= PRM-SIDEN = 12 | `INSUFFICIENT_SUPPORT` |

A decision difference does not by itself supply outcome information: two different entries can have identical outcome classes. Decision-discordant dates are known outcome-free in S3. Outcome-discordant dates are known only at scoring. Failed checks are evaluated in the order of the table; the first failing reason is primary and all failures are listed.

## 5. Verdict rules and multiplicity structure

Notation: `LB_t(.)` and `UB_t(.)` are one-sided order-statistic bounds at tail `t` from the full set of B registered draws. `dSEY_adv`, `dUEY_adv` use the adverse treatment of unknown outcomes and `dSEY_fav`, `dUEY_fav` the favourable treatment ([protocol SD-EST-5](protocol.md#8-date-level-estimands-sd-est)).

**Type I.**
- PASS iff floors and guards pass, `LB_{1/100}(dSEY_adv) > +0.02` (PRM-DS) **and** `UB_{1/100}(dUEY_adv) <= +0.01` (PRM-NU).
- FAIL iff `UB_{1/200}(dSEY_fav) < +0.02` **or** `LB_{1/200}(dUEY_fav) > +0.01`.

**Type F.**
- PASS iff floors and guards pass, `UB_{1/100}(dUEY_adv) <= -0.02` (PRM-DU) **and** `LB_{1/100}(dSEY_adv) >= -0.03` (PRM-ES).
- FAIL iff `LB_{1/200}(dUEY_fav) > -0.02` **or** `UB_{1/200}(dSEY_fav) < -0.03`.

**Otherwise INCONCLUSIVE**, reason `UNKNOWN_OUTCOME_SENSITIVITY` if both PASS conditions would hold under the favourable treatment but not the adverse one; otherwise `PRECISION`. Floors, guards and undefined statistics give their own reasons and precede this.

### 5.1 Multiplicity control: PASS versus FAIL

- **PASS is an intersection test.** The two conditions are two one-sided tests at the same per-comparison tail 1/100; declaring PASS requires both, so the chance of a false PASS for one comparison is at most 1/100, and by Bonferroni over the m = 5 primary comparisons the familywise chance of at least one false PASS is at most 0.05. No further adjustment is needed inside a comparison.
- **FAIL is a union test.** Declaring FAIL requires only one of two conditions, so two tests are in play per comparison. To keep the familywise chance of at least one false FAIL at most 0.05 the FAIL conditions use the tail **1/200** each (two per comparison x five comparisons = ten tests, 10 x 1/200 = 0.05). Using 1/100 would bound the false-FAIL chance only at 0.10; that alternative is an owner decision (F-03).
- PASS and FAIL cannot both hold, because the favourable-treatment draw values dominate the adverse ones draw by draw and the upper rank exceeds the lower rank. Neither is declared when floors, guards or required statistics fail.
- There is no combined family verdict. Secondary and exploratory results carry no multiplicity claim.

### 5.2 Order-statistic ranks (B = 10,000)

| Tail | Lower bound rank | Upper bound rank |
|---|---|---|
| 1/100 (PASS) | `ceil(10,001/100) = 101` | `10,001 - 101 = 9,900` |
| 1/200 (FAIL) | `ceil(10,001/200) = 51` | `10,001 - 51 = 9,950` |
| 0.025 (secondary two-sided 95%) | `ceil(250.025) = 251` | `9,750` |

Ranks are 1-based over the sorted draw values; no draw is excluded.

## 6. Tier labelling

On the 148 existing dates all verdicts are labelled EXPLORATORY (for example `EXPLORATORY PASS`) and carry the line EXPLORATORY - NOT CONFIRMED. Only the prospective confirmation produces confirmatory verdicts, and a confirmation PASS speaks only about the frozen policy on those sessions (not predictor choice, DELAY5, configuration robustness or production readiness).

## 7. Reporting set for every comparison

TradeCoverage, SEY, UEY and unknown yield with bounds for both policies; **both** paired yield changes with adverse and favourable intervals; conditional risk-breach rate with bounds (or UNDEFINED); entry-clock distribution; same-clock conflict (C1 wait) counts; taxonomy state counts; decision-discordant and outcome-discordant counts; availability decomposition (section 2.1); evolution diagnostics and attribution tables for P4; NSLR path-identity classes; NON-EXECUTABLE hindsight section; floors, guard statuses with sources, preflight and receipt identities.
