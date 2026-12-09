# IR004 specification

Written 2026-12-08, after the IR003 review records and amendments and **before** any IR004 inspection or design work.
Earlier tasks' findings are known to the author. Changes need a dated revision section.

## Objective

Design a canonical research data architecture that separates causal market features, future underlying risk labels,
causal spread construction and derived normalized risk, so that market-risk research does not depend on option
pricing. Architecture and specification only.

## Questions

1. What are the records, keys and fields of each layer?
2. Which fields are causal and which are derived from the future?
3. How are partial, unknown and unsupported labels distinguished from exact ones?
4. How are the layers joined without leakage or silent version mixing?
5. Which populations must be kept apart?
6. Which existing artifacts (MR020, MR028, MR035, MR036, MR037) are reusable, and under what conditions?
7. Which serialization suits Python research and Java parity?
8. Which shared fixtures should later prove parity?
9. What remains open for IR005 and IR006?

## Method

Inspect source, specifications, reports and schema definitions. **No historical archive or raw data file is opened.**
Nothing is calculated from historical data.

## Acceptance criteria (READY_FOR_REVIEW)

- [ ] Four logical layers defined; causal and future fields separated.
- [ ] All 24 scheduled clocks preserved.
- [ ] PCS and CCS labels independent; horizons 15, 30, 60, 120 minutes and the 15:45 diagnostic specified.
- [ ] Anchor exclusion and future-bar continuity explicit; partial and unknown distinguished.
- [ ] Joint multi-horizon path identity preserved.
- [ ] Construction identity versioned; geometry and scenario feasibility separate.
- [ ] ADR definition and support explicit.
- [ ] Artifact reuse limits documented.
- [ ] Joins and leakage boundaries specified; populations distinguished.
- [ ] Parity fixture requirements documented.
- [ ] Approved decisions recorded; open IR005 and IR006 questions listed.
- [ ] Documents complete; no historical calculation executed.

Completion does not mean the architecture is implemented or validated.

## Restrictions

No implementation, label or dataset generation, historical calculation, model design beyond this architecture,
experiment, price request, archive transformation, backtest, change to the pricer, V3, Track A, Track B or earlier
verdicts, protected data, IR005, new branch, merge, force push, rebase or new AI memory record. Commit and push only
IRACS documentation under IRD036; stop if the remote has diverged or unrelated work is present.
