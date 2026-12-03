# A017 — M003 / E015: the cross-market non-confirmation veto against v3

The full tables are in [experiments/E015/result-94f13a8.md](../experiments/E015/result-94f13a8.md), produced by
`scripts/e015-cross-divergence.py` and unedited. The design is
[research/M003-dynamic-behaviour.md](../research/M003-dynamic-behaviour.md) (revision 1, approved for an
implementation plan; two acceptance rounds on the implementation).

## 1. Metadata

- Analysis ID: A017
- Strategy ID: `odte-spx-credit-spread`
- Strategy Version: 3 (official baseline); candidate E015 / version 15 (v3 plus two −10 side-veto rules)
- Runs: 8 development runs from the clean commit `94f13a8` (build and tree clean before and after), period exactly
  2026-04-01..2026-08-31:

  | Cell (entry, mark) | v3 | E015 |
  |---|---|---|
  | (1, 1), traced | `20261203-030819-d036cd28` | `20261203-030953-50237f07` |
  | (0.6, 0.6) | `20261203-030848-78f935db` | `20261203-031011-55cad4f8` |
  | (0.6, 1.0) | `20261203-030914-f1f8891d` | `20261203-031027-b7c2cbd9` |
  | (1.0, 0.6) | `20261203-030935-b3670d04` | `20261203-031038-ac324e57` |

- Reconciliation baseline: D015 `20261202-184054-98cce0f1`, development records only
- Research task: M003
- Dataset: `rawdata`, **development dates only**. The reference period and the validation reserve were not used.
- Script commit: `94f13a8`; scored once, exit code 0
- Analysis Date: 2026-12-03
- Analyst / LLM Model: Claude Opus 5.5 (`claude-opus-5-5`)
- Previous Analysis IDs: A001–A016

## 2. Executive Summary

**E015 is REJECTED by the criteria fixed before the run. Of the seven criteria, only trade frequency passed.**

- **Base cell (1, 1):**
  - net P&L −709.78 against v3's −475.14, 234.64 lower;
  - profit factor 0.709 against 0.793;
  - maximum drawdown 1120.01 against 1058.46.
- **Changed days:** 7, all delayed entries. E015 was better on 3 of them and worse on 4.
- **Path guard:** near the short strike at 60 minutes, 14/69 against 13/69, with nothing missing.
- **Pricing:** E015's net P&L is not below v3's in only 1 of the 4 cells.
- **Scope of the conclusion:** this veto rule is not supported **on this development sample and under the
  simulated pricing**. Nothing more general is claimed.

## 3. Checks (12, all PASS; scoring only after all of them)

The script checked these in this order. Groups 1–3 read entry identities only. Group 4 consists of two
reconciliations that read P&L themselves, and they run only after the identity checks have passed. Scoring
starts only after all 12 checks have passed.
1. **Runs:**
   - period, `dataDates`, trade and trace dates all within the development period;
   - one clean commit, with the same data and pricing hashes;
   - configs differ only as allowed;
   - at most one trade per date.
2. **Preview:**
   - the preview regenerated from the D015 baseline equals the identities file;
   - it matches the spec's expectation: 69 trades; 7 changed days, delayed by 5, 5, 5, 10, 10, 10 and 20 minutes,
     5 on the same side and 2 on the other side; no added or earlier entry; no tie break.
3. **Entry identities:**
   - both (1, 1) runs equal the preview, trade by trade;
   - every other cell equals its own (1, 1) run;
   - each traced veto step has the rule TRUE and the side below the threshold;
   - the vetoed v3 entries are exactly the changed days.
4. **Reconciliations (these read P&L), before scoring:**
   - the control reproduces the D015 baseline's development trades, P&L included;
   - on the 88 unchanged days, v3 and E015 are equal in entry fill, exit time, exit reason and net P&L, in all
     four cells.

## 4. Results

### Three-way decomposition (net P&L)

| Cell (entry, mark) | v3 | v3 − vetoed (no replacement) | E015 | E015 − v3 | Avoiding the original entries | Replacement entries |
|---|---|---|---|---|---|---|
| **(1, 1)** | −475.14 | −560.26 | −709.78 | **−234.64** | **−85.12** | **−149.52** |
| (0.6, 0.6) | −600.12 | −596.71 | −702.10 | −101.98 | +3.41 | −105.39 |
| (0.6, 1.0) | −2785.36 | −2515.46 | −2730.13 | +55.23 | +269.90 | −214.67 |
| (1.0, 0.6) | 820.46 | 640.81 | 577.90 | −242.56 | −179.65 | −62.91 |

- **Base cell:** E015 is 234.64 below v3. Removing the 7 original entries contributes −85.12; six of the seven were
  take-profits under v3. Adding the replacement trades contributes another −149.52.
- **The replacement entries are worse than "veto only, no replacement" in all four cells.**
- **The one cell where E015 beats v3, (0.6, 1.0),** owes that to removing the original entries (+269.90). That gain
  offsets the replacement loss (−214.67); the replacements did not help there either.

### Base-cell metrics

| Arm | Trades | Net P&L | Win rate | Avg win | Avg loss | Expectancy | Profit factor | Max drawdown | Max losing streak | Stops / take-profits |
|---|---|---|---|---|---|---|---|---|---|---|
| v3 | 69 | −475.14 | 0.623 | 42.23 | −88.11 | −6.89 | 0.793 | 1058.46 | 4 | 26 / 43 |
| v3 − vetoed | 62 | −560.26 | 0.597 | 42.14 | −84.78 | −9.04 | 0.736 | 948.92 | 4 | 25 / 37 |
| E015 | 69 | −709.78 | 0.594 | 42.08 | −86.96 | −10.29 | 0.709 | 1120.01 | 4 | 28 / 41 |

