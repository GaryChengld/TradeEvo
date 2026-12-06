# M018 — 14:00 Entry Cutoff: research design

- **Status: revision 2, FROZEN for Phase 2** (user approval of the implementation review, 2026-12-05). Revision 0 was
  approved in principle, revision 1 in the implementation review; revision 2 records the review's decisions
  (M18-Q11, R5, Decisions 1–12, the metadata projection, §14). The rules were frozen before any real coverage or
  outcome was read.
- **Done:** design, implementation (`scripts/m018-entry-cutoff.py`), synthetic tests
  (`scripts/test_m018_entry_cutoff.py`), mutation test (`research/M018/implementation-mutation-test.*`). **Not done
  before this revision was frozen:** coverage, scoring, any use of a run file's contents. No trade P&L, entry credit,
  exit, price path or raw data was read. The inputs were approved documents, the v3 and cell configurations
  (research definitions in this repository) and the engine source.
- **Character of the study and prior exposure (disclosed).** M018 is an exploratory study on opened, much-studied
  data, with one late trade partly known. Its coverage is Outcome-free Research Logic, with Source-file Provenance
  Verification and Restricted Data Projection (§5.1): the run files, which contain economic fields, are read as bytes
  for SHA-256 and parsed as JSON; the research logic sees only the restricted projections. The author has seen one
  late-entry outcome in A031's tables (2026-08-04, a CALL entered at 14:10, a take-profit in cells 1-1 and 0.6-0.6,
  where it was still held at 15:00; in the other two cells it closed before 15:00 and its outcome there is not known
  to the author) and the entry times of the six trades affected in M017. No other outcome of an entry at or after
  14:00 is known to the author. The trade is neither excluded nor targeted, nothing more about it is read before
  scoring, and nothing in this design was chosen with that knowledge.
- v3 stays the official baseline. M016 and M017 are CLOSED; their code is reused as tools, not modified. The A021/A022
  protocol is unchanged, the sealed data stays sealed and Track B is not affected. M019–M021 stay BACKLOG.

## 1. Question

Does a credit spread opened at or after 14:00 earn enough to pay for the risk it carries over the rest of the
session? Equivalently: would v3 be better if it stopped accepting new trades at 14:00?

- **Baseline:** Original v3.
- **Candidate:** no new position from 14:00 on. The last entry evaluation is **13:55**.
- **Positions opened before 14:00** keep v3's TP, SL and 15:45 TIME exit, unchanged.
- **Not studied:** any early exit, any new holding condition, a combination with M016 or M017, re-timing a missed
  entry, any other cutoff (13:00, 13:30, 14:15, 14:30 or a search over cutoffs), any day-type experiment or new
  time-of-day rule.
- **Not presumed:** that late trades are bad. A fixed-delta credit does not necessarily fall monotonically through
  the day; late VIX, skew and price moves can change the credit actually available. The study measures; it does not
  assume.

## 2. What is already known (approved records only; not re-derived)

- v3's entry window is 10:00–15:00 (`entryEnd` 15:00 inclusive), one entry per day at most (`maxEntriesPerDay` 1),
  five-minute steps, 10-point width, short delta 0.10, slippage 0.05 per fill, commission 0, `minCredit` 0.75 not
  enforced (configuration).
- The opened sample has 111 v3 trades on 146 valid days (development 95, reference 51), in four pricing cells: 1-1
  (base), 0.6-0.6, 0.6-1.0 and 1.0-0.6 (D015, A025).
- M017's coverage found no v3 entry at 15:00 in any cell (ENTRY_1500 = 0). How many entries fall between 14:00 and
  14:55 was not known when this design was frozen; Phase 2 counts it.
- Remove-only precedents: E019 removed 7 trades and was uninformative (A024); E021 removed 24 and was NO ADVANTAGE
  (A028). M006 showed that a difference of a handful of trades cannot be detected (A020).
