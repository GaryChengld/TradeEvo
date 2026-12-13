# IRACS exploratory economic backtest: path and implementation plan

Status: **PROPOSED, FOR OWNER APPROVAL. Nothing here is authorized.** IR012, IR013 and IR014 remain NOT AUTHORIZED.
Date: 2026-12-13. Label for every result this plan can produce: **EXPLORATORY - NOT CONFIRMED, MODEL-PRICED**.
Basis: owner Option B after [S4 closure](../IR011-S4-readiness/s4-run-001-closure/s4-closure.md). No outcome value, option price path or post-entry bar was read to write this plan. The only data touched were outcome-free: raw-file structure (key names), the sealed Package C geometry (entry-time fields) and the sealed S3-C decision records (action, clock, side).

## 1. Bottom line

1. **The shortest practical path is a new, small Python research backtest that reuses the existing Java pricer, not Track A's engine.** It prices the sealed entry geometry again at each later 5-minute bar, applies the frozen 0.30 / 2.00 / 15:45 rules in the Baseline and Conservative scenarios, and reports each registered variant against V01.
2. **There is no data blocker for an exploratory model-priced study, but there is no market-price evidence either.** The archive holds SPX 5-minute bars and a VIX series, no per-strike option quotes. Every option value, and so every profit and loss, comes from the Black-Scholes model with the frozen configuration. The results can compare variants under one model. They are not tradable P&L.
3. **The actual blockers are authorizations and four owner decisions, not engineering** (section 8). The most important engineering gap is that no existing code can mark an open IRACS spread forward under the IRACS conventions. That is a small build (section 7).
4. **The registered task order has to be bent once, with your approval.** IR014 depends on IR013 (the Java strategy). The registered IR014 deliverables already put Python research results first and Java validation after, so the plan splits IR014 into A (Python research, now) and B (Java validation, after IR013). See section 7.

## 2. Can Track A's Backtest Engine be reused for IRACS?

**Not as the runner. Parts of it already are reused.**

| Requirement | Track A engine | Verdict |
|---|---|---|
| Option pricing | `ZeroDteOptionPricer` and `config/pricing-models.json` (Black-Scholes, VIX-scaled IV, skew) | **Reuse as is.** The Package C geometry bridge already calls it, and its identity is bound into the sealed geometry (`pricer sha256:57b53b70…12df`) |
| Entry decisions | `Evaluator` implements the V3 scoring and entry policy; `BacktestReplay` is package-private and drives it | **Not usable.** IRACS entries come from the S4 policies (V01, V03, V06, V11, V17, V21), already sealed in S3-C |
| Strike selection | delta-based (`StrikeSelector`) | **Not usable.** IRACS selects the short strike nearest a 1.10 unadjusted model premium (multiples of 5, width 10, target must be bracketed). This exists in `PackageCGeometryBridge` and in the sealed geometry |
| Scenarios | one slippage setting; `PriceScenario` scales time value, not the whole debit | **Cannot express Conservative** (credit `0.8r - 0.05`, debit `1.2m + 0.05`, $4 fee) |
| Exit rules | take-profit and stop on the adjusted debit, `exitBy` | Rules match (0.30, 2.00, 15:45). Marks differ: Track A carries up to 10 minutes of SPX/VIX and skips the exit if data are unusable; IRACS forbids carry and records UNRESOLVED |
| Costs | slippage 0.05, commission 0 | Baseline fee $2 and Conservative $4 are not settings in it |
| Data reader | `DayData` / `MarketView` | IRACS needs exact-bar observation with no carry (a reader that already exists on the Python side: `iracs.data`) |

The comparison table is in the [IR003 valuation contract](../IR003-pricing-construction/proposed-valuation-contract.md) ("Capability of existing code"). Conclusion: reuse the pricer, the pricing configuration and the Package C geometry. Build a small IRACS mark-and-exit module.

## 3. Verification of the requested economic inputs

