# A018 — M004 / E016: momentum exhaustion replacing v3's static exhaustion rules

The full tables are in [experiments/E016/result-d472f18.md](../experiments/E016/result-d472f18.md), produced by
`scripts/e016-dynamic-exhaustion.py` and unedited. The design is
[research/M004-dynamic-exhaustion.md](../research/M004-dynamic-exhaustion.md) (revision 1, approved for an
implementation plan) with the plan's three points.

## 1. Metadata

- Analysis ID: A018
- Strategy ID: `odte-spx-credit-spread`
- Strategy Version: 3 (official baseline). The candidate is E016 / version 16: v3 with `call-up-exhaustion` and
  `put-down-exhaustion` replaced in place by `call-up-momentum-exhaustion` and `put-down-momentum-exhaustion`. The
  sides and the 2 points are unchanged, and the threshold is fixed at 0.16.
- Runs: 8 development runs from the clean commit `d472f18` (build and tree clean before and after), period exactly
  2026-04-01..2026-08-31:

  | Cell (entry, mark) | v3 | E016 |
  |---|---|---|
  | (1, 1), traced | `20261203-044107-9f628490` | `20261203-044140-3a79ac4f` |
  | (0.6, 0.6) | `20261203-044115-f3d68098` | `20261203-044150-1267eca4` |
  | (0.6, 1.0) | `20261203-044121-2d1d1e52` | `20261203-044156-892d9829` |
  | (1.0, 0.6) | `20261203-044130-16334e8e` | `20261203-044202-508cf6dc` |

- Reconciliation baseline: D015 `20261202-184054-98cce0f1`, development records only.
- Research task: M004
- Dataset: `rawdata`, **development dates only**. The reference period and the validation reserve were not used.
- Script commit: `d472f18`; scored once, exit code 0.
- Analysis Date: 2026-12-03
- Analyst / LLM Model: Claude Opus 5.5 (`claude-opus-5-5`)
- Previous Analysis IDs: A001–A017

## 2. Executive Summary

**E016 is REJECTED by the criteria fixed before the run. Of the eight criteria, only trade frequency passed.**

- **Base cell (1, 1):**
  - net P&L −1206.18 against v3's −475.14, 731.04 lower;
  - profit factor 0.586 against 0.793;
  - expectancy −16.30 against −6.89 per resolved trade;
  - maximum drawdown 1385.08 against 1058.46.
- **Changed days:** E016 was better on 7 of the 18 and worse on 11. All of them are resolved.
- **Path guard:** near the short strike at 60 minutes, 17/74 against 13/69.
- **Pricing:** E016's net P&L is below v3's in all four cells.
- **Verdict row:** REJECTED by row 2 (all changed days resolved, more worse than better). Row 3 also applies
  (criterion 1 fails with no unresolved trade).
- **Scope of the conclusion:** this replacement rule is not supported **on this development sample and under the
  simulated pricing**. Nothing more general is claimed.

## 3. Checks (15, all PASS)

The checks ran in this order:
1. **Runs:**
   - the period and `dataDates`, and the trade and trace dates, all within development;
   - one clean commit, with the same data and pricing hashes;
   - configs differ only as allowed.
2. **Traces:**
   - the baseline has no duplicate step;
   - both (1, 1) traces are aligned with it by date and time, all 6650 steps.
3. **v3 step parity with the D015 baseline:** on all 6650 steps, the decision, reason, side, candidate, candidates,
   scores and every rule result agree.
4. **Fact parity:**
   - the three facts in both (1, 1) traces equal the exact-label candle preview, in presence and value;
   - 6410 of the 6650 steps have the facts.
5. **Preview:**
   - the identities file equals the preview regenerated from the candles;
   - the expectation holds: 69 and 74 trades; 18 changed days by class; remove-only 4 days (3 removed, 1 later on
     the same side); 17 days differ from remove-only; 0 tie breaks; 91 of 95 days at 10:00; the entry-time shifts.
6. **Entry identities:**
   - at most one trade per date;
   - both (1, 1) runs equal the preview, and every other cell equals its own (1, 1) run;
   - the E016 trace's new rule results agree with the facts, and the old rules are absent.