- The A021/A022 protocol: adoption is judged only on prospective data (paired daily difference in the base cell,
  one-sided 5-day block bootstrap, p ≤ 0.05, observed mean ≥ +8 USD per valid day, all eight criteria; C6 trade
  frequency 80–120 % of v3's; C8 near-strike rate not higher than v3's). M018 is a screen, not A021/A022.

## 3. Population, cells, periods

- The 111 v3 trades of the four pinned v3 runs used by M016 and M017 (§10), with the same pricing cells, the same
  periods (development 2026-04-01..08-31, reference 2026-09-01..2026-11-24) and the same 146 valid days (each run's
  `dataDates` minus its `dataErrors` dates; the four lists must be equal).
- **Groups** (M18-Q2; mutually exclusive, every trade of a cell in exactly one):
  - **RETAINED:** entry time < 14:00:00 (the last is 13:55);
  - **REMOVED:** entry time ≥ 14:00:00 (14:00, 14:05, … 15:00). The day becomes NO_TRADE under the candidate: no
    replacement, no earlier entry, no new search, no change to scores, strikes or side.
- The entry time is the trade's `entryTime`, the engine's market time of the OPEN decision step (a time-of-day text;
  no time zone and never the local machine's clock is involved). It must lie on the five-minute grid with seconds 0
  inside 10:00–15:00; anything else stops the study (it cannot occur in the replay, §4.2).
- Per cell: v3 trades = RETAINED + REMOVED. All valid days keep their order; a NO_TRADE day contributes 0 and a
  REMOVED day contributes 0 to the candidate. No REMOVED day is ever dropped from the paired sample.

## 4. Candidate and mechanism

### 4.1 Definition

The candidate is v3 with `entryEnd` = 13:55 and nothing else changed: scores, rules, threshold, strikes, delta,
width, fills, TP, SL, the 15:45 exit, pricing and data. Every RETAINED trade is identical to v3's, field for field
(date, side, entry time, entry fill, strikes, exit time, exit reason, exit fill, net P&L, holding time and every path
field); no P&L is recomputed. Every REMOVED trade is dropped.

### 4.2 Why an offline removal is exact (M18-Q1; source-level mechanism evidence)

From the engine source (`BacktestReplay.replay`, `Evaluator.evaluate`, `OdteSpxCreditSpreadStrategy`):
1. Each day is replayed on its own with a fresh `TradingState`; nothing carries across days, and an open position
   ends the same day (exit or settlement at the 16:00 close). A trade record carries one date (the replayed day) and
   a time-of-day exit; there is no separate exit date.
2. With `maxEntriesPerDay` = 1, the day's first OPEN is its only trade.
3. A decision at step T reads only data available at T and earlier steps; `entryEnd` enters only as a gate that
   forbids an OPEN after it (`view.time().isAfter(entryEnd)`), and in the run's coverage statistics, which do not
   touch trades. v3's strategy class has no open filter, and no entry confirmation is configured.
4. Therefore, with `entryEnd` = 13:55, every step up to 13:55 makes the same decision as in v3. A day whose v3 trade
   opened before 14:00 is unchanged. A day whose v3 trade opened at or after 14:00 had no OPEN before 14:00 and has
   none after 13:55, so it is NO_TRADE.

So the candidate's trade list is v3's list minus the REMOVED trades, in every cell, exactly. No engine run. The
conditions are verified on the pinned inputs (§5.2) and on the trade records at scoring (§6.0); any failure stops
M018 with a difference report, and no input or definition is changed to make it pass.

**Remove-only arithmetic:** per cell and period, candidate net = v3 net − REMOVED net; the paired daily difference
(candidate − v3) is 0 on a RETAINED day, −(the REMOVED trade's net) on a REMOVED day and 0 on a NO_TRADE day.

## 5. Phase 2 — outcome-free coverage (once)

### 5.1 Restricted data projections

Reading a run file's bytes for SHA-256 and parsing its JSON is provenance, not research logic. Research logic in
coverage sees only:
- **per trade**, a read-only projection (`OutcomeFreeTrade`): `date`, `side`, `entryTime`, `shortStrike`,
  `longStrike`. Any other key raises a dedicated error (not a `KeyError`, so no `get` or `in` can swallow it);
- **per run**, the non-economic fields `runId`, `status`, the price scenario's multipliers and `pricingHash`, and a
  **run metadata projection** (`run_metadata`): `dataDates`, the manifest's `missingDates` and `closedDates`, and
  only the `date` of each entry of the run's `trades`, `trace`, `days` and `dataErrors` lists. The shared helpers
  `m11._seal_problems` and `m16.valid_days` (unchanged) are called on this projection, never on the raw run; the
  tests show they give the same answer on it, receive nothing else, and that the projection reads no other key of
  the raw entries;
- the cell configurations (research definitions).

The raw run is not kept after the projections are built. **Forbidden in coverage:** entry model price, entry fill,
exit time, exit fill, net P&L, exit reason, win/loss, any path field, credit, cost, stop or touch rate, drawdown,
removed contribution, counterfactual results, R2–R5 and any classification. (The stop count check used by
M016/M017 reads exit reasons, so coverage does not use it; scoring does.)

### 5.2 Checks (stop with a difference report on any failure)

1. Each cell: `runId` and `status` COMPLETED; the seal check; the cell's price scenario; one `pricingHash` for all.
2. Each cell: 111 trades, 146 valid days equal across the cells, trades in date order, **at most one trade per valid
   day**, no trade outside the valid days (M18-Q1 item 1).
3. Each trade: entry time on the grid inside 10:00–15:00 (item 5); side CALL or PUT; numeric strikes. An illegal
   entry time is reported with the trade's identity (cell, date, side, entry time, strikes); it is not repaired and
   the trade is not excluded; that cell's counts are withheld and coverage is STOPPED_AT_COVERAGE.
4. Across the cells: identical (date, side, entry time, short strike, long strike) lists (items 2–4), so the REMOVED
   set is the same in all four cells.
5. Configurations (item 6): the cells equal v3's apart from the price scenario and trace; v3's strategy class (no
   subclass, so no open filter); `entryStart` 10:00, `entryEnd` 15:00, `exitBy` 15:45, `maxEntriesPerDay` 1, five-minute
   steps, no entry confirmation; the base cell version 3.
6. No position across days and no other state dependency (items 7–8): **source-level mechanism evidence** only at
   coverage (§4.2 and check 5). Coverage does not read exit times and does not claim to have verified, trade by
   trade, that no position crossed a day; that **trade-record verification** is done at scoring (§6.0).

### 5.3 Reports

Per cell and period (development, reference, combined): trades, valid days, RETAINED and REMOVED counts, REMOVED by
side, RETAINED by side, the entry-time distribution of all trades (five-minute steps) and of the REMOVED trades, the
retention and removal shares, C6 (§7 R6) with C6 FAIL BY CONSTRUCTION; and the REMOVED identities (date, side, entry
time, short and long strike) with their period.

### 5.4 Coverage stop conditions (M18-Q3)

Only these stop M018 at coverage: an input identity failure; a mechanism failure (§5.2); a provenance failure (§10);
no REMOVED trade in the base cell. Otherwise the counts are recorded and M018 waits for the user's review; coverage
does not authorize scoring. A small REMOVED count is reported as INSUFFICIENT REACH, which never reads as evidence
that the cutoff fails. C6 FAIL BY CONSTRUCTION (more than 22 of 111 REMOVED) is recorded, not a stop: it makes
ADVANTAGE unreachable, it is a compatibility issue with the formal validation and it does not mean the removed trades
have value. Descriptive scoring then still needs a separate approval. No count changes the cutoff, the criteria, the
frequency requirement, the cells or the periods, and no filter is developed from coverage.

## 6. Phase 3 — measures (scoring, once; fixed now, exploratory)

Every measure is per cell and per period, from the pinned run files' trade records only: no raw path, probe, JAR,
mark recomputation, new price path or backtest (M18-Q8). Units: option points (pts) of the spread price; USD per
spread (× 100). A value that cannot be computed or verified is UNKNOWN / NOT AVAILABLE (null), never 0, and every
summary carries its valid and unknown counts.

### 6.0 Trade-record verification (before any measure)

Every trade of every cell: a finite net P&L; entry ≤ exit ≤ 16:00 (the exit is a time of day and need not be on the
grid); an exit date, if a record has such a field, equal to the trade's date (the v3 records have none, §4.2); the
identity and grid checks of §5.2; the base cell's credit definition (§6.2). Any failure: STOP, no classification.

### 6.1 Candidate against v3 (all valid days)

1. Baseline and candidate net; the paired daily difference over **all** valid days of the period, in day order
   (mean, sum, and the 5-day circular block bootstrap interval of `m11x.block_bootstrap_ci`, 20000 resamples, A021's
   seed; descriptive only, per cell; the REMOVED days are not resampled alone and the cells are not pooled).
2. Profit factor (gross profit / gross loss; no losses → NO_LOSSES, no wins or losses → NO_WINS_OR_LOSSES, no number),
   expectancy (net / trades), win rate (wins / trades), average win, average loss, max single loss, worst 5 and worst
   10 (sum of the 5 / 10 lowest trades, with the count actually summed). No trades → null for every ratio.
3. Max drawdown, **recomputed** on each series of daily P&L over the period's valid days in day order (cumulative from
   0, largest peak-to-trough fall); the combined series runs over all 146 valid days in order. Never v3's drawdown
   minus anything.
4. Trade count, trades per valid day, the frequency ratio (C6).
5. The REMOVED contribution: count, winners, losers, flat, gross profit, gross loss, net; loss avoided (= gross loss)
   and profit given up (= gross profit).

### 6.2 REMOVED and RETAINED trades (descriptive)

For each trade, summarized per group (valid count, unknown count, mean, median, min, max), in four blocks:

**Credit and cost (M18-Q7, Decisions 4–5).**
- Engine facts: `entryPrice` is the **unscaled** model price at entry in every cell (`BacktestReplay`: the trade gets
  `e.candidate().price()`). `entryFill` is the model price − slippage without a scenario, and
  `min(width, a × model price) − slippage` with one (`PriceScenario.entryCredit`, a = entry multiplier).
- **Gross credit** = the cell's credit before slippage = `entryFill` + slippage, reported only when it equals the
  engine formula applied to the record's `entryPrice` (`entryPrice` without a scenario, `min(10, a × entryPrice)`
  with one) within 10⁻⁹ pts. The formula is a check; the reported value is the recorded fill + slippage, so the
  multiplier is never applied twice. **Net entry credit** = `entryFill`. A trade whose fill does not verify gets
  NOT AVAILABLE for every credit and cost ratio (counted); no raw price is read to fill it. In the base cell a
  mismatch stops scoring (the definition itself would be wrong).