| Item | Finding |
|---|---|
| **Historical option pricing data** | **None in the archive.** The 148 registered day-files hold SPX 5-minute candles, a VIX series, summary/GEX/flow ratios and an IV percentile, with no per-strike quotes or chains. 20 of the 148 days also hold recorded positions (not IRACS decisions); these are **not** used. All option values are model values. Per Track A's README the model is calibrated on 2026-11-02 to 11-19 quotes and over-states fills in earlier months (about 1.7x in its own April to July check; not re-verified here). Those calibration dates fall inside the sample, so the model is in-sample for them |
| **Strike selection** | Fixed by IRACS-CONSTRUCTION-0.3 and already executed for all 148 dates x 48 clocks x 2 sides (sealed C-S2, PRIMARY, 7,104 rows). 6,560 rows are VALID; 544 are UNKNOWN (`NO_VIX`). No row is infeasible or ineligible. Premium deviation from 1.10: median 0.073, 99th percentile 0.199, maximum 0.233 (4,300 rows deviate by more than 0.05; 2,096 by more than 0.10). Entry credit `r` (VALID rows): median 0.476, 10th to 90th percentile 0.344 to 0.616. These are entry-time geometry aggregates; no outcome was used |
| **Execution prices** | Baseline: entry credit `r - 0.025`, exit debit `m + 0.025`. Conservative: `0.8r - 0.05` and `1.2m + 0.05`. Both model-based, neither a market price (owner decision P5). Fill at the triggering mark's debit (zero delay, D1) |
| **Profit target and stop** | Target: adjusted debit `<= 0.30 C`. Stop: adjusted debit `>= 2.00 C`. Close-based 5-minute marks, no exit test at the entry bar, priority stop > target > time, both inclusive (1e-12). Deadline mark at the bar completing 15:45. A stop is a trigger, not a price: the loss can exceed 100 % of `C` |
| **Trading costs** | Fee $2 (Baseline) and $4 (Conservative) round trip, plus the scenario's price adjustments. Report gross and net |
| **Structural stress (algebra on the sealed geometry)** | Baseline: 0 of 6,560 rows start with the stop already met at an unchanged value; 2 have a structurally impossible target. **Conservative: 1,081 of 6,560 rows (16.5 %) start with the stop already met at an unchanged value, and 192 (2.9 %) cannot reach the target.** Conservative is therefore partly mechanical for about one geometry row in six. It is reported as a stress, exactly as registered; no parameter is changed to offset it |

Note the horizon mismatch to keep in mind: S4 scored "SAFE" over 120 minutes (SD-OUT-4). The economic exits run to 15:45 or an earlier trigger. The economic result is a different question from the one S4 answered.

## 4. What is evaluated (frozen before any outcome is read)

The registered primary variants and comparators only. No other variant, no tuning, no re-selection.

| Variant | Role | Sealed ENTER dates (of 148) |
|---|---|---|
| **V01** | **Primary benchmark.** Fixed 10:00 entry, geometry-gated | 132 (PCS 69, CCS 63); 16 days are NO_VALID_GEOMETRY |
| V03 | Designated primary ADR-only (R0, AD1, C1) | 67 |
| V06 | Designated primary ADR+NSLR | 74 |
| V11 | Primary predictor comparator (RALL) | 51 |
| V17 | Designated primary persistence | 67 |
| V21 | Designated primary evolution | 77 |
| V00 | Never-trade anchor (zero by construction) | 0 |

V21 is evaluated because it is a registered primary variant, with the same treatment as the others. It is **not** selected, favoured or reported first because of its S4 results. Variants are listed in registry order in every table.

## 5. Method

