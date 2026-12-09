# IR002 specification

Recorded 2026-12-08 from the owner's IR002 assignment. The source inspection for this task began in the same
session before this file was written; the questions, classifications and criteria below are the owner's, copied
without change in meaning. A later change needs a dated revision section.

## Objective

A precise inventory of existing market feature implementations, and consistent, causal, reusable definitions for
future IRACS risk estimation research. The purpose is definition consistency, not predictive feature selection.

## Research questions

1. Which of IR001's 35 features have implementations?
2. Where are they?
3. Do Java and Python use the same mathematical definitions?
4. Do they use the same availability and lookback conventions?
5. How do they treat missing, stale, invalid, duplicate and out-of-order observations?
6. Which can be reused without inheriting strategy rules?
7. Which need a new independent implementation?
8. Which contain overlapping information?
9. Which definitions should be proposed as canonical IRACS definitions?
10. What decisions or blockers remain before IR005?

## Classifications

- **Definition compatibility** (several may apply): EXACT MATCH; EQUIVALENT WITH UNIT CONVERSION; DIFFERENT
  LOOKBACK; DIFFERENT TIMESTAMP CONVENTION; DIFFERENT MISSING-DATA BEHAVIOR; DIFFERENT MATHEMATICAL DEFINITION;
  IMPLEMENTED IN ONE SYSTEM ONLY; NO EXISTING IMPLEMENTATION; UNKNOWN.
- **Reusability:** REUSE AS-IS; REUSE WITH ADAPTER; REIMPLEMENT INDEPENDENTLY; DEFER; UNKNOWN.
- **Dependencies:** EXACT MATHEMATICAL DEPENDENCY; DERIVED FROM SHARED INPUTS; POTENTIAL INFORMATION OVERLAP;
  DISTINCT CONCEPT; UNKNOWN.

## Binding dispositions

D1 to D8 as recorded in the [decision log](../../decision-log.md) (IRD009 to IRD016).

## Acceptance criteria (for READY_FOR_REVIEW)

- [ ] All 35 features assessed.
- [ ] Existing implementations have traceable references.
- [ ] Java/Python definition differences documented.
- [ ] Causal timestamp, exact lookback and missing-data requirements documented.
- [ ] Units and normalization documented.
- [ ] Proposed canonical definitions provided.
- [ ] Dependencies and overlaps identified.
- [ ] Reusability classifications provided.
- [ ] R0/R1/R2 candidate mapping provided.
- [ ] 146-versus-148 difference assessed.
- [ ] Unresolved issues recorded.
- [ ] Source facts distinguished from proposed design choices.
- [ ] Documents complete and task register updated.

Completion does not show that any feature is predictive.

## Restrictions

No code changes, feature implementation, historical calculations or datasets, correlations, models, experiments,
price requests, pricer changes, backtests, protected data, Track A or Track B changes, IR003, branch, stage,
commit, push, merge or new AI memory records.