- Both in pts and USD; gross / width and net / width (width 10).
- **Cost:** a uniform assumed round-trip burden at the engine's fill counts: 2 × slippage × 100 + 4 × commission
  (commission per contract per leg per fill, `BacktestReplay` FILLS_ROUND_TRIP; 0 in all four configurations, read
  from them) = 10 USD. It is not the fee a trade actually paid: a settled close has 2 commission fills and no exit
  slippage. No settlement fee model is added. Never subtracted from net P&L again (net already contains the engine's
  costs). Cost / gross credit and cost / net credit in USD; a divisor ≤ 0 or NOT AVAILABLE → UNKNOWN.
- `belowMinCredit` share (the engine's flag on the unscaled model price; the rule is not enforced in v3).

**Time and distance at entry (M18-Q9, Decision 6).**
- Minutes from entry to the 16:00 expiration and to the 15:45 exit.
- Raw signed distance in pts, CALL = short − SPX, PUT = SPX − short, SPX = `spxAtEntry`.
- **`entryEmPts`** (engine, `BacktestReplay.trade`): `spx × vix / 100 × √(max(1, minutes from the entry step to the
  close) / (252 × 390))`, with spx and vix the `spx` and `vix` facts of the OPEN decision (the same values recorded
  as `spxAtEntry` and `vixAtEntry`) and the close the pricing configuration's expiration, 16:00. It is the remaining
  expected move from entry to 16:00, not a full-day or opening EM.
- **EMrem** (M017, `em_remaining`): `SPX × VIX / 100 × √(minutes to 16:00 / (252 × 390))` from `spxAtEntry`,
  `vixAtEntry` and the entry step. For entries 10:00–15:00 the remaining minutes are 60–360, so `max(1, ·)` never
  binds and the two definitions are the same; a descriptive agreement check (relative 10⁻⁶) is reported. Both
  distances are reported, distance / `entryEmPts` and distance / EMrem; a disagreement is reported, not resolved.
  A proxy, not IV or a touch probability, and never a cutoff condition. Missing input → UNKNOWN.

**A. Holding-period risk (between entry and the actual exit; Decisions 7–8).** See §6.3.

**B. Fixed-horizon market path (may include time after the exit).** See §6.3.

Exit reasons and their counts are reported per group.

### 6.3 Path metrics: definitions and availability (M18-Q8)

| Block | Metric | Source and definition | Status |
|---|---|---|---|
| A | Stop rate | `exitReason` = STOP_LOSS | AVAILABLE |
| A | Short strike touched | `breached`: some 5-minute candle labeled after the entry step and at or before the exit time has high ≥ short (CALL) or low ≤ short (PUT) | AVAILABLE |
| A | Largest move toward the short strike | `maxMoveTowardShortEm`: max over the same candles of (high − entry SPX) for a CALL, (entry SPX − low) for a PUT, starting from 0 (so never negative; the entry observation itself counts as 0), divided by `entryEmPts`; × `entryEmPts` gives pts | AVAILABLE |
| A | Record minimum short-strike distance | raw entry distance − the move in pts: the smallest signed distance over the entry SPX and those candle extremes, as recorded. A record-derived proxy over the engine's candle window, not a tick-level or verified intrabar minimum. Its agreement with `breached` (≤ 0 ⟺ touched) is reported; `breached` is never replaced | AVAILABLE, as proxy |
| A | MAE / MFE of the spread mark | `mae`, `mfe` (USD) | AVAILABLE |
| A | Holding time | `holdMinutes` | AVAILABLE |
| B | Near-strike at 60 minutes (C8-style, ≤ 0.5 EM) | `distanceAt60mEm`: a horizon field, the market path 60 minutes after entry whether or not the trade was still open | AVAILABLE, horizon only |
| — | Time of the touch or of the largest move | — | NOT AVAILABLE |
| — | Intrabar order, the mark path between steps | — | NOT AVAILABLE |
| — | Quotes, bid/ask, IV at the short strike, probability of touch | — | NOT AVAILABLE |

Block B is not risk the position bore: a move after the exit is never read as the trade's risk. No substitute is
computed for a NOT AVAILABLE metric: no path is inferred from entry and exit, no touch from the exit reason, no SPX
move from a mark loss. Rates report hits, known, unknown and total; a group with no known value has rate UNKNOWN
(not 0: missing data is not absence of risk).

### 6.4 Sensitivity and tests (descriptive only, after scoring)

Per cell and period, on the REMOVED trades: the largest loss and largest win (date, net), the REMOVED net without
each, the share of the absolute REMOVED P&L carried by the largest one and two trades, whether the result keeps its
sign without the best day, development against reference, and the dates of the largest REMOVED loss in the four cells
(do the same dates dominate?). Fisher's exact test (two-sided) on the stop, touch and near-strike rates is a size of
difference indicator only: trades are not independent (day type, one shared session), the four cells reuse the same
days, the test is not planned as inference, and no p-value creates a rule. None of these removes trades, filters,
moves the cutoff or changes a criterion; only R4 (§7) is formal.

## 7. Evaluation and classification (M18-Q5, M18-Q6, M18-Q11; frozen)

Unit of analysis: the cell's trades and its valid days. "Improvement" in a cell and period means the candidate's net
is strictly higher than v3's, which by §4.2 is exactly **REMOVED net < 0** (the mean paired daily difference
D = −REMOVED net / valid days, so D > 0 ⟺ REMOVED net < 0; zero is not improvement). The four cells reuse the same
market days and are not independent samples; no cell may be excluded.

