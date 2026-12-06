# M018 implementation mutation test

- Run 2026-12-06T00:49:41Z, Python 3.12.10, Windows 11.
- Mutated script `scripts/m018-entry-cutoff.py` sha256 `990de3e4476299169c0cc9cff748845a5cfe264b3dec468424003eda154f2766` (restored byte for byte after every mutant and checked at the end).
- Test suite `scripts/test_m018_entry_cutoff.py` sha256 `d283077860289455fa008eef2dc0acd49468c1b0755137f6c7f30d420f7f1c2c` (synthetic data only).
- Mutation script `implementation-mutation-test.py` sha256 `74fd97bf9742ebb4d0e7f92126974719063e7b605141bb3e56892ba06311c63e`.
- Unmutated suite: passed.
- **Result: 42 mutants: 41 KILLED, 1 EQUIVALENT, 0 SURVIVED, 0 INVALID.**

| # | mutant | result |
|---|---|---|
| 1 | boundary: 14:00 inclusive -> exclusive | KILLED |
| 2 | boundary: cutoff moved to 13:55 | KILLED |
| 3 | identity across cells not checked | KILLED |
| 4 | one trade per day not checked | KILLED |
| 5 | changed record not detected | KILLED |
| 6 | removed set not compared with coverage | KILLED |
| 7 | removed identity without strikes | KILLED |
| 8 | daily difference sign | KILLED |
| 9 | removed day dropped instead of 0 | KILLED |
| 10 | max drawdown not recomputed from the peak | KILLED |
| 11 | C6 strict | KILLED |
| 12 | C6 at 75 % | KILLED |
| 13 | R2 non-strict | KILLED |
| 14 | R3 without the base requirement | KILLED |
| 15 | R3 at 2 of 4 | KILLED |
| 16 | R3 counts zero as improvement | KILLED |
| 17 | R4 non-strict | KILLED |
| 18 | R5 tolerance 1 USD | KILLED |
| 19 | R5 without the combined drawdown | KILLED |
| 20 | classification without R5 | KILLED |
| 21 | classification without R6 | KILLED |
| 22 | MIXED at a zero base net | KILLED |
| 23 | R7 path risk used as a formal criterion | KILLED |
| 24 | projection lets every field through | KILLED |
| 25 | coverage sees the raw trades | KILLED |
| 26 | seal check on the raw run | KILLED |
| 27 | valid days on the raw run | KILLED |
| 28 | metadata projection copies whole entries | KILLED |
| 29 | coverage SHA not checked | KILLED |
| 30 | coverage status not checked | KILLED |
| 31 | no-removed-trade stop dropped | KILLED |
| 32 | pins checked after parsing | KILLED |
| 33 | missing net P&L accepted | KILLED |
| 34 | exit outside entry..16:00 accepted | KILLED |
| 35 | scenario credit not verified | KILLED |
| 36 | scenario multiplier applied twice | KILLED |
| 37 | base credit definition not checked | KILLED |
| 38 | EM agreement forced | KILLED |
| 39 | unknown path values counted as no risk | KILLED |
| 40 | horizon rate mixed into holding-period risk | KILLED |
| 41 | commission counted twice per round trip | KILLED |
| 42 | off-grid entry accepted by M018's own guard | EQUIVALENT |

Equivalent mutants (declared before the run):

- off-grid entry accepted by M018's own guard: m12.step_of raises for any time that is not on the 5-minute grid with seconds 0 before this guard runs, and 10:00 is on the grid, so the guard is redundant: removing it cannot change behaviour. Kept as a defensive check.
