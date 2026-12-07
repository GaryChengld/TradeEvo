# E023 (proposed ID) — Credit-based Strike Selection & Common Trading Foundation: Research Design revision 0

- **Status: DRAFT, DESIGN revision 0, for review (2026-12-07).** Not frozen, not approved. No implementation, no run, no
  backtest, no formal scoring, no engine or Shared Core change, no read of any candidate economic result. The experiment ID
  `E023` is a proposal; it is not entered in the research index until the user approves it.
- **Starting point:** repository HEAD `8052133c1516b37ba7e9acd73b609283231534ba` (pushed), plus the local text-only
  management commit `ef30f941a8437431f9fe5b59a46d52f8eb6e44b9` (priorities; not pushed).
- **Baselines (configurations untouched):** Official Baseline **v3**; Development Baseline **v25 (ADD ±500) — UNVALIDATED**.
  v25 is the primary research reference; the cumulative comparison against v3 is kept. Any candidate gets a new version ID.
- **Standing limitations (carried into every record):** BACKUP NOT AVAILABLE; v25 UNVALIDATED; cumulative overfitting risk
  (the 146 valid days have been used by E003–E022 and M021); shared-data statistical dependence; option pricing simulator
  limitations (model prices, not fills); observational-diagnosis limitations; Paper Trading DEFERRED; A021 / A022 unchanged.
- **Data:** only the existing open range 2026-04-01..2026-11-24 (148 raw files; Track A 146 valid days, development 95,
  reference 51). No sealed data (after 2026-11-24), no new data source, no new quotes, no raw-data change.

## 1. Research objective

The primary aim is **not** to raise historical return. It is to make Track A's contract selection and trading conditions
closer to how the user actually trades (credit-first, not delta-first), and to define a trading foundation that Track A and
Track B can both use. Sharing the foundation does not require the same entry logic.

| Shared (proposed, after separate approval of each Track) | Kept independent per Track |
|---|---|
| Contract construction; entry credit target; spread width; entry window; execution policy; option pricing simulator; transaction cost assumptions; trading calendar; common performance metrics | Entry strategy; direction selection; market-risk assessment; strategy rules; experiments; analyses; development decisions |

**No claim that a common foundation exists** is made until both Tracks have separately completed their own research on it.
This design changes nothing in Track B.

## 2. Actual trading requirements (user, 2026-12-07)

- Credit-first. At low VIX the user accepts a somewhat larger delta so that a 10-point-wide spread collects about 1.10; at
  high VIX the selection naturally ends further out. The delta limit must not force a premium that is too low.
- Phase 1 adds **no** fixed delta ceiling, no dynamic delta ceiling, no VIX-to-delta table and no fixed minimum short-strike
  distance. This is a research condition; it does **not** show that having no delta ceiling is safe. Delta is still computed
  and recorded as a risk diagnostic.

## 3. Current conditions (verified read-only)

### 3.1 Track A (v3 / v25)

Sources: `strategies/odte-spx-credit-spread/odte-spx-credit-spread.json` (v3 base hash `7051c913…e6913`; v25 files in
`dual-baseline-registry.md`), `tradeevo-app/src/main/java/com/tradeevo/strategies/odtespx/{StrikeSelector,Evaluator,
BacktestReplay,ScoreEntryPolicy,PriceScenario,OdteSettings}.java`.

- Selection (`StrikeSelector.select`): from one grid step beyond spot, walk outward in `strikeStep` 5 and take the **first**
  strike whose model |delta| ≤ `shortDelta` 0.10; long leg = short ± `width` 10. At most `MAX_STEPS` = 200 steps. Empty if no
  strike qualifies, if the long strike ≤ 0, or if the spread price is not finite or outside [0, width]. The search stops at the
  first delta-qualifying strike and never scans further.
- Both sides are priced on every 5-minute step **before** scoring (`Evaluator.evaluate`). The candidate's short strike feeds the
  facts `callShortStrike`/`callCredit`/`callShortAboveWall` (`short ≥ callWall`) and the put equivalents. The rules
  `call-short-above-wall` and `put-short-below-wall` (2 points each) therefore depend on the **selected strike**.
- Entry (`Evaluator.entry`): checks, in order, entry window, daily cap (`maxEntriesPerDay` 1), data error, required data,
  failed gates, then `ScoreEntryPolicy.choose` (side with score ≥ `scoreThreshold` 5; tie → no trade; **direction is chosen from
  scores before the candidate is looked at**). If the chosen side has no candidate, or `price − slippage ≤ 0`, the step is
  `NO_TRADE: INVALID_PRICE` and the loop continues on the next step. There is no fallback to the other direction.
