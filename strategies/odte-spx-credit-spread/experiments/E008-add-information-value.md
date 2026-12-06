# E008 — ADD Information Value & Randomized Control: research design

- **Status: FROZEN, revision 2 (2026-12-06), before any real data was read.**
  - Revision 0 was approved in principle (user, 2026-12-06), with the decisions E8-Q1 to E8-Q11 (§14).
  - Revision 1 recorded those decisions, corrected revision 0 where the engine differs (§15) and described the
    implementation (§16). It was approved in principle in the implementation review (user, 2026-12-06).
  - Revision 2 adds the confirmations and corrections that review asked for (§17). It is frozen with the local
    implementation commit, before Phase 2 touches real data.
- **Authorization (user, 2026-12-06, implementation review):**
  - the confirmations and corrections of §17, the final synthetic verification and the design freeze;
  - the local implementation commit (no push) and a fresh clone of it;
  - one formal randomization manifest, one formal outcome-free coverage and the scenario-fill coverage
    (Phase 2A);
  - if Phase 2A passes, the fixed Phase 2 parity verification (Phase 2B).
- **Not authorized:**
  - Phase 3: the formal scoring of the 2000 random seeds, any formal P&L ranking or classification;
  - changing the seeds, the ADD weights, the threshold, the pricing model, v3, or the engine's scenario-fill
    mechanism;
  - a new strategy version; other scoring rules; M019–M021;
  - sealed data (after 2026-11-24); push.
- **From:**
  - R001; R004-F16 (E008 ADD ablation, DEFERRED).
  - A010 (deferred pending D012); A011 (deferred, lower priority, merits open).
- **Scope change:** the ablation is extended into a rule information value experiment with randomized controls
  (user, 2026-12-06).
- **Research priority order (user, 2026-12-06):**
  1. E008 ADD Information Value;
  2. M021 Rapid Loss Development & Stop Overshoot;
  3. M019 Opening Gap Behaviour;
  4. M020 Entry Eligibility vs Position Holding Conditions.
  M019–M021 stay BACKLOG.
- **Fixed context:**
  - v3 stays the official baseline.
  - The A021/A022 protocol and the seal (no data after 2026-11-24) are unchanged. Track B is not affected.
- **Category:** RULE_INFORMATION (exploratory, opened data). E008 proposes no candidate. No result can change v3.
- **Inputs read for this design:**
  - approved documents: E003, E007, D012, A009–A011, A015–A017, A021, M016–M018, lessons learned;
  - the v3 configuration;
  - the engine source (`Evaluator`, `ScoreEntryPolicy`, `EntryPolicy`, `MarketView`, `BacktestReplay`, `Horizon`,
    `OpeningRangeGuardPolicy`);
  - the scripts `e003-rule-ablation.py` and `d012-replacement-diagnostics.py` (method only);
  - the **field names** (keys and types only) of one trace row and one trade record of the pinned v3 base run.
  No value of any trace row, trade, P&L, price path or rule result was read.

## 1. Question

Is the 1 point that real ADD gives worth more than 1 point given at random?

E008 separates six things:
1. ADD's market information;
2. its mechanical role in the score (threshold, ties, side choice);
3. its effect on the number of trades;
4. its effect on entry timing;
5. its effect on the CALL / PUT choice;
6. the resulting economics and risk.

If real ADD performs like the bulk of random replacements, E008 has **not found** incremental value beyond a random
point. It does **not** show that ADD's true effect is zero (§9.5).

## 2. What is already known (approved records; not re-derived)

- **The ADD rules in v3:**
  - `call-add-weak` (ADD < 0 → CALL +1) and `put-add-strong` (ADD > 0 → PUT +1). They are mutually exclusive.
  - ADD = 0 makes both FALSE.
  - A missing or stale ADD makes both UNKNOWN, which counts as NO_MATCH.
- **ADD gates entry:** `MarketView.requiredForEntryValid()` requires a **valid ADD** (age ≤ `maxAddAgeMinutes` 10)
  for any entry, whatever the ADD weights. ADD therefore acts on entries in two ways:
  - **(a)** as a data gate;
  - **(b)** as a 1-point score rule.
  E008 studies only (b). The gate is kept in every arm (§3).
- **Scores are computed at every step:** `EntryPolicy.evaluate` runs at every step, including HOLD, CLOSE and
  out-of-window steps. Every trace row therefore carries both scores, all rule results, both candidates (short and
  long strike, model price) and the ADD quality. This is what made E003's frozen replay exact.
- **v3's exit does not depend on scores.** `Evaluator.exit` uses SPX and VIX validity, the mark and TP / SL / TIME;
  v3 has no CLOSE rule. With `maxEntriesPerDay` 1, a trade's outcome is a function of its entry identity (date,
  entry step, side, strikes) and the pricing cell only.
- **Earlier ablations at threshold 5** (E003a, E003b, E007; A009, A010):
  - removing a rule's points removes some trades, moves others later (often to the other side) and breaks or
    creates ties;
  - the result was decided mainly by **replacement entries**, which were mildly worse (D012, A011: 12 of 12
    experiment-period cells, no mechanism supported).
  - A010 predicted that a plain ADD ablation "would very likely repeat this". E008 therefore asks a different
    question (random controls); the plain ablation is only one arm.
- **M002 (A016):**
  - |ADD| level was a CANDIDATE predictor of excursion **size** (ρ̄ 0.121, 8/8 cells);
  - ADD **direction** predicted nothing (NONE);
  - `addChange15m` was WEAK for direction.
  These are hypotheses on one sample, not findings.
- **E015 (A017):** VIX and ADD disagreeing with the side did not mark fragile entries.
- **Reach (M017, M018):** a rule's value is bounded by the trades it can change. E008 therefore counts ADD's reach
  before any economics (§6).
- **Power (M006, A021):** v3's base-cell daily P&L has mean 1.96 and standard deviation 54.72 USD over 146 days. One
  sample of this size cannot detect gains of a few USD per day.

## 3. Arms

All arms are v3 with everything unchanged except the **ADD score contribution**:
- VWAP, gamma wall, trend exhaustion, VIX confirmation and positive gamma, with all their weights;
- `scoreThreshold` 5;
- strike selection and delta 0.10; width 10;
- entry window 10:00–15:00; `maxEntriesPerDay` 1;
- TP 0.25, SL 2.0, the 15:45 exit;
- slippage 0.05, commission 0, the pricing model;
- the data validity rules, **including the valid-ADD entry gate**.

No other weight is changed and the threshold is not lowered.

**Definitions.**
- **Window step:** 10:00, 10:05, …, 15:00 (61 steps) on a valid day.
- **Valid ADD step:** a window step where the ADD quality is VALID, so `facts.add` exists.
- **ADD direction at a valid ADD step:**
  - CALL if `add` < 0;
  - PUT if `add` > 0;
  - NONE if `add` = 0.
- At a step without valid ADD, entry is impossible in every arm (gate). The ADD rule results stay as v3 computes
  them (UNKNOWN), and no arm changes them.

| Arm | Name | ADD contribution at a valid ADD step | Role |
|---|---|---|---|
| A | Original v3 | real direction: CALL +1 / PUT +1 / NONE | baseline |
| B | ADD Ablation | none: `call-add-weak` and `put-add-strong` weight 0 (config version 22), threshold 5 | deterministic ablation |
| C | Random ADD | real NONE stays NONE; a real non-zero direction is replaced by CALL or PUT with probability ½ each, independently per step | auxiliary random control |
| D | Shuffled ADD | the direction of the donor day π(d) at the same step time (rules in §3.2) | **primary random control** |

- **One side at most:** in every arm at most one side receives the ADD point at a step. Both sides together never
  happen.
- **Arm B:**
  - The engine runs v3's own replay with the two weights at 0, so later or earlier replacement entries occur
    naturally.
  - The ADD rules are still evaluated and traced, and the valid-ADD gate stays. Arm B therefore removes ADD's
    **score**, not v3's dependence on ADD **data**.
  - A different arm without the gate would ask a different question. It is not part of E008 (§13).

### 3.1 Arm C (auxiliary)

- **What is randomized:** at each valid ADD step with a real direction ≠ NONE, the direction is drawn CALL or PUT
  with probability ½ each, independently across steps, days and seeds (§5).
- **What is kept:**
  - real NONE (`add` = 0) stays NONE;
  - steps without valid ADD are untouched;
  - the 1-point weight.
- **What is destroyed:** ADD's intraday persistence and its link to the day's market.
- **What changes:** the CALL / PUT marginal frequency becomes ½ / ½, whatever the real ratio is. This is measured
  and reported (§6.3), not assumed away.

### 3.2 Arm D (primary): day shuffle within each period

