# IR006 specification

Written 2026-12-08, after the IR005 review records and amendment and **before** IR006 design work. Findings of IR001–
IR005 and earlier published research are known to the author. Changes need a dated revision section.

## Objective

Translate underlying directional risk estimates into candidate-specific normalized risk (ADR) and a joint sustained
low risk probability (NSLR). Design only; no admission rule and no threshold is frozen.

## Questions

1. Exactly how is a historical path mapped onto today's candidate, and what order and ties does that preserve?
2. How are threshold comparisons made identical in Python and Java?
3. What is the joint event, its probability, and the future outcome it is judged against?
4. What do 30 paths support?
5. How do quantile, joint and hybrid gates relate, and where do they duplicate each other?
6. What do the measures not say about the option stop and about money?
7. What depends on the pricer?
8. What record is produced, and what should IR009 evaluate?

## Method

Derivation and symbolic or synthetic examples. No raw or archive data file is opened, no historical quantity is
computed, the option pricer is not called, and no fixture is implemented.

## Acceptance criteria (READY_FOR_REVIEW)

The owner's list in section 21 of the IR006 instruction.

## Restrictions

No historical features, labels, predictions, ADR or NSLR values, census, price request, repricing, training, parameter
selection, implementation, backtest, change to the pricer, V3, Track A, Track B or earlier verdicts, protected data,
IR007, branch, merge, rebase, force push or AI memory record. Commit and push only IRACS documentation under IRD036.
