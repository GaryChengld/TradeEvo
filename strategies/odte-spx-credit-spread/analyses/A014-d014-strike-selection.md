# A014 — D014 stage A: wall-conditioned strike shift (W)

Price paths and model credit only; no P&L is used (D011). The full tables are in
[diagnostics/D014/result-b16cf01.md](../diagnostics/D014/result-b16cf01.md), produced by
`scripts/d014-strike-selection.py` and unedited. The design, the candidate rule, the null and the ordered criteria are
in [diagnostics/D014-strike-selection.md](../diagnostics/D014-strike-selection.md). Stage A was approved after a
strategy review and a re-review, before execution.

## 1. Metadata

- Analysis ID: A014
- Strategy ID: `odte-spx-credit-spread`
- Strategy Version: 3 (official baseline); no candidate version (E014 / version 14 is not built)
- Run ID: `20261202-184054-98cce0f1`, the v3 diagnostic baseline (D015). It is an existing run; no backtest was run.
- Diagnosis: D014, stage A (no experiment ID)
- Dataset: `rawdata`, 2026-04-01 to 2026-11-24 only; development 04-01..08-31, reference 09-01..11-24
- Script commit: `b16cf01` (clean tree; exit code 0; scored once)
- Analysis Date: 2026-12-02
- Analyst / LLM Model: Claude Opus 5.5 (`claude-opus-5-5`)
- Previous Analysis IDs: A013 (which opened strike selection), A005

**Blindness.**
- W's placement outcomes had not been computed before this run. During implementation, real-data runs used
  `--preview` only: groups, quotes and credit, which are entry-time values.
- Development was NOT SUPPORTED, so **the reference period was not opened**. For the reference period, only
  entry-time values were computed: the groups and the model credit, including the null's credit distribution. No
  reference risk outcome, no reference parity of S's outcomes and no reference null M was computed.

## 2. Executive Summary

### Result

**NOT SUPPORTED. Nothing advances.** By the fixed table:
- Step 1 passed: combined groups were 33 inside and 36 beyond, and M(S) was 24 (at least 10 needed).
- Step 2 decided: the tie-inclusive tail share was p = 1421/2001 = 0.710 > 0.5.

| Development (69 trades) | S (version 3) | W | Null median | Null 10th pct |
|---|---|---|---|---|
| M = breaches + near-60 events | 24 | **29** | 28 | 26 |
| Breaches (69 complete paths) | 11 | 13 | | |
| Near-strike at 60 minutes (69 with a value) | 13 | 16 | | |
| M, calls (34) | 13 | 19 | | |
| M, puts (35) | 11 | 10 | | |
| ITM at close (69 observable) | 5 | 4 | | |
| Total model credit | 43.77 | 45.28 (×1.034) | 45.75 | 45.38 |

### Reading

- **W is worse than version 3** on the primary measure (29 against 24 events). Placed randomly, the same +5/−5 moves
  in each period and side do slightly better than W: in 71 % of the 2,000 draws, M was at most 29. The wall
  classification does not pick the trades on which to move closer or farther any better than chance. On this
  measure it is slightly worse.
- **The damage is on the call side** (13 → 19 events). Puts are about unchanged (11 → 10). The design's other
  measures do not separate the effect further, and no further cut is made.
- **Credit.** W's total model credit is 3.4 % above S's (45.28 against 43.77), so W meets the credit floor of B2.
  It is below the null's 10th percentile (45.38): a random allocation of the same moves usually collects more model
  credit than W.
- **Risk.** W has more risk events than S (29 against 24) and is not better than the null (see above). The credit
  and the risk results are separate; neither one explains the other here.
- **Descriptive (not criteria):**
  - the median minimum distance on complete paths is larger for W (27.1 against 23.7 points; 0.378 against 0.346
    EM), and W also has more near-strike bars (647 against 610);
  - the median initial distance barely moves (0.693 against 0.705 EM);
  - the median short |delta| rises from 0.090 to 0.101.

  A larger median minimum distance and more risk events can occur together. The medians alone cannot attribute
  the extra events to particular trades, and no such attribution is made.

## 5. Findings

### A. Binding (entry-time values, before outcomes)

