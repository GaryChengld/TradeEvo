# A019 — M005 / E017: trend continuation replacing v3's static exhaustion rules

The full tables are in [experiments/E017/result-5413f53.md](../experiments/E017/result-5413f53.md), produced by
`scripts/e017-trend-continuation.py` and unedited. The design is
[research/M005-trend-continuation.md](../research/M005-trend-continuation.md) (approved for an implementation plan,
with its review changes and the user-approved count correction).

## 1. Metadata

- Analysis ID: A019
- Strategy ID: `odte-spx-credit-spread`
- Strategy Version: 3 (official baseline)
- Candidate: E017 / version 17. It is v3 with `call-up-exhaustion` and `put-down-exhaustion` replaced in place by
  `call-down-continuation` and `put-up-continuation`, with the same sides and 2 points. Each new rule needs both
  10-minute windows strictly with the trend and |`spxMom20mEm`| ≥ 0.23.
- Runs: 8 development runs from the clean commit `5413f53` (build and tree clean before and after), period exactly
  2026-04-01..2026-08-31:

  | Cell (entry, mark) | v3 | E017 |
  |---|---|---|
  | (1, 1), traced | `20261203-055206-3e759c8e` | `20261203-055236-e476e2a3` |
  | (0.6, 0.6) | `20261203-055216-f4784b0d` | `20261203-055246-12e94ca1` |
  | (0.6, 1.0) | `20261203-055222-5fb27264` | `20261203-055252-d981ef1c` |
  | (1.0, 0.6) | `20261203-055229-94c58a55` | `20261203-055259-6b04e7f5` |

- Reconciliation baseline: D015 `20261202-184054-98cce0f1`, development records only.
- Research task: M005
- Dataset: `rawdata`, **development dates only**. The reference period and the validation reserve were not used.
- Script commit: `5413f53`; scored once, exit code 0.
- Analysis Date: 2026-12-03
- Analyst / LLM Model: Claude Opus 5.5 (`claude-opus-5-5`)
- Previous Analysis IDs: A001–A018

## 2. Executive Summary

**E017 passes all eight criteria fixed before the run, so its verdict is PENDING_VALIDATION.** That is the best
possible outcome on this data. It is not an adoption: the reference and validation periods stay sealed.

- **Base cell (1, 1):**

  | Metric | E017 | v3 |
  |---|---|---|
  | Net P&L | −159.68 | −475.14 (E017 +315.46) |
  | Profit factor | 0.931 | 0.793 |
  | Expectancy per resolved trade | −2.02 | −6.89 |
  | Win rate | 0.646 | 0.623 |
  | Maximum drawdown | 540.07 | 1058.46 |
  | Trades | 79 | 69 |

- **E017 is above v3 in all four pricing cells.**
- **Changed days:** 27, with E017 better on 16 and worse on 11; all of them are resolved.
- **Path guard:** near the short strike at 60 minutes, 12/79 against 13/69.

**Where the improvement comes from needs care (§4, §6):**
- **Removal does most of the work.** In the base cell, removing v3's 17 original entries on the changed days
  contributes +442.47. E017's 27 entries on those days contribute −127.01 in total.
- **The 10 added trades are −199.38.**
- **A decomposition arm does better than E017.** v3 without the changed days' originals (−32.68) is above E017
  (−159.68) in three of the four cells. That arm is a decomposition, not a tested candidate.
- **The gains are concentrated** on days where v3 entered late in the day. Earlier entries also start farther from
  the short strike (M001), which cannot be separated from the momentum effect.

**Scope:** this rule passes on this development sample under the simulated pricing. That is a reason to validate,
not evidence that persistent momentum improves v3.

## 3. Checks (16, all PASS)

The checks ran in this order:
1. **Runs:**
   - the period, `dataDates`, and the trade and trace dates, all within development;
   - one clean commit, with the same data and pricing hashes;
   - configs differ only as allowed.
2. **Traces:**
   - the baseline has no duplicate step;
   - both (1, 1) traces are aligned with it on all 6650 steps.
3. **v3 step parity with D015** on all 6650 steps: decision, reason, side, candidate, candidates, scores, rule
   results, and **every fact except the four momentum fields**.
4. **Fact parity:** the four momentum facts in both (1, 1) traces equal the exact-label candle preview, in presence
   and value. 6410 steps have the facts.
