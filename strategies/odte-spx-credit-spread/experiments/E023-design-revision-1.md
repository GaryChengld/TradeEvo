# E023 — Credit-based Strike Selection & Common Trading Foundation: Design revision 1 (Review)

- **Status: DESIGN revision 1 — DRAFT, for review (2026-12-07).** Not frozen, not committed, not approved for implementation.
  No implementation, backtest, formal scoring, engine / Shared Core change, baseline change, Paper Trading, parameter search,
  push or sealed-data access. E023 is the approved formal experiment number (user, 2026-12-07).
- **Revision 0 is kept unchanged** as history: `experiments/E023-credit-based-strike-selection-common-trading-foundation.md`
  (untracked; its identity is the file as written on 2026-12-07). Where this document differs, revision 1 governs the design;
  revision 0 is not edited.
- **Starting point:** HEAD `ef30f941a8437431f9fe5b59a46d52f8eb6e44b9` (accepted management commit; local, not pushed).
- **Baselines (configurations untouched):** Official v3; Development v25 (ADD ±500) — **UNVALIDATED**. v25 is the primary
  reference; the cumulative comparison to v3 is kept. A candidate gets a new version ID.
- **Standing limitations:** BACKUP NOT AVAILABLE; v25 UNVALIDATED; cumulative overfitting risk (the 146 valid days serve E003–E022
  and M021); shared-data statistical dependence; option pricing simulator limitations (model prices, not fills);
  observational-diagnosis limitations; A021 / A022 unchanged; Paper Trading DEFERRED.
- **Data:** the open range 2026-04-01..2026-11-24 only (148 raw files; Track A 146 valid days, development 95, reference 51). No
  sealed data, no new data or quotes, no raw-data change. No Track B economic result was read for this revision.

## 1. Common Execution Cost (decided by the user)

All quantities are per **whole spread** in option points; slippage is **not** charged per leg.

| Quantity | Definition |
|---|---|
| Gross Spread Credit `G` | model value of the 10-wide spread = short-leg model price − long-leg model price (not the short leg alone) |
| Entry Slippage `s_e` | 0.05 |
| Adjusted Entry Credit `C` | `min(width, a·G) − s_e` (`a` = the volatility pricing-scenario factor; Baseline a = 1.0) |
| Model Spread Mark `M` | current model value of the open spread (after the `b` mark scenario where a cell uses one) |
| Exit Slippage `s_x` | 0.05 |
| Adjusted Exit Debit `D` | `M + s_x` |
| Commission | a separate dollar item, **never** inside `C` or `D`, deducted once in Net P&L |
| Net credit (per trade, points) | `C` (slippage already inside); Net P&L = `(C − D_fill)·100 − commission` |

- Track A already uses 0.05 per fill (`slippage`), so Arms A, B, C keep their existing cost definition; the exit fill
  `max(0, M + 0.05)` equals `D` already. Nothing is deducted twice: slippage lives only in `C` and `D`; commission only in P&L.
- **Commission (proposal, §16 Q14):** Track A v3/v25 `commission` = 0 per leg-fill (4 fills round trip). Track B Baseline = $2 per
  spread round trip ($4 Conservative). Common *definition*: dollars per leg-fill, four fills per round trip, one number in the
  configuration, never part of any trigger ratio. All E023 arms keep **0** (no new cost experiment). A fee line ($0.50 per
  leg-fill = $2 per spread) may be shown as a descriptive recomputation `Net − $2·trades`; it is arithmetic on the same trades,
  not a new run. Track B's 0.025 slippage and its Conservative costs stay Track B's historical definitions and are a possible
  *future* execution-cost sensitivity; none is added now.
- **PCV2 reproduction uses PCV2's original costs** (entry factor 1.0, slippage 0.025, band on that adjusted credit). A separate
  common-cost comparison then runs both implementations under the **same** costs (0.05). A strike difference caused only by
  cost is a *cost difference*, never recorded as a selection-algorithm disagreement (§6.3).

## 2. Common Exit Policy

`C` = actual Adjusted Entry Credit; `M` = current model spread mark; `D = M + 0.05`.

- **Take profit:** `D ≤ 0.30·C`. **Stop loss:** `D ≥ 2.00·C`. Both **inclusive**. Latest planned exit 15:45 ET.
- Commission never enters the triggers; it enters final Net P&L. Example `C = 1.10`: take-profit `D ≤ 0.33` (mark ≤ 0.28);
  stop `D ≥ 2.20` (mark ≥ 2.15). These are trigger conditions, **not** assumed fill prices.
