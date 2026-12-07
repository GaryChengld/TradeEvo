# E023 — Credit-based Strike Selection & Common Trading Foundation: Final Design Review, revision 2

- **Status: DESIGN revision 2 — DRAFT, final design revision, for review (2026-12-07).** Not frozen, not committed, not approved for
  implementation. Awaiting design freeze and a separate implementation authorization. No implementation, backtest, formal
  scoring, configuration or production-code change, baseline change, Track B change, Paper Trading, push or sealed-data access.
- **History kept unchanged:** revision 0 `experiments/E023-credit-based-strike-selection-common-trading-foundation.md` and
  revision 1 `experiments/E023-design-revision-1.md` (both untracked; not edited). Where revision 2 differs it governs.
- **Starting point:** HEAD `ef30f941a8437431f9fe5b59a46d52f8eb6e44b9` (accepted; local). **Baselines:** v3 Official; v25
  Development, **UNVALIDATED**. Candidates get new version IDs (proposed v26 = Arm B, v27 = Arm C, v28 = Arm D; none of v26–v28
  appears in the repository today; confirm at freeze).
- **Limitations in force:** BACKUP NOT AVAILABLE; v25 UNVALIDATED; cumulative overfitting risk; shared-data statistical
  dependence; option pricing simulator limitations; observational-diagnosis limitations; A021 / A022 unchanged; Paper Trading DEFERRED.
- **No claim that the Common Trading Foundation is unified across Tracks** is made. Cross-Track parity has **not** been shown.

## 1. Source authentication (four identities kept apart)

