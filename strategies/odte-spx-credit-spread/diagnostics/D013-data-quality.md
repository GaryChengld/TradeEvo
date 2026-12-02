# D013 — Raw-data timing and session inputs: correction design

- Status: **APPROVED FOR IMPLEMENTATION** (user, 2026-12-02, revision 3). Design review closed.
  - TradeEvo's first step counts affected dates and decision steps only; it reads no trade outcome.
  - The collector fixes are made outside TradeEvo.
  - If corrected data changes version 3's decisions, the regression comparison in this design is required, and
    replacing the official baseline is a separate approval. A parallel engineering task, approved for design
  by the user on 2026-12-02 (A013).
- Category: DATA_QUALITY
- **Ownership:**
  - the corrections are made by the collector, outside TradeEvo, which has no data collection by design;
  - the impact assessment is done in TradeEvo.
- **Rules:**
  - historical raw files are preserved unchanged;
  - the official baseline (version 3, run `20261201-032900-a25a579d`) is not modified silently;
  - data corrections are not mixed with strategy changes;
  - a correction that changes strategy decisions needs its own regression test and approval.
  - If parallel work is not possible, the collector corrections come first.

## Issues (archive 2026-04-01..11-24, 148 trading-day files)

| ID | Issue | Evidence |
|---|---|---|
| D013a | Session open: 77 of 148 files start at the 09:35 candle and have no 09:30 bar. The engine takes `spxOpen` from the first candle. | `daily_stats.o` equals the 09:30 open on all 71 files that have both |
| D013b | `market_summary` not usable as of the morning on **12** files (136 of 148 are usable by 10:00). | See the three groups below |
| D013c | `previous_day.spx.close` differs by more than 1 point from the previous session's 16:00 close (`daily_stats.price`). | 6 dates where that session is in the archive: 04-16, 05-20, 07-28, 08-19, 09-16, 10-02 |
| D013d | No closed-session files. | A missing day cannot be told from a holiday without an exchange calendar |

**D013b groups** (outcome-free count, raw files and the official trace):

| Group | Dates |
|---|---|
| Wrong time or date stamp | 04-01 (16:00 the same day), 04-06 (stamped 04-03), 08-19, 08-20, 08-21 (08:00 the next day) |
| Summary not an object | 04-17 (a string) |
| Object without a timestamp | 04-07, 04-08 |
| No `market_summary` | 04-14, 05-05, 05-29, 06-25 |

## Part 1 — collector corrections (specification for the collector)

1. **D013a, session open.**
   - Always write the 09:30 candle (label 09:30, covering 09:30–09:35) with finite `o`, `h`, `l`, `c` and `vwap`.
     The engine drops a candle missing any of these, so a labelled bar without them does not count. It is written
     once the bar is complete, and the collection timing is adjusted if the first fetch comes too early.
   - Keep `daily_stats.o` as the official open and add its source and capture time.
   - Investigate whether the per-candle `vwap` on 09:35-start days starts at 09:30 or at 09:35, and document the
     cumulative start.
2. **D013b, as-of integrity.**
   - The morning `market_summary` (previous day, premarket, GEX, dealer positioning) is written once, before the
     open, and never rewritten later in the day.
   - Later updates go to a separate key with their own timestamps.
   - `timestamp` is always an ISO time with the ET offset, and the summary is always an object.
   - Each GEX value records three times: the **source publication time** (from the source snapshot), the
     **capture time** (when the collector fetched it) and, for repairs, the **repair time**.
3. **D013c, previous close.**
   - For each of the 6 dates, find which value is right and why (source, settlement against last trade, timing).
   - Record the source and capture time of every `previous_day` field.
   - Add a collector check: `previous_day.spx.close` against the previous trading session's SPX close **at that
     session's closing time from the D013d calendar** (16:00, or the early close, e.g. 13:00), logging
     disagreements over 1 point. Other `previous_day` fields are checked against their own source and units,
     not against this 1-point rule.