- **Equality:** evaluate with a `1e-12` option-point tolerance in the inclusive direction (`D − 0.30C ≤ 1e-12`;
  `D − 2.00C ≥ −1e-12`), the same tolerance family as PCV2's selection comparison, so binary floating error cannot flip an
  exact-boundary event (Q15, PROPOSED). Test vectors at exactly 0.28 and 2.15 are required.
- **Fill = the actually observed valid simulated value.** The exit is evaluated every 5 minutes; the fill is
  `max(0, M_t + 0.05)` at the first step where the trigger holds, never the theoretical trigger price. Gross stop overshoot
  (fill debit − `2.00·C`, ×100) is recorded as in M021.

| Item | Rule (Arm D; v3/v25 history unchanged in Arms O, A, B, C) |
|---|---|
| Exit priority | the existing order is kept: (1) after 15:45 → TIME (reported `TIME_LATE`); (2) stop; (3) take profit; (4) CLOSE rules (v3/v25 define none); (5) TIME at ≥ 15:45. Stop and take profit cannot both hold for `C > 0` |
| Missing / invalid mark | HOLD with `INVALID_PRICE`; no trigger is evaluated; no synthetic price |
| Time exit | at the first valid mark at or after 15:45; if the 15:45 step has no valid mark the position is **not** reported as exited on time; later valid steps are `TIME_LATE` with minutes late recorded |
| Late exit | counted and reported (count, minutes late) separately from on-time TIME |
| Unresolved position | if no valid mark exists to the close and a later candle exists → settle at intrinsic (expiration settlement, below); if no later candle → `UNRESOLVED`, no payoff, **not** zero |
| Expiration settlement | the existing `SETTLED_AT_CLOSE`: intrinsic from the last candle; reported as its own reason, never counted as a timely exit; has its own count |

- Arm D therefore changes **three** things versus Arm C: take-profit 75% → 70% (`takeProfitFraction` 0.25 → 0.30), and the trigger
  *basis* of both take-profit and stop-loss from the model mark `M` to the adjusted exit debit `D` (today: `mark ≤ 0.25·fill`,
  `mark ≥ 2.0·fill`, fill = `price − 0.05`). Latest exit 15:45 and stop multiple 2.0 are unchanged numbers. Arm D is reported as
  a **complete exit-policy change**, not a take-profit tweak.
- The basis change needs a new optional setting (§10), default = today's mark basis.
- Historical v3/v25 exit mechanics are preserved byte-for-byte when the setting is absent.
- Track B Policy D (strict `>` stop, 15:00 deadline, null for unresolved) is **not** changed and is **not** the common policy.

## 3. Entry Window

