# M012 scoring (Q-A0, Q-A1, Q-B, Q-VA)

Script commit `9e07cf317b9cd3a52523e8456588aa2390094d32`; inputs:
- `20261204-011356-60461730.json` sha256 `55c1a97a4464a612076a897fdfd58d132f2cf7ca4fadd2115aaa4da7515a3b60`
- `20261204-011406-c748fa3a.json` sha256 `e8da665d9fd8610f838971e25f3a4f974123783d10d4eb1b6d97ce3f0ce4b131`
- `20261204-011415-c2146c24.json` sha256 `6c394e385560a21c078b3e2f6f3c300d2709c0b0e9e36c5b5a430e1c7600965a`
- `20261204-011423-543ac7b8.json` sha256 `a06591edb34b7e68c2cfe8e9a461ade189de9603c944df33639ec5f1a5970916`
- `20261202-184054-98cce0f1.json` sha256 `b46a2e17aa32b272ee6440ff00d0bf0fd972bd591c509a5c8c2b7cd73d9f3237`
- `q0-9c0951b.json` sha256 `84014b779b28919c00968e85c17f76625bed0f7eb2e487d0883c7c19800b20e8`
- `A025 result` sha256 `1264e8fee24fe09db514582803c485a467222bfeb857dde5af700376552e86b1`
- `A026 result` sha256 `35238f3be77c070f414870e1c93c459957d13bbac621dbccec4d97bc8febcdad`

Second replay: 0 mismatches at observation steps.

## SIGNAL tests (five, all fixed in the design)

| test | answer | dev days | dev mean | ref days | ref mean | combined 95 % interval |
|---|---|---|---|---|---|---|
| Q-A0-C | WEAK | 88 | -0.024 | 51 | -0.032 | -0.071 .. 0.019 |
| Q-A0-A | WEAK | 88 | -0.027 | 51 | -0.079 | -0.106 .. 0.014 |
| Q-VA-C | WEAK | 48 | -0.014 | 25 | -0.102 | -0.117 .. 0.025 |
| Q-VA-A | WEAK | 48 | -0.023 | 25 | -0.128 | -0.166 .. 0.039 |
| Q-A1 | INSUFFICIENT EVIDENCE | | | | | Fisher (combined, descriptive) 1.000 |

A SIGNAL is an exploratory screen on opened data. It is not independent validation and does not authorize a candidate.

## Q-A0 readings (not SIGNAL tests)

- C - C_mom: NOT DISTINGUISHABLE FROM 30-MINUTE MOMENTUM (dev -0.011, ref -0.019)
- A - A_mom: NOT DISTINGUISHABLE FROM 30-MINUTE MOMENTUM (dev -0.002, ref -0.040)
- C by direction: NOT ONE-SIDED (UP dev -0.094, ref -0.090; DOWN dev -0.044, ref -0.055)
- A by direction: NOT ONE-SIDED (UP dev -0.109, ref -0.146; DOWN dev -0.048, ref -0.076)

## Q-A0 per step (all ten steps)

| step | period | steps | eligible | C | A | C-Cmom | A-Amom |
|---|---|---|---|---|---|---|---|
| 10:00 | development | 95 | 91 | - | - | - | - |
| 10:00 | reference | 51 | 51 | - | - | - | - |
| 10:00 | combined | 146 | 142 | - | - | - | - |
| 10:30 | development | 95 | 91 | 0.074 | 0.131 | 0.149 | 0.262 |
| 10:30 | reference | 51 | 51 | 0.248 | -0.254 | 0.000 | 0.000 |
| 10:30 | combined | 146 | 142 | 0.132 | 0.003 | 0.099 | 0.175 |
| 11:00 | development | 95 | 91 | -0.054 | -0.102 | -0.045 | -0.004 |
| 11:00 | reference | 51 | 51 | -0.303 | -0.159 | -0.026 | 0.055 |
| 11:00 | combined | 146 | 142 | -0.147 | -0.123 | -0.038 | 0.018 |
| 11:30 | development | 95 | 91 | 0.071 | 0.072 | 0.090 | 0.068 |
| 11:30 | reference | 51 | 51 | -0.187 | -0.204 | -0.290 | -0.296 |
| 11:30 | combined | 146 | 142 | -0.017 | -0.022 | -0.039 | -0.056 |
| 12:00 | development | 95 | 91 | 0.047 | 0.096 | -0.055 | -0.037 |
| 12:00 | reference | 51 | 51 | 0.023 | 0.009 | -0.069 | -0.126 |
| 12:00 | combined | 146 | 142 | 0.039 | 0.064 | -0.060 | -0.069 |
| 12:30 | development | 95 | 91 | 0.054 | 0.085 | 0.096 | 0.054 |
| 12:30 | reference | 51 | 51 | 0.037 | 0.067 | -0.074 | -0.091 |
| 12:30 | combined | 146 | 142 | 0.047 | 0.078 | 0.028 | -0.004 |
| 13:00 | development | 95 | 91 | -0.067 | -0.046 | -0.030 | -0.017 |
| 13:00 | reference | 51 | 51 | 0.066 | 0.086 | 0.125 | 0.148 |
| 13:00 | combined | 146 | 142 | -0.017 | 0.004 | 0.029 | 0.045 |
| 13:30 | development | 95 | 92 | -0.044 | -0.029 | -0.059 | -0.023 |
| 13:30 | reference | 51 | 51 | 0.062 | -0.030 | -0.021 | -0.078 |
| 13:30 | combined | 146 | 143 | -0.005 | -0.029 | -0.045 | -0.043 |
| 14:00 | development | 95 | 92 | 0.033 | 0.022 | -0.013 | 0.035 |
| 14:00 | reference | 51 | 51 | 0.072 | 0.069 | 0.070 | 0.029 |
| 14:00 | combined | 146 | 143 | 0.046 | 0.037 | 0.014 | 0.033 |
| 14:30 | development | 95 | 92 | -0.034 | -0.072 | -0.011 | -0.048 |
| 14:30 | reference | 51 | 51 | -0.059 | -0.056 | 0.007 | 0.080 |
| 14:30 | combined | 146 | 143 | -0.041 | -0.067 | -0.006 | -0.012 |