| Identity | Value | Status |
|---|---|---|
| **PCV2 Runtime Base Commit** (the repository HEAD recorded as the run's `software_revision`) | `29818ccc783a70adc26ddfc257af67dfc2200503` | VERIFIED (run manifest `20261206T060043Z-10646a66f5`, reproduction `20261206T060130Z-adbe32b54a`: same three output hashes) |
| **PCV2 Selection Code File Identity** | `unconstrained_selection.py` SHA-256 `a3334817c10c6d50…80d0` (recorded in the run manifest = file at Track B tip `df5fb9b9…`); the five companion files recorded in the manifest (`unconstrained_source`, `practical_selection`, `practical_source`, `phase1/pricing`, `run_mr013_market`) each equal the tip's file | VERIFIED by content hash |
| **Selection Code First Committed Revision** | `97b920915180cd5fc9d4618fc7ff4b63c99f5519` ("freeze PCV2 selection") | VERIFIED: the file does not exist at `29818cc` |
| **Pricer Revision** | `e3d817e652adf6fd55bff1ca8b357188e6ae7c1c` (2026-11-29; the run's `calculator.git_version`) | VERIFIED; ancestor of Track A `main` and the Track B tip |

- **Retained limitation:** at execution time the selection code was **not committed**; the frozen run was **not** executed from a
  clean commit containing all of its selection code. Its identity is bound by file SHA-256 and by the base commit, never described
  as a clean-commit run.
- **Byte-identical pricing classes** (10 files + `config/pricing-models.json`, same git blobs at `e3d817e6`, Track B tip and
  Track A `main`) prove **source identity only**. They do **not** prove identical run results.
- **UNVERIFIED and carried forward:** the parameter values actually used at run time on each side; the spread-valuation path
  (Track B harness through `ZeroDteOptionPricer` vs Track A `SpreadPricer` / `ResolvedPricer`); the mapping between Track A's
  5-minute step (candles delayed 5 minutes) and Track B's available-at second (+10 seconds capture delay). No cross-Track parity is
  claimed; it is a test planned in §15.
- No Track B economic result was read; the run's `selection-freeze.json` and manifest were opened for hashes and revision only.

## 2. Evaluation framework (Q10): four independent evaluations

**G1 Research Integrity; G2 Practical Trading Suitability; G3 Risk Acceptability; G4 Historical Economic Advantage.** They are
reported as four separate results and are **never combined into one score**. Arm B is the **only pre-registered primary
candidate** and is not replaced because of any result. Arms C and D are staged common-foundation studies. A substantive G1 failure
stops everything (§3); G2, G3 and G4 do not compensate for one another.

## 3. G1 — Research Integrity (all checks must pass)

A substantive failure is **INVALID / STOP**: no formal economic scoring continues, nothing is read past the failing stage.

| Check | Pass condition |
|---|---|
| Frozen Input Provenance | 148 raw-file names in range, overall hash `90076494…efdbb2`, 146-day list hash (data-exposure registry) re-verified; no file after 2026-11-24 opened; code bound by commit or, if uncommitted, by file SHA-256 (disclosed) |
| Configuration Integrity | each arm's configuration hashed and recorded before the run; v3 / v25 files unchanged (v25 base `fa806d31…5b4a`, v3 base `7051c913…e6913`, plus the cell files in the dual-baseline registry) |
| Legacy Regression | with the new code present and the new keys absent, v3 and v25 (all four cells) reproduce their archived results byte-for-byte; `DELTA` selection unchanged |
| Complete Strike Search | every strike of the §11 universe is valued for every decision; evaluated count = universe size − structural exclusions; no early exit |
| Deterministic Selection | identical inputs give identical selection and status on repeated runs; tie-break per §10 |
| Causal Data Availability | every input of a decision was available at that step (candle delay respected); no future data |
| Pricing and Cost Accounting | slippage deducted once at entry and once at exit, per spread; commission once, outside triggers; `a` applied once (§9); P&L identity `(C − D_fill)·100 − commission` holds for every trade |
| Gamma Wall Evaluation | wall facts use the actually selected strike; a side with no `FEASIBLE` contract has the wall fact absent and the rule UNKNOWN → NO_MATCH, recorded |
| Direction Selection | direction chosen from scores before the contract; no fallback direction anywhere (a side without a contract never causes the other to be taken) |
| Entry / Exit Semantics | window inclusive 10:00–12:00 (Arms C, D) / v25 window (Arm B); exit trigger equality cases at exact boundaries behave as §9; priority, `TIME_LATE`, settlement as §9 |
| Daily Entry Limit | at most 1 entry per day in every arm |

- **PCV2 Historical Reproduction** (PCV2 costs, PCV2 status logic) and the **Proposed Common Selection Semantics** (common cost,
  full-universe status logic) are verified **separately**. Approved semantic differences (IR-1: status derivation; cost 0.05 vs
  0.025; window) are **not** regressions; any other difference is.

## 4. G2 — Practical Trading Suitability

**Pass conditions** (all must hold; each is a property of every entered trade):
1. Adjusted Entry Credit in **[1.00, 1.20]** inclusive, unrounded — **compliance 100%** (any entered trade outside is a G1/G2 failure).
2. Target 1.10; width 10; grid 5; strictly OTM; no fixed delta ceiling; no fixed minimum distance; at most 1 entry per day.
3. Entry times: Arm B keeps v25's (10:00–15:00 window); Arms C / D 10:00 ≤ t ≤ 12:00 inclusive.
4. Delta > 0.10 is allowed; **no** new delta limit is introduced or implied.

**Reported (diagnostics; no minimum success-rate gate this round):** credit distribution; distance of the selected credit from
1.10; feasible construction rate; unavailable (`MISSING_MARKET_DATA`) rate; `SUPPORTED_NO_FEASIBLE_SPREAD` rate;
`INCOMPLETE_SEARCH` and `INVALID_PRICING` rates (each with reason codes); and by VIX group (< 15, 15–< 25, ≥ 25 — Q11): delta,
short-strike distance, distance / expected move, entry credit. Not trading when no qualifying contract exists is permitted and
is not a failure. G2 does not claim any economic advantage.

## 5. G3 — Risk Acceptability (Arm B vs Arm A, primary = Base Combined)

Pre-registered **development risk tolerances** (10%, 5 pp, 2 pp are pre-specified research tolerances for this study, **not**
validated safety boundaries). Base = pricing cell a1.0-b1.0; Combined = 146 valid days. "Baseline" = Arm A.

| ID | Metric (non-negative) | Condition |
|---|---|---|
| R1 | Maximum Drawdown (USD): the largest drop of cumulative daily net P&L from its running peak, series in date order over the 146 days (no-trade days 0), start equity 0 | `B ≤ 1.10 × A` |
| R2 | Gross Overshoot per Valid Day (USD): total gross stop overshoot ÷ 146 | `B ≤ 1.10 × A` |
| R3 | Gross Overshoot per Stop (USD): total gross overshoot ÷ number of stops | `B ≤ 1.10 × A` |
| R4 | Worst Single Loss Magnitude (USD): `max(0, −min trade net P&L)` | `B ≤ 1.10 × A` |
| R5 | Worst 10 Loss Magnitude (USD): sum of the magnitudes of the ≤ 10 largest losing trades | `B ≤ 1.10 × A` |
| R6 | Stop Rate = stops ÷ **all entered trades** | `B − A ≤ 5 percentage points` |
| R7 | 5-minute Rapid Stop Rate = stops with hold ≤ 5 min ÷ all entered trades | `B − A ≤ 2 pp` |
| R8 | 10-minute Rapid Stop Rate = stops with hold ≤ 10 min ÷ all entered trades | `B − A ≤ 2 pp` |

- **All of R1–R8 met → RISK ACCEPTABLE. Any exceeded → RISK CONCERN.** The verdict uses Base Combined.
- Gross overshoot = `max(0, (exit fill − 0.05) − stopLossMultiple·entry fill) × 100` (the M021 definition; under Arm D the
  trigger basis is `D`, so overshoot = `max(0, D_fill − 2.00·C) × 100` — the two bases are stated in the report).
- **Zero baseline:** a percent of zero is never computed. When `A = 0` for a non-negative metric, the allowed upper limit is
  **0** (`B ≤ 0 + tolerance`).
- **No denominator:** R3 with no stops in an arm → `N/A`; a candidate with no stops → **NO STOP EVENTS** (not a deterioration, no
  mean fabricated); a baseline without stops while the candidate has stops → R3 `NOT COMPARABLE`, disclosed, and the verdict is
  then stated as "RISK ACCEPTABLE / CONCERN on the remaining metrics, R3 not comparable". R6–R8 need ≥ 1 entered trade in each arm;
  otherwise `N/A`.
- **Low event counts:** the number of trades, stops and losing trades is printed beside every metric; with too few events the
  verdict is annotated **LOW EVENT COUNT** and risk is **not** described as validated.
- **Always reported (not used to hide anything):** the same R1–R8 for Development, Reference, and **all four pricing cells**
  (combined and by period); any cell or period with deterioration is disclosed on its own, and a Base pass never masks it.
- **Also reported:** risk in **USD** and **normalized by the actual entry credit** (`× 100 ·C`: loss magnitude ÷ credit,
  overshoot ÷ credit); rapid stops as a **share of all stops** (descriptive); fixed-window adverse movement and holding-window
  risk with the **existing diagnostic definitions** (no new market-path threshold).

## 6. G4 — Historical Economic Advantage (Arm B vs Arm A primary; Arm B vs Arm O secondary)

Paired by day over the 146 valid days (no-trade day = 0), unrounded values. Base cell unless stated.

| ID | Condition |
|---|---|
| E1 Combined Improvement | Base Combined paired net P&L (B − A) **> 0** |
| E2 Material Improvement | Base Combined paired improvement **≥ 2 USD per valid day** (146 days → **≥ 292 USD**) |
| E3 Period Consistency | Development (95) paired difference > 0 **and** Reference (51) paired difference > 0 |
| E4 Pricing Robustness | Combined paired difference > 0 in **≥ 3 of the 4** pricing cells, **Base included**; each cell pairs B with A in the same cell |
| E5 Trade Frequency | candidate trade count in `[ceil(0.8·N_A), floor(1.2·N_A)]` (illustration from M021's published count: N_A = 105 → [84, 126]; actual N_A read from the frozen Arm A archive) |
| E6 Decision Reach | Combined changed days ≥ 10, Development changed days ≥ 3, Reference changed days ≥ 3 — judged in the **outcome-free coverage stage** |
| E7 Concentration | after removing the single day with the largest positive paired contribution, the Combined paired difference is still **> 0** (unrounded) |

- **Changed day (frozen, outcome-free):** a day on which the entry identity (side, short strike, long strike, entry time) or the
  no-trade status differs between the two arms being compared. For comparisons in which only the exit policy differs (D vs C), a
  changed day is one whose lifecycle event or time differs (no P&L is read); the formal E6 test is for B vs A (primary).
- **Labels:** E1–E5 and E7 all met **and** E6 met → **HISTORICAL ECONOMIC ADVANTAGE**. E1 met but any other economic condition
  not met → **MIXED ECONOMIC EVIDENCE**. E1 not met → **NO HISTORICAL ECONOMIC ADVANTAGE**. E6 not met → **INSUFFICIENT REACH**,
  marked independently and **never reassessed from returns**.
- **Uncertainty:** the existing five-session circular block bootstrap on the paired daily difference (inherited seed) is
  reported; the interval is **descriptive**, not a new significance gate.
- **Unresolved or un-valuable days** are never counted as zero. If a day in either arm is `UNRESOLVED` or has no computable P&L
  in a cell, that day is listed and the cell's E-tests are reported on complete-case days **and** flagged
  `INDETERMINATE (UNRESOLVED POSITIONS)`; no label of ADVANTAGE is issued while a Base day is indeterminate (Q18, PROPOSED).
- A historical economic advantage is **not** independent validation. A021 / A022 unchanged.

## 7. Arms and comparisons

| Arm | Content |
|---|---|
| O | v3 Official, unchanged |
| A | v25 Development, unchanged |
| **B** | A + Credit-based selection only (primary candidate); v25 window, scoring, exits, costs |
| C | B + entry window 10:00–12:00 inclusive |
| D | C + Common Exit Policy (take-profit 70%, stop 100% loss, both on `D`, latest exit 15:45) — a complete exit-policy change |

Reports: **B vs A; C vs B; D vs C; C vs A; D vs A; B / C / D vs O**, each with the G2–G4 metrics above (adjacent and cumulative).
The pre-registered verdicts are those of **B vs A** (and secondary B vs O economics). C and D are **not cancelled** if B fails
G3 or G4: they serve the separate practical-suitability purpose; but **any G1 failure stops all arms**. No sensitivity or
secondary comparison is promoted after the fact to a primary result; no additional parameter search is run.

## 8. Research interpretation

Final output states four results separately: **PRACTICAL TRADING SUITABILITY** (G2, pass / fail), **RISK ACCEPTABILITY** (G3:
ACCEPTABLE / CONCERN), **HISTORICAL ECONOMIC EVIDENCE** (G4 label), **DECISION REACH** (E6: met / INSUFFICIENT REACH).
If an arm has G1 pass, G2 pass and RISK ACCEPTABLE but **no** historical economic advantage, it may be **proposed** as an
**EXPERIMENTAL COMMON FOUNDATION**. That is **not** "Development Baseline adopted" and **not** a "validated trading strategy";
any later Development Baseline adoption needs a separate review. Until then v25 stays **DEVELOPMENT BASELINE — UNVALIDATED**.

## 9. Pricing and execution definitions (Q1, Q2, Q4, Q14)

| Symbol | Meaning (per whole spread, option points) |
|---|---|
| `G` | Gross Spread Credit = model value of the 10-wide spread = short-leg price − long-leg price at the evaluation step (in the Track A engine `Candidate.price()`) |
| `a` | volatility pricing-scenario entry multiplier (`PriceScenario.entryMultiplier`); Baseline cell a = 1.0 |
| `b` | scenario mark multiplier on the time value; applies to `M`, never to `G` |
| `C` | Adjusted Entry Credit = `min(width, a·G) − 0.05` (existing `entryFill`); `C` is the entry fill and is used in every ratio |
| `M` | current model spread mark (after `b` where a cell uses it) |
| `D` | Adjusted Exit Debit = `M + 0.05`; the exit fill is `max(0, D)` |
| Commission | `commission` parameter, dollars per leg-fill, 4 fills per round trip, **outside all triggers**; **primary research scenario = 0** |

- **Commission = 0** is a research assumption consistent with the old Track A simulation: verified in the committed `v25-a1.0-b1.0.json`
  (`commission` 0, `slippage` 0.05, `priceScenario` none in the base cell) and in the v3 base configuration. It is **not** a statement of
  real trading cost. The independent fee parameter and accounting remain; **no** fee-sensitivity search is added (a descriptive
  `Net − $2·trades` line, as arithmetic only, may be shown).
- **`a` applied once:** the *selection* is performed on Baseline values (`a = 1`, `C = G − 0.05`, so the band test uses `G − 0.05`).
  The chosen identity is then valued in each cell: fill `min(width, a·G) − 0.05`. `a` is **not** applied again to a quantity already
  scaled and is never part of the selection in non-Baseline cells; the band is **not** re-tested in those cells (a cell with
  `a < 1` has `C < 1.00` by design and is reported as such).
- **Triggers (Arm D):** take-profit `D ≤ 0.30·C`; stop `D ≥ 2.00·C`; both inclusive; commission not in the ratio. `C = 1.10`: TP
  `D ≤ 0.33` (`M ≤ 0.28`), stop `D ≥ 2.20` (`M ≥ 2.15`). The fill is the actual valid simulated value at the first evaluating
  step where the trigger holds (overshoot kept), never the theoretical price.
- **Order and missing data** as in revision 1 §2: after 15:45 TIME (`TIME_LATE`); stop; take-profit; CLOSE rules (v3 / v25 have none);
  TIME at ≥ 15:45. A missing / invalid mark holds. No valid quote at 15:45 → **not** reported as timely; no synthetic price. No
  valid mark to the close and a later candle exists → `SETTLED_AT_CLOSE` at intrinsic (expiration settlement, own count, never
  "on-time exit"); no later candle → `UNRESOLVED` (no payoff, never zero).
- v3 / v25 historical exits are preserved when `exitTriggerBasis` is absent (`MARK`).

## 10. Numerical tolerances (Q15) — units registered separately

| Domain | Unit | Absolute tolerance | Used for |
|---|---|---|---|
| Price | option points | **1e-12** | credit-selection tie-break; exit-trigger equality |
| Dollar | USD | **1e-6** | G3 / G4 dollar comparisons (`>`, `≥`, `≤`) |
| Rates | exact rational (integer counts) | none (exact cross-multiplication) | R6–R8, E5 |

- **Deterministic comparison functions (price domain):**
  `tie(x, best) := x − best ≤ 1e-12` (deviations measured against the **minimum** deviation, as PCV2);
  `tpHit(D, C) := D − 0.30·C ≤ 1e-12`; `stopHit(D, C) := D − 2.00·C ≥ −1e-12`. The tolerance enters only inside these three
  functions.
- **The tolerance never widens the credit band.** The band test is exact on the unrounded credit: `1.00 ≤ C ≤ 1.20`, no `±1e-12`.
  The price tolerance is **never** used for dollar results; dollar comparisons use the USD tolerance (strict `>` requires
  `> +1e-6`; `≥ T` is satisfied at `≥ T − 1e-6`; `≤` limits allow `+1e-6`). Neither tolerance is applied to counts or rates.
- Tie-break order after the tolerance: farther OTM, then ascending short strike, then ascending long strike.

## 11. Selection construction and status (Q5, Q6, Q16; IR-1 retained)

**Universe (exact PCV2 formula, `Decimal(str(spot))` / Java `BigDecimal.valueOf`):**
PUT first short `(ceil(spot/5) − 1)·5`; CALL `(floor(spot/5) + 1)·5` (aligned spot → ∓5 / ±5). Legacy Outer Anchor (boundary
only, not a distance floor): PUT `floor((spot − 30)/5)·5`, CALL `ceil((spot + 30)/5)·5`; Outer Offset 500 → outer end
`anchor ∓ 500` inclusive; shorts ≤ 0 dropped; long = short ∓ 10.

**Per-strike classes:**
- `STRUCTURALLY_INELIGIBLE`: short ≤ 0 or long ≤ 0 (proven non-candidate by definition; counted, not valued).
- `UNRESOLVED_QUOTE`: price absent, non-finite or a pricer exception (the value is **unknown**).
- `RESOLVED_NOT_IN_BAND`: finite price whose adjusted credit is outside [1.00, 1.20], including `≤ 0` or `≥ width`.
- `RESOLVED_IN_BAND`: finite, valid (`0 < C < width`), `1.00 ≤ C ≤ 1.20`.

**Decision procedure (ordered; each decision gets exactly one status and one reason code):**

| Step | Test | Result |
|---|---|---|
| 1 | spot, VIX or time input missing / invalid / stale | `MISSING_MARKET_DATA` (MD1 spot, MD2 VIX, MD3 time or age) |
| 2 | after structural exclusion no strike remains | `INVALID_PRICING` IP1 |
| 3 | every remaining strike is `UNRESOLVED_QUOTE`, or the pricer failed for the whole decision | `INVALID_PRICING` IP2 / IP3 |
| 4 | ≥ 1 `UNRESOLVED_QUOTE` and **no** `RESOLVED_IN_BAND` | `INCOMPLETE_SEARCH` **IC1** |
| 5 | ≥ 1 `UNRESOLVED_QUOTE` **and** ≥ 1 `RESOLVED_IN_BAND` | `INCOMPLETE_SEARCH` **IC2** — the best known candidate (per §10 order) is **recorded as provisional**; **entry on that side is prohibited** |
| 6 | no `UNRESOLVED_QUOTE`, ≥ 1 `RESOLVED_IN_BAND` | `FEASIBLE` (the winner is proven best over the complete universe) |
| 7 | no `UNRESOLVED_QUOTE`, no `RESOLVED_IN_BAND`, and the outer-end strike's adjusted credit `> 1.20` | `INCOMPLETE_SEARCH` **IC3** (the universe ends while credit is still above the band; a better strike beyond cannot be excluded) |
| 8 | no `UNRESOLVED_QUOTE`, no `RESOLVED_IN_BAND`, outer-end credit `≤ 1.20` | `SUPPORTED_NO_FEASIBLE_SPREAD` NF1 (proved none in the registered universe) |

- **IC2 complete condition:** an in-band candidate exists **and** at least one strike of the universe is unresolved. Without a
  monotonicity assumption the unresolved strike might be in band and closer to 1.10, so the candidate's correctness cannot be
  proven. Result: `INCOMPLETE_SEARCH`; provisional candidate recorded (diagnostic only); no entry; evaluation continues next step.
- Unresolved quotes are **never** treated as out of band; nothing assumes price falls with distance; "supported no-feasible" is
  relative to the registered universe, as in PCV2.
- **IR-1 (intentional, registered):** PCV2 derives its no-eligible status from a monotonic-decline test on the legacy ≥ 30-point
  grid. E023 uses the table above. **PCV2 Historical Reproduction** is verified under PCV2 costs and PCV2 status logic; the
  mapping `CONSTRUCTED → FEASIBLE`, `NO_ELIGIBLE_PRACTICAL_SPREAD → SUPPORTED_NO_FEASIBLE_SPREAD`, `unavailable_market_input →
  MISSING_MARKET_DATA`, `invalid_calculated_quote → INVALID_PRICING`, `search_bound_or_invalid_tail → INCOMPLETE_SEARCH` or
  reclassified by the table; each status disagreement is **listed and attributed to IR-1**, not forced to match. Selected-strike
  parity on `FEASIBLE` decisions under identical inputs is required.

## 12. Configuration compatibility (Q17)

- `strikeSelection` absent or `DELTA` → today's behavior; **no new field required**; `shortDelta` keeps its meaning (parser default
  0.10 unchanged for old configs).
- `strikeSelection = CREDIT` requires `targetCredit` 1.10, `creditBandLow` 1.00, `creditBandHigh` 1.20 (validated: low ≤ target ≤
  high, positive, width-consistent). **Any explicitly present `shortDelta` key in a `CREDIT` configuration is rejected** with a
  clear error (credit-first has no delta ceiling). Presence is judged on the raw settings node (`has("shortDelta")`), **not** on the
  parsed record, whose historical default 0.10 is ignored in `CREDIT` mode and never applied as `Delta ≤ 0.10`.
  A `CREDIT` configuration with no `shortDelta` key loads normally. Consequence for planning: Arm B / C / D configurations
  derived from v25 **must drop** `"shortDelta": 0.1` (the key is explicit in v25 files); this is a configuration difference of
  the new version IDs, recorded in each file's description.
- `exitTriggerBasis` = `MARK` (default) | `ADJUSTED_DEBIT` (Arm D); unknown keys rejected; strict validation preserved. No change to
  `tradeevo-core`.

## 13. Decision table — Q1–Q17

Status: **RESOLVED** (decided by the user); **PROPOSED** (final recommendation in this revision; awaiting your approval at
freeze); **UNRESOLVED** (cannot be settled by this design). Nothing PROPOSED / UNRESOLVED is treated as approved.

| # | Original question | Decision and definition | Status | Why open / note |
|---|---|---|---|---|
| Q1 | Common entry slippage | 0.05 per whole spread, entry and exit; Track B 0.025 kept historically; PCV2 reproduction uses PCV2 costs (§9) | RESOLVED | — |
| Q2 | Target quantity | Adjusted Entry Credit `C = min(width, a·G) − 0.05`; selection on Baseline `a = 1`; `a` applied once (§9) | RESOLVED | — |
| Q3 | Entry-window end | 10:00 ≤ t ≤ 12:00 inclusive, 25 points (§4, Arms C / D) | RESOLVED | Differs from Track B's `[10:00, 12:00)` |
| Q4 | Trigger basis / equality | `D = M + 0.05`; TP `D ≤ 0.30C`; stop `D ≥ 2.00C`; inclusive (§9) | RESOLVED | — |
| Q5 | Outer search boundary | exact PCV2 construction (§11) | RESOLVED | — |
| Q6 | Status taxonomy | four statuses + reason codes MD1–3, IP1–3, IC1–3, NF1 and the §11 procedure | PROPOSED (final) | the reason codes and ordering are my specification of the user's approved taxonomy |
| Q7 | Selection under pricing cells | select once on Baseline; revalue the frozen identity in a0.6-b0.6, a0.6-b1.0, a1.0-b0.6; re-selection = separately labelled "independent selection scenario", none planned | PROPOSED (final) | keeps v3 / v25's cross-cell identity semantics |
| Q8 | Unresolved / missing exit data | Track A engine semantics for E023 (hold; `TIME_LATE`; `SETTLED_AT_CLOSE`; `UNRESOLVED` no payoff, never zero), counted separately; Track B's null-with-bounds stays Track B's; cross-Track comparisons show both treatments (§9) | PROPOSED (final) | needs your approval; no result-driven choice |
| Q9 | Entry clock | Track A: 5-minute step, information available at the step (user). Cross-Track clock mapping (+10 s) | Track A RESOLVED; cross-Track **UNRESOLVED / UNVERIFIED** | Track B's clock is not executed here; parity test uses identical injected inputs; no cross-Track clock claim |
| Q10 | Numeric criteria; Arm D | G1–G4 framework, R1–R8, E1–E7 (§§2–8); Arm D formal | RESOLVED (user numbers) + sub-items Q18–Q22 PROPOSED | — |
| Q11 | VIX groups | VIX < 15 / 15–< 25 / ≥ 25 (existing Track B grouping; M021 had none); new groups only if frozen in advance | PROPOSED (final) | the user asked for existing groups; Track A has no earlier grouping on record |
| Q12 | Common valid-day set | Track A's 146 days (= intersection with Track B's 148); the two extra days (2026-04-01, 04-02) listed as Track-B-only / unavailable for Track A | PROPOSED (final) | confirm Track B's 148 contains the 146 at the freeze |
| Q13 | Long-leg delta | recorded as a diagnostic with the same inputs as the short leg; never a gate | RESOLVED | — |
| Q14 | Commission | primary scenario 0; independent parameter and accounting retained; outside triggers; no sensitivity search (§9) | RESOLVED | research assumption, not a real-cost claim |
| Q15 | Numerical tolerance | 1e-12 option points for selection tie-break and exit-equality; USD and rate tolerances registered separately; band never widened (§10) | RESOLVED | — |
| Q16 | Incomplete search | candidate + unresolved quotes → `INCOMPLETE_SEARCH` (IC2), provisional recorded, no entry; full conditions §11 | RESOLVED | — |
| Q17 | Config conflict | explicit `shortDelta` in `CREDIT` rejected; legacy `DELTA` configs unchanged; parser default not applied in `CREDIT` (§12) | RESOLVED | — |
| Q18 | Unresolved / uncomputable paired days | complete-case reporting plus `INDETERMINATE (UNRESOLVED POSITIONS)` flag; no ADVANTAGE label while a Base day is indeterminate | PROPOSED | new in rev 2 |
| Q19 | "Changed day" for exit-only comparisons | lifecycle event or time differs, no P&L read; formal E6 on B vs A | PROPOSED | new in rev 2 |
| Q20 | Dollar tolerance | 1e-6 USD (§10) | PROPOSED | new in rev 2 |
| Q21 | Drawdown definition | peak-to-trough of cumulative daily net P&L, 146 dates in order, start 0 (§5) | PROPOSED | new in rev 2 |
| Q22 | Low event counts | print counts; annotate LOW EVENT COUNT; no "validated" claim (§5) | PROPOSED | user-stated principle; the wording is mine |

**Still not claimed:** unified Common Trading Foundation across Tracks; cross-Track parity; unverified run parameters,
valuation path and clock mapping stay UNVERIFIED.

## 14. Candidate configuration plan (no file is created now)

| Version (proposed) | Arm | Differs from v25 (all other keys identical) |
|---|---|---|
| v3 / v25 | O / A | unchanged; existing files and hashes |
| v26 | B | add `strikeSelection` CREDIT, `targetCredit` 1.10, `creditBandLow` 1.00, `creditBandHigh` 1.20; **remove** `shortDelta` |
| v27 | C | v26 + `entryEnd` 12:00 (`entryStart` 10:00 unchanged) |
| v28 | D | v27 + `takeProfitFraction` 0.30 + `exitTriggerBasis` `ADJUSTED_DEBIT` (`stopLossMultiple` 2.0, `exitBy` 15:45, `slippage` 0.05, `commission` 0 unchanged) |

Each has four pricing-cell files (a1.0-b1.0, a0.6-b0.6, a0.6-b1.0, a1.0-b0.6): 12 new files; every file hashed and recorded
before any run. Descriptions state the exact differences.

## 15. Implementation scope, tests and parity plan (not authorized)

- **Scope:** `tradeevo-app` only (`OdteSettings`, `StrikeSelector` `CREDIT` branch returning the existing `Candidate` plus a
  selection record in the facts map, `Evaluator.exit` basis branch). **Not** `tradeevo-core`; **not** `BacktestReplay` fills,
  scoring code or entry order; no change to v3 / v25 results.
- **First-priority verification (before any formal run):** Legacy `DELTA` regression; v3 / v25 four-cell regression; credit
  search completeness (including a non-monotonic credit curve); CALL / PUT symmetry; Gamma Wall fact missing; direction selection
  (no fallback; unfillable winning side → no entry this step, next step continues); configuration conflict (explicit
  `shortDelta` rejected, absent accepted, legacy default untouched); cost accounting (slippage once each side per spread,
  commission once, `a` once); inclusive trigger boundary at `D = 0.33` / `2.20` for `C = 1.10` and the neighbours ±1e-9; missing
  exit data (hold, `TIME_LATE`, `SETTLED_AT_CLOSE`, `UNRESOLVED`); status and reason codes each reachable (IC2 included); band
  boundary 1.00 / 1.20 exact with no tolerance widening; strictly OTM boundary; deterministic tie-break.
- **Gamma Wall / direction:** if a side has no contract its wall rule scores 0 and the existing scoring may then yield a different
  winning side — that is natural scoring, recorded and reported; **no fallback direction is added**.
- **Phases (each separately approved):** P0 freeze revision 2 and authorize implementation; P1 test vectors and a Python reference
  oracle (no production code); P2 TDD of settings, selector, exit basis; P3 regression and PCV2 parity; P4 formal runs of Arms
  A–D under the Standard Research Execution Protocol (Arms O and A reuse archived runs where hashes match); P5 coverage stage
  (E6 changed days, outcome-free) before any economic read; P6 analysis and review.
- **Cross-Track plan:** (i) historical reproduction of the frozen PCV2 selection from the archived market inputs under PCV2
  costs (selected strikes, adjusted credit, status, with IR-1 differences listed); (ii) common-cost comparison with identical
  injected inputs, parameter values, universe and costs; (iii) separate checks of the valuation path and of the 5-minute vs
  +10-second clock mapping; each item stays UNVERIFIED until its test has run.

## 16. Known limitations

Model prices, not fills; commission 0 is a research assumption; the 146 days are reused by every study and arms share them
(dependence, overfitting; v25 was chosen after viewing E022); no forward validation; BACKUP NOT AVAILABLE; the frozen PCV2 run
used uncommitted selection code (file-hash identity); cross-Track parity unverified; the 10% / 5 pp / 2 pp tolerances and the
E-thresholds are pre-specified development values, not validated safety or significance boundaries; removing the delta
ceiling is a research condition; Arm D changes the trigger basis, so D vs C is a policy change, not a take-profit tweak;
increments are conditional version differences; observational diagnostics do not establish causes; small subgroups.

## 17. Not authorized

Implementation; backtest or run of any arm; formal scoring; production code or configuration changes; Development Baseline
upgrade or rollback; Track B changes; M022 / M024 work; Paper Trading; parameter search; commit; push; sealed data. Revision 2
waits for the final design freeze and a separate implementation authorization.
