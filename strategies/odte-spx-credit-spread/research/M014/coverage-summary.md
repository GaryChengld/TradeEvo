# M014 / E021 Phase 1: coverage count — summary for review (2026-12-04)

This summarizes the raw report `coverage.md` / `coverage.json`, which is the record.

**Scope of the run**
- It was outcome-free. No P&L, exit, strike, M/L label or bar after 09:55 was used. The only trace fields read are
  `spx`, `vwap`, `spxVsVwapPct` and `emDay`, at each entry step and at each day's 10:00 step.
- The formal count ran once. No definition or threshold was changed.
- The scripts are uncommitted, by the user's instruction. Their SHA-256 values are recorded instead.

## 1. Provenance

- **Code:** Git HEAD `431a1b8`; the working tree has uncommitted Phase 1 scripts.
  - `scripts/e021-coverage.py`: `de0d1ad667d172bf577da146a4bb947293e14bf1363febbd926032cd7b874d56`.
  - `scripts/e021-coverage-check.py`: `0cc7da85890e1a0cbd4c73b04fa247dc0398ae27f5bbc8f8c81a36d4a57fa513`.
    It was written independently from the same rules, without access to the main script.
  - Synthetic tests: 11 for the main script and 26 for the check script. All pass.
- **Base run:** `20261204-011356-60461730.json`, SHA-256
  `55c1a97a4464a612076a897fdfd58d132f2cf7ca4fadd2115aaa4da7515a3b60`, the same as recorded in A025.
- **Extraction:** `coverage-input.json`, SHA-256 `00bb3ea8261d84b4bfea12c8a16d1a3640eaccea2704b64061cca393551ab653`.
  It holds 111 entries, the 146 steps at 10:00, and the two excluded dates.
- **Raw files:** 148 files, 2026-04-01 … 2026-11-24. The overall SHA-256 is
  `90076494fa782c314d26a226cb68443f344929e21af3e08f13fa78422fefdbb2`, identical to M012's Q0. No file after the seal
  was read.
- **Outputs:**

  | file | SHA-256 |
  |---|---|
  | `coverage-check.json` | `613de47287114fd3bd3353a07c9c3dad79bc74321167ebe962ea3483b70c9404` |
  | `coverage.json` | `3fca262bf4883a9164064262a820056712cdbf91d654a6d7ca2b6434b447340d` |
  | `coverage.md` | `914a0c5598ccb25f05e05c37814cb3f73a65c665f95245eefee083ca84136666` |

- **Independent count:** it agrees on every day (status, reason, 09:30 presence, High, Low), on every raw-file hash,
  and on every entry (status, reason, position, blocked, VWAP agreement).

## 2. Acceptance criteria: ALL PASS

| # | Result | Detail |
|---|---|---|
| A1 | PASS | 148 files: 71 with a 09:30 bar (FULL), 77 without (SHORT). Every range is COMPLETE, with no UNKNOWN day. No range uses a bar after 09:55. The independent count agrees. |
| A2 | PASS | Development 69 / 69 covered (56 needed); reference 42 / 42 (34 needed). |
| A3 | PASS | 24 blocked: development 18, reference 6 (at least 10 combined and 4 per period needed). |
| A4 | PASS | 15 of the blocked trades were on the VWAP side (at least 5 needed). |
| A5 | PASS | 24 / 111 = 21.6 % blocked (at most 50 % allowed). |

**The two sample scopes, kept apart (A1)**

| | development | reference | combined |
|---|---|---|---|
| D013a raw files: FULL / SHORT | 46 / 51 | 25 / 26 | 71 / 77 (148) |
| v3 valid days: FULL / SHORT | 46 / 49 | 25 / 26 | 71 / 75 (146) |

- Two days are excluded from the v3 scope. Both are SHORT days, and the engine recorded a data error on each in
  `other_indexes_history`:
  - 2026-04-01: duplicate or out-of-order time at index 6 (09:10);
  - 2026-04-02: duplicate or out-of-order time at index 3 (09:00).
- v3 has no entry on either day.

## 3. Coverage and blocking by period and range type

