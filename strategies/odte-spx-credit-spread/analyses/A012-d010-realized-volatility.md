# A012 — D010: recent realized volatility and later adverse moves

Price paths only; no P&L is used (D011). The full tables are in
[diagnostics/D010/result-8a9da0c.md](../diagnostics/D010/result-8a9da0c.md), produced by
`scripts/d010-realized-volatility.py` and unedited. The plan, the samples and the ordered decision table are in
[diagnostics/D010-realized-volatility.md](../diagnostics/D010-realized-volatility.md), which was fixed and approved
after two reviews before execution.

## 1. Metadata

- Analysis ID: A012
- Strategy ID: `odte-spx-credit-spread`
- Strategy Version: 3 (official baseline); no candidate version
- Run ID: `20261201-032900-a25a579d` (existing; no backtest was run)
- Diagnosis: D010 (no experiment ID)
- Dataset: `rawdata` (unchanged), 2026-04-01 to 2026-11-24 only; development 04-01..08-31, reference 09-01..11-24.
  The script's read guard confirms that no later date was read.
- Script commit: `8a9da0c` (clean tree before and after; exit code 0; 2,000 bootstrap draws)
- Analysis Date: 2026-12-01
- Analyst / LLM Model: Claude Opus 5.5 (`claude-opus-5-5`)
- Previous Analysis IDs: A005 (where D010 was found), A011

**Blindness.** All data up to 2026-11-24 had been seen before (A005). D010 could refine or weaken the hypothesis
but not confirm it. During implementation, real-data checks printed parity and coverage counts only. No outcome
was looked at before the official run.

## 2. Executive Summary

### Result

**INCONCLUSIVE** by the fixed decision table.
- Steps 1 (enough data) and 2 (not adverse in development) pass.
- The support criteria do not all hold:

| Criterion | Met | Values |
|---|---|---|
| S1 strength | **no** | development R̄(O2) **0.128**, required ≥ 0.15 (bootstrap 5th percentile 0.087 > 0) |
| S2 breach ratio | yes | development top tercile 34/242 (14.0 %) against bottom 13/242 (5.4 %): ratio 2.62 |
| S3 robustness | yes | calls 0.010 and puts 0.247 both > 0; 4 of 4 slots positive; VIX halves 0.091 / 0.167 |
| S4 points | yes | development R̄ of the minimum distance in points 0.098 |
| S5 reference | **no** | reference R̄(O2) **−0.080** (408 units); breach top 21/146 (14.4 %) above bottom 14/126 (11.1 %) |

The reason the script records is the first failing criterion (S1). S5 also fails: the reference correlation has
the opposite sign. By rule, **no strategy hypothesis is advanced.**

### Reading

- **Development** (722 complete units on 91–92 dates per slot):
  - Higher RV/IV went with a closer approach to the short strike within the session.
  - It also went with more breaches: 5.4 %, 10.1 % and 14.0 % by tercile, rising steadily.
  - It did not go with the distance at fixed horizons (R̄ −0.02 to −0.03 at 30, 60 and 120 minutes and at the
    close), or with near-strike at 60 minutes (21.8 %, 23.3 %, 21.9 %).
  - So the association is with larger swings within the session, not with drift. This repeats A005's
    description on a broader sample that holds entry time fixed.
  - The strength stays below the margin fixed in advance.
  - The association is concentrated in put spreads: all four put cells are 0.17–0.32, while the call cells range
    from −0.22 to 0.13.
- **Reference** (408 complete units on 51 dates per slot): the development pattern does not appear.
  - The minimum-distance correlation is negative: R̄ −0.080 in EM and −0.154 in points.
  - Breach rates by tercile are 11.1 %, 5.1 % and 14.4 %, not rising.
  - The top tercile's median minimum distance is the largest (0.475 against 0.426 EM).
  - The swing measure (MAE) is still slightly positive: R̄ 0.065, with a bootstrap 5th percentile of −0.004.
- **VIX:** in the reference period RV/IV is more correlated with VIX (ρ 0.33–0.41 per slot, against 0.13–0.24 in
  development). Higher VIX goes with a larger minimum distance in points (VIX R̄ −0.153 in development and −0.324
  in the reference, signed so that positive = worse). This fits the delta-based strike being placed further away
  on high-VIX days. It is descriptive and does not separate the effects.

## 5. Findings

