# M015 Phase 2 coverage — summary for review (2026-12-04)

This summarizes the raw report `coverage-e096ea0.md` / `coverage-e096ea0.json`, which is the record.

**What it is.**
- The coverage is outcome-free. No outcome, excursion, breakout rate, strike touch, P&L, transition or duration was
  computed.
- It ran once. No definition, parameter or threshold was changed before, during or after it.

## 1. Provenance

**Code**
- A separate clone (`git clone -c core.autocrlf=false`) at `e096ea027939af9fd9617be73d8e97eddac4dd86`.
  - The working tree was clean before and after every step.
  - The report records `ok: true`, `clean: true` and `autocrlf: false`.
- The clone's tests passed before the run:

  | Test file | Tests |
  |---|---|
  | `test_m015_or_boundary` | 59 |
  | `test_m012_structure` | 61 |
  | `test_m012_structure_check` | 19 |
  | `test_e021_coverage` | 11 |
  | `test_m011_v3_diagnosis` | 50 |
  | `test_m007_block_bootstrap_check` | 31 |

- Design document `M015-opening-range-boundary-behaviour.md` at that commit: sha256
  `0f1eb7dc6aec64e0fef30c762f18886c0f0cd91095c2820b10ade189bedd5d73` (recorded in the report).

**Defect in the report's script binding (found when reading the report).**
- `code_binding()` records only `m015-or-boundary.py` (sha256 `9f71f689…555501b`).
- The helper scripts are loaded with `importlib` without being registered in `sys.modules`, so the function does
  not see them. The synthetic end-to-end test did not catch this, because the test registers the second replay
  itself.
- The run itself is not affected. The clean clone and the commit fix every script. Every file it loaded at
  `e096ea0` is listed here, from the clean clone:

| Script | sha256 |
|---|---|
| m015-or-boundary.py | 9f71f689158dc9fa9c6052d759113f8b96d17314afdcffdd50a32c5ab555501b |
| m015-or-boundary-check.py | 1b59ecad3ded78601df3d71707424851677ae38e07a3600b01dd7ce5b699b43c |
| m012-structure.py | c88571c41d017c77692c9a74625d75283aa1a347495e2d639545cde398c4ecf3 (= M012's record) |
| e021-coverage.py | de0d1ad667d172bf577da146a4bb947293e14bf1363febbd926032cd7b874d56 |
| m011-v3-diagnosis.py | d32bb3a03ab6e9c69c174fb1b475e8d670b31d84eef64cc470e2dddaca8a0955 |
| m011-exploration.py | ec3abfd78984a3f5d7a5508ac4a16e4e81efaa58a1800e20ac13d55d604bd1f8 |
| d010-realized-volatility.py | c58982bc9509c54c346d8668cc2d6bb4b8fb76b01bd6554a92c9bc1124a4e448 |
| d012-replacement-diagnostics.py | 67e0532c4733cbf88f73c7bfa0d1668686c40eb848ddf58ef15cb0a07b67d70a |
| compare-entry-candidate.py | beedd6f57198be550ecd2bd8c399a3298dc32e1d6ffdb9ec93cccd39cdb7ef0c |
| e003-rule-ablation.py | 9d8cb53a9271378bb3585d1d2bd436eaa2c77dcc6d0f4c8ae918b11db74e5e29 |
| e009-entry-persistence.py | 8149a29407eeb9e0555c321495a4544fcaa4606913249a3d449ca5b3a1403497 |
| e015-cross-divergence.py | f2ed7de26b4136bf36edb62f2082e8f9171bd1854f97921d14c241239c498229 |

- The fix is to record the path of every file `_load` opens, with a test that runs the binding in a fresh process.
  It changes a script, so it needs a new commit. §12 requires scoring to run from the coverage's scripts, so
  coverage would then rerun from that commit, and its values would be identical. Not done, pending the user.

**Inputs**
- **Base run:** `20261204-011356-60461730.json`, sha256 `55c1a97a…7515a3b60`, the same as in A025 and M012.
- **Extraction** (`extract`): `coverage-input-e096ea0.json`, sha256 `7596a84b…2aa3c210`.
  - 111 entries with date, entryTime, side, spx, shortStrike and entryEmPts only.
  - 34 stops with date, entryTime, side and stopTime only.
  - The engine's data-error dates: 2026-04-01 and 2026-04-02.
- **Raw files:** 148, 2026-04-01 … 2026-11-24.
  - The overall sha256 is `90076494…2fefdbb2`, the same as M012's Q0.
  - The latest date read is 2026-11-24. No sealed file was opened.

**Checks**
- **Second replay:** 146 days, every event, every step's states, every PRESSURE's pullbacks and TWO_SIDED.
  0 mismatches.
- **Outputs** (create-only):

  | File | sha256 |
  |---|---|
  | `coverage-e096ea0.json` | `b43aaba9…6838632e` |
  | `coverage-e096ea0.md` | `444a410a…9fb805c6` |

## 2. Opening range

| Period | FULL | SHORT | Engine data error | Range UNKNOWN |
|---|---|---|---|---|
| development | 46 | 49 | 2 | 0 |
| reference | 25 | 26 | 0 | 0 |

**Data**
- No bar record was dropped: no duplicate, invalid or unparsable label.
- 1 missing bar at 10:00–15:55 (development). 9 AMBIGUOUS bars (4 / 5).
- No VIX / ADD history errors.
- **VIX unknown:** 205 steps in 10:05–14:40 (410 side-steps), about 2.5 % of the steps. They are not observations.
  The replay ran on them unchanged.

## 3. Events (counts and distinct days in the raw report, by side, period and range type)

| Event | Events | Earliest usable | Minutes origin → usable (median, max) |
|---|---|---|---|
| TEST | 276 | 10:05 | 5, 5 |
| PRESSURE | 124 | 10:10 | 10, 45 |
| REJECTION | 126 | 10:10 | 12.5, 50 |
| BREAK | 504 | 10:05 | 5, 5 |
| HOLD | 358 | 10:10 | 10, 10 |
| FAILED_BREAKOUT | 141 | 10:10 | 10, 10 |
| RETEST_HELD | 246 | 10:15 | 25, 355 |
| BREAKOUT_REVERSAL | 257 | 10:15 | 25, 355 |

**Observations**
- **Consistency:** BREAK 504 = HOLD 358 + FAILED_BREAKOUT 141 + 5 breaks still pending at 15:55.
- **Pullbacks:** at PRESSURE the newest pullback is CONFIRMED in 16 cases and AMBIGUOUS in 108.
  - Most PRESSUREs come from consecutive test bars, which leaves no bar between them, so the depth would need the
    order inside a bar.
  - Shrinking flags: NOT_APPLICABLE 87, UNKNOWN 36, NOT_SHRINKING 1, SHRINKING 0.
  - The descriptive shrinkage question therefore has almost no confirmed cases. This is recorded, not tuned.
- **TWO_SIDED:** 47 of 146 days, by the time bucket when it became available (raw report). Never used to mark
  earlier steps.

## 4. v3 entries (events usable at the entry step)

**At 10:00 (59 entries: 24 CALL, 35 PUT):** both sides UNTESTED, and no event is usable. The earliest usable step is
10:05.

**After 10:00 (52 entries: 25 CALL, 27 PUT):**
- **Own side** (the threatened boundary): UNTESTED, with no own-side event yet, at 28 entries (14 CALL, 14 PUT).
- **Own-side events already usable at entry:**

  | Event | CALL | PUT |
  |---|---|---|
  | BREAK | 10 | 9 |
  | HOLD | 8 | 8 |
  | FAILED_BREAKOUT | 5 | 3 |
  | BREAKOUT_REVERSAL | 4 | 4 |
  | TEST | 5 | 9 |
  | REJECTION | 1 | 6 |
  | PRESSURE | 1 | 3 |
  | RETEST_HELD | 3 | 2 |

  An entry is counted once per event type that has occurred.
- **Own side HELD at entry** (price beyond the threatened boundary, hold confirmed): 4 CALL and 4 PUT entries.
- **Latest own-side event and its age:** in the raw report (0–25 / 30–85 / ≥ 90 minutes).

## 5. Position monitoring

Not computed. It is not in §7.1's approved scope, and a position's exit time depends on its outcome.

## 6. Matched controls, redundancy and eligibility

**Tercile cutpoints** (development only, EM60 units, fixed now):

| Location | 10:05–10:55 | 11:00–12:55 | 13:00–14:40 |
|---|---|---|---|
| INSIDE | 0.268 / 0.477 | 0.261 / 0.519 | 0.264 / 0.496 |
| BEYOND | −0.297 / −0.133 | −0.646 / −0.253 | −0.800 / −0.373 |

OPPOSITE cutpoints are in the raw report.

| | H1 REJECTION | H2 PRESSURE | H3 HOLD | H4 FAILED_BREAKOUT |
|---|---|---|---|---|
| First events (side-days) | 101 | 73 | 175 | 92 |
| outside 10:05–14:40 | 15 | 6 | 4 | 4 |
| VIX unknown at T | 1 | 2 | 5 | 3 |
| observations | 85 | 65 | 166 | 85 |
| location not as required | 6 | 0 | 0 | 1 |
| fewer than 3 control days | 7 | 9 | **140** | 13 |
| event days dev / ref | 40 / 19 | 31 / 18 | 17 / **9** | 50 / 17 |
| event days by side, dev (HIGH / LOW) | 23 / 27 | 17 / 19 | 13 / 4 | 29 / 24 |
| event days by side, ref (HIGH / LOW) | 11 / 11 | 9 / 11 | 7 / 2 | 11 / 7 |
| controls per event (min, median) | 3, 8 | 3, 8.5 | 3, 4 | 3, 7 |
| control-day reuse (days, median, max) | 127, 4, 22 | 112, 5, 17 | 52, 2, 5 | 113, 5, 26 |
| max \|Spearman ρ\| (VWAP / momentum), n dev / ref | 0.216, 560 / 145 | 0.077, 364 / 108 | 0.134, 62 / 22 | 0.147, 385 / 95 |
| redundancy screen (0.7) | not triggered | not triggered | not triggered | not triggered |
| **stop rule** | proceed | proceed | **INSUFFICIENT EVIDENCE** | proceed |

**Controls' states at T**
- H2: UNTESTED 279, TESTED 105, REJECTED 67, FAILED 72, REVERSED 73. Controls include REJECTION, as registered in
  C1.
- H1: no REJECTED, by construction.
- H3: all BREAK_PENDING.

**H3 is INSUFFICIENT EVIDENCE.**
- The reference period has 9 event days with at least 3 controls, below 10.
- 140 of 166 HOLD observations have fewer than 3 control days. Few days are BEYOND without a hold at the same step,
  side and distance tercile. §11 expected this.
- This is recorded as is. The sample requirement, the event definition and the matching are not relaxed.
- H3 enters Holm with p = 1, with m = 4 unchanged.

**Side check:** combined event days per side are at least 10 for H1, H2 and H4, so their side-conflict rule can be
applied.

**Q5 strike distance** (fixed now, outcome-free): k = 0.6975 (|K − S| / entryEmPts, median), k_pts = 51.94 points.
The standardized tercile cutpoints are 0.667 / 0.734.

**Base-cell stops** (states only; M/L not read): all 34 identified. BROKEN-TOWARD 24, UNTESTED 7, RESOLVED-AWAY 3.

## 7. Open items for the user before Phase 3

1. **Outcome window (§8):** keep T + 5 … T + 60 (approved) or include the bar labelled T.
2. **Script binding fix** (section 1 above), with a new commit and a coverage rerun from it.
3. **Approval of Phase 3** for H1, H2 and H4 (H3 stays INSUFFICIENT EVIDENCE).