**R1 — Identity and Integrity Gate.**
- Every check of §5.2 and §6.0; per cell, v3 = RETAINED + REMOVED; the REMOVED identities equal the coverage
  record's; the candidate's trades are exactly v3's RETAINED records, unchanged after every measure (deep comparison
  against a copy taken before scoring); the valid days equal the coverage record's.
- Failure: STOP, no classification.

**R2 — Base Cell Improvement.** Base cell 1-1, REMOVED net (USD): development < 0 **and** reference < 0 **and**
combined < 0, all strict. A period with no REMOVED trade has REMOVED net 0 and fails.

**R3 — Pricing Scenario Agreement.** Combined REMOVED net < 0 (strict) in at least 3 of the 4 cells, the base cell
among them. A cell at 0 is not improved.

**R4 — Single-loss Robustness.** The base cell's combined REMOVED net without its single largest loss (the most
negative REMOVED trade; a tie goes to the earliest date, which cannot change the result since the tied amounts are
equal) stays < 0 (strict). Only that one contribution is removed. No losing REMOVED trade, or one REMOVED trade only,
fails.

**R5 — Drawdown Non-deterioration.** Base cell max drawdown (§6.1 item 3), candidate ≤ v3 (non-strict; tolerance
10⁻⁹ USD for floating point), in development **and** reference **and** combined. The combined drawdown is computed
over all valid days in order, not from the period values: a drawdown can span the period boundary, so two periods
that do not worsen do not guarantee a combined curve that does not. A series of zeros has drawdown 0.

