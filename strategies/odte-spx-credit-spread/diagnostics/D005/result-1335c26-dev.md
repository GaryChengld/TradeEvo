# D005 re-score on the D015 baseline (development only) - script commit 1335c26

- Script: `scripts/d005-market-regime.py` at commit `1335c26` with `--development-only`: outcomes are built for the
  development period only, and no reference-period result is computed (criteria unchanged from
  [D005](../D005-market-regime.md)).
- Command: `python scripts/d005-market-regime.py --control <control run> --raw-dir <rawdata> --development-only`;
  exit 0, all checks PASS.
- Control run: `20261202-184054-98cce0f1`, the v3 diagnostic baseline approved 2026-12-02 (D015, corrected
  horizon window).
- Approved by the user on 2026-12-02: re-scoring with the original criteria, as a new result file. Re-scoring does
  not reopen A013. The original result `result-e2bba71.md` stays as recorded.
- Output below is unedited.
- **Change from `result-e2bba71.md`** (A013): none in development. The development statistics section is
  line-for-line identical. K1-gap, K1-range and K1-vix are INCONCLUSIVE, and there is no winner, so the question of
  the reference check does not arise.

---

# D005 market regime, stage A

## Inputs

| Run | Run ID | File | Trades | Trace rows |
|---|---|---|---|---|
| control | 20261202-184054-98cce0f1 | C:/Workspaces/sharedData/ODTE-SPX/backtest-results/20261202-184054-98cce0f1.json | 111 | 10220 |

Raw files: C:/Workspaces/sharedData/ODTE-SPX/rawdata; mode: development only

## Checks

| Check | Result | Detail |
|---|---|---|
| data range | PASS | last trade and trace date 2026-11-24 <= 2026-11-24 |
| parity trades (20261202-184054-98cce0f1) | PASS | 69 trades, the port reproduces the horizon fields |
| parity measures (20261202-184054-98cce0f1) | PASS | 69 trades, the D012 port reproduces the fixed-horizon measures |
| session open sources agree | PASS | 148 dates, no openMismatch |
| coverage | PASS | as expected |
| development binding counts | PASS | as expected |
| disputed dates | PASS | 5 dates as expected |
| K2 variants INSUFFICIENT at step 1 | PASS | each has fewer than 12 flagged dates or fewer than 8 vetoed-side trades |
| version 3 trades on flagged dates (V3 sample) | PASS | every K1 variant's flagged trades are in the V3 sample |
| raw files read | PASS | 157 dates read, none after 2026-11-24 |

Checks: PASS

## Coverage

Dates with each fact defined:

| Period | F1 | F2 | F3 | F4 |
|---|---|---|---|---|
| Development | 83 | 91 | 83 | 82 |
| Reference | 51 | 51 | 51 | 50 |

Cuts (development values only):

| Fact | lower cut | upper cut |
|---|---|---|
| F1 gap (absolute value) |  | 0.3369 |
| F2 opening move | -0.0469 | 0.1662 |
| F3 previous range |  | 0.8637 |
| F4 overnight VIX change |  | 0.0154 |

Not-evaluable dates per variant:

| Variant | Development | Reference |
|---|---|---|
| K1-gap | 14 | 0 |
| K1-range | 14 | 0 |
| K1-vix | 15 | 1 |
| K2-call | 14 | 0 |
| K2-put | 14 | 0 |

Disputed dates (5): 2026-04-16, 2026-05-20, 2026-07-28, 2026-09-16, 2026-10-02

## Binding preview (development, counts only)

| Variant | evaluable dates | flagged dates | flagged dates in H (both 10:00 candidates) | version 3 trades on flagged dates | step 1 |
|---|---|---|---|---|---|
| K1-gap | 83 | 28 | 28 | 21 | passes |
| K1-range | 83 | 28 | 28 | 23 | passes |
| K1-vix | 82 | 27 | 27 | 26 | passes |
| K2-call | 83 | 16 | 16 | 5 (calls) | INSUFFICIENT (outcomes not computed) |
| K2-put | 83 | 10 | 10 | 5 (puts) | INSUFFICIENT (outcomes not computed) |

## Development statistics (K1)

H is the paired hypothetical sample (the 10:00 call and put candidates); every H spread is hypothetical. Exclusions (rows):

| Sample | Reason | Slot | Period | rows |
|---|---|---|---|---|
| H | candidate missing | 10:00 | Development | 5 |

### K1-gap

H breach rates (hypothetical spreads, 10:00 candidates, complete paths; development, K1-gap): 28 flagged of 83 evaluable dates, 14 not evaluable

