# M021 — Final Research Report (rapid loss development and stop overshoot, v3 vs v25)

- Status: **EXECUTED, awaiting user review.** Not closed; no analysis id; no closing commit; no push. Design: revision 1, FROZEN
  (`../M021-rapid-loss-development-stop-overshoot.md`, SHA-256 `84bc2f86b3c5e7c249d9cca897a144f65a9bb90b4d8923fd628b8b2c36cb24d3`).
- Character: diagnostic, observational on opened data. No rule, threshold or adoption is derived. v25 stays UNVALIDATED.
  Option prices are simulator model prices, not fills. The four pricing cells are one market sample.

## 1. Execution and integrity
- Synthetic tests 28/28 OK. Provenance PASS (bindings, r3 storage manifest, 8 run records, 8 configurations, 148 raw files verified by
  SHA-256, 146 valid days 95/51). Coverage: every field present (0 missing), 105/111 trades per cell, complete step path for all base-cell trades;
  the three sensitivity cells have no trace (path questions UNANSWERABLE by design).
- Cross-checks against E022 `descriptive.json` (trades, total, stops, first5, first10, gross overshoot, worst5, worst10, all 4 cells x 2 versions)
  PASS at 1e-6; v3 decision-binding trades 57 (as frozen); loss decomposition residual 0.0 on every stop trade; COMMON_IDENTITY results equal in
  every cell. STOP events: 0. No engine run, no new backtest, no sealed or later file opened.
- Code is bound by file SHA-256 (no implementation commit is authorized) — disclosed limitation. `synthetic-tests.log` is a Windows console
  capture with CRLF line endings; every JSON record is LF, no BOM.

## 2. Base cell (a1.0-b1.0), combined 146 days
| | v3 | v25 |
|---|---|---|
| trades / net | 111 / +286.18 | 105 / +635.30 |
| stops (rate of trades) | 34 (30.6%) | 29 (27.6%) |
| rapid 5 / 10 min | 4 / 6 | 3 / 5 |
| gross overshoot (per stop) | 843.04 (24.80) | 708.11 (24.42) |
| observed stop loss = threshold + overshoot + slippage | 2983.20 = 1970.16 + 843.04 + 170.00 | 2574.34 = 1721.23 + 708.11 + 145.00 |
| worst 1 / 5 / 10 trades | -189.82 / -742.13 / -1217.69 | -189.82 / -742.58 / -1188.81 |
| top-3 share of overshoot | 39.4% | 47.0% |
Development / reference: v3 stops 26/8, v25 22/7; rapid-10 v3 5/1, v25 4/1.

## 3. Answers
- **Q1 market state of rapid stops.** (v3 6, v25 5, rapid-10, base cell.) Entry later in the day (mean 259 minutes to close vs 340 for other stops
  and 340 for winners), strong ADD signal (mean S 560, median 622), smaller expected move (65 vs 75 pts), SPX adverse ~19-21 pts by the exit,
  VIX roughly unchanged (-0.03), 4 of 6 (v3) and 3 of 5 (v25) are one-step stops (the first 5-minute mark already beyond the stop). Observational.
- **Q2 concentration.** S in (500,1000]: 4 of 6 v3 rapid stops and 4 of 5 v25 rapid stops, 9 of 23 trades stopped in v3 (13 of 33 in v25). Entry
  times 12:00 or later hold 10 of 111 trades but 5 of 34 stops and 3 of 6 rapid-10 stops in v3 (4 of 29 and 2 of 5 in v25); the 14:00 band has 2-3 trades. Counts are small.
- **Q3 short-strike distance.** UNANSWERABLE in substance: 109 of 111 (v3) and 103 of 105 (v25) trades are in the single band 0.5-1.0 of the
  expected move; no spread to relate to risk.
- **Q4 alleviated by v25 (base).** 9 stops disappear (5 where v25 does not trade, 2 opposite-side, 1 same-side, 1 entry-time change); 1 rapid-10;
  paired daily change in observed loss -408.86 (dev -342.21, ref -66.65), overshoot -134.93 (dev -133.34, ref -1.59), net +349.13.
- **Q5 remaining in both.** 25 stop days and 5 rapid-10 days are COMMON; 22 of the 25 are the identical trade with identical result. The
  (500,1000] ADD group stays the largest stop and overshoot cluster (v3 283.34, v25 410.21 USD overshoot).
- **Q6 new in v25.** 4 NEW stop days, all same-side replacement entries after a v3 take-profit: total net -476.26, overshoot +18.50, one of them
  stopped in 25 minutes at 10:05, one entered 14:05. Replacement trades also include 2 COMMON-increased cases (06-01, 06-30).
  Identity changes are not risk mitigation: 6 opposite-side replacements gave 2 ALLEVIATED, 2 COMMON, 2 no event.
- **Q7 overshoot composition.** Loss on a stop = threshold 66% + overshoot 28% + exit slippage 6% (v3); overshoot is 24.4-24.8 USD per stop. In the
  final 5-minute step before exit the mark rises on average by 55% of its total rise for non-rapid stops and by 92% for rapid stops.
- **Q8 concentration.** June 2026 holds 43% of v3 and 50% of v25 overshoot; top 3 stops hold 39%/47%. CALL v25 net -33.34 vs PUT +668.64
  (v3 +69.98 / +216.20); stops v25 CALL 17, PUT 12. ADD-binding trades: v3 57 (net -531.04, 22 stops), v25 39 (net -205.06, 13 stops).
- **Q9 pricing cells.** v25 has fewer stops in all four cells (-5, -5, -3, -5) and better net in all four (+349.13, +235.93, +128.22, +188.13),
  lower observed loss in all four, but overshoot is lower in three and **higher by +16.59 in a0.6-b1.0** (v3 1149.52, v25 1166.11), where rapid-10
  stays 52 vs 50 and net is deeply negative for both (-3611.86 / -3483.64). Rapid-10 delta -1, -1, -2, 0.
- **Q10 unanswerable.** Path measures for the three sensitivity cells; causal attribution of any group; distance effect (Q3); any inference
  inside a 5-minute bar; independent validation (none).

## 4. Future research (no stop rule designed)
(a) Quantify the one-step stop population with intra-bar data if it ever becomes available; (b) a pre-registered study of the late-entry group and
the strong-ADD group on forward data; (c) examine replacement-entry behaviour as its own question; (d) a pricing study of the a0.6-b1.0
overshoot reversal.

## 5. Retained limitations
BACKUP NOT AVAILABLE; v25 UNVALIDATED; cumulative overfitting; shared-data dependence; model prices; observational diagnosis; small groups; Paper
Trading DEFERRED.

## 6. Outputs (full SHA-256; sharedData `ODTE-SPX/backtest-results/M021/`; small copies in this directory)
See `storage-manifest.json` (itself `storage-manifest.json` SHA recorded in `storage-verification.json`).