4. **D013d, trading calendar.**
   - Write `{"session":"closed"}` files for NYSE holidays and weekends in range, as the TradeEvo data model expects.
   - Mark early closes (half days) explicitly, with the calendar's closing time.
   - Keep one calendar source and its version.
   - Early-close marks are a data property. Version 3 does not read them; adjusting its exit time to them would be a
     strategy change with its own approval.

**Corrected history.**
- Existing files are never edited.
- If past dates are re-collected or repaired, the result is a **separate data root** whose dataset directory keeps
  the name `rawdata` (for example `C:/Workspaces/sharedData/ODTE-SPX-v2/rawdata/`), so version 3's config runs on
  it unchanged with `--data-dir`. Every repaired file has an entry in a change log (field, old value, new value,
  source, times). The original root stays the reference for every recorded result.
- **Point-in-time rule for repaired history.** A repaired value may enter a version 3 replay only for the decision
  steps at which its source snapshot proves it had been published. The bound is the time the engine first uses the
  field, not the time the original file was written:
  - GEX and the morning summary: published before the open;
  - a 5-minute candle (including the 09:30 bar): the candle's interval matches, and the version being restored
    was published by the first actual version 3 decision step T that reads it. The engine reads a candle at T
    when its start label ≤ T − 5 minutes (`MarketView`), so a candle is first read at the step at or after its
    start label + 5 minutes, which is its end time. Example: the 09:55 candle (09:55–10:00) is read at 10:00; a
    revised version the source published at 10:03 cannot restore the 10:00 decision.

  A value that cannot be proven for a step stays missing for that step in the repaired file (in practice, for the
  whole field if the engine has no per-step version), and the change log says why. A later-fetched value with a
  back-dated `timestamp` would pass the engine's as-of check, so the engine check does not replace this rule. This
  matters most for walls, because a restored wall can unblock entries.

## Part 2 — impact on version 3 (TradeEvo; no strategy change)

**Which version 3 inputs depend on each issue** (from the engine code):

| Issue | Version 3 facts and rules affected |
|---|---|
| D013a | `emDay` = first-candle open × opening VIX; it feeds `rallyFromLowEm` and `dropFromHighEm`, the exhaustion rules (2 points each). `dayHigh`/`dayLow` and `minutesSinceHigh`/`minutesSinceLow` miss the 09:30 bar (same rules). `spxVsVwapPct` uses the collector's per-candle `vwap` (the VWAP rules, 2 points each), depending on its cumulative start. `spxOpen`, `changeFromOpenPct` and the opening-range facts are descriptive only. |
| D013b | **Entry gating, not only scoring.** Walls are a required entry input (`MarketView.requiredForEntryValid`). Without a usable summary, every entry step returns `DATA_INSUFFICIENT` before scores are compared (`Evaluator.entry`). The engine requires the summary to be stamped on the trading date at or before the step, so there is no look-ahead, but a corrected summary can create trades on days that had none. |
| D013c | None. Version 3 does not use `previous_day`; only the D005 research did, with its own checks. |
| D013d | None on decisions. Missing dates are skipped and reported in the manifest. Holidays and gaps are not told apart. |

**D013b in the official run** (trace counts, no outcome read):

| Category | Dates | Entry-window steps |
|---|---|---|
| Walls the only missing input | 04-06, 04-08, 04-17 (57 of 61 steps), 05-29, 06-25, 08-19, 08-20, 08-21 | 484 |
| Walls and VIX/ADD missing or stale | 04-07, 04-14, 05-05 (VIX and ADD missing); 04-17 (4 steps, VIX and ADD stale) | 187 |
| No entry-window trace | 04-01 | — |
| Total | 11 dates with trace rows | 671 |

These 671 steps are the affected range. They are **not** the number of steps that would trade after a repair:
- the other required inputs must also be valid;
- the gates and the score threshold still apply;
- a repaired wall must pass the point-in-time rule.

**Assessment steps:**

