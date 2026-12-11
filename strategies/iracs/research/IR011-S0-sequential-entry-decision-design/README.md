# IR011-S0 - Sequential entry decision research design

**Status: IR011-S0 ACCEPTED / CLOSED by the owner (revision 1, reviewed commit `d037b3606e9cb6a5ca355b538039d303472ea121`). Closed record: revision 1 was READY_FOR_REVIEW (design only), after the owner's CONDITIONAL ACCEPT of the first submission. Nothing is frozen. Every threshold, parameter, statistical choice and policy variant is PROPOSED or an OPEN owner decision. S1 protocol preparation was authorized afterwards as a separate task.**

Starting commit: `e5599efa9a893177365ccc7b17c49c71ff5bb01b` (Package C closed with protocol deviation). First submission: `ae70a6349923b290c6f066c0b9d56e7f5761f873`.
Draft protocol identifier: `IRACS-SEQDECISION-0.1` (DRAFT, not registered).

## What this is

A research plan for turning IRACS candidate-relative risk predictions (ADR and NSLR, from R0 PRIMARY B/1.00 with REF and REF-ALL as comparators) into causal, chronological, one-trade-per-session entry decisions for PCS and CCS candidates. It replaces the static, per-clock evaluation used in IR010 and Package C with a date-level sequential decision problem.

## What this is not

- No historical outcome access, scoring, bootstrap recomputation, matching rerun, repricing, implementation or backtest.
- No threshold, admission gate, direction rule, minimum credit or parameter is chosen. The Package C evidence is not turned into a trading rule.
- The Package C combined inference is not treated as protocol-conformant confirmation (see [limitations](evidence-register.md#a-inherited-limitations)).

## Reading order

1. [specification](specification.md) - research questions, design principles, estimands, state model, candidate policy families, stages.
2. [validation design](validation-design.md) - statistical protocol proposal, bootstrap stream identities, multiplicity, missing-data handling, acceptance/rejection structure, deviation prevention.
3. [evidence register](evidence-register.md) - inherited evidence, limitations, evidence requirements per stage, evidence tiers.
4. [owner decisions](owner-decisions.md) - decisions D-S1 to D-S18, with the review disposition and what remains open.
5. [review response](review-response.md) - each review finding and its resolution.

## Inputs reviewed (documents only)

IRACS architecture, IR003-IR010 and IR010-D01/D02 records, Package C design (C-S0) with amendments 001-003, the C-S4 PRIMARY sealed research report, the scientific conformance review and the owner closure at HEAD `41b0d592704aafce531678d54195f466c4cab900`. Aggregate sealed figures quoted here are copied from those reports; none was recomputed.

## Gate

At closure, only S1 protocol preparation (documents) was authorized; registration and S2 onward need separate owner authorization. The owner decisions in [owner-decisions.md](owner-decisions.md) were the prerequisites.

## Closure

IR011-S0 revision 1 is ACCEPTED / CLOSED. Owner directions D-S1 to D-S18 are recorded in the [S1 protocol preparation](../IR011-S1-protocol-preparation/README.md). The S0 documents are preserved unchanged as the design basis.
