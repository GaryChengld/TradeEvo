# DA-1 / DA-2 Protocol Supplement — judgement-criteria design

**Status: DRAFT (2026-12-07), for review. Nothing here is frozen or executed.** It supplements
[2026-12-07-da-protocol-design.md](2026-12-07-da-protocol-design.md). It contains **no candidate economic result** and
no number derived from v25's known data. Numeric values are proposed only as *method* and are fixed later, in a review
that has not seen the candidate's results.

## 1. What is fixed and what is not
- **Approved:** two levels (DA-1 Development Baseline Adoption; DA-2 Formal Adoption Review); DA-2 cannot bypass
  A021/A022; the judgement criteria of every future DA-1 study are frozen **before** that candidate's economic results
  are read; every candidate is compared with the current Development Baseline **and** with v3, with incremental and
  cumulative improvement separate.
- **Not approved here:** any numeric DA-1 threshold; applying E022's R1–R8a to all future studies. Different research
  mechanisms may have different measures, each frozen before its experiment.
- **Eleven criterion groups to be covered by every DA-1 study:** research integrity; economic improvement;
  development/reference consistency; pricing robustness; drawdown; tail risk; trade frequency; improvement
  concentration; decision reach; rule interaction; cumulative overfitting.

## 2. Rule interaction (design)
**Problem.** A change that helps on baseline B1 may not help (or may hurt) once other rules have changed; successive
Development Baseline upgrades can interact.
**Method (to be fixed before use):**
1. **Context re-score.** Score the candidate change on each earlier baseline in the lineage (v3, and each previous
   Development Baseline), on the same days, with identical definitions. The study reports the change's effect in each
   context.
2. **Consistency, not a single number.** The judgement is about sign and size consistency across contexts, plus whether
   the change's changed-day sets overlap between contexts (a change acting on different days in two contexts is not the
   same change).
3. **Pairwise interaction term** for the two most recent changes: effect(A+B) − effect(A) − effect(B) on the daily
   paired series, reported with its uncertainty from the frozen resampling method, not a significance gate.
4. **Joint-change guard.** A candidate that changes several rules at once is evaluated as a bundle and, where feasible,
   with each component separately.
5. **Failure shape.** The criterion's pass/fail rule (for example "no sign reversal in any context") is written as a
   proposal for review with its false-pass and false-fail behaviour described on synthetic data only.
**Open choices for review:** which contexts are mandatory; how to treat contexts with fewer changed days than the
reach minimum; whether the interaction term is informational or a gate.

## 3. Cumulative overfitting (design)
**Problem.** Every look on the same 146 days raises the chance that a chosen candidate's advantage is noise.
**Ledger (new, create-only, per strategy lineage).** For every scoring on the opened history: study id, date, arms,
which were primary or sensitivity, parameters or thresholds tried, number of candidates, outcome class, and whether
the data were already exposed to the same question.
**Quantities the review records for each DA-1 decision:**
- number of looks on the opened history so far (all studies) and, separately, on the same rule family;
- number of candidates and parameter settings scored in the study and in the family, including failed ones;
- whether the candidate was pre-registered primary or sensitivity;
- time order: results seen before or after the candidate was chosen.
**Treatment (method to be fixed):** one of (a) a stated stricter evidence bar growing with the family's look count,
(b) a multiplicity adjustment of the primary p-value across the family's scored candidates, or (c) reporting only,
with the number displayed beside the decision. The review chooses among (a)–(c) before any candidate is scored and
explains the loss of power it implies, evaluated on synthetic data.
**Limitation (kept):** none of these removes overfitting on one finite history; DA-1 stays exploratory and DA-2 needs
independent forward data.

## 4. Paired comparison against v3 (design)
Each candidate is scored on the same valid days against **both** the current Development Baseline (incremental) and v3
(cumulative). The cumulative difference decomposes exactly as
`(candidate − v3) = (candidate − DB) + (DB − v3)`; the study reports both terms and the share of the cumulative result
inherited from earlier upgrades.
- **Guard against hidden regression:** the candidate is not judged only on the incremental term; a cumulative result
  that is worse than the one the previous Development Baseline already had triggers a review flag.
- **Guard against stacking:** a series of upgrades each passing alone but whose cumulative result loses ground on drawdown,
  tail or retention triggers a flag (risk "gradually worsening across consecutive upgrades").
- The numeric tolerances for these flags are proposals for review, fixed before use.

## 5. Further considerations to address in the review (no numbers here)
- Repeated use of the same data: count, listed per family.
- Tested parameters and candidates, including failed historical candidates (E-series REJECTED and NOT ADOPTED).
- Selection bias: sensitivity-arm candidates carry a label and a larger evidence bar than a pre-registered primary.
- Concentration of cumulative improvement in few days (cumulative top-k days and leave-one-out on the cumulative series).
- Whether risk worsens step by step across upgrades (drawdown, tail, overshoot trend over the lineage).
- The shared-data dependence between strategies.

## 6. Descriptive audit of v25 (optional, later)
After this supplement is approved and its numbers frozen, the user may request a **descriptive audit** of v25 under the
new DA-1 standards. It is never described as a pre-registered DA-1 validation, and a failing audit is not by itself a
rollback ground (ledger D-001).

## 7. Deliverable and review process
1. Review of this design (methods and open choices) with no candidate results.
2. A frozen numeric appendix, approved separately, before any DA-1 candidate is scored.
3. The first DA-1 candidate registers against the frozen appendix.
