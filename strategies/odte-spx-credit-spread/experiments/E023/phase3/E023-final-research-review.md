# E023 Final Research Review

Date 2026-12-07. **Awaiting user review.** Nothing is adopted, no closing commit, nothing pushed.
v3 = OFFICIAL BASELINE; v25 = DEVELOPMENT BASELINE — UNVALIDATED. **BACKUP NOT AVAILABLE.**

Arms: O = v3, A = v25, **B = v26 (only primary candidate**: credit-based selection), C = v27 (B + entry 10:00–12:00,
secondary), D = v28 (C + common exit policy, secondary). 146 days (95 development, 51 reference). Base = pricing cell
a1.0-b1.0. USD per one 10-wide spread, model prices, commission 0.

## 0. Result

| Evaluation | v26 (primary, vs v25) | v27 (secondary, vs v25) | v28 (secondary, vs v25) |
|---|---|---|---|
| G1 Research Integrity | PASS (section 3) | PASS | PASS |
| G2 Practical Trading Suitability | **PASS** (94/94) | **PASS** (80/80) | **PASS** (80/80) |
| G3 Risk Acceptability | **RISK CONCERN** (R1–R6) | RISK CONCERN (R3–R6) | RISK CONCERN (R2–R6) |
| G4 Historical Economic Evidence | **NO HISTORICAL ECONOMIC ADVANTAGE** | NO ADVANTAGE | NO ADVANTAGE |
| Decision reach (E6) | met (105 / 63 / 42) | met | met |
| Trade count vs [84, 126] (E5) | 94, inside | **80, below** | **80, below** |

### The three questions

1. **Does v26 have a historical economic advantage? No.** Against v25, Base: −146 USD over 146 days (−1.00 per day),
   development −206, reference +59; three of four pricing cells negative, Base included. The 95% block-bootstrap interval of
   the daily difference is [−11.1, +9.5], so the data do not show v26 is worse either. Against v3 it is MIXED (+203 USD,
   below the 292 USD materiality line). **The higher credit did not compensate for the nearer short strike:** average win
   rose from 42 to 84, but average loss rose from 89 to 148, stop rate from 27.6% to 34.0%, profit factor fell from 1.25 to
   1.10 and maximum drawdown rose from 672 to 978.
2. **What did the morning restriction (v27) do?** Against v26, Base: +18 USD (development +110, reference −92), which is
   effectively no economic change, and the reference period has only one changed day (**INSUFFICIENT REACH**). It did lower
   risk in Base: drawdown 978 → 725, gross overshoot 1,016 → 776, 10-minute rapid stops 4 → 2. The sign depends on the
   pricing cell (+1,003 in a0.6-b1.0, −866 in a1.0-b0.6). It does not remove the risk concern against v25.
3. **Is v28 suitable as an EXPERIMENTAL COMMON FOUNDATION? Not under the frozen rule.** Revision 2 section 8 needs G1 pass,
   G2 pass **and RISK ACCEPTABLE**. v28 is RISK CONCERN against v25 and against v3. It is acceptable only against its
   neighbour v27, which is not a baseline and itself fails against v25. *This reading of the reference arm is mine: section 8
   does not name the arm for D, and it is open to your review.*

Recommendation: keep v25 and v3 unchanged; adopt none of v26–v28; do not propose a common foundation from this round.

## 1. PCV2 historical reproduction (Level 1): PASS — AUTHORIZED SUBSET

146 of 148 sessions, 7,008 decisions, zero differences in inputs, selected strikes, adjusted credit, status, selection
fingerprint and quote tables. **Not a full 148-day reproduction**: 2026-04-01 / 04-02 and the full-run aggregate hashes were
not reproduced. [level1-result.json](../phase2/level1-result.json).

## 2. Matched-input parity (Level 2) and common semantics (Level 3): PASS

- Level 2: the production selector on Track B's exact spot, VIX and second agrees on all 7,008 decisions at 0.025 and at
  0.05 slippage. [level2-result.json](../phase2/level2-result.json).
