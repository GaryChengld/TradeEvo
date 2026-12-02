# D013 impact counts - result at script commit e876782

- Script: `scripts/d013-impact-counts.py` at commit `e876782` (design: [D013](../D013-data-quality.md), revision 3,
  Part 2 step 1).
- Control run: `20261201-032900-a25a579d` (version 3 official). Raw data: `rawdata`, 2026-04-01..2026-11-24.
- Command: `python scripts/d013-impact-counts.py --control <control run> --raw-dir <rawdata>`; exit 0, all checks
  PASS.
- Outcome-free: no trade outcome is read. The output below is unedited.

---

# D013 impact counts

Range 2026-04-01..2026-11-24. Outcome-free: no trade outcome is read.

## Checks

| Check | Status | Detail |
|---|---|---|
| data range | PASS | trace and raw files within 2026-04-01..2026-11-24 |
| trading-day files | PASS | 148 |
| 09:35-start days | PASS | 77 |
| 09:30-bar days | PASS | 71 |
| days without engine candles | PASS | none |
| first candle of 09:35-start days | PASS | [575] |
| official open = 09:30 open | PASS | 71 days agree |
| summary categories | PASS | {'USABLE': 136, 'LATE': 0, 'NO_WALLS': 0, 'WRONG_STAMP': 5, 'NOT_OBJECT': 1, 'NO_TIMESTAMP': 2, 'NO_SUMMARY': 4} |
| walls-missing steps (only, other, total, dates) | PASS | (484, 187, 671, 11) |
| walls-missing dates = non-USABLE dates with trace | PASS | ['2026-04-06', '2026-04-07', '2026-04-08', '2026-04-14', '2026-04-17', '2026-05-05', '2026-05-29', '2026-06-25', '2026-08-19', '2026-08-20', '2026-08-21'] |
| previous-close disagreements | PASS | ['2026-04-16', '2026-05-20', '2026-07-28', '2026-08-19', '2026-09-16', '2026-10-02'] |
| holidays without a file | PASS | 5 |
| other weekdays without a file | PASS | 17 |
| weekdays without a file are in the manifest missingDates | PASS | 22 weekdays without a file, all listed |
| trace parity (spxOpen, dayHigh, dayLow) | PASS | 10220 rows |
| raw files read | PASS | 157 dates read, none after 2026-11-24 |

## D013a - missing 09:30 bar

- 09:35-start days: 77; days with a 09:30 bar: 71.
- Version 3 trace rows on 09:35-start days: 5250 (CLOSE 59, HOLD 1061, NO_TRADE 4071, OPEN 59); entries (OPEN) among them: 59.
- The rule tables below count only the 882 scored entry steps (OPEN or BELOW_THRESHOLD), where the scores decided; rows without SPX facts among them: 0.
- **Exact:** emDay with the official open on 68 days; |change| median 0.107 %, max 0.462 %.
- **Bounds:** corrected day high >= max(observed high, O); corrected day low <= min(observed low, O). The open is not the bar's high or low.
- **Undetermined:** the missing bar's extremes are unbounded, and every version 3 step is at 10:00 or later (at least 20 minutes after the missing bar), so a corrected exhaustion rule can be proven TRUE but never FALSE. UNDETERMINED rows are counted, not estimated.

**call-up-exhaustion** (rows by original result and corrected status):

| Original | PROVABLY_TRUE | UNDETERMINED | NOT_EVALUABLE |
|---|---|---|---|
| FALSE | 17 | 777 | 0 |
| TRUE | 88 | 0 | 0 |

**put-down-exhaustion** (rows by original result and corrected status):

| Original | PROVABLY_TRUE | UNDETERMINED | NOT_EVALUABLE |
|---|---|---|---|
| FALSE | 0 | 859 | 0 |
| TRUE | 23 | 0 | 0 |

**VWAP rules** (UNDETERMINED until the collector documents the VWAP start; rows by original result):

| Rule | Original | Rows |
|---|---|---|
| call-below-vwap | FALSE | 536 |
| call-below-vwap | TRUE | 346 |
| put-above-vwap | FALSE | 346 |
| put-above-vwap | TRUE | 536 |

## D013b - market summary as of the morning

| Category | Dates | Count |
|---|---|---|
| USABLE | - | 136 |
| LATE | none | 0 |
| NO_WALLS | none | 0 |
| WRONG_STAMP | 04-01, 04-06, 08-19, 08-20, 08-21 | 5 |
| NOT_OBJECT | 04-17 | 1 |
| NO_TIMESTAMP | 04-07, 04-08 | 2 |
| NO_SUMMARY | 04-14, 05-05, 05-29, 06-25 | 4 |

Entry-window steps with walls MISSING (walls are a required entry input):

| Date | Walls only | With another input |
|---|---|---|
| 2026-04-06 | 61 | 0 |
| 2026-04-07 | 0 | 61 |
| 2026-04-08 | 61 | 0 |
| 2026-04-14 | 0 | 61 |
| 2026-04-17 | 57 | 4 |
| 2026-05-05 | 0 | 61 |
| 2026-05-29 | 61 | 0 |
| 2026-06-25 | 61 | 0 |
| 2026-08-19 | 61 | 0 |
| 2026-08-20 | 61 | 0 |
| 2026-08-21 | 61 | 0 |
| Total | 484 | 187 |

Non-usable dates without trace rows: 04-01. These steps are the affected range, not the steps that would trade after a repair.

## D013c - previous close

Dates where `previous_day.spx.close` differs from the previous session's close by more than 1 point: 04-16, 05-20, 07-28, 08-19, 09-16, 10-02 (6). Trace rows on them: 04-16 70, 05-20 70, 07-28 70, 08-19 70, 09-16 70, 10-02 70. Version 3 does not read `previous_day`.

## D013d - calendar

- Weekdays in range: 170; trading-day files: 148; closed-session files: 0.
- Listed holidays without a file: 04-03, 05-25, 06-19, 07-03, 09-07; other weekdays without a file: 04-10, 04-21, 04-30, 05-08, 05-12, 07-10, 07-17, 07-31, 11-10, 11-11, 11-12, 11-13, 11-16, 11-17, 11-18, 11-19, 11-20.
- Run manifest missingDates: 04-03, 04-04, 04-05, 04-10, 04-11, 04-12, 04-18, 04-19, 04-21, 04-25, 04-26, 04-30, 05-02, 05-03, 05-08, 05-09, 05-10, 05-12, 05-16, 05-17, 05-23, 05-24, 05-25, 05-30, 05-31, 06-06, 06-07, 06-13, 06-14, 06-19, 06-20, 06-21, 06-27, 06-28, 07-03, 07-04, 07-05, 07-10, 07-11, 07-12, 07-17, 07-18, 07-19, 07-25, 07-26, 07-31, 08-01, 08-02, 08-08, 08-09, 08-15, 08-16, 08-22, 08-23, 08-29, 08-30, 09-05, 09-06, 09-07, 09-12, 09-13, 09-19, 09-20, 09-26, 09-27, 10-03, 10-04, 10-10, 10-11, 10-17, 10-18, 10-24, 10-25, 10-31, 11-01, 11-07, 11-08, 11-10, 11-11, 11-12, 11-13, 11-14, 11-15, 11-16, 11-17, 11-18, 11-19, 11-20, 11-21, 11-22.