- Settings (v3 = v25 except the two ADD rules): `entryStart` 10:00, `entryEnd` 15:00 (a step at 15:00 is allowed), `exitBy`
  15:45, `stepMinutes` 5, `takeProfitFraction` 0.25, `stopLossMultiple` 2.0, `slippage` 0.05 per fill, `commission` 0
  (4 fills round trip), `minCredit` 0.75 (`enforceMinCredit` false → warning only).
- Fill: entry fill = `min(width, a·price) − slippage` (`PriceScenario`); exit fill = `max(0, mark + slippage)`.
  **Triggers use the model mark, not the slipped debit:** stop when `mark ≥ entryFill · stopLossMultiple` (inclusive);
  take-profit when `mark ≤ entryFill · takeProfitFraction` (inclusive); then CLOSE rules; then `TIME` at `exitBy`. A position with
  no usable price holds (`INVALID_PRICE`); one still open at the close settles at intrinsic from the last candle
  (`SETTLED_AT_CLOSE`), or is `UNRESOLVED` if no later candle exists.
- Pricing scenarios (E004/E022): `a` scales the entry credit, `b` scales the mark's time value; four cells a1.0-b1.0 (base),
  a0.6-b0.6, a0.6-b1.0, a1.0-b0.6. Today strike **identity is independent of the cell** (delta-based, not credit-based).
- Pricing model: Black-Scholes family (`ZeroDteOptionPricer`); the strategy class requires it because selection needs deltas.

### 3.2 Track B (PCV2)

Branch `track-b/initialize-market-research`, read-only, tip `df5fb9b9daa658ffc5dbd18df80eedd935d07cd2` (local equals
`origin/`). Not modified, not merged; its `AGENTS.md` (`market-research/AGENTS.md`) untouched.

- Configuration `pcv2.json`: SPXW 0DTE, PUT and CALL, width 10, strike grid 5, `minimum_distance` null, `strict_otm` true,
  target 1.10, band [1.00, 1.20], `legacy_outer_anchor_distance` 30, `outer_offset_points` 500, entry window
  [36000, 43200] s (10:00–12:00), core end 39600 (11:00), policy `credit70-stop100-deadline1500`, pricing clock "0".
- Selection (`unconstrained_selection.otm_grid`, `practical_selection.choose`): candidate shorts from the first strictly OTM
  grid strike (PUT `ceil(spot/5)−1`, CALL `floor(spot/5)+1`, exact `Decimal(str(spot))`) out to the legacy 30-point anchor ± 500
  points; strikes ≤ 0 dropped; long ≤ 0 never valued. A candidate is valid when `is_executable`: finite vix/spot/strikes/credit,
  min(short,long) > 0, and 0 < adjusted credit < width. Among **valid, in-band** candidates pick the one closest to 1.10 with
  tolerance `1e-12`; ties → farther OTM, then ascending short, then ascending long. Band comparison uses the unrounded credit,
  inclusive. Out-of-band candidates are never selected.
- Adjusted credit (`phase1/scan.py`): `bounded(raw · entry_factor − slippage_points, width)`; Baseline factor 1.0, slippage
  0.025; Conservative 0.8 / 1.2 and 0.05; round-trip fee $2 / $4 (`config/phase-01.json`). Conservative is applied to the **frozen
  Baseline geometry**; no independent re-selection.
- Policy D (`config/mr006-s01.json`, MR026 specification): target 70% of actual adjusted credit (`debit ≤ 0.30·C`,
  inclusive); stop when adjusted debit `> 2·C` (**strict**); deadline `min(actual close, 15:00)`; no holding cap; event
  precedence deadline → ambiguity → strict stop → inclusive target; adjusted debit includes exit factor and slippage;
  unresolved positions are null (not settled).
- Latest research still uses it: MR021 `configuration.json` and MR032/MR033 specifications cite Policy D's 70% target, strict
  stop and 15:00 deadline (checked: MR033 df5fb9b, 2026-12-07).

### 3.3 Exact policy differences

