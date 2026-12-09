# Shared parity fixtures

**PROPOSED — NOT IMPLEMENTED**

Nothing here is built or run.

## Form

- Synthetic data only, with dates in the year 2000, so a fixture can never be confused with market history.
- One directory per case: input day file, optional stub quotes, expected records. Python and Java read the same files.
- Selection cases take an **injected valuation function** (a table of strike to value), so odd values can be forced.
  The selector must therefore be written to accept one.
- Pricer parity is separate: a table of (spot, strike, VIX, time, type) priced by the Java classes, which Python reaches
  through the bridge and must reproduce exactly.
- Comparison: decimals and enums exact; binary64 values bit-equal after parsing where both come from Java, otherwise
  within 1e-12.

## Required cases

| # | Case | Expected behavior |
|---|---|---|
| 1 | Complete opening history | at 10:00 R0 ready, `range30m` AVAILABLE, `displacement30m` UNKNOWN; at 10:05 R1 and R2 ready; `openingComplete` true |
| 2 | Missing 09:30 candle | `openingComplete` false; R0 first ready 10:05, R1 and R2 10:10; observed extremes exist |
| 3 | Missing displacement endpoint | that displacement UNKNOWN; others unaffected; no nearby bar used |
| 4 | Missing intermediate displacement bar | `displacement30m` AVAILABLE, `intermediateMissing30m` 1; `range30m` UNKNOWN |
| 5 | Missing range constituent bar | ranges containing it UNKNOWN; a missing bar at T−15 does **not** affect `range15m` |
| 6 | Missing VIX | `vixStatus` ROW_MISSING or VALUE_MISSING; value null; R0 to R2 not ready; construction UNKNOWN `NO_VIX`; labels unaffected |
| 7 | Invalid VIX | status OUT_OF_RANGE or STEP_REJECTED; raw value kept; construction UNKNOWN `REJECTED_VIX` |
| 8 | Identical duplicates | one kept, flag recorded, results as without the duplicate |
| 9 | Conflicting duplicates | observation unusable; every window touching it UNKNOWN |
| 10 | Out-of-order observation | a row labelled earlier than one already read is flagged and unusable until a safe reorder contract exists; other rows are unaffected |
| 11 | Zero session range | `sessionLocationObserved` UNKNOWN `ZERO_SESSION_RANGE`; `range15m` is 0, AVAILABLE |
| 12 | Zero range-evolution denominator | `rangeEvolution` UNKNOWN `ZERO_DENOMINATOR`; R2 not ready, R0 and R1 unaffected |
| 13 | Complete future risk path | all horizons COMPLETE, monotone, anchor bar's high and low ignored |
| 14 | Missing future risk bar | horizons containing it PARTIAL; shorter ones COMPLETE; `mae` null, slot listed |
| 15 | Partial adverse observation | S 5000, usable lows reach 4980, one bar missing: `observedMae` 20, "exceeds 15" TRUE, "exceeds 25" UNKNOWN |
| 16 | Both directions supported | two VALID constructions from the same inputs; two label records sharing the anchor |
| 17 | Only one direction constructible | one VALID, the other INFEASIBLE; both rows exist; labels exist for both sides |
| 18 | Unbracketed short premium | every value below 1.10: INFEASIBLE `NOT_BRACKETED`, closest quotes recorded, no strike |
| 19 | Strike-selection tie | values 1.20 (nearer) and 1.00 (farther): farther wins. In binary64 the deviations are not equal, so the 1e-12 tolerance is what makes this a tie |
| 20 | Invalid raw spread difference | long value above short: INVALID `RAW_SPREAD_OUT_OF_RANGE`; unclamped kept, clamped 0, `clampActivated` true |
| 21 | Scenario-infeasible credit | raw 0.05: geometry VALID; Baseline FEASIBLE (0.025), Conservative INFEASIBLE (−0.01) |
| 22 | ADR greater than 1 | spot 5000, short put 4980, mae 30: ADR 1.5, not capped |
| 23 | Early-close session | rows kept; `INELIGIBLE_EARLY_CLOSE`, construction state null; horizons past the close NOT_APPLICABLE |
| 24 | Missing 15:45 valuation | outcome UNRESOLVED with bounds; no stale or settlement price; trade stays in reports |

## Additional proposed cases

| # | Case | Expected behavior |
|---|---|---|
| 25 | Truncation invariance | cutting the file after T changes no layer 1 or 3 value at T |
| 26 | Premarket VIX far from the open | first 09:30 row judged by range only and accepted |
| 27 | Equal session high twice | `minutesSinceHigh` measured from the later bar; label `timeToMaeMinutes` from the first |
| 28 | Date after the clock change | offset −05:00, same clocks and results |
| 29 | One strike fails to price | UNKNOWN `INCOMPLETE_SEARCH`, provisional strike recorded, not used |
| 30 | Join with a different pricing configuration | the join fails |
