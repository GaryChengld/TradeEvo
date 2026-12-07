# E022 — ADD Confirmation Threshold & Neutral Zone: research design

- **Status: revision 2 (2026-12-06), frozen before any real coverage.** Revision 0 was approved with all of E22-Q1 to
  E22-Q11 (user, 2026-12-06). Revision 1 (§21) records those decisions with exact definitions. Revision 2 (§22) adds
  the supplementary verification the user required before the implementation commit. Sections 1–20 are revision 0 and
  stay as written; §21 governs where it is more precise, and §22 governs where it is more precise than §21. No real
  data has been read for E022 beyond the design-stage ADD source check (§4.2).
- **Authorization (user, 2026-12-06):** E008 closing accepted (A033, commit `a8f9d36`). After the supplementary
  verification of §22: the local implementation commit, a fresh clone, one Phase 2A outcome-free coverage run, and a
  conditional Phase 2B (parity and candidate runs, equality only). Stop after Phase 2 and wait.
- **Not authorized:**
  - Phase 3 formal scoring; reading any candidate economic summary;
  - engine production code changes; changing raw data or repairing the contaminated ADD points; dynamic thresholds;
  - changing 150 / 300 / 500, the ADD weight or the score threshold; parameter search; any change to v3; adopting
    v22–v25;
  - starting M019–M021 or other research; randomizing other rules;
  - push; sealed data (after 2026-11-24).
- **Precondition:** E008 is closed (A033, 2026-12-06). This design cites E008 through A033 and its frozen records,
  bound by SHA-256.
- **From:** E008 Phase 3 (MIXED / INCONCLUSIVE, M4): the ADD-binding trades carry the loss, but removing ADD entirely
  is not supported (user, 2026-12-06).
- **Category:** RULE_ENHANCEMENT, exploratory, opened data. One primary candidate (arm C). No result can change v3 or
  replace the A021/A022 validation protocol.
- **Fixed context:** v3 stays the official baseline. A021/A022 and the seal are unchanged. Track B is not affected.
  M019–M021 stay BACKLOG.
- **Inputs read for this design:**
  - the E008 frozen design (revision 2), its implementation (`AddOverride*`, `e008-replay.py`, `e008-score.py`) and
    the E008 Phase 2 / Phase 3 records;
  - A016 (M002), A021, A022, A032 (M018), the lessons learned and the research index;
  - the v3 configuration and engine source (`ScoreEntryPolicy`, `MarketView`, `DayData`);
  - the collector's source (`0DTE-Copilot/tools/tv_feed.py` and its history), for the ADD field definition;
  - a design-stage ADD source check on the raw data (§4.2): provenance verified first, ADD values only, no outcome.

## 1. Experiment ID and name

- **E022 — ADD Confirmation Threshold & Neutral Zone Study.**
- E022 is the next free E number: E001–E021 are used or reserved (E013 and E014 are reserved and unbuilt), and "E022"
  appears only in A029 and the lessons as "no E022 was opened".
- **Strategy versions** (experimental configurations, not candidates for adoption): **23** = arm C (±150), **24** =
  arm D (±300), **25** = arm E (±500). Version 22 is E008's ADD ablation (arm B) and is reused, not rebuilt.

## 2. Question and background

**Question:** in v3's score, should ADD earn its 1 point only when breadth is clearly on the trade's side, rather than
whenever its sign is?

**What E008 found** (base cell a1.0-b1.0, 146 valid days; Phase 3 records, §10):
- 57 of v3's 111 trades are **decision-binding** on ADD (without the ADD point, the OPEN at that step does not
  happen). Net −531.0 USD; the other 54 trades +817.2.
- Stop rate: binding 38.6 % against 22.2 % for the 54 others. Gross stop overshoot of the binding trades is 658 of
  843 USD (78.1 %).
- Removing ADD entirely (arm B, v22): net 286 → 794, maximum drawdown 1058 → 323, overshoot 843 → 353, trades
  111 → 87.
- But arm B improves development and worsens reference in all four pricing cells, the paired daily interval contains 0
  (NOT DISTINGUISHED), retention is 78 % (< 80 %), and E008 is MIXED / INCONCLUSIVE.

**Therefore ADD is not removed.** E022 tests a narrower change: whether the 1 point should require a minimum breadth
strength. Only the numeric condition of the two ADD rules changes.

**Known before this design (stated so the result is read correctly):**
- The hypothesis was formed after E008's outcomes on the same 146 days were read. Arm C removes a subset of the very
  trades whose aggregate is known to be −531. A positive arm C result is therefore partly anticipated and is at most
  an exploratory screen. Only forward validation under A021/A022 can test it.
- Which subset arm C removes (by ADD strength) is unknown until the coverage. The economic outcome per strength band
  has not been computed.

## 3. Research hypotheses (all to be tested; none assumed)

| ID | Hypothesis | What it predicts in the data (observational) |
|---|---|---|
| H1 | Weak confirmation: ADD near 0 gives little directional confirmation | binding trades with 0 < S ≤ 150 do worse per trade than those with S > 150 |
| H2 | Strong confirmation: ADD with directional strength confirms better than its sign | per-trade quality rises from 0 < S ≤ 150 to the 150–500 bands |
| H3 | Excessive confirmation: extreme ADD may mean an over-extended move and reversal risk | the S > 1000 (and 500–1000) bands show worse quality, more stops or larger overshoot than 150–500; monotonic improvement with |ADD| is not assumed |
| H4 | Neutral zone: a no-point zone removes low-quality deciding points while keeping more trades than deleting ADD | arm C improves on v3 and keeps ≥ 80 % of trades, with a better return-risk balance than arm B |

- **Related prior evidence:** A016 found |ADD| associated with a larger coming excursion (a risk CANDIDATE, ρ̄ 0.121,
  8/8 cells), and the ADD level not predictive of direction. This is one reason H3 is kept: strong ADD may mark
  larger moves, not better direction.
- The strength groups (§6) are observational. A difference between groups is not the causal effect of ADD strength.

## 4. ADD source definition

### 4.1 Field, unit, as-of and validity (confirmed from source)

| Item | Confirmed |
|---|---|
| Source | TradingView symbol `USI:ADD` (NYSE advancing minus declining issues), the close of the latest completed 1-minute bar, polled every 5 minutes at :x0:10 (`tools/tv_feed.py`) |
| Stored as | `market_data.other_indexes_history[].add`, with `time` = the bar's start minute (README "Timestamp conventions", D013) |
| Unit | a count of issues (signed integer), roughly ±3,000 possible; the collector rejects values outside ±5,000 since 2026-09-14 |
| Level or change | **level**: the engine fact `add` is the latest value itself. `addChange30m` exists but v3 does not use it. E022 uses the level only: not a change, momentum or moving average |
| As-of | `MarketView.latestAdd`: the latest point with a non-null `add` and `time ≤ T`. Its age is T minus the point's time |
| Validity | VALID when the age is ≤ `maxAddAgeMinutes` = 10; else STALE; MISSING when no point exists. Only VALID publishes the fact `add` |
| Missing or invalid ADD | the fact is absent, so both ADD rules are UNKNOWN, which v3 scores as no match (`onUnknown` NO_MATCH). The entry gate (`requiredForEntryValid`) also blocks any entry at that step. **Never read as ADD = 0** |
| Rules in v3 | `call-add-weak`: `add < 0` → 1 CALL point; `put-add-strong`: `add > 0` → 1 PUT point. ADD = 0 gives neither |

**Collector history that bears on ADD** (from `0DTE-Copilot` commits; no change is made to collection):
- **Before 2026-04-20** (commit `76ed66a`) points were stamped with the poll's wall-clock time, not the bar's own
  time. TradingView index data is about 5–7 minutes delayed, so on 2026-04-01..04-17 the label overstated how recent a
  value was by those minutes. This does not create look-ahead (the value is older than its label), but the freshness
  check is looser on those days.
- **Before 2026-09-14** (commit `d3c3b48`) the three symbols were fetched in parallel on one connection, and a reply
  could land in the wrong field. The design-stage check (§4.2) found this in the ADD field.

### 4.2 Design-stage source check (outcome-free; done for this design)

- **Order:** the frozen E008 provenance record (`E008/phase3/provenance.json`, SHA-256 `d4c66899…`) was hash-checked;
  then the SHA-256 of the 148 raw files 2026-04-01..2026-11-24 was recomputed and matched its overall hash
  `90076494…`; only then were the files parsed. No file after 2026-11-24 was opened.
- **Read:** `other_indexes_history` only (time, add, vix, tick). No candle, trade, rule result, price or P&L.
- **Record:** [E022/design-add-source-check.py](E022/design-add-source-check.py) (SHA-256 `50362d91…68496ccef`) and
  [E022/design-add-source-check.json](E022/design-add-source-check.json) (SHA-256 `d5d87354…a9b60d86`).

| Check | Result |
|---|---|
| Points before 16:00 / with a numeric `add` | 11,839 / 10,882 |
| Days without any ADD point | 3 (2026-04-07, 04-14, 05-05): no valid ADD, no entry, same in every arm |
| Values outside ±5,000 | 0 |
| Scale by month (|ADD| from 09:30, median / max) | Apr 355 / 2,052; May 669 / 1,730; Jun 462.5 / 1,462; Jul 519 / 1,543; Aug 543 / 1,669; Sep 775 / 1,684; Oct 591.5 / 1,799; Nov 1–24 1,292 / 2,039 |
| **Non-integer values (VIX-like, 15.26–17.97)** | **10**, all between 2026-06-17 and 2026-08-21, i.e. before the 09-14 fix; 2 of them equal the same point's VIX exactly |
| `add` equal to the same point's TICK | 5 integers (0, −93, −28, −6, 168): consistent with chance coincidence (a few are expected among about 10,900 pairs of integers spread over thousands of values); not treated as contamination |