`10:00 ≤ t ≤ 12:00` ET, both ends inclusive; the existing 5-minute evaluation; **25** theoretical evaluation points (10:00,
10:05, …, 12:00). Only information available at that step (Track A's candle delay of 5 minutes is retained). At most one trade
per day. In Track A this is `entryStart` 10:00, `entryEnd` 12:00 (the existing check allows `t == entryEnd`).
Track B's frozen window is `[10:00, 12:00)` (24 points); the common window is **not** claimed to be Track B's current window.

## 4. Credit-first Selection (unchanged targets)

Target Adjusted Entry Credit 1.10; inclusive band [1.00, 1.20] on the unrounded credit; width 10; grid 5; strictly OTM; no
fixed delta ceiling; no fixed minimum distance; no VIX-to-delta table; no dynamic delta ceiling; delta is diagnostic only; no
other credit target is searched.

## 5. Search boundary and exact construction (from the PCV2 code, `unconstrained_selection.otm_grid`, `practical_selection.nearest`)

All arithmetic uses the exact decimal of the spot's shortest representation (`Decimal(str(spot))`; in Java `BigDecimal.valueOf`).
`step` = 5, `width` = 10.

| Element | PCV2 definition |
|---|---|
| Nearest strictly OTM short (PUT) | `(ceil(spot/5) − 1)·5`; the highest grid strike **strictly below** spot |
| Nearest strictly OTM short (CALL) | `(floor(spot/5) + 1)·5`; the lowest grid strike **strictly above** spot |
| Grid-aligned spot | PUT `spot − 5`, CALL `spot + 5` (the aligned strike itself is at-the-money, excluded) |
| Legacy Outer Anchor | `nearest(spot, side, 30, 5)`: PUT `floor((spot − 30)/5)·5`, CALL `ceil((spot + 30)/5)·5` (a boundary constant of the PCV2 history; **not** a distance floor in E023 — used only to place the outer end) |
| Outer Offset | 500 points beyond the anchor: PUT `anchor − 500`, CALL `anchor + 500` (inclusive) |
| Universe | every grid short from the nearest OTM strike to the outer end inclusive, ascending distance; strikes `≤ 0` dropped; the long leg is `short ∓ 10` and a long leg `≤ 0` is invalid |
| Symmetry | PUT and CALL are mirror images; the CALL "ceil" anchor and the PUT "floor" anchor are mirrored, so mirrored markets give mirrored universes |

The outer end is spot-dependent (about 530 points from spot for aligned spots), so the formula, not a constant, is implemented.
The universe size (< 120 strikes) is below Track A's former 200-step selector cap, which the new selector does not use.

**Evaluate the complete universe.** No early stop, no monotonicity assumption, no search that depends on price falling with
distance. Every strike is valued; then:
1. *Valid candidate* (the PCV2 predicate `is_executable`): finite spot, VIX, strikes and adjusted credit; `min(short, long) > 0`;
   `0 < adjusted credit < width`.
2. *In-band valid candidates* have `1.00 ≤ C ≤ 1.20` (inclusive, unrounded).
3. Order by absolute deviation `|C − 1.10|`; the winner is the minimum, with ties meaning *within `1e-12` of the minimum
   deviation* (exactly PCV2: `delta − best ≤ 1e-12`, reproduce literally, including that it is measured against the minimum);
   among ties prefer the **farther OTM** short, then ascending short, then ascending long (deterministic strike ordering).
4. Out-of-band candidates are never selected; no band widening; no ITM.

## 6. Selection status (intentional revision of PCV2's status logic)

### 6.1 Per-strike quote classes
- `UNRESOLVED_QUOTE`: price absent, non-finite, or a pricer exception (the strike's value is unknown).
- `RESOLVED_OUT_OF_BAND`: finite price, valid or not under the predicate (adjusted credit `≤ 0`, `≥ width`, or outside the band):
  a known, proven non-candidate (a credit `≤ 0` or `≥ width` is outside [1.00, 1.20] by arithmetic).
- `RESOLVED_IN_BAND`.

### 6.2 Decision statuses (checked in this order)

| Status | Reason code | Condition |
|---|---|---|
| `MISSING_MARKET_DATA` | MD1 spot / MD2 VIX / MD3 time or data age | a selection input is missing or invalid; no universe is built |
| `INVALID_PRICING` | IP1 empty universe (all strikes ≤ 0) / IP2 every strike `UNRESOLVED_QUOTE` / IP3 pricer failure for the whole decision | no strike could be valued |
| `INCOMPLETE_SEARCH` | IC1 unresolved quotes and **no** in-band candidate / IC2 in-band candidate found but ≥ 1 unresolved quote / IC3 outer end reached while its credit still exceeds 1.20 and there is no in-band candidate | the full-universe claim cannot be proven |
| `SUPPORTED_NO_FEASIBLE_SPREAD` | NF1 | every strike resolved, no in-band candidate, outer-end credit ≤ 1.20: **proved none in the registered universe** |
| `FEASIBLE` | — | ≥ 1 in-band candidate and **no** unresolved quote: the winner is proven correct for the whole universe |

- `INVALID_PRICING` and `INCOMPLETE_SEARCH` keep **separate reason codes** in every record. Missing quotes are never treated as
  "outside the band".
- **Candidate found but unresolved quotes exist (IC2):** without monotonicity, an unresolved strike could be in band and closer
  to 1.10, so correctness of the candidate cannot be proven. Proposal (Q16, PROPOSED): the decision is `INCOMPLETE_SEARCH`;
  the provisional candidate is **recorded** for diagnostics and does **not** enter (no entry, step continues). The count of IC2
  decisions is reported; if it is large the model-price failure must be investigated before any result is read.
- "Supported no-feasible" is relative to the registered universe (anchor + 500); strikes beyond it are not evaluated, as in PCV2.
- A status of `INCOMPLETE_SEARCH`, `INVALID_PRICING` or `MISSING_MARKET_DATA` gives no candidate for that side: the existing
  `NO_TRADE` for that step (§9), never a silent fallback.

### 6.3 Registered intentional revisions relative to PCV2 and how to compare

**IR-1 (intentional, registered):** PCV2 derives its "no eligible spread" status from a monotonic-decline test on the *legacy*
≥ 30-point grid (`practical_selection.construction`) and raises an error for any other missing selection
(`unconstrained_selection.select`). E023's statuses are computed on the *full* universe without that test.
- **PCV2 Historical Reproduction** (layer 1): PCV2's own costs and its own statuses. The selected strike, credit and
  `CONSTRUCTED` set must match the archived selection exactly (receipt `construction.jsonl.gz`
  `58a91245…c9182de`); PCV2 status classes are mapped `CONSTRUCTED → FEASIBLE`, `NO_ELIGIBLE_PRACTICAL_SPREAD →
  SUPPORTED_NO_FEASIBLE_SPREAD`, `unavailable_market_input → MISSING_MARKET_DATA`, `invalid_calculated_quote → INVALID_PRICING`,
  `search_bound_or_invalid_tail → INCOMPLETE_SEARCH` (or `SUPPORTED_NO_FEASIBLE` if the full-universe rule proves it). Every
  status disagreement is **listed, counted and attributed to IR-1**, not forced to equal PCV2.
- **Proposed Common Selection Semantics** (layer 2): the table of §6.2 under the common cost (0.05), same inputs on both
  implementations. A disagreement here is a real algorithm difference unless the inputs or costs differ.
- Strike differences are never judged as algorithm differences until inputs, pricer parameters, costs and universe are
  proven identical.

## 7. Source authentication (read-only; no Track B result read)

Track B branch `track-b/initialize-market-research`, tip **`df5fb9b9daa658ffc5dbd18df80eedd935d07cd2`** (local = origin). Not
modified, not merged. Paths relative to `market-research/strategies/odte-spx-credit-spread/`.

| Item | Identity | Status |
|---|---|---|
| PCV2 configuration `studies/MR019-S01-…/pcv2.json` | commit `29818cc`; blob `a806c98bc7c2…`; SHA-256 `eeebcb001ede3dd1db606d9fcbf721f1ae5a29eb1cea188c7fddedf510b12aeb` | **VERIFIED** (equals the run's registration) |
| Specification `…/specification.md` | commit `29818cc`; SHA-256 `7f2f61a4d5ae79bb9bb0a066230d400f44b656464f437125398e00a6ed20d1f4` | **VERIFIED** (equals the run's registration) |
| Selection implementation `src/opportunities/unconstrained_selection.py` | in git from `97b9209` ("freeze PCV2 selection"); SHA-256 `a3334817c10c6d50…80d0` | **VERIFIED by content** |
| Frozen selection run `20261206T060043Z-10646a66f5` (sharedData `…/MR019-S01-…/runs/`) | status `completed`; `software_revision` **`29818ccc783a70adc26ddfc257af67dfc2200503`**; reproduction run `20261206T060130Z-adbe32b54a` gives the same three output hashes | **VERIFIED** |
| Run's recorded source hashes (6 files: `unconstrained_source`, `unconstrained_selection`, `practical_selection`, `practical_source`, `phase1/pricing`, `run_mr013_market`) | each equals the SHA-256 of the corresponding file at the Track B tip | **VERIFIED** |
| Implementation commit that **contains** the executed selection code | the run's base was `29818cc`, where `unconstrained_selection.py` does **not** exist; the executed code was uncommitted at run time and first committed in `97b9209`; identity is by file SHA-256 (as in M021), not by a clean implementation commit | **VERIFIED by hash; no clean-commit run** |
| Pricer revision `e3d817e652adf6fd55bff1ca8b357188e6ae7c1c` (2026-11-29, "Implement the ODTE-SPX credit spread strategy and research workflow") | commit exists; ancestor of both `main` and the Track B tip; it is the run's recorded `calculator.git_version` | **VERIFIED** |
| Pricing sources | the 10 pricing classes and `config/pricing-models.json` are **byte-identical (same git blob ids)** at `e3d817e6`, the Track B tip and Track A `main` (`BlackScholes 49b34ce18f`, `ZeroDteOptionPricer 98e61e0ff5`, `ZeroDteTime 716a4eabef`, `TimeParams 22efbf0035`, `BlackScholesParams aac7f12043`, `Inputs 259d80a275`, `NormalDistribution eb4f2bbbfe`, `OptionType a2c2c4229a`, `ParamKind 212ad2b3e2`, `SpreadDirection 426db47f38`; `pricing-models.json 1cf3bf0373`, SHA-256 `932458277ec0ab178bdc…`) | **VERIFIED** (source identity) |
| Pricing parameters | Track B reads `models.black-scholes` of that file; Track A's v3/v25 have no `settings.pricing` block and use the file's `defaultModel` (`black-scholes`) | same file: **VERIFIED**; same *values used at run time*: **UNVERIFIED** (not executed) |
| Track B spread valuation path vs Track A `SpreadPricer` | Track B values spread legs through `ZeroDteOptionPricer` via a harness; Track A uses `ResolvedPricer`/`SpreadPricer` | **UNVERIFIED** (needs the parity test) |
| Cost definition | Track A 0.05 per fill, commission 0; Track B 0.025 / 0.05 and $2 / $4 | **DIFFERENT** (§1) |
| Timestamps | Track A 5-minute step on candles delayed 5 minutes; Track B available-at second with a 10-second capture delay | **DIFFERENT; UNVERIFIED** how they map |
| Selection status logic | Track A (new) full-universe vs PCV2 monotonic heuristic | **DIFFERENT by design** (IR-1) |
| Valid days | Track A 146; Track B 148 sessions | **DIFFERENT** (§11) |

**No cross-Track parity is claimed.** Parity is a test to be run (§14) with identical market inputs, pricer parameters, costs
and universe. The run's `selection-freeze.json` was used only for its hash chain; no payoff, result or report was read.

**Evidence Use Record (proposed entry):** read: Track B specifications, configuration, selection code, run manifest hashes
and `software_revision`; shared: contract-construction mechanism and public pricing definitions; not read: any Track B
economic result of MR019–MR033; not used: Track B findings to set any Track A parameter.

## 8. Experimental arms

| Arm | Content | Costs / exits |
|---|---|---|
| **O** | v3 Official, unchanged | v3 |
| **A** | v25 Development, unchanged | v25 |
| **B** | A + Credit-based selection only (**primary candidate**) | v25 entry window (10:00–15:00), scoring, exits and costs unchanged |
| **C** | B + entry window 10:00–12:00 inclusive | exits and costs as B |
| **D** | C + Common Exit Policy (§2: TP 70%, stop 100% loss on `D`, 15:45) | complete exit-policy change; costs 0.05 / 0.05, commission 0 |

- B stays the primary candidate and is **not** replaced after seeing results. C and D measure further unification, not
  alternative candidates.
- Reports: B vs A; C vs B; D vs C; D vs A; B/C/D vs O. These are conditional version differences, not independent causal
  effects (credit selection changes which days enter, so the window and exit effects are conditional on it).
- Each arm run needs a separate explicit authorization; this document authorizes none.

## 9. Gamma Wall, admission and fallback semantics

Scoring (VWAP, trend exhaustion, gamma wall, VIX, positive gamma, ADD ±500), weights, threshold 5, direction rule and daily cap
are identical in all arms. The credit-selected strike is the one fed to the wall facts
(`callShortAboveWall = short ≥ callWall`, `putShortBelowWall = short ≤ putWall`).

- **Missing wall fact:** when a side has no `FEASIBLE` candidate its short strike does not exist, so the wall fact is absent
  → that rule is UNKNOWN → default NO_MATCH (no points). Under Delta selection a candidate almost always exists, so this is a
  *new* path. It lowers that side's score and may remove the side from eligibility. It is recorded as `wallFactMissing`.
- **Per decision (Arm B/C/D vs Arm A at the same step):** record strike change; wall fact missing; wall score change; total score
  change; direction change; admission (entry) change; entry-time change.
- **Not a fallback:** a direction change produced by the **existing scoring rules** reacting to the new strike or missing fact is
  a natural effect and is reported as such. **No new fallback direction** exists: the side is chosen from scores first
  (`ScoreEntryPolicy.choose`). If the chosen side has no `FEASIBLE` contract, the step is `NO_TRADE` and evaluation continues
  at the next 5-minute step until the window ends; the other side is never taken because of it. A test must prove a candidate
  on the other side is not used.
- Selection can change who enters, when and on which side; this is analyzed before any P&L is read.

## 10. Engine compatibility and implementation design (design only; no code touched)

- **Direction accepted:** an optional selection mode in `tradeevo-app` only; `tradeevo-core` is not changed.
- **Settings (all optional; absence = today's behavior):** `strikeSelection` = `DELTA` (default) | `CREDIT`; when `CREDIT`:
  `targetCredit` 1.10, `creditBandLow` 1.00, `creditBandHigh` 1.20 (required together, validated); `exitTriggerBasis` = `MARK`
  (default) | `ADJUSTED_DEBIT` (Arm D). `shortDelta` keeps its meaning under `DELTA`; under `CREDIT` it is ignored and a
  configuration that sets both a `CREDIT` mode and a conflicting `shortDelta` is **rejected** as ambiguous (to be decided at
  review, Q17). `OdteSettings` keeps strict validation: unknown keys rejected, ranges checked, `DELTA` configs need no new field.
- **Selector:** a `CREDIT` branch in `StrikeSelector` implementing §5 and §6 and returning the existing `Candidate` plus a
  selection record (status, reason code, evaluated count, unresolved count, in-band count) carried in the existing `facts` map
  (no change to the `Candidate` signature if avoidable). The long-leg delta and the short-leg delta are computed for the
  selected strike only, as diagnostics.
- **Evaluator / replay:** `Evaluator.exit` gains a branch on `exitTriggerBasis` (`D = M + slippage`, inclusive with tolerance);
  `BacktestReplay` fills, scoring, entry order and `TIME` handling are unchanged. `strategyHash` and v3/v25 outputs for configs
  that lack the new keys do not change.
- **Phases (each gated by a separate approval; none authorized now):** P0 approve revision 1 (decision table §16); P1 freeze the
  specification and test vectors; P2 an independent Python reference of §5–§6 as a test oracle (no production code);
  P3 TDD of the Java selector then of the exit basis; P4 compatibility, regression and parity runs; P5 formal runs of Arms
  A–D under the Standard Research Execution Protocol; P6 analysis and review.

## 11. Pricing foundation, calendar and cost / volatility axes

- **Two different axes:** *Volatility pricing sensitivity* changes the model value (Track A cells a/b; Track B `iv_factor`).
  *Execution cost sensitivity* changes fills and fees only (slippage, commission; Track B Baseline / Conservative). They are
  reported separately.
- **Identity:** selection is made in the Baseline cell (a1.0-b1.0) only; the four cells and every cost sensitivity revalue the
  **same frozen contract identity**. If a scenario re-selected strikes it would be labelled an **independent selection
  scenario**, never a pure valuation or cost stress (none is planned; Q7 PROPOSED).
- Track A's four cells: a1.0-b1.0, a0.6-b0.6, a0.6-b1.0, a1.0-b0.6; the cells are model sensitivities on the **same** days, not
  independent samples. Arm B's credit target is on the Baseline adjusted credit, so a < 1 cells have a lower realized credit than
  1.10 by construction; they are reported as such.
- **Proposed future common scheme (both Tracks, to be agreed by each Track separately):** one selection cell (Baseline); one
  Baseline cost line and one named cost-sensitivity line on frozen identity; one volatility-sensitivity line on frozen identity;
  every report prints all lines and names the worst.
- **Calendar:** Track A 146 valid days (2026-04-01 and 04-02 excluded: duplicate / out-of-order times → *unavailable market
  data* for Track A); Track B 148 sessions. The **common valid-day set** for any cross-Track comparison is the intersection =
  Track A's 146 days (Track B's range contains them); the two extra days are listed as Track-B-only. Classes: *valid no-trade
  day* (P&L 0, counted); *unavailable market data*; *ineligible session*; *unresolved position* (no payoff, not 0); a trade
  that is missing or cannot be valued is **never** counted as no-trade or zero return.

## 12. Risk diagnostics

Per decision and trade, original (Arm A) vs credit-based: entry credit (adjusted), entry SPX, entry VIX, short-leg delta,
long-leg delta, short strike distance, expected move (`spx·vix/100·√(minutesLeft/(252·390))`, existing definition),
distance / expected move, time to expiration. Descriptive reports: share of trades with delta > 0.10 (a classification, no
ceiling); distributions of credit and delta by VIX group; for delta > 0.10 trades the stop rate, 5- and 10-minute rapid-stop
rate (M021 definitions) and gross overshoot; fixed-window adverse movement and actual holding-window risk, **separately**.
Groups fixed now: VIX < 15, 15 ≤ VIX < 25, VIX ≥ 25 (Track B's existing bands; M021 had no VIX grouping — Q11); distance /
expected-move [0,0.5), [0.5,1.0), [1.0,1.5), [1.5,∞) (M021); delta ≤ 0.10 vs > 0.10. No best-delta / best-VIX / best-credit
search; no gate derived from these tables.

## 13. Pre-registered evaluation criteria (structure fixed now; no DA-1 numeric standard applied)

Judgments are reported **separately**; none implies another.

- **Practical Trading Suitability (primary purpose):** reported for Arm B (and C, D) *regardless of P&L*: share of decisions with a
  `FEASIBLE` contract; share with adjusted credit in [1.00, 1.20] (should be 100% of selected by construction — verified);
  distribution of selected credit around 1.10; status counts (all four non-feasible classes, with reason codes); delta and
  distance distributions by VIX; share of delta > 0.10; no fallback direction observed. This is a description of fit to the
  user's trading method, **not** an economic claim.
- **Historical Economic Advantage:** paired by day over the 146 days (no-trade days included) versus A and versus O; net P&L,
  expectancy per valid day and per trade, profit factor, maximum drawdown, win rate, worst 1 / 5 / 10 losses. Reported as
  "advantage", "none", or "inconclusive"; no claim without the groups below.
- **Risk Acceptability:** stop rate, rapid-stop rates, gross overshoot per stop and per trade, worst losses, delta > 0.10
  subgroup, fixed-window and holding-window risk. Worsening risk is reported and **cannot** be offset by a better P&L.
- **Development Adoption** and **Formal Strategy Adoption:** not decided by E023. Development Adoption needs a separate
  independent review; the Development Baseline is not upgraded. A021 / A022 unchanged.

| Gate group | Rule (structure; magnitudes marked UNRESOLVED need the user's approval before any economic result is read) |
|---|---|
| Integrity Gates | binary and zero-tolerance: v3/v25 regression identical, parity tests as specified, provenance bound, no sealed data, 0 trades with credit outside the band, equality tests pass |
| Decision Reach | feasible-decision share and per-status counts reported; a minimum share = **UNRESOLVED** (Q10); any IC2 / IP count must be explained before economics |
| Period Consistency | development (95) and reference (51) effects have the same sign; months shown; leave-one-month-out shown |
| Pricing Robustness | the effect has the same sign in all four cells; the worst cell is always shown; no cell is dropped |
| Economic Improvement | paired effect and its interval shown; a minimum size = **UNRESOLVED** (Q10) |
| Risk Tolerance | no worsening of stop rate, rapid-stop rate, overshoot per stop or worst-5 losses beyond a tolerance = **UNRESOLVED** (Q10); any worsening is listed |
| Trade Frequency | trades per day and entry-identity change (common / removed / new / time change / same-side / opposite-side replacement) reported; a bound on change = **UNRESOLVED** |
| Concentration | share of the improvement from the top days / one month / one side reported; a cap = **UNRESOLVED** |

Numbers are not borrowed from the unapproved DA-1 supplement and are not derived from v25's known results. Every look at the
shared days counts toward the cumulative-overfitting ledger.

## 14. Tests designed (none written; code gated by a later approval)

Existing configuration compatibility (configs without new keys load and behave identically); v3 / v25 historical regression
(byte-identical results); Delta selection regression; credit band boundary (1.00 and 1.20 included; 0.999999 / 1.200001
excluded); strictly OTM boundary (aligned spot gives ±5; non-aligned gives the adjacent strike); search completeness (all
universe strikes valued, outer end inclusive, non-monotonic credit curve still correct); deterministic tie-break (within
`1e-12` of the minimum deviation → farther OTM → ascending short/long; tolerance measured against the minimum); missing /
invalid pricing (each status and reason code reachable, IC2 provisional candidate not traded); CALL / PUT symmetry; Gamma Wall
missing fact (wall rule UNKNOWN → no points, flagged); direction selection (no fallback, other side never taken); exit trigger
equality (`D = 0.33` and `D = 2.20` at `C = 1.10` trigger; 0.329999 and 2.199999 do not); exit priority, missing mark,
`TIME_LATE`, `SETTLED_AT_CLOSE`, `UNRESOLVED`; cost accounting (slippage once, commission once, `C` and `D` per spread, not per
leg); entry window 25 points inclusive; **PCV2 parity** in two layers (§6.3): historical reproduction under PCV2 costs, then a
common-cost comparison of the two implementations with identical inputs, parameters and universe, comparing selected strikes,
adjusted credit and status.

## 15. Known limitations

Model prices, not fills; simulator skew / time scaling are assumptions; the same 146 days serve every study (dependence,
overfitting; arms are not independent samples); v25 was chosen after viewing E022; no forward validation; BACKUP NOT AVAILABLE;
removing the delta ceiling is a research condition, not evidence of safety; the common exit basis (`D`) differs from v3/v25
history, so Arm D is not comparable to C as a pure take-profit change; the common window and exit are **not** Track B's
current definitions, and no common foundation is claimed to exist; the status taxonomy differs from PCV2 by design (IR-1);
cross-Track clock and valuation-path parity is UNVERIFIED; observational diagnostics do not establish causes; small subgroups.

## 16. Decision table — revision 0 §18 (13 questions) and new items

| # | Question | Status | Decision / recommendation and reason |
|---|---|---|---|
| Q1 | Common entry slippage | **RESOLVED** | 0.05 per whole spread, entry and exit (user). Track B 0.025 kept as its historical definition; PCV2 reproduction uses PCV2 costs |
| Q2 | Target quantity | **RESOLVED** | Adjusted Entry Credit `C = min(width, a·G) − 0.05` (user) |
| Q3 | Entry-window end | **RESOLVED** | 10:00 ≤ t ≤ 12:00 inclusive, 25 points (user) |
| Q4 | Trigger basis and equality | **RESOLVED** | `D = M + 0.05`; TP `D ≤ 0.30C`, stop `D ≥ 2.00C`, inclusive (user); tolerance detail is Q15 |
| Q5 | Outer search boundary | **RESOLVED** | exact PCV2 construction (§5), not a constant (user) |
| Q6 | Status taxonomy | **RESOLVED in structure / PROPOSED in detail** | four statuses approved by the user; reason codes and the IC2 rule in §6.2 are proposals; IR-1 registered |
| Q7 | Selection under pricing cells | **PROPOSED** | select on Baseline a1.0-b1.0, revalue frozen identity in the other cells (consistent with the user's frozen-identity rule for cost stress; re-selection would be a separate labelled scenario). Recommended because it keeps v3/v25's cross-cell identity semantics |
| Q8 | Unresolved / missing exit data | **PROPOSED** | keep Track A engine semantics for E023 (hold on missing mark; `TIME_LATE`; `SETTLED_AT_CLOSE`; `UNRESOLVED` = no payoff, never zero), each counted separately; Track B's null-with-bounds convention stays Track B's. Cross-Track comparisons show both treatments |
| Q9 | Entry clock | **RESOLVED for Track A / UNRESOLVED across Tracks** | Track A keeps its 5-minute step with information available at the step (user). Whether Track B's +10-second available-at clock maps to it is UNVERIFIED; parity tests feed identical inputs. Recommend no cross-Track clock claim until Track B research addresses it |
| Q10 | Numeric criteria; Arm D | **Arm D RESOLVED (formal arm, user); numeric thresholds UNRESOLVED** | magnitudes in §13 need the user's approval before any economic read; recommend sign-and-consistency rules plus user-set magnitudes, none borrowed from DA-1 draft or v25 results |
| Q11 | VIX groups | **PROPOSED** | VIX < 15 / 15–< 25 / ≥ 25 (existing Track B grouping; none found in M021). Recommended because the user asked for existing groupings |
| Q12 | Common valid-day set | **PROPOSED** | Track A's 146 (= intersection with Track B's 148); the 2 extra days listed as Track-B-only / unavailable for Track A |
| Q13 | Long-leg delta | **RESOLVED** | recorded as a diagnostic (user), computed with the same inputs as the short leg; never a gate |
| Q14 | Common commission definition | **PROPOSED** | dollars per leg-fill, four fills round trip, outside triggers; all arms keep 0; a $2 per spread descriptive line may be shown, no new cost run |
| Q15 | Exact-equality tolerance | **PROPOSED** | `1e-12` inclusive tolerance on both triggers (same family as PCV2); recommended to avoid floating-point flips at exact boundaries |
| Q16 | Candidate found but unresolved quotes (IC2) | **PROPOSED** | `INCOMPLETE_SEARCH`, provisional candidate recorded, no entry; recommended because correctness cannot be proven without monotonicity |
| Q17 | `CREDIT` mode with a conflicting `shortDelta` | **PROPOSED** | reject as ambiguous in validation; recommended to keep strict configuration validation |

Nothing marked PROPOSED or UNRESOLVED is treated as approved.

## 17. Not authorized

Implementation; backtest or run of any arm; formal scoring; production engine or Shared Core change; changing v3 / v25 / ADD /
positive gamma; Development Baseline upgrade or rollback; M022 / M024 work; Track B branch changes; Paper Trading; parameter,
credit-target, delta or VIX search; commit; push; sealed data. This revision waits for review.
