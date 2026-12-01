# E004 — Pricing sensitivity

- Status: APPROVED design (revised after two external design reviews; the user asked for it to be implemented,
  2026-11-30). Implemented in `758b993`; run on 2026-12-01; result below and in A006 (human decision pending).
- From: A001 (D003), R001, R002, A005 (D002, D003); design review of 2026-11-30 (section "Design review")
- Category: PRICING_MODEL
- Baseline: version 3 (official), run `20261201-032900-a25a579d` (clean, commit `55d93eb`)
- Candidates: version 3 with a pricing scenario. No rule, weight, threshold, time window, strike or exit parameter
  changes.

The goal is to learn which conclusions survive reasonable pricing errors, not to make the pricing model more
accurate and not to make the strategy more profitable. Better P&L in some scenario is not a result.

## Hypothesis

A004 and A005 rest on model prices that may be about 1.7× real fills (D003). A005 found that most losses are
stop-losses fired by model marks before SPX threatened the strike (D002), and that holding to the close looks much
better with model credits than with lower credits. E004 tests which of the current conclusions keep their
direction when entry credits and later marks are wrong, together or in different proportions.

**Slippage convention.** E004 scales the model price and then deducts the fixed slippage (0.05, unchanged). A005's
"+129 at credit ÷ 1.71" scaled the fill instead, which also scales the slippage. Recomputed on the 111 version 3
trades, holding all of them to the close gives:

| Entry credit | All-trade hold-to-close P&L |
|---|---|
| fill ÷ 1.71 (A005 section 7) | +129.23 |
| price ÷ 1.71, then − 0.05 (E004 convention) | −101.21 |
| price × 0.6, then − 0.05 (E004 convention) | +7.05 |

The E004 convention is the approved one (absolute slippage preserved), and −101.21 is the result under that
convention. D003 itself does not decide between the two: `modelToReal` is the model price divided by the real
entry fill, so it establishes neither a separate 0.05 execution cost nor any multiplier for later marks. With
entries fixed, the all-trade hold-to-close P&L depends on the entry multiplier only, so every a = 0.6 cell must
reproduce +7.05 (the full-precision total is 7.0518…).

## Design

### The pricing scenario

One new setting, absent by default, so version 3 runs unchanged:

```json
"priceScenario": { "entryMultiplier": 0.6, "markMultiplier": 1.0 }
```