1. **Decisions are inputs, not outputs.** For each variant and date, take the sealed S3-C record `(action, clock, side)`. They are outcome-free and already hash-bound (`decision-seal.json` sha256 `da0df322c4c259c5da568eeba74325fefd5a8e5e75869497061b95d8530c5154`). Nothing is re-decided.
2. **Entry.** Join to the sealed Package C geometry by `(day, clock, side)`. Use its short and long strikes and raw credit `r`. Scenario credit follows section 3. If a decision says ENTER but the geometry is not VALID, record `ENTRY_NOT_EXECUTABLE`: it counts as no trade with zero P&L, is listed, and is never replaced.
3. **Marks.** At each completed 5-minute bar after entry up to the 15:45 bar, price the two legs again with the same Java pricer, the bar's SPX close and the VIX row of that time. Raw spread value `m = short - long`. A missing SPX or VIX bar gives no test at that clock. **No carry-forward.** Gaps are counted per trade.
4. **Exit.** First mark meeting the stop, else the target, else the 15:45 deadline mark. A missing deadline mark gives outcome `UNRESOLVED` with the loss bounded by `width - C` and the gain by `C`; these are reported as bounds, never filled.
5. **Both scenarios, side by side, unchanged.** Baseline is the primary; Conservative is the stress. Gross and net.
6. **Intrabar diagnostics.** Record whether a bar's high or low would have reached a threshold. Diagnostic only; no trigger uses them.
7. **Pre-specified sensitivity (recommended, owner decision D4).** Same marks, fill one bar later than the trigger. Zero-delay stops are optimistic; this costs one extra index and no new data.

## 6. Reporting (nothing dropped)

- **Full calendar (primary):** all 148 dates, every variant. A date with no entry contributes zero and stays visible. Report: trades, no-trade days by reason, win rate, total and mean net P&L per calendar date and per trade, worst trade, maximum drawdown, stop, target and deadline counts, UNRESOLVED count with bounds, mark-gap counts, both scenarios.
- **Comparable support (secondary, as registered in SD-EST-6 and SD-EST-10):** dates supported for every compared predictor, an outcome-free set from S3. Same metrics. This set is computed from decisions, never from P&L.
- **Paired differences against V01** on the same dates, in both populations. Intervals use the S4 block bootstrap settings (block 5, block 10 sensitivity, fixed seed written in advance), labelled descriptive. No verdict labels, no PASS/FAIL. Unfavourable results are reported at the same prominence as favourable ones.
- **Monthly and side splits**, descriptive, no verdicts (S4 showed that small subsets are degenerate).
- Every table states: model-priced, in-sample calibration dates, 148 previously seen dates, and the S4 verdicts unchanged.

## 7. Shortest path, with gates

| Step | Work | Size | Gate |
|---|---|---|---|
| 0 | Owner approves this plan | none | **Owner approval (you are here)** |
| 1 | **IR012-X**: a short frozen exploratory economic specification: this plan's sections 4 to 6 plus the decisions D1 to D5 in section 9. No new rules, no new thresholds | small, documents | Owner signs the spec; IR012 authorized for this scope only |
| 2 | **Build**: a small Java command that prices a list of `(spot, vix, time, strike, type)` legs with the existing pricer (same bridge style as `PackageCGeometryCli`), and a Python module for entry join, exits, scenarios and reports. Tests on synthetic days with hand-computed expected values, including stop and target equality, gaps, missing deadline mark and each scenario | medium | Covered by the IR012-X approval: this is research code in the IRACS folder, not the production Java strategy (IR013). Say so if you disagree |
| 3 | **Dry run on synthetic data only**; independent review of the code and tests; create-only output paths | small | Review accepted |
| 4 | **Outcome-read grant and IR014-A authorization**: one frozen run over the 148 registered dates, the same pattern as S4 (single run, create-only outputs, sealed receipt, no retry without approval) | none (decisions) | **Owner grant.** S4's grant is consumed |
| 5 | Run, verify, report both populations and both scenarios, stop for review | small | Owner reviews |
| Later | IR013 (production Java strategy), then **IR014-B**: Python/Java parity and the production-equivalent backtest contract (O7) | large | Separate authorizations |

**Why Python research first.** It is the registered O7 order ("preserved Python research results; validation of the Java strategy"). **What is bent.** The registry makes IR014 depend on IR013. This plan runs IR014-A before IR013. Your approval of the plan would record that split explicitly. If you prefer to keep the order, the whole path moves behind a full Java implementation and parity work, and the exploratory result arrives much later.

**Why no Python port of the pricer.** The Python module only does arithmetic on values returned by the Java pricer. This avoids a second pricing implementation and its parity risk during the research stage.

