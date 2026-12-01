# A006 — E004: pricing sensitivity of the version 3 conclusions

All P&L figures are per one-lot spread, in dollars, on model prices scaled by the scenario. The full tables are in
[experiments/E004/result-758b993.md](../experiments/E004/result-758b993.md), produced by
`scripts/e004-pricing-scenarios.py` and unedited. "a" is the entry multiplier, "b" the mark multiplier.

## 1. Metadata

- Analysis ID: A006
- Strategy ID: `odte-spx-credit-spread`
- Strategy Version: 3 (official baseline), plus `priceScenario` in the 16 cells
- Strategy Hash: control `2401322c41b2…` (unchanged); cells differ only by `trace` and `priceScenario`
- Run IDs: control `20261201-050911-69d12919`; 16 cells `20261201-050921-3ee80650` … `20261201-051109-d05bd7db`
  (list in the result file)
- Parent / Baseline Run ID: `20261201-032900-a25a579d` (version 3 official, A005)
- Experiment ID: E004
- Dataset: `rawdata`, hash `cd4d8831d7be…` (unchanged)
- Backtest Period: 2026-04-01 to 2026-11-24
- Engine Version / Commit: 0.1.0-SNAPSHOT, `758b993` for all 17 runs
- Working Tree Status: clean (`engineDirty: false` in all runs)
- Pricing Model: black-scholes, `pricingHash` `c702a02074f5…` in all runs
- Analysis Date: 2026-12-01
- Analyst / LLM Model: Claude Opus 5.5 (`claude-opus-5-5`)
- Previous Analysis IDs: A001–A005. Reviews: R001–R005 and the two E004 design reviews (in the E004 spec)

## 2. Executive Summary

### Overall Assessment

E004 met every acceptance criterion. The hook changes only fills, marks and the exits that follow from them: the
control reproduces version 3 exactly, all 16 cells have the same entries, the (1, 1) cell equals the control, and
the hold-to-close checks reproduce the design numbers (+7.05 at a = 0.6).

The answer to E004's question is that **the strategy's simulated P&L is not robust to plausible pricing errors.**
Its sign is set mostly by the ratio of the mark error to the entry error, which nothing in the data measures:

- When marks are overstated relative to entries (b > a), every cell loses (−1,177 to −5,066).
- When marks are understated (b < a), every cell wins (+1,271 to +3,270).
- On the symmetric diagonal it goes from −437 (0.6) and −12 (0.8) to +286 (1.0) and +697 (1.2), because the fixed
  0.05 slippage weighs more on smaller credits.

Two findings do hold everywhere: holding a stopped trade to the close beats stopping it (C3), and in the
development period score-5 entries do worse than score ≥ 6 entries (C7c). Neither is a P&L claim for the strategy.

### Key Strengths

- Clean, fully reproducible experiment: one commit, exact identity checks, conclusions fixed before the run.
- Two conclusions are ROBUST and one more (C2) is directionally stable wherever marks are not understated.

### Key Weaknesses

- C1 (net P&L positive) and C6 (PUT better than CALL) are REVERSED: they fail in symmetric cells.
- Simulated exits are as uncertain as simulated entries, and E004 shows exit pricing matters at least as much.

### Primary Research Priority

Evaluate entry experiments on pricing-independent outcomes (the full-horizon fields) and collect real option
quotes for marks, not only for entries, before any P&L-based decision.

## 3. Data Quality & Reliability

Same dataset and data quality as A005. Control vs archived version 3 (`scripts/compare-diagnostic-runs.py`): all
preconditions PASS, all differences 0, 4 metadata changes (run ID, times, commit), Regression Result PASS.

Acceptance checks (all PASS): same commit, clean tree, same data hash and pricing hash in all 17 runs; control has
no scenario; exactly the 16 cells; same strategy config apart from `trace` and `priceScenario`; every trade has a
P&L and a close distance; entries (including scores and rule results) equal the control in every cell; the (1, 1)
cell equals the control trade for trade; all-trade hold-to-close 7.05 / 1,431.07 / 2,855.09 / 4,279.10 for
a = 0.6 / 0.8 / 1.0 / 1.2, identical across b; no `SETTLED_AT_CLOSE` exit occurred.