7. **Reconciliations, which read P&L, after the checks above:**
   - the control reproduces the D015 baseline's development trades;
   - on the 77 unchanged days, entry fill, exit time, exit reason and net P&L are equal in all four cells.

Scoring started only after all 15 checks had passed.

## 4. Results

### Decomposition (net P&L)

| Cell (entry, mark) | v3 | v3 − changed | E016 | E016 − v3 | Removal (v3's 12 original trades) | Addition (E016's 17 trades) |
|---|---|---|---|---|---|---|
| **(1, 1)** | −475.14 | −276.42 | −1206.18 | **−731.04** | **+198.72** | **−929.76** |
| (0.6, 0.6) | −600.12 | −262.73 | −847.48 | −247.36 | +337.39 | −584.75 |
| (0.6, 1.0) | −2785.36 | −2179.21 | −2986.88 | −201.52 | +606.15 | −807.67 |
| (1.0, 0.6) | 820.46 | 724.87 | 524.90 | −295.56 | −95.59 | −199.97 |

- **Removing the original entries:** v3's 12 trades on the changed days were net −198.72 in the base cell. Removing
  them alone would have helped in three of the four cells.
- **The entries E016 placed instead lost more in every cell.** The total addition is −929.76 in the base cell.
- **The addition is the source of the rejection, not the removal.** Removing the entries that E016 moves is not
  itself tested here, and it is not proposed: see §11.

### Base cell by class

| Class | Days | Removal | Addition | Sum |
|---|---|---|---|---|
| earlier | 6 | +59.96 | −342.59 | −282.63 |
| later, same side | 4 | +225.43 | −236.92 | −11.49 |
| later, other side | 1 | −48.33 | −74.22 | −122.55 |
| added | 6 | 0 | −276.03 | −276.03 |
| removed | 1 | −38.34 | 0 | −38.34 |

**Added trades (base cell):**
- 6 trades: 2 take-profits and 4 stops, together −276.03;
- that is a share of 0.378 of the total difference.
- In the (1.0, 0.6) cell they were positive (+136.99), the only cell where they were.

**Side switches (base cell):**
- **The four side-switch days** (06-30, 07-29 and 08-03 classified as earlier; 07-15 later on the other side) are
  together about −419.83. The other 14 changed days are together about −311.17.
- **No attribution to the side switch alone.** On the switch days the entry time, the side and the strikes all
  changed at once.
- **The earlier days are split.** Three same-side earlier entries were slightly better (+14.66 in total). The three
  earlier days with a switch were together −297.28.

### Base-cell metrics

| Arm | Trades | Net P&L | Win rate | Avg win | Avg loss | Expectancy | Profit factor | Max drawdown | Max losing streak | Stops / take-profits |
|---|---|---|---|---|---|---|---|---|---|---|
| v3 | 69 | −475.14 | 0.623 | 42.23 | −88.11 | −6.89 | 0.793 | 1058.46 | 4 | 26 / 43 |
| v3 − changed | 57 | −276.42 | 0.632 | 42.19 | −85.48 | −4.85 | 0.846 | 682.52 | 3 | 21 / 36 |
| E016 | 74 | −1206.18 | 0.554 | 41.70 | −88.37 | −16.30 | 0.586 | 1385.08 | 6 | 33 / 41 |

### Mechanism (entry identity only)

- **Removal-only replay:** it changes 4 days.
- **E016:** it changes 18. On 17 of them, E016's final entry identity differs from the removal-only replay's, and
  none of its 6 earlier or 6 added entries appears there.
- **What follows:** on those days, adding the momentum rules' points changed the decision. This is about entry
  identity and makes no claim about the cause of the outcomes.

### Criteria (development, fixed before the run)

