# A013 — D005 stage A: market regime at 10:00

Price paths only; no P&L is used (D011). The full tables are in
[diagnostics/D005/result-e2bba71.md](../diagnostics/D005/result-e2bba71.md), produced by
`scripts/d005-market-regime.py` and unedited. The design, the facts, the ordered criteria and the selection rules
are in [diagnostics/D005-market-regime.md](../diagnostics/D005-market-regime.md), approved for stage A after three
strategy reviews before execution.

## 1. Metadata

- Analysis ID: A013
- Strategy ID: `odte-spx-credit-spread`
- Strategy Version: 3 (official baseline); no candidate version (E013 / version 13 stays reserved and undefined)
- Run ID: `20261201-032900-a25a579d` (existing; no backtest was run)
- Diagnosis: D005, stage A (no experiment ID)
- Dataset: `rawdata` (unchanged), 2026-04-01 to 2026-11-24 only; development 04-01..08-31, reference 09-01..11-24.
  The script's checks confirm that no later date was read.
- Script commit: `e2bba71` (clean tree before the run; exit code 0)
- Analysis Date: 2026-12-02
- Analyst / LLM Model: Claude Opus 5.5 (`claude-opus-5-5`)
- Previous Analysis IDs: A001 (where D005 was found), A012

**Blindness.** These four facts had not been examined before. During implementation, real-data checks printed
counts only (coverage, binding counts, disputed dates, `--preview`). No outcome was looked at before the official
run. Because no variant was selected, **the reference period was not opened for any D005 outcome**.

## 2. Executive Summary

### Result

**Nothing advances.** By the fixed rules:
- **K2-call and K2-put:** INSUFFICIENT at step 1 (recorded before any outcome; their outcomes were not computed).
- **K1-gap, K1-range, K1-vix:** each passes steps 1 and 2 and is **INCONCLUSIVE** at step 3, all for the same
  first failing criterion, the A1 ratio (flagged breach rate ≥ 2× the unflagged rate).
- **Selection:** no variant is SUPPORTED, so there is no winner, no reference check and no sensitivity run.

| Variant | H breach, flagged | H breach, unflagged | Ratio (needs ≥ 2) | A1 sides | A2 median points | A3 version 3 trades |
|---|---|---|---|---|---|---|
| K1-gap (\|F1\|) | 7/56 (12.5 %) | 12/106 (11.3 %) | 1.10 | no (calls lower) | no (35.1 vs 29.7) | no (breach 3/21 vs 8/47) |
| K1-range (F3) | 9/56 (16.1 %) | 10/106 (9.4 %) | 1.70 | yes | yes (24.8 vs 32.8) | yes (breach 4/23 vs 7/45; near-60 5/23 vs 8/45) |
| K1-vix (F4) | 7/54 (13.0 %) | 12/108 (11.1 %) | 1.17 | no (calls lower) | no (30.6 vs 31.2) | no (breach 4/26 vs 7/41) |

H is the paired hypothetical sample (the 10:00 call and put candidates). The A1–A3 columns are descriptive: the
classification stops at the first failing criterion, which is the ratio for all three.

### Reading

- **Gap and overnight VIX change carry no day-level risk signal** in development. Their flagged days are barely
  worse in H (+1.2 and +1.9 points), and the spreads finished no closer to the strike. Version 3's own trades on
  those days breached less often than its other trades.
- **The previous day's range is the only fact pointing the expected way.** On flagged days, both sides breached
  more often, the median minimum distance was 8 points (0.13 EM) smaller, and version 3's trades were slightly
  worse on both A3 rates.
  - The effect is below the strength fixed in advance (1.70× against 2×).
  - It rests on 9 against 10 hypothetical breaches, and on 4 against 7 version 3 breaches.
  - It does not qualify by rule, and the threshold is not lowered.
- **Asymmetry (descriptive only).** For the gap and VIX facts, flagged days had more put breaches and fewer call
  breaches (gap: puts 5/28 against 5/53, calls 2/28 against 7/53). The counts are small, the classification does
  not use them, and the direction question that would test them (K2) is INSUFFICIENT on this data.

## 5. Findings

### A. Coverage and binding (counts, before outcomes)

- Facts evaluable in development: F1 83, F2 91, F3 83, F4 82 dates; in the reference period 51, 51, 51, 50.
  Development has 14–15 not-evaluable dates per variant, from missing inputs: summaries that fail the as-of
  check, dates without a 10:00 row or without `emDay`, and missing previous-session values.
- Binding preview (development): K1-gap 28 flagged dates / 21 version 3 trades; K1-range 28 / 23; K1-vix 27 / 26;
  K2-call 16 / 5 (calls); K2-put 10 / 5 (puts). This is identical to the table recorded in the design before the
  run.
- Cuts (development, inclusive terciles): |F1| > 0.337 EM; F3 > 0.864 EM; F4 > +1.54 %; F2 lower −0.047 and upper
  0.166 EM.

### B. Day-level risk (K1, development)

See the summary table. The detail is in the result file:
- per side: K1-gap calls 2/28 against 7/53 and puts 5/28 against 5/53; K1-range calls 5/28 against 4/53 and
  puts 4/28 against 6/53; K1-vix calls 2/27 against 7/54 and puts 5/27 against 5/54;
- median minimum distance in EM: K1-gap 0.459 against 0.393; K1-range 0.305 against 0.437; K1-vix 0.407 against
  0.411;
- version 3's near-strike at 60 minutes: K1-gap 4/21 against 9/47; K1-range 5/23 against 8/45; K1-vix 6/26
  against 7/41.

### C. Direction (K2)