## Q-A1 groups

| group | period | entries | resolved | breaches | rate | MAE/emDay | d60/emDay | initial/emDay | minutes left | VIX |
|---|---|---|---|---|---|---|---|---|---|---|
| WITH | development | 2 | 2 | 0 | 0.000 | 0.325 | 0.406 | 0.448 | 188 | 17.3 |
| WITH | combined | 2 | 2 | 0 | 0.000 | 0.325 | 0.406 | 0.448 | 188 | 17.3 |
| AGAINST | development | 2 | 2 | 1 | 0.500 | 0.988 | -0.133 | 0.492 | 182 | 17.7 |
| AGAINST | combined | 2 | 2 | 1 | 0.500 | 0.988 | -0.133 | 0.492 | 182 | 17.7 |
| RANGE-EXPANSION | development | 1 | 1 | 0 | 0.000 | 0.047 | 0.515 | 0.433 | 220 | 15.1 |
| RANGE-EXPANSION | combined | 1 | 1 | 0 | 0.000 | 0.047 | 0.515 | 0.433 | 220 | 15.1 |
| RANGE-COMPRESSION | development | 1 | 1 | 0 | 0.000 | 0.384 | 0.550 | 0.535 | 200 | 18.6 |
| RANGE-COMPRESSION | combined | 1 | 1 | 0 | 0.000 | 0.384 | 0.550 | 0.535 | 200 | 18.6 |
| BROKEN-TOWARD | development | 1 | 1 | 1 | 1.000 | 0.663 | 0.171 | 0.291 | 100 | 16.8 |
| BROKEN-TOWARD | combined | 1 | 1 | 1 | 1.000 | 0.663 | 0.171 | 0.291 | 100 | 16.8 |
| BROKEN-AWAY | development | 3 | 3 | 1 | 0.333 | 0.376 | 0.561 | 0.513 | 180 | 18.6 |
| BROKEN-AWAY | reference | 1 | 1 | 0 | 0.000 | 0.116 | 0.832 | 0.529 | 195 | 17.1 |
| BROKEN-AWAY | combined | 4 | 4 | 1 | 0.250 | 0.311 | 0.629 | 0.517 | 184 | 18.3 |
| UNKNOWN (insufficient swings) | development | 59 | 59 | 8 | 0.136 | 0.341 | 0.668 | 0.670 | 335 | 17.2 |
| UNKNOWN (insufficient swings) | reference | 41 | 41 | 4 | 0.098 | 0.266 | 0.801 | 0.697 | 337 | 17.3 |
| UNKNOWN (insufficient swings) | combined | 100 | 100 | 12 | 0.120 | 0.310 | 0.723 | 0.681 | 336 | 17.2 |

## Q-B (descriptive only; M and L are later price-path labels)

Classes: {'M': 22, 'L': 12}

| flag | with L/M | without L/M | Fisher p |
|---|---|---|---|
| AGAINST at stop | 2/2 | 10/20 | 0.602 |
| WITH at stop while price moved toward the strike | 1/1 | 11/21 | 1.000 |
| BROKEN-TOWARD at stop | 2/2 | 10/20 | 0.602 |
| counter-swing formed since entry (may indicate a pause) | 2/5 | 10/17 | 1.000 |
| RECOVERY or REVERSAL during the hold | 1/2 | 11/20 | 1.000 |
| RANGE at stop | 2/1 | 10/21 | 0.279 |
| UNKNOWN at stop | 5/14 | 7/8 | 0.288 |

No SIGNAL and no exit rule follows from Q-B.