## 8. Blockers

**Actual (must be cleared before a result can exist):**

| # | Blocker | Cleared by |
|---|---|---|
| B1 | No authorization for IR012, IR013 or IR014 (all explicitly NOT AUTHORIZED) | Your approval of this plan, then the IR012-X signature (step 1) and the IR014-A authorization (step 4) |
| B2 | The S4 outcome-read grant is consumed; the economic run needs post-entry bars for the 148 registered dates | A new grant at step 4, scoped to the 148 registered dates and to SPX/VIX bars for repricing only. Dates after 2026-11-24 stay sealed |
| B3 | Open registry items must be frozen: minimum credit (T10), maximum premium deviation (T11/P2), mark-gap policy, deadline-gap handling | Decisions D1 to D3 below, recorded before any outcome is read |
| B4 | No code marks an open IRACS spread forward under IRACS rules (section 2) | Build at step 2 |

**Not blockers (limitations to state, not to clear):**

- No historical option quotes exist, so results are model-priced (section 3).
- The pricing model's calibration window overlaps the sample.
- The production liquidation contract is not needed for the research stage. It belongs to IR013.
- Python/Java parity is required for IR014-B, not for IR014-A.
- Rawdata has 11 files after 2026-11-24 (to 2026-12-10). They stay unopened.

## 9. Owner decisions needed to freeze the specification

| ID | Decision | Recommendation (not applied until you decide) |
|---|---|---|
| D1 | Minimum credit (T10) | **None**, as in valuation amendment 001. Report the small-credit counts instead. The sealed geometry has credit as low as 0.104 |
| D2 | Maximum premium deviation (T11/P2) | **None**: the sealed maximum deviation is 0.233 and a cap chosen now would be chosen with the geometry in view. Report the deviation distribution per variant |
| D3 | Mark-gap handling | As registered: no carry, no test at a gap, count gaps; missing deadline mark gives UNRESOLVED with bounds |
| D4 | Add the one-bar-delayed fill sensitivity | **Yes** |
| D5 | Bootstrap for economic differences | Descriptive only, S4 settings, no verdict labels |

Also confirm: the variant list in section 4 is final, and V01 is the benchmark every table is read against.

## 10. Controls against look-ahead and outcome-driven selection

- Decisions come from the sealed S3-C file before any P&L exists. The file's hash is recorded in the spec.
- The variant list, scenarios, thresholds, bootstrap seed and report layout are frozen in the signed spec before the grant. After the run, none is changed, added or dropped.
- A mark at time `u` uses only the bar completing at `u` and the VIX row of the same time; no later bar, no carry, no look-back repair.
- The entry uses the sealed geometry, computed from information at the entry clock only.
- Dates after 2026-11-24 are never opened. The 20 recorded real positions are not used.
- One frozen run. A failed run is not retried without approval. No parameter, threshold or variant is touched after seeing a result.
- Worst cases, negative variants and no-trade days appear in the report at the same level as the best ones.

## 11. Evidence references

- Registered protocol and variants: `research/IR011-S1-protocol-preparation/amendment-001/` (`protocol.md`, `variant-registry.md`, `comparison-registry.md`, `confirmation-plan.md`).
- Valuation and construction: `research/IR003-pricing-construction/proposed-valuation-contract.md`, `proposed-construction-contract.md`, `specifications/valuation-amendment-001.md`, `-002.md`, `construction-amendment-002.md`.
- Sealed geometry: `PKC-C-S2-001` (final seal `131c1144…2ab9`, 148 dates, 7,104 PRIMARY records, pricer `57b53b70…12df`).
- Sealed decisions: S3-C `RUN-006` `decision-seal.json` (`da0df322…5154`, 3,848 records, 26 variants).
- Track A engine: `strategies/odte-spx-credit-spread/README.md` and `tradeevo-app/.../strategies/odtespx/`.
- IRACS pricer bridge: `tradeevo-app/.../strategies/iracs/PackageCGeometryBridge.java`.
- Task definitions: `task-list.md` (IR012 to IR015 and the owner dispositions P1 to P10, T10 to T13, O7).
