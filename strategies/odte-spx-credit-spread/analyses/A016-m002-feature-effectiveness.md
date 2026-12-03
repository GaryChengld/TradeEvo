# A016 — M002: which indicators carry information about direction and about adverse moves?

Price paths only; no P&L is used. The full tables are in
[research/M002/result-e48107a.md](../research/M002/result-e48107a.md), produced by
`scripts/m002-feature-effectiveness.py` and unedited. The design is
[research/M002-feature-effectiveness.md](../research/M002-feature-effectiveness.md) (revision 2, approved after
two reviews; two acceptance rounds on the implementation).

## 1. Metadata

- Analysis ID: A016
- Strategy ID: `odte-spx-credit-spread`
- Strategy Version: 3 (official baseline); no candidate version
- Run ID: `20261202-184054-98cce0f1`, the v3 diagnostic baseline (D015), for its trace facts. It is an existing run;
  no backtest was run.
- Research task: M002
- Dataset: `rawdata`, **development dates only** (2026-04-01..08-31); 95 dates read, none after 08-31. The
  reference period and the validation reserve were not used.
- Script commit: `e48107a` (clean tree; exit code 0; scored once; the preview before scoring was checked by the
  user, SHA-256 identical across the last two previews)
- Analysis Date: 2026-12-02
- Analyst / LLM Model: Claude Opus 5.5 (`claude-opus-5-5`)
- Previous Analysis IDs: A001–A015. The development period was used before, but these associations were not
  computed.

## 2. Executive Summary

**Direction: no indicator qualifies as a candidate, and the VWAP benchmark itself shows no consistent
association. Adverse move: six indicators qualify as candidates, in both scales and beyond the realized-volatility
control.**

- **Direction (R, signed move from T + 5):** no CANDIDATE and no REVERSED. The VWAP deviation (benchmark) is NONE
  (ρ̄ 0.036, same sign in 5 of 8 cells). Five features are WEAK, none reaching |ρ̄| 0.10. Hit rates are mostly
  0.40–0.60.
- **Adverse move (X, two-sided maximum excursion from T + 5):** six CANDIDATE, no SCALE-RELATED:

  | Feature | ρ̄ EM [90 % CI] | same sign | partial ρ̄ EM | ρ̄ % | partial ρ̄ % |
  |---|---|---|---|---|---|
  | `openingRangeEm` | 0.347 [0.229, 0.459] | 8/8 | 0.272 | 0.378 | 0.281 |
  | `vix` | 0.224 [0.105, 0.340] | 8/8 | 0.178 | 0.387 | 0.287 |
  | \|`spxChange30mEm`\| | 0.200 [0.119, 0.277] | 8/8 | 0.096 | 0.213 | 0.084 |
  | \|`vixChange30mPct`\| | 0.200 [0.109, 0.285] | 8/8 | 0.100 | 0.248 | 0.110 |
  | \|`spxVsVwapPct`\| | 0.121 [0.019, 0.225] | 7/8 | 0.069 | 0.136 | 0.068 |
  | \|`add`\| | 0.121 [0.028, 0.209] | 8/8 | 0.090 | 0.130 | 0.094 |

  The partial columns control `realizedVsImplied30m` (EM) and `realizedVol30m` (percent).
- **A CANDIDATE is a hypothesis, not a finding** (design, Classification). About 25 features × 8 cells were tested
  on one sample of about 91 days per cell.

## 5. Findings

### A. Direction

| Feature | ρ̄ EM [90 % CI] | same sign | partial ρ̄ EM | Result |
|---|---|---|---|---|
| `spxVsVwapPct` (benchmark) | 0.036 [−0.056, 0.132] | 5 | — | NONE |
| `tickMean30m` | 0.094 [0.006, 0.177] | 6 | 0.092 | WEAK |
| `addChange15m` | 0.089 [0.017, 0.155] | 6 | 0.076 | WEAK |
| `changeFromOpenPct` | 0.063 [−0.050, 0.180] | 7 | 0.065 | WEAK |
| `spxChange30mEm` | 0.038 [−0.041, 0.111] | 6 | −0.009 | WEAK |
| wall skew | −0.029 [−0.147, 0.090] | 6 | −0.018 | WEAK |
| `rallyFromLowEm` − `dropFromHighEm` | — | — | — | INSUFFICIENT |
| −`vixChange`, −`vixChange15mPct`, −`vixChange30mPct`, `add`, `addChange30mStrict`, `tick` | \|ρ̄\| ≤ 0.053 | 4–5 | — | NONE |

- `tickMean30m` and `addChange15m` have intervals that exclude 0, but their ρ̄ is below the fixed 0.10. They stay
  WEAK; the bar is not lowered.
- Wall skew is WEAK with the sign opposite to the one fixed in advance; it is far from the REVERSED strength.
- **The range-position feature is INSUFFICIENT by the pre-set rule.** It has enough dates, but its rank correlation
  with the VWAP deviation is ≥ 0.95 in every cell, so its information beyond VWAP cannot be estimated in this round.
- **Redundancy (entry-time values):** the VWAP deviation, the change from the open and the range position are
  pairwise redundant (|ρ| ≥ 0.7 at all four times).
- **One cell, descriptive only:** at 13:00 / 60 minutes, several SPX-based features have negative ρ (VWAP −0.18,
  change from open −0.20, the VIX change from the open −0.18), against positive values at 10:30. It is one cell of
  eight, not a classification, and it is not interpreted.

### B. Adverse move

- **Six CANDIDATE** (table in §2). In each case:
  - ρ̄ ≥ 0.12 on the EM scale, with an interval excluding 0 and the same sign in at least 7 of 8 cells;
  - the partial ρ̄ over recent realized volatility is still ≥ 0.069;
  - the percent-scale ρ̄ and partial ρ̄ have the same sign and are ≥ 0.068.