**R6 — Trade Frequency.** Base cell combined: 5 × RETAINED ≥ 4 × v3 trades (integers, ≥ 80 %, non-strict), i.e.
RETAINED ≥ 89 of 111. REMOVED ≥ 23 → C6 FAIL BY CONSTRUCTION. Per-period ratios are reported, not judged.

**R7 — Descriptive Path Risk Only (M18-Q11).** Stop rate, short-strike touch rate, MAE, the move toward the short
strike, the record minimum distance (block A), the 60-minute near-strike rate (block B) and Fisher's test, REMOVED
against RETAINED, with actual denominators and UNKNOWN counts. Not an acceptance condition and never part of the
classification: a late trade can lack economic value through a low credit, a high cost share, a poor reward to risk,
little time left, adverse moves or the simulated pricing and exits, so neither a lower nor a higher stop or touch
rate decides the cutoff's economic value.

**Classification, in this order:**
1. A provenance, input, mechanism or R1 failure: **STOP**, no economic classification.
2. **ADVANTAGE:** R2, R3, R4, R5 and R6 all hold. It means EXPLORATORY SCREEN PASS only: not an approved strategy,
   not an A021/A022 validation, no permission for live use.
3. **MIXED:** not ADVANTAGE, and the base combined REMOVED net < 0.
4. **NO ADVANTAGE:** otherwise (base combined REMOVED net ≥ 0).