- Level 3 (synthetic): clean clone of `4255d8b`, core 63 and app 547 tests, no failure. Covers complete and non-monotonic
  search, missing quotes, IC1, IC2 (recorded, never traded), no-feasible, band and tie-break, inclusive window and exit
  boundaries, slippage once per side, overshoot, late exit, settlement, unresolved. No historical decision had an unresolved
  quote, so IR-1 status differences are shown only synthetically.
- **Q9 UNVERIFIED.** Pricing at the 5-minute label instead of +10 s changes 37 to 43 selections. **No cross-Track full
  parity and no unified common foundation is claimed.**

## 3. G1 — Research Integrity: PASS, with the recorded exceptions

| Check | Result and evidence |
|---|---|
| Frozen Input Provenance | **PASS — APPROVED COMPOSITE VERIFICATION** ([decision](input-provenance-decision.md)); the two excluded files' current content was **not** re-verified |
| Configuration Integrity | PASS: 12 candidate files hashed before the runs ([gate](pre-backtest-gate.json)); v3 and v25 files unchanged since the freeze |
| Legacy Regression | **PASS — APPROVED NON-SEMANTIC EXCEPTION** (original result 8/8 FAIL kept; post-result human adjudication) |
| Complete Strike Search | PASS by test (`everyStrikeOfTheUniverseIsValuedWithNoEarlyStop`) and code; historical records store universe, structural and unresolved counts (unresolved 0), not a separate evaluated count |
| Deterministic Selection | PASS: repeated run byte-identical; the backtests reproduce the Phase 1 identities |
| Causal Data Availability | PASS: unchanged engine clock; market facts and non-wall rules equal v25's on every candidate step |
| Pricing and Cost Accounting | PASS: P&L identity and entry fills on every trade of the 12 runs |
| Gamma Wall Evaluation / Direction | PASS: 0 definition violations; admitted side equals the score choice; no fallback |
| Entry / Exit Semantics | PASS: section 5 |
| Daily Entry Limit | PASS: [g2-result.json](g2-result.json) |

## 4. The 12 backtests and frozen entry identity: PASS

v26 / v27 / v28 × four cells, frozen JAR of `4255d8b`, all exit 0, about 9–17 s each (not a benchmark). Not rerun: the eight
baseline records. Outputs under `sharedData/ODTE-SPX/backtest-results/E023/phase3-backtest/`.

[parity-result.json](parity-result.json): every trade of every run matches the Phase 1 entry-identity manifest (date, time,
side, short, long, model price, entry fill of the cell, decision hash); 94 / 80 / 80 trades; v27 = v28 identities; 0
violations.

**How identity was held:** the frozen engine has no way to inject an identity, so each cell run evaluates entries again
(selection does not read the pricing scenario). Identity across cells is therefore **verified trade by trade**, not imposed.
All identities could be valued in every cell; no day was turned into a zero no-trade day.

**Comparison caveat:** candidates hold the Base-frozen identity; v3 and v25 keep their original selection semantics (their
archived identities also happen to be equal across cells). Exits depend on the cell, so cross-cell comparison is **not a
pure valuation stress test**.

## 5. Exit-policy verification

v26 / v27 use v25's exits (mark basis, take-profit 0.25·C); v28 uses adjusted debit D = M + 0.05, take-profit D ≤ 0.30·C,
stop D ≥ 2.00·C, latest 15:45. C is each cell's own entry fill. Slippage 0.05 each side, commission 0.

- Every exit satisfies its trigger. In the three Base runs, the stored step trace also shows no position held through a
  trigger and every fill equal to the closing step's mark. **Non-base cells store no trace, so they have record-level checks
  only.**
- No late exit and no unresolved position. One `SETTLED_AT_CLOSE` per candidate in Base and a0.6-b0.6; one `TIME` exit
  (v26, a1.0-b0.6). 21 held steps without a mark in each Base run (held, never priced synthetically).
