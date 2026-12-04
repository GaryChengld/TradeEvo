# A024 — E019 volatility-expansion gate against v3 (M009, D3 screen)

The full tables are in [experiments/E019/result-6974ee9.md](../experiments/E019/result-6974ee9.md) and its `.json`.
They were produced by `scripts/m009-expansion-gate.py` in full mode, are unedited, and were scored once.
- The design is [research/M009-market-behaviour-thesis.md](../research/M009-market-behaviour-thesis.md) (revision 1,
  D1–D5).
- The plan is
  [docs/superpowers/plans/2026-12-03-m009-e019-expansion-gate.md](../../../docs/superpowers/plans/2026-12-03-m009-e019-expansion-gate.md).
- The user approved the outcome-free count [experiments/E019/count-430d5bb-worktree.md](../experiments/E019/count-430d5bb-worktree.md)
  before any run.

**Human decision: APPROVED — E019 REJECTED (NO-GO), v3 retained** (user, 2026-12-03, D4).
- E019 is not frozen and does not enter forward validation.
- Option 1 of §11: no new candidates are developed on the opened 146 days, and forward data collection continues.
- The off-grid real-time refusal (I2) closes with E019 and is not implemented.
- M009 is closed.

**Revision 1 (2026-12-03), after the user's review.** Three tightenings:
- the screen result is stated as net P&L by period, and win rates are descriptive only;
- the direction claim is limited to the observed sides (6 of 7 bear call spreads);
- the combined net difference is −22.52, computed from the raw values and then rounded. The drawdown change is
  likewise −172.40.

The results and the decision are unchanged.

## 1. Metadata

- Analysis ID: A024
- Strategy ID: `odte-spx-credit-spread`
- **Strategy versions:**
  - E019 = version 19, class `ExpansionGateOdteStrategy`, strategy hash `b3ef0aef87ab…` (cell 1-1);
  - arms A1 (`rangeEm` ≥ 1.6 only, `ee7cef9e2999…`) and A2 (`vixChange` > 0 only, `4da414a151db…`) are
    diagnostics, not candidates;
  - baseline v3, strategy hash `2401322c41b2…`, equal to D015's.