**Conclusions:**
- **No change of scale.** Every month is an integer count of the same order of magnitude. The monthly level of
  |ADD| does vary (November's median is about twice the others), so the share of steps inside a fixed neutral zone
  will differ by period. This is a property of the market sample, reported in the coverage, not a unit change.
- **Contamination exists.** 10 ADD points hold a VIX value. In v3 each is a VALID ADD of about +16, so it gives the
  PUT point when it is the latest point. Under arms C–E such a value falls in the neutral zone.
  - This is the ADD-field side of D008 (A004: the collector wrote other indexes into the VIX field). The VIX side
    is caught by E001's validation; the ADD field has no such validation, so these points reach v3's rules
    unchanged. It is recorded here as a finding, not as a new diagnosis; whether to open one is the user's decision.
  - **Treatment (proposed, E22-Q3):** kept as recorded, in every arm, as in v3 (data policy of 2026-12-02: unreasonable
    data is ignored rather than repaired, and E022 does not change data, the ADD definition or its validity). No
    point, day or trade is excluded.
  - **Reported:** the coverage flags each window step whose effective ADD is one of these points and reports every
    v3 or candidate entry and every changed decision that depends on one (§7.6). Any part of the result that comes
    from a contaminated point is labelled as such.
- The 2 TICK-like and 3 missing-ADD days need no treatment beyond counting.

## 5. Arms

| Arm | Content | CALL point | PUT point | Source |
|---|---|---|---|---|
| A | v3 (official baseline) | ADD < 0 | ADD > 0 | the four pinned v3 runs (§10) |
| B | ADD ablation, v22 (weights 0), threshold 5 and the valid-ADD gate kept | never | never | E008's verified v22 CLI runs (§10); not rerun |
| **C** | **threshold 150 (primary candidate, version 23)** | **ADD < −150** | **ADD > +150** | new engine runs |
| D | threshold 300 (sensitivity, version 24) | ADD < −300 | ADD > +300 | new engine runs |
| E | threshold 500 (sensitivity, version 25) | ADD < −500 | ADD > +500 | new engine runs |

- **Neutral zone** of arm C: −150 ≤ ADD ≤ +150 gives no ADD point to either side (D: ±300, E: ±500). The boundary
  value itself is neutral (strict inequalities).
- **The neutral zone is a no-point zone, not a gate.** It never blocks an entry. If the other rules reach the
  threshold, the entry is taken as in v3.
- **The only change:** the `value` of the two `Compare` rules (`call-add-weak`: 0 → −T; `put-add-strong`: 0 → +T).
  Kept in every arm: rule names, operators, actions, weights (1), `onUnknown`, the threshold 5, all other rules
  (VWAP, gamma wall, exhaustion, VIX, positive gamma), strike selection, delta, width, entry window, one entry per day,
  take-profit, stop, the 15:45 exit, slippage, commission, pricing, `maxAddAgeMinutes` and the valid-ADD entry gate.
- **The primary candidate is fixed as C.** D and E are sensitivity arms only. If C fails and D or E does better,
  that is a hypothesis for a future, separate study, never an adoption or a re-designation.

### 5.1 What a higher threshold can and cannot do (derived from `ScoreEntryPolicy`; verified in coverage)

v3 opens at the first window step where a side reaches 5 and is not tied with the other side, and the chosen side's
candidate is priced above the slippage. A threshold T only removes ADD points (an ADD point under T is also one under
0). So, step by step:
- **At v3's own entry step** (side S): the OPEN is kept unless S loses its ADD point (0 < strength ≤ T) and then
  either falls below 5 or ties the other side. **The side cannot flip** there (the other side could only lose a
  point). The trade is then removed at that step.
- **ADD point removed ≠ entry decision changed.** A trade can lose its ADD point and still open (score stays ≥ 5 and
  untied). Only the 57 E008-binding trades can lose their entry at their own step.
- **Earlier entries are possible.** A step that v3 skipped as TIED (both sides ≥ 5, equal) becomes an OPEN when the
  side holding the ADD point loses it under T. The earlier entry is then on the side **against** that (weak) ADD.
  It can displace a non-binding v3 trade. Higher thresholds must not be assumed to only remove or delay trades.
- **Added trade days are possible** by the same tie-break on a day without a v3 trade.
- **Later entries:** after a removal, a later step may open on either side.

## 6. Directional ADD strength and groups (fixed now)

- **Definition:** for a CALL, S = −ADD; for a PUT, S = ADD. S > 0 means ADD supports the side; S < 0 means it
  opposes it. S is defined only when ADD is VALID; otherwise it is "ADD not valid", never 0.
- **For a trade:** S is read at the trade's entry step, from the same ADD value the engine used (trace `facts.add`).
- **For an evaluation step** (no side): S is reported for both sides, i.e. the distribution of ADD itself, with the
  sign convention stated.
- **Groups (fixed, not changed after the distribution is seen):**

| Group | Range | Point under v3 / C / D / E |
|---|---|---|
| G≤0 | S ≤ 0 | none in any arm |
| G1 | 0 < S ≤ 150 | v3 only |
| G2 | 150 < S ≤ 300 | v3, C |
| G3 | 300 < S ≤ 500 | v3, C, D |
| G4 | 500 < S ≤ 1000 | all four |
| G5 | S > 1000 | all four |

The thresholds 150, 300 and 500 are not changed after the distribution is read.

## 7. Outcome-free coverage (Phase 2, when authorized; before any economic result)

### 7.1 Order (the E008 deviation is not repeated)

**Verify provenance → parse → project → coverage → execute → score.** Every SHA-256 of §10 and §11 G0 is checked
before any record is parsed. Any new provenance deviation stops the study.

### 7.2 Inputs

- The pinned v3 base run `20261204-011356-60461730` (trace on), parsed through E008's allowlisted, outcome-free
  projection (`outcome_free_view`), extended by an allowlisted read of `facts.add` and `quality.add` per window step
  (§8.2). No trade P&L, exit, mark or path field is read.
- E008's frozen coverage `coverage-full.json` (SHA-256 `3dfa234d…`), for each v3 trade's E008 binding verdict.

### 7.3 ADD strength distribution

For each population, the count and share per group (§6), and min, P10, P25, median, P75, P90 and max of S
(quantile type 7, as in E008):
1. the 111 v3 trades;
2. the 57 ADD-binding trades (E008 G1);
3. the 17 ADD TRUE but not binding (E008 G2);
4. the 37 own-side ADD not TRUE (E008 G3);
5. all window steps with a VALID ADD (146 days × 61 steps, less the invalid ones, counted).

Each by: combined, development, reference, CALL, PUT, and entry hour (the 10:00 step separately, then 10:00–10:55,
11, 12, 13, 14:00–15:00). Populations 2–4 must sum to population 1 (checked).

### 7.4 Binding and reach, per arm C, D, E (whole-day replay of the first eligible OPEN, all 146 days)

| Count | Definition |
|---|---|
| ADD TRUE, v3 / arm | steps (and v3 trades) where an ADD rule is TRUE under v3 / under T |
| Neutral-zone steps | VALID ADD with |ADD| ≤ T and ADD ≠ 0 (the points removed); ADD = 0 counted separately |
| v3 trades losing the ADD point | own-side ADD TRUE in v3 and 0 < S ≤ T |
| Of which entry lost at its step | the step's decision becomes no OPEN (self below 5, or tie); E008-binding trades only (checked) |
| Point lost, entry kept | the rest |
| v3 OPEN unchanged (day level) | the arm's day entry equals v3's (date, time, side, strikes) |
| Day categories | unchanged, removed (day becomes NO_TRADE), earlier, later, same-time, opposite-side, added (E008 categories) |
| Critical steps | window steps whose decision under T differs from v3's |
| Critical days | days whose first eligible entry differs from v3's |

Reported by period, side and entry hour, and each changed day listed with its v3 and arm identities (identities
only).

### 7.5 Scenario-fill coverage (E008 §17.2, reused unchanged)

- For every entry the arms select (A, B, C, D, E; scope "selected"), and for the reachable set, the scenario-adjusted
  entry fill is checked in each of the four cells with E008's exact rule.
- **Any invalid fill of an entry an arm actually selects: STOP before any engine execution** and report. No pricing
  change, no exclusion, no later entry search, no NO_TRADE substitution.

### 7.6 Contaminated ADD points (§4.2)

Every window step whose effective ADD is one of the 10 VIX-like points is flagged. Reported: such steps per arm,
v3 and arm entries taken at such a step, and critical steps or days involving one.

### 7.7 Reach and reachable labels (decided here, before economics; lesson from A032)

- **INSUFFICIENT REACH** (proposed, E22-Q7): arm C changes fewer than 10 of 146 days, or fewer than 3 days in either
  period. It is a limitation stated next to the label, not a label replacing it, and it is recorded before any
  economic result is read and never changed afterwards.
- **Reachable labels:** if arm C changes no day in a period, R3 cannot pass and ADVANTAGE is unreachable. This is
  stated in the coverage record, before scoring. No criterion or period is changed to make a label reachable.

### 7.8 Coverage stop conditions

A pin, provenance or seal violation; a trace ADD value whose sign disagrees with the recorded rule results; a side
flip at v3's own entry step; an entry outside the window; more than one trade a day; a v3 replay that does not
reproduce the 111 v3 trades; populations 2–4 not summing to 111; an invalid selected scenario fill. Counts never
change a definition, threshold, group or period.

## 8. Implementation architecture (proposed)

### 8.1 Engine: no change

- Arms C–E are **plain v3 configurations** of `OdteSpxCreditSpreadStrategy` with the two `value`s changed. No Java
  code, no override class, no batch runner is needed. The engine, BacktestReplay, pricing and scenario fill are not
  touched.
- **Configs** in `experiments/E022/`: `odte-spx-credit-spread-v23.json` (base cell, trace on, like v3's base config),
  `v23-a0.6-b0.6.json`, `v23-a0.6-b1.0.json`, `v23-a1.0-b0.6.json` (trace off), and the same for v24 and v25: 12
  files. Each is the matching v3 cell config with only `id`/`version`/`description` and the two values changed; a
  test enforces this by a whole-JSON diff.
- Base-cell trace is on for the three candidates, so parity P4/P7 (§11) can check every step.

### 8.2 Python: `scripts/e022-add-threshold.py` (new), reusing E008 modules unchanged

| Command | Does |
|---|---|
| `provenance` | the SHA-256 bindings of §10 and G0, before anything is parsed |
| `coverage` | §7: projection (E008 `outcome_free_view` plus the allowlisted ADD values), strength groups, replay of each threshold through E008's `decide` / `replay` with per-step codes `C` if ADD < −T, `P` if ADD > T, `0` otherwise, `-` if not VALID; binding, reach, scenario fill (E008 `scenario_fill_problems`), contamination flags, reachable labels |
| `parity` | P1–P8 of §11 |
| `score` | §12–§15, once, from the engine records, with E008's frozen `period_metrics`, `daily`, `decomposition` and M011's `block_bootstrap_ci` |

- E008's modules (`e008-replay.py`, `e008-score.py`, `m011-exploration.py`) are imported, not modified.
- Tests: synthetic only, before any real data; every guard gets an invalid-input test (lesson A031); a mutation test
  as in E008 and M018.
- Outputs: create-only, UTF-8, LF, no BOM; exit codes as E008 (0 / 2 / 3 / 4).

## 9. Data, periods, cells

- 2026-04-01..2026-11-24 (opened data), 146 valid trading days: development 95, reference 51. Reference is not an
  unseen validation set.
- Cells: a1.0-b1.0 (base, primary), a0.6-b0.6, a0.6-b1.0, a1.0-b0.6. They re-price the same decisions and are not
  independent samples.
- No date is excluded, no period changed, nothing after 2026-11-24 read.

## 10. E008 reuse plan

| Item | Reused | Bound by | Verified by |
|---|---|---|---|
| v3 runs (arm A) | the four pinned runs | `20261204-011356-60461730` `55c1a97a…`, `-011406-c748fa3a` `e8da665d…`, `-011415-c2146c24` `6c394e38…`, `-011423-543ac7b8` `a06591ed…` | G0; P1 regression |
| v22 runs (arm B) | E008 Phase 2 P3 full CLI runs (equal to E008's batch arm B by parity) | a1.0-b1.0 `20261206-082911-b19ce607` `23ffb988…`, a0.6-b0.6 `-083115-ce7cc07c` `7d92b847…`, a0.6-b1.0 `-083328-d9d5d8be` `d7dca4db…`, a1.0-b0.6 `-083529-129d356e` `db3584f5…` | G0; P2 replay |
| Binding verdicts (G1/G2/G3) | E008 `phase2/coverage-full.json` | `3dfa234d…` | recomputed in coverage and compared |
| E008 Phase 3 results (background only) | `phase3/score-full.json` `7fa06929…`, `score-summary.json` `386bd642…`, `descriptive-analysis.json` `bcceaba7…`, `check-full.json` `53fe328a…` | SHA-256 | not inputs to any E022 computation |
| Code | `e008-replay.py`, `e008-score.py`, `m011-exploration.py` at the E022 implementation commit (unchanged from `044701f`) | git | tests; a diff check that they are unchanged |
| Not reused | the 2000 random seeds, the override layer and the batch runner | — | not needed |

**Economic trade-outcome cache: not reused for arms C–E (recommended, E22-Q2).** Reuse would be safe only for an
identity (date, entry time, side, strikes, cell, entry fill, pricing configuration, exit mechanism and every input)
that already exists in a verified E008 record. Threshold arms can create identities E008 never ran (earlier
tie-break entries, later replacements), which must come from the engine anyway. Twelve full CLI runs take about two
minutes (E008's CLI runs took 6–9 s each), so a cache would save almost nothing and add a matching risk. All
candidate economics come from full engine runs.

## 11. Parity requirements (any failure stops; no rerun or adjustment to pass)

| Gate | Check |
|---|---|
| G0 | provenance: raw overall hash, pinned v3 and v22 runs, E008 records, configs, JAR, clean clone at the implementation commit; seal respected |
| P1 | v3's four cell configs run with the E022 JAR equal the pinned runs, whole record (E008 P1 rules: only run ids, timestamps and engine version / commit / dirty excluded) |
| P2 | Python replay with the real codes reproduces v3's 111 entries in all cells; with no ADD codes it reproduces the v22 entries in all cells |
| P3 | for C, D, E in every cell: the engine's entries equal the Python replay's, day by day (date, time, side, short and long strike) |
| P4 | base-cell candidate trace: at every window step, the two ADD rule results equal the threshold code of `facts.add` (UNKNOWN when ADD is not VALID) |
| P5 | base-cell candidate trace: every non-ADD fact and rule result equals v3's at every step; each side's score equals v3's minus the ADD point removed at that step |
| P6 | per arm, entry identities are equal across the four cells |
| P7 | config parity: each candidate config differs from v3's cell config only in id, version, description and the two values |
| P8 | scoring: per arm and cell, the daily decomposition X − A = (F − A) + (X − F) holds exactly; at most one trade per day; every trade on a valid day |

## 12. Economic diagnostics (Phase 3, scoring once)

### 12.1 Per arm, cell and period (A, B, C, D, E; development, reference, combined)

E008's frozen `period_metrics`: net, mean daily (no-trade day = 0), expectancy (net per trade), profit factor, win
rate, average win and loss, maximum drawdown, worst single trade, worst 5 and worst 10, trades, CALL / PUT, stop rate,
stops within 5 and 10 minutes, gross overshoot, overshoot per stop and per day (and per trade, added), initial short
strike distance (points and EM), distance at 30 and 60 minutes in remaining EM, near-strike at 60 minutes, horizon
breach, holding breach, entry time distribution.

### 12.2 By ADD strength group (observational)

For v3's trades (and, separately, each arm's trades) by group G≤0–G5, and for the 57 binding trades by group: the
same measures, with the mean daily contribution = group net / the period's valid days. By period and side. The seven
questions of the request (§16, Q-diag 1–7) are answered from these tables, without searching for a best threshold.

### 12.3 Filter-only / reselection decomposition (per arm C, D, E; E008 §17.10 reused)

- A = v3; F_T = v3 without the trades whose entry is lost at their own step under T (no replacement); X_T = the arm.
- Filter effect = F − A; reselection effect = X − F; total = X − A; checked per day and in total.
- Reported: losses avoided (removed losing trades), profits forgone (removed winning trades), removed trades,
  replacement contribution, earlier-entry, later-entry, opposite-side and added-day contributions, and the transitions
  of every v3 trade.
- Mechanism errors stop the analysis (E008's: a non-binding day becoming NO_TRADE, a non-binding trade replaced by a
  later or same-time entry, a binding trade unchanged), plus: a side flip at v3's own step.

## 13. Primary endpoint

- **D_t = candidate daily net − v3 daily net**, on all 146 valid days (no-trade day = 0), base cell, arm C.
- Reported for development (95), reference (51) and combined (146): sum, mean per day, and the **5-day circular block
  bootstrap 95 % interval** of the mean.
- **Bootstrap, fixed:** M011's `block_bootstrap_ci`, as used by E008: circular blocks of 5 consecutive valid days in
  date order, 20,000 resamples, numpy `default_rng(20261203)`, basic interval (2m − q97.5, 2m − q2.5). Each period is
  resampled on its own days.
- **Role:** descriptive, not a gate (proposed, E22-Q8). At about 55 USD daily standard deviation (A021), 146 days
  cannot resolve a few USD per day; E008's arm B interval contained 0 at +3.48 USD per day.
- **Practical scale:** the mean daily difference is shown against A021's +8 USD per valid day bar, as context only.
- Exploratory; not the A021/A022 validation.

## 14. Formal criteria (arm C; proposed for review, frozen only after approval)

### 14.1 Definitions

- Money is compared exactly (fractions of the recorded cents, as in E008). "Strictly higher": X > A. "Not worse":
  within the stated tolerance; equality within 10⁻⁶ USD counts as equal.
- Every measure comes from E008's frozen functions on the engine records. v3's reference values are computed the same
  way at scoring, never typed in.

| # | Criterion | Exact rule | Strictness |
|---|---|---|---|
| R1 | Integrity | G0, P1–P8, the coverage stop conditions and the scoring checks all pass | binding: a failure stops; no label |
| R2 | Combined improvement | base, combined: Σ D_t > 0 | strict |
| R3 | Period consistency | base: Σ D_t > 0 in development **and** in reference | strict, both |
| R4 | Pricing robustness | combined Σ D_t > 0 in ≥ 3 of the 4 cells, the base cell among them | strict per cell |
| R5 | Drawdown | base: MDD(X) ≤ MDD(A) in combined, development and reference (tolerance 10⁻⁶ only) | not worse, all three |
| R6 | Trade frequency | base, combined: 89 ≤ trades(X) ≤ 133 (⌈0.8 × 111⌉ … ⌊1.2 × 111⌋; computed from v3's count at scoring) | inclusive bounds |
| R7 | Tail risk | §14.2 | formal part only |
| R8 | Concentration | §14.3 | formal part only |

### 14.2 R7 — tail risk

Not every risk measure must improve; formal gates and descriptive measures are kept apart.
- **R7a (formal):** base, combined gross stop overshoot of X ≤ 1.05 × v3's.
- **R7b (formal):** base, combined worst-10 sum of X ≥ v3's worst-10 sum − 0.05 × |v3's worst-10 sum| (no more than 5 %
  worse).
- **Why these two:** they are the E008 losses that concentrate on the binding trades (overshoot) and the tail of the
  trade distribution, and each sums many trades, so it is less noisy than a single trade.
- **Why a 5 % tolerance (E22-Q5):** a small, noise-level worsening of a sum should not fail a candidate whose net and
  drawdown pass; a material one should.
- **Descriptive only (reported for every arm, cell and period):** worst single trade, worst 5, stops within 5 and 10
  minutes (counts and rates), overshoot per stop and per trade, near-strike at 60 minutes, horizon breach. Reasons:
  the worst trade is one observation (v3's −190 was worse than all 2000 E008 seeds); rapid stops are 1–6 events.
- **Reading note:** fewer trades lowers tail sums mechanically. R6 bounds the trade count, and the per-trade measures
  are shown next to the sums.

### 14.3 R8 — concentration (leave one out; fixed before any result)

- **R8a (formal), leave one day out:** base, combined: Σ D_t − max_t D_t > 0. The improvement must survive removing
  its single most favourable day. With at most one trade per day per arm, this also covers the single most favourable
  trade, including the avoidance of any one large v3 loss.
- **Descriptive:**
  - Σ D_t without the top 3 and the top 5 days;
  - the share of the positive part of Σ D_t that comes from the top 5 days;
  - leave one day out per period and per cell;
  - Σ D_t without the day of v3's worst single trade (named by the rule "v3's minimum net trade", not by date).
- Days are removed only by these rank rules, never chosen by date or by looking at the result.

### 14.4 Classification (order)

1. **R1 fails → INVALID:** no label; stop and report.
2. **NO ADVANTAGE:** R2 fails (Σ D_t ≤ 0, base, combined).
3. **ADVANTAGE:** R2–R8 all pass.
4. **MIXED:** R2 passes and at least one of R3–R8 fails. The failing criteria are listed.
- **INSUFFICIENT REACH** (§7.7) is a limitation stated next to the label, decided before economics.
- **ADVANTAGE means only that the exploratory screen passed.** Arm C is not adopted. It could at most be proposed as
  a candidate for a future forward validation under the unchanged A021/A022 protocol (250 valid days, +8 USD per
  day, the eight criteria), which is a separate decision.
- No label means equivalence, and no rank or interval is a p-value or a validation.

### 14.5 Arms B, D, E against the criteria (descriptive)

R2–R8 are evaluated for B, D and E as a table, with no label. C − B is reported as a paired daily difference with
the same bootstrap (Q11).

## 15. Threshold sensitivity (arms D and E; descriptive)

- Compared across T = 0 (v3), 150, 300, 500 and "∞" (arm B): trades, net, expectancy, drawdown, overshoot, rapid stops,
  entry time and side distribution, removed / earlier / later / added counts.
- **Read for:** a stable and explainable pattern, e.g. a steady trade-off of frequency against quality; or a reversal
  that fits H3. Not for the highest net.
- **Forbidden:** more thresholds, grids, continuous optimization, side- or period-specific thresholds, selecting 150,
  300 or 500 as "best", changing the weight or the score threshold together with T.

## 16. Questions the final report answers

1. How many ADD-binding trades does ±150 filter?
2. Do the filtered trades perform worse?
3. Does ±150 improve the combined net?
4. Do development and reference agree?
5. Do the four pricing cells agree?
6. Is enough trading kept?
7. Are rapid stops reduced?
8. Is the stop overshoot reduced?
9. Is the maximum drawdown improved?
10. Does the result depend on a few unusual losses?
11. Compared with deleting ADD, does ±150 give a better return-risk balance?
12. Do ±300 and ±500 support the same mechanism?
13. Does the change come from filtering v3's trades or from reselecting entries?
14. Is there a sign that too strong an ADD is harmful?
15. Is ±150 worth proposing as a future forward-validation candidate?

Diagnostic questions (observational, §12.2): whether the losses concentrate in weak ADD; whether strong ADD trades
better; whether extreme ADD carries more reversal risk; where rapid stops fall; whether the strength distribution
differs between development and reference; whether it helps explain E008's cross-period reversal; CALL versus PUT.

## 17. Phases, provenance and cost

| Phase | Content | Status |
|---|---|---|
| 0 | This design, reviewed and frozen | revision 0, DRAFT |
| 1 | Implementation with synthetic tests only (configs, `e022-add-threshold.py`, tests, mutation test) | not authorized |
| 2 | From a clean clone of the implementation commit: G0, coverage (§7), reach decision recorded, scenario fill; then P1–P7 with the engine runs | not authorized |
| 3 | One formal scoring, report tables with an independent verification, analysis A-series record | not authorized |

**Kept as records:** this design and its revisions, the implementation and tests, configs, baseline and E008
bindings, the coverage record, the parity record, the score record, the report tables and their verification, the
analysis, and a SHA-256 manifest. Outputs are create-only; no E008 file is modified, and the sharedData copy of E008
is not deleted.

**Estimated cost:**
- Implementation: one Python module of roughly E021's size plus tests, and 12 config files.
- Phase 2: coverage under a minute; 4 P1 runs and 12 candidate runs at 6–9 s each (about 2–3 minutes).
- Phase 3: scoring and bootstrap within minutes. New storage: about 16 run files (tens of MB), small JSON records.

## 18. Known limitations

- **Hypothesis from the same data:** E022 was motivated by E008 outcomes on these 146 days (§2). An ADVANTAGE is an
  exploratory screen, not evidence of a forward edge.
- **Opened data, one sample, low power:** 146 days, development and reference both opened; the four cells are not
  independent; per-day effects of a few USD cannot be resolved (A021).
- **Contaminated ADD points** (§4.2): 10 VIX values recorded as ADD before 2026-09-14; kept, flagged and reported.
- **As-of looseness before 2026-04-20:** wall-clock labels on delayed data on about the first 12 trading days.
- **Non-stationary ADD level:** the monthly |ADD| level varies (median 355–1,292), so a fixed T removes points at
  different rates in different months and periods.
- **Rule alignment:** ADD moves with SPX, as VWAP and exhaustion do (E008 §6.3). A − C measures the effect of the
  threshold inside v3's score, not ADD's standalone predictive value.
- **Strength groups are observational**, not causal; small groups are noisy.
- **Model pricing:** marks, not quotes; path measures from five-minute candles.

## 19. Out of scope

Changing v3; adopting v22 or any E022 version; ADD weight or score threshold changes; other ADD transforms (change,
momentum, average); other thresholds or side-specific thresholds; randomizing other rules; stop or exit research
(M021 stays BACKLOG; rapid-loss findings here are recorded as M021 hypotheses only); M019, M020; pricing changes;
data collection changes; sealed data.

## 20. Decisions for the user (E22-Q)

| ID | Question | Proposed |
|---|---|---|
| E22-Q1 | E008 is not closed (Phase 3 review pending; no A033, no closing commit). May E022 go to implementation before E008 is closed? | No: close E008 first (review decision, A033, closing commit when the user asks), then authorize E022 Phase 1 |
| E22-Q2 | Implementation route | config-only arms C–E on the unchanged engine, full CLI runs; reuse E008's Python modules; no E008 economic cache for C–E |
| E22-Q3 | The 10 contaminated ADD points | keep as recorded in every arm (data policy), flag and report; no exclusion or repair |
| E22-Q4 | R5 tolerance | not worse in all three periods, exact (10⁻⁶ only), as requested |
| E22-Q5 | R7 formal part and tolerance | overshoot and worst-10 (base, combined), each at most 5 % worse; the rest descriptive |
| E22-Q6 | R8 formal part | leave one day out on base combined; the rest descriptive |
| E22-Q7 | INSUFFICIENT REACH rule | arm C changes < 10 days combined, or < 3 days in either period |
| E22-Q8 | Bootstrap interval | descriptive, not a gate |
| E22-Q9 | Phase gating | stop after Phase 2 (coverage and parity) for a review before scoring, as in E008 |
| E22-Q10 | Numbering | E022; versions 23, 24, 25 |
| E22-Q11 | Arm B source | E008's verified v22 full CLI runs (Phase 2 P3), not the batch records |

## 21. Revision 1 (2026-12-06): approved decisions and exact definitions

Revision 0 was approved with E22-Q1 to E22-Q11 as proposed, with the clarifications below. This section governs where
it is more precise than §1–§20.

### 21.1 Decisions as approved

| ID | Decision |
|---|---|
| E22-Q1 | E008 closed first (A033, commit `a8f9d36`, fresh clone and storage verification). Done. |
| E22-Q2 | Configuration-only arms C–E (versions 23, 24, 25), full engine runs, independent Python entry replay. No E008 economic cache. No engine production code change. E008 and M011 modules are imported, never modified; extra logic lives in E022's own module. |
| E22-Q3 | The contaminated ADD points are kept as recorded, in every arm. No repair, no exclusion, not treated as missing, no change of the ADD validity checks. Evidence is labelled CONFIRMED or SUSPECTED (§21.4). |
| E22-Q4 | R5: DD(X) ≤ DD(A) + ε in base combined, development and reference (ε = 10⁻⁶ USD; no 5 % allowance). |
| E22-Q5 | R7a and R7b as in §21.7, both required. Everything else in tail risk is descriptive. |
| E22-Q6 | R8a is the only formal concentration gate (§21.7). |
| E22-Q7 | INSUFFICIENT REACH: arm C changed days < 10 combined, or < 3 in development, or < 3 in reference (§21.5). |
| E22-Q8 | 5-day circular block bootstrap, basic 95 % interval, 20,000 resamples, seed 20261203; descriptive only (§21.8). |
| E22-Q9 | Phased: this authorization covers design revision 1, implementation and synthetic tests only (§21.10). |
| E22-Q10 | E022; v23 = ±150, v24 = ±300, v25 = ±500; v22 stays E008's ablation; all EXPERIMENTAL / NOT ADOPTED. |
| E22-Q11 | Arm B from E008's v22 full CLI runs, after the verification of §21.6. |

Fixed arms: A v3, B v22, C ±150 (the only primary candidate), D ±300 and E ±500 (sensitivity only; they never replace
C). Strict inequalities: CALL point iff ADD < −T, PUT point iff ADD > +T; the boundary values ±T are neutral. Weight 1,
threshold 5, every other rule and the valid-ADD gate unchanged. The neutral zone is a no-point zone, never a gate. No
other threshold, no CALL / PUT asymmetry, no best-threshold selection.

### 21.2 Notation

- Valid days 𝒟 (146, date order); periods 𝒟_dev (95, dates ≤ 2026-08-31), 𝒟_ref (51), 𝒟_comb = 𝒟.
- Window steps: the 61 steps 10:00, 10:05, …, 15:00 of each valid day.
- For a step: `add` = the engine fact (present only when ADD is VALID), `q` = SPX, VIX and walls all VALID.
- Threshold code of a step under T: `-` if ADD is not VALID; `C` if add < −T; `P` if add > T; `0` otherwise. v3 is T = 0;
  arm B gives `0` at every VALID step.
- Entry identity of a day: (entry time, side, short strike, long strike), or NO_TRADE.
- n_X(t): the exact net P&L of arm X's trade on day t (0 on a no-trade day), from the engine record (`netPnl`, as an
  exact fraction of its recorded value). D_t = n_X(t) − n_A(t).
- ε = 10⁻⁶ USD for every money comparison; "strictly greater" means greater than ε.

### 21.3 Outcome-free projection and coverage (Phase 2A)

- **Order:** verify provenance (every bound SHA-256, §21.9) → parse → project → coverage. Each input is hash-checked
  from the same bytes that are then parsed.
- **Projection.** From the pinned v3 base run (trace on) only: E008's allowlisted view (scores, the two ADD rule
  results, quality verdict, ADD code, each side's strikes and one boolean "model price above slippage"; v3's trade
  identities), plus, per window step, `quality.add` (status, age in minutes) and `facts.add`. For the scenario-fill
  check only, the model price of a selected candidate is read and never written. The coverage record is scanned
  before it is written: any exit, mark, P&L, win / loss, profit factor, drawdown, overshoot or other outcome field is a
  STOP.
- **Replay.** Each threshold's codes go through E008's frozen per-step decision (gates, threshold 5, tie, candidate
  check) and the first eligible OPEN of every one of the 146 days; no trade list is edited.
- **Mechanism verified by the replay, not assumed:**
  - at v3's own entry step a threshold can keep the entry or remove it; a side flip there is a STOP;
  - an entry lost at its own step must be one of E008's 57 decision-binding trades and must have lost its ADD point;
    otherwise STOP;
  - every earlier entry and every added trade day must come from a step that v3 skipped as TIED and whose tie the
    threshold broke; otherwise STOP;
  - the v3 replay must reproduce v3's 111 entries, and E008's binding verdicts must be reproduced; otherwise STOP.
- **Counted separately:** ADD point removed (own-side ADD TRUE under v3, not under T) and actual decision changed (the
  step's OPEN or the day's identity differs). Transitions of each v3 trade: unchanged; point lost but entry kept;
  entry lost at its step, then day NO_TRADE, replaced by an earlier OPEN, by a later OPEN, or at the same time; plus
  added trade days.
- **ADD strength.** S = −ADD for CALL, S = ADD for PUT, at the step actually used (a trade's entry step). Groups as §6.
  Populations: the 111 v3 trades; E008's G1 (57), G2 (17), G3 (37), checked to sum to 111; all window steps with a
  VALID ADD (reported as ADD itself and as S for each side). Dimensions: combined, development, reference, CALL, PUT,
  entry hour (10:00 alone, 10:00–10:55, 11, 12, 13, 14:00–15:00). Statistics: count, share, min, P10, P25, median,
  P75, P90, max (type 7).
- **Monthly diagnostic (outcome-free; no criterion, no threshold change, no dynamic threshold).** Per calendar month,
  with three denominators stated in the record:
  1. **valid-ADD steps:** window steps with a VALID ADD;
  2. **data-gate steps:** valid-ADD steps with `q` true (every entry data gate passes);
  3. **entry-possible steps:** data-gate steps at which at least one ADD assignment (C, P or 0) yields an OPEN.
  Reported on each: median, P25 and P75 of |ADD|; the share with |ADD| ≤ 150, ≤ 300, ≤ 500 (neutral zone, including
  0); CALL and PUT trigger shares under v3 and under each T; and, on the steps where v3's ADD point is decisive (the
  step's decision differs between the real code and `0`), the share whose point each T removes.
- **Scenario fill:** E008's rule (fill = min(width, a × model price) − slippage, valid iff > 0) for the entries
  selected by A, B, C, D, E in each of the four cells. Any invalid selected fill: STOP before any engine run. The
  reachable scope (every step-level OPEN under any code) is reported as potential risk only.

### 21.4 Contaminated ADD points

- **Detection (fixed now):** a raw `other_indexes_history` point on a valid day with a finite, **non-integer** `add`.
  NYSE ADD is an integer count, so a fractional value cannot be a real ADD reading.
- **Evidence labels:**
  - **CONFIRMED CONTAMINATION:** the same raw point's `vix` field holds the identical value (the value appears in two
  fields of one record, the field-swap pattern of the pre-2026-09-14 collector). This is direct evidence of a misplaced
  value in the record, not a reconstruction of the collector's internal event.
  - **SUSPECTED CONTAMINATION:** non-integer and VIX-like in range, without that field match.
  - A swapped value that happens to be an integer cannot be detected; this is a stated limitation.
- **Use, not count:** a point can serve several window steps (until a newer point arrives or it turns STALE after 10
  minutes). A step uses a point when its ADD is VALID, its source time (step time − age) equals the point's time and
  its `add` equals the point's value. Ten points are not assumed to be ten steps.
- **Reported per point and per step:** date, source time, source value, evidence label, every step that used it,
  data age, the v3 ADD rule results, the C / D / E rule results, the score change per side, whether the step's OPEN
  decision changes, and whether the day's entry identity differs.
- **Scoring (descriptive only):** the contribution to Σ D_t of the days whose changed decision involves a contaminated
  step. If most of an improvement comes from those days, the report must say that the threshold effect may include a
  data-contamination mitigation effect. No exclusion, no new criterion.
- **Timestamps before 2026-04-20** (wall-clock labels on delayed data): the engine behaviour is kept; the true data age
  may be understated on those days. The original bar times cannot be recovered from the archive, so the delay is not
  claimed to be verified, and no timestamp is rebuilt.
- **Scale:** integer counts of the same order every month support "no evident scale change"; they do not prove that
  the collection basis never changed.

### 21.5 Reach (fixed before economics)

- **Changed day:** the arm's entry identity on that day differs from v3's: NO_TRADE → OPEN, OPEN → NO_TRADE, a
  different entry time, side or strikes. A changed ADD score with the same identity is not a changed day.
- **INSUFFICIENT REACH** iff, for arm C: changed days combined < 10, or development < 3, or reference < 3. Recorded in
  the coverage record before any economic result, never changed afterwards. It is a limitation next to the label; with
  it, the candidate is not recommended for forward validation.
- **Label reachability**, stated in the coverage record: with no changed day in a period, D_t = 0 on all its days
  (the engine is deterministic and the identities are equal), so that period cannot pass R3 and ADVANTAGE is
  unreachable; with no changed day at all, R2 fails and the label is NO ADVANTAGE.

### 21.6 Parity (Phase 2B; any failure is STOP / INVALID, no economic classification)

| Gate | Exact check |
|---|---|
| G0 | every SHA-256 of §21.9 before parsing; raw overall hash over the files 2026-04-01..2026-11-24 only; the pinned runs' `strategy` equals the reference configs; the clone is clean at the implementation commit |
| P1 | v3's four reference configs run with the E022 JAR equal the pinned runs, whole record, E008's `compare_runs` kind `full` (only run id, timestamps and the engine version / commit / dirty fields ignored) |
| P2 | the replay with real codes equals v3's entries; with codes `0` it equals the v22 runs' entries; in every cell |
| P3 | for C, D, E in every cell: engine entries equal the replay's, day by day |
| P4 | candidate base trace: at every row the two ADD rule results equal the threshold code (`C` → TRUE/FALSE, `P` → FALSE/TRUE, `0` → FALSE/FALSE, `-` → UNKNOWN/UNKNOWN) |
| P5 | candidate base trace against v3's base trace, row by row (same date-time keys): **market facts and rule results** — `facts`, `quality`, `candidates`, every non-ADD rule result — are equal; each side's score equals v3's minus the ADD point the threshold removed. **Position and decision fields** — `decision`, `reason`, `side`, `candidate`, `markPrice`, `warnings` — are not compared here, because a different entry legitimately changes them; entries are checked by P3 |
| P6 | per arm, the engine entry identities are equal across the four cells |
| P7 | field-by-field JSON comparison of each candidate config with its reference config: the only allowed differences are `/version` (23, 24, 25), `/description`, and the `value` of the two ADD rules (−T and +T, exact). Every other path, including `id`, rule order, names, operators, weights, settings and trace, must be equal |
| P8 | at scoring: X − A = (F − A) + (X − F) per day and in total, every cell and arm (E008's `decomposition`) |

**Arm B verification (E22-Q11), per cell, before reuse:** physical SHA-256 as bound; `runId` equals the file name and
the status is COMPLETED; the `strategy` equals the repository v22 config exactly (this includes the pricing and
scenario settings); `manifest.dataHash`, `dataDates` and `dataErrors` equal the pinned v3 run's; the engine binding is
`044701f`, not dirty; every trade carries the fields the measures need, with a finite net P&L, at most one per valid
day. Not matched on version number alone.

**Candidate runs:** status COMPLETED; `strategy` equals the candidate config exactly; data hash, dates and errors equal
the pinned runs'; engine commit equals the implementation commit and is not dirty.

### 21.7 Formal criteria, exact

For arm C, base cell unless stated:

| # | Rule |
|---|---|
| R1 | G0, P1–P8, the coverage stop conditions and the scoring checks all pass; otherwise INVALID / STOP |
| R2 | Σ_{t∈𝒟_comb} D_t > ε |
| R3 | Σ_{t∈𝒟_dev} D_t > ε and Σ_{t∈𝒟_ref} D_t > ε |
| R4 | #{cells c : Σ_comb D_t(c) > ε} ≥ 3, and the base cell is one of them |
| R5 | DD_p(X) ≤ DD_p(A) + ε for p ∈ {comb, dev, ref}; DD_p = max over u of (max_{s≤u} C_s − C_u) ≥ 0, C the cumulative daily net from 0 over 𝒟_p in date order (E008 `max_drawdown`) |
| R6 | ⌈0.8 N_A⌉ ≤ N_X ≤ ⌊1.2 N_A⌋ on 𝒟_comb (89 ≤ N_X ≤ 133 for N_A = 111) |
| R7a | O_X ≤ 1.05 · O_A + ε, O = gross stop overshoot ≥ 0 on 𝒟_comb (E008 `stops`; 0 when there is no stop) |
| R7b | W10_X ≥ W10_A − 0.05 · |W10_A| − ε, W10 = the **signed** sum of the 10 lowest trade net P&Ls on 𝒟_comb (normally negative; a larger value is better) |
| R8a | Σ_comb D_t − max_t D_t > ε |

- **Signs:** W10 is signed throughout, so the 5 % allowance is subtracted from it and never multiplies a negative
  number in the wrong direction. Overshoot and drawdown are non-negative amounts.
- **Availability:** each formal measure must exist and be finite; W10 needs at least 10 trades in A and X. A missing
  or non-finite formal measure is STOP (INVALID), never a pass or a fail.
- **R8a ties:** the value max_t D_t is unique even when several days share it; descriptive lists of top days are
  ordered by D_t descending, then by date ascending.
- **Classification:** R1 fails → INVALID; else R2 fails → NO ADVANTAGE; else all of R3–R8a pass → ADVANTAGE; else
  MIXED, listing the failed criteria. INSUFFICIENT REACH sits next to the label. ADVANTAGE is an exploratory screen
  only: v23 is not adopted, and any forward validation follows A021/A022 unchanged.
- **Descriptive only (never promoted to a gate):** worst single trade, worst 5, stops within 5 and 10 minutes (count;
  per trade with the trade count as denominator, "n/a" without trades), overshoot per stop ("n/a" without stops), per
  trade and per valid day, fixed-horizon path risk; leave out the top 3 and top 5 days, the day of v3's worst trade
  (the minimum v3 net trade; the earliest date on a tie), and each period and cell; D and E evaluated against R2–R8a
  without a label.

### 21.8 Bootstrap

M011's `block_bootstrap_ci` (E008's import): blocks of 5 consecutive valid days in date order, circular within the
resampled period, 20,000 resamples, numpy `default_rng(20261203)`, basic interval (2m − q97.5, 2m − q2.5) of the mean
of D_t, no-trade days as 0. Combined resamples 𝒟_comb; development and reference each resample only their own days.
Descriptive; not a gate; not a forward profit guarantee.

### 21.9 Bindings (verified before any parse)

`experiments/E022/bindings.json` lists every real input with its SHA-256: the raw-data overall hash and range, the four
pinned v3 runs, the four v22 runs, E008's `coverage-full.json`, the reference configs, the v22 configs and the twelve
candidate configs. The code binding (the SHA-256 of `e022-add-threshold.py` and of the imported E008 / M011 modules)
is written into every record.

### 21.10 Phases

| Phase | Content | Status |
|---|---|---|
| 1 | Configs, `scripts/e022-add-threshold.py`, synthetic unit tests, a synthetic end-to-end test on the real JAR, mutation test | authorized; uncommitted until the implementation review |
| 2A | From a clean clone of the implementation commit: G0, outcome-free coverage, reach and label reachability, contamination, scenario fill | not authorized |
| 2B | Only if 2A passes: outcome-free coverage followed by equality-only verification and frozen candidate execution (P1 runs, the 12 candidate runs, P2–P7). The candidate runs contain economic fields; they are not read or summarized | not authorized |
| 3 | The one formal scoring, after review | not authorized |

## 22. Revision 2 (2026-12-06): supplementary verification before the implementation commit

The user accepted the E008 closing (commit `a8f9d36`) and the E022 implementation in principle, subject to the
supplementary verification below (user, 2026-12-06). Revision 2 adds requirements only. No threshold (150 / 300 /
500), ADD weight, score threshold, criterion R1–R8a or reach rule changes. Where §22 is more precise than §21, §22
governs. Revision 2 is frozen before any real coverage.

### 22.1 Decisions as approved

| Item | Decision |
|---|---|
| E008 | Stays CLOSED — MIXED / INCONCLUSIVE (M4), REACH ADEQUATE; v22 EXPERIMENTAL / NOT ADOPTED. Not reopened or rerun; formal rank tolerance stays 1e-6; ACCEPTED PROCESS DEVIATION and BACKUP NOT AVAILABLE stay; its only copy in sharedData is never deleted |
| Test records | Passed, skipped and not-executed tests are reported separately; a skipped test is never reported as passed |
| Mutation testing | The first, invalid run is recorded (§22.9). A mutant is KILLED only if the unmutated baseline passes, the configs and dependencies are complete, the tests actually ran, and they failed because of the mutated logic |
| Q1 | Implementation commit and fresh clone approved after this verification |
| Q2 | Reuse, by full SHA-256 only: the 4 pinned v3 runs, E008's 4 v22 CLI runs, E008 `coverage-full.json`, E008's provenance record and binding verdicts, the raw overall hash and the frozen valid days |
| Q3 | A purpose-built real-engine synthetic tie-break test is required before the implementation commit (§22.2) |

### 22.2 Tie-break mechanism through the real engine (`scripts/test_e022_tiebreak_e2e.py`)

- **Purpose.** The earlier synthetic end-to-end test produced no earlier entry and no added trade day. This test builds
  both paths on purely synthetic data and runs them through the unmodified Java engine.
- **Construction (no engine change, no trace edit, no mocked decision, no bypassed strike selection or fill check, no
  forced side):**
  1. a synthetic dataset (`e008-synthetic.py`) is rewritten with ADD = 0 at every minute and run through the real
     engine with trace on; this probe gives each window step's scores without ADD and each side's real strike
     selection and fill check;
  2. using E008's frozen per-step decision on that probe, chosen days get minute ADD values that make v3 TIED at an
     early step because of a weak ADD point (|ADD| = 100, inside every neutral zone); other steps get 0 or ±600 only
     where the plan needs them; nothing but ADD changes;
  3. v3, v22 and v23–v25 run through the real engine in all four cells, and E022's CLI covers, checks parity (G0,
     P1–P7) and scores (P8) them as in the formal study (synthetic bindings, so the engine dirty flag and the
     development boundary are exempt; never for real data).
- **Cases:**
  - **A (earlier entry):** v3 has CALL 5 / PUT 5 at an early step (PUT's point from ADD = +100) → TIED_SCORES; under
    T = 150 CALL 5 / PUT 4 → OPEN CALL; v3 opens normally later. Checked: candidate entry time < v3 entry time;
    transition `keptDisplacedByEarlier` (legal reselection, not a disappearance; `lostAtEntryStep` false).
  - **A mirror:** ADD = −100 gives the tie; the candidate opens PUT earlier.
  - **B (added trade day):** v3 never opens all day; a weak-ADD tie is broken and the candidate opens. Checked: v3
    NO_TRADE, candidate OPEN, transition `addedTradeDay`.
  - **B mirror:** the same with ADD = −100 and a PUT.
- **Verified per case:** at the tie step, v3's trace row is NO_TRADE / TIED_SCORES with equal scores; the candidate's
  row is OPEN on the expected side; the weak-side ADD rule is TRUE under v3 and FALSE under v23; every non-ADD rule
  result and every market fact are equal; the weak side's score drops by exactly 1 and the other side's is unchanged;
  the Java entry identity equals the Python replay in all four pricing cells; v23, v24 and v25 agree (|ADD| = 100 is
  neutral under each); P8's per-day identity X − A = (F − A) + (X − F) holds with F − A = 0 on these days, so their
  whole difference is reselection.
- **If a path cannot be constructed** the test fails (`test_0_every_case_was_constructed`); the strategy is never
  changed to make it pass.

### 22.3 ADD source records (replaces the value-and-age matching of §21.4)

- **Engine as-of rule (verified in `DayData` and `MarketView`):** `other_indexes_history` in file order; a point's
  time is the text trimmed, a full-width colon replaced, a one-digit hour padded, then ISO local time (`HH:mm` or
  `HH:mm:ss[.f]`); points at or after 16:00 are dropped; `add` counts only as a finite JSON number. At step T the
  source is the last point in file order with time ≤ T and a non-null ADD. Age = whole minutes between source and T,
  truncated. VALID iff age ≤ `maxAddAgeMinutes` (10), else STALE; no source → MISSING.
- **Source tracking:** the same rule is applied to the verified raw bytes for every window step, giving the source
  record's identity (its index in the raw file), time and value. It is cross-checked with the trace projection
  (status, age, and value when VALID). A consistent step is labelled **ENGINE AS-OF SOURCE**.
- **Fallback:** a step whose trace disagrees with the as-of result falls back to value-and-age matching and is
  labelled **INFERRED SOURCE MATCH**, with the number of candidate records; it is attributed only when exactly one
  candidate exists. All such steps are counted and listed (first 50).
- **Limitations, stated in the record:** non-integer detection does not find every contaminated ADD (an integer swap
  is undetectable); record identity is the index in the raw file; source times have the file's precision; data age
  before 2026-04-20 may be understated.
- **Synthetic tests:** the same ADD value in different records is not conflated; one contaminated point used by
  consecutive steps; source times with seconds; age truncation; a newer point superseding a contaminated one; a stale
  contaminated point; an inconsistent trace falling back to INFERRED SOURCE MATCH.

### 22.4 Contamination levels and the descriptive caveat (replaces the scoring bullet of §21.4)

- **L1:** a valid day whose raw ADD history holds a contaminated record.
- **L2:** a window step's VALID ADD came from such a record (an entry evaluation used it). Days that select it only
  as STALE are listed separately and are not L2.
- **L3 (per arm):** an L2 step whose immediate OPEN decision differs between v3's code and the arm's code, on a day
  whose final entry identity differs from v3's. L3 is not causal proof. No counterfactual with repaired data is run.
- Each level is reported separately, with day lists.
- **At scoring (Phase 3, later):** the signed Σ D_t over the L1, L2 and L3 days. If the combined improvement is
  > 1e-6 and the signed L3 sum exceeds 50 % of it, the record carries **POTENTIAL DATA-CONTAMINATION MITIGATION
  EFFECT**. If the combined improvement is ≤ 1e-6, only the signed sums are reported, with no share. Descriptive
  only: no gate, no exclusion, R1–R8a unchanged.

### 22.5 Coverage additions

- **All of arms B–E** get the transition analysis and the mechanism checks (arm B is the complete ADD removal).
- **Phase 2A table**, one row each for ±150, ±300, ±500 and complete removal (arm B): original binding trades losing
  their ADD point; original OPEN invalidated at its own step; unchanged entries; removed trades; earlier entries;
  later entries; side changes; added trade days; final trade count; changed days combined, development, reference.
  Entry-step effects and whole-day effects are separate columns. Every number comes from the full 146-day replay,
  never from the 111 trades alone.
- **Per period:** same-side and opposite-side replacements, trade count by side, critical steps (an arm's immediate
  decision differs from v3's) and critical days.
- **Monthly:** next to the step-level decision binding (`decisiveV3Point`: the step's decision under v3's code differs
  from its decision with no ADD point), the record reports the actual first eligible OPEN binding
  (`actualEntryBinding`: the decisive step is v3's actual entry step). Most decisive steps are never a day's entry.
- **Label reachability (per arm C, D, E), from facts fixed before economics:** R2 cannot pass without a changed day;
  R3 cannot pass when a period has no changed day; R8a cannot pass with at most one changed day; R6 passes or fails on
  the trade count alone (⌈0.8 · 111⌉ = 89 to ⌊1.2 · 111⌋ = 133); ADVANTAGE is possible only if all of these are
  possible. Reachability is not a result, and INSUFFICIENT REACH is a limitation, not an integrity failure: the
  validation and candidate execution continue and it is disclosed.
- **Decomposition:** X − A = (F − A) + (X − F) is checked per day and in total. A non-binding v3 trade displaced by an
  earlier OPEN is legal reselection (F = A on that day).

### 22.6 Projection and reuse limits

- The whitelist (`outcome_free_view`, the ADD projection of time, status, age and value) is the primary isolation; the
  forbidden-key scan of every coverage record is defence in depth only.
- No generic trade object enters the coverage; trade identities are (entry time, side, short strike, long strike).
  Scenario fill reads only the selected candidates' model prices and writes only validity verdicts. No exit or P&L
  field is read or written in Phase 2A.
- **E008 `coverage-full.json`:** only the date → `decisionBinding` verdicts are parsed into memory
  (`e008_binding_verdicts`); they must be reproduced by E022's own replay. **E008 provenance:** only the raw-data
  overall hash is used (`e008_raw_overall`); it must equal the bound raw overall hash.
- **Parse only what a phase needs.** Every bound file is hash-verified first. Coverage then parses the base v3 run,
  the reference and candidate configs, the E008 projections and the raw ADD history. The other runs (v3 cells and v22)
  are hash-checked only and parsed in Phase 2B.

### 22.7 Bindings (extends §21.9)

The bindings are generated in Phase 2A by `e022-add-threshold.py bindings`, run from the clean clone (`core.autocrlf =
false`; it refuses any other checkout). The file is written next to the Phase 2 records in sharedData
(`backtest-results/E022/phase2/bindings.json`), not into the clone, because any file in the clone would make the
checkout unclean; a byte-identical copy may later be added to `experiments/E022/`. The command reads only hashes and
paths: E008's provenance record (verified against its bound SHA-256 `d4c66899…c7c331`), E008's storage record (v22 runs
and `coverage-full.json` must match it), E008's manifest (its `.sha256` file must match; its periods give the frozen
valid days, which must be 146 / 95 / 51 split at 2026-08-31), and the raw files (overall hash must equal E008's). Real
bindings must contain, with full SHA-256 values:
- `design` (this file), `code` (every repository Python module actually loaded, found by walking the loaded module
  objects: `e022-add-threshold.py`, E008's driver, replay, score and randomization modules, and M011's bootstrap
  module with its own imports, 13 files at revision 2; checked against the files on disk before anything is parsed),
  `implementationCommit`, and `jar` (built in the clone);
- `rawData`: dir, 2026-04-01..2026-11-24, overall hash `90076494…fbb2` (full value in the file), 148 files;
- `validDays`: count 146, development 95, reference 51, first, last and the SHA-256 of the newline-joined dates;
- the 4 pinned v3 runs, the 4 v22 runs, the 4 reference configs, the 4 v22 configs, the 12 candidate configs,
  `e008Coverage`, `e008Manifest` and `e008Provenance`.
Real bindings missing any of these are INVALID. Real runs require `engineDirty = false` and the implementation commit;
the synthetic dirty and development-boundary exemptions apply only to `synthetic: true` bindings and never to real
data. Real inputs run only from a clean checkout. Any provenance mismatch is STOP.

### 22.8 Phase 2B limits

- Run only if Phase 2A passes and no scenario fill is invalid.
- 4 v3 regression runs and 12 candidate runs; arm B reuses the v22 runs. G0 and P1–P7; any mismatch is STOP. P8 waits
  for Phase 3.
- Engine records with economic fields may be stored and compared field by field for equality only. No profit, win
  rate, drawdown, overshoot, bootstrap, R2–R5 / R7 / R8 economics or classification is computed or read.

### 22.9 Mutation testing record

- **First run (invalid):** all 49 mutants were reported KILLED, but every one failed with `FileNotFoundError`: the
  temporary copy lacked the reference config files the tests load. No mutant was actually tested; the result was
  discarded.
- **Second run:** with the configs copied, a baseline check added and the stricter KILLED rule, T1–T4 were NOT RUN (the
  fixture imported the module's own threshold function and crashed at import) and M1, M3 and S7 survived. The fixture
  was given an independent threshold function, mechanism tests now assert the exact STOP message, and an R3 test was
  added; result 49 / 49 killed.
- **Revision 2:** the mutant set grew to 68 (contamination source, levels and caveat, age truncation, seconds,
  inferred matching, actual-entry binding, reachability, bindings and their builder, code-module closure, E008
  projection, arm B transitions). A first revision 2 run had 3 survivors (C6 L3 identity condition, C8 caveat share,
  R5 R6 lower bound) and one stale anchor (D1); tests were added and the anchor fixed. After the bindings builder was
  added, the runner's baseline check failed in the temporary copy (the new tests need E008's v22 configs, the E022
  configs and this design file); the files were added to the copy and no mutant was counted before the baseline
  passed. Mutants killed before any test method (`Ran 0 tests`, in `setUpModule`) record the exception, which is
  checked to come from the mutated logic. Final results are in `E022/mutation-results.json`.

### 22.10 Phases (replaces §21.10 statuses)

| Phase | Content | Status |
|---|---|---|
| 1 | Configs, implementation, unit and synthetic end-to-end tests, the real-engine tie-break test, mutation test | authorized; committed locally after the supplementary verification |
| 2A | Clean clone of the implementation commit: provenance → parse → project → coverage; reach; label reachability; contamination; scenario fill | authorized (one run) |
| 2B | Only if 2A passes: 4 v3 regression runs, 12 candidate runs, G0 and P1–P7, equality only | authorized, conditional |
| 3 | The one formal scoring | not authorized |

### 22.11 Implementation defect record: E008 storage-manifest paths (user, 2026-12-06; implementation commit 2)

This is an implementation repair. It changes no part of the research design: ±150 (primary), ±300 and ±500
(sensitivities), R1–R8, the reach criteria, the bootstrap, the data scope and the pricing scenarios are as frozen.

- **Original implementation commit:** `e31eb92fd1055bac31899b6deb2f9bff6226da91` (kept; no amend, reset or rewrite).
- **Where it stopped:** Phase 2A, step "bindings", in the fresh clone of e31eb92, before any raw file was parsed and
  before any coverage. Message: `STOP: E008 storage record has no entry for
  phase2/p3/run-a1.0-b1.0/20261206-082911-b19ce607.json`.
- **Wrong assumption:** `build_bindings` looked the five reused E008 files up in E008's `storage-phase2.json` under
  `phase2/<path>`. The manifest's paths are relative to `E008/phase2/` (`p3/run-<cell>/<name>.json`,
  `coverage-full.json`), so no lookup could succeed.
- **Why the tests did not catch it:** the miniature E008 record of the unit test wrote the manifest with the same
  `phase2/` prefix, so code and fixture shared one wrong assumption. Mutation testing cannot find an assumption the
  tests and the code share (lesson in `lessons-learned.md`).
- **No data problem:** an independent read-only check had already shown the SHA-256 of all five files equal to their
  manifest entries. The formal program re-verifies them (below); the manual check does not replace it.
- **Repair (`scripts/e022-add-threshold.py`):**
  - Three terms are kept apart: the *manifest-relative path* (as written in the manifest), the *storage root*
    (`E008/phase2/`, `STORAGE_ROOT`) and the *resolved physical path* (`root / rel`, resolved).
  - `load_storage_manifest(path, E008_STORAGE_SHA)` verifies the SHA-256 of the whole manifest file first
    (`e178cb2c6915e0cf75d4b556d73c700b7d0f2b8c3f86b1f143f650fe9d3d1f8c`, recorded in A033 and in E008's
    `e008_phase3.sh`), then the format `e008-storage/1`, then one entry per path; a duplicate path is a STOP.
  - `resolve_stored(entries, root, rel, what)` accepts only a plain relative path (no `..`, no drive, no backslash,
    no empty segment), requires exactly one manifest entry, requires the physical file under the resolved root, and
    requires its SHA-256 to equal the entry. There is no search, no prefix stripping and no skipping; every failure
    is a STOP. E008's manifest is never modified.
  - The v22 runs are still found as the single `p3/run-<cell>/*.json` under the storage root and then resolved
    through the manifest by the same function.
- **Tests (`scripts/test_e022_add_threshold.py`, 82 → 86):**
  - The miniature record now follows E008's real convention.
  - `test_storage_manifest_contract_of_the_real_e008_record` reads the committed non-economic projection
    `experiments/E022/fixtures/e008-storage-phase2-entries.json` (format, entry keys, the path and SHA-256 of the five
    reused files, the manifest SHA-256) and resolves every real path.
  - `test_real_e008_storage_manifest_if_present` compares the projection with the real manifest (reported as
    **skipped**, never as passed, when the file is absent).
  - `test_resolve_stored` and `test_storage_manifest_loader`: wrongly prefixed path, missing entry, entry without a
    file, SHA-256 mismatch, `..` escape, absolute, backslash, drive and empty-segment paths, a same-named file
    elsewhere under the root, a duplicate entry, a bad format.
  - `test_build_bindings_refuses` gains the prefix, duplicate, missing, format and manifest-SHA cases.
- **Mutation (`scripts/e022-mutation.py`, 68 → 77 mutants):** B7 now targets the physical SHA-256 check; new B9
  (reintroduces the `phase2/` prefix), B10 (no root-escape defence), B11 (duplicate), B12 (missing entry), B13 (file
  must exist), B14 (manifest SHA-256), B15 (format), B16 (absolute-path defences), B17 (wrong bound manifest SHA-256).
  B10 and B16 each remove both defences at once: the `..` check and the resolved-root check are redundant, so removing
  one of them alone is an equivalent mutant (first run: both survived; they were rewritten before the final run).
  The baseline is still checked first; a mutant counts as killed only under the rule of §22.9.
- **Clone script:** the first clone script ended with `java -jar tradeevo.jar --version`. The application does not
  know that option, starts the Spring service and never exits (it ran about three hours until it was stopped; no other
  process was touched). The version is now read from the JAR manifest (`Implementation-Version`, `Start-Class`,
  `Build-Jdk-Spec`) with Python's `zipfile`, no JVM is started, and the number of `java` processes is logged after
  the build. The production engine is unchanged.
- **Failed attempt, preserved:** `E022/phase2/` (`build.log`, `phase2.log`) is untouched. `E022/phase2-failure-record.json`
  lists their paths, sizes and SHA-256 and the STOP reason. The attempt produced no `bindings.json` and no coverage;
  the first formal coverage of E022 is the one in `E022/phase2-r2/`. No economic result was read and no sealed data
  was opened.
- **New execution directory:** all formal outputs of the restarted Phase 2 go to `E022/phase2-r2/` (create-only),
  from a new clean clone of the second implementation commit, nothing reused from the failed attempt.

### 22.12 Implementation defect record 2: abbreviated engine commit (user, 2026-12-06; implementation commit 3)

This is an implementation repair. It changes no hypothesis, candidate, threshold, classification rule, data scope,
reach definition, risk criterion or bootstrap method.

- **Second implementation commit:** `3ffa7ccbc4de50eb62fbc079ae4835210a556f73` (kept). First: `e31eb92…`.
- **The r2 attempt (`E022/phase2-r2/`, preserved; `E022/phase2-r2-stop-record.json`):** bindings, coverage and
  scenario fill passed; 4 regression and 12 candidate runs COMPLETED; G0 and P1–P7 PASS; the gate `candidateRuns`
  FAILED for 12 / 12 runs; overall parity STOP. r2 coverage = DONE, r2 candidate execution = COMPLETED, r2 parity =
  STOP. It is not reinterpreted as a Phase 2 pass.
- **Cause:** the engine writes the 7-character abbreviation (`3ffa7cc`) in `manifest.engineCommit`; `verify_run`
  required equality with the full 40-character bound commit. The synthetic end-to-end test took its expected commit
  from the very run it verified (`manifest.engineCommit`), so test and code shared the wrong assumption — the second
  time in this phase (§22.11).
- **Repair (`scripts/e022-add-threshold.py`):** the full commit stays the research identity; the abbreviation is only
  the engine's way of printing it.
  - `commit_identity_problems(manifest_commit, bound_full, resolver)`: the bound value must be 40 lowercase hex
    characters; the manifest value must be present, 7–40 lowercase hex characters, an exact prefix of the bound value
    and, when a resolver is given, must resolve uniquely to it (`git_resolver`: `git rev-parse --verify
    <short>^{commit}` in the clean clone; unknown or ambiguous = problem). No substring, no empty prefix, no
    truncation, no ignoring of a mismatch.
  - `engineDirty` must be false (unchanged).
  - `execution_identity_problems(bindings, prov)` (real bindings, before coverage and before parity): Git HEAD must
    equal the full bound commit, the checkout must be clean with `core.autocrlf=false`, the JAR on disk must have the
    bound SHA-256 (the clone script re-hashes it before and after the runs and logs both).
  - `parity_record` passes the resolver to every candidate run check; synthetic bindings take their full commit from
    `--engine-commit`, which must be a full SHA.
- **Independent expected value in the tests:** the expected full commit comes from the Git object database
  (`git rev-parse <short>^{commit}`) or from the independent bindings, never from the run under test. Real engine
  output is represented by `experiments/E022/fixtures/engine-manifest-commit-r2.json` (non-economic metadata of the 16
  r2 runs: all `engineCommit` values have 7 characters, `engineDirty` false, plus the independently bound full commit).
- **Tests (86 → 98 unit tests in `test_e022_add_threshold` since the second commit, 5 end-to-end tests):** accepted forms (7, 8, 12, 39, 40
  characters); rejected forms (wrong 7, 6 matching + 7th different, fewer than 7, empty, null, missing field, non-hex,
  upper case, longer than 40, a middle substring, spaces, a non-string); invalid bound commit; ambiguous or elsewhere
  resolving short commit; dirty engine; HEAD mismatch; JAR mismatch or unreadable; unclean checkout; the real r2 engine
  commits against the independently bound commit; the resolver in a temporary one-commit repository (never skipped)
  and in this repository (reported as skipped when the commit is absent); the real-engine end-to-end check
  `test_1b_…` in `test_e022_e2e`.
- **Mutation (77 → 90 mutants, all killed; `E022/mutation-results-r3.json`; the runner checks the unmutated baseline
  first and reports it with its skipped count):** K1 (strict equality restored — the defect), K2 (empty prefix), K3 (minimum length), K4 (hex and prefix
  both removed), K5 (prefix removed), K6 (substring instead of prefix), K7 (unique resolution), K8 (short bound
  commit), K9 (dirty engine), K10 (HEAD), K11 (JAR), K12 (clean checkout), K13 (resolver accepts unknown). The hex
  format check alone is redundant with the exact-prefix check (a non-hex string cannot be a prefix of a hex SHA), so
  its removal alone is an equivalent mutant and is not counted; K4 removes both. The wiring in `main` (which calls the
  functions) is covered by the real run, not by a unit test.
- **Limited artifact-contract audit (`scripts/e022-artifact-audit.py`, non-economic metadata and schema only):** on
  the real files — E008's storage manifest (format, entry keys, relative paths, SHA-256 representation), and for the 24
  runs (4 pinned v3, 4 E008 v22, 4 r2 regression, 12 r2 candidates) the run schema, status, run-manifest fields, engine
  commit representation, strategy version against the config, pricing-scenario identifier against the cell, trace
  availability against the config, date-range representation, required trade fields (presence only) and the SHA-256
  representation of every bound hash. Result on the r2 files: PASS, no further defect
  (`E022/phase2-r2-artifact-audit.json`). It is run again on the r3 files.
- **Coverage reproduction (`scripts/e022-coverage-compare.py`):** the r3 coverage must equal the r2 coverage in every
  research field (entries by day with time, side and strikes, transitions and decision classification, E008 binding
  verdicts, strength, monthly, contamination and source mapping, scenario fill, reach, the Phase 2A table). Only
  `provenance`, `code` and `bindingsSha256` (implementation commit, JAR, design hash, code hashes) may differ; there is
  no wildcard. Any other difference is a STOP.
- **r3 plan:** new clean clone of the third commit, new JAR, outputs to `E022/phase2-r3/`, nothing reused from r2;
  provenance → parse → project → coverage → reproduction check → 4 + 12 runs → G0, P1–P7 with `candidateRuns` 12 / 12.