- The one Base settlement is a gain of about 110 USD, present in all three candidates and in neither baseline.

## 6. G2: PASS for v26, v27, v28

Base entries: credit in [1.00, 1.20] (1.0004 to 1.1994), width 10, 5-point grid, strictly out of the money, inside the
window, at most one a day: all trades. Construction diagnostics are frozen in the [Phase 1 review](../phase1/phase1-review.md)
sections 3–4 (v26: feasible 59.8% of direction attempts, no-feasible 37.7%, missing data 2.6%). Non-Base credit outside the
band (0.58–0.70 at a = 0.6) is expected and is not a G2 failure. G2 says nothing about economics, risk or real fills.

## 7. G3 — v26 vs v25, Base combined: RISK CONCERN

| | Metric | v25 | v26 | Limit | Result |
|---|---|---|---|---|---|
| R1 | Maximum drawdown | 672 | 978 | 739 | EXCEEDED |
| R2 | Gross overshoot per valid day | 4.85 | 6.96 | 5.34 | EXCEEDED |
| R3 | Gross overshoot per stop | 24.4 | 31.7 | 26.9 | EXCEEDED |
| R4 | Worst single loss | 190 | 238 | 209 | EXCEEDED |
| R5 | Worst 10 losses | 1,189 | 1,859 | 1,308 | EXCEEDED |
| R6 | Stop rate | 29/105 | 32/94 | +5 pp (is +6.4) | EXCEEDED |
| R7 | 5-minute rapid stop rate | 3/105 | 3/94 | +2 pp | met |
| R8 | 10-minute rapid stop rate | 5/105 | 4/94 | +2 pp | met |

R1–R5 are exceeded in **all 12 cell × period scopes** (R6 also in Base combined and reference). Support is adequate except
a1.0-b0.6 reference (LOW EVENT COUNT).

**In units of credit, losses are milder:** loss ÷ credit 1.52 → 1.33, overshoot ÷ credit 0.44 → 0.29. The dollar risk is
higher because the credit and therefore the planned loss are about twice as large. The frozen verdict is in dollars.

**Stop decomposition, Base combined** (planned loss + gross overshoot + execution slippage = actual net loss of stops):

| | Stops | Planned | Overshoot | Slippage | Net loss |
|---|---|---|---|---|---|
| v3 | 34 | 1,970 | 843 | 170 | 2,983 |
| v25 | 29 | 1,721 | 708 | 145 | 2,574 |
| v26 | 32 | 3,555 | 1,016 | 160 | 4,731 |
| v27 | 27 | 2,987 | 776 | 135 | 3,897 |
| v28 | 28 | 3,088 | 842 | 0 (inside D) | 3,930 |

v28's overshoot is measured from the debit trigger, the others' from the mark trigger. *Post-hoc check:* on the mark basis
v28's overshoot would be 4.87 per day and 25.4 per stop, which would meet R2 and R3 against v25; R4, R5 and R6 stay
exceeded, so the verdict does not change. Net loss is the basis-free comparison.

## 8. G4 and comparisons

Paired daily difference in USD (no-trade day 0). Δ = candidate minus comparator.

| Comparison | Base | Dev | Ref | a0.6-b0.6 | a0.6-b1.0 | a1.0-b0.6 | G3 (Base) exceeded | G4 label |
|---|---|---|---|---|---|---|---|---|
| **B vs A** (primary) | −146 | −206 | +59 | +104 | −1,284 | −102 | R1–R6 | NO ADVANTAGE |
| C vs B | +18 | +110 | −92 | +53 | +1,003 | −866 | none | INSUFFICIENT REACH (14 / 13 / 1) |
| D vs C | −124 | +56 | −180 | +47 | −99 | −19 | none | INSUFFICIENT REACH (entry 0; lifecycle 9 / 6 / 3); E1 also not met |
| C vs A | −129 | −96 | −33 | +158 | −281 | −968 | R3–R6 | NO ADVANTAGE |
| D vs A | −253 | −40 | −213 | +205 | −380 | −987 | R2–R6 | NO ADVANTAGE |
| B vs O | +203 | +46 | +157 | +340 | −1,156 | +86 | R2–R5 | MIXED (E2 not met) |
| C vs O | +220 | +156 | +65 | +394 | −153 | −780 | R3–R5 | MIXED |
| D vs O | +96 | +212 | −115 | +441 | −252 | −799 | R3–R5 | MIXED |

