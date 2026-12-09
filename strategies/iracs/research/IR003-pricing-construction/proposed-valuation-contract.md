# IRACS valuation and exit contract

**PROPOSED — NOT FROZEN**

No execution convention here is approved. P-labels refer to [report](report.md) section O.

## Fixed by the owner

`C` = actual modeled net entry credit (> 0). Take profit when `ExitDebit ≤ 0.30 × C`. Stop when
`ExitDebit ≥ 2.00 × C`. Mandatory liquidation no later than 15:45 ET. No other exit rule.

## Proposed conventions

| Topic | Proposal |
|---|---|
| `C` | the scenario's adjusted entry credit |
| `ExitDebit` | the scenario's adjusted debit, `clamp(rawDebit × exitFactor + slippage, 0, 10)`; `rawDebit` = short − long value |
| Observation | one mark per completed five-minute bar, using that bar's close and the VIX row of the same time. Close-based triggers only |
| Entry bar | no exit test at entry; first test at T + 5 |
| Trigger inclusivity | both inclusive, comparison tolerance 1e-12 option points (the Java `ADJUSTED_DEBIT` rule; Track B Policy D used a strict stop) |
| Priority at one mark | stop, then target, then time. Stop and target cannot both hold on one close mark when C > 0 |
| Intrabar | not recoverable from five-minute OHLC. Record, as a diagnostic only, whether the bar's high and low would have reached either threshold |
| Fill | the debit of the triggering mark. A stop is a trigger, not a price: the realized loss can exceed 100% of C, up to `width − C` plus fees |
| Deadline mark (P6) | the mark of the bar completing 15:45, under the D1 zero-delay assumption |
| Missing mark while open | no test at that clock; never carry a price or VIX forward; count the gaps |
| Missing deadline mark (P7) | research: outcome UNRESOLVED with bounds from C and width. Production behavior is not decided |
| Expiry settlement | not part of the contract; every position should be closed by 15:45 |
| Result | gross = `(C − exitDebit) × 100`; net = gross − round-trip fee. Report both |

## Existing scenarios

| | Track B Baseline | Track B Conservative | Track A Base | Track A E004 stress |
|---|---|---|---|---|
| Entry credit | raw − 0.025 | 0.8 × raw − 0.05 | model − 0.05 | min(10, a × model) − 0.05 |
| Exit debit | raw + 0.025 | 1.2 × raw + 0.05 | mark + 0.05 | intrinsic + b × time value, + 0.05 |
| Fee | $2 round trip | $4 round trip | commission setting, 0 | same |
| Purpose | reference model case | joint adverse entry and exit pricing | default backtest | direction of pricing error |
| Factors | 1.0 / 1.0 | 0.8 / 1.2 | — | a, b in {0.6, 0.8, 1.0, 1.2} |

Proposed (P5): report Track B **Baseline and Conservative** side by side, unchanged. Neither is an executable market
price. No new scenario.

## A property to review before adopting Conservative

This is algebra on the formulas above, not a historical calculation. Let `r` be the raw net credit and suppose the
raw spread value has not moved since entry.

- Baseline: `C = r − 0.025`; stop needs raw debit ≥ `2r − 0.075`; target needs raw debit ≤ `0.3r − 0.0325`.
- Conservative: `C = 0.8r − 0.05`; the stop is already met with no market move when `r ≤ 0.375`, and for larger `r`
  the margin is only `0.4r − 0.15` in adjusted debit. The target needs raw debit ≤ `0.2r − 0.054`, impossible when
  `r ≤ 0.27`.

IRACS sells a 1.10 short option, so `r` is below 1.10 by the value of the long option. For small `r`, Conservative
stops depend mostly on the assumed factors, not on the market.

## Capability of existing code

| Requirement | Java engine | Gap |
|---|---|---|
| 0.30 and 2.00 thresholds on adjusted debit | `takeProfitFraction` 0.30 (the fraction of credit **left**), `stopLossMultiple` 2.0, `ADJUSTED_DEBIT` | none |
| Deadline 15:45 | `exitBy` | exit is skipped if SPX or VIX is unusable; then late or settled at 16:00 |
| Exact observations | up to 10-minute carry of SPX and VIX | IRACS reader needed |
| Two scenarios | one slippage; `PriceScenario` scales time value, not the whole debit | cannot express Conservative as defined |

IRACS production is a new Java strategy (O7), so these are requirements for it, not changes to V3.