No criterion overrides another; descriptive results never change the label. With C6 FAIL BY CONSTRUCTION the label
is at most MIXED. **INSUFFICIENT REACH** is a separate limitation reported next to the label as factual flags (no
REMOVED trade in a period, C6 FAIL BY CONSTRUCTION, the dates of the largest REMOVED loss per cell) plus the
reviewer's judgment; there is no automatic threshold and it never replaces the label.

**Never counted as improvement:** a higher win rate alone; one avoided large loss; a result in one cell or one
period only; a gain that disappears without one trade; a gain from trading much less (R6).

**What a label allows:** none allows adoption or a change to v3. ADVANTAGE allows at most a request to register the
cutoff as a candidate for prospective validation under A021/A022 (one candidate per sealed batch), as a separate
decision. MIXED and NO ADVANTAGE close M018.

## 8. Confounders

- **Time of day and day type are confounded.** With one entry per day, a REMOVED trade marks a day on which no setup
  qualified before 14:00. Any effect of removing it mixes the time of entry with the kind of day that produces a late
  setup. M018 cannot separate the two, makes no causal claim and proposes no day-type experiment or time-of-day rule.
- **Pricing scale.** The cells change the credit, the TP and stop distances and so the outcome of the same entry;
  late entries have less time to expiry, where the model's error may be largest (A031).