| Price | Model value | In the scenario |
|---|---|---|
| Entry credit (the candidate's price) | p | `min(width, a × p)`, a = `entryMultiplier` |
| Entry fill | p − slippage | `min(width, a × p) − slippage` (absolute slippage unchanged) |
| Mark of the held spread, before expiry | m (already within `[0, width]`) | b = 1: m itself (no arithmetic). Otherwise `clamp(I + b × (m − I), 0, width)`, b = `markMultiplier`, I = intrinsic at the current SPX |
| Exit fill | m + slippage | scenario mark + slippage (unchanged rule) |
| Settlement at the close (`SETTLED_AT_CLOSE`) | intrinsic at the last candle | unchanged, never scaled |

- **Only the time value of a mark is scaled, without an intrinsic floor.** `m − I` is the model's time value; it
  can be negative for a spread with both legs in the money (for example I = 10, m = 8 on a 10-point spread), and it
  is scaled as it is. The result is only bounded to `[0, width]`. At b = 1 the model mark is returned directly,
  because the formula, although algebraically equal to m, can change the last bit in floating point (10 + (3.81 −
  10) = 3.8100000000000005). For the out-of-the-money marks that make up almost every step the rule equals scaling
  the whole mark.
- **Entry decisions do not see the scenario.** Strike selection uses the model's delta, and the entry checks
  (`INVALID_PRICE`, the `minCredit` warning) and the facts `callCredit`/`putCredit` use the unscaled model price.
  The scenario is applied when the position is opened. So every cell has the same entries (date, time, side,
  strikes) as version 3. The run checks this, it does not assume it.
- **Exits use the scenario consistently.** The stop-loss (`mark ≥ 2 × fill`) and take-profit (`mark ≤ 0.25 ×
  fill`) compare the scenario mark with the scenario fill, so exit times and reasons can change. That change is
  what E004 measures.
- **A non-positive fill fails the run.** If an entry that the unscaled run opens gets `fill ≤ 0` in the scenario,
  the run stops with an error naming the date, time, model price, multiplier and computed fill. Skipping the trade
  would break the fixed-entry design. Multipliers are only required to be finite and > 0, so this can happen
  outside the grid (a = 0.1 on the smallest entry gives 0.1 × 0.4968 − 0.05 ≈ −0.0003). Inside the grid it cannot:
  the smallest version 3 entry price is 0.50, so at a = 0.6 the smallest fill is 0.25. The width cap never binds
  in this grid (largest a × p = 1.0).
- The real-trade comparison (`details.realTrades`) keeps the unscaled model price, because it measures the model.
- `manifest.assumptions.priceScenario` records the multipliers when the setting is present. `pricingHash` is
  unchanged (the model is unchanged).

### Scenario grid

Entry multiplier a and mark multiplier b, each in {0.6, 0.8, 1.0, 1.2}: 16 cells, all reported. This is a fixed
grid chosen before any run, not a search; no cell is selected as "best".

- Symmetric cells: a = b (4 cells). Exits can still change there: slippage is absolute (R002), and for an
  in-the-money spread the scenario mark is a × m + (1 − a) × I before clipping, so the intrinsic term can move an
  exit even without slippage. The size of the diagonal effect is for the experiment to measure.
- a < b: the model overprices the entry relative to later marks; a > b: the reverse.
- The observed entry ratio (1 / 1.71 ≈ 0.58) concerns entries only, so the four a = 0.6 cells are equally close
  to it; no cell is singled out as the D003 case.

### Conclusions under test (fixed before the run)

Each conclusion is a yes/no test per cell. A tie (a difference of exactly 0) counts as "does not hold". A cell
where a group needed by the test is empty is "not testable" and reported as such.

| ID | Conclusion (version 3) | Per-cell test | Baseline (a = b = 1) |
|---|---|---|---|
| C1 | Net P&L is positive | total net P&L > 0. Also reported, not tested: expectancy, profit factor, max drawdown, net P&L ÷ max drawdown, per trade and per valid day. These describe the sample; they cannot establish an edge | +286 |
| C2 | Most losses are stops the price path does not confirm (D002) | among all losing trades in the cell, the share that are stop-losses AND never touched the short strike through 15:45 AND closed out of the money is > 50 % | 22 of 34 losses = 65 % |
| C3 | Holding a stopped trade to the close beats stopping it | over the trades that stopped in the cell, Σ(hold-to-close P&L − actual P&L) > 0, both from the same entry fill, hold-to-close valued at the unscaled intrinsic of the closing candle. Also reported: stop count, and the all-trade hold-to-close P&L | 34 stops: +579 held vs −2,983 actual |
| C4 | The development period loses and the reference period wins (D005) | net P&L 04-01 to 08-31 < 0 AND net P&L 09-01 to 11-24 > 0 | −475 / +761 |
| C5 | 10:00 entries do worse than 10:05–10:55 entries (D006) | expectancy(10:00) < expectancy(10:05–10:55) | +0.5 vs +15.3 |
| C6 | PUT does better than CALL | expectancy(PUT) > expectancy(CALL) | +3.5 vs +1.4 |
| C7 | The A004 rule subgroups keep their direction in each period | for each pair (wall TRUE vs not TRUE, score 5 vs ≥ 6, gamma TRUE vs not TRUE) and each period, the sign of expectancy(first group) − expectancy(second group) equals its baseline sign; six separate tests (C7a–C7f) | per A004 section 6 |

**Overall classification**, from the 16 cell results of a test:

- **ROBUST**: it holds in all 16 cells.
- **SENSITIVE**: it holds in all 4 symmetric cells but fails in at least one asymmetric cell.
- **REVERSED**: it fails in at least one symmetric cell (this applies even if other cells are not testable).
- **INCOMPLETE**: some cells are not testable and the rules above cannot be applied (no symmetric cell fails, but
  a ROBUST or SENSITIVE verdict would need a cell that is not testable). The counts of passing, failing and
  untestable cells are always reported.

C2's price-path part (touched the strike or not, out of the money at the close) does not depend on pricing; only
which trades are stops and which are losses does.

## Tests

- Identity: b = 1 returns the model mark exactly (bit for bit), including a fixture with both legs in the money
  where m < I (I = 10, m = 8), and a fractional fixture (I = 10, m = 3.81) that the plain formula would change in
  the last bit. The scenario mark does not trigger a stop that the unscaled run does not.
- Entry: entry credit = min(width, a × p), fill = min(width, a × p) − slippage, including a case where the cap
  binds.
- Mark: out of the money, b × m; in the money, I + b × (m − I); bounded to [0, width] at both ends.
- Settlement at the close: intrinsic, independent of a and b.
- A fixture day: for several (a, b), the entry decision, time, side and strikes equal the unscaled run, while the
  exit can differ.
- Settings validation: multipliers finite and > 0, otherwise a clear error; unknown keys rejected.
- An entry whose scenario fill is ≤ 0 (for example a = 0.1 on a 0.4968 entry) fails the run with the date, time,
  price, multiplier and fill in the message.
- Assumptions record the scenario only when it is set; `pricingHash` does not change with it.

## Run

All cells come from one new clean commit (the hook's implementation), full period 2026-04-01 to 2026-11-24, each
run a new file in `backtest-results`:

1. **Control:** the version 3 configuration without `priceScenario`, trace on. Compared with the archived version 3
   run using `scripts/compare-diagnostic-runs.py`: must PASS (only metadata such as the commit may differ).
2. **Explicit identity:** `priceScenario` (1.0, 1.0), trace off. Its trades must equal the control's trades in
   every field, which exercises the new hook at b = 1.
3. **The other 15 cells**, trace off. The (1.0, 1.0) cell of the grid is the explicit identity run.
4. A script in `scripts/` checks the entries of all runs against the control, recomputes the hold-to-close values,
   and builds the C1–C7 tables.

## Acceptance criteria (for the experiment, not for any scenario)

1. All runs (control and 16 cells) come from one clean commit with the same dataset hash and pricing model hash.
2. The control matches the archived version 3 run (compare script PASS).
3. The explicit (1.0, 1.0) cell matches the control's trades in every field.
4. Entries (date, time, side, short and long strike) are identical to the control in every cell.
5. The all-trade hold-to-close P&L, summed at full precision over the trades and rounded once to cents, equals
   +7.05 in every a = 0.6 cell, and is the same across b for each a.
6. Every `SETTLED_AT_CLOSE` exit, if any, equals the intrinsic at the last candle.
7. Every test C1–C7 is classified, with the table behind it.

## Rejection criteria

- Any entry differs between cells (the hook leaks into decisions): fix the hook and re-run all cells.
- The control or the identity cell differs from version 3.

## Limitations (to repeat in the analysis)

- Constant multipliers. Real errors depend on moneyness, time to expiry and volatility; the grid only brackets them.
- D003 is measured on 20 real entries only; the exit error of the model is unmeasured.
- Real exits are manual (R002), so the simulated stop is itself a model.
- The close is the last candle, not the official settlement.
- The C1 tests describe this sample and cannot establish whether the strategy has an edge.
- E004 does not change the strategy and does not pick a pricing correction. If a conclusion is SENSITIVE or
  REVERSED, the next step is better price evidence (real quotes), not tuning.

## Design review (2026-11-30)

An external model reviewed the first draft. All five findings and the minor correction were checked against the
data and the code and accepted (first review):

| Finding | Response |
|---|---|
| High: an intrinsic floor breaks the b = 1 identity when both legs are in the money (the Black-Scholes spread can be below intrinsic) | Accepted. No floor; bound to [0, width]; b = 1 is exact; a fixture with m < I added |
| High: the slippage convention flips the sign of hold-to-close P&L (+129.23 vs −101.21 at 1/1.71; +7.05 at 0.6) | Accepted; numbers reproduced. Fixed-slippage convention kept and explained under Hypothesis; +7.05 is an acceptance check |
| High: reusing the archived run conflicts with the same-commit criterion | Accepted. Control and all cells from one new commit; control compared with the archived run; explicit (1, 1) cell tests the hook |
| Medium: C3 must be stop-specific | Accepted. Paired difference on the trades that stopped in each cell; baseline +579 vs −2,983 on 34 stops reproduced |
| Medium: classification rules left room for different verdicts | Accepted. Per-cell tests, ties, empty groups and the overall rule are defined; C2 uses all losing trades and both path conditions (22 of 34 at baseline); C7 tests the within-period difference |
| Minor: apply the width cap before slippage | Accepted: fill = min(width, a × p) − slippage |

Second review (2026-11-30), all accepted:

| Finding | Response |
|---|---|
| Medium: a scenario can give an otherwise valid entry a fill ≤ 0 | Accepted. The run fails with the date, time, price, multiplier and fill; never skipped. Test added |
| Medium: D003 does not support "overstates" or singling out (0.6, 0.6) | Accepted. −101.21 is described as the result under E004's convention; `modelToReal` measures entry fills only; the four a = 0.6 cells are equally close |
| Medium: incomplete grids need an explicit verdict | Accepted. INCOMPLETE added; REVERSED kept when a symmetric cell fails; counts always reported |
| Low: +7.05 must be compared after rounding | Accepted. Full-precision sum, rounded once to cents (7.0518… → 7.05) |
| Low: b = 1 must return m directly | Accepted. Identity branch and a fractional fixture (10 + (3.81 − 10) = 3.8100000000000005) |
| Wording: diagonal exits can change through the intrinsic term, not only slippage | Accepted; the size is left for the experiment |

## Result

Run from clean commit `758b993` on 2026-12-01: control `20261201-050911-69d12919` and 16 cells (list and full
tables: [E004/result-758b993.md](E004/result-758b993.md)). All 7 acceptance criteria are met; the control matches
the archived version 3 run (compare script PASS).

| Test | Classification | Pass / fail of 16 |
|---|---|---|
| C1 net P&L > 0 | REVERSED | 8 / 8 |
| C2 unconfirmed stops > 50 % of losses | SENSITIVE | 13 / 3 |
| C3 holding stopped trades beats stopping | ROBUST | 16 / 0 |
| C4 development < 0 and reference > 0 | SENSITIVE | 6 / 10 |
| C5 10:00 worse than 10:05–10:55 | SENSITIVE | 13 / 3 |
| C6 PUT better than CALL | REVERSED | 13 / 3 |
| C7a / C7b wall, dev / ref | SENSITIVE / SENSITIVE | 15 / 1, 9 / 7 |
| C7c / C7d score, dev / ref | ROBUST / SENSITIVE | 16 / 0, 14 / 2 |
| C7e / C7f gamma, dev / ref | SENSITIVE / SENSITIVE | 12 / 4, 15 / 1 |

Net P&L ranges from −5,066 to +3,270 with identical entries, and its sign follows the mark error relative to the
entry error. Interpretation, diagnosis D011 and the re-assessment of E002, E005 and E009: A006.
