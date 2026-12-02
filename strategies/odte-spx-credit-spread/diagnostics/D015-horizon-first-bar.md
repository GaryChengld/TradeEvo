# D015 — Diagnostic horizon leaves out the first bar after entry: correction design

- Status: **APPROVED FOR IMPLEMENTATION** (user, 2026-12-02, revision 1; the impact table was corrected for D005 and
  D010 at approval, with no further review). Implemented at commit `1335c26`. Verified on the corrected run
  `20261202-184054-98cce0f1` ([result](D015/result-1335c26.md): preview, D015 comparison PASS, parity 0 problems).
  **ACCEPTED; diagnostic baseline approved** (user, 2026-12-02): `20261202-184054-98cce0f1` is the v3 diagnostic
  baseline for later research, and `20261201-032900-a25a579d` stays the reference for A005 and the existing
  analyses. D010 and D005 are re-scored on it as new result files (D005 development-only first). D014 goes to its
  own design review.
- Category: IMPLEMENTATION (diagnostic output only; no trading decision changes)
- Source: the candle-timestamp investigation of 2026-12-02. Candle labels are bar start times, confirmed from the
  collector's code and by the user (README "Timestamp conventions").
- **Rules:**
  - no trading decision, trade, exit or P&L may change;
  - the official version 3 run stays the baseline until the user approves a corrected run;
  - approved analyses are not edited, and any re-scored result is a new file;
  - D014 is not reviewed or run until D015 is accepted.

## Problem

The horizon fields of each trade describe the underlying from entry to `exitBy`. They use the candles labelled in
`(entry, exitBy − 5]`:
- Java: `Horizon.observe` skips `m <= entryMin` (line 47), and `horizonExpectedBars` counts from `entryMin + 5`
  (line 62);
- Python: `d010-realized-volatility.py` does the same (lines 106 and 115). D005 reuses it, and D014's design does too.

A label is the bar's start, so the candle labelled `entry` covers `[entry, entry + 5)`.
- The 10:00 entry decision uses the close of the 09:55 bar, so the 10:00 bar covers the five minutes after entry. It
  belongs in the horizon but is left out.
- The end is correct: the last candle, labelled `exitBy − 5`, closes at `exitBy`.

**Fields affected:**
- per trade: `horizonBreached`, `horizonMinDistancePts/Em`, `horizonMaePts/Em`, `horizonMfePts/Em`,
  `nearShortBarCount`, `horizonExpectedBars`, `horizonObservedBars`, `horizonComplete`;
- run level: `details.factCoverage.trades.horizonComplete` and `details.factCoverage.trades.horizonBreached` (true,
  false and unknown counts; `FactCoverage.java` lines 136–140).

**Not affected:**
- `distanceAt30m/60m/120mEm`: they use the candle closing at entry + N (label `entry + N − 5`), which is already
  correct;
- the close fields;
- every entry fact and every trading decision. `MarketView` reads the candles complete by T (`t ≤ T − 5`), which is
  correct under start-time labels.

## Correction

- **Window:** the candles whose label is at least `g` and at most `exitBy − 5`, where `g` is the first 5-minute grid
  point at or after entry (`g = ⌈entry / 5⌉ × 5`, in minutes of the day). These are the bars that start at or after
  entry.
- **Expected bars:** labels `g, g + 5, …, exitBy − 5`. The observed bars and completeness use the same set.
- All version 3 entries are on the grid (`g = entry`). For an entry off the grid, the bar that straddles entry is
  left out, so the count does not look for labels such as 10:02 or 10:07.
- **Code:**
  - Java `Horizon.java`: lines 47 and 62, with one helper for `g`;
  - Python `d010-realized-volatility.py`: lines 106 and 115, with the same helper.
- **No other change:** the fixed horizons, the close fields and the near-strike constant stay as they are.

**Shared acceptance cases.** Java and Python each have the same tests, written first. The 111-trade parity check
cannot catch an error both implementations share, and every version 3 entry is on the grid.

| Case | Expected bars | Observed bars | Complete |
|---|---|---|---|
| Entry 10:00, exitBy 15:45, all bars present | 69 (10:00..15:40) | 69 | true |
| Entry 10:02, exitBy 15:45, all bars present | 68 (10:05..15:40) | 68 | true |
| Entry 10:00, the 10:00 bar missing | 69 | 68 | false |
| Entry 10:00, breach only inside the 10:00 bar | 69 | 69 | `horizonBreached` = true (false today) |
| Entry 10:00, no breach, the 10:00 bar missing | 69 | 68 | `horizonBreached` = null (false today) |