1. **Outcome-free counts** (a short script on the official run and the raw files, outputs counts only):
   - per issue, the dates affected and version 3's decision steps on those dates, with D013b split as in the table
     above;
   - for D013a on 09:35-start days, three kinds of results, reported separately:
     - **exact:** `emDay` with `daily_stats.o` as the open, when the opening VIX is valid;
     - **provable bounds:** the corrected day high is at least max(observed high, O), and the corrected day low is
       at most min(observed low, O). The open is not the bar's high or low;
     - **undetermined:** the true extreme and its time, and so whether an exhaustion fact or rule flips, are
       generally unknown without the bar. These steps are counted, not estimated.
   - The counts show how much of version 3's evidence rests on affected inputs. They change nothing.
2. **When corrected data exists** (a separate data root):
   1. **Reproduce first:** run version 3 with the official run's engine commit and config on the original root.
      Two checks must both pass:
      - `compare` strict, which checks that the runs are comparable (period, dataset, data hash, engine, assumptions)
        but does not compare decisions;
      - `scripts/compare-diagnostic-runs.py` (official run vs reproduction), which aligns the trace by date and time
        and fails on any decision, strike or value difference outside its existing allowlist.

      This isolates engine drift from the data change. The data change is assessed only after both pass.
   2. **Corrected run:** run version 3 unchanged on the corrected root with `--data-dir`.
   3. **Compare.** `compare` strict fails by design here, because `dataHash` changes and, with closed-session files,
      `missingDates` too. The comparison therefore:
      - runs non-strict;
      - accepts only the differences listed in the change log (data hash per changed file, the missing/closed
        dates);
      - treats any other manifest difference as a failure;
      - lists every added, removed or changed decision by date and step, and attributes each to a change-log entry.
        A decision change on a date with no change-log entry is a failure.
   4. The corrected run is judged on correctness, as in E001. It becomes the baseline only with the user's approval.
   - D014 and any other strategy research continue on the original root until then, so data and strategy changes
     stay separate.
3. **No engine fallback now.** Using `daily_stats.o` in the engine when the 09:30 bar is missing would change
   `emDay` and therefore decisions. That is a separate, regression-tested change, and only if the collector fix is
   not enough.

## Acceptance (for the collector corrections)

A check script in TradeEvo verifies new files and reports counts per day type and field. It never edits files.

| Day type | Checks |
|---|---|
| Normal trading day | The 09:30 candle **parses in `DayData`** (finite `o`, `h`, `l`, `c`, `vwap`); the morning summary is an object stamped with an ET offset, on the trading date, before the open, with both walls; `previous_day.spx.close` agrees within 1 point with the previous session's SPX close at its calendar closing time, or a logged reason exists |
| Early close | As above, plus the closing time agrees with the calendar |
| First trading day after an early close | `previous_day.spx.close` is checked against the early-close price (e.g. 13:00), not 16:00 |
| Weekend or holiday | A `{"session":"closed"}` file |
| Repaired history | Every changed file has a change-log entry; each repaired GEX value has a source publication time before the open; each repaired candle has a matching interval and a source publication time no later than the first version 3 decision step that reads it (start label ≤ T − 5 minutes); otherwise the value is left missing. Test case: a 09:55 candle published at 10:03 is rejected for the 10:00 step |

- Other `previous_day` fields are checked against their own source and units.
- Historical `rawdata` under the original root is byte-identical before and after.
- Passing collector acceptance does not change version 3. In particular, an early-close mark does not move its
  exit time.

## Design calls for review

1. The collector owns the fixes, history is preserved, and any repaired history becomes a separate data root with
   a change log.
2. Repaired values enter a replay only for the steps at which a source snapshot proves they were published, bound
   to the time the engine first uses each field.
3. The impact assessment counts first, with D013b treated as entry gating and D013a split into exact values, bounds
   and undetermined steps.
4. A corrected re-run first reproduces the official run on the original root (strict `compare` plus a step-by-step
   trace comparison), then compares against an explicit allow-list of data differences.
5. No engine change to session-open handling until the collector fix is in place and assessed.

## First review (2026-12-02) — findings and changes