They are identical to the design and to the preview:
- groups (dev CALL 14/20, dev PUT 19/16, ref CALL 6/9, ref PUT 1/26);
- walls on the far side of spot (5/4/5/10) and ties (3/1/0/1);
- credit ratios W/S (1.07, 0.99, 1.08, 1.18);
- wall crossings (dev 5, ref 1);
- every W tradable (smallest credit − slippage 0.238);
- the reference threshold met (7 / 35).

### B. Development outcomes

These are the summary table above. The breach set and the near-60 set each contain all 69 development trades:
every path is complete, and every trade has a 60-minute value. The close is observable for all 69.

### C. Reference

Not run, by the gate: development was not SUPPORTED.

## 6. Data Quality & Reliability

- **Checks:** all pass.
  - Pricer parity on 19,878 trace candidates.
  - S parity on the 111 trades (strikes, entryPrice, entryFill, shortDelta, both price bases).
  - The entry-time values equal the design's.
  - S's development horizon and measures parity.
  - The observable sets do not depend on the strike.
  - No raw file after 2026-11-24 was read.
- **Reliability:**
  - data and reproducibility: HIGH;
  - statistical confidence: LOW to MODERATE. It rests on 24 to 29 events over 69 trades. The decision, though,
    is not close: p = 0.71 is far from 0.10, and W is worse than S outright.
- **Model credit only** (D003, D011): credit is the calibrated model's, not real fills.
- **Seen data:** version 3's trades were seen before, but W's outcomes had not been computed. The direction of W
  followed version 3's wall premise, which was fixed before the run.

## 9. Diagnosis

- **D014 stage A: NOT SUPPORTED.**
  - Using version 3's wall classification to reallocate one grid step of distance does not select risk better than
    a random allocation of the same moves.
  - On development it raises risk events against version 3 (+5), mostly on calls.
  - No candidate is defined; E014 / version 14 is not built.
- **What it is not:** this does not show that walls carry no information about strike risk, and it does not
  evaluate version 3's wall scoring rule as an entry rule.
  - It shows that version 3's own wall comparison, used as the placement signal for a credit-floored one-step
    shift, did not help on this sample.
  - The geometric "wall between spot and strike" rule was not tested; it was set aside in the design as a
    different candidate.

## 11. Recommended Next Step

1. **Version 3 is unchanged.** Its delta-based strike selection stays.
2. **No rescue.** The criteria are not relaxed, and no other shift size, side split, spot-bounded wall rule or
   group definition is tried on this data. The reference period stays unopened. Data after 2026-11-24 stays
   reserved for validation.
3. **D014: NOT SUPPORTED (stage A); closed for the current cycle.** The design and the result are kept. A
   spot-bounded wall placement would be a new design, with its own pre-registered use of new data.
4. **Next research step:** for the user to choose. Open items from earlier decisions:
   - E008 (deferred);
   - E002 and E006 (deferred);
   - pricing research once enough real quotes exist (D003, D011);
   - the D013 collector fixes.

## 13. Final Recommendation

**KEEP_CURRENT** (version 3 unchanged; D014 stage A NOT SUPPORTED; no candidate advances)

### Human Decision

**APPROVED: KEEP_CURRENT** (user, 2026-12-02):

1. **A014 is approved.**
   - Version 3 is kept, and D014 is closed for this cycle as NOT SUPPORTED. E014 is not built.
   - The reference period stays sealed and the criteria stay unchanged. No other shift size, side split or spot
     boundary is tried on this data.
   - The raw report supports the decision: development M rose from 24 to 29 against a null median of 28; the
     tie-inclusive tail share 1421/2001 ≈ 0.710 is above the pre-set 0.5; the added events come mainly from calls
     (13 → 19), while puts went from 11 to 10.
2. **Next: the D013 collector fixes and their acceptance.** The priorities are a valid 09:30 candle and GEX walls
   available before the open.
3. **In parallel:** real option quote collection continues.
4. **Deferred:** E008, E002 and E006 stay deferred. Data after 2026-11-24 stays reserved for validation.
5. **Records:** the original scoring output at `b16cf01` is kept; nothing is re-run.
