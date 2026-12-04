# M012 Q0 coverage — summary for review (Phase 3, 2026-12-04)

This summarizes the raw report `q0-9c0951b.md` / `q0-9c0951b.json`. The raw report is the record. Q0 is outcome-free: no
strike, P&L, M/L label or future price path was read. Q0 ran once. No parameter or definition was changed.

## 1. Provenance

**Code**
- Separate clone, `git clone -c core.autocrlf=false`, checked out at `9c0951b508f642cdc1795a7267f889871f5c11fd`.
- The working tree was clean (0 porcelain lines) before both runs. The report records `ok: true`, `clean: true` and
  `autocrlf: false`.
- The clone's own tests passed (80).
- `scripts/m012-structure.py` sha256 `c88571c41d017c77692c9a74625d75283aa1a347495e2d639545cde398c4ecf3`.
- `scripts/m012-structure-check.py` sha256 `e4968c63e1581c544d90bf34bcfc1b896cb38e036fdc54ebddd139ee08249d88`.

**Extraction step** (`extract`, from A024's base run)
- The base run is `20261204-011356-60461730.json`, sha256
  `55c1a97a4464a612076a897fdfd58d132f2cf7ca4fadd2115aaa4da7515a3b60`, the same as recorded in A025.
- The result is `q0-input-9c0951b.json`, sha256 `67dfae107b7e91912036e8823ee33ea7f8acad987eaa1d14f531c4dbf8f8e7bd`:
  - 111 entries with the fields date, entryTime and side only;
  - 34 stops with the fields date, entryTime, side and stopTime only.

**Raw files**
- 148 files, 2026-04-01 … 2026-11-24. No file after the seal was read; `readDates` lists every date read.
- Each file's byte SHA-256 is in the JSON report under `rawFiles.files`.
- The overall hash is `90076494fa782c314d26a226cb68443f344929e21af3e08f13fa78422fefdbb2`.

**Outputs**
- `q0-9c0951b.json`, sha256 `84014b779b28919c00968e85c17f76625bed0f7eb2e487d0883c7c19800b20e8`.
- `q0-9c0951b.md`, sha256 `34938ecd7e223548cce6e194cadb0868fb172b1b8ccafa65f606e5fe528837c8`.

**Second replay**
- All 148 days were checked on every step and every compared field. 0 days had a mismatch.
- Q0 stops on any mismatch or failed input check. Neither occurred.

**Days:** development 97, reference 51, combined 148. All are valid, with no missing or invalid day.

## 2. When structure becomes available

| | development (97) | reference (51) | combined (148) |
|---|---|---|---|
| first known state: earliest / median / latest | 10:25 / 11:20 / 12:45 | 10:25 / 11:15 / 13:00 | 10:25 / 11:20 / 13:00 |
| days known by 11:00 / 12:00 | 30 / 85 | 16 / 46 | 46 / 131 |
| first UP or DOWN: earliest / median / latest | 10:25 / 11:30 / 13:20 | 10:25 / 11:25 / 13:15 | 10:25 / 11:30 / 13:20 |
| days with UP or DOWN by 11:00 / 12:00 | 21 / 77 | 14 / 41 | 35 / 118 |

Every day reaches a known state and an UP or DOWN state at some point. Full distributions are in the raw report.

**Known (non-UNKNOWN) state at the highlighted steps.** Descriptive only. Per the design, this is not a search for an
entry time.

| step | development | reference | combined |
|---|---|---|---|
| 10:00 | 0 / 97 (0 %) | 0 / 51 (0 %) | 0 / 148 (0 %) |
| 10:30 | 3 (3 %) | 1 (2 %) | 4 (3 %) |
| 11:00 | 30 (31 %); UP 8, DOWN 9 | 16 (31 %); UP 4, DOWN 5 | 46 (31 %); UP 12, DOWN 14 |
| 11:30 | 62 (64 %); UP 19, DOWN 17 | 30 (59 %); UP 10, DOWN 6 | 92 (62 %); UP 29, DOWN 23 |
| 12:00 | 85 (88 %); UP 33, DOWN 19 | 46 (90 %); UP 15, DOWN 12 | 131 (89 %); UP 48, DOWN 31 |

UNKNOWN ends between 12:45 and 13:00, apart from one inner missing bar at 13:20 (development). After that, BROKEN is
the largest single state in the afternoon (often 30–40 % of days).

## 3. 10:00 UNKNOWN

- **What happened:** all 148 days are UNKNOWN at 10:00, all for the reason "insufficient swings". This matches the
  design's expectation (§5.1, §9), which accepted it as option (a).
- **Correction to the design text:** §5.1 says "the earliest possible known state is 10:10". Under the approved
  definition the earliest possible time is **10:15**, and **10:20** on days without the 09:30 bar.
  - A swing needs two bars on each side, so two swings of the same type are at least three bars apart.
  - The base class needs two retained highs and two retained lows, alternating.
  - The earliest pattern is therefore H 09:40, L 09:45, H 09:55, L 10:00, confirmed at 10:15.
  - A synthetic replay with the committed code confirms both 10:15 and 10:20.
  - The earliest time observed was 10:25 (3 days).
- **Status of the correction:** this is a wording error in the expectation only. No definition or code changes. I
  propose to note it in the design's §12 after your review.

## 4. Effect of the missing 09:30 bar

- **How many days:** 77 of 148 have no 09:30 bar (development 51 / 97, reference 26 / 51).
  - On those days the 09:35 step is UNKNOWN (no current bar). That accounts for 77 of the 78 "no current bar" steps.
  - The leading-gap table shows the same 77.
- **What it blocks:** on each of those days exactly one swing check is lost: the 09:40 candidate, whose window
  09:30–09:50 contains the missing bar. That gives "GAP (window reaches before the day's first bar)" = 77, one per
  day.
- **Effect on timing:**
  - The earliest possible known state moves from 10:15 to 10:20.
  - Beyond that, the day loses at most the one swing a 09:40 pivot would have given. Formation is delayed only on
    days where 09:40 would have been a pivot.
- **Not quantified:** the raw report does not split first-known times by whether the 09:30 bar is present. That needs
  per-day data Q0 did not write. Measuring it needs another, outcome-free read of the same 148 files, so I have not
  done it without your approval.
- **Other missing bars:** one inner one-bar gap (development). No other gaps.

## 5. State at v3's entries and stops

**Entries (111)**
- 100 are UNKNOWN (insufficient swings): development 59 / 69, reference 41 / 42.
- 76 entries are before 10:15, so they can never have a state under the definition. 84 are before 10:25, the
  earliest time observed. 59 entries are at 10:00 exactly.
- The 11 entries with a known state:

  | | WITH | AGAINST | BROKEN-AWAY | BROKEN-TOWARD | RANGE-COMPRESSION | RANGE-EXPANSION |
  |---|---|---|---|---|---|---|
  | development | 2 | 2 | 3 | 1 | 1 | 1 |
  | reference | 0 | 0 | 1 | 0 | 0 | 0 |

**Stops (34)**
- 19 are UNKNOWN (insufficient swings).
- The 15 with a known state:

  | | WITH | AGAINST | BROKEN-AWAY | BROKEN-TOWARD | RANGE-COMPRESSION |
  |---|---|---|---|---|---|
  | development | 1 | 4 | 1 | 4 | 2 |
  | reference | 1 | 0 | 1 | 0 | 1 |

**Consequence under the existing rules** (counts only, no outcome read):
- Q-A1 needs at least 10 resolved entries per group per period. WITH and AGAINST have at most 2 entries in development
  and 0 in reference. **Q-A1 will be INSUFFICIENT EVIDENCE** whatever the outcomes, as §9 expected.
- Q-B can describe at most the 15 stops with a known state.
- Q-A0 is a market-level question and does not depend on v3's entries. Its primary UP/DOWN sample has no
  candidate observation at 10:00. At 10:30, only 3 of the 4 days with a known state are UP or DOWN (corrected; see the
  erratum below).

## 6. VIX / ADD anchor coverage

Counted over steps that have a last retained swing. "Anchor" is the swing's anchor window, and "at step" is the as-of
value at the step, which is stale if older than 10 minutes.

| | VIX anchor | VIX at step | ADD anchor | ADD at step | steps |
|---|---|---|---|---|---|
| development | 93.6 % | 94.2 % | 93.8 % | 94.2 % | 6,610 |
| reference | 99.2 % | 99.4 % | 99.5 % | 99.5 % | 3,463 |
| combined | 95.6 % | 96.0 % | 95.8 % | 96.0 % | 10,073 |

- About a third of the development shortfall is 130 steps on day(s) whose history could not be used (unparsable or
  out of order). There VIX/ADD is UNKNOWN while the structure is still computed (clarification 16).
- The remaining shortfall is missing anchor points: 290 for VIX and 279 for ADD.

## 7. Other counts (combined)

**Swing checks:** SWING 2,659; NONE 7,740; NOT YET 515; NO BAR 78; GAP 81 (77 from a missing 09:30 bar, 4 inner);
OUTSIDE 27 (ambiguous outside bars).

**Events:** FORMATION 148, CONTINUATION 537, WEAKENING 166, RANGE ENTRY 101, BREAK 271, RECOVERY 105, REVERSAL 227.
RANGE-EQUAL appears only in the reference period, once per step at 14:05–14:20.

## 8. What this does not do

- No outcome, P&L or M/L label was read. No score and no Phase 4.
- No change to k, the definitions, the thresholds or the steps.
- No strategy change. v3 stays official, and M010, M011 and E020 are unchanged.
- Low early coverage is recorded as it is. Phase 4, if approved, runs the existing definitions unchanged.

## Erratum (2026-12-04, at M012's closure; approved by the user)

- **Original text (§5):** "It gets no rows from 10:00 and 4 from 10:30."
- **Correction:**
  - At 10:00 there is no UP/DOWN candidate observation for Q-A0's primary test.
  - At 10:30, 4 days have a known state (1 UP, 2 DOWN, 1 RANGE-EXPANSION), so only 3 are UP or DOWN candidates.
  - The final Q-A0 counts follow the approved eligibility rules (see A027 and the scoring output).
- **Unchanged:** the formal Q0 outputs (`q0-9c0951b.md` / `.json`) and the scoring outputs are byte-identical.
