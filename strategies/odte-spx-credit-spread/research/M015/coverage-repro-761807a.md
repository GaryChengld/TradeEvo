# M015 Phase 2 coverage (outcome-free)

No outcome, excursion, breakout rate, strike touch, P&L, transition or duration is computed here.

## Provenance

- Commit `761807acf87e3cb0c6c8a2afb11d94a2c76c38c6`; clean True; core.autocrlf `false`; ok True.
- Design: `strategies/odte-spx-credit-spread/research/M015-opening-range-boundary-behaviour.md` sha256 `4464229d9c8364bc717ca69cbe467861f584bd532eea3bbddd1e5c40ebee1bef`.
- Scripts (12):
  - `scripts/compare-entry-candidate.py` sha256 `beedd6f57198be550ecd2bd8c399a3298dc32e1d6ffdb9ec93cccd39cdb7ef0c`
  - `scripts/d010-realized-volatility.py` sha256 `c58982bc9509c54c346d8668cc2d6bb4b8fb76b01bd6554a92c9bc1124a4e448`
  - `scripts/d012-replacement-diagnostics.py` sha256 `67e0532c4733cbf88f73c7bfa0d1668686c40eb848ddf58ef15cb0a07b67d70a`
  - `scripts/e003-rule-ablation.py` sha256 `9d8cb53a9271378bb3585d1d2bd436eaa2c77dcc6d0f4c8ae918b11db74e5e29`
  - `scripts/e009-entry-persistence.py` sha256 `8149a29407eeb9e0555c321495a4544fcaa4606913249a3d449ca5b3a1403497`
  - `scripts/e015-cross-divergence.py` sha256 `f2ed7de26b4136bf36edb62f2082e8f9171bd1854f97921d14c241239c498229`
  - `scripts/e021-coverage.py` sha256 `de0d1ad667d172bf577da146a4bb947293e14bf1363febbd926032cd7b874d56`
  - `scripts/m011-exploration.py` sha256 `ec3abfd78984a3f5d7a5508ac4a16e4e81efaa58a1800e20ac13d55d604bd1f8`
  - `scripts/m011-v3-diagnosis.py` sha256 `d32bb3a03ab6e9c69c174fb1b475e8d670b31d84eef64cc470e2dddaca8a0955`
  - `scripts/m012-structure.py` sha256 `c88571c41d017c77692c9a74625d75283aa1a347495e2d639545cde398c4ecf3`
  - `scripts/m015-or-boundary-check.py` sha256 `1b59ecad3ded78601df3d71707424851677ae38e07a3600b01dd7ce5b699b43c`
  - `scripts/m015-or-boundary.py` sha256 `c4e1c64edbca7a177c234658ec574124ed164d65f28fbfcbe668d6e4473fcd31`
- Inputs: {'coverage-input-e096ea0.json': '7596a84bf692aa1b145f171d85169d65af656684d62a85e239f616752aa3c210', 'extractedSource': {'runId': '20261204-011356-60461730', 'sha256': '55c1a97a4464a612076a897fdfd58d132f2cf7ca4fadd2115aaa4da7515a3b60'}}.
- Environment: {'python': '3.12.10', 'numpy': '1.26.4'}.
- Raw files: 148, overall SHA-256 `90076494fa782c314d26a226cb68443f344929e21af3e08f13fa78422fefdbb2`.
- Read guard: last open 2026-11-24, latest date read 2026-11-24.
- Second replay: {'daysChecked': 146, 'mismatchDays': 0}.

## 1. Opening range

| period | class | days |
|---|---|---|
| development | FULL | 46 |
| development | SHORT | 49 |
| development | engine data error | 2 |
| reference | FULL | 25 |
| reference | SHORT | 26 |

Dropped bar records: 0 []
Missing bars 10:00-15:55 on usable days: {'development': 1, 'reference': 0}; AMBIGUOUS bars: {'development': 4, 'reference': 5}; history errors: [].
Steps skipped for observations: {'VIX unknown': 410, 'no current bar': 2}; observations (side-steps 10:05-14:40): 15940.