| # | Criterion | Result |
|---|---|---|
| 1 | Net P&L, base cell: E016 > v3 | no (−1206.18 vs −475.14) |
| 2 | Not below v3 in at least 3 of 4 resolved cells | no (0 of 4) |
| 3 | Profit factor, base cell | no (0.586 vs 0.793) |
| 4 | Maximum drawdown, base cell | no (1385.08 vs 1058.46) |
| 5 | Expectancy per resolved trade, base cell | no (−16.30 vs −6.89) |
| 6 | Trades within 56–82 | yes (74) |
| 7 | Changed days better than worse, none unresolved | no (7 better, 11 worse) |
| 8 | Near-strike rate at 60 min not higher | no (17/74 vs 13/69, none missing) |

**Verdict: REJECTED.**

### States and 10:00

- **Trend states over the window steps** (total / scoring; identical from the candle preview and the traced E016
  run):
  - up: not decelerating 7/0, deceleration 8/3, stall 131/90, reversal 9/9;
  - down: not decelerating 12/0, deceleration 10/0, stall 119/80, reversal 26/26.
- **At 10:00:**
  - entries: v3 31, E016 28;
  - the new rules were TRUE at the 10:00 step on 5 days (call) and 6 days (put);
  - the facts were available on 91 of 95 days.

## 6. Data Quality & Reliability

- **Data and reproducibility: HIGH.**
  - The step parity, the fact parity (Java against the exact-label candles) and the entry identities all passed
    before any P&L was read.
  - The control reproduces the D015 baseline.
- **Statistical confidence: LOW to MODERATE.**
  - 18 changed days, all resolved; 11 were worse.
  - The direction of the result is the same in all four pricing cells, but four side-switch days carry more than
    half of the base-cell difference.
- **Simulated P&L.** The prices come from the model; no option-quote API is available. The cell levels differ
  widely, as in A006 and A017.

## 9. Diagnosis

**What E016 did:**
- Replacing the static exhaustion rules with momentum exhaustion moved, added or removed entries on 18 days.
- The entries it placed did worse than v3's, and worse than not trading them, in every pricing cell.
- The near-strike rate at 60 minutes rose.

**Hypothesis not supported on this sample** (for future sessions; not to be retested on the same data without new
evidence):
- "An SPX momentum exhaustion signal makes a better side and timing signal than v3's static exhaustion rules." The
  signal was: the previous 10 minutes moved at least 0.16 emDay in the trend, then momentum fell by at least 0.16.
- Result: not supported. The verdict is REJECTED, the addition contribution is negative in all four cells, and the
  changed days are 7 better against 11 worse.

## 11. Recommended Next Step

1. **v3 stays the official baseline.** E016 is not adopted.
2. **No rescue on this data:**
   - no other threshold, point value or state subset (for example stall only);
   - no "remove v3's exhaustion rules only" variant chosen after these results.

   The removal-only column above is a decomposition, not a tested candidate.
3. **The reference period and the data after 2026-11-24 stay sealed.**
4. **Records:** the original output `result-d472f18.md` and the 8 run files are kept unedited.
5. **What comes next** is decided after A018's review.

## 13. Final Recommendation

**KEEP_CURRENT** (v3 unchanged; E016 REJECTED).

### Human Decision

**APPROVED: KEEP_CURRENT** (user, 2026-12-03):
1. **A018 is approved.** E016 is rejected, and v3 stays the official baseline. The results and all limitations
   are preserved.
2. **No retuning on the same data:** not E016's threshold, its scoring weight or its trend-state conditions.
3. **Two observations are recorded:**
   - **Removal against addition.** In the base cell, removing v3's original entries on the changed days improved
     the P&L (+198.72), but the entries E016 placed instead did worse (−929.76). This is a decomposition, not a
     tested candidate. The removed set is the one E016's rule selected.
   - **Mostly stalls.** 81.7 % of the new rule's activations were stalls, not genuine deceleration. Over the window
     steps the rules scored 208 times:
     - stall 170 (up 90, down 80);
     - reversal 35 (up 9, down 26);
     - deceleration 3 (up 3, down 0).
4. **Next:** trend continuation instead of trend exhaustion, as one replacement entry rule on dynamic price
   behaviour. The design is reviewed before implementation. Development data only; the reference and validation
   periods stay sealed.