B vs A: E1, E2, E3, E4, E7 not met (without its best day, 2026-06-30, the difference is −320); E5, E6 met. No Base day is
unresolved. Full detail and bootstrap intervals: [score-result.json](score-result.json), [score-tables.md](score-tables.md).

### Base metrics

| Combined | v3 | v25 | v26 | v27 | v28 |
|---|---|---|---|---|---|
| Trades | 111 | 105 | 94 | 80 | 80 |
| Entry credit | 0.591 | 0.593 | 1.109 | 1.106 | 1.106 |
| Net / per day | 286 / 1.96 | 635 / 4.35 | 489 / 3.35 | 507 / 3.47 | 383 / 2.62 |
| Expectancy per trade | 2.58 | 6.05 | 5.20 | 6.33 | 4.78 |
| Win rate | 69.4% | 72.4% | 66.0% | 66.2% | 65.0% |
| Average win / loss | 42 / 88 | 42 / 89 | 84 / 148 | 83 / 144 | 83 / 140 |
| Profit factor | 1.10 | 1.25 | 1.10 | 1.13 | 1.10 |
| Maximum drawdown | 1,058 | 672 | 978 | 725 | 713 |
| Stop rate | 30.6% | 27.6% | 34.0% | 33.8% | 35.0% |
| 5 / 10-minute rapid stops | 4 / 6 | 3 / 5 | 3 / 4 | 1 / 2 | 1 / 2 |
| Net − 2 USD per trade | 64 | 425 | 301 | 347 | 223 |
| **Net, development** | **−475** | **−224** | **−429** | **−320** | **−264** |
| Net, reference | 761 | 859 | 918 | 826 | 646 |

**Every version loses in development; every positive combined result comes from the reference period.**

*Post-hoc descriptive:* break-even win rate (loss ÷ (win + loss)) is 67.8% for v25 against 72.4% achieved, and 63.7% for
v26 against 66.0% achieved: the margin halves from 4.6 to 2.3 points.

## 9. Pricing robustness

| Net, combined | v3 | v25 | v26 | v27 | v28 |
|---|---|---|---|---|---|
| a1.0-b1.0 (Base) | 286 | 635 | 489 | 507 | 383 |
| a0.6-b0.6 | −437 | −201 | −97 | −43 | 4 |
| a0.6-b1.0 | −3,612 | −3,484 | −4,768 | −3,765 | −3,864 |
| a1.0-b0.6 | 2,202 | 2,390 | 2,288 | 1,422 | 1,403 |

The sign of every version's net result depends on the assumed pricing. In a1.0-b0.6 the candidates' average loss is about
255–260 USD (loss ÷ credit 2.3): large gaps through the stop. No conclusion here survives all four cells.

## 10. Entry reselection (frozen classes, v26 vs v25, descriptive)

| Class | Days | v25 net | v26 net | Δ | Stops v25 → v26 | 5-min v25 → v26 | Overshoot v25 → v26 |
|---|---|---|---|---|---|---|---|
| Contract change (same side and time) | 62 | −174 | −104 | +70 | 21 → 23 | 2 → 2 | 522 → 688 |
| Replacement entry, later time | 27 | 356 | 375 | +19 | 6 → 8 | 1 → 1 | 177 → 317 |
| Replacement entry, other side | 5 | −13 | 218 | +231 | 2 → 1 | 0 → 0 | 10 → 11 |
| Cancelled trade | 11 | 466 | 0 | −466 | 0 → 0 | 0 → 0 | 0 → 0 |
| No trade in both | 41 | 0 | 0 | 0 | — | — | — |