### A. Association within time (S2, hypothetical spreads; R̄ = mean of the 8 within-(slot, side) correlations, positive = worse)

| Outcome | Development R̄ (bootstrap 5th pct) | Reference R̄ (bootstrap 5th pct) |
|---|---|---|
| O2: −minimum distance, EM | 0.128 (0.087) | −0.080 (−0.190) |
| −minimum distance, points | 0.098 (0.052) | −0.154 (−0.278) |
| MAE, EM | 0.154 (0.111) | 0.065 (−0.004) |
| −distance at 30 / 60 / 120 min, EM | −0.024 / −0.031 / −0.022 | −0.169 / −0.152 / −0.109 |
| −close distance, EM | −0.013 | −0.089 |

- P2, the absolute realized volatility, gives the same picture. Its development R̄(O2) is 0.110 and its reference
  R̄(O2) is −0.103.

### B. Beyond VIX

- **VIX halves, development:** the association holds in both halves (R̄(O2) 0.091 low, 0.167 high).
- **VIX halves, reference:** it is absent in both halves (−0.006 low, −0.154 high).
- **VIX itself as a predictor:** it gives a positive R̄ for MAE (0.139 development, 0.096 reference) and a
  negative R̄ for the minimum distance in points (see Reading).
- **Shared VIX:** P1 and the EM outcomes both use the entry VIX.
  - The breach indicator uses no VIX normalization, but its strike depends on VIX through delta.
  - Breach is the measure least affected by VIX. It rose steadily across the development terciles (ratio 2.62)
    but not across the reference terciles (ratio 1.29, middle tercile lowest).

### C. Swing against drift

- In development, RV/IV relates to how far SPX travels toward the strike within the session (MAE, minimum
  distance, breach). It does not relate to where SPX stands 30, 60 or 120 minutes later, or at the close.
- In the reference period the fixed-horizon correlations are negative: higher RV/IV went with larger distances
  later.

### S1 and S3 (described)

- **S1, version 3's own trades that have P1** (re-computation, pooled over entry times):
  - development 35 trades, ρ(P1, O2 EM) 0.371 and ρ(P1, MAE EM) 0.404;
  - reference 11 trades, −0.082 and 0.073.
  - The development figures are close to A005's (ρ 0.33 with the MAE, n 46 over both periods).
- **S3, the since-open measure at 10:00** (P3):
  - It is available on about 43 development and 25 reference dates.
  - The correlations are small and mixed: hypothetical development call 0.199, put 0.044; reference −0.052 /
    0.011.
  - On version 3's 10:00 trades: development 0.086, reference −0.343, with 15 trades each.
  - It offers no usable signal for the 10:00 entries.

### D. A condition on version 3 (descriptive frozen replay; the cut comes from development data)

| Period | Originals | Blocked | Passing | Not evaluable | Replacements | Removed days |
|---|---|---|---|---|---|---|
| Development | 69 | 12 | 23 | 34 | 8 | 4 |
| Reference | 42 | 6 | 5 | 31 | 3 | 3 |

- **Coverage:** most of version 3's entries are not evaluable, because P1 does not exist at 10:00 (and on some
  10:05 rows). A condition on P1 would leave 34 of 69 development and 31 of 42 reference entries untouched.
- **Filter view, development:** breach 5/12 (blocked) against 1/23 (passing); median minimum distance 0.19 against
  0.50 EM.
  - The cut was set on development data, so this is in-sample.
  - The 12 blocked entries come from the same 91 dates that defined the cut.
- **Filter view, reference:** breach 1/6 (blocked) against 0/5 (passing); median minimum distance 0.63 against
  0.73 EM. There are too few trades to read.
- **Replacement view, development (hypothetical):** each of the 8 replacements is paired with its own blocked
  original.
  - Breaches: 2/8 against 2/8.
  - Paired median difference in minimum distance: +0.004 EM.
  - Paired median difference in distance at 60 minutes: −0.047 EM.
  - Of the 5 blocked development breaches, 3 fell on the 4 removed days and 2 on replaced days, where the
    replacement also breached in 2 of 8.
  - As in D012, replacements did not improve on the trades they replaced.

## 6. Data Quality & Reliability

