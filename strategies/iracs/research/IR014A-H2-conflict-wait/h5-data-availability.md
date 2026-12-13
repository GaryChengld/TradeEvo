# H5 data availability: can existing data support an intrabar excursion diagnostic?

**EXPLORATORY - NOT CONFIRMED, MODEL-PRICED.** H5 is **not executed**. This note records what the existing day files contain, from a structural count over the 148 registered dates (2026-04-01 to 2026-11-24; no later date opened). The inspection computed no excursion, no stop or target trigger and no P&L. Tool: `tools/ir014a_h5_data_inspection.py` (6 synthetic tests); aggregate output [h5-inspection-aggregate.json](h5-inspection-aggregate.json), manifest [h5-inspection-manifest.json](h5-inspection-manifest.json) (external run `IR014-A-H5-DATA-INSPECTION-002`).

## The question

RUN-001 tests the stop (debit at least 2.00 times credit) and target (debit at most 0.30 times credit) only at five-minute marks, from the bar close and one VIX value. A spread can cross a level between two marks and be back inside before the next test, so the stop and target counts may be understated or mistimed. H5 asks how much.

## What the existing files contain

| Item | Finding (148 dates, 76 marks per date from 09:35 to 15:50) |
|---|---|
| SPX candles | `candles_5m` with open, high, low, close at five-minute resolution: 11,595 candles in the files; 11,170 of 11,248 marks have a usable bar (78 missing, 0.7%). |
| Bar range | Median high-minus-low 5.1 SPX points (p10 2.5, p90 11.9, maximum 151.3). In 10,218 of 11,170 usable bars (91%) the high lies above both the open and the close, and in 10,261 (92%) the low lies below both. So the high and low carry information the close does not. |
| Intrabar order | The files give no time for the high and the low inside a bar. Which came first is unknown. |
| VIX | One value per timestamp in `other_indexes_history`, no open, high, low or close: 12,221 rows, of which 10,851 sit on the five-minute grid inside the window and 25 are off-grid. No VIX path inside a bar. |
| Unusable marks | 893 of 11,248 marks (7.9%) lack a usable bar or a usable VIX value: 815 only the VIX, 69 only the bar, 9 both. The 824 marks with an unusable VIX value break down by status as 529 row missing, 268 value missing, 25 out of the accepted range and 2 rejected by the step check. One date has no VIX channel at all (76 of those marks). 136 of 148 dates have at least one unusable mark. |
| Labels | Three VIX labels use a full-width colon and three omit the leading zero; they do not parse as the extractor's `HH:MM` and are counted, not repaired. |
| Option quotes | None. Every option value in RUN-001 and H2 is model-priced. |

## What an excursion diagnostic could and could not do with this data

**Possible, as a bounded screening diagnostic.** Reprice each open trade's spread with the existing pricer at the bar's high and at its low (spot only), keeping the bar-close VIX, and count the trades for which either value would have crossed the stop or target level between marks. This gives an upper bound on how many exits could have been hit intrabar, and on which side of the spread (the high stresses the call spread, the low the put spread). It uses only fields already approved, needs no new data, and can be run on the same 148 dates.

**Not possible with this data:**

1. **Order and time of the touch.** Without knowing whether the high or the low came first, a trade that could touch both the target and the stop within one bar cannot be assigned an exit, only bounded either way.
2. **The VIX during the bar.** Spot extremes usually coincide with volatility moves; pricing the extreme spot with the bar-close VIX can understate the spread value on a fast fall in spot and misstate it on a rebound. The bound is therefore not a bound on the model value.
3. **A realizable fill.** There are no quotes, so no statement about whether a stop at the touched level would have filled at that level, or at what spread width, is supported.
4. **Gap marks.** The 893 unusable marks (7.9%) are exactly where the diagnostic would be least informative; they would remain missing.

## Additional data an actual H5 execution would need

1. **SPX at one-minute or finer resolution** (or tick), so the touch order and time are observed rather than bounded.
2. **An intrabar VIX series** at the same resolution (or VIX open, high, low, close per bar), so the model value uses the volatility that prevailed at the touch.
3. **Real option quotes** (bid and ask) for the legs, ideally at one-minute resolution, to replace model prices and to bound the fill.
4. Optionally the exact open and close of the SPX series used by the VIX computation, for timestamp alignment.

All of this lies in the owner's data, not in this repository; none was requested or opened. Using any date after 2026-11-24 stays prohibited.

## Recommendation (for the owner's decision; nothing has been started)

The existing five-minute candles support a bounded screening count, which can say whether intrabar crossings are large enough to matter, but not a diagnostic that resolves order, time or fills. If the screening count were small the model-priced results would be unaffected by this limitation; if it were large the finer data above would be needed before any economic result is relied on. Choosing whether to run the screening count is the owner's decision.

## Notes on the inspection run

The first attempt (`IR014-A-H5-DATA-INSPECTION-001`) stopped at the first date whose VIX label did not match `HH:MM` and wrote nothing; the empty directory was left in place. The tool was corrected to count unparsable labels and a missing VIX channel, tested, and run again into a new directory (`-002`). The second run is the one reported.