| | development | reference | combined |
|---|---|---|---|
| entries covered (FULL / SHORT) | 69 (33 / 36) | 42 (19 / 23) | 111 (52 / 59) |
| blocked | 18 (26.1 %) | 6 (14.3 %) | 24 (21.6 %) |
| FULL: blocked / covered | 10 / 33 (30 %) | 1 / 19 (5 %) | 11 / 52 (21 %) |
| SHORT: blocked / covered | 8 / 36 (22 %) | 5 / 23 (22 %) | 13 / 59 (22 %) |
| CALL: blocked / covered | 12 / 34 | 3 / 15 | 15 / 49 (31 %) |
| PUT: blocked / covered | 6 / 35 | 3 / 27 | 9 / 62 (15 %) |

- **Position of covered entries:** no entry is exactly at Mid.

  | type | above | upper half | lower half | below |
  |---|---|---|---|---|
  | FULL | 3 | 25 | 19 | 5 |
  | SHORT | 10 | 30 | 13 | 6 |

- **Entry times of the blocked trades:**
  - 10:00: 7 (development 5, reference 2);
  - 10:05–10:55: 7;
  - 11:00 and later: 10, spread between 11:05 and 14:10.

## 4. Relation to v3's VWAP rule (descriptive, not criteria)

**Composition of the 24 blocked trades.** It falls into two exact groups.
1. **All 9 of v3's counter-VWAP entries** (v3's side against the VWAP side; development 7, reference 2) are blocked.
   On this sample, E021 contains a full veto of v3's counter-VWAP trades.
2. **15 VWAP-side entries** (development 11, reference 4) are blocked. On each, SPX lay between VWAP and OR Mid, so
   OR Mid and VWAP were on opposite sides of SPX.
   - These are the guard's only addition beyond the VWAP rule.
   - The 15 are exactly the covered entries where OR Mid and VWAP were on opposite sides of SPX.

**Same side or opposite side of SPX, at entries**
- OR Mid and VWAP were on the same side of SPX at 96 of 111 entries (86 %).
- They were on opposite sides at 15:

  | | development | reference |
  |---|---|---|
  | FULL | 7 / 33 | 0 / 19 |
  | SHORT | 4 / 36 | 4 / 23 |

**OR Mid − VWAP at entries**
- The distance is small. The median |OR Mid − VWAP| is 0.023 `emDay` (FULL) and 0.024 `emDay` (SHORT).
- The median signed distance is −0.035 pts (FULL) and −0.63 pts (SHORT).
- The largest gaps are about 0.36–0.71 `emDay`.

**Extra information by range type**
- FULL blocks 11 trades, 7 of them on the VWAP side. All 7 are in development; in reference FULL blocks 1 trade and
  adds none.
- SHORT blocks 13 trades, 8 of them on the VWAP side: development 4, reference 4.

**Reading.** A4's pass shows only that E021 is not a pure copy of the VWAP rule. It does not show that the opening
range predicts anything, or that removing these trades helps. In Phase 3, the blocked set mixes two different kinds of
trade (point 1 and point 2 above).

## 5. OR Width (valid days, by type; never pooled)

| | FULL median (q25–q75) | SHORT median (q25–q75) |
|---|---|---|
| points | 25.2 (20.2–34.6), n 71 | 19.5 (15.0–25.6), n 75 |
| / `emDay` | 0.32 (0.25–0.41), n 69 | 0.25 (0.19–0.33), n 73 |

- As expected, SHORT ranges are narrower: they lack the first 5 minutes.
- Four days have no `emDay` at their 10:00 step (2026-04-07, 04-14, 05-05 and 05-18). They are missing only from the
  / `emDay` row. This does not affect the guard, which does not use `emDay`.

## 6. Points for the user's decision (none acted on)

1. **Phase 1 result.** All of A1–A5 pass, and E021 is not stopped at coverage. Moving to Phase 2 (engine
   implementation) needs separate approval.
2. **Reporting the two kinds of blocked trade (suggestion).** If Phase 3 is approved, the blocked trades could also be
   reported in two groups: the 9 counter-VWAP trades and the 15 VWAP-side trades. This would be descriptive only. The
   pre-specified criteria in design §6 stay unchanged.
   - This is only a proposal. It would have to be decided before any outcome is read.
   - The groups were found in this count, so they are not independent hypotheses.
3. **Imbalance across periods.** Blocking falls from 26 % in development to 14 % in reference. In reference, FULL
   blocks only 1 trade. Results will rest on few reference trades (6), which is a limit of the evidence and is not
   corrected.