- **Mapping:**
  - Per seed and period, π is a uniformly random **derangement** of that period's valid days, sorted by ISO date.
    Development has 95 days and reference 51, so the target set equals the donor set.
  - No day is its own donor (**no self-mapping**): a fixed point would give that day its real ADD, which is
    neither a control nor a shuffle.
  - Development and reference are shuffled separately. No sequence crosses periods.
- **Alignment:** a target day d at step time t takes the donor's ADD state at the same step time t on day π(d).
- **The donor's state at t** is read from the base trace row (π(d), t): quality status, plus `facts.add` when VALID.
  The target's own data validity is never changed.

| Target ADD at t | Donor ADD at t | Arm D direction at (d, t) |
|---|---|---|
| not VALID (missing or stale) | any | unchanged: rules UNKNOWN, no entry possible (gate) |
| VALID | VALID, `add` < 0 | CALL |
| VALID | VALID, `add` > 0 | PUT |
| VALID | VALID, `add` = 0 | NONE (zero-value handling) |
| VALID | not VALID, or no trace row at t | **NONE** (donor missing-data handling) |

- **Donor missing → NONE:** this is deterministic and gives no side a point.
  - It never uses the target's real direction.
  - It does not extend the donor's staleness beyond v3's 10-minute rule.
  - Two alternatives were rejected:
    - carrying the donor's last valid direction forward (it would stretch staleness);
    - using another donor (it would add a second random layer).
- **What Arm D aims to keep** (as far as the data allow): the donor day's direction distribution, its intraday
  timing, its persistence and autocorrelation, and its trigger frequency.
- **What Arm D breaks:** the link between ADD and the target day's SPX, VIX, VWAP, walls and gamma.
- **What Arm D cannot keep exactly:**
  - Wherever the donor's valid steps differ from the target's, NONE replaces the donor's direction, or the target's
    invalid steps drop it. Trigger frequency and persistence therefore change somewhat.
  - E008 measures these changes (§6.3). It claims that the shuffle preserves a property only where the measurement
    shows it.
- **Arm D is a historical control, not a signal.** A donor day's ADD is not available in real time.

### 3.3 What "replacing the ADD rule result" means in the engine

The ADD data in `MarketView` are **not** replaced. Only the two ADD rule results and their score contribution change:
- **New policy:** a research policy `AddOverridePolicy` wraps `ScoreEntryPolicy`, following the pattern of
  `OpeningRangeGuardPolicy`. It is used by a research strategy class, as for E021.
- **At each step it:**
  1. runs v3's `ScoreEntryPolicy` unchanged;
  2. subtracts the real ADD points;
  3. adds the override's points;
  4. writes the effective results under the rule names, and the real results under the names with suffix
     `:real`.
- **Everything else stays v3's:** facts, quality, candidates, the gate and `choose` (threshold, tie, side).
- **Override modes:**
  - REAL must reproduce v3 exactly (§8 P2);
  - NONE must reproduce config version 22 exactly (§8 P3);
  - SEEDED applies a seed's direction table (Arm C or D).

## 4. Population, cells, periods

- **Valid days:** each pinned v3 run's `dataDates` minus its `dataErrors` (m016.valid_days):
  - development 95 (2026-04-01 … 2026-08-31);
  - reference 51 (2026-09-01 … 2026-11-24);
  - combined 146.
  A day without a trade counts 0. Every arm uses the same valid days.
- **v3 baseline:** the four pinned v3 runs used by M016–M018:

  | Cell (a-b) | Run |
  |---|---|
  | 1-1 (base) | `20261204-011356-60461730` |
  | 0.6-0.6 | `20261204-011406-c748fa3a` |
  | 0.6-1.0 | `20261204-011415-c2146c24` |
  | 1.0-0.6 | `20261204-011423-543ac7b8` |

  - Only the base run (1-1) has trace on. The three scenario runs have trace off (revision 1 correction; revision 0
    said every run had a trace).
  - The configurations and the pricing configuration `93245827…` are pinned.
  - The base trace is the frozen input of the replay for every cell. Entry decisions use the raw model price, which
    is the same in all cells, and P5 (§8.2) checks the engine's identities across the cells.
- **Same seed, same market randomness, all four cells:** a seed's direction table is a function of (arm, seed,
  date, step time) only, so it is identical in all four cells. Entry decisions use the raw model candidate price,
  which is the same in every cell, so a seed's **entry identities** are expected to be identical in all four cells
  (checked, §8 P5). The cells then differ only in fills and exits.
- **The four cells are not independent samples,** and the 1000 seeds are not 1000 markets.
- **Opened data:** development and reference are both opened and much studied. Reference is not a blind or
  prospective test. No data after 2026-11-24 is read.

## 5. Randomization protocol (fixed before any outcome is read)

- **Number of draws:** 1000 seeds for Arm C and 1000 for Arm D, 2000 in total. The count is fixed: no extension, no
  stopping early, no seed excluded or selected.
- **Master seed:** 20261206.
- **Generator: SHA-256 in counter mode** (`scripts/e008-randomization.py`, algorithm `E008-RNG-1`).
  - Python `hashlib` only. It is version-independent and identical on any platform.
  - numpy and `random` are not used, because their method streams are not guaranteed across library versions.
  - Byte format fixed in revision 1. Domain separation tags (`seed`, `C-draw`, `D-perm`) are added to revision 0's
    strings.
- **Text encoding:** ASCII fields joined by `|`, with no trailing newline:
  - integers in decimal without leading zeros;
  - dates `yyyy-MM-dd`, times `HH:MM`;
  - the master seed `20261206`.
- **Seed:** `seed(arm, i)` = hex SHA-256 of `E008-RNG-1|seed|<arm>|20261206|<i>`, for arm ∈ {C, D} and i = 0…999.
  Seed ids are `C0000`…`C0999` and `D0000`…`D0999`.
- **Stream:** `u64(key, k)` = the first 8 bytes, big-endian, of SHA-256(`<key>|<k>`), for k = 0, 1, 2, ….
- **Integer:** `uniform_int(stream, n)` takes the next `u64` below ⌊2⁶⁴ / n⌋·n, modulo n. This is rejection
  sampling, so there is no modulo bias.
- **Arm C draw** at (seed, date, step):
  - C (the CALL point) if the lowest bit of the first byte of SHA-256(`E008-RNG-1|C-draw|<seed hex>|<date>|<time>`)
    is 0, else P (the PUT point).
  - One draw is stored for every window step of every valid day.
  - The real state decides where a draw applies, at run time: only where the real direction is CALL or PUT. A real
    zero stays NONE, and an invalid ADD keeps the gate.
- **Arm D permutation** per seed and period, with stream key `E008-RNG-1|D-perm|<seed hex>|<period>`:
  - Fisher–Yates over the period's valid days in ISO order: for i = n−1 down to 1, j = `uniform_int(i + 1)`, then
    swap.
  - A result with a fixed point is redrawn from the same stream. This gives a uniform distribution over
    derangements, with acceptance about 1/e.
  - The donor of `dates[t]` is `dates[perm[t]]`.
- **Ordering:** dates in ISO order; steps 10:00 … 15:00.
- **Independence:** nothing depends on dictionary or hash order, threads, batch order, the OS or the Java version.
  The manifest bytes are checked equal under different `PYTHONHASHSEED` values.
- **Seed manifest** (`e008-manifest/1`), canonical JSON (sorted keys, no spaces, ASCII, final newline). It holds:
  - the format, algorithm, master seed, N, the two ADD rule names, the 61 steps and the two periods' valid days;
  - per C seed: its id, its seed and its draw strings (date → 61 × C/P);
  - per D seed: its id, its seed, its donor map (date → donor date) and the redraw count per period;
  - the SHA-256 of every seed's table.
  The manifest's SHA-256 is recorded before any engine run. The Java runner reads the manifest; it does not
  re-implement the RNG. Its only input is the list of valid days per period, and it must regenerate byte for byte
  from that list (checked at coverage).
- **Forbidden:** choosing, excluding or reweighting seeds; changing N or the rules after seeing results; adopting any
  seed or random strategy as a candidate.

## 6. Outcome-free analyses (Phase 2, before any economics)

### 6.1 Binding count on v3's 111 trades (base cell; the identities are checked equal in all cells)

At the trade's entry step T, with recorded scores (c, p) and own side S:

| # | Count | Definition |
|---|---|---|
| 1 | ADD TRUE (own side) | S's ADD rule TRUE |
| 1b | ADD TRUE (other side) | the other side's ADD rule TRUE |
| 2 | ADD FALSE on both sides | `add` = 0 |
| 3 | ADD UNKNOWN | expected 0 (gate); counted |
| 4 | Score = 5 | own score = 5 |
| 5 | **Self-binding** | own ADD TRUE and own score − 1 < 5 |
| 6 | **Tie / flip binding** | own ADD TRUE, own − 1 ≥ 5, and the other side ≥ own − 1 |
| — | **Decision-binding at T** | 5 or 6: the OPEN at T does not happen with ADD at 0 |
| 7 | **Day unaffected (Arm B)** | the frozen-replay Arm B entry of the day equals v3's (date, time, side, strikes) |

- **Triggered is not decision-binding.**
- **Day effects of Arm B:** a decision-independent trade can still change under Arm B. If an earlier step was tied
  only because of the other side's ADD point, removing that point breaks the tie, and Arm B may enter **earlier**.
  So #7 is counted by whole-day replay, not from T alone.
- **Breakdowns:** CALL / PUT; development / reference / combined; entry hour (10:00–10:55, …, 14:00–15:00), and the
  10:00 step separately.

### 6.2 Reach on the full evaluation grid (random arms can create new dates)

On every window step of every valid day, with c₀, p₀ the scores without ADD, an ADD assignment can give three
variants: (c₀, p₀), (c₀ + 1, p₀), (c₀, p₀ + 1).
- **ADD-pivotal step:** the step's decision (OPEN side or no trade, given v3's gate and price checks) differs between
  the variants.
- **Reported:**
  - pivotal steps and days;
  - **potential added days:** days without a v3 trade on which some assignment opens;
  - **potential earlier, later and opposite-side entries** on v3's trade days;
  - the **entry universe U** = all (date, step, side) that some assignment can open.
- **Every arm's entries lie in U.** |U| is the upper bound of distinct trades any seed can make: at most 146 × 61 × 2
  = 17,812 per cell, and in practice much fewer.

### 6.3 Properties of the randomized directions (measured, not assumed)

Over all target-valid steps, real versus Arm C versus Arm D (distribution over seeds):
- the CALL / PUT / NONE frequencies;
- the donor-missing rate (Arm D);
- persistence: the mean run length of an unchanged direction within a day, and lag-1 agreement;
- the intraday profile (CALL share by hour);
- **alignment with the other rules:** the share of ADD points that go to the side whose VWAP rule is TRUE, and to the
  side v3 would otherwise lead.

Alignment matters for interpretation:
- Real ADD (breadth) tends to move with SPX, as VWAP and exhaustion do.
- A shuffle breaks that alignment, which changes how often scores concentrate on one side and so how often and when
  the strategy trades.
- A difference between A and D therefore measures ADD's **same-day alignment** as a whole: market information plus
  the mechanical effect of agreeing with the other rules. E008 cannot separate the two; it reports the alignment
  and the trade frequency effects next to the result (§11).

### 6.4 Entry replay of every seed (identities only)

- **Method:** the frozen replay of E003 (`eligible_entry` and `replay_entries`) with the ADD contribution replaced.
- **Coverage:** every seed, every arm, every cell.
- **Output:** each day's entry identity, or no trade.
- **Reported (outcome-free):**
  - per seed: trades, no-trade days, CALL / PUT, entry-time histogram;
  - per seed against v3, by day category: identical, removed, added, earlier, later, side change (§7.4).

### 6.5 Coverage stop conditions

The run stops with a difference report on any of these:
- a pin, provenance or sealed-date violation;
- the trace and engine ADD states disagree;
- an entry outside the window;
- more than one trade per day;
- entry identities differ across the four cells for the same seed;
- the seed manifest does not match its SHA-256.

Counts never change any definition, threshold, N, arm or period.

## 7. Measures (Phase 3, scoring once)

### 7.1 Daily economics (per arm or seed, cell and period)

- **Daily net P&L** over all valid days, no trade = 0:
  - net P&L; mean daily P&L (daily expectancy); per-trade expectancy;
  - profit factor (none when there is no loss); win rate, average win, average loss;
  - **maximum drawdown** of the daily cumulative curve, recomputed over all valid days in order (combined not taken
    from the periods);
  - maximum single-trade loss; the sums of the worst 5 and worst 10 trades;
  - trades and trades per valid day;
  - mean and median holding minutes;
  - CALL / PUT counts; exit-reason counts.
- **Stops and overshoot** (descriptive; no stop rule is designed, and M021 is not started):
  - stop rate per trade and per valid day;
  - **first-5-minute stop rate** (STOP_LOSS with `holdMinutes` ≤ 5) and **first-10-minute stop rate** (≤ 10);
  - **stop overshoot** of a stopped trade = max(0, exit mark − 2 × entry fill) × 100 USD, where exit mark = exit
    fill − slippage, using the cell's own recorded values (the engine's stop level is mark ≥ stopLossMultiple ×
    entry fill);
  - gross overshoot, overshoot per stop, overshoot per valid day.

### 7.2 Pricing-independent path risk (from the trade record; no option mark)

| Window | Measure (per trade, and per valid day = sum over trades / valid days) |
|---|---|
| At entry | initial short-strike distance (points); distance / remaining EM (`entryEmPts`, entry to 16:00) |
| Fixed 30 / 60 min (may extend past the exit) | `distanceAt30mEm`, `distanceAt60mEm`; near-strike at 60 min (≤ 0.5 EM, A021 C8) |
| Fixed to 15:45 (market path, length depends on the entry time) | `horizonMaePts`; `horizonBreached` (null = UNKNOWN); near-short bar (`nearShortBarCount` > 0, ≤ 0.25 EM) |
| Actual holding period | max adverse SPX move (`maxMoveTowardShortEm` × `entryEmPts`, and in EM); short-strike touch (`breached`) |

- UNKNOWN is reported with its count and never counted as no risk.
- Model marks are not read as market risk.
- Per-valid-day figures guard against a strategy that looks safer only because it trades less.

### 7.3 Random-control distributions

- **For every measure,** cell and period, over the 1000 seeds of an arm:
  - mean, median, standard deviation;
  - percentiles P5, P25, P50, P75, P95 (type 7, linear interpolation, fixed now);
  - v3's value and v3's **percentile rank** (§9.1).
- **Trade frequency:** the distribution of trade counts and v3's rank; per-trade and per-day expectancy;
  entry-time and no-trade-day distributions; side distribution.
- **Frequency band (descriptive only):** the seeds whose combined trade count is within ±5 % of v3's (fixed now).
  It is always reported next to, never instead of, all 1000. A similar count does not control entry selection.

### 7.4 Arm B, decomposition and the filter-only diagnostic

- **Arm B against A (base cell):** the paired daily difference, with the descriptive 5-day block bootstrap interval
  of M016–M018, per period and cell.
- **Day categories (Arm B against A, and per seed against A):**
  - identical; removed (no trade);
  - added (no v3 trade);
  - earlier; later; side change.
  Strikes change only with time or side. Each category's count and net contribution are reported.
- **Filter-only (descriptive; not Arm B):**
  - v3 minus its **decision-binding** trades (§6.1), with no replacement. The removal is exact because each day is
    independent (M018 §4.2 argument; checked).
  - Reported separately:
    - ADD-dependent trades (removed);
    - ADD-independent trades;
    - Arm B's replacement, added, earlier and later trades;
    - Arm B's side changes.
  - This separates the quality of the trades ADD selected from the effect of re-selecting entries.

## 8. Execution route and parity (before scoring)

### 8.1 Route (recommended; question E8-Q1)

**Primary route: engine batch runner with the override policy.**
- **How it runs:**
  - A research CLI command loads each cell's day files once (dates ≤ 2026-11-24 only) and replays all 146 days
    per seed with `AddOverridePolicy`, using the unchanged `BacktestReplay` and exit code.
  - Trace is off.
  - Output, per cell and seed: one create-only gzip record holding the engine's run record and trades (§16.3).
    The **deduplicated trade table** keyed by entry identity (date, entry time, side, short, long) is built from
    these records in Python, where P6 checks it.
- **The trade table is the cache:**
  - Its key holds the complete identity.
  - Entry fill, exits and path fields depend only on the identity and the cell's settings (§2).
  - If a key recurs, its record must be **identical** (checked; any difference stops).

**Independent check:** the Python frozen replay (§6.4) recomputes every seed's entries from the base trace. Engine
and replay must agree for **all** 2000 × 4 seed-cells, not a sample.

**Alternative (question E8-Q1): frozen replay plus a forced-entry cache.**
- Python selects each seed's entries from U.
- A forced-entry Java runner computes each element of U once per cell.
- It is cheaper: about |U| × 4 day replays instead of 8000 × 146.
- It assembles results outside the engine and needs the full runner anyway for parity seeds.
- It is recommended only if the measured runtime of the primary route exceeds the budget (E8-Q10). Switching needs
  the user's approval.

