# IR009 evidence register

Reviewed base: commit `a60b4e316b4dc7c3310540f6e593d74f54d16726` on `strategy/iracs` (HEAD, clean tree at start). No raw, archived, value or protected data was opened. The only computations were arithmetic on published census counts and on the pinned authorized calendar (`config/authorized-calendar.json`).

| ID | Evidence | Result |
|---|---|---|
| E1 | Calendar position of 2026-07-06, -07, -14 | 60th, 61st, 65th of 148; 57 April–June, 61 July–September, 30 October–November dates |
| E2 | Pool floor arithmetic | 148 − 60 = 88 = OWN REF supported dates; first OWN date 2026-07-07 matches the census |
| E3 | UNKNOWN reasons sum | 3,552 − supported clocks equals the reason totals for REF 1,550, R0 2,003, R1 2,088, R2 2,121 (SHARED B / 1.00) |
| E4 | R1 vs R2 | 1,464 − 1,431 = 33 = 385 − 352 insufficient-comparable clocks; feature-unavailable 475 in both |
| E5 | Realized support strata | 1,368 + 1,456 + 720 = 3,544 complete; 8 NOT_COMPLETE (July–September); cohorts 1,696 + 8 + 1,848 = 3,552 |
| E6 | Rank rule | ranks 16, 25, 28 (n = 30) and 21, 33, 37 (n = 40); nominal 0.516 / 0.806 / 0.903 and 0.512 / 0.805 / 0.902 |
| E7 | Census observation contract | `IRACS-DATA-0.2` only (frozen configuration); DELAY5 support not measured |
| E8 | Stale register text | Rule 7 of the task list named `main` for review publication; corrected to `strategy/iracs` per IRD095 |
| E9 | Census completion | [Completion review](../IR009-S01-estimator-support-census/completion.md) preserved unchanged, with all earlier stop reports, quarantines and recovery evidence |

Check script (synthetic and calendar-only): run as `python -I -X utf8`, output `ok`.

## Execution summary

| Activity | Result |
|---|---|
| Raw data files opened | none |
| Archive / run-artifact data opened | none (published reports only) |
| Historical MAE or risk values | none |
| Predictions, model training or evaluation | none |
| Pricing, ADR, NSLR, backtests | none |
| Protected data | none |
| Package B or C code, IR010 | none |
| Track A, Track B, `main` | untouched |