## 2. Events

| type | side | period | range | events | days |
|---|---|---|---|---|---|
| BREAK | HIGH | development | FULL | 62 | 32 |
| BREAK | HIGH | development | SHORT | 105 | 39 |
| BREAK | HIGH | reference | FULL | 32 | 16 |
| BREAK | HIGH | reference | SHORT | 56 | 18 |
| BREAK | LOW | development | FULL | 78 | 28 |
| BREAK | LOW | development | SHORT | 86 | 25 |
| BREAK | LOW | reference | FULL | 45 | 17 |
| BREAK | LOW | reference | SHORT | 40 | 16 |
| BREAKOUT_REVERSAL | HIGH | development | FULL | 32 | 21 |
| BREAKOUT_REVERSAL | HIGH | development | SHORT | 57 | 25 |
| BREAKOUT_REVERSAL | HIGH | reference | FULL | 14 | 8 |
| BREAKOUT_REVERSAL | HIGH | reference | SHORT | 27 | 12 |
| BREAKOUT_REVERSAL | LOW | development | FULL | 37 | 20 |
| BREAKOUT_REVERSAL | LOW | development | SHORT | 46 | 19 |
| BREAKOUT_REVERSAL | LOW | reference | FULL | 23 | 13 |
| BREAKOUT_REVERSAL | LOW | reference | SHORT | 21 | 13 |
| FAILED_BREAKOUT | HIGH | development | FULL | 16 | 13 |
| FAILED_BREAKOUT | HIGH | development | SHORT | 22 | 17 |
| FAILED_BREAKOUT | HIGH | reference | FULL | 8 | 6 |
| FAILED_BREAKOUT | HIGH | reference | SHORT | 20 | 13 |
| FAILED_BREAKOUT | LOW | development | FULL | 25 | 14 |
| FAILED_BREAKOUT | LOW | development | SHORT | 28 | 13 |
| FAILED_BREAKOUT | LOW | reference | FULL | 13 | 10 |
| FAILED_BREAKOUT | LOW | reference | SHORT | 9 | 6 |
| HOLD | HIGH | development | FULL | 45 | 28 |
| HOLD | HIGH | development | SHORT | 82 | 36 |
| HOLD | HIGH | reference | FULL | 24 | 13 |
| HOLD | HIGH | reference | SHORT | 34 | 16 |
| HOLD | LOW | development | FULL | 53 | 26 |
| HOLD | LOW | development | SHORT | 58 | 25 |
| HOLD | LOW | reference | FULL | 31 | 16 |
| HOLD | LOW | reference | SHORT | 31 | 15 |
| PRESSURE | HIGH | development | FULL | 9 | 7 |
| PRESSURE | HIGH | development | SHORT | 29 | 12 |
| PRESSURE | HIGH | reference | FULL | 8 | 7 |
| PRESSURE | HIGH | reference | SHORT | 7 | 4 |
| PRESSURE | LOW | development | FULL | 18 | 11 |
| PRESSURE | LOW | development | SHORT | 20 | 12 |
| PRESSURE | LOW | reference | FULL | 22 | 12 |
| PRESSURE | LOW | reference | SHORT | 11 | 8 |
| REJECTION | HIGH | development | FULL | 11 | 11 |
| REJECTION | HIGH | development | SHORT | 20 | 16 |
| REJECTION | HIGH | reference | FULL | 9 | 7 |
| REJECTION | HIGH | reference | SHORT | 19 | 15 |
| REJECTION | LOW | development | FULL | 18 | 14 |
| REJECTION | LOW | development | SHORT | 26 | 19 |
| REJECTION | LOW | reference | FULL | 14 | 10 |
| REJECTION | LOW | reference | SHORT | 9 | 9 |
| RETEST_HELD | HIGH | development | FULL | 40 | 15 |
| RETEST_HELD | HIGH | development | SHORT | 49 | 17 |
| RETEST_HELD | HIGH | reference | FULL | 20 | 6 |
| RETEST_HELD | HIGH | reference | SHORT | 26 | 12 |
| RETEST_HELD | LOW | development | FULL | 44 | 14 |
| RETEST_HELD | LOW | development | SHORT | 27 | 16 |
| RETEST_HELD | LOW | reference | FULL | 21 | 7 |
| RETEST_HELD | LOW | reference | SHORT | 19 | 10 |
| TEST | HIGH | development | FULL | 23 | 20 |
| TEST | HIGH | development | SHORT | 51 | 29 |
| TEST | HIGH | reference | FULL | 20 | 12 |
| TEST | HIGH | reference | SHORT | 39 | 18 |
| TEST | LOW | development | FULL | 46 | 23 |
| TEST | LOW | development | SHORT | 46 | 24 |
| TEST | LOW | reference | FULL | 29 | 14 |
| TEST | LOW | reference | SHORT | 22 | 15 |

