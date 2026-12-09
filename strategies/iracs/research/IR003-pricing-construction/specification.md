# IR003 specification

Recorded 2026-12-08 from the owner's IR003 authorization. Source inspection in this session began before this file
and the IR002 review records were written; the questions and criteria are the owner's, unchanged in meaning. A later
change needs a dated revision section.

## Objective

Determine whether the existing option pricing simulator, strike selection and valuation infrastructure can support
the fixed IRACS constraints without changing the pricer, and propose one spread construction contract. Not: a new
pricer, historical valuations, new prices or a backtest.

## Fixed constraints

SPX 0DTE PCS/CCS; existing data and pricer; one trade per day shared by both sides; entry [10:00, 12:00) ET every
five minutes; short-leg premium target 1.10; width 10; take profit 70% and stop loss 100% of actual entry net
credit; exit no later than 15:45 ET. No dynamic exits, no five-minute ADR limit. Premium tolerance, strike grid and
tie-breaks are for human review. O7 applies: research in Python, production in Java.

## Research questions

1. Which pricing simulator should IRACS use?
2. What inputs does it need?
3. How is remaining time calculated?
4. Does the system support a 1.10 short-leg premium target?
5. Does it distinguish short-leg premium from net credit?
6. How are strikes selected?
7. What happens when no strike matches exactly?
8. Can PCS and CCS be built independently at one clock?
9. How are entry credits calculated?
10. Can valuation support the fixed exit rules?
11. Which pricing artifacts are reusable without changing geometry?
12. What limits could affect ADR, NSLR and economic evaluation?

## Classifications

Construction state: VALID, INFEASIBLE, UNKNOWN, INVALID, PRICING_ERROR.
Archive reuse: EXACT REUSE, CONDITIONAL REUSE, INFRASTRUCTURE ONLY, NOT COMPATIBLE, UNKNOWN.

## Acceptance criteria (for READY_FOR_REVIEW)

- [ ] Pricer implementations identified; inputs and assumptions documented.
- [ ] Short-leg premium distinguished from net credit; target compatibility assessed.
- [ ] Rounding and tolerance questions documented.
- [ ] PCS/CCS contract proposed; failures classified.
- [ ] Initial Strike Distance defined; ADR integration documented.
- [ ] Exit rule compatibility, valuation limits and ambiguity documented.
- [ ] Archive reuse classified; scenario differences documented.
- [ ] Findings traceable or marked as assumptions; open decisions recorded.
- [ ] Documents complete; task register updated.

Completion does not establish pricing accuracy or authorize implementation.

## Restrictions

No code or pricer changes, strike-selection implementation, historical calculations, price requests, new
constructions, archive transformation, experiments, backtests, V3, Track A or Track B changes, protected data,
IR004, branch, stage, commit, push, merge or new AI memory records.
