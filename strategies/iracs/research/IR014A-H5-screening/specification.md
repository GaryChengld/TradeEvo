# IR014-A H5 limited screening: possible spot-excursion crossings inside five-minute bars — specification

**EXPLORATORY - NOT CONFIRMED, MODEL-PRICED.** Written and committed before the run. This is a **fixed-VIX spot-excursion screening**. It is not a rigorous option-price bound, and it infers no touch order, no fill and no intrabar volatility. It replaces no original exit or P&L, produces no revised performance, imputes nothing, selects and optimizes no rule, and executes none of H1, H3, H4 or H6. RUN-001, the diagnosis and the S4 verdicts are untouched. Authority: the owner's order of 2026-12-13 closing H2 and authorizing this screening on the registered 148-date calendar only (no date after 2026-11-24).

## Question

RUN-001 tests the stop and target only at five-minute close marks. While a RUN-001 position was open, could the spot range of a bar (its high and low) have taken the held spread's adjusted debit to the stop level or the target level between two marks?

## Population

The zero-delay trades of RUN-001 (V01, V03, V06, V11, V17, V21; both scenarios; V00 has none). They are **rebuilt** with the existing code from the sealed decisions, the sealed geometry and the same market view, and must equal RUN-001's published `trades.jsonl` row for row (trade set, status, reason, trigger time, gaps before exit, net bounds) or the run stops. The original results are used only to classify trades.

## Bars examined

The bar closing at mark m covers (m − 5, m]. For a trade entered at T, the bars examined are those closing at T + 5, T + 10, … up to the original exit mark for a STOP or TARGET exit, or up to the 15:45 mark for a deadline exit and for an unresolved trade (no close test ever triggered on those). Two kinds of bar:

- **Pre-exit bars**: every examined bar at which the close test did not trigger. A possible crossing here is a crossing the close marks missed.
- **The exit bar** (STOP and TARGET exits only): reported separately; only the opposite level is asked (a TARGET exit's bar: could the stop level also have been reached; a STOP exit's bar: the target level).

A bar is **unassessable** when its candle or the same-time VIX is unusable under the registered observation rules, when the file is missing, or when the model value cannot be formed. Nothing is imputed or carried forward; unassessable bars are counted by reason.

## Rule

For an assessable bar, the held spread is priced by the existing Java pricer at spot = the bar's high and at spot = the bar's low, each with **the VIX of the bar-close mark** (the only VIX the files give). Each value passes through the scenario's debit rule (Baseline D = m + 0.025; Conservative D = 1.2 m + 0.05; clamped to [0, 10]). With C the scenario credit:

- **Stop level possibly crossed** if the larger of the two debits is ≥ 2.00 C (inclusive, with the engine's 1e-12 tolerance).
- **Target level possibly crossed** if the smaller of the two debits is ≤ 0.30 C (inclusive).
- **Both levels possible in the bar** if both hold; the order is not inferred.

The screening assumes the spread's model value is monotone in spot within a bar (true for the vertical spreads and the model used); extremes in the interior of the bar are not examined.

## Reporting

For each scenario and variant, and by side (PCS, CCS):
1. Possible stop-level crossings missed by the close marks: bars and trades; split by original exit (TARGET, STOP, deadline or unresolved).
2. Possible target-level crossings missed by the close marks: the same.
3. Bars where both levels may have been crossed, and trades with such a bar.
4. Counts by variant, side and scenario.
5. Gap exposure (RUN-001's trades with missing close marks before the exit; gap-exposed target exits and their possible stop crossings) and the unassessable bars by reason, trades with no assessable bar, and trades fully assessed.
6. Particular exposure of V06 and V21: how many of their target exits (the source of their positive Baseline totals) have a bar where the stop level may have been crossed, and the **original** P&L of those trades as an exposure size (not a revised result), compared with the other variants' rates and with the D4 arithmetic of the diagnosis.

## Controls

- Registered inputs and RUN-001's manifest and artifact hashes checked before use; all 148 day files hashed; no date after 2026-11-24 opened.
- Every entry repriced and compared with the sealed premiums.
- The rebuilt RUN-001 equals the published rows. The bar view equals the market view the original run used, on every date.
- One run; no retry; output directory created first; create-only files; a failure leaves `FAILED.json`.

## Outputs

External directory `C:\Workspaces\sharedData\IRACS\runs\IR014-A-H5-SCREENING-RUN-001`: `results.json` (aggregates), `observations.jsonl` (one row per trade and scenario; **stays external**), `manifest.json`. Aggregates and the report are published.

## Limitations stated in advance

- The VIX moved inside each bar; pricing the extremes with the bar-close VIX can understate or overstate the model value at the extreme. A "possible crossing" is a screening flag under that assumption, not evidence that the level was reached, and the absence of a flag is not evidence that it was not.
- High and low carry no time and no order. Both levels flagged in one bar does not say which came first.
- No quotes, no fills, no stop-order mechanics: nothing here says what a stop order would have realized.
- Bars where the candle or VIX is missing are not examined; the screening is silent exactly where RUN-001 had gaps.
- Model-priced, one period, no confirmation sample.