First usable time:

| type | side | period | first usable |
|---|---|---|---|
| BREAK | HIGH | development | 10:05 |
| BREAK | HIGH | reference | 10:05 |
| BREAK | LOW | development | 10:05 |
| BREAK | LOW | reference | 10:05 |
| BREAKOUT_REVERSAL | HIGH | development | 10:25 |
| BREAKOUT_REVERSAL | HIGH | reference | 10:20 |
| BREAKOUT_REVERSAL | LOW | development | 10:20 |
| BREAKOUT_REVERSAL | LOW | reference | 10:15 |
| FAILED_BREAKOUT | HIGH | development | 10:10 |
| FAILED_BREAKOUT | HIGH | reference | 10:10 |
| FAILED_BREAKOUT | LOW | development | 10:10 |
| FAILED_BREAKOUT | LOW | reference | 10:35 |
| HOLD | HIGH | development | 10:10 |
| HOLD | HIGH | reference | 10:10 |
| HOLD | LOW | development | 10:10 |
| HOLD | LOW | reference | 10:10 |
| PRESSURE | HIGH | development | 10:10 |
| PRESSURE | HIGH | reference | 10:15 |
| PRESSURE | LOW | development | 10:10 |
| PRESSURE | LOW | reference | 10:10 |
| REJECTION | HIGH | development | 10:10 |
| REJECTION | HIGH | reference | 10:10 |
| REJECTION | LOW | development | 10:10 |
| REJECTION | LOW | reference | 10:10 |
| RETEST_HELD | HIGH | development | 10:15 |
| RETEST_HELD | HIGH | reference | 10:15 |
| RETEST_HELD | LOW | development | 10:15 |
| RETEST_HELD | LOW | reference | 10:15 |
| TEST | HIGH | development | 10:05 |
| TEST | HIGH | reference | 10:05 |
| TEST | LOW | development | 10:05 |
| TEST | LOW | reference | 10:05 |

Usable time of day (clock hour):

