# IRACS-SEQDECISION-0.1 parameter register (REGISTERED revision 1)

Every value in this revision is owner-approved. Type I and Type F margins remain exploratory design hypotheses, not economically optimal values. No value was derived from outcomes; no historical artifact was opened. Rationale is design reasoning only. Provenance classes follow D-S14: `OWNER_FIXED`, `INHERITED` (already registered in an accepted IRACS record), `GRID_REGISTERED` (finite registered grid, counted as variants), `PRIOR_SESSION_LEARNED` (none used).

| ID | Parameter | Registered value | Provenance | Rationale |
|---|---|---|---|---|
| PRM-CLK | Decision clocks | 24 clocks, 10:00 to 11:55, 5-minute spacing | INHERITED (authorized calendar; D-S13) | Registered window not changed. |
| PRM-RLV | Limit vector a (15/30/60/120) | 0.40, 0.50, 0.80, 1.00 | INHERITED (IRACS-RLV-0.1, owner research hypotheses) | Reuses the registered limits for gates and for the SAFE label, so admission and outcome use one definition. |
| PRM-QLV | Quantile levels p_h | 90, 80, 90, 90 | INHERITED (RLV-0.1) | Same source as the limit vector. |
| PRM-RANK | Quantile rank rule | `(p(n+1)+99)//100` | INHERITED (IRACS-ESTIMATOR-0.2) | Exact integer form already registered. |
| PRM-AD2 | Uniform quantile level for AD2 | 90 at all horizons | GRID_REGISTERED | One stricter ADR-only variant so the ADR-only arm has a baseline and a stricter variant, like the NSLR arm. |
| PRM-RHO1 | NSLR fraction, baseline (NS1) | 0.80 | GRID_REGISTERED | Matches the P80 tolerance already used at 30 minutes; at n = 30 J >= 24, so all four marginal conditions can still bind (IR006 gate analysis). |
| PRM-RHO2 | NSLR fraction, stricter (NS2, designated primary NSLR variant) | 0.90 | GRID_REGISTERED | Tolerates a 10% failure share, the same tail tolerance as the P90 horizons; J >= 27 at n = 30. Fractions of 0.9334 or more (J >= 28) would make AD1 redundant, so 0.90 is the strictest non-redundant choice at n = 30. |
| PRM-P1C | P1 fixed clocks | 10:00 (primary), 11:00 (secondary) | GRID_REGISTERED | 10:00 is the earliest registered clock, the no-waiting baseline; 11:00 is the mid-window point. Two clocks keep the comparator small. |
| PRM-K | P3 persistence run length | 2 and 3 | GRID_REGISTERED | Smallest persistence tests: current plus previous clock (5 minutes), and 10 minutes. Longer runs would remove too many early-session entries. |
| PRM-LB | P4 lookback | exactly 1 clock | OWNER_FIXED (on approval) | Smallest bounded lookback; no free feature search. |
| PRM-TIE | Tie-break seed string | `IRACS-SEQDECISION-0.1\|TIEBREAK\|date\|clock` | OWNER_FIXED (on approval) | Reproducible, side-neutral in expectation, no circular hash dependency. |
| PRM-BLK | Block length | 5 (primary), 10 (sensitivity) | OWNER direction | Owner-proposed; same as Package C precedent. |
| PRM-DRAW | Bootstrap draws | 10,000, all draws preserved | OWNER direction | Owner-proposed. Ranks: 101 and 9,900 (tail 1/100), 51 and 9,950 (tail 1/200), 251 and 9,750 (two-sided 95%). No draw is excluded. |
| PRM-ALPHA | Primary family level and size | 0.05 one-sided, m = 5; PASS tail 1/100; FAIL tail 1/200 | OWNER direction (small Bonferroni family) | Five primary comparisons. PASS is an intersection of two conditions (false-PASS <= 0.05 familywise); FAIL is a union of two conditions, each at 1/200 so ten FAIL tests total 0.05. A FAIL tail of 1/100 (familywise 0.10) is an owner alternative (F-03). |
| PRM-DS | Type I SafeEntryYield margin | +0.02 | OWNER_FIXED (on approval) | Exploratory design hypothesis: two percentage points of dates (about 3 of 148) is the smallest gain that is not a single-date difference. Not economically optimal; no outcome-based effect size was used. |
| PRM-NU | Type I UnsafeEntryYield non-inferiority bound | +0.01 | OWNER_FIXED (on approval) | Exploratory design hypothesis: the policy may add at most 1 percentage point of dates in unsafe entries, half the safe-gain margin. Not economically optimal. |
| PRM-DU | Type F required UnsafeEntryYield reduction | -0.02 | OWNER_FIXED (on approval) | Exploratory design hypothesis: a filter-objective policy must reduce unsafe entries by at least 2 points of dates, the same size as the Type I safe margin. Not economically optimal. |
| PRM-ES | Type F maximum SafeEntryYield loss | 0.03 | OWNER_FIXED (on approval) | Exploratory design hypothesis: safe yield may fall by at most 1.5 times the required unsafe reduction. Two separate constraints, not a weighted score; the ratio is an owner decision. Not economically optimal. |
| PRM-COV | Minimum TradeCoverage (full calendar) | 0.15 | OWNER_FIXED (on approval) | About 22 of 148 dates; avoids vacuous policies while allowing the strict gates. A change after S3 is a formal protocol amendment (PRM-AMEND), using outcome-free S3 results only. |
| PRM-DISC | Minimum decision-discordant dates | 15 | OWNER_FIXED (on approval) | Dates where the two policies' decision records differ. 15 matches the Package C false-event floor magnitude. A decision difference is not outcome information; the outcome-discordant floor is separate. |
| PRM-ODISC | Minimum outcome-discordant dates | 10 | OWNER_FIXED (on approval) | Dates where outcome class vectors differ; a paired difference is identified only through them. Known at scoring only. |
| PRM-SAFEN | Minimum SAFE entered dates per policy | 10 | OWNER_FIXED (on approval) | Prevents yields resting on a handful of dates. |
| PRM-UNK | Maximum UNKNOWN share of entered dates | 0.10 | OWNER_FIXED (on approval) | Keeps the unknown bounds narrow enough for the adverse/favourable verdict to be informative. |
| PRM-DEG | Undefined-statistic tolerance | 0 draws; any undefined required statistic in any draw makes the dependent verdict INCONCLUSIVE `DEGENERATE`; all draws preserved | OWNER_FIXED (on approval) | Replaces the earlier 1% exclusion tolerance, which conflicted with fixed order-statistic ranks. Primary full-calendar yields are never undefined. |
| PRM-SIDEN | Minimum entered dates per side (side-restricted secondary analyses) | 12 | OWNER_FIXED (on approval) | About half of PRM-COV's expected entries per side. |
| PRM-GUARD | Predictor P90 guard | For each predictor and each of the eight side x horizon cells (PCS/CCS x H15/H30/H60/H120) status must be ADEQUATE (IR009 criterion) from the exact sources below; UNRESOLVED and NOT_RECORDED are not ADEQUATE | INHERITED | See the guard source table. R0's disposition is not transferred to REF or REF-ALL. |
| PRM-NCONF | Confirmation sessions | 120 | OWNER_FIXED (on approval) | At least 24 blocks of 5; about 5.7 months of sessions. A power analysis needs outcome-derived variances and was not done; this value is a feasibility choice and may be revised only before policy freeze. |
| PRM-MISS | Maximum share of confirmation sessions with unresolved missing data | 0.20 | OWNER_FIXED (on approval) | Above this the confirmation is INCONCLUSIVE `DATA_QUALITY`. |
| PRM-AMEND | S3-informed change to a coverage floor (PRM-COV) or a primary-variant designation | Permitted only as a **formal protocol amendment** | OWNER_FIXED (on approval) | Changes the core documents, hence a new `protocol_core_hash`, new streams and a new registration record. It alters an inferential decision rule (a floor determines INCONCLUSIVE; a designation determines the primary family), so inference is NOT claimed unchanged. The amendment record states the exact old and new values and needs separate owner approval before any scoring. |

