# IR009 — Specification

**PROPOSED.** Authorized 2026-12-09 on `strategy/iracs` from reviewed commit `a60b4e316b4dc7c3310540f6e593d74f54d16726` (verified as HEAD, clean tree) after IR009-S01 was accepted and closed.

## Scope

Design the protocol that decides whether additional causal market features improve estimates of future directional adverse price movement (MAE) for SPX. Models REF, REF-ALL, R0, R1 and R2 under IRACS-ESTIMATOR-0.2 / MODELS-0.2 / REPRESENTATION-0.2, unchanged. Primary comparisons: R0 vs REF, R1 vs R0, R2 vs R1. Diagnostic: REF vs REF-ALL. Underlying risk only: no pricing, ADR, NSLR, Brier score or economics (separately authorized Package C).

## Adopted primary configuration (owner; experimental, not a production selection)

Profile B, distance limit 1.00: minimum supported dates 60, 30 selected neighbours, minimum 30 comparable dates, ±15 minutes, one clock per date, expanding prior-session history, SHARED pool for comparison, OWN pool for availability. Feature definitions, scaling, distance rules, tie-breaking and the rank rule `ceil(p·(n+1))` are preserved.

## Boundaries

Allowed: source and documentation review, analysis of published census results, protocol design, IRACS documentation. Not allowed and not done: raw or archived data, MAE generation, risk-value access, predictions, model evaluation, pricing, ADR/NSLR, backtests, Package B/C code, IR010, protected data. Track A, Track B and `main` untouched. All 148 dates are development-exposed; nothing here can be independent confirmation.

## Deliverables

[Validation protocol](validation-protocol.md), [acceptance criteria](statistical-acceptance-criteria.md), [Package B checklist](package-b-implementation-checklist.md), [report](report.md), [evidence register](evidence-register.md). Status updates in the task list, decision log, research index and lessons learned.