- **Remaining time and the fixed 15:45 exit.** A late entry has less time to reach TP before the TIME exit; its exit
  mix differs for that reason alone.
- **Reused data.** The 146 opened days have been used by many studies; this is exploratory.

## 9. Expected limitations

- The REMOVED count was unknown when this design was frozen and may be small; the classification is not adjusted.
- Model prices, not quotes. The path fields are five-minute candle observations; no intrabar order is inferred.
- REMOVED days are not independent across cells: one market observation appears in all four.
- The cost burden is a uniform assumed round trip (§6.2).
- Coverage verifies "no position across days" only at source level; the trade-record check comes at scoring (§5.2).
- The run files containing economic fields are read for hashing and parsing; the isolation is of the research logic
  (§5.1).
- Prior exposure to one late-entry outcome (status header).

## 10. Phases (each approved separately) and provenance

1. **Design review:** revision 0 (approved in principle), revision 1 (implementation review), revision 2 (this,
   frozen).
2. **Phase 1 — implementation:** done; synthetic tests and the mutation test only.
3. **Phase 2 — coverage, once,** from a clean clone of the implementation commit, outcome-free (§5) (authorized
   2026-12-05).
4. **Phase 3 — one scoring,** only if authorized after the coverage review, then analysis A032.

**Provenance.** Checked before any data is read or parsed, in this order: the commit and a clean tree with
`core.autocrlf=false`; the design and every loaded project script bound by SHA-256; the four runs, the four cell
configurations and the pricing configuration pinned to M016/M017's values (a mismatch stops before any run is
parsed). The record binds the commit, the design, the scripts, the run, configuration and pricing hashes, the 16:00
expiration, the valid-day list (count, first, last, SHA-256 and its source) and the environment. Scoring requires the
coverage record by its approved SHA-256, with status COMPLETE, the same code binding and the same inputs, and binds
its hash. The code binding is checked again before writing. Group membership and required fields are validated before
any group-specific access; every failure is a controlled error and fails closed. Outputs are create-only, UTF-8 + LF,
no BOM, in `research/M018/`, written outside the clone so that it stays clean. No raw data, probe, JAR or engine run
is needed. Sealed data (after 2026-11-24) is never read.

## 11. Decisions (M18-Q)