| # | Finding | Verified | Change |
|---|---|---|---|
| 1 | D013b gates entries, not only scores; 12 dates, not 6 | Yes: `MarketView.requiredForEntryValid` includes walls; 136/148 usable by 10:00; 11 dates × 61 steps = 671 | D013b groups and trace table; affected range is not tradable steps |
| 2 | Corrected data fails strict `compare`; config reads `rawdata` | Yes: `RunComparator` checks dataset, missingDates, dataHash; `--data-dir` exists | Separate data root keeping `rawdata`; reproduce first; allow-listed comparison |
| 3 | Back-filled GEX needs proof of availability | Yes: the engine sees only `timestamp` | Three recorded times; point-in-time rule |
| 4 | Open price is not the bar's high/low | Yes | Exact / bounds / undetermined |
| 5 | Acceptance per day type and field | Yes: `DayData` drops candles without finite OHLC and VWAP | Acceptance table; 1-point rule limited to SPX close; early-close note |

## Second review (2026-12-02) — findings and changes

The reviewer confirmed the impact counts (484 walls-only steps, 187 with walls, VIX and ADD, 671 in all; all 111
version 3 trades fall outside the 12 dates) and the two D014 corrections.

| # | Finding | Verified | Change |
|---|---|---|---|
| 1 | Strict `compare` does not compare decisions | Yes: `RunComparator` checks the manifest fields and the period, and lines up metrics; no trace | Reproduction also runs `scripts/compare-diagnostic-runs.py` (trace aligned by date and time) |
| 2 | The previous close must use the previous session's actual closing time | Yes: a fixed 16:00 is wrong after a half day | Check against the D013d calendar closing time; acceptance case for the first day after an early close |
| 3 | Back-fill availability must be tied to when the engine first uses the field | Yes: "the time the original file claims" let a late-published candle restore an earlier decision | Point-in-time rule per field and step; candle interval and publication-time check in acceptance |

## Collector findings (2026-12-02, after approval; no design change)

From the collector's code (`0DTE-Copilot`: `server/src/services/marketData.ts` `fetchSpxReplayData`, the replay cache
export, `tools/tv_feed.py`), confirmed by the user, and the archive. These answer Part 1's investigation points and
leave the design unchanged:
- **Candle labels are bar start times** (Yahoo Finance bar time, written as `t` unchanged): `09:30` = 09:30–09:35.
  The 09:35-start days do not use a different convention.
- **Why the 09:30 bar is missing (D013a):** the collector drops any SPX bar whose ^GSPC volume is 0 or missing
  (`marketData.ts`, `filterDay`). The fix is to keep the bar on its OHLC (the file's `v` is SPY volume anyway). The
  code has not changed since it was written (2026-05-16), and the archive's files are cached replay payloads built by
  it, so the 09:30/09:35 mix is per day, not a change over time.
- **The `16:00` candle** is the closing print after the close, not a 5-minute bar.
- **VWAP start (Part 1, item 1):** cumulative from the first kept bar, with SPY volume. On the 77 days without the
  09:30 bar it starts at 09:35, so the VWAP rules there are affected too.
- **Intraday points** (`other_indexes_history`): `time` is the start of a 1-minute TradingView bar polled at :x0:10;
  the value is the price within about 10 seconds after `time`. The engine's `time <= T` rule is aligned with its
  candle rule.
- **Related finding (D015):** with start-time labels, the diagnostic horizon leaves out the first bar after entry.
  That is a diagnostic issue, not a data one, and is handled separately.

## Third review (2026-12-02) — finding and change

The reviewer approved the other two revision 2 changes: the reproduction needs both the strict check and the
step-by-step trace comparison, and the previous close is checked at the calendar closing time, including the
first day after an early close.

| # | Finding | Verified | Change |
|---|---|---|---|
| 1 | The first read time of a candle was overstated by 5 minutes ("end plus the candle delay") | Yes: `MarketView` reads a candle at T when its start label ≤ T − 5 minutes, so the 09:55 candle is read at 10:00; the old formula gave 10:05 and would have accepted a version published at 10:03 | Bound = the first actual version 3 decision step that reads the candle; the 09:55 / 10:03 case added to acceptance |