- **Runs:** 16, each made once over 2026-04-01..11-24 from the clean commit `6974ee9`. That is 4 labels (v3, E019,
  A1, A2) × 4 pricing cells (1-1, 0.6-0.6, 0.6-1.0, 1.0-0.6).
  - The run files and their SHA-256 are listed in the result JSON (`inputs`). The CLI logs of the 16 runs were not
    read.
  - Every run: exit code 0, `engineCommit` `6974ee9`, `engineDirty` false, `dataHash` `cd4d8831…` (D015's) and
    `pricingHash` `c702a020…fed8` (D015's). These were checked from manifest metadata before any P&L was read.
  - **One earlier launch failed before it produced a run.** The driver started the jar with the `java` on PATH,
    which is Java 17. The JVM refused the class files (`UnsupportedClassVersionError`) before the application
    started. No result file was written; only that exception line was read. The driver was changed to call JDK 25,
    and the 16 runs were then made once each.
- **Engine version / commit:** 0.1.0-SNAPSHOT, `6974ee9`, built from a full clone: `./mvnw verify`, 457 tests, 0
  failures.
- **Approval binding:**
  - count JSON SHA-256 `ef910cbc9d86b3f141e4a8ed3148dd5dd917ce7779bb2a1e0d38710dc6c1d23f`, approved by the user;
  - `--check-commit` PASS from the clean clone before any run, given the committed blob (`git show
    6974ee9:<count>`), whose bytes equal the approved SHA-256;
  - scoring stage 1 re-checked the count, the 16 runs, 158 fingerprinted repo files at `6974ee9` and in the scoring
    working tree, D015, and the 111 candle files.
- **Result SHA-256:** `.md` `8d4aceca…710e`, `.json` `766ac35e…ca9a`.
- Parent / Baseline: D015 run `20261202-184054-98cce0f1` (v3 diagnostic baseline).
- Dataset: `rawdata`, 2026-04-01..11-24 (opened data, exploration only). The data after 2026-11-24 stays sealed.
- Analysis Date: 2026-12-03
- Analyst / LLM Model: Claude Opus 5.5 (`claude-opus-5-5`)
- Previous Analysis IDs: A001–A023

## 2. Executive Summary

1. **All checks passed, so the numbers below are what the approved code produced on the approved inputs.** Five
   stages ran:
   - stage 1, binding: the count, the 16 runs, the fingerprints and the scoring working tree;
   - stage 2, v3 parity with D015 on all 10,220 steps;
   - stage 3, `rangeEm` and the gate rule equal to Python on every step of three traces;
   - stage 4, identities: each label keeps exactly v3's other trades;
   - stage 5, day-by-day reconciliation in all four cells, with 0 unresolved trades.
2. **The D3 screen FAILS.** The rule needs the removed v3 trades to net ≤ 0 in each period, in the base cell.
   - Development: 4 removed, net −134.05, so this period passes.
   - Reference: 3 removed, net **+156.58**, so this period fails. All three were winners.
   - Both periods have removals, so this is screen evidence, not an absence of it.
   - C6 (104 vs 111 trades, 93.7 %) and C8 (near-strike at 60 min 13/104 vs 16/111) pass in the combined period.
     They do not rescue the screen.
3. **Overall effect, combined base cell:** the mean d (E019 − v3) per valid day is −0.15. By period it is +1.41 in
   development and −3.07 in the reference.
   - Net 263.65 vs 286.18, a difference of −22.52. The difference is computed from the raw values in the result
     JSON and then rounded.
   - The 7 removed trades netted +22.52.
   - The combined A020 verdict (descriptive) is FAIL: 3 of 8 criteria pass (C4, C6, C8).
4. **Win rates, descriptive only.** The trades removed by E019, A1 and A2 won 5/7, 9/13 and 40/56. v3's overall win
   rate is 69.4 %.
   - So this sample shows no clear separation by win rate.
   - The screen itself judges net P&L, which combines how often the removed trades won and by how much.
5. **Recommendation: do not freeze E019 (D4). Record it as REJECTED (NO-GO) on the pre-set screen. v3 stays
   official.** The real-time refusal work for I2 is then not needed.

## 3. Data Quality & Reliability

- **Days:** 146 valid, as in D015: 95 in development (04-01..08-31) and 51 in the reference (09-01..11-24). The data
  hash equals D015's.
- **Unresolved trades:** 0 in every run and cell.
- **Gate facts:** 0 of v3's 111 entries had either fact missing (count, D2). Stage 3 matched `rangeEm` to Python
  within 1e-9 and the gate rule exactly on every step.
- **Reliability:**
  - Data reliability: HIGH. These are the same files and hashes as D015, and every candle file read was rechecked
    at scoring.
  - Pricing reliability: MEDIUM. Prices are model estimates, not fills; the four cells bracket them.
  - Statistical confidence: VERY LOW for the effect size. The decision rests on 7 trades, 3 of them in the
    reference. The screen is a pre-set sign test on those trades, not an estimate of a true effect.

## 4. Performance Analysis

**Base cell 1-1:**

| Metric | E019 | v3 | Change |
|---|---|---|---|
| Trades (combined) | 104 | 111 | −7 (93.7 %) |
| Net P&L, development | −341.09 | −475.14 | +134.05 |
| Net P&L, reference | 604.74 | 761.32 | −156.58 |
| Net P&L, combined | 263.65 | 286.18 | −22.52 |
| Profit factor (combined) | 1.095 | 1.096 | −0.001 |
| Expectancy (combined) | 2.54 | 2.58 | −0.04 |
| Max drawdown (combined) | 886.07 | 1058.46 | −172.40 |
| Near-strike at 60 min (combined) | 13/104 | 16/111 | lower |

Each change is computed from the raw values in the result JSON and then rounded, so it can differ by a cent from the
difference of the rounded columns.

The lower drawdown comes from removing two June losers, 06-05 (−69.60) and 06-09 (−150.27). Both fall inside v3's
deepest development drawdown.

**Net of the removed v3 trades, by pricing cell (combined):**

| Cell | Removed net | Removal helps E019? |
|---|---|---|
| 1-1 | +22.52 | no |
| 0.6-0.6 | −13.09 | yes |
| 0.6-1.0 | −261.73 | yes |
| 1.0-0.6 | +94.54 | no |

In the reference, the removed trades are positive in three cells (1-1, 0.6-0.6, 1.0-0.6). They are negative only in
0.6-1.0 (−19.35), the scenario in which almost every v3 trade loses.

## 5. Entry Quality — the removed trades

| Date | Entry | Side | rangeEm | vixChange | Net 1-1 |
|---|---|---|---|---|---|
| 06-03 | 10:00 | CALL | 1.83 | +0.12 | +47.46 |
| 06-05 | 10:00 | CALL | 2.14 | +0.37 | −69.60 |
| 06-09 | 11:15 | PUT | 2.80 | +0.86 | −150.27 |
| 08-04 | 14:10 | CALL | 1.98 | +0.96 | +38.34 |
| 09-08 | 10:00 | CALL | 1.64 | +0.29 | +50.35 |
| 11-05 | 10:00 | CALL | 5.72 | +2.52 | +51.33 |
| 11-23 | 11:05 | CALL | 2.38 | +0.01 | +54.90 |

- **Five winners, two losers.** The two losers carry the whole development gain.
- **Six of the seven are bear call spreads.** The largest expansion, 11-05 (`rangeEm` 5.72, VIX +2.52), was a
  winning call spread.
- **Changed days:** 7 combined, 2 better and 5 worse, so C7 fails. Development: 2 better, 2 worse. Reference: 0
  better, 3 worse.

## 6. Rule Effectiveness — arms, base cell (descriptive)

| Label | Removed | Removed won | Removed net, development | Removed net, reference | Removed net, combined |
|---|---|---|---|---|---|
| E019 (both facts) | 7 | 5 (71.4 %) | −134.05 | +156.58 | +22.52 |
| A1 (`rangeEm` ≥ 1.6) | 13 | 9 (69.2 %) | −177.88 | +199.30 | +21.41 |
| A2 (`vixChange` > 0) | 56 | 40 (71.4 %) | −221.20 | +457.12 | +235.93 |

- **Each arm shows the same period pattern as E019.** Its removed trades net negative in development and positive in
  the reference.
- **Win rates (descriptive).** The removed trades win at rates close to v3's 69.4 %, so this sample shows no clear
  separation by win rate.
- **Adding `vixChange` > 0 to `rangeEm` ≥ 1.6 changed little.** It kept 7 of A1's 13 removals and dropped six. Those
  six net −1.11 combined: two losers (06-10, 07-02) and four winners.
- **A2 removes half of v3's trades,** so it is far outside C6. It is shown only to separate the two facts.

## 9. Diagnosis

1. **This comparison does not support the M009 risk hypothesis.**
   - The hypothesis: when v3 has decided to enter, a wide intraday range together with VIX above its open marks
     trades worth skipping.
   - On the opened data, the removed trades netted −134.05 in development and +156.58 in the reference. The
     reference result is above the pre-set bound of ≤ 0.
   - The development result rests on two losers. The reference removals were three winners and no loser.
2. **Sides, an open question only.**
   - Six of the seven removed trades were bear call spreads.
   - `rangeEm` measures the size of the intraday range, and `vixChange` the change of VIX from its open. Neither
     says which way SPX moved.
   - Whether adverse-move risk differs by side is an untested hypothesis. Under the standing rule it must not become
     a new candidate on the opened 146 days.
3. **The period effect remains large.** v3 goes from −475.14 (development) to +761.32 (reference). Here E019 lost
   less in development and earned less in the reference. Both periods are opened data.
4. **Dependence diagnostics (A022) were not computed.** d is non-zero on only 7 of 146 days, so lag-1
   autocorrelation and the five-day variance ratio would not be informative. They are descriptive under A022 and do
   not affect the screen.

## 10. Known limits

- **Seven trades.** The screen is a pre-set sign rule on a handful of trades. It can reject a candidate cheaply, but
  it cannot measure a small true effect (A021).
- **Model prices.** The four cells disagree on the sign of the removed trades. The base cell, which the screen uses,
  is between them.
- **The real-time limit (I2) is not relevant to this result.** Every backtest entry step is on the 5-minute grid.
- **Deferred minors from the implementation review** (ledger, Minors 2–10) did not affect this run:
  - every gate step matched Python (stage 3);
  - there were no zero-removal periods;
  - there were no seal errors;
  - `--commit` was given as the 7-character id the manifests carry.

## 11. Next Experiment (options, the user decides)

- **Recommended: D4 = do not freeze; E019 REJECTED (NO-GO).** Keep v3 official.
  - Do not retest `rangeEm` / `vixChange` gates, or their thresholds, on 2026-04-01..11-24.
  - Do not implement the off-grid refusal (I2), since it was conditional on a freeze review.
- **Options for the next step:**
  1. **Pause candidates on the opened data.** Continue v3 forward collection under the A021/A022 protocol. Five
     candidates (E015–E019) have now used the 146 days.
  2. **Keep the gate as infrastructure.** `OpenFilter` and `ExpansionGateOdteStrategy` leave v3 unchanged: stage 2
     parity passed on all 10,220 steps. A later remove-only rule could reuse them, with a new pre-registered
     hypothesis.
  3. **If the side question in §9.2 is pursued, design it outcome-free.** It would need a P&L-free diagnostic before
     any candidate: the position of later underlying movement relative to the short strike, by side, on expansion
     days.

Recommendation for the human decision: **REJECTED (NO-GO)**, with option 1.

**Decision: APPROVED — E019 REJECTED (NO-GO), v3 retained** (user, 2026-12-03, D4).
- E019 is not frozen. The reference removals netted +156.58, above the pre-set bound of ≤ 0, which ends the
  candidate under the pre-set rule.
- Option 1 is chosen: no new candidates on the opened 146 days, and forward data collection continues.
- The off-grid real-time refusal (I2) closes with E019.
- M009 is closed.

**Forward data.** No candidate is approved for freezing, so the 250 valid paired days of A021/A022 have not started.
The existing seal arrangement continues.