| # | Question | Decision |
|---|---|---|
| M18-Q1 | Mechanism | Offline Remove-only (§4.2), verified in Phase 2 (§5.2) and at scoring (§6.0); any failure stops with a difference report; no backtest |
| M18-Q2 | Boundary | Entry < 14:00:00 RETAINED, ≥ 14:00:00 REMOVED; 13:55 is the last entry evaluation; market time; a REMOVED day is NO_TRADE |
| M18-Q3 | Coverage stops | Only identity, mechanism or provenance failure, or no REMOVED trade in the base cell; otherwise wait for the user's review |
| M18-Q4 | C6 | RETAINED ≥ 80 % of v3 (≥ 89 of 111); REMOVED ≥ 23 → C6 FAIL BY CONSTRUCTION, ADVANTAGE unreachable |
| M18-Q5 | Cells | At least 3 of 4 cells strictly improved, the base cell among them; zero is not improvement; no cell excluded |
| M18-Q6 | R1–R7 | As written in §7 |
| M18-Q7 | Credit and cost | Gross = `entryFill` + slippage, verified against the engine formula, else NOT AVAILABLE; net = `entryFill`; cost 10 USD + 4 × commission, a uniform assumed burden, descriptive only (§6.2) |
| M18-Q8 | Path | Trade-record fields only; blocks A and B and availability, §6.3 |
| M18-Q9 | Remaining EM | M017's EMrem (16:00); `entryEmPts` is the same quantity by the engine's formula; both distances reported; proxy only (§6.2) |
| M18-Q10 | Naming | Design `research/M018-entry-cutoff-1400.md`; script `scripts/m018-entry-cutoff.py`; tests `scripts/test_m018_entry_cutoff.py`; outputs `research/M018/`; analysis A032 |
| M18-Q11 | R7 role | **DESCRIPTIVE ONLY** (`R7_ROLE = "descriptive"`), decided 2026-12-05 before any real data was read |

## 12. Out of scope

Early exits; holding conditions; M016 or M017 rules; any other cutoff or a search over cutoffs; replacement trades;
changes to v3's scores, rules, strikes, exits or pricing; new pricing scenarios; parameter search; backtests; a new
strategy version; sealed data; M019–M021 (BACKLOG).

## 13. Differences from revision 0

1. **R2** states the base combined requirement explicitly (implied by development and reference).
2. **R3** requires the base cell among the 3 of 4 improved cells (M18-Q5).
3. **R5** is judged in development, reference **and combined** (revision 0: development and reference).
4. **R6** is judged on the combined count (≥ 89 of 111, M18-Q4); revision 0 said "each period".
5. **R7** is descriptive only (M18-Q11); revision 0 listed it among the ADVANTAGE requirements.
6. **Coverage stops** add a provenance failure (M18-Q3); coverage never authorizes scoring.
7. **INSUFFICIENT REACH** has no automatic threshold: flags plus the reviewer's judgment.
8. **Cost** includes commission at the engine's count (4 per round trip) and is a uniform assumed burden.
9. **Outcome-free coverage** is enforced by restricted projections of the trades and of the run metadata (§5.1).

## 14. Changes in revision 2 (implementation review, 2026-12-05; before any real data was read)

1. M18-Q11 decided: R7 DESCRIPTIVE ONLY; the classification uses R2–R6.
2. R5 adds the combined drawdown (approved revision of the research design; A021/A022 unchanged).
3. Decision 5: the scenario cells' gross credit is the recorded fill + slippage, verified against
   `min(width, a × entryPrice)`; unverified → NOT AVAILABLE.
4. Decision 6: `entryEmPts` is documented from the engine source as the remaining EM to 16:00; EMrem agrees by
   definition; both are reported.
5. Decision 7–8: the record minimum distance is a labeled proxy; holding-period (A) and fixed-horizon (B) risks are
   separate blocks.
6. Decision 9–10: illegal entry times are reported with the trade's identity; the REMOVED identities include the
   strikes.
7. Run metadata projection for the shared helpers (§5.1).
8. Source-level mechanism evidence and trade-record verification are distinguished (§5.2, §6.0); the exit time need
   not be on the grid; an exit date field, if present, must equal the date.
9. Fisher's test and the bootstrap are descriptive, with their limits stated (§6.1, §6.4).