| type | hour | events |
|---|---|---|
| BREAK | 10h | 186 |
| BREAK | 11h | 96 |
| BREAK | 12h | 66 |
| BREAK | 13h | 52 |
| BREAK | 14h | 49 |
| BREAK | 15h | 50 |
| BREAK | 16h | 5 |
| BREAKOUT_REVERSAL | 10h | 46 |
| BREAKOUT_REVERSAL | 11h | 54 |
| BREAKOUT_REVERSAL | 12h | 55 |
| BREAKOUT_REVERSAL | 13h | 33 |
| BREAKOUT_REVERSAL | 14h | 34 |
| BREAKOUT_REVERSAL | 15h | 30 |
| BREAKOUT_REVERSAL | 16h | 5 |
| FAILED_BREAKOUT | 10h | 50 |
| FAILED_BREAKOUT | 11h | 28 |
| FAILED_BREAKOUT | 12h | 17 |
| FAILED_BREAKOUT | 13h | 17 |
| FAILED_BREAKOUT | 14h | 14 |
| FAILED_BREAKOUT | 15h | 13 |
| FAILED_BREAKOUT | 16h | 2 |
| HOLD | 10h | 114 |
| HOLD | 11h | 83 |
| HOLD | 12h | 48 |
| HOLD | 13h | 39 |
| HOLD | 14h | 36 |
| HOLD | 15h | 32 |
| HOLD | 16h | 6 |
| PRESSURE | 10h | 57 |
| PRESSURE | 11h | 15 |
| PRESSURE | 12h | 8 |
| PRESSURE | 13h | 13 |
| PRESSURE | 14h | 18 |
| PRESSURE | 15h | 11 |
| PRESSURE | 16h | 2 |
| REJECTION | 10h | 45 |
| REJECTION | 11h | 23 |
| REJECTION | 12h | 15 |
| REJECTION | 13h | 11 |
| REJECTION | 14h | 18 |
| REJECTION | 15h | 12 |
| REJECTION | 16h | 2 |
| RETEST_HELD | 10h | 44 |
| RETEST_HELD | 11h | 61 |
| RETEST_HELD | 12h | 45 |
| RETEST_HELD | 13h | 27 |
| RETEST_HELD | 14h | 24 |
| RETEST_HELD | 15h | 40 |
| RETEST_HELD | 16h | 5 |
| TEST | 10h | 105 |
| TEST | 11h | 45 |
| TEST | 12h | 29 |
| TEST | 13h | 27 |
| TEST | 14h | 38 |
| TEST | 15h | 28 |
| TEST | 16h | 4 |

Minutes from origin to usable (age at availability):

| type | n | median | max |
|---|---|---|---|
| BREAK | 504 | 5.0 | 5 |
| BREAKOUT_REVERSAL | 257 | 25 | 355 |
| FAILED_BREAKOUT | 141 | 10 | 10 |
| HOLD | 358 | 10.0 | 10 |
| PRESSURE | 124 | 10.0 | 45 |
| REJECTION | 126 | 12.5 | 50 |
| RETEST_HELD | 246 | 25.0 | 355 |
| TEST | 276 | 5.0 | 5 |

VIX / ADD known at the usable step (type, VIX, ADD): [{'key': ['BREAK', False, False], 'n': 17}, {'key': ['BREAK', True, True], 'n': 487}, {'key': ['BREAKOUT_REVERSAL', False, False], 'n': 10}, {'key': ['BREAKOUT_REVERSAL', True, True], 'n': 247}, {'key': ['FAILED_BREAKOUT', False, False], 'n': 4}, {'key': ['FAILED_BREAKOUT', True, True], 'n': 137}, {'key': ['HOLD', False, False], 'n': 13}, {'key': ['HOLD', True, False], 'n': 1}, {'key': ['HOLD', True, True], 'n': 344}, {'key': ['PRESSURE', False, False], 'n': 2}, {'key': ['PRESSURE', True, True], 'n': 122}, {'key': ['REJECTION', False, False], 'n': 2}, {'key': ['REJECTION', True, True], 'n': 124}, {'key': ['RETEST_HELD', False, False], 'n': 7}, {'key': ['RETEST_HELD', True, True], 'n': 239}, {'key': ['TEST', False, False], 'n': 5}, {'key': ['TEST', True, True], 'n': 271}]
Newest pullback status at PRESSURE: {'AMBIGUOUS': 108, 'CONFIRMED': 16}; shrinking flags: {'NOT_APPLICABLE': 87, 'UNKNOWN': 36, 'NOT_SHRINKING': 1}.
TWO_SIDED (period, range, bucket when available): [{'key': ['development', 'FULL', '10:05-10:55'], 'n': 2}, {'key': ['development', 'FULL', '11:00-12:55'], 'n': 4}, {'key': ['development', 'FULL', '13:00-14:40'], 'n': 7}, {'key': ['development', 'FULL', 'after 14:40'], 'n': 2}, {'key': ['development', 'FULL', 'no'], 'n': 31}, {'key': ['development', 'SHORT', '10:05-10:55'], 'n': 2}, {'key': ['development', 'SHORT', '11:00-12:55'], 'n': 9}, {'key': ['development', 'SHORT', '13:00-14:40'], 'n': 4}, {'key': ['development', 'SHORT', 'no'], 'n': 34}, {'key': ['reference', 'FULL', '10:05-10:55'], 'n': 1}, {'key': ['reference', 'FULL', '11:00-12:55'], 'n': 6}, {'key': ['reference', 'FULL', 'after 14:40'], 'n': 1}, {'key': ['reference', 'FULL', 'no'], 'n': 17}, {'key': ['reference', 'SHORT', '10:05-10:55'], 'n': 1}, {'key': ['reference', 'SHORT', '11:00-12:55'], 'n': 4}, {'key': ['reference', 'SHORT', '13:00-14:40'], 'n': 3}, {'key': ['reference', 'SHORT', 'after 14:40'], 'n': 1}, {'key': ['reference', 'SHORT', 'no'], 'n': 17}]