### Changed days (base cell)

| Date | Class | v3 exit / P&L | E015 exit / P&L | E015 − v3 |
|---|---|---|---|---|
| 2026-04-20 | later, same side (+10 min) | TP / 47.91 | TP / 40.89 | −7.02 |
| 2026-05-21 | later, same side (+10 min) | TP / 39.34 | TP / 45.09 | +5.75 |
| 2026-06-01 | later, same side (+20 min) | SL / −171.30 | SL / −164.38 | +6.92 |
| 2026-07-15 | later, other side (+10 min; CALL → PUT) | TP / 48.33 | SL / −74.22 | −122.55 |
| 2026-07-16 | later, same side (+5 min; strikes 5 higher) | TP / 36.48 | TP / 39.14 | +2.66 |
| 2026-07-24 | later, same side (+5 min) | TP / 44.83 | TP / 40.80 | −4.03 |
| 2026-08-05 | later, other side (+5 min; CALL → PUT) | TP / 39.54 | SL / −76.83 | −116.37 |

- **The two other-side days** are together about 238.92 below v3. The five same-side delays are together about
  4.28 above.
- **No attribution to the side switch alone.** On those two days the entry time, the side and the strikes all
  changed at once, so the gap cannot be attributed to the side switch alone.

### Criteria (development, fixed before the run)

| # | Criterion | Result |
|---|---|---|
| 1 | Net P&L, base cell: E015 > v3 | no (−709.78 vs −475.14) |
| 2 | Not below v3 in at least 3 of 4 cells | no (1 of 4) |
| 3 | Profit factor, base cell: E015 ≥ v3 | no (0.709 vs 0.793) |
| 4 | Maximum drawdown, base cell: E015 ≤ v3 | no (1120.01 vs 1058.46) |
| 5 | Trades ≥ 80 % of v3 | yes (69 vs 69) |
| 6 | Changed days better than worse, none unresolved | no (3 better, 4 worse) |
| 7 | Near-strike rate at 60 min not higher, no missing on changed days | no (14/69 vs 13/69, none missing) |

**Verdict: REJECTED.** Criterion 1 fails, and criterion 6 has more worse days than better.

### At 10:00

- Entries at 10:00: v3 31, E015 28.
- The veto fired at 38 of the 95 10:00 logical steps (either side). It changed 3 of v3's 10:00 entries.

## 6. Data Quality & Reliability

- **Data and reproducibility: HIGH.** The entry identity checks passed before any P&L was read. The two P&L
  reconciliations then passed, and the control reproduces the D015 baseline exactly. Scoring came after all 12
  checks.
- **Statistical confidence: LOW.**
  - The comparison rests on 7 changed days.
  - Two days (07-15, 08-05) carry almost all of the difference.
- **Simulated P&L.** The prices come from the model; no option-quote API is available.
  - The four cells give very different levels. v3 itself ranges from −2785.36 in the (0.6, 1.0) cell to +820.46 in
    the (1.0, 0.6) cell.
  - This agrees with A006: the gap between the entry credit and the holding valuation drives the simulated result.
- **v3's own development P&L is negative in the base cell (−475.14).** This is descriptive only and was not part of
  the E015 test.

## 9. Diagnosis

- The veto hit 7 v3 entries.
  - Under v3, six of them were take-profits; together they were worth +85.12.
  - On these days, VIX and ADD disagreeing with the side did not mark fragile entries.
- The delayed replacement entries did worse than not trading, in every pricing cell.

**Hypothesis not supported on this sample** (for future sessions; not to be retested on the same data without new
evidence):
- "When VIX and ADD both moved against v3's chosen side over the last 15 minutes, that entry is fragile, and a
  −10 side veto improves the backtest": not supported. The criteria give REJECTED, both components of the
  decomposition are negative in the base cell, and the replacement component is negative in all four cells.

## 11. Recommended Next Step

1. **v3 stays the official baseline.** E015 is not adopted.
2. **No rescue on this data:**
   - no other point value or other inequality;
   - no "veto without replacement" variant built after seeing these results;
   - no re-run on the reference period.

   The reference period and the data after 2026-11-24 stay sealed.
3. **M003's other dynamic conditions** (deceleration, a stall after a strong move, acceleration in the side's
   direction; see the design's table) remain untested. Whether to choose one is decided after A017's review.
4. **Records:** the original output `result-94f13a8.md` and the 8 run files are kept unedited.

## 13. Final Recommendation

**KEEP_CURRENT** (v3 unchanged; E015 REJECTED).

### Human Decision

**APPROVED: KEEP_CURRENT** (user, 2026-12-03):
1. **A017 is approved.** E015 is REJECTED by its fixed criteria, and v3 stays the official baseline.
2. **M003 is closed for this round.** Deceleration, the stall after a strong move and acceleration in the side's
   direction are kept as untested hypotheses.
3. **Sealed:** the reference period and the data after 2026-11-24 stay sealed.
4. **Records:** the user checked the original output; the seven criteria and the three-way decomposition agree
   with it. The original output is kept, and nothing is re-run.
5. **Wording corrected before registration:**
   - the P&L is first read by the two reconciliations after the identity checks, and scoring comes after all
     12 checks;
   - the SPX impulse idea was only shown to hit none of v3's 69 existing entries. That does not prove it would
     change no trade, because a veto can also break a tie at a step where v3 did not enter.
