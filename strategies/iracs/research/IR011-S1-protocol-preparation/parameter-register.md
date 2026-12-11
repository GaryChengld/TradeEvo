# IRACS-SEQDECISION-0.1 parameter register (PROPOSED)

Every value is PROPOSED and needs owner approval. No value was derived from outcomes; no historical artifact was opened. Rationale is design reasoning only. Provenance classes follow D-S14: `OWNER_FIXED` (once approved), `INHERITED` (already registered in an accepted IRACS record), `GRID_REGISTERED` (finite registered grid, counted as variants), `PRIOR_SESSION_LEARNED` (none used).

| ID | Parameter | Proposed value | Provenance | Rationale |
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
| PRM-DRAW | Bootstrap draws | 10,000 | OWNER direction | Owner-proposed. Gives order-statistic ranks 126 and 9,875 for a 1/80 tail. |
| PRM-ALPHA | Primary family one-sided level | 0.05, m = 4 comparisons, per-comparison tail 1/80 | OWNER direction (small Bonferroni family) | Four primary comparisons (see comparison registry); 0.0125 per comparison. |
| PRM-DS | Type I SafeEntryYield margin | +0.02 | OWNER_FIXED (on approval) | Two percentage points of dates (about 3 of 148 dates) is the smallest gain that is not a single-date difference; kept small because no outcome-based effect size may be used. |
| PRM-NU | Type I UnsafeEntryYield non-inferiority bound | +0.01 | OWNER_FIXED (on approval) | The policy may add at most 1 percentage point of dates in unsafe entries; half the safe-gain margin so unsafe growth cannot offset the safe gain. |
| PRM-DU | Type F required UnsafeEntryYield reduction | -0.02 | OWNER_FIXED (on approval) | A filter must remove at least 2 points of dates in unsafe entries (the same size as the Type I safe margin) so it cannot pass by trivial reduction. |
| PRM-ES | Type F maximum SafeEntryYield loss | 0.03 | OWNER_FIXED (on approval) | Allows the filter to give up at most 1.5 times the unsafe reduction it must deliver in safe yield. Two separate constraints, not a weighted score. Sensitivity of this ratio is an owner decision. |
| PRM-COV | Minimum TradeCoverage (full calendar) | 0.15 | OWNER_FIXED (on approval) | About 22 of 148 dates; avoids vacuous policies while allowing the strict gates. May be revisited only through the S3-informed amendment window (below) using outcome-free S3 results. |
| PRM-DISC | Minimum discordant dates | 15 | OWNER_FIXED (on approval) | A paired difference is identified only by dates where the two policies' records differ; 15 matches the Package C false-event floor magnitude. |
| PRM-SAFEN | Minimum SAFE entered dates per policy | 10 | OWNER_FIXED (on approval) | Prevents yields resting on a handful of dates. |
| PRM-UNK | Maximum UNKNOWN share of entered dates | 0.10 | OWNER_FIXED (on approval) | Keeps the unknown bounds narrow enough for the adverse/favourable verdict to be informative. |
| PRM-DEG | Maximum degenerate draw share | 0.01 | OWNER_FIXED (on approval) | A comparison with more degenerate draws is not estimable. |
| PRM-SIDEN | Minimum entered dates per side (side-restricted secondary analyses) | 12 | OWNER_FIXED (on approval) | About half of PRM-COV's expected entries per side. |
| PRM-GUARD | Predictor guard | Official sealed IR010-D02 six-clock P90 coverage disposition for the predictor and side must be ADEQUATE | INHERITED | Same guard as PC1/PC2; R0 is recorded ADEQUATE in the sealed Package C record. Guard status of other plug-ins is read from the sealed record in the preflight; not assumed here. |
| PRM-NCONF | Confirmation sessions | 120 | OWNER_FIXED (on approval) | At least 24 blocks of 5; about 5.7 months of sessions. A power analysis needs outcome-derived variances and was not done; this value is a feasibility choice and may be revised only before policy freeze. |
| PRM-MISS | Maximum share of confirmation sessions with unresolved missing data | 0.20 | OWNER_FIXED (on approval) | Above this the confirmation is INCONCLUSIVE `DATA_QUALITY`. |
| PRM-AMEND | S3-informed amendment window | Allowed once, between S3 closure and the first outcome access, for PRM-COV and the primary-variant designation only | OWNER_FIXED (on approval) | Outcome-free S3 gives true admissibility rates; floors set blind could be vacuous or unreachable. Any amendment uses discipline control 6 and must state that inference is unchanged. |

## Registered grid budgets (D-S17)

| Arm | Variants | Natural parameterization |
|---|---|---|
| ADR-only | AD1 (registered limits) and AD2 (uniform P90) | baseline and stricter |
| ADR+NSLR | NS1 (J >= 0.80 n) and NS2 (J >= 0.90 n), each on top of AD1 | baseline and stricter |

The equal count of two follows from each arm's natural baseline/stricter parameterization; no artificial variant was added to equalize.

## Parameters deliberately not set

No evolution threshold beyond sign comparisons, no minimum credit, no side priority, no cross-side margin, no composite weights, no tuned quantile levels, no learned parameters.