## Predictor guard sources (PRM-GUARD)

Source: the sealed IR010-D02 independent-reproduction result, machine-readable field `comparisons.C1.six_clock.calibration.<model>.90` (aggregate and the eight side x horizon cells), authenticated by the D02 report identity recorded in the C-S4 receipt. Population: the IR010 C1 six-clock PRIMARY B/1.00 validation population, not the 24-clock policy population (a recorded limitation: the guard speaks to calibration on that population only).

| Predictor | Documented status | Handling |
|---|---|---|
| R0 | Aggregate P90 coverage 90.683% ADEQUATE (D02 report); all eight cells recorded PASS in the C-S4 evaluation | Guard met if the preflight re-reads the same cells. |
| REF | Aggregate P90 coverage 90.611% ADEQUATE (D02 report). The eight side x horizon cells were not part of the C-S4 guard and were not reviewed | Aggregate ADEQUATE only; per-cell status is UNRESOLVED until the structural preflight reads the cells. Not assumed ADEQUATE. |
| REF-ALL | No official IR010 calibration record was found in the documents reviewed (REF-ALL appears only in exploratory D02 comparisons) | NOT_RECORDED. Not ADEQUATE. Until a sealed source exists, comparisons involving REF-ALL are INCONCLUSIVE `GUARD`; this affects PCMP1 and SCMP5, and is an owner decision (F-05). |

Unsupported or unresolved statuses are preserved in the report and are never replaced by another predictor's status.

Owner clarification: do not assume REF or REF-ALL is ADEQUATE. Preserve REF per-cell UNRESOLVED and REF-ALL NOT_RECORDED unless qualifying sealed evidence is available at S3. Missing guard evidence does not block S2 synthetic implementation. If qualifying evidence is still absent at S3, affected comparisons remain INCONCLUSIVE with reason `GUARD`. Synthetic fixtures cannot upgrade guard status.

## Registered grid budgets (D-S17)

| Arm | Variants | Natural parameterization |
|---|---|---|
| ADR-only | AD1 (registered limits) and AD2 (uniform P90) | baseline and stricter |
| ADR+NSLR | NS1 (J >= 0.80 n) and NS2 (J >= 0.90 n), each on top of AD1 | baseline and stricter |

The equal count of two follows from each arm's natural baseline/stricter parameterization; no artificial variant was added to equalize.

## Parameters deliberately not set

No evolution threshold beyond sign comparisons, no minimum credit, no side priority, no cross-side margin, no composite weights, no tuned quantile levels, no learned parameters.
