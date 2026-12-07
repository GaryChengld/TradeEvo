# E023 — Credit-based Strike Selection & Common Trading Foundation: FINAL DESIGN (freeze record)

- **Status: DESIGN FROZEN (2026-12-07), by the user's conditional instruction "E023 Design Finalization and Conditional
  Implementation Authorization".** The freeze is recorded by the SHA-256 of this file, kept in `research-index.md` and in the
  Design Freeze Commit message. Revisions 0, 1 and 2 are kept unchanged as history; this final design **adds** decisions and
  governs where it differs. Revision 2 (`E023-design-revision-2.md`) remains the base text for every definition not changed here.
- **Freeze is not an economic authorization:** no formal run, scoring, Coverage, parity or economic read of any candidate is
  authorized. v3 = OFFICIAL BASELINE; v25 = DEVELOPMENT BASELINE — UNVALIDATED. Arm B is the only formal primary candidate.
- **Standing limitations:** BACKUP NOT AVAILABLE; v25 UNVALIDATED; cumulative overfitting risk; shared-data statistical
  dependence; option pricing simulator limitations; observational-diagnosis limitations; A021 / A022 unchanged; Paper Trading DEFERRED.

## 1. Candidate versions and configurations (user, 2026-12-07)

| Version | Arm | Content |
|---|---|---|
| v26 | B — Credit-only | v25 with Credit-based selection; v25 window (10:00–15:00), scoring, exits, costs unchanged |
| v27 | C — Credit + Entry Window | v26 + `entryEnd` 12:00 (10:00–12:00 inclusive) |
| v28 | D — Common Trading Foundation | v27 + `takeProfitFraction` 0.30 + `exitTriggerBasis` `ADJUSTED_DEBIT` |

- **Numbers unoccupied:** no committed configuration or document uses version 26, 27 or 28 (checked: repository `strategies/`
  JSON and all docs, all local and remote branches).
- Four pricing cells per version (a1.0-b1.0, a0.6-b0.6, a0.6-b1.0, a1.0-b0.6) = **12 new configurations**, derived key-by-key from the
  committed v25 cell files in `experiments/E022/`. v3 and v25 files are not modified.
- **Explicit `shortDelta` is removed** from every `CREDIT` configuration (the key is explicit in v25; a `CREDIT` configuration that
  carries it is rejected, §5). No other delta limit is introduced. The exact difference and SHA-256 of every file are recorded in
  `experiments/E023/configuration-manifest.json` at implementation (file hashes are produced after the files exist).

## 2. Decisions recorded