| Item | Current Track A (v3 / v25) | Current Track B (PCV2 + Policy D) | Proposed Common (DRAFT) |
|---|---|---|---|
| Contract selection | Delta ≤ 0.10, first strike outward | Credit-first, closest to 1.10 within [1.00, 1.20] | Credit-first as PCV2 |
| Strike universe | one step beyond spot, ≤ 200 steps (1000 pt) | first strictly OTM → 30-pt anchor ± 500 | PCV2 universe (Q5) |
| Entry window | 10:00–15:00 (end inclusive) | 10:00 ≤ t < 12:00 | 10:00–12:00 (boundary Q3) |
| Entries per day | 1 | every 5-min mark is an independent identity (no cap in construction) | 1 |
| Entry clock | 5-min step, candles delayed | available-at second (+10 s capture delay) | Q9 |
| Entry credit | `a·price − 0.05` | `raw·1.0 − 0.025` | needs one slippage (Q1) |
| Take profit | 75% (`mark ≤ 0.25·fill`) | 70% (`adjusted debit ≤ 0.30·C`) | 70% |
| Stop | `mark ≥ 2·fill` (inclusive, model mark) | `adjusted debit > 2·C` (strict, slipped debit) | 100% loss; trigger definition Q4 |
| Latest exit | 15:45 (`TIME`) | 15:00 deadline | 15:45 (proposal; **not** Track B's current) |
| Unresolved / no price | hold; settle at intrinsic at close, or UNRESOLVED | null payoff; contractual bound only | Q8 |
| Slippage / fee | 0.05 per fill; commission 0 | 0.025 (0.05 Conservative); $2 ($4) round trip | Q1 |
| Valid days | 146 (excludes 2026-04-01, 04-02: duplicate / out-of-order times) | 148 sessions | explicit common set (§11) |

The 15:45 exit equals v3's existing `exitBy`; the 70% take-profit differs from v3's 75%. No Track B policy is changed.

## 4. Source references and Evidence Use Record

All Track B paths are under `market-research/strategies/odte-spx-credit-spread/` at commit `df5fb9b9…`. Blob = git blob id
(first 12); sha256 = first 16 hex of the file bytes (full values to be recorded when revision 1 verifies them; `pcv2.json`
full sha256 `eeebcb001ede3dd1db606d9fcbf721f1ae5a29eb1cea188c7fddedf510b12aeb`). Last-change commits in parentheses.

| Source | Blob | sha256 prefix | Role |
|---|---|---|---|
| `studies/MR019-S01-unconstrained-target-credit/pcv2.json` (29818cc) | a806c98bc7c2 | eeebcb001ede3dd1 | PCV2 configuration identity |
| `…/MR019-S01…/specification.md` (29818cc) | 02017fd7d653 | 7f2f61a4d5ae79bb | selection specification |
| `…/MR019-S01…/selection-freeze.json` (97b9209) | 8366e94c0db5 | c7c05a9eb88011b4 | frozen selection receipt (hash chain only; outcomes not read) |
| `studies/MR020-…/pcv2-acceptance.md` (fa53b2a) | ada0d6123278 | 652a999a263f5192 | PCV2 acceptance as research foundation |
| `src/opportunities/unconstrained_selection.py` (97b9209) | 69c237d9dd44 | a3334817c10c6d50 | PCV2 selection implementation |
| `src/opportunities/practical_selection.py` (0d8d361) | d6f290e6e98f | 0bb57206270e10be | `choose`, `enumeration`, adjusted credit |
| `src/opportunities/signal_experiments/engine.py` (576a997) | 88a504b5925d | 291e655a8b5ca672 | `is_executable` predicate |
| `config/phase-01.json` (5d6ffbb) | d2b3b401545e | ec9d2a66171ff116 | scenarios, costs, 5-min grid |
| `config/mr006-s01.json` (ee1658b) | 3261253446aa | 886855f0304ac81a | policy table incl. Policy D |
| `studies/MR026-pricing-stop-sensitivity/specification.md` | — | — | exact Policy D arithmetic |

**Evidence Use Record (proposed entry):**
- *Read:* the specification, configuration and code above (definitions, predicates, search boundary, costs, policy). The
  PCV2 `selection-freeze.json` was opened only for its hash chain.
- *Not read:* any Track B economic result (reports, outcomes, payoff tables, win/stop rates, atlases) of MR019–MR033. The
  Track A design parameters in §6–§9 come from the user's requirements and the definitions above, **not** from Track B
  results.
- *Allowed to share:* the contract-construction mechanism and the public pricing definitions. *Not shared:* Track B's
  economic findings are not used to tune any Track A parameter.
- *Source identity gaps to close at revision 1:* the exact Track B implementation commit that produced the frozen PCV2
  selection run (receipt run `20261206T060043Z-10646a66f5`) and the pricer revision `e3d817e6…` named in its specification.

**Specification vs code differences found (reported, not resolved):**
1. *Status taxonomy.* PCV2's "no band" status is not computed from the full PCV2 grid. `practical_selection.construction`
   decides `no_band_in_complete_grid` from a **monotonic-decline test on the legacy ≥ 30-point grid**; `select` then only
   permits a missing PCV2 pick when that legacy status is `NO_ELIGIBLE_PRACTICAL_SPREAD`, otherwise it raises. This assumes
   price falls with distance, which the user asked not to assume. Track A's four-way status (§6, item 6) is defined on the full grid.
2. *Anchor-relative boundary.* The outward limit is "30-pt anchor + 500", i.e. about 530 points from spot; Track A today
   allows 1000 points. The two boundaries differ (Q5).
3. *Spec says the selection is the spread closest to 1.10; code picks closest among **in-band** candidates only* (the
   outcome is the same when the closest valid candidate is in-band; it differs only when none is — then PCV2 reports no pick).
   Consistent with the user's "no automatic band widening".
4. *Costs.* The specification speaks of "adjusted 1.10"; Track B's adjustment uses slippage 0.025, Track A's 0.05 (Q1).

## 5. Experimental arms (design only; nothing is run)

| Arm | Content | Change from previous | Authorization boundary |
|---|---|---|---|
| **O** | v3, unchanged | — | reference for cumulative comparison; existing archived runs |
| **A** | v25, unchanged | — | development control; existing archived runs; rerun only if parity needs it |
| **B** | Arm A with **Credit-based Selection** instead of Delta ≤ 0.10 (target 1.10, band [1.00, 1.20]); same entry window, scoring, exits | selection only | **primary candidate**; fixed now, not changeable after seeing results |
| **C** | B + entry window 10:00–12:00 (`entryEnd`) | one setting | descriptive increment |
| **D** | C + take-profit 70% (`takeProfitFraction` 0.30), stop 100% loss (`stopLossMultiple` 2.0, unchanged), latest exit 15:45 (`exitBy`, unchanged) | take-profit 75% → 70% only | descriptive increment; the trigger definitions of Q4 are **not** assumed |

- The primary candidate is Arm B and **may not be replaced by C or D after results are read**. C and D measure the effect of
  further unifying conditions; they are not alternative candidates.
- Each arm needs its own explicit run authorization after revision 1; approving this design authorizes none of them.
- Scoring rules (VWAP, trend exhaustion, gamma wall, VIX, positive gamma, ADD ±500), weights, threshold 5, direction
  semantics and the daily cap are identical in every arm. Pricing cells: the four existing cells for A–D (§9).
- No new delta ceiling, no credit-target search, no VIX parameter search, no distance floor: not authorized and not in any arm.

## 6. Credit-based Selection definition (proposed, for Arm B and the foundation)

1. **Universe and side:** SPXW 0DTE; BEAR_CALL and BULL_PUT credit spreads; width 10; grid 5; short **strictly OTM**; long leg
   = short ± 10; strikes and long strikes must be > 0.
2. **Search:** every grid short from the first strictly OTM strike to the PCV2 outer boundary (Q5), **all** candidates valued;
   no early stop and no monotonicity assumption.
3. **Valid candidate:** finite model price, positive prices and strikes, `0 < adjusted credit < width` (PCV2 predicate).
4. **Credit quantities (never double-deducted):**
   - *Gross spread credit* = model price of the 10-wide spread (short leg minus long leg), not the short leg alone;
   - *Adjusted entry credit* = `min(width, a·gross) − entry slippage` (the quantity compared with 1.10 and the band);
   - *Entry slippage* and *commission* are recorded separately; *net credit* = adjusted credit − costs not already inside it.
     The adjusted credit already contains entry slippage; commission is a separate dollar item and is not subtracted again.
5. **Selection:** among valid candidates with adjusted credit in [1.00, 1.20] (unrounded, inclusive) choose the one with the
   smallest |adjusted − 1.10| (tolerance `1e-12`); ties → farther OTM → ascending short → ascending long. Never widen the band,
   never choose ITM.
6. **Status (one per decision, mutually exclusive, checked in this order):** `MISSING_MARKET_DATA` (spot / VIX / time input
   absent or stale); `INVALID_PRICING` (the whole grid has no valid candidate, or the pricer fails); `INCOMPLETE_SEARCH` (the
   outer boundary was reached while credits are still ≥ band's lower bound, or any in-universe strike had no valid price, so a
   better in-band candidate may exist beyond the evaluated set); `NO_FEASIBLE_SPREAD` (the whole universe was evaluated, valid
   candidates exist, none in band); otherwise `SELECTED`. Counts of each are reported; no status is silently mapped to "no
   trade".
7. **Pricing scenarios:** selection is made once on the Baseline cell (a1.0, b1.0) and the **frozen identity** is revalued in
   the other three cells (§9). Cells never re-select.

### 6.1 Integration into Track A's order of processing (the question the user raised)

Current order per step: price both sides → build facts (incl. Gamma Wall facts from the selected strike) → score → gates →
choose side from scores → check candidate → open. The new selector replaces only the "price both sides" step and keeps the rest.

- **Gamma Wall must be recomputed from the credit-selected strike.** `callShortAboveWall` / `putShortBelowWall` use the
  new short strike, so the two wall rules (2 points each) can change the score, and with it eligibility, direction and timing.
  The credit-selected strike can sit nearer to or further from the wall than the delta strike (closer at low VIX, further at high VIX), so the wall score can move either way.
- **A new second-order effect:** if a side has **no** candidate, its wall fact is absent (rule UNKNOWN → default NO_MATCH),
  so a missing candidate also changes that side's score. Under delta selection a candidate almost always exists.
- **Score-qualified side without a valid contract:** keep today's semantics — `NO_TRADE` for that step, **continue waiting**
  on later steps in the entry window; **no fallback to the other direction**, no relaxation of the band.
- **Recorded per decision (both v25 and the arm):** selected strikes; strike change; Gamma Wall score change; total score
  change; entry eligibility change; direction change; entry-time change; selection status.
- It is **not** assumed that selection changes only economics: it can change who enters, when and on which side. Entry
  identity changes are analyzed (§11) before any P&L reading.

## 7. Delta and VIX diagnostics (descriptive only)

Per trade and per decision, for the original and the credit-based selection (existing code already records the short delta):
entry SPX; entry VIX; short-leg delta; long-leg delta (model, same sigma); short strike distance (points); expected move
(`spx·vix/100·sqrt(minutesLeft/(252·390))`, the definition already in `BacktestReplay`); distance / expected move; time to
expiration; gross credit; adjusted entry credit.

Questions, all descriptive: (1) how delta varies across VIX environments; (2) whether low VIX gets credit nearer 1.10;
(3) share of trades with delta > 0.10; (4) their stop-loss rate; (5) their rapid-stop rate (≤ 5 / ≤ 10 min, the M021
definition); (6) delta vs stop overshoot; (7) change in absolute and normalized short distance; (8) whether higher premium
comes with more path risk.
- Groups fixed now: VIX < 15, 15 ≤ VIX < 25, VIX ≥ 25 (the bands Track B's construction diagnostics already use; M021 had no VIX
  grouping); distance / expected-move bands [0,0.5), [0.5,1.0), [1.0,1.5), [1.5,∞) (M021); delta > 0.10 vs ≤ 0.10 (user).
- Not done: no best-delta or best-VIX search, no best credit target, no automatic new entry rule from these diagnostics.
- The `delta > 0.10` comparison inside the credit arms is a **diagnostic classification** only (the ceiling is removed).

## 8. Common execution policy (proposed, DRAFT)

Instrument SPXW 0DTE; credit-first; target 1.10; band [1.00, 1.20]; width 10; grid 5; strictly OTM; no delta ceiling; no
minimum distance; entry window 10:00–12:00; max 1 trade per day; take-profit 70% of entry credit; stop 100% loss; latest exit
15:45. The following definitions must be fixed in revision 1 (current options shown; none is decided):

| Definition | Option 1 (Track A style) | Option 2 (Track B style) |
|---|---|---|
| Entry-window boundary | 10:00 ≤ t ≤ 12:00 (end inclusive, like `entryEnd`) | 10:00 ≤ t < 12:00 (like PCV2) — **proposed**, last step 11:55 |
| Actual entry credit | `a·price − slippage` | `raw·factor − slippage` (same form; Q1 for the slippage value) |
| Take-profit | `mark ≤ 0.30·entryCredit` | `adjusted debit ≤ 0.30·C` |
| Stop-loss (100% loss) | `mark ≥ 2·entryCredit` | `adjusted debit > 2·C` |
| Strict vs inclusive | inclusive stop | strict stop, inclusive target |
| Mark-driven exit | exit at the evaluation's mark ± slippage | adjusted debit at the mark |
| Entry / exit slippage | one value for both (0.05) | 0.025 / 0.05 (Conservative) |
| Commission | 0 per contract (dollar) | $2 / $4 round trip |
| Missing exit data | hold until priced | censor, no payoff |
| Unresolved position | settle at intrinsic from last candle; UNRESOLVED if none | null payoff + contractual bound |
| Time-exit priority | stop, take-profit, CLOSE rules, then time | deadline first |

Task for the review: choose per row; until then the Common Policy is a list of intended values, not an executable
specification. Because Track A's trigger compares the model mark with the credit while Track B compares the slipped debit,
"stop at 100% loss" is **not** the same event in the two Tracks even with the same numbers (Q4). Arm D uses Track A's
definitions unless the user decides otherwise. The Common Policy is not claimed to exist until both Tracks complete research.

## 9. Pricing and execution-cost definitions

- Simulator: the existing Black-Scholes family (`ZeroDteOptionPricer`) for both Tracks. Track B calls the same production
  Java pricing classes through a harness (revision pinned in its specification); Track A uses it in-engine. Parity is shown
  with identical market inputs, model parameters and costs, not assumed.
- **Volatility pricing scenario** (changes the model value): Track A `a`, `b` (four cells); Track B `iv_factor` (iv-lower /
  iv-higher). **Execution-cost scenario** (changes only fills and fees): Track A `slippage`, `commission`; Track B Baseline /
  Conservative (entry / exit factor, slippage, fee). They are different axes and are reported separately.
- **What decides identity:** only the Baseline / a1.0-b1.0 selection decides the contract. All other scenarios — pricing cells
  and cost stresses — revalue or re-cost the **frozen** identity; no scenario re-selects legs.
- *Cost stress test:* identity frozen, only fills / fees change → a pure cost stress.
- *Track A's historical cells:* today identity is the same in all four cells because selection is delta-based; the credit-based
  selection is made on a1.0-b1.0 only, so identity also stays equal across cells. A study in which identity differs across
  cells would **not** be called a pure cost stress.
- The four cells are model sensitivities on the **same market days**, not independent samples.
- Proposed common evaluation scheme (for both Tracks, to be agreed separately): Baseline selection; a Baseline and a
  Conservative cost line on frozen identity; a volatility-scenario line on frozen identity; every report shows all lines and
  names the worst. No cell is dropped for being unfavourable.

## 10. Data calendar alignment

- Frozen range 2026-04-01..2026-11-24, **148** raw files. Track A: **146** valid days (development 95, reference 51); the two
  excluded days (2026-04-01, 2026-04-02) have duplicate / out-of-order times and are `Unavailable Market Data` for Track A.
  Track B treats all **148** as research sessions (3,552 marks = 148 × 24).
- A comparison between Tracks or a shared-foundation study must name one **common valid-day set** (proposal: the intersection,
  i.e. Track A's 146 days) and report any day present in one Track only.
- Distinguish: *valid no-trade day* (data fine, no entry → P&L 0 counted); *unavailable market data*; *ineligible session*
  (e.g. a shortened session); *unresolved position* (not zero P&L). Missing or un-valuable trades are **never** converted to
  0 return.
- No new data source, quotes or raw-data edits; sealed data (after 2026-11-24) untouched.

## 11. Evaluation metrics

Denominators are stated in every table. Splits everywhere: Combined (146), Development (95), Reference (51), CALL, PUT.

- *Contract construction:* feasible-spread rate (selected / decisions priced); target-credit achievement rate (share of decisions with a
  selected adjusted credit in [1.00, 1.20]; a descriptive share within ±0.05 of 1.10 is also shown, not a gate); no-feasible-spread rate; missing-pricing rate; distributions of adjusted credit, delta, short
  distance, distance / expected move.
- *Entry behaviour:* trades per day; identity change vs Arm A and vs Arm O (common identity, removed, new, entry-time change,
  same-side replacement, opposite-side replacement — the M021 classes); direction change; Gamma Wall score and eligibility
  changes.
- *Economics:* net P&L; expectancy per trade and per valid day (no-trade days = 0); profit factor; maximum drawdown; win rate;
  stop rate; 5-min and 10-min rapid stops; gross stop overshoot, per stop, per trade (M021 definitions); worst single loss;
  worst 5 and 10 losses.
- *Market risk:* fixed-window adverse movement; short-strike proximity; short-strike breach; holding-window risk. Fixed-window
  and holding-period measures are analyzed **separately**.
- Special attention: whether higher premium comes with clearly higher market risk; whether more same-side replacement entries
  appear (M024's hypothesis is observed, not designed).
- Paired comparison is **day by day** (146 days, no-trade days included), not only completed-trade means.

## 12. Incremental and cumulative comparison

| Contrast | Meaning |
|---|---|
| B vs A | Credit Selection Effect |
| C vs B | Entry Window Effect |
| D vs C | Exit Policy Effect |
| D vs A | Cumulative Foundation Change |
| B / C / D vs O | Cumulative comparison against v3 |

Increments are version differences **under the conditions of the preceding arm**; modifications interact (credit selection
changes which days enter, so the window and exit effects are conditional), so no increment is read as an independent causal
effect. Each increment is accompanied by trade-opportunity, no-trade-day and risk changes, not only completed-trade averages.
Every look at the shared days counts toward the cumulative-overfitting ledger (A021/A022 unchanged).

## 13. Development adoption criteria (proposal; fixed **before** any candidate economic result is read)

Structure follows the accepted general design of DA-1; the numeric DRAFT standards of the DA supplement are **not** used and
numeric thresholds below are **open** until the user approves them at revision 1.

- *Four separate judgments:* **A** Practical Trading Suitability (does the selection match how the user trades: credit near
  1.10 achieved, feasible rate, delta/distance behaviour, no hidden fallback); **B** Historical Economic Advantage; **C**
  Development Adoption; **D** Formal Strategy Adoption (out of scope here; A021 / A022 unchanged).
- *Criteria groups:* Research Integrity (binary: parity, regression, provenance, no sealed data); Decision Reach (feasible rate,
  decisions priced, no-feasible rate); Period Consistency (development vs reference, months); Pricing Robustness (four cells,
  worst cell shown); Economic Improvement; Drawdown; Tail Risk (worst losses, overshoot); Trade Frequency and entry-identity
  change; Improvement Concentration (share from a few days or one month). Each group gets thresholds and a pass/fail rule
  at revision 1.
- *Rule for A vs B:* a candidate may be judged **suitable** for practical trading (A) even if it shows no historical advantage
  (B), but not by ignoring worsened risk, and never described as an economic advantage. Becoming a Development Baseline needs
  a separate independent review; the baseline is **not** upgraded by this study.

## 14. Engine compatibility review (read-only; no code touched)

- **Supported today?** No. `StrikeSelector` implements only delta selection; `OdteSettings` validates a fixed key set (an
  unknown key is rejected), so credit-based selection needs a code change in `tradeevo-app` (strategy class), not in
  `tradeevo-core`.
- **Dependency on scoring:** `Evaluator.evaluate` builds the wall facts from `Candidate.shortStrike()` and the scoring reads
  them, so the new selector's strike feeds the Gamma Wall rule through the existing path with no further change — provided the
  selector runs before `policy.evaluate` as it does now.
- **Can a candidate be built without modifying the production engine?** Not by configuration alone. Minimal compatibility
  change (proposal, **not authorized**): (1) optional settings, default absent = current behaviour, e.g. `strikeSelection`
  (`DELTA` default | `CREDIT`), `targetCredit`, `creditBandLow`, `creditBandHigh`; validated only when `CREDIT`; (2) a
  `CREDIT` branch in `StrikeSelector` returning today's `Candidate` and a selection-status value; (3) status carried in the
  existing `facts` map (no change to the `Candidate` record signature if avoidable); (4) no change to `BacktestReplay`
  fills, `Evaluator.exit` or the scoring code.
- **Must remain true:** Delta-based selection unchanged and default; every historical config unchanged in behaviour; v3/v25
  results reproduce byte-for-byte on the committed regression; `strategyHash` of existing configs unchanged; engine execution
  semantics unchanged. Arms B–D change only configuration of the new keys and `entryEnd` / `takeProfitFraction`.
- **Shared Core:** no `tradeevo-core` change is needed; the credit logic stays in the strategy class (the core carries no
  instrument logic).
- **Common-policy trigger semantics (Q4)** would be a further engine change (stop/target on slipped debit, strict stop,
  15:00 deadline precedence) and is **out of scope** unless approved; Arm D as defined needs only configuration.

## 15. Implementation plan (not authorized; for review)

P0 approve design revision 1 (Q1–Q12 decided, criteria thresholds fixed). P1 specification freeze: selection pseudocode with
exact status rules, test vectors. P2 reference implementation of PCV2 `choose` as an independent oracle (a Python test
helper, no production code). P3 TDD of the Java selector behind the default-off settings. P4 verification suite (below)
including the v3 / v25 regression. P5 formal run under the Standard Research Execution Protocol (pre-authorized continuous
execution only if the user then authorizes it), arms A, B, C, D. P6 analysis report and review. Every phase is gated by a
separate user approval; this document authorizes none.

## 16. Required tests (designed, not written)

- *Synthetic:* hand-built option grids with known credits → expected selection.
- *Boundary:* credit exactly 1.00 and 1.20 selected; 0.999999 / 1.200001 not; width-10 spread credit equal to width excluded;
  strike at 5 exactly OTM; long strike ≤ 0 excluded.
- *Missing data:* absent spot / VIX; missing quotes for part of the grid → `MISSING_MARKET_DATA` / `INCOMPLETE_SEARCH`.
- *Tie-break:* equal deviation (within 1e-12) → farther OTM; then ascending short / long.
- *Non-monotonic price:* a grid whose credit rises then falls → all candidates evaluated, correct pick.
- *Status:* each of the four non-selected statuses reachable and exclusive.
- *CALL / PUT symmetry:* mirrored markets give mirrored selections.
- *No fallback:* score-qualified side without candidate → no trade, other direction not taken.
- *Gamma Wall:* selected strike on both sides of the wall flips `…AboveWall` and the score.
- *Historical regression:* v3, v25 and all archived configs reproduce their recorded results exactly with the new code present
  and the new keys absent.
- *PCV2 parity:* the same market inputs, pricer parameters, costs and search range → compare selected strikes, adjusted credit
  and selection status between Track B's code (run read-only on its checkout) and the Track A implementation; differences are
  reported, not explained away. The Python oracle is only a cross-check, not a claim of equivalence.

## 17. Known limitations

Model prices, not fills; the simulator's skew and time scaling are assumptions; the same 146 days serve every study
(dependence, overfitting; the arms are not independent samples); v25 itself was chosen after seeing E022; no forward
validation; BACKUP NOT AVAILABLE; slippage 0.05 vs 0.025 means "1.10 adjusted" is a different raw price in the two Tracks;
removing the delta ceiling is a research condition, not evidence of safety; observational diagnostics cannot attribute
causes; small subgroup counts; sequential arms interact.

## 18. Open questions for review

- **Q1** One entry slippage for the foundation: Track A 0.05 or Track B 0.025 (Conservative 0.05)? This changes which raw price
  corresponds to adjusted 1.10 (1.15 vs 1.125 at a = 1.0).
- **Q2** Is the target quantity "adjusted entry credit" (as proposed) rather than the raw model price?
- **Q3** Entry-window end: exclusive 12:00 (last step 11:55, PCV2) or inclusive 12:00?
- **Q4** Stop / take-profit trigger: model mark (Track A) or slipped debit (Track B); strict or inclusive stop? Adopt neither,
  one, or run both as separate arms?
- **Q5** Outer search boundary: PCV2 (30-pt anchor + 500) or Track A's 200 steps (1000 pt)?
- **Q6** Is the proposed four-way status taxonomy (§6, item 6) acceptable in place of PCV2's monotonic-heuristic status?
- **Q7** Selection under pricing cells: freeze on a1.0-b1.0 (proposed) — confirm.
- **Q8** Unresolved position / missing exit data: keep Track A's settle-at-intrinsic, or Track B's null with bounds, for the
  foundation and for the comparison?
- **Q9** Entry clock: Track A 5-minute step vs Track B available-at second (+10 s); does the foundation need one clock?
- **Q10** Numeric thresholds for the criteria groups of §13, and whether to run Arm D at all before Track B agrees.
- **Q11** VIX groups: Track B's three bands (proposed) or another fixed grouping.
- **Q12** Common valid-day set: Track A's 146 (proposed) or 148.
- **Q13** Long-leg delta needs the same sigma as the short leg; confirm it is a diagnostic only.

No implementation, run, backtest, formal scoring, baseline change, Paper Trading, push or sealed-data access follows from this
document. It waits for review.
