# A015 — M001: does version 3 beat simple benchmarks?

Price paths only; no P&L is used (D011). The full tables are in
[research/M001/result-e15fcdf.md](../research/M001/result-e15fcdf.md), produced by `scripts/m001-strategy-edge.py`
and unedited. The design is [research/M001-strategy-edge-validation.md](../research/M001-strategy-edge-validation.md)
(revision 2, approved after two reviews).

## 1. Metadata

- Analysis ID: A015
- Strategy ID: `odte-spx-credit-spread`
- Strategy Version: 3 (official baseline); no candidate version
- Run ID: `20261202-184054-98cce0f1`, the v3 diagnostic baseline (D015). It is an existing run; no backtest was run.
- Research task: M001
- Dataset: `rawdata`, **development dates only** (2026-04-01..08-31); every read was at or before 08-31. The
  reference period and the validation reserve were not used.
- Script commit: `e15fcdf` (clean tree; exit code 0; scored once)
- Analysis Date: 2026-12-02
- Analyst / LLM Model: Claude Opus 5.5 (`claude-opus-5-5`)
- Previous Analysis IDs: A001–A014 (v3's development trades were seen before, but never against these
  benchmarks)

## 2. Executive Summary

**M001 did not establish an incremental advantage of v3's scoring over the simple benchmarks.**
- **Direction:** on this sample, v3's side shows no edge over a random side.
- **No-trade:** the days v3 skipped show no sign of being riskier.
- **Timing:** classified EDGE by the pre-set rule. That comparison, however, mixes timing with the strike's distance,
  which falls through the day (§5.B), and the available statistics cannot separate the two.

| Decision | Test | Statistic | p | Classification | Reading |
|---|---|---|---|---|---|
| Direction (A1) | v3 side vs a random side, 69 entries | M 24 vs random median 23 | 0.691 | NO EDGE | This sample shows no edge |
| Direction (A2, descriptive) | v3 vs the VWAP side, 69 entries | M 24 vs 20; on the 7 discordant entries v3 is better 1, equal 3, worse 3 | — | — | Descriptive only (7 discordant entries) |
| Direction (A3, descriptive) | v3 vs the opposite side | M 24 vs 21; better 15, equal 38, worse 16 | — | — | Descriptive |
| Timing (B1) | v3 time vs a random locked time, 69 days | near events 10 vs random median 26 | 0.0005 | EDGE (pre-set rule) | Mixes timing with strike distance (§5.B) |
| Timing (B2, descriptive) | v3 vs the earliest locked step, 37 days where they differ | near 6 vs 4; mean d60 1.58 vs 1.78 | — | — | Descriptive; also differs in time and distance |
| No-trade (C1) | VWAP side at 10:30: skipped vs traded days | mean M 0.214 (14 days) vs 0.353 (68 days) | 0.872 | NO EDGE | This sample shows no edge |
| No-trade (C2, descriptive) | VWAP side at the first step | 0.429 vs 0.319 | — | — | Opposite sign; 14 days |

**D, whole benchmark strategies (descriptive), M per trade.** Trades are the trades placed, and n is the trades with
both M components observable.

| Strategy | Trades | M per trade (n) |
|---|---|---|
| v3 | 69 | 0.348 (69) |
| Random direction at v3's entries (expected) | 69 entries | 0.326 (both sides of 69) |
| VWAP side at v3's entries | 69 | 0.290 (69) |
| VWAP side at the first data-eligible step, every day | 84 | 0.337 (83) |
| VWAP side at 10:30, every day | 83 | 0.329 (82) |

D supports only this: **v3 has the highest M per trade among the listed benchmarks**. Entry times differ between
rows, so this is not a test.

## 5. Findings

### A. Direction

- v3's side agrees with the VWAP side on 62 of 69 entries (entry-time fact).
- Against a random side, v3's 24 events sit at the null's centre (median 23; p 0.69). This sample shows no direction
  edge.
- A2 only describes how v3 and the VWAP side differ. There are 7 discordant entries, and on them v3 was better
  once, equal 3 times and worse 3 times. It does not attribute anything to VWAP or to the other rules.

### B. Timing