| # | Decision |
|---|---|
| Q18 Unresolved positions | A valid no-trade day = 0. An unresolved position is **not** a no-trade day and is never counted 0. Complete-case analysis is descriptive only, with the missing reasons kept. If a Base paired day is indeterminate → G4 = **INDETERMINATE** and **HISTORICAL ECONOMIC ADVANTAGE cannot be issued**. A non-Base scenario with unresolved results is never counted as passed. Natural data insufficiency is distinguished from an integrity defect; an integrity defect is **STOP** |
| Q19 Decision Reach | Reported as two separate quantities: **Entry Identity Reach** and **Lifecycle Reach**. The formal E6 for Arm B uses **only** the frozen entry-identity definition (side, short, long, entry time, or no-trade status differs from Arm A), never exit changes. Arm D additionally reports Exit Reason Changes, Exit Time Changes and Lifecycle Changes (no economic result read; they are post-entry lifecycle outcomes, not entry coverage) |
| Q20 Tolerance | price 1e-12 option points; economic USD 1e-6; rates exact rational. Strict positive improvement means `> +1e-6 USD`; inclusive thresholds follow the frozen comparison functions (`x ≥ T − 1e-6`, `x ≤ L + 1e-6`). The credit band is exact, never widened. **Deterministic ordering:** the tie rule is measured against the **minimum** deviation (`dev − minDev ≤ 1e-12`), not pairwise between neighbours, so the result is independent of iteration order and no tolerance chain exists; deviations are computed in exact decimal (`BigDecimal.valueOf`) |
| Q21 Maximum Drawdown | cumulative daily net P&L in date order, start 0, every valid no-trade day included. Combined = 146 continuous days; Development and Reference are computed separately from 0; the two are never added. With an unresolved paired day the drawdown is `NOT COMPUTABLE`, never invented |
| Q22 Low event count | minimum support: Combined ≥ 20 entered trades; Development and Reference ≥ 10 each (otherwise no risk-support judgment for that period); per-stop severity metrics ≥ 5 stop events. Insufficient → `LOW EVENT COUNT`; no stops → `NO STOP EVENTS`; no denominator → `N/A`. These are minimum support / interpretation limits, **not** proof of statistical power, and do not change E5 or R1–R8. If a numerical risk test passes but support is insufficient the report says "numerical pass, support insufficient" and **never** claims risk validated. **G2 with no entered trade = `NOT ASSESSED`** (an empty set is never "100% compliant") |
| Pricing scenarios | selection is performed in the Base cell; the other three cells hold the **same entry identity** and only revalue and apply the specified exits. No re-selection, no credit-band re-check: non-Base entry credit may fall outside 1.00–1.20. The G2 band standard applies to the Base selection. `a` and `b` are applied once. In the engine every cell is a separate run, but selection, wall facts, scores and entry identity are functions of market data only (selection uses `a = 1`, `b` is never used before entry); a test proves identical entries across the four cell settings. Whether the four identities are fully identical on historical data is verified in the later Coverage stage; any difference there is a **G1 failure**. Cells are not independent market samples. v3 / v25 pricing semantics are unchanged |
| G1–G4 | as revision 2 (G1 Research Integrity; G2 Practical Trading Suitability; G3 Risk Acceptability R1–R8; G4 Historical Economic Evidence E1–E7). E5: N_A = 105 → 84–126 trades (floor/ceil of 80%/120%); E6: Combined ≥ 10, Development ≥ 3, Reference ≥ 3 changed days; E2: ≥ 2 USD per valid day = 292 USD over 146 days. Arm B primary; C / D secondary staged; C / D are not cancelled by a B failure; any substantive integrity failure stops all |

## 3. The five questions without a full body in revision 2 (Q6, Q7, Q8, Q11, Q12)

Each was reviewed against the user's list of changes that **must stop** (overall research, candidate definition, pricing model,
economic evaluation, trading rules, integrity gates). None of the five changes any of them; each is therefore written into the
freeze as a technical implementation of an approved definition, with the determination recorded here and open to review in
the Implementation Review. They are marked **FROZEN (technical determination)**, **not** "RESOLVED by the user".