Reliability: Data MEDIUM-HIGH (unchanged). Pricing **LOW, and now shown to decide the sign of the result**.
Statistical confidence LOW (111 trades). Reproducibility HIGH.

## 4. Performance Analysis — net P&L by cell

| a \ b | 0.6 | 0.8 | 1.0 | 1.2 |
|---|---|---|---|---|
| 0.6 | −437 (38 stops) | −1,827 (57) | −3,612 (81) | −5,066 (94) |
| 0.8 | +1,271 (23) | −12 (35) | −1,305 (48) | −3,383 (67) |
| 1.0 | +2,202 (19) | +1,685 (24) | **+286 (34)** | −1,177 (43) |
| 1.2 | +3,270 (13) | +2,873 (19) | +2,076 (24) | +697 (32) |

Profit factor ranges from 0.07 to 2.83 and max drawdown from 482 to 5,066. The number of stops alone moves from 13
to 94 with the same 111 entries: the exits are a property of the pricing assumption as much as of the market.

## 5. Conclusions under test

| ID | Conclusion | Classification | Pass / fail of 16 | Comment |
|---|---|---|---|---|
| C1 | Net P&L is positive | **REVERSED** | 8 / 8 | Fails at (0.6, 0.6) and (0.8, 0.8); positive wherever b ≤ a, except (0.6, 0.6) and (0.8, 0.8) |
| C2 | Most losses are stops the price path does not confirm | SENSITIVE | 13 / 3 | Holds in every cell with b ≥ a; fails at (1.0, 0.6), (1.2, 0.6), (1.2, 0.8), where few stops fire |
| C3 | Holding a stopped trade to the close beats stopping it | **ROBUST** | 16 / 0 | Paired gain +899 to +5,184; but the held stops are themselves negative in 9 cells |
| C4 | Development loses, reference wins | SENSITIVE | 6 / 10 | Holds on the whole diagonal; with b < a both periods win, with b ≫ a both lose |
| C5 | 10:00 entries do worse than 10:05–10:55 | SENSITIVE | 13 / 3 | Fails only where a > b (cheap marks): 10:00 entries then do better |
| C6 | PUT does better than CALL | **REVERSED** | 13 / 3 | Fails at (0.8, 0.8) by 0.17 per trade; the side difference is small everywhere |
| C7a | Dev: wall TRUE better than not | SENSITIVE | 15 / 1 | Fails only at (1.2, 0.6) |
| C7b | Ref: wall TRUE worse than not | SENSITIVE | 9 / 7 | Weak; the A004 reversal between periods is not reliable |
| C7c | Dev: score 5 worse than score ≥ 6 | **ROBUST** | 16 / 0 | Same direction in every cell (−10.8 to −38.3 per trade) |
| C7d | Ref: score 5 better than score ≥ 6 | SENSITIVE | 14 / 2 | Fails at (0.6, 1.0), (0.6, 1.2) by about 1 per trade |
| C7e | Dev: gamma TRUE worse than not | SENSITIVE | 12 / 4 | |
| C7f | Ref: gamma TRUE worse than not | SENSITIVE | 15 / 1 | |

Notes:

- **C3 is narrower than it looks.** It compares, on the trades that stopped in each cell, holding against stopping.
  It does not say removing the stop makes the strategy profitable: the held stops still lose money in 9 of 16
  cells (e.g. −1,142 at (0.6, 0.6)), and holding everything gives only +7 at a = 0.6. It also takes the tail risk
  of a full loss (06-10, −942). It supports D002 as stated ("the stop exits trades that would have recovered");
  it does not support a wider stop as a profit improvement.
- **C7c is the only rule finding that survives,** and it is the development period only; in the reference period
  the direction reverses (C7d). D004 (rule effects reverse between periods) is therefore unchanged, and now
  pricing-independent in that sense.