**Compute estimate** (measured on synthetic data, §16.6):
- 8000 seed-cell replays, plus 8 for A and B, plus the parity runs.
- With 146 synthetic days of real file size and trace off, one JVM measured:
  - 0.5 s to load the data;
  - 0.74 s per Arm C seed and 0.89 s per Arm D seed (median);
  - a peak heap of about 580 MB.
- That is about 27 minutes per cell and about 1.8 hours for the four cells in sequence.
- The Python coverage at N = 1000 + 1000 took about 3 minutes.
- The real time is measured again on the parity seeds in Phase 2, before the formal run.

**Storage:**
- Bulk outputs (trade tables, seed selections) go outside the repository, under
  `C:/Workspaces/sharedData/ODTE-SPX/backtest-results/E008/`, create-only and bound by SHA-256.
- The repository keeps the manifests, coverage, score and report files (E8-Q7).

### 8.2 Parity gates (any material difference stops; no rerun or adjustment to pass)

| Gate | What is compared | Pass |
|---|---|---|
| P1 v3 regression | the new JAR, v3 config, 4 cells, full CLI runs, against the 4 pinned runs | trades and trace identical (excluding run id, timestamps and engine commit) |
| P2 override REAL | batch runner, REAL mode, 4 cells, against the pinned runs | trades identical |
| P3 Arm B | (i) config v22 full CLI runs, 4 cells; (ii) batch runner NONE mode; (iii) Python frozen replay with ADD 0 | (ii) = (i) trades identical; (iii) entries = (i) |
| P4 random seeds | seeds C0–C4 and D0–D4 (fixed now): full CLI runs of the research strategy, against the batch runner and the Python replay, 4 cells | identical entry time, side, strikes, entry fill, exit time, exit reason, exit fill, net P&L |
| P5 four cells | for every seed: entry identities equal across the 4 cells | identical |
| P6 cache | every recurring identity in a cell has an identical record | identical |
| P7 randomization | the runner's applied directions per seed, against the manifest and the trace-derived ADD states | identical for all 2000 seeds |

- **What equality means:** the same code path, so values are expected bit for bit, and exact equality is required.
  A float tolerance (1e-9 price, 1e-6 USD) applies only where the M016 P1/P2 precedent compared different code
  paths.
- **Outcome-blind:** parity compares economic fields for equality only. No aggregate, sum or classification is
  computed or shown before scoring.

## 9. Evaluation and classification (proposed; frozen only after review)

### 9.1 Primary endpoint and rank

- **Endpoint:** the **base cell (1-1), combined period, mean daily net P&L** over the 146 valid days (no trade = 0).
- **Arms:**
  - Arm D is the primary control.
  - Arm C is the auxiliary control, used only as the consistency condition below.
  - Arm B is the deterministic ablation, read separately (§9.4).
  No arm is chosen afterwards.
- **Notation:** for an arm X ∈ {C, D}, cell c and period p, with N = 1000:
  - m_A = v3's mean daily net;
  - m_s = seed s's mean daily net, for s = 1…N;
  - D_s = m_A − m_s.
- **Tie:** seed s ties v3 when |total net_s − total net_A| ≤ 10⁻⁶ USD.
- **Rank** R = (L + ½·T) / N, where:
  - L = the number of seeds with m_s < m_A, ties excluded;
  - T = the number of ties.
  R is the share of seeds v3 beats, with ties counted as half.
- **Also reported:**
  - the number of ties;
  - the exceedance share E = #{m_s ≥ m_A} / N;
  - the Monte Carlo standard error √(R(1 − R)/N), about 0.007 at R = 0.95.

### 9.2 Labels (E8-Q5 as approved; in this order; frozen with revision 1)