| # | Original question | Revision 2 recommendation | Basis | Effect on implementation / evaluation | Frozen decision |
|---|---|---|---|---|---|
| Q6 | What statuses does a decision have, and when? | four statuses with reason codes MD1–3, IP1–3, IC1–3, NF1 and the ordered procedure of revision 2 §11 (incl. class `STRUCTURALLY_INELIGIBLE`) | the user approved the four statuses and the Q16 rule; codes and order only implement them; IC3 (outer-end credit still above the band ⇒ cannot prove none) is the conservative reading of "only a complete search may prove no candidate"; no status other than `FEASIBLE` ever enters a trade | selector returns the status and reason code; G2 reports the rates; no trading rule changes | **FROZEN** as revision 2 §11, unchanged |
| Q7 | Is selection repeated in each pricing cell? | select once in Base; revalue frozen identity elsewhere | the user decided this in the final instruction (§8) | selector ignores `priceScenario`; four cells share identity | **RESOLVED by the user** (listed here for completeness) |
| Q8 | How are missing exit data, late exits, close and unresolved handled? | keep the existing Track A engine semantics, counted separately (hold on missing mark; `TIME_LATE`; `SETTLED_AT_CLOSE` at intrinsic; `UNRESOLVED` = no payoff) | the user asked to keep v3 / v25 history; Arm D changes only the trigger basis, not these paths; Track B's null convention stays Track B's | no new code path beyond `exitTriggerBasis`; unresolved handled per Q18 in the evaluation | **FROZEN** as revision 2 §9 |
| Q11 | Which VIX groups? | VIX < 15, 15–< 25, ≥ 25 (Track B's existing diagnostic bands; Track A has none on record) | the user asked to reuse existing groupings and to freeze any new one in advance | diagnostics only; no gate or threshold depends on it; no group search | **FROZEN** as a diagnostic grouping |
| Q12 | Which common valid-day set? | Track A's 146 days | **verified today:** Track B's 148 research dates equal the 148 raw-file names in 2026-04-01..2026-11-24 (run manifest `dates`); Track A's 146 days are those 148 minus 2026-04-01 and 2026-04-02 (duplicate / out-of-order times). The 146 are a subset of Track B's 148 | cross-Track comparison uses the 146; the two days are listed as Track-B-only, unavailable for Track A | **FROZEN** (set relation verified) |

## 4. Q9 and the cross-Track items that stay open

**UNVERIFIED, carried into the freeze, not closed:** the parameter values used at run time by each side; the spread-valuation path
(Track B harness vs Track A `SpreadPricer`); the mapping between the 5-minute step and the +10-second available-at clock.
Source identity (pricing classes byte-identical; PCV2 runtime base `29818ccc…`, selection code first committed `97b9209`, pricer
`e3d817e6…`) is verified; **identity is not run equivalence**. The frozen PCV2 run used uncommitted selection code. No cross-Track
parity and no unified Common Trading Foundation is claimed. The three validation levels (§7) state what can and cannot be shown.

## 5. Configuration contract (frozen)

- `strikeSelection` ∈ {`DELTA` (default when absent), `CREDIT`}; `exitTriggerBasis` ∈ {`MARK` (default), `ADJUSTED_DEBIT`}.
- `CREDIT` requires `targetCredit`, `creditBandLow`, `creditBandHigh` (finite, `0 < low ≤ target ≤ high < width`) and **rejects any
  explicit `shortDelta` key**; the parser's historical default 0.10 is never applied as a limit in `CREDIT`. Unknown values and
  credit parameters under `DELTA` are rejected. Old configurations need no new field. `tradeevo-core` is unchanged.
- Result manifests mention the new settings only when they are non-default, so existing outputs and `strategyHash` of old
  configurations do not change.

## 6. Implementation scope (frozen; any wider production change is a STOP)

`tradeevo-app` only: `OdteSettings` (+ two enums), `StrikeSelector` (`CREDIT` branch and a detailed selection record),
`Evaluator` (selection record into facts for `CREDIT`; `ADJUSTED_DEBIT` branch in exit triggers), `ResultJson` (non-default
assumptions) and tests. Not changed: `tradeevo-core`, the option pricing simulator, market-data collection, scoring rules,
`BacktestReplay` fills, Track B, any v3 / v25 file.

## 7. PCV2 compatibility levels

- **Level 1 — PCV2 Historical Reproduction** (PCV2 costs, PCV2 status semantics): needs the archived historical decisions; this is a
  historical-data run and is **not** authorized now. Planned for the post-review stage. Until then: not run, **not PASS**.
- **Level 2 — Matched-input Selection Comparison** (identical market inputs, clock, pricing parameters, costs, search range): this
  round supplies **synthetic** matched inputs only: the Java selector is compared with an independent Python oracle that calls
  Track B's own `otm_grid`, `nearest` and `choose` (loaded read-only from the Track B git objects, no Track B file changed) on
  identical synthetic quote tables. This shows selection-logic agreement on synthetic inputs, **not** run equivalence.
- **Level 3 — Common Foundation Semantic Verification:** the revised status logic (IR-1) and inclusive-window and exit semantics
  verified by synthetic tests with independently computed expected values.
- If a required source were missing so that a formal integrity gate cannot hold → STOP (none is missing now).

## 8. Authorization boundary after the freeze

Authorized this round (user): design freeze commit; the limited `tradeevo-app` implementation; synthetic tests and mutation
tests; the 12 configurations; the implementation commit (local). **Not authorized:** any historical-data candidate run, formal
scoring, reading candidate economic results, Coverage / parity / regression on historical data, Development Baseline change,
Track B change, Paper Trading, sealed data, push.