## 3. v3 entries (state and events usable at the entry step)

| time | side | entries |
|---|---|---|
| 10:00 | CALL | 24 |
| 10:00 | PUT | 35 |
| after 10:00 | CALL | 25 |
| after 10:00 | PUT | 27 |

| time | side | own side state | other side state | entries |
|---|---|---|---|---|
| 10:00 | CALL | UNTESTED | UNTESTED | 24 |
| 10:00 | PUT | UNTESTED | UNTESTED | 35 |
| after 10:00 | CALL | FAILED | BREAK_PENDING | 1 |
| after 10:00 | CALL | FAILED | UNTESTED | 1 |
| after 10:00 | CALL | HELD | UNTESTED | 4 |
| after 10:00 | CALL | REJECTED | HELD | 1 |
| after 10:00 | CALL | REVERSED | HELD | 1 |
| after 10:00 | CALL | REVERSED | UNTESTED | 3 |
| after 10:00 | CALL | UNTESTED | BREAK_PENDING | 1 |
| after 10:00 | CALL | UNTESTED | HELD | 2 |
| after 10:00 | CALL | UNTESTED | PRESSURE | 1 |
| after 10:00 | CALL | UNTESTED | TESTED | 1 |
| after 10:00 | CALL | UNTESTED | UNTESTED | 9 |
| after 10:00 | PUT | BREAK_PENDING | UNTESTED | 1 |
| after 10:00 | PUT | FAILED | UNTESTED | 1 |
| after 10:00 | PUT | HELD | UNTESTED | 4 |
| after 10:00 | PUT | REJECTED | BREAK_PENDING | 2 |
| after 10:00 | PUT | REJECTED | UNTESTED | 3 |
| after 10:00 | PUT | REVERSED | REJECTED | 1 |
| after 10:00 | PUT | REVERSED | UNTESTED | 1 |
| after 10:00 | PUT | UNTESTED | BREAK_PENDING | 3 |
| after 10:00 | PUT | UNTESTED | FAILED | 1 |
| after 10:00 | PUT | UNTESTED | HELD | 4 |
| after 10:00 | PUT | UNTESTED | TESTED | 1 |
| after 10:00 | PUT | UNTESTED | UNTESTED | 5 |

