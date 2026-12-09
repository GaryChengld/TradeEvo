# IR005 evidence register

No data or archive file was opened. Counts are quoted from earlier reports; arithmetic on them is marked.

| ID | Finding | Source | Kind |
|---|---|---|---|
| M01 | 148 authorized session files, 2026-04-01 to 11-24 | IR001-E14 | reported |
| M02 | 71 sessions have the 09:30 candle, 77 do not | IR001-E14 | reported |
| M03 | Accepted VIX missing at 272 of 3,552 exact decision slots (7.66%), under Track B's validator | IR001-E16 (MR008) | reported |
| M04 | 04-07, 04-14 and 05-05 have no VIX | IR002-G14 (MR001, MR002) | reported |
| M05 | 17 market days in the interval have no archive file | IR002-G15 (MR001) | reported |
| M06 | MR028 supported all side paths through 60 minutes and 3,544 of 3,552 per side at 120, under Track B rules | IR001-E24 | reported |
| M07 | 148 − 43 = 105 is the most sessions R0–R2 can be evaluated on with 40 warm-up and 40 minimum, because the three VIX-less dates fall in the early history | M01, M04 | IR005 arithmetic |
| M08 | All sessions are development-exposed; 11-02 to 11-19 calibrated the option simulator | IR001-E21 | reported |
| M09 | MR028 associated session location and displacement with later risk on these sessions | IR001-E28 | reported |
| M10 | MR039 found no verified untouched dates | IR001-E23 | reported |
| M11 | On this machine's Python 3.12.10, `sum([0.1]*10)` gives 1.0 and a plain loop 0.9999999999999999 | synthetic check | verified |
| M14 | Java's `DoubleStream.sum()` may use compensated summation | Java API documentation, recalled; **not verified here** | background |
| M12 | `r / (n + 1)` coverage of an order statistic; `2/√π ÷ √(2/π) = √2` for the normal case | derivation | mathematics |
| M13 | Algebraic identities of the representation | derivation | mathematics |