5. **Preview checks:**
   - the identities file equals the regenerated preview;
   - the state groups' scoring counts sum to the activations (263);
   - the expectation holds: 79 trades; 27 changed days (16 earlier, of them 9 on the same side and 7 on the other
     side; 10 added; 05-18 later on the other side); remove-only 4; activations 133/130, 5/9 at 10:00, 239 with the
     VWAP side; 91 of 95 at 10:00; the entry-time shifts.
6. **Entry identities:**
   - at most one trade per date;
   - both (1, 1) runs equal the preview, and each cell equals its own base;
   - the E017 rule results agree with the facts, and the old rules are absent.
7. **Reconciliations, which read P&L, after the checks above:**
   - the control reproduces the D015 baseline's development trades;
   - on the 68 unchanged days, entry fill, exit time, exit reason and net P&L are equal in all four cells.

Scoring started only after all 16 had passed.

## 4. Results

### Decomposition (net P&L)

| Cell (entry, mark) | v3 | v3 − changed | E017 | E017 − v3 | Removal (v3's 17 originals) | Addition (E017's 27 entries) | Added trades (10) |
|---|---|---|---|---|---|---|---|
| **(1, 1)** | −475.14 | −32.68 | −159.68 | **+315.46** | **+442.47** | **−127.01** | −199.38 |
| (0.6, 0.6) | −600.12 | −193.63 | −355.16 | +244.96 | +406.49 | −161.53 | −151.16 |
| (0.6, 1.0) | −2785.36 | −1997.17 | −2614.89 | +170.47 | +788.19 | −617.72 | −352.32 |
| (1.0, 0.6) | 820.46 | 768.11 | 1556.12 | +735.66 | −52.35 | +788.01 | +189.70 |

- **In three of the four cells, removal is positive and addition is negative.** In those cells, E017's gain over v3
  comes from no longer taking v3's original entries on the changed days, and the entries E017 takes instead lose
  part of that gain back.
- **Only in the (1.0, 0.6) cell** (entry credit at the model, holding valuation at 0.6) is the addition positive,
  including the added trades.
- **The added trades' share** of the base-cell difference is −0.632: they reduce the gain.

### Base cell by class

| Class | Days | Removal | Addition | Sum |
|---|---|---|---|---|
| earlier, same side | 9 | +311.66 | +135.87 | **+447.53** |
| earlier, other side | 7 | +40.21 | −90.48 | −50.26 |
| later, other side (05-18) | 1 | +90.59 | +26.98 | +117.57 |
| added | 10 | 0 | −199.38 | −199.38 |

**The same-side earlier entries carry the gain.**
- Same-side earlier days with a large gain: 06-17 (v3 14:05 → 10:45, +233.85), 06-30 (+97.29), 05-07 (+92.47) and
  05-27 (+18.42).
- On six earlier days v3 entered at or after 12:00 (05-06, 05-07, 05-27, 06-17, 07-29, 08-04). Moving those entries
  into the morning accounts for +469.41.

**The side-switch earlier days are mixed:** 06-09 +203.20 and 05-06 +121.42, against 08-07 −169.63, 05-21 −114.15 and
08-13 −94.35. Their entry time, side and strikes all changed at once, so no part is attributed to the switch.

**The added trades:** 5 take-profits and 5 stops. Nine of the ten are PUT.

### Base-cell metrics

| Arm | Trades | Net P&L | Win rate | Avg win | Avg loss | Expectancy | Profit factor | Max drawdown | Max losing streak | Stops / take-profits |
|---|---|---|---|---|---|---|---|---|---|---|
| v3 | 69 | −475.14 | 0.623 | 42.23 | −88.11 | −6.89 | 0.793 | 1058.46 | 4 | 26 / 43 |
| v3 − changed | 52 | −32.68 | 0.654 | 42.77 | −82.60 | −0.63 | 0.978 | 330.37 | 2 | 18 / 34 |
| E017 | 79 | −159.68 | 0.646 | 42.47 | −83.06 | −2.02 | 0.931 | 540.07 | 3 | 28 / 51 |

### Criteria (development, fixed before the run)

| # | Criterion | Result |
|---|---|---|
| 1 | Net P&L, base cell | yes (−159.68 vs −475.14) |
| 2 | Not below v3 in at least 3 of 4 cells | yes (4 of 4) |
| 3 | Profit factor, base cell | yes (0.931 vs 0.793) |
| 4 | Maximum drawdown, base cell | yes (540.07 vs 1058.46) |
| 5 | Expectancy per resolved trade | yes (−2.02 vs −6.89) |
| 6 | Trades within 56–82 | yes (79) |
| 7 | Changed days better than worse, none unresolved | yes (16 better, 11 worse) |
| 8 | Near-strike rate at 60 min not higher | yes (12/79 vs 13/69) |