Not tested. Trend days defined by a gap and an opening move in the same direction occur on 16 (up) and 10 (down)
development dates, with only 5 version 3 trades on the side that would be vetoed. The question stays open; it
cannot be answered at the fixed minimums with the data up to 2026-11-24.

## 6. Data Quality & Reliability

- **Checks:** all pass.
  - Exact parity of the full-horizon fields and of the fixed-horizon measures for all 111 trades.
  - The two session-open sources agree on every date that has both (148 dates checked).
  - Coverage, development binding counts and the 5 disputed dates equal the values recorded in the design.
  - Both K2 variants are INSUFFICIENT at step 1.
  - No raw file after 2026-11-24 was read (157 dates read).
- **Incomplete observations:** 2 unflagged H units have no complete path in every variant (one call, one put);
  every flagged unit and every version 3 trade is complete. 5 development 10:00 rows lack a candidate and are excluded.
- **Reliability:**
  - data and reproducibility: HIGH;
  - statistical confidence: LOW. Development has 19 hypothetical breaches in total (two spreads per date) and 11
    version 3 breaches, split across terciles.
- **Hypothetical spreads** use the engine's delta-selected candidates at 10:00. They are not trades the strategy
  chose.
- **Data issues (D013)** remain: as-of failures, a first-candle `spxOpen`, and previous-close disagreements. D005
  avoided them by verified inputs and fail-open; the collector fixes belong at the source.

## 9. Diagnosis

- **D005 status: SUSPECTED → INCONCLUSIVE (stage A).**
  - None of the three day-level risk facts known at 10:00 meets the fixed criteria in development.
  - The previous day's range is directionally consistent but below the fixed strength.
  - The direction question cannot be tested at the fixed minimums on the current data.
  - No candidate is defined; E013 / version 13 is not built.
- **What it is not:** this does not show that market regime is irrelevant. It shows that these four simple
  day-level facts, at a single tercile cut each, do not improve version 3's 10:00 entry decision by the margin
  fixed in advance.

## 11. Recommended Next Step

1. **Version 3 is unchanged.** No regime rule is introduced.
2. **No rescue.** The A1 threshold is not lowered, no other cut or fact combination is searched, and the
   reference period is not opened to re-examine K1-range after its development result was seen. Data after
   2026-11-24 stays reserved for validation.
3. **D005 → INCONCLUSIVE (stage A).** The result and the design are kept. If the previous-range effect is ever
   revisited, it needs a new design that states in advance how new data is used, since that data is now the
   validation reserve.
4. **Next research step:** for the user to choose. Open candidates from earlier decisions:
   - strike selection (named with D005 in the research order);
   - E008 (deferred, lower priority);
   - E002 and E006 (deferred);
   - pricing research, once enough real quotes have been collected (D003, D011);
   - the D013 collector fixes (data quality, outside the engine).

## 13. Final Recommendation

**KEEP_CURRENT** (version 3 unchanged; D005 stage A INCONCLUSIVE; no candidate advances)

### Human Decision

**APPROVED** (user, 2026-12-02); final recommendation KEEP_CURRENT_AND_INVESTIGATE_STRIKE_SELECTION:

1. **A013 is approved; the findings and the predefined classification are accepted.**
   - D005 stage A: INCONCLUSIVE. K1-gap, K1-range and K1-vix: INCONCLUSIVE. K2-call and K2-put: INSUFFICIENT.
   - No candidate advances. E013 remains undefined and is not implemented.
   - Version 3 remains the official baseline.
   - The predefined acceptance criteria are not lowered, no alternative cuts are searched, and the reference
     period is not reopened to rescue any candidate. The complete research results are preserved.
   - The result does not establish that market regime is irrelevant, and it does not explain the original period
     dependence identified by D005.
2. **Next strategy research: strike selection, APPROVED FOR DESIGN.** The priority shifts from entry filtering to
   short-strike selection: the limitations and possible improvements of the delta-based selection, considering
   delta-based, expected-move-based and wall-aware selection as research directions (not three approved
   candidates). One focused, testable candidate design, against version 3:
   - isolate strike selection first by preserving version 3's entry times and directions in the diagnostic
     comparison, and preserve the spread width;
   - no broad delta or distance parameter search;
   - report the initial strike distance in points and EM, the short delta and estimated entry credit, breach
     rates, near-strike exposure and closing ITM rates;
   - distinguish mechanical improvements from genuine improvements in risk selection, and account for the
     trade-off between strike distance and credit and for changes in wall scoring caused by different strike
     placement;
   - evaluate the complete strategy separately if the strike selection changes entry eligibility, direction or
     timing; simulated profitability is secondary;
   - acceptance criteria defined before testing; genuinely unseen validation data preserved.
   - A lower breach rate obtained merely by selecting more distant strikes is not sufficient evidence of an
     improved trading strategy. The design is submitted for strategy review before implementation.
3. **D013 data-quality fix: APPROVED FOR DESIGN as a parallel engineering task.** Collector-side corrections are
   prioritized: D013a session-open handling, D013b market-summary as-of integrity, D013c previous-close
   discrepancies, D013d a reliable trading calendar. Historical raw data is preserved. The impact on the facts and
   rules used by version 3 is assessed. The official baseline is not silently modified, and data corrections are
   not mixed with strategy changes: any correction that affects strategy decisions needs separate regression
   testing and approval. If parallel work is not possible, the collector corrections come first.
4. **Deferred research:** E008 deferred, not rejected; E002 and E006 deferred; D010 closed for the current cycle;
   D012 an observational finding; pricing research waits for sufficient real option quote data. Real option quote
   collection continues.
5. **Records:** A013, the research index, the lessons, the D005 status and the D013 engineering status are
   updated. The validation reserve stays untouched.