- **Checks:** all pass.
  - Exact parity of the full-horizon fields for all 111 trades.
  - Exact parity of `realizedVol30m` and `realizedVsImplied30m` for all 9,719 trace rows that carry them.
  - The replay without a condition reproduces all 111 entries.
  - No candle file after 2026-11-24 was read.
- **Coverage:** 8 incomplete development units (all in August); reference coverage is complete. Exclusions: 15
  S2 rows without P1, all in development.
- **Reliability:**
  - data and reproducibility: HIGH;
  - statistical confidence: LOW to MEDIUM. The development has 722 units, but slots share dates and paths;
    the reference has 51 dates.
- **Hypothetical spreads** use the engine's delta-selected candidates. They are not trades the strategy chose.

### Readings fixed in the script (stated in the result's method notes)

- O1 and O2 use complete units only.
- An empty tercile is judged pooled over slots and sides.
- An S3 side mean is undefined, and fails, if any of its slot cells is undefined. This had no effect here: all 8
  cells were defined.
- A tercile cut is unavailable with fewer than 2 values. Only 10:00 is affected, and it has no values.
- P3 has no separate parity check: its window never coincides with the engine's. It shares the 30-minute code
  that passed parity.

## 9. Diagnosis

- **D010 status: SUSPECTED → INCONCLUSIVE.**
  - The development association (larger swings within the session and more breaches after high RV/IV) is
    present but below the strength fixed in advance.
  - It does not hold in the reference period, where the minimum-distance correlation is negative.
  - No hypothesis is advanced to validation.
- **What it is not:** there is no evidence that RV/IV predicts drift (the fixed-horizon distances), or that it
  covers 10:00 entries.

## 11. Recommended Next Step

1. **Version 3 is unchanged.** No realized-volatility condition is pursued: no new rule, no weight, no threshold
   search, no validation experiment.
2. **D010 → INCONCLUSIVE.** The tables are kept. Data after 2026-11-24 stays reserved and is not used to rescue
   D010.
3. **Next step:** for the user to choose. Open candidates from earlier decisions:
   - E008 (deferred, lower priority);
   - E002 and E006 (deferred);
   - regime research (D005) and strike selection;
   - pricing research, once enough real quotes have been collected (D003, D011).

## 13. Final Recommendation

**KEEP_CURRENT** (version 3 unchanged; D010 INCONCLUSIVE; no strategy hypothesis from D010)

### Human Decision

**APPROVED** (user, 2026-12-01); final recommendation KEEP_CURRENT_AND_BEGIN_RULE_ENHANCEMENT_RESEARCH:

1. **D010 is INCONCLUSIVE; the findings of A012 are accepted.**
   - Version 3 remains the official baseline.
   - No realized-volatility rule is introduced.
   - The predefined correlation threshold is not lowered, and no alternative RV/IV thresholds are searched.
   - Reserved validation data is not used to rescue D010.
   - The complete diagnostic results are preserved.
2. **Preserved observations:**
   - RV/IV shows some association with intraday adverse excursions and short-strike breaches in development.
   - That association is not strong enough, or stable enough across periods.
   - RV/IV does not show reliable directional predictive value.
   - Predictor coverage is insufficient at 10:00, version 3's principal entry time.
   - Call and put associations differ in development; this remains an exploratory observation.
   - The descriptive filter results do not justify a strategy condition.
3. **D010 status: INCONCLUSIVE — CLOSED FOR CURRENT RESEARCH CYCLE.** Realized volatility may be reconsidered in
   future market-regime or strike-risk research, but no strategy hypothesis is advanced from A012.
4. **Next direction:** shift emphasis gradually from rule ablation and diagnostics to rule enhancement.
   - **Priority: D005 (market regime research).** Prepare a focused research and candidate design that asks
     whether market conditions can improve the existing entry decision.
   - Requirements:
     - version 3 as the baseline;
     - information available at 10:00 first;
     - existing market data where possible;
     - underlying price-path outcomes;
     - market direction kept distinct from market risk;
     - call and put asymmetry considered;
     - no broad parameter search and no new diagnostic framework;
     - one simple, testable rule modification or new entry condition;
     - acceptance criteria defined before testing;
     - genuinely unseen validation data preserved.
   - No complete layered architecture yet. The design is submitted for strategy review before implementation.
5. **Other research:**
   - E008, E002 and E006 remain deferred (not rejected).
   - Real option quote collection continues.
   - D012 is preserved as an observational finding, and the D010 results are kept for reference.