| Group (hypothetical) | ALL | CALL | PUT | ALL units (incomplete) | CALL units (incomplete) | PUT units (incomplete) |
|---|---|---|---|---|---|---|
| flagged | 7/56 (0.125) | 2/28 (0.071) | 5/28 (0.179) | 56 (0) | 28 (0) | 28 (0) |
| unflagged | 12/106 (0.113) | 7/53 (0.132) | 5/53 (0.094) | 108 (2) | 54 (1) | 54 (1) |

Risk difference (H ALL, flagged minus unflagged, hypothetical): 5/424 (+0.012)

Median minimum distance (H, hypothetical, complete paths):

| Group (hypothetical) | points | EM |
|---|---|---|
| flagged | 35.05 | 0.459 |
| unflagged | 29.69 | 0.393 |

Version 3 trades (21 on flagged dates):

| Group | breach rate (complete) | near-strike at 60 min | units | units without a complete path | units without a near60 value |
|---|---|---|---|---|---|
| flagged | 3/21 (0.143) | 4/21 (0.190) | 21 | 0 | 0 |
| other | 8/47 (0.170) | 9/47 (0.191) | 47 | 0 | 0 |

| Classification | Reason |
|---|---|
| INCONCLUSIVE | A1: flagged breach rate < 2 x unflagged rate |

### K1-range

H breach rates (hypothetical spreads, 10:00 candidates, complete paths; development, K1-range): 28 flagged of 83 evaluable dates, 14 not evaluable

| Group (hypothetical) | ALL | CALL | PUT | ALL units (incomplete) | CALL units (incomplete) | PUT units (incomplete) |
|---|---|---|---|---|---|---|
| flagged | 9/56 (0.161) | 5/28 (0.179) | 4/28 (0.143) | 56 (0) | 28 (0) | 28 (0) |
| unflagged | 10/106 (0.094) | 4/53 (0.075) | 6/53 (0.113) | 108 (2) | 54 (1) | 54 (1) |

Risk difference (H ALL, flagged minus unflagged, hypothetical): 197/2968 (+0.066)

Median minimum distance (H, hypothetical, complete paths):

| Group (hypothetical) | points | EM |
|---|---|---|
| flagged | 24.83 | 0.305 |
| unflagged | 32.83 | 0.437 |

Version 3 trades (23 on flagged dates):

| Group | breach rate (complete) | near-strike at 60 min | units | units without a complete path | units without a near60 value |
|---|---|---|---|---|---|
| flagged | 4/23 (0.174) | 5/23 (0.217) | 23 | 0 | 0 |
| other | 7/45 (0.156) | 8/45 (0.178) | 45 | 0 | 0 |

| Classification | Reason |
|---|---|
| INCONCLUSIVE | A1: flagged breach rate < 2 x unflagged rate |

### K1-vix

H breach rates (hypothetical spreads, 10:00 candidates, complete paths; development, K1-vix): 27 flagged of 82 evaluable dates, 15 not evaluable

| Group (hypothetical) | ALL | CALL | PUT | ALL units (incomplete) | CALL units (incomplete) | PUT units (incomplete) |
|---|---|---|---|---|---|---|
| flagged | 7/54 (0.130) | 2/27 (0.074) | 5/27 (0.185) | 54 (0) | 27 (0) | 27 (0) |
| unflagged | 12/108 (0.111) | 7/54 (0.130) | 5/54 (0.093) | 110 (2) | 55 (1) | 55 (1) |

Risk difference (H ALL, flagged minus unflagged, hypothetical): 1/54 (+0.019)

Median minimum distance (H, hypothetical, complete paths):

| Group (hypothetical) | points | EM |
|---|---|---|
| flagged | 30.60 | 0.407 |
| unflagged | 31.17 | 0.411 |

Version 3 trades (26 on flagged dates):

| Group | breach rate (complete) | near-strike at 60 min | units | units without a complete path | units without a near60 value |
|---|---|---|---|---|---|
| flagged | 4/26 (0.154) | 6/26 (0.231) | 26 | 0 | 0 |
| other | 7/41 (0.171) | 7/41 (0.171) | 41 | 0 | 0 |

| Classification | Reason |
|---|---|
| INCONCLUSIVE | A1: flagged breach rate < 2 x unflagged rate |

## Selection

Winner: none (no K1 variant is SUPPORTED in development)

## Outcome

NOTHING ADVANCES (no K1 variant is SUPPORTED in development)