- **The pre-set classification is EDGE:** 10 near events for v3, against a random-time median of 26 (p 0.0005).
- **What the comparison mixes.** The candidate strike is chosen by delta 0.10, so its initial distance on the fixed
  EM60 scale falls through the day. These are entry-time values, computed after the run from strikes and SPX only:

  | Hour | 10 | 11 | 12 | 13 | 14 |
  |---|---|---|---|---|---|
  | Median initial distance (EM60) | 1.62 | 1.41 | 1.21 | 0.98 | 0.77 |

  - The median of the 13:xx bucket is already within the near threshold (1.0).
  - v3's entries are mostly at 10:xx (median 1.68 EM60), while the random locked times spread over the day (median
    1.22).
- **What the statistics cannot do.** B1 therefore combines the effect of the entry time with the effect of the
  strike's starting distance, and the statistics computed cannot estimate how much each contributes.
- **B2** (v3 against the earliest locked step on 37 days) also differs in time and distance. It stays descriptive.

### C. No-trade

- Under the same 10:30 benchmark, the 14 skipped days averaged 0.214 events against 0.353 on the 68 traded days
  (p 0.87). This sample shows no edge.
- The descriptive first-step version has the opposite sign, on 14 days.

## 6. Data Quality & Reliability

- **Checks:** all pass.
  - The 69 entries are reconciled one to one (date, time, side, strikes).
  - The entry-time counts equal the design's (84 days, 5,092 steps; VWAP 62/7).
  - Port parity of the horizon and measures on the development trades.
  - The observable sets agree.
  - 84 dates read, none after 2026-08-31.
- **Reliability:**
  - data and reproducibility: HIGH;
  - statistical confidence: LOW. It rests on 69 entries, about 20–24 events per rule and 14 skipped days.
  - NO EDGE means that this sample shows no edge; it does not show that none exists.
- **Design limitation found after the run:** B's fixed-scale measure changes with the time of day through the
  strike's distance. It is recorded as a lesson. The criterion and the classification were not changed.
- **Model dependence:** the candidate strikes come from the model's delta. Outcomes are price paths, independent of
  the model's price level.

## 9. Diagnosis

- The changes tested earlier did not advance:
  - E003, E005, E007 and E009 were rejected;
  - D005 stage A was INCONCLUSIVE;
  - D014's specific strike shift was NOT SUPPORTED.
- M001 did not establish an incremental advantage of v3's current scoring over simple benchmarks:
  - direction: no edge over a random side on this sample;
  - no-trade: no sign that skipped days are riskier;
  - timing: an EDGE classification that mixes timing with strike distance and cannot be separated with these
    statistics.

**Hypotheses not supported on this sample** (for future sessions; not to be retested on the same data without new
evidence):
- "v3's scoring picks a safer side than a random side": not supported (A1, p 0.69).
- "v3's day filter skips riskier days": not supported (C1, p 0.87).
- "v3's timing is better than random times of day": not established. The pre-set test is EDGE but mixes timing
  with strike distance.

## 11. Recommended Next Step

1. **v3 stays the official baseline.** Nothing is changed by M001.
2. **M002 next** (user, 2026-12-02). It treats "predicting direction" and "predicting adverse moves" as two separate
   questions. Each indicator's incremental information over simple benchmarks is measured at fixed times and fixed
   horizons.
3. **A simplified-structure candidate** (for example the VWAP side at a fixed early time, without the scoring
   layer) is decided only after M002 has results.
4. **A fair timing test**, if timing is revisited, compares entries at the same time of day, or uses a scale tied to
   the strike rule.
5. **No rescue:** the B classification is not re-labelled, and A and C are not re-run with other benchmarks on this
   data. The reference period and the data after 2026-11-24 stay sealed.

## 13. Final Recommendation

**KEEP_CURRENT** (v3 unchanged); next M002.

### Human Decision

**APPROVED: KEEP_CURRENT** (user, 2026-12-02):
1. **A015 is approved, and v3 stays the official baseline.**
2. **Next: the M002 design.**
   - "Predicting direction" and "predicting adverse moves" are two separate questions.
   - Each indicator's incremental information over simple benchmarks is measured at fixed times and horizons.
   - The reference period and the data after 2026-11-24 stay sealed.
3. **The simplified-strategy candidate** is decided after M002 has results.
4. **Wording:**
   - B1 keeps its pre-set EDGE, and its mixture of timing and strike distance is recorded;
   - A1 and C1 read "this sample shows no edge";
   - A2 and D are descriptive;
   - no structural attribution is made.
5. **Records:** the original scoring output at `e15fcdf` is kept; nothing is re-run.
