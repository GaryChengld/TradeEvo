# Package C design evidence register

Reviewed base: `c5ac83136a4062222c06cb12e7b994425b17493b` on `strategy/iracs`, equal to the remote HEAD at start. Only IRACS documents and the published IR010 results were read; no raw, archived or value data, no pricing, no calculation on historical data.

| ID | Evidence | Use |
|---|---|---|
| E1 | IR010 report: C1 PASS +7.198 % (76/1,535), C2 INCONCLUSIVE, C3 FAIL, all P90 aggregates ADEQUATE, R0 P90 coverage 90.683 % | basis for R0 as the leading research candidate |
| E2 | IR010-D02: all 16 cases reproduced; R0 vs REF-ALL +3.491 % (76/1,535) and +4.550 % (72/1,278), descriptive | REF-ALL kept as co-reference (PC2, PC4) |
| E3 | IR010 P90 directional agreement 49.1–51.7 % (R0, PRIMARY 1.00) | direction selection kept separate |
| E4 | IR010-D01 / D02: feature-weight attribution and model changes deferred; REF uses 30 neighbours | R1/R2 not redesigned; no tuning |
| E5 | IR006 amendment 002: ADR and underlying coverage are not independent confirmation; exact-decimal tests; success and Brier bounds | validation design §2, §5 |
| E6 | Identity `pinball(ADR) = pinball(points)/ISD` and coverage invariance to division by `ISD` (algebra, `ISD > 0`) | ADR validation framed as re-weighting |
| E7 | IR003 and construction/valuation amendments: 1.10 short-leg, width 10, pricer unchanged, credit structural thresholds | geometry design |
| E8 | IR006 limit vector and gates PROPOSED, T7–T9 deferred to IR011; limits cover 120 minutes only | limit vector fixed, no gate |

## Execution summary

| Activity | Result |
|---|---|
| Raw data files opened | none |
| Archive or run-artifact data opened | none (published reports only) |
| Historical calculations, predictions, MAE | none |
| Pricing requests, ADR/NSLR values | none |
| Backtests, strategy or Package C code | none |
| Protected data | none |
| Track A, Track B, `main` | untouched |