**Tolerance.**
- Every comparison that decides the label is made on the **totals** scale (USD over the period's valid days), with
  TOL = 10⁻⁶ USD. Mean daily P&L orders exactly like the total, because every arm and seed uses the same days.
- "x strictly above y" means x − y > TOL; "x strictly below y" means y − x > TOL.
- "x ≤ y" means not strictly above; "x ≥ y" means not strictly below.
- A seed ties v3 when |x − y| ≤ TOL.
- The same rules apply to the Arm D medians and percentiles of totals and drawdowns. These are type 7 percentiles
  computed exactly from exact totals: every netPnl is read as the Fraction of its shortest decimal form.
- Ranks are exact fractions, so R ≥ 0.95 is tested without rounding.

**Notation** (base cell 1-1 unless named; N = 1000):
- R_D(p) and R_C(p) are v3's ranks against Arm D and Arm C in period p (§9.1).
- MED_D(c, p) is the Arm D median total in cell c and period p.
- DD is v3's maximum drawdown. DD_D P5, P50 and P95 are Arm D's drawdown percentiles.

1. **STOP:** any provenance, seal, parity (P1–P7), input-integrity or seed-completeness failure, or a required
   metric that is not available. No classification. A partial run (missing seeds) is a STOP and gets no
   classification.

2. **POSITIVE INFORMATION VALUE** (exploratory; not proven predictive power; not A021/A022 evidence) if all hold:
   - **P1:** R_D(combined) ≥ 0.95.
   - **P2:** v3's development total is strictly above MED_D(1-1, development), and its reference total is strictly
     above MED_D(1-1, reference).
   - **P3:** v3's combined total is strictly above MED_D(c, combined) in ≥ 3 of the 4 cells, the base cell among
     them.
   - **P4:** DD(combined) ≤ DD_D P95(combined). This only excludes a severe drawdown; it is not a proven risk
     advantage.
   - **P5:** R_C(combined) > 0.5.

3. **POTENTIALLY NEGATIVE INFORMATION VALUE,** with its subtype:
   - **NEGATIVE ECONOMIC EVIDENCE** if all hold:
     - **N1:** R_D(combined) ≤ 0.05;
     - **N2:** development and reference totals both strictly below their D medians;
     - **N3:** strictly below MED_D(c, combined) in ≥ 3 of 4 cells, base included;
     - **N4:** DD(combined) ≥ DD_D P5(combined);
     - **N5:** R_C(combined) < 0.5.
   - **NEGATIVE RISK EVIDENCE** if all hold:
     - **R1:** 0.25 ≤ R_D(combined) ≤ 0.75;
     - **R2:** DD(combined) strictly above DD_D P95(combined);
     - **R3:** DD(development) and DD(reference) both strictly above their Arm D drawdown medians.
   The two subtypes exclude each other (N1 and R1 cannot both hold).

4. **MIXED / INCONCLUSIVE** if no label of 2 or 3 holds and at least one of these triggers holds:
   - **M1:** R_D(combined) is in an outer tail (≥ 0.95 or ≤ 0.05), but the matching label's other conditions fail;
   - **M2:** development and reference are in opposite outer tails (R_D(dev) ≥ 0.95 and R_D(ref) ≤ 0.05, or the
     reverse);
   - **M3:** R_D(combined) and R_C(combined) are in opposite outer tails;
   - **M4:** R_D(combined) is in [0.25, 0.75] and DD(combined) is strictly below DD_D P5 or strictly above
     DD_D P95.

5. **NO DEMONSTRATED INFORMATION VALUE:** otherwise. This is not a proof of zero effect or of equivalence.

**INSUFFICIENT REACH** is a separate limitation, reported next to the label and never instead of it.
- It is decided at the **Coverage Review**, before any economics, with no automatic threshold.
- It is decided from these facts:
  - the binding count;
  - the pivotal step and day counts;
  - the number of unique seed sequences;
  - the share of seeds identical to v3;
  - the IQR of the seeds' trade counts;
  - ties, which are measured at scoring.
- The threshold, the weights and the randomization are never tuned to gain reach.

**Practical value** (descriptive):
- v3 minus the random mean, and v3 minus the random median, per valid day and cumulative, per cell, period and arm.
- 8 USD/day is shown for reference only. It is not a threshold.
- Rank, practical magnitude and formal forward validation are three distinct questions.

**Synthetic boundary tests** cover every condition at its boundary (§16.5). Nothing is adjusted after results.

### 9.3 What the rank is and is not

- **No significance claim.** R is a position in a randomization distribution built on the same 146 days. It is a
  significance test (p ≈ 1 − R) only if, under "ADD carries no information", the real day-to-ADD assignment were
  exchangeable with the shuffled ones. That is not assumed:
  - the derangement excludes the real assignment from the support;
  - shuffles stay within periods;
  - ADD validity masks and calendar effects (trend periods) differ between days.
  The rank and the tail shares are therefore descriptive. A "randomization tail proportion" (1 + #{D_s ≤ 0}) / (N + 1)
  is shown with this caveat.
- **Many comparisons:** the arms, cells, periods and measures make many comparisons. Only the conditions in §9.2
  decide the label; every other comparison is descriptive.

### 9.4 Arm B reading (descriptive, not a label of E008)

- **REMOVAL BETTER:** the paired mean daily difference (B − A) is > 0 in development, reference and combined (base
  cell), and > 0 combined in ≥ 3 of 4 cells.
- **REMOVAL WORSE:** the same with < 0.
- **NOT DISTINGUISHED:** otherwise.

The block-bootstrap interval is reported, but it is not a criterion. No reading changes v3.

### 9.5 No-difference is not equivalence

- "NO DEMONSTRATED INFORMATION VALUE" means only that no advantage was found. It never means that ADD's value has
  been shown to be zero or equivalent to random.
- **Equivalence (recommended, E8-Q6):** E008 makes **no equivalence claim**. An equivalence claim would need a margin
  fixed in advance and a test whose sampling distribution reflects market uncertainty, not seed variation. The
  randomization distribution measures what the same 146 days do under other ADD assignments. It does not measure how
  v3's result would vary on other days.
- **Practical size:** the difference m_A − (Arm D median) is reported in USD per valid day and over 146 days. As
  context only, it is set beside the +8 USD per valid day adoption bar fixed for candidates after A021. That bar
  does not apply to E008, which proposes no candidate.

## 10. Final questions the report must answer

1. Is real ADD better than random ADD (Arm C)?
2. Is it better than shuffled ADD (Arm D)?
3. Does ADD's point carry identifiable information value?
4. Does ADD act mainly through trade count, entry time or side choice?
5. Does it improve per-trade quality?
6. Does it reduce fast stops?
7. Does it reduce stop overshoot?
8. Does it reduce maximum drawdown?
9. Does it act differently on CALL and PUT?
10. Is removing ADD better than real ADD (Arm B)?
11. Is the result consistent across the two periods?
12. Is it sensitive to the pricing model (the four cells)?
13. Should future strategy versions keep, remove or redesign ADD?

Question 13 can only raise a hypothesis for a separate experiment under A021/A022. No seed, random strategy or Arm B
becomes a candidate.

## 11. Confounders and known limitations

- **Alignment (§6.3):** real ADD tends to agree with VWAP and trend. Any A − D difference mixes market information with
  the mechanical effect of agreement on score concentration, trade count and timing.
- **Replacement entries (D012):** every arm except A shifts entries. Replacements were mildly worse in every earlier
  ablation, so part of any A − B or A − D gap may be the cost of re-selection, not ADD's information. The
  filter-only diagnostic and the day categories show this; they do not remove it.
- **The validity gate stays:** ADD's role as a data gate is not studied. Steps blocked only by missing ADD are counted
  (§6.2) but never opened.
- **Arm C:** it changes the CALL / PUT marginal to ½ / ½ and removes persistence, so it is a cruder control than D.
- **Arm D:** donor-missing NONE and the validity mismatch change the trigger frequency and persistence (measured). A
  derangement within 51 reference days has limited diversity: about 51! / e assignments exist, but many seeds share
  most binding-day outcomes.
- **Same data:** 1000 seeds on the same 146 days. The distribution's width reflects the reach of ADD, not market
  variation. With few pivotal days the distribution is lumpy and many seeds may tie or share outcomes.
- **Opened data:** both periods have been studied many times. Reference is not prospective, and every result is
  exploratory.
- **Pricing:**
  - model marks, not quotes; the real-fill ratio is about 1.7 (lessons).
  - The four cells re-price the same trades.
  - Path measures are five-minute candle observations.
- **Power (A021):** a daily standard deviation of about 55 USD makes per-day differences of a few USD undetectable on
  146 days.
- **ADD level only:** E008 tests v3's sign rule, not ADD changes (E011) or ADD size (A016 CANDIDATE).
- **One rule only:** no other rule is randomized. A future rule information value ranking needs a separate design per
  rule (§13).

## 12. Phases and provenance

| Phase | Content | Status |
|---|---|---|
| 0 | This design, reviewed and frozen | revision 2 frozen with the implementation commit |
| 1 | Implementation with synthetic tests only. **Python:** randomization and manifest, frozen replay with override, binding and reach, scoring and report. **Java:** `AddOverridePolicy`, the research strategy class, the batch runner. Mutation tests; no real data | done on synthetic data (§16, §17); approved |
| 2 | From a clean clone of the implementation commit. **2A:** provenance, the seed manifest, outcome-free coverage (§6) and the scenario-fill coverage (§17.2). **2B** (only if 2A passes): P1–P4, and P5–P7 on the parity seeds; runtime measured. Outcome-free coverage followed by equality-only economic parity verification (§17.15) | authorized |
| 3 | One formal scoring: all seeds, P5–P7 on all, measures, labels; A-series analysis | not authorized |

**Provenance**, as in M015–M018:
- the implementation commit; the bound design SHA-256; every script loaded (bound by SHA-256);
- the JAR SHA-256 and the engine commit in every run manifest;
- the raw data hash; run hashes; configurations; the pricing configuration hash;
- the seed manifest SHA-256 and the algorithm version;
- the parity records; the trade table and selection file SHA-256 with their input versions;
- the coverage and score records, each binding its predecessor by SHA-256.

**Outputs and commits:**
- All outputs are UTF-8, LF, no BOM, create-only, and set read-only after writing.
- Bound files keep their bytes.
- Staged bytes are verified before commit, and a fresh clone is verified after.

## 13. Out of scope

- A changed ADD weight, threshold or rule; ADD changes (E011); an arm without the ADD validity gate.
- Randomizing any other rule, or several at once.
- A generic randomization framework. E008 is the pilot of a possible future rule information value ranking (VIX,
  positive gamma, VWAP, exhaustion, walls), each designed separately because trigger rates, weights, persistence and
  dependencies differ. A 50/50 replacement is not assumed to fit every rule.
- A stop rule, M021 itself, M019, M020, new strategy versions, sealed data.

## 14. Decisions (E8-Q; approved by the user 2026-12-06)

| # | Decision |
|---|---|
| E8-Q1 | **Route:** the engine batch runner, an independent Python frozen replay, and a deduplicated trade outcome table, in three layers: rule override, generic batch execution, analysis. No general framework. `BacktestReplay`, v3's decisions, the pricing and the exits are unchanged. REAL must reproduce v3 exactly and NONE must reproduce v22 exactly; any other behaviour change is a regression. The `:real` diagnostic results are never scored, never change rule priority and are never used as inputs |
| E8-Q2 | **The valid-ADD gate stays in every arm.** Conclusions are limited to the ADD directional scoring rule. They are never read as "ADD data has no value", and never as a reason to stop collecting ADD |
| E8-Q3 | **Arm D:** a derangement within each period; no crossing between periods; no self-mapping; a whole donor day, aligned by evaluation time. Target invalid → the gate stays. Target valid → the donor's direction; donor missing, invalid, stale or zero → NONE. Never the target's real ADD, never future data, never donors chosen by P&L. A real zero with a non-zero donor takes the donor's direction (Arm C keeps the zero). Frequency, autocorrelation, persistence, balance and correlations are measured, never claimed preserved. Shuffle diagnostics are reported in Phase 2 (§6.3). The limitation stays: independent information cannot be separated from the alignment effect. No conditional shuffle arm |
| E8-Q4 | **Arm C:** 50/50 per step on valid non-zero ADD; never both sides; real 0 → NONE; invalid → the gate. The actual deviation from 50/50 is reported, not forced |
| E8-Q5 | **Classification:** §9.2 as rewritten in revision 1 (P1–P5, N1–N5, R1–R3, M1–M4, the tolerance rules), INSUFFICIENT REACH decided at the Coverage Review, practical value descriptive |
| E8-Q6 | **No equivalence claim.** The distribution is a conditional randomization distribution on the same sessions. The rank is descriptive (no "p < 0.05 proves"). The Monte Carlo SE reflects only the seed sampling |
| E8-Q7 | **Storage:** bulk outputs under `C:/Workspaces/sharedData/ODTE-SPX/backtest-results/E008/` (not in GitHub, not only in a scratchpad), create-only and verified after the run. The repository keeps the design, implementation, tests, algorithm, master seed, the manifest's regeneration definition and SHA-256, the provenance, relative paths, byte counts, schema versions, the reproduction method, the summaries and the final analysis. Per-seed records stay auditable. A fresh-clone check covers repository files only |
| E8-Q8 | **Versions:** v22 is an EXPERIMENTAL CONFIGURATION (Arm B) and does not replace v3. Seeds get no versions, and no seed becomes a candidate |
| E8-Q9 | **Parity seeds:** C0000–C0004 and D0000–D0004, all four cells, P1–P7. P5 is checked, not assumed. A mismatch stops with the identity, scores, model price, transformation and rejection reason; no forced unification. P6 checks the records; the cache key is the date, entry time, side, strikes, cell and strategy/pricing binding. The economic outcome cache is distinct from the seed-specific decision metadata (`callScore`, `putScore`, `ruleResults`), which is kept per seed and never required to match |
| E8-Q10 | **Runtime:** 24 hours at most. Phase 2 measures data load, time per seed, memory, JVM start, output size, the Python replay and the total. Allowed: reusing immutable data, read-only configs, trace off, less serialization, batching. No mutable strategy state across seeds; parallel runs must be deterministic. No forced-entry cache now. Resume continues only the frozen unfinished seeds, and a partial run gives no classification |
| E8-Q11 | **Frequency band:** ±5 % of v3's combined trade count (111 → 106–116), descriptive: the count, share, distributions and v3's rank. Never widened |

## 15. Changes in revision 1 (2026-12-06; before any real data was read)

1. **Decisions:** E8-Q1–E8-Q11 are recorded (§14). §9.2 is replaced by the approved classification with explicit
   tolerance rules. Revision 0's MIXED list gains M3 and M4. The negative label gains N4 and its two subtypes.
2. **Traces (§4):** only the base run has a trace. Revision 0 said every pinned run had one.
3. **Generator byte format (§5):**
   - Domain tags are added.
   - The manifest stores Arm C's raw draws for every step and Arm D's donor map, not applied codes. It is therefore
     a function of the valid-day list only, and the real ADD states are applied at run time, identically in Java
     and Python.
4. **Scenario fill finding (engine source):**
   - With a price scenario, `BacktestReplay` fills an entry at min(width, a × model price) − slippage. It throws when
     that is not above 0, and the run is FAILED.
   - The entry check uses the raw model price. At a = 0.6, a candidate priced in (0.05, 0.0833] passes the entry
     check but fails the scaled fill.
   - The coverage lists every reachable identity with that property, per scenario multiplier, before any economics.
   - Any such identity reached by a seed stops the scenario cell's run, which is a STOP: no forced unification.
   - The synthetic 146-day set had 4 such reachable identities (§16.6). The real count is known only at Phase 2.
5. **Arm D donor states:**
   - The engine reads them from the donor day's own `MarketView` in the same run, with the same data and rules as
     the trace.
   - The Python replay reads them from the base trace.
   - P7 compares the two through the digest of the applied codes.
6. **Override scope:**
   - NONE removes the ADD points at every valid-ADD step, inside and outside the window, so its trace equals v22's.
   - REAL and SEEDED act only at the 61 window steps, where an entry is possible.
   - The research class refuses `entryConfirmationSteps` ≠ 1, any mode other than BACKTEST, and ADD rules whose
     `onUnknown` is not NO_MATCH.
7. **Binding categories:**
   - At the entry step, a trade is SELF_BELOW (own score without ADD < threshold), TIE, FLIP or NOT_BINDING. FLIP is
     impossible with weight 1 but is counted.
   - Day categories have a fine form and the coarse form of the approval: UNCHANGED, REMOVED, ADDED, EARLIER, LATER,
     SAME_SIDE_REPLACEMENT, OPPOSITE_SIDE_REPLACEMENT.
8. **Filter / reselection (Arm B):**
   - Filter effect = minus the net of every decision-binding v3 trade.
   - Reselection effect = Arm B's own entries on those days, plus the whole difference on every other day. An
     earlier OPEN before a non-binding v3 entry is reselection.
   - The parts sum exactly to the total difference (checked).
   - A non-binding trade that Arm B removes, or a binding trade that Arm B keeps, stops the analysis as
     inconsistent.
9. **Stops:**
   - Stop level = `stopLossMultiple` × the trade's own entry fill.
   - Overshoot = max(0, exit fill − slippage − stop level) × 100.
   - Theoretical loss at the threshold = (stop level + slippage − fill) × 100 + the round-trip commission.
   - Observed loss = −netPnl. Descriptive only.
10. **Path risk windows:**
    - The `Horizon` fields (`distanceAt30mEm`, `distanceAt60mEm`, `horizonMaePts`, `horizonBreached`,
      `nearShortBarCount`) depend only on the entry identity and the SPX path. They are reported as pricing-independent.
    - `breached`, `maxMoveTowardShortEm` and the holding minutes depend on the exit time, and so on pricing. They are
      reported separately.
    - UNKNOWN is counted with its denominator.
11. **Outputs:** bulk records (manifest, full coverage, seed records, full score) go to sharedData. The repository
    gets summary records that bind them by path, bytes and SHA-256 (§16.3).

## 16. Implementation (revision 1; synthetic data only)

### 16.1 Architecture (three layers, E8-Q1)

| Layer | Code | Role |
|---|---|---|
| Rule override | `AddOverride` (record and validation), `AddOverridePolicy`, `AddOverrideLog`, `AddOverrideOdteStrategy` (research class); two behaviour-preserving seams in `OdteSpxCreditSpreadStrategy` (`entryPolicy(context, settings, close)`, `finish(policy, result)`) | replaces only the ADD score contribution; REAL / NONE / SEEDED; logs the real and applied code of every window step |
| Batch execution (generic) | `research/BatchRunner`, `research/CreateOnlyFiles`, `cli/E008BatchCommand` (`e008-batch`) | loads a cell's data once, runs every seed through `StrategyEngine.run` (a full engine run with its own manifest), writes create-only per-seed records, resumes, stops on the first FAILED run |
| Analysis | `scripts/e008-randomization.py`, `e008-replay.py`, `e008-score.py`, `e008-add-information-value.py` (driver), `e008-synthetic.py`, `e008-mutation.py` | manifest, outcome-free view and replay, binding, reach, properties, parity checks, scoring, storage manifest |

### 16.2 Engine isolation and regression

- **v3 itself is unchanged.** The two seams return exactly what the code did before, and the v3 class's behaviour is
  covered by the whole existing suite (core 63, app 497 tests, all green).
- **REAL = v3 and NONE = the zero-weight configuration** are tested through the engine with real pricing, including
  the trace. In the synthetic end-to-end check:
  - Arm A's trades equal the v3 CLI run;
  - Arm B's equal v22's CLI runs in all four cells.
- **SEEDED** changes only the two ADD rule results and their points. The real results are kept under `<rule>:real`,
  which no score reads (tested by a mutant that scores them).
- **State:** every run builds a new policy and log. A test runs one strategy instance on different date ranges and
  seeds in turn.

### 16.3 Files and formats

| Record | Format id | Where | Content |
|---|---|---|---|
| Seed manifest | `e008-manifest/1` | sharedData; SHA-256 in the repository | §5 |
| Seed run | `e008-seed-run/1` (gzip JSON, `<seedId>.json.gz`) | sharedData `E008/batch/<cell>/` | seed, arm, manifest and config SHA-256, run id, status, error, strategy and data hashes, the run manifest, dates, metrics, warnings, `addOverride` (identity, digest of the applied codes, counts), data errors, trades |
| Batch session | `e008-batch-session/1` | next to the seed runs | selection, inputs and SHA-256, timings, data load, heap, processors, per-seed time, bytes and trades |
| Coverage | `e008-coverage/1` (full), `e008-coverage-summary/1` | full in sharedData; summary in the repository | binding, reach, properties, insufficient-reach facts, scenario-fill check; the full record adds every seed's entries and digests, the exact reach sets and the grid |
| Check | `e008-check/1` | repository | P5, P6, P7, engine = replay; counts only, no economic value |
| Score | `e008-score/1` (full), `e008-score-summary/1` | full in sharedData; summary in the repository | classification, ranks, practical value, distributions, v3's measures, the Arm B reading and decomposition, per-seed totals, drawdowns and trades |
| Storage | `e008-storage/1` | repository | relative path, bytes and SHA-256 of every bulk file; `storage --verify` rechecks them |

Every write is create-only (UTF-8, LF, final newline). Every Python output carries the SHA-256 of the four E008
scripts and the git commit and tree state.

### 16.4 Outcome-free coverage isolation

- The trace is reduced to an allowlisted view: the scores, the two ADD rule results, the quality verdict, the ADD
  code, the candidates' strikes, and one boolean saying the model price is above the slippage.
- No price, mark, market fact, exit or P&L enters the view (tested on its text).
- Trades are reduced to their identity.
- The scenario-fill check reads the candidate price but returns identities only.
- The check record compares economic fields for equality only and holds no sum or aggregate.

### 16.5 Tests

| Suite | Tests | Covers |
|---|---|---|
| `AddOverridePolicyTest` | 21 | REAL = v3, NONE, C both sides, never both, `:real` unscored, real zero, D donor C / 0 / − / P, target gate, step index, outside the window, off grid, missing draws, log codes and digest, tie broken → earlier, removed and side switch, added and later, ≤ 1 trade, `onUnknown` refused, no state leak |
| `AddOverrideStrategyTest` | 13 | through the engine with real pricing: validation, C and D, REAL = v3, NONE = zero weights, exact valid-day coverage, donors must be valid days, EVALUATION refused, no leak across seeds or date ranges |
| `E008BatchCommandTest` | 7 | written once and equal to a direct disk-loaded run, arms A–D, resume, damaged file, FAILED stops, invalid inputs, seed-order independence |
| `E008ConfigTest` | 4 | v22 and its cells derived exactly from v3, the research configs, the directory contents |
| `test_e008_randomization` | 18 | byte format, unbiased integers, Fisher–Yates, uniform derangements, manifest structure, byte determinism across input order and `PYTHONHASHSEED`, verification refusing any change, seeds as documented |
| `test_e008_replay` | 33 | view allowlist, decisions, arms, replay, digest, binding categories, earlier under Arm B, exact C and D reach against brute force, grid, seed categories, unique sequences with full weights, alignment, coverage, integrity stops |
| `test_e008_score` | 25 | exact money, ranks and ties, type 7, every classification condition at its boundary, MIXED triggers, identical seeds, STOP and incomplete runs, metrics, stops and overshoot, path windows with UNKNOWN, cache and seed metadata, P5, replay parity, completeness, decomposition sums, Arm B reading, practical deltas, frequency band |
| `test_e008_driver` | 11 | batch reading, every gate on fabricated records, incomplete runs, seed configs, create-only writes, storage verification, score inputs |
| `test_e008_e2e` | 6 | the real JAR on 24 synthetic days, four cells, arms A–D, 3 + 3 seeds: check PASS, A = v3, B = v22, full-CLI seed = batch, replay digests = engine, scoring, storage tamper detection |

### 16.6 Mutation testing and synthetic performance

- **Mutation testing** (`scripts/e008-mutation.py`):
  - 49 Python and 11 Java mutants, each one defect in a copy of the code, by priority: ADD weight, threshold, gate,
    mapping, seed reproducibility, derangement, cache identity, state isolation, ranking, classification,
    completeness.
  - First pass: four survivors. Each one exposed a test gap, which was closed:
    - manifest seeds not checked against `seed_hex`;
    - a real zero in Arm C reach;
    - a drawdown beyond P5 at a rank between the middle and the tails;
    - a log shared across runs over different dates.
  - Final: **60 of 60 killed.**
- **Performance** (synthetic, 146 days, 4.1 MB, close to the real 3.8 MB):

  | Item | Value |
  |---|---|
  | Data load | 0.5 s |
  | Arm C seed, median | 0.74 s |
  | Arm D seed, median | 0.89 s |
  | First seed (JIT warm-up) | about 2.5 s |
  | Peak heap | about 580 MB |
  | Seed record | about 78 KB gzip |
  | Manifest (1000 + 1000) | 15.4 MB, built in 17–42 s |
  | Coverage at full N | about 3 minutes, 24 MB |

- **Projection for the formal run:**
  - batch: about 27 minutes per cell, about 1.8 hours for four cells in sequence;
  - Python: a few minutes;
  - bulk output: about 8000 × 80 KB ≈ 0.65 GB of seed records, plus the manifest, coverage and score records.
  All of this is well inside the 24-hour budget.

### 16.7 Phase 2 procedure (when authorized; from a clean clone of the implementation commit)

1. **Build and P1:** build the JAR and record its SHA-256. P1: the v3 CLI runs of the four cells against the pinned
   runs.
2. **Manifest:** `manifest --run <pinned base run>` gives the formal manifest (development ≤ 2026-08-31). Record its
   SHA-256 before any engine run.
3. **Coverage:** `coverage` writes the full record to sharedData and the summary to the repository. Then the Coverage
   Review, which includes INSUFFICIENT REACH and the scenario-fill check.
4. **Batch:** `e008-batch`, arms A, B, C, D, per cell, into sharedData. Parity seeds first:
   - P2: Arm A against the pinned runs;
   - P3: Arm B against the v22 CLI runs;
   - P4: `seed-config` CLI runs of C0000–C0004 and D0000–D0004 against the batch records.
5. **Check:** `check` covers P5, P6, P7 and engine = replay. Then `storage` writes the storage manifest.
6. **Scoring:** `score` (Phase 3), once.

### 16.8 Known limitations and open items

- **Scenario-fill STOP risk** (§15.4): whether a reachable identity fails the 0.6 scaled fill on real data is unknown
  until Phase 2 coverage. If one does, the 0.6 cells cannot be run for every seed. The user decides at the Coverage
  Review; nothing is unified or excluded automatically.
- **Python and Java equality:** it rests on the same data and code path, and on exact equality of identities and
  digests. Money in Python is exact from the recorded doubles; the engine's own sums are not reused for
  classification.
- **Arm D synthetic diagnostics** say nothing about the real data. The real frequency, persistence and alignment are
  measured in Phase 2.
- **Throughput:** the batch runs single-threaded per JVM. Parallel cells are possible as separate JVMs; each is
  deterministic.
- **The 0.6 cells** reuse the base trace's identities (P5 checks this). An identity whose raw price passes but whose
  scaled fill fails is the only known way the cells can differ (above).
- **Coverage memory:** the full coverage record is about 24 MB at N = 1000.

## 17. Revision 2: implementation review confirmations (2026-12-06; before any real data was read)

### 17.1 Three distinct notions of an entry

1. **Base trace entry replay:** the Python replay derives every arm's and seed's entries from the base cell's
   (1-1) trace. By construction it gives the same identities for every cell. It is the independent check of the
   engine, not a proof that the cells agree.
2. **Scenario-specific execution validity:** whether a given identity can be filled in a given cell. It is the
   engine's scenario fill test (§17.2), checked per cell in Phase 2A.
3. **Actual engine entry identity:** the identities the engine itself opens in each cell's runs. P5 compares these
   across the four cells for every seed that is run. Equal identities across cells are a mechanism assumption that
   P5 tests on real engine executions; they are never assumed from the shared base trace.

### 17.2 Scenario-fill coverage (Phase 2A, before any engine execution of a seed)

- **Rule** (`BacktestReplay.entryFill`, `PriceScenario.entryCredit`, IEEE double arithmetic, reproduced exactly in
  Python): fill = min(width, a × modelPrice) − slippage, or modelPrice − slippage without a scenario. The fill is
  valid when it is above 0. The entry check (`Evaluator`) tests the raw price, modelPrice − slippage > 0, so at
  a = 0.6 a raw price in (0.05, 0.05 / 0.6] passes the entry check but has no valid scenario fill. The engine then
  fails the run.
- The multiplier, slippage and width are read from the four research configs; slippage and width must equal the
  base run's.
- **Three scopes**, per cell:
  - **A. Theoretical:** the grid, a conservative superset of the entry universe U (labelled so);
  - **B. Reachable:** the exact union of the first entries that arms A to D can open;
  - **C. Selected:** the entries actually selected by the frozen arms A and B and the 1000 + 1000 seeds of the
    formal manifest.
- **Reported:** the count of invalid identities, their days, entry times, sides and strikes, the affected cells,
  and, for scope C, the affected arms, the seed count and seed ids per arm, and whether a fixed parity seed (A, B,
  C0000–C0004, D0000–D0004) is affected. Identities and verdicts only; no price, P&L or economic value.
- **Decision:**
  - No invalid identity in scope C: the potential risk (scopes A and B) is recorded, and Phase 2B goes ahead.
  - Any invalid identity in scope C: **STOP BEFORE REAL ECONOMIC EXECUTION.** A scenario-fill coverage review is
    submitted; no parity seed and no batch is run. Not allowed without separate review and authorization:
    deleting, replacing or regenerating seeds; ignoring the 0.6 cells; recording a FAILED seed as NO_TRADE;
    setting an invalid credit to 0; searching for a later entry; changing the engine. Remedies may be proposed in
    the review, never applied.
- The driver's `coverage` command writes the coverage record first and then exits with code 3 when scope C is not
  empty.

### 17.3 Engine regression isolation

- The two seams in `OdteSpxCreditSpreadStrategy` (`entryPolicy`, `finish`) return exactly what the previous code
  did. They do not change the rule order, data validity handling, scores, side comparison, tie handling, entry
  policy, strike selection, entry price, exits, or the real-time (EVALUATION) path.
- **P1** compares, with the new JAR, the four full CLI v3 runs against the four pinned runs. The whole run record is
  compared: every trade field, every trace row and field (rule results and diagnostics), data dates, data errors,
  metrics, rule statistics and the run manifest. Only these fields are excluded, because they differ between any
  two runs: `runId`, `startedAt`, `finishedAt`, and the manifest's `engineVersion`, `engineCommit` and
  `engineDirty`. No other exclusion exists. v3 outputs gain no field, so any added field is a mismatch.
- **Registered research fields**, which exist only in the research class's outputs and never in P1's:
  `details.addOverride`, and under SEEDED the `<ADD rule>:real` rule results.
- **P2–P4** compare the trade view: status, every field of every trade, data dates, data errors, the data hash and,
  when both carry it, the applied-direction digest. Exact equality is required (`parity` command, format
  `e008-parity/1`).
- Any unexpected difference stops.

### 17.4 Override window and exits

- REAL and SEEDED act only at the 61 window steps whose ADD is valid; every other step is v3's.
- NONE removes the ADD points at every valid step, like v22. Exits never read scores: `BacktestReplay` uses scores
  only in the diagnostic day summary, so NONE cannot change an exit. NONE = v22 is tested through the engine,
  including exits, and is P3 on real data.

### 17.5 `:real` keys

- REAL and NONE write no `:real` key; SEEDED does.
- The P6 cache compares every trade field except the seed-specific decision metadata (`callScore`, `putScore`,
  `ruleResults`), which is kept per seed. No score, gate, cache key or check reads a `:real` key.

### 17.6 Seed records (gzip)

- `GZIPOutputStream` writes a fixed header: no file name, modification time 0. The deflate bytes depend on the
  JDK's zlib, so the **physical file SHA-256** is not portable across platforms.
- The **content SHA-256** is the SHA-256 of the uncompressed JSON. The batch session records both per seed, and the
  storage manifest records both per gzip file.
- Two runs of the same inputs are not byte-identical in any case, because `runId` and timestamps differ. Equality
  between runs is established by the parity comparisons (§17.3), not by file hashes.
- A truncated or partial file fails the gzip CRC-32 and length check, or the whole-file JSON parse.

### 17.7 Failed runs and resume

- Any FAILED run stops the batch; it is written with its error and is never rerun silently.
- An existing seed record is skipped only when all of these hold:
  - it reads whole;
  - its format, seed id, arm, manifest SHA-256, config SHA-256 and date range match;
  - its status is COMPLETED;
  - its content is complete (trades, override log, data dates, run manifest).
- Any other existing record stops the session and is never replaced.
- A temp file of an unfinished write stops the session and is left in place for review. Revision 1 removed it.
- `check` then verifies the bound data hash across all records of a cell, and P1–P7 verify the content.

### 17.8 Exit codes and CLI registration

- **Python driver:** 0 done; 2 invalid input or an existing output file; 3 STOP, with the reason on stderr and,
  for `check`, a STOP record; 4 an unexpected error, printed with its traceback and never reported as a verdict.
- **Java `e008-batch`:** 0 done; 2 invalid input or a damaged output; 3 a run failed.
- `TradeEvoApplication` starts the CLI mode for `e008-batch` exactly as for `backtest`. Every other start is
  unchanged, which the full app suite covers.

### 17.9 Binding categories (§6.1)

At v3's entry step, recompute both scores without the real ADD points and apply v3's unchanged `choose` (gates,
threshold 5, tie, candidate price). Call the result w. The categories partition by w, in this priority:
1. **NOT_BINDING:** w is v3's entry (same side, same strikes).
2. **SELF_BELOW:** w is none and v3's own side scores below 5 without ADD.
3. **TIE:** w is none and the own side still reaches 5; the two sides tie.
4. **FLIP:** w is the other side (impossible with weight 1, counted).

**Entry-step binding** (this count) and the **full-day decision change** (Arm B's day categories: unchanged,
removed, added, earlier, later, side change) are reported separately.

### 17.10 Filter / reselection decomposition (§7.4)

- A = v3, F = filter-only (v3 without its decision-binding trades), B = Arm B.
- Filter effect = F − A; reselection effect = B − F. The identity B − A = (F − A) + (B − F) is checked per day and
  in total.
- Every v3 trade is counted, separately for binding and non-binding trades, as: unchanged; identity disappeared,
  split into the whole day becoming NO_TRADE, replacement by an earlier OPEN, by a later OPEN, or at the same time.
- A non-binding OPEN is unaffected at its own step, so only an earlier OPEN (reselection) can displace it. That
  case is legal and goes to reselection.
- **Mechanism errors** that stop the analysis:
  - a non-binding day becoming NO_TRADE;
  - a non-binding trade replaced by a later or same-time entry;
  - a binding trade unchanged under Arm B.

### 17.11 Lag-one agreement

- Lag-one agreement is intraday: pairs of adjacent five-minute window steps of the same day, both with valid ADD
  (C, P or 0).
- It never spans an invalid step and never joins two days.
- The implementation review's phrase "consecutive valid pairs" meant these step pairs, not pairs of days. No
  cross-day measure exists.

### 17.12 Frequency bands

- Combined: [ceil(0.95 × 111), floor(1.05 × 111)] = 106–116.
- Development and reference use their own v3 trade counts.
- All are descriptive, in the coverage (seed trade counts) and in the score.

### 17.13 Required metric availability

- Every amount that a classification needs (each trade's netPnl and the totals, drawdowns and ranks built from
  them) must be a finite number.
- A missing, non-numeric or non-finite required value gives **STOP** with its reason. It never gives NO
  DEMONSTRATED INFORMATION VALUE.
- A descriptive measure that cannot be computed is reported as not available.

### 17.14 Storage and auditability

- **Storage manifest** (`e008-storage/1`): per file, the relative path, bytes and physical SHA-256. Gzip files add
  the content SHA-256. JSON records add their schema version and, where present, the seed id, arm, manifest and
  config SHA-256, status and date range. `storage --verify` rechecks every field and lists any missing, changed or
  unlisted file.
- **Coverage:** the randomization manifest, the full coverage record and the parity records (Phase 2); later the
  formal seed records and score records (Phase 3).
- Every seed's identities, daily P&L and measures, the ranks and the cache can be recomputed from the persisted seed
  records.
- **Backup:** sharedData is outside git. A second copy of `E008/` on another disk is recommended to the user. The
  storage manifest verifies any copy.
- A fresh clone verifies repository files only; the files outside the repository are verified with
  `storage --verify`.

### 17.15 Phase 2 description

- **Phase 2 = outcome-free coverage followed by equality-only economic parity verification.**
- **2A** reads the real trace through the outcome-free view only. It produces the manifest, the coverage and the
  scenario-fill coverage.
- **2B** necessarily produces economic fields (engine runs). They are compared for equality only; no sum, average,
  rank or classification is computed. A parity record holds comparison counts, mismatch counts, PASS / FAIL, the
  provenance and, on a mismatch only, the first differing fields.
- In Phase 2, P5–P7 cover only the parity seeds that were run. The `check` status is then INCOMPLETE by design,
  and it never permits scoring. P5–P7 on all 2000 seeds belong to Phase 3.

### 17.16 Runtime measured in Phase 2

- data load time, per-seed time, JVM start, peak heap, gzip size per seed;
- Python coverage and replay time;
- the projected Phase 3 total, inside the unchanged 24-hour budget.

The seed count is never raised because the runtime is short.

### 17.17 Verification at the freeze (synthetic data only)

| Suite | Result |
|---|---|
| Java core / app (full Maven suites) | 63 / 500 passed |
| E008 Java: `AddOverridePolicyTest`, `AddOverrideStrategyTest`, `E008BatchCommandTest`, `E008ConfigTest` | 21, 13, 10, 4 passed |
| E008 Python: randomization, replay, score, driver | 18, 37, 29, 13 passed |
| Synthetic end-to-end (real JAR, 24 days, four cells, arms A–D, P1 / P2 in miniature with the `parity` command) | 7 passed |
| All `scripts/` tests | 1358 passed |
| Mutation testing | 59 / 59 Python and 14 / 14 Java mutants killed |

- **Mutation records:** `E008-implementation/mutation-python-r2.json` and `mutation-java-r2.json`.
- **New revision 2 mutants:**
  - V1–V10: the scenario fill boundary, scope C and parity seeds; the decomposition stops and F; required metrics;
    parity exclusions; content digests; period bands;
  - J12–J14: the temp-file stop, the date-range binding and the content digest.
- **First pass:** V1 and V9 survived.
  - V1 showed that no test pinned a fill of exactly 0.
  - V9 showed that the content digest could never fire on its own. It now tells a recompressed copy with the
    same content from a changed record.
  - Both were closed with tests.
- **Synthetic full-N illustration** (146 days, 1000 + 1000 seeds): in each 0.6 cell, 4 invalid identities in scope A,
  4 in scope B and 0 in scope C, which is situation one of §17.2.