**Verdict: PENDING_VALIDATION.**

### Activations

- 263 window steps: 133 CALL and 130 PUT; at the 10:00 step 5 and 9; 239 agree with the VWAP side.
- **By momentum group:**
  - previous window with the trend but below 0.16: 124 (up 57, down 67);
  - stall: 102 (58, 44);
  - not decelerating: 19 (7, 12);
  - deceleration: 18 (8, 10).
- **About half the activations follow a weak first window** and a stronger second one, rather than two strong
  windows.

## 6. Data Quality & Reliability

- **Data and reproducibility: HIGH.** v3 step parity included every non-momentum fact, and the fact parity covered
  all four fields. Both, together with the entry identities, passed before any P&L was read.
- **Statistical confidence: LOW to MODERATE.**
  - 27 changed days, 16 better and 11 worse.
  - Two days (06-17, 06-09) carry +437 of the +315 net gain, offset by losses elsewhere.
- **Timing confound (M001).** The delta-0.10 strike's distance in EM60 falls through the day (M001: 1.62 in the
  10:xx bucket to 0.77 in the 14:xx bucket).
  - E017's gains come largely from moving late v3 entries into the morning, where the strike starts farther away.
  - The statistics computed cannot separate a momentum effect from this time-of-day / strike-distance effect.
- **Removal against addition.** As in E016, the positive part is mainly removing v3's original entries on the
  changed days; E017's own entries are net negative in three cells. A rule that removes those entries without
  replacing them was not tested and is not proposed from these results.
- **Simulated P&L,** with no option-quote API. The direction of the result is the same in all four cells, but the
  levels differ widely; v3 itself ranges from −2785.36 to +820.46.
- **Seen data.** The development period was used before. The rule form and the 0.23 threshold were fixed before any
  outcome; the variant counts used entry identities only.

## 9. Diagnosis

E017 passes the fixed criteria on the development sample. The evidence for the mechanism is weaker than the verdict
suggests:
- most of the gain is avoiding v3's late original entries on the changed days;
- E017's own entries on those days are net negative in three of four cells;
- the earlier entries are confounded with the strike's starting distance.

**What can be said:** on this sample, under simulated pricing, replacing the static exhaustion rules with this
continuation rule gave better P&L, profit factor, expectancy and drawdown than v3, with no rise in near-strike
exposure.

**What cannot be said:** that persistent momentum itself predicts safer entries.

## 11. Recommended Next Step

1. **v3 stays the official baseline** until a validation decision. E017 is a PENDING_VALIDATION candidate, not
   adopted.
2. **Validation needs data E017 has not seen:**
   - the sealed reference period (09-01..11-24);
   - the validation reserve after 2026-11-24.

   Opening either is the user's decision. The validation design should be fixed before any data is opened, and should
   include a check of the timing confound, for example matching entry times or using a strike-distance-neutral
   measure.
3. **No tuning on this data:** no other threshold, window length, point value or state subset, and no "removal
   only" variant chosen from these results.
4. **Records:** the original output `result-5413f53.md` and the 8 run files are kept unedited.

## 13. Final Recommendation

**PENDING_VALIDATION** for E017 (criteria 1–8 pass on development). **v3 stays the official baseline** until
validation.

### Human Decision

**APPROVED** (user, 2026-12-03):
1. **A019 is approved.** E017 (v17) stays PENDING_VALIDATION, and v3 stays the official baseline.
2. **The reference period (2026-09-01..11-24) may be opened for E017 validation:**
   - all rules, parameters, strike selection, exits and simulated pricing are frozen first;
   - the run uses the same four pricing cells and eight criteria, with any sample-size adjustments defined before
     the run.
3. **Report:**
   - **Periods:** development, reference and combined, each reported separately.
   - **Metrics, v3 against v17:** net P&L, profit factor, win rate, average win/loss ratio, expectancy, maximum
     drawdown and trade frequency.
   - **Mechanism:** whether the improvement comes from trend continuation or mainly from earlier entry timing,
     with earlier entries, side switches and added trades kept separate.
4. **The data after 2026-11-24 stays sealed** for final validation.
5. **No optimization of v17 and no v18 design** at this stage. The validation design is reviewed before any
   run.
