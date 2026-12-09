# IR005 specification

Written 2026-12-08, after the IR004 review records and amendments and **before** IR005 design work. Findings of IR001–
IR004 are known to the author, including earlier published research results on the same sessions. Changes need a dated
revision section.

## Objective

Design one simple, interpretable, causal estimator of the distribution of future directional adverse movement, and a
way to test later whether market context improves on a time-only reference. Design only.

## Questions

1. Exactly how are comparable historical sessions found and ranked, from decision-known information only?
2. How are REF, R0, R1 and R2 kept comparable?
3. How are features represented, scaled and weighted without using the future or the outcomes?
4. When must the estimator answer UNKNOWN?
5. Which quantile rule, and what can 40 dates support?
6. What is the output record?
7. Which metrics should IR009 consider, on which populations?
8. What must Java reproduce bit for bit?
9. What is left to IR006 and to the owner?

## Method

Mathematical derivation, symbolic or synthetic examples, and arithmetic on counts already published in IRACS and Track
B reports. The owner's candidate parameters are specified as given; where they look inappropriate, an alternative is
presented for approval and **not** substituted. No parameter is chosen by looking at outcomes.

## Acceptance criteria (READY_FOR_REVIEW)

The owner's list in the IR005 instruction (section 23): one estimator precisely specified; four comparable models;
explicit features; basis-point normalization; prior-only scaling; segment redundancy addressed; distance defined;
group weights documented; deterministic selection with at most one neighbour per date; warm-up and minimum support;
behaviour when comparability is inadequate; missing VIX and partial labels; deterministic quantiles; joint path
identity; common and model-specific populations; coverage in evaluation; tail limits; complete output schema; parity
requirements; IR006 kept separate; assumptions identified; no historical calculation or experiment.

Completion does not mean any model has predictive value.

## Restrictions

No raw or archive data file is opened. No dataset, label, feature, prediction, correlation, fit, experiment, price
request, backtest or code (Python or Java) is produced. No change to the pricer, V3, Track A, Track B or earlier
verdicts. No protected data. No IR006, branch, merge, rebase, force push or new AI memory record. Commit and push only
IRACS documentation under IRD036.