The 11 cancelled days were all v25 winners. The contract change alone is slightly positive in total but is −217 in
development and +287 in reference. These are descriptions after the fact, not causes, and no rule was searched from them.

**Attribution correction (POST-HOC EXPLORATORY):** the 43 days whose entry time, side or existence changed split into 8
no-feasible only, 16 no-feasible and wall score lost, 19 wall score lost only. The reasons overlap.

**v27's 14 removed afternoon days:** v26 made −18 USD on them (development −110 from 13 trades, reference +92 from 1), with
5 stops, 2 rapid stops and 240 gross overshoot.

**v28 exit change on v27's entries:** −124 USD. 51 take-profits stayed (6 earlier, −17); 27 stops stayed (2 earlier, +71);
1 take-profit became a stop (−178); 1 settlement unchanged.

## 11. Delta / VIX risk diagnostics (observational)

- All candidate entries have |short delta| > 0.10; median 0.156 against 0.091 (v25), distance 36 points against 51,
  distance ÷ expected move 0.49 against 0.69.
- **Within v26, delta and distance do not separate stopped from other trades** (0.158 vs 0.156; 0.49 vs 0.49). The credit
  rule keeps delta in a narrow range, so this is not evidence that delta does not matter.
- Short strike touched within the fixed diagnostic horizon: 25.5% of v26 entries against 14.3% of v25 entries.
- VIX groups, v26: low 8 trades (+208), medium 85 (+191), high 1 (+90). **LOW EVENT COUNT** outside medium; nothing is
  claimed by volatility regime.

Nothing here shows an economic advantage, a risk reduction, fill feasibility or the safety of delta above 0.10. No delta
ceiling, minimum distance or new credit band is proposed.

## 12. Lifecycle reach

Frozen E6 uses entry identity only. Entry / lifecycle changed days (combined): B vs A 105 / 105, C vs B 14 / 14, D vs C
0 / 9, C vs A, D vs A 105 / 105, versus v3 111 / 111.

## 13. Storage verification and output manifest

[output-manifest.json](output-manifest.json) lists SHA-256 and size of every Phase 2 and Phase 3 file in the repository and
under `sharedData`, and records that every file of the Phase 1 storage manifest was re-verified. **BACKUP NOT AVAILABLE.**

## 14. Order and provenance

`score.py`, `parity.py`, `run.py` and their tests (33 tests, 16/16 mutations) were frozen before any candidate economics
([pre-backtest-gate.json](pre-backtest-gate.json)) and are unchanged. `render.py` (presentation), `g2.py` (frozen G2
conditions applied to the trades) and `storage.py` were written afterwards. Track B was not written; its tip moved by
external commits, and E023 keeps the pinned `df5fb9b` identity.

## 15. Known limitations

- Model prices, not fills; commission 0 and 0.05 slippage are assumptions; the option pricing simulator has known limits.
- 146 already-exposed days shared by every study and arm; cumulative overfitting risk; v25 itself is UNVALIDATED.
- Frozen thresholds are development tolerances, not safety or significance boundaries; bootstrap intervals are descriptive.
- PCV2 reproduced on a subset; two excluded files not re-verified; Q9 UNVERIFIED; no cross-Track parity.
- Non-base cells checked without step traces; cells are not independent samples.
- The post-hoc items are labelled; small subgroups; observational diagnostics do not establish causes.
- BACKUP NOT AVAILABLE. A021 / A022 unchanged. Paper Trading DEFERRED.

## 16. Not done

No design, code, configuration or scoring change; no parameter search; no M022 / M024 / M025 work; no baseline adoption; no
closing commit; no push; no EXCLUDED or sealed data. **Waiting for review.**