| time | side | boundary | event usable at entry | entries |
|---|---|---|---|---|
| after 10:00 | CALL | other | BREAK | 7 |
| after 10:00 | CALL | other | BREAKOUT_REVERSAL | 2 |
| after 10:00 | CALL | other | FAILED_BREAKOUT | 2 |
| after 10:00 | CALL | other | HOLD | 6 |
| after 10:00 | CALL | other | PRESSURE | 2 |
| after 10:00 | CALL | other | REJECTION | 2 |
| after 10:00 | CALL | other | RETEST_HELD | 2 |
| after 10:00 | CALL | other | TEST | 5 |
| after 10:00 | CALL | own | BREAK | 10 |
| after 10:00 | CALL | own | BREAKOUT_REVERSAL | 4 |
| after 10:00 | CALL | own | FAILED_BREAKOUT | 5 |
| after 10:00 | CALL | own | HOLD | 8 |
| after 10:00 | CALL | own | PRESSURE | 1 |
| after 10:00 | CALL | own | REJECTION | 1 |
| after 10:00 | CALL | own | RETEST_HELD | 3 |
| after 10:00 | CALL | own | TEST | 5 |
| after 10:00 | PUT | other | BREAK | 10 |
| after 10:00 | PUT | other | FAILED_BREAKOUT | 3 |
| after 10:00 | PUT | other | HOLD | 4 |
| after 10:00 | PUT | other | PRESSURE | 2 |
| after 10:00 | PUT | other | REJECTION | 2 |
| after 10:00 | PUT | other | TEST | 6 |
| after 10:00 | PUT | own | BREAK | 9 |
| after 10:00 | PUT | own | BREAKOUT_REVERSAL | 4 |
| after 10:00 | PUT | own | FAILED_BREAKOUT | 3 |
| after 10:00 | PUT | own | HOLD | 8 |
| after 10:00 | PUT | own | PRESSURE | 3 |
| after 10:00 | PUT | own | REJECTION | 6 |
| after 10:00 | PUT | own | RETEST_HELD | 2 |
| after 10:00 | PUT | own | TEST | 9 |

| time | side | latest own-side event | its age | entries |
|---|---|---|---|---|
| 10:00 | CALL | none | - | 24 |
| 10:00 | PUT | none | - | 35 |
| after 10:00 | CALL | BREAKOUT_REVERSAL | 0-25 | 4 |
| after 10:00 | CALL | FAILED_BREAKOUT | 0-25 | 1 |
| after 10:00 | CALL | FAILED_BREAKOUT | >=90 | 1 |
| after 10:00 | CALL | HOLD | 30-85 | 2 |
| after 10:00 | CALL | HOLD | >=90 | 2 |
| after 10:00 | CALL | REJECTION | 30-85 | 1 |
| after 10:00 | CALL | none | - | 14 |
| after 10:00 | PUT | BREAK | 0-25 | 1 |
| after 10:00 | PUT | BREAKOUT_REVERSAL | 0-25 | 1 |
| after 10:00 | PUT | BREAKOUT_REVERSAL | 30-85 | 1 |
| after 10:00 | PUT | FAILED_BREAKOUT | 0-25 | 1 |
| after 10:00 | PUT | HOLD | 30-85 | 1 |
| after 10:00 | PUT | HOLD | >=90 | 2 |
| after 10:00 | PUT | REJECTION | 0-25 | 5 |
| after 10:00 | PUT | RETEST_HELD | 0-25 | 1 |
| after 10:00 | PUT | none | - | 14 |

## 4. Position monitoring

not in the approved coverage scope (section 7.1); not computed.

## 5-7. Matched controls, redundancy and eligibility

Tercile cutpoints (development only): {'INSIDE': {'10:05-10:55': [0.2676412785780545, 0.4768376372477453], '11:00-12:55': [0.261097436332709, 0.5193381807903903], '13:00-14:40': [0.2639631579429268, 0.49570188618777195]}, 'BEYOND': {'10:05-10:55': [-0.2967678405110319, -0.13346073691284543], '11:00-12:55': [-0.6463680971677738, -0.25259771038852336], '13:00-14:40': [-0.8003962824340306, -0.3727119091165179]}, 'OPPOSITE': {'10:05-10:55': [0.7966577580675296, 1.2049951464464916], '11:00-12:55': [0.981882246051425, 1.4995728754102207], '13:00-14:40': [1.1293766636919123, 1.637028484175275]}}