- **The strongest is the opening range** (`openingRangeEm`): ρ̄ 0.347, partial 0.272. Its per-cell ρ runs from 0.21
  (13:00 / 60) to 0.47 (13:00 / to 15:45).
- **VIX:** ρ̄ 0.224 on the EM scale and 0.387 on the percent scale. Both scales pass, so it is not SCALE-RELATED.
  The design records that the two scales also use different controls, so the gap between them is not attributed to
  EM alone.
- **Terciles (descriptive),** median X in EM, bottom vs top tercile, 60-minute cells:

  | Feature | 10:30 | 11:00 | 12:00 | 13:00 |
  |---|---|---|---|---|
  | `openingRangeEm` | 0.54 / 0.70 | 0.49 / 0.65 | 0.34 / 0.54 | 0.36 / 0.40 |
  | `vix` | 0.52 / 0.70 | 0.45 / 0.62 | 0.36 / 0.51 | 0.32 / 0.42 |

- **NONE:** `trendEfficiency30m` (0.015), \|`tickMean30m`\| (0.006) and the nearest wall distance (−0.003).
  `trendEfficiency30m` is redundant with \|`spxChange30mEm`\| at entry time (|ρ| ≥ 0.7 at all four times), yet only
  the latter is associated with X.
- **Gamma regime (descriptive only):** the median X (EM) is lower on positive-regime days in all 8 cells, for
  example 0.535 (60 days) against 0.753 (23 days) at 10:30 / 60 minutes. Not classified, per the design.

## 6. Data Quality & Reliability

- **Checks:** all pass.
  - The 168 locked cells: the dates each scoring cell used equal the dates re-locked from entry-time values.
  - Every locked day had its outcome (observability predicate agrees with the outcome functions).
  - 95 dates read, none after 2026-08-31.
  - No bootstrap resample was discarded for any feature.
- **Base sample:** 91, 91, 91 and 92 days at 10:30, 11:00, 12:00 and 13:00; 3–4 days per time had SPX or VIX not
  VALID; no day was excluded for the SPX alignment.
- **Reliability:**
  - data and reproducibility: HIGH;
  - statistical confidence: LOW to MODERATE. About 91 days per cell; about 25 features × 8 cells; the development
    period was seen before. Sign consistency, the partial condition and the percent-scale check limit chance
    findings but do not remove them.
- **Known limitation:** labels are floored to the minute, while the engine keeps seconds. The development data has
  HH:MM labels only, so the result is not affected.
- **Model dependence:** none. Outcomes are SPX price paths; no option price or delta is used.

## 9. Diagnosis

- **Direction:** none of the existing indicators, including the VWAP deviation that v3's side follows on 62 of 69
  entries (M001), shows a consistent association with the next 60 minutes or the move to 15:45 on this sample. This
  agrees with M001 A1 (no direction edge over a random side), but it is a separate measurement and does not
  explain A1.
- **Adverse move:** the opening range, the VIX level, the size of the recent SPX move, the size of the recent VIX
  change, the size of the VWAP deviation and the size of ADD each carry information about the coming excursion,
  beyond recent realized volatility, in both scales.

**Hypotheses not supported on this sample** (for future sessions; not to be retested on the same data without new
evidence):
- "The VWAP deviation predicts the direction of the next 60 minutes or of the move to 15:45": NONE (ρ̄ 0.036).
- "VIX changes, the ADD level, the latest TICK or the wall skew predict direction": NONE or WEAK below the bar.
- "Trend efficiency, the size of the TICK mean or the nearest wall distance predict the excursion": NONE.

## 11. Recommended Next Step

1. **v3 stays the official baseline.** Nothing is changed by M002.
2. **The six risk candidates are hypotheses.** Confirming them needs a separately designed check on data not used
   here. The reference period (09-01..11-24) is sealed; opening it for this check is the user's decision.
3. **Simplified-strategy candidate (for the user to decide):** the evidence points away from side selection and
   towards risk. A candidate would choose whether to trade, or how far to place the strike, from the opening range
   and the VIX level, rather than add direction rules. It would be designed as its own task, with a fixed rule set in
   advance, and judged against v3 and simple benchmarks as in M001.
4. **M003** (market behaviour patterns) can start from these results: direction indicators gave no consistent
   association here, so M003's continuation and exhaustion hypotheses should be stated as risk or regime questions,
   or else justified by new evidence.
5. **No rescue:** no threshold is changed, WEAK features are not re-tested with other cuts on this data, and the
   13:00 / 60 sign pattern is not pursued without a new design.

## 13. Final Recommendation

**KEEP_CURRENT** (v3 unchanged). Direction: no candidate. Risk: six hypotheses for a separately designed
confirmation and for the simplified-strategy decision.

### Human Decision

**APPROVED: KEEP_CURRENT** (user, 2026-12-02):
1. **A016 is approved.** v3 stays the official baseline; all findings and limitations are preserved.
2. **Confirmation of the six risk candidates is deferred.** The reference period (09-01..11-24) stays sealed; the
   candidates are preserved for possible future research.
3. **Next: M003, with a revised focus.**
   - Dynamic market behaviour rather than absolute levels or distances: trend continuation and acceleration, trend
     deceleration and exhaustion, and dynamic confirmation and divergence between SPX, VIX and ADD.
   - It does not repeat M002's directional change tests.
   - The aim is a new strategy rule, not another extensive diagnostic study: one promising candidate rule, tested
     independently against v3 by backtest, with P&L, profit factor, win rate, average win and loss, and drawdown.
   - Raw data, strike selection and the simulated pricing model stay unchanged.
   - Particular attention to whether the rule can be evaluated at 10:00 without delaying entry.
   - The M003 design is reviewed before implementation.