- **C5 mostly holds**, and its pricing-independent version (A005: smaller distance at 60 minutes for 10:00
  entries) does not depend on prices at all.

## 6. Diagnosis — status after E004

| ID | Title | Status before | Status now | Note |
|---|---|---|---|---|
| D002 | The 2× stop exits trades that would have recovered | SUPPORTED | SUPPORTED | C3 ROBUST in all 16 cells; but the profit effect of a different stop is not identifiable from model marks |
| D003 | Model prices are about 1.7× real fills | SUSPECTED | SUSPECTED, **decisive** | Entry ratio only; the mark error, which E004 shows decides the sign, is unmeasured |
| D004 | Rule effects reverse between periods | INCONCLUSIVE | INCONCLUSIVE | C7c robust in development, C7d reverses in reference |
| D005 | Results depend on the period | SUSPECTED | SUSPECTED | C4 holds on the diagonal only |
| D006 | Entries crowd at 10:00 | SUPPORTED | SUPPORTED | C5 holds in 13 of 16; A005's price-path evidence is pricing-independent |

### Diagnosis D011 — Simulated P&L is not identifiable without real mark prices

- Category: PRICING_MODEL
- Severity: HIGH
- Status: CONFIRMED (E004)
- Confidence: HIGH

#### Observation

With identical entries, net P&L ranges from −5,066 to +3,270 across the grid, and its sign follows b − a. On the
diagonal it also changes sign between 0.8 and 1.0. Stop counts range from 13 to 94.

#### Impact

No P&L-based conclusion (profitability, a better stop, a better take-profit, rule P&L effects) can be trusted until
the mark error is measured. Exit experiments judged on simulated P&L (E002, E006) would mostly measure the pricing
assumption.

#### Verification Method

Real option quotes during the life of a trade (bid/ask of the spread at several times), compared with the model's
marks at the same times.

## 11. Recommended Next Step — re-assessment of E002, E005, E009 (requested by the user)

| Experiment | Assessment | Recommendation |
|---|---|---|
| E002 stop multiple | Its outcome is exactly what E004 shows to be pricing-dependent; C3 already answers the pricing-independent part | **Keep deferred** until real mark data exist; if run earlier, judge only on price-path fields and report all 16 pricing cells |
| E005 `entryStart` 10:30 | Entry quality, directly the user's main objective; D006 is supported on pricing-independent data | **Next.** Primary outcomes: full-horizon fields (breach, MAE, distance at 30/60/120 minutes, close OTM); P&L reported under the four diagonal cells as sensitivity, not as the criterion |
| E009 entry persistence | Entry quality; independent of E005 | **After E005**, same evaluation rule |

Also recommended, outside the strategy code: start recording real spread quotes for open positions (D011). E010–
E012 stay not recommended (A005).

## 13. Final Recommendation

**COLLECT_MORE_DATA** (real mark prices) — and continue entry experiments judged on pricing-independent outcomes:
E005 next, then E009; E002 stays deferred.

### Human Decision

APPROVED (2026-12-01):

1. E004 ACCEPTED, with its findings. No further pricing model optimization at this stage.
2. E002 DEFERRED until enough real option mark data are available.
3. E005 APPROVED as the next experiment: `entryStart` 10:00 → 10:30, every other setting unchanged;
   underlying price-path metrics before simulated P&L; matched-day comparisons, fixed-horizon risk metrics,
   trade frequency and initial strike distance; acceptance criteria defined before the run.
4. E009 APPROVED IN PRINCIPLE: after E005 is completed and reviewed; branches independently from v3; not
   combined with E005 automatically.
5. Real option quote collection APPROVED: bid/ask quotes during each position's life, aligned with the 5-minute
   evaluation steps where possible; independent of entry research; it does not delay E005 or E009.
6. Official baseline unchanged: version 3. Accepting any candidate needs a separate review and human decision.

Research priority: entry signal quality rather than simulated exit profitability.