| H | event | first-event funnel | matching counts | event days dev / ref | controls per event | control-day reuse | Spearman rho | stop rule |
|---|---|---|---|---|---|---|---|---|
| H1 | REJECTION | {'observation': 85, 'VIX unknown at T': 1, 'outside 10:05-14:40': 15} | {'events': 85, 'fewer than 3 controls': 7, 'event location differs': 6} | 40 / 19 | {'min': 3, 'median': 8.0} | {'days': 127, 'median': 4, 'max': 22} | development: VWAP -0.208, mom -0.216, n 560; reference: VWAP -0.189, mom -0.160, n 145 | proceed |
| H2 | PRESSURE | {'observation': 65, 'VIX unknown at T': 2, 'outside 10:05-14:40': 6} | {'events': 65, 'fewer than 3 controls': 9} | 31 / 18 | {'min': 3, 'median': 8.5} | {'days': 112, 'median': 5.0, 'max': 17} | development: VWAP 0.059, mom -0.003, n 364; reference: VWAP 0.077, mom -0.034, n 108 | proceed |
| H3 | HOLD | {'VIX unknown at T': 5, 'observation': 166, 'outside 10:05-14:40': 4} | {'events': 166, 'fewer than 3 controls': 140} | 17 / 9 | {'min': 3, 'median': 4.0} | {'days': 52, 'median': 2.0, 'max': 5} | development: VWAP -0.134, mom 0.056, n 62; reference: VWAP 0.095, mom 0.124, n 22 | INSUFFICIENT EVIDENCE |
| H4 | FAILED_BREAKOUT | {'observation': 85, 'VIX unknown at T': 3, 'outside 10:05-14:40': 4} | {'events': 85, 'fewer than 3 controls': 13, 'event location differs': 1} | 50 / 17 | {'min': 3, 'median': 7} | {'days': 113, 'median': 5, 'max': 26} | development: VWAP 0.127, mom 0.070, n 385; reference: VWAP 0.147, mom 0.066, n 95 | proceed |

H1 by period and side:

| period | side | events | event days | control obs | control days |
|---|---|---|---|---|---|
| development | HIGH | 23 | 23 | 282 | 77 |
| development | LOW | 27 | 27 | 295 | 80 |
| reference | HIGH | 11 | 11 | 58 | 34 |
| reference | LOW | 11 | 11 | 69 | 32 |

Control states at T: {'UNTESTED': 436, 'REVERSED': 82, 'FAILED': 88, 'TESTED': 66, 'PRESSURE': 32}

H2 by period and side:

| period | side | events | event days | control obs | control days |
|---|---|---|---|---|---|
| development | HIGH | 17 | 17 | 284 | 68 |
| development | LOW | 19 | 19 | 183 | 59 |
| reference | HIGH | 9 | 9 | 57 | 26 |
| reference | LOW | 11 | 11 | 72 | 19 |

Control states at T: {'UNTESTED': 279, 'REVERSED': 73, 'FAILED': 72, 'REJECTED': 67, 'TESTED': 105}

H3 by period and side:

| period | side | events | event days | control obs | control days |
|---|---|---|---|---|---|
| development | HIGH | 13 | 13 | 61 | 30 |
| development | LOW | 4 | 4 | 16 | 12 |
| reference | HIGH | 7 | 7 | 21 | 9 |
| reference | LOW | 2 | 2 | 8 | 4 |

Control states at T: {'BREAK_PENDING': 106}

H4 by period and side:

| period | side | events | event days | control obs | control days |
|---|---|---|---|---|---|
| development | HIGH | 29 | 29 | 401 | 60 |
| development | LOW | 24 | 24 | 193 | 54 |
| reference | HIGH | 11 | 11 | 64 | 25 |
| reference | LOW | 7 | 7 | 58 | 19 |

Control states at T: {'REJECTED': 96, 'UNTESTED': 343, 'REVERSED': 114, 'PRESSURE': 62, 'TESTED': 101}

At the base-cell stops (states only, no M/L): {'groups': {'BROKEN-TOWARD': 24, 'UNTESTED': 7, 'RESOLVED-AWAY': 3}, 'stops': 34, 'identified': 34}

Strike distance (Q5, outcome-free): {'k': 0.6974561710594372, 'kPts': 51.9399999999996, 'terciles': [0.6672046513034909, 0.7343440836295828]}