## Verification and runs (in this order)

1. **Unit tests** (Java and Python), including the shared cases. They fail before the change.
2. **Outcome-free preview** on the corrected run. It prints counts only:
   - the trades that gain a valid bar;
   - the trades with a complete horizon, before and after.
   It prints no breach, distance or MAE value.
3. **Comparison with the official run.** `scripts/compare-diagnostic-runs.py` gains an explicit D015 mode.
   - **Default mode is unchanged.** It stays strict on these fields, so the D013 reproduction check of the official
     run still works.
   - **The D015 mode:**
     - allows differences only in the per-trade horizon fields listed above;
     - recomputes the factCoverage horizon summaries from the per-trade values of each run and checks them;
     - fails on any difference in decisions, trades, exits, P&L, the fixed-horizon distances or the close fields.
   - The mode has its own tests, including a summary that changes correctly and `horizonBreached` going from false to
     null because of a missing first bar.
4. **Cross-language parity:** the Python port reproduces the corrected Java horizon on all 111 trades.

The corrected run becomes the diagnostic baseline only with the user's approval, the same way version 3's diagnostic
run did (A005).

## Effect on earlier results (registered, not re-decided)

Only results that read the full-horizon fields can change. Results that use the 30/60/120-minute distances, the
near-strike-at-60 measure or the close fields cannot.

| Result | What reads the full horizon | Kind |
|---|---|---|
| A005 (version 3 diagnostics) | Horizon MAE and breaches by day type | Descriptive |
| E004 / A006 | C2 selects stop-loss trades with `horizonBreached` false and `closeOtm` true | **Criterion input** (the C2 set may change) |
| E003, E005, E007, E009 (comparison scripts) | Some report tables read `horizonBreached`, MAE, minimum distance and near-strike counts | Descriptive |
| D010 / A012 | Primary outcomes O1 (`horizonBreached`) and O2 (`horizonMinDistanceEm`, negated so positive = worse); the minimum distance in points is also reported | **Criterion input** (both primary outcomes) |
| D005 / A013 | A1: breach rates; A2: median minimum distance in points; A3: breach rate and near-strike-at-60 rate, compared separately (no combined measure). The near-60 rate is unaffected | **Criterion input** (A1, A2, the breach part of A3) |
| D012 | Uses the 60-minute distance and fixed-horizon and close fields | Not affected |
| D014 (design) | M = breaches + near-strike-at-60 events; the breach part is affected | Waits for D015 |

- The approved analyses stay as written. This table is recorded in D015 and in the index.
- **Optional re-scoring, as new result files, after the corrected run is approved:**
  - D010: re-run the script unchanged on the corrected run.
  - D005, two steps:
    1. Report only the development-period classification changes. The script's reference check is not run.
    2. If a variant newly meets the development criteria, the user decides whether to run the reference check,
       which would reopen A013.

    The current script runs the reference check right after selection, so step 1 needs a development-only option
    or a separate call. That is a small change with its own test.
  - Whether any change reopens a decision is the user's call. The data are seen data, so a re-score cannot validate
    anything.

## Design calls for review

1. The window is the bars starting at or after entry, from the first grid point at or after entry to `exitBy − 5`.
   The fixed horizons and the close stay as they are.
2. Shared acceptance cases cover on-grid and off-grid entries and a missing first bar in both implementations.
3. `compare-diagnostic-runs.py` gets an explicit D015 mode that checks the factCoverage summaries. Its default stays
   strict.
4. The outcome-free preview comes before the comparison.
5. The effect on earlier results is registered per result. Re-scoring is optional, and for D005 it is
   development-only first.
6. D014 waits for D015.

## First review (2026-12-02) — findings and changes

| # | Finding | Verified | Change |
|---|---|---|---|
| 1 | Off-grid entries would make the expected count look for labels like 10:02 | Yes: the count loop steps from `entryMin` | Window starts at the first grid point at or after entry; shared acceptance cases (69 / 68 / missing first bar) |
| 2 | The comparison needs a D015 mode and must check the derived summaries | Yes: `FactCoverage.java:136-140` outputs the horizonComplete and horizonBreached counts | D015 mode that recomputes and checks them; default mode stays strict; false→null test |
| 3 | The impact list must follow the fields each result reads | Yes: D012 reads no full-horizon field; A005, E004 C2 and the E003/E005/E007/E009 comparison scripts do | Impact table by result and kind |
| 4 | Re-running D005 would open the reference period automatically | Yes: `reference_check` runs right after selection | Development-only step first; the reference check only on the user's decision |
| — | Preview before the comparison | — | Reordered |
