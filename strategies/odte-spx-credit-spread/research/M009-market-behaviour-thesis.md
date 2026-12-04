# M009 — Market behaviour and trading thesis (candidate E019)

- **Status: CLOSED** (user, 2026-12-03, D4).
  - E019 is REJECTED (NO-GO) and not frozen. v3 stays the official baseline ([A024](../analyses/A024-e019-expansion-gate.md)
    APPROVED).
  - Option 1: no new candidates on the opened 146 days. Forward data collection continues, and the seal
    arrangement continues.
  - No candidate is approved for freezing, so the 250 valid paired days of A021/A022 have not started.
  - The off-grid real-time refusal (I2) closes with E019 and is not implemented.
  - The implementation review record is in section 13.
- **Earlier status: D3 screen FAIL; D4 pending** (2026-12-03).
  - [A024](../analyses/A024-e019-expansion-gate.md): every check passed and the 16 runs were scored once.
    - The removed v3 trades netted −134.05 in development and +156.58 in the reference, so the screen fails.
    - The recommendation is not to freeze E019 and to record it REJECTED (NO-GO). The user decides D4.
- **Earlier status: D2 count APPROVED; D3 authorized; D4 pending** (user, 2026-12-03).
  - **D2:** the outcome-free count passed every stop and the user approved it.
    - E019 removes 7 of D015's 111 v3 entries: 4 in development, 3 in reference.
    - 0 entries have either fact missing.
    - Report: [`experiments/E019/count-430d5bb-worktree.md`](../experiments/E019/count-430d5bb-worktree.md).
    - Approved count JSON SHA-256: `ef910cbc9d86b3f141e4a8ed3148dd5dd917ce7779bb2a1e0d38710dc6c1d23f`.
  - **D3 authorized:** Task 6 of the plan.
    - Verify the committed count blob from a clean clone.
    - Run the 16 runs once, score once, and write A024.
  - **D4 (freeze) pending:** decided separately after D3.
  - **Real-time limit (I2):** `rangeEm` exists only on the 5-minute grid.
    - D3 keeps the current implementation and the approved count, because every backtest entry step is on the grid.
    - If D3 passes and D4 is reviewed, the freeze candidate first adopts the entry-limited refusal. At an off-grid
      real-time `asOf` where the decision would be `OPEN`, it returns an explicit `NO_TRADE` that names the next
      evaluable grid step. `HOLD` and `CLOSE` for a held position are unchanged.
    - The count is then bound again to that implementation, and freezing is decided separately.
- **Earlier status: APPROVED for an implementation plan, revision 1** (user, 2026-12-03). The decisions are in
  section 12.
  - **What is approved:** one round of exploration with fixed rules.
    - E019 tests one risk hypothesis. When v3 has already decided to enter, does a large intraday range together
      with VIX above its opening value identify trades worth skipping?
    - The freeze decision waits for the results.
  - **What is authorized now:** drafting the implementation plan and sending it for review. Code, the count and
    the runs each wait for the next approval.
  - **Revision 1, after the user's review:**
    - the economic argument is written as a hypothesis under test, and the gate's facts as a volatility-expansion
      proxy signal;
    - the feasibility arithmetic keeps its numbers and its assumption, and drops the claim of an upper bound on the
      adoption probability;
    - "remove only" is stated as an implementation invariant: the gate acts only on v3's real `OPEN`.
  - At revision 1, nothing was implemented, counted or run.
  - No backtest, no parameter search, and no new reading of P&L or price paths on the opened data was done to
    write this design. Every number below is quoted from an approved analysis.
- **From: the user, 2026-12-03, after A023.**
  - Consolidate the findings of A001–A023 and the limits of the earlier strategies.
  - Develop one economically motivated trading thesis from market structure and practical trading logic. Its
    priorities:
    - adverse price movement risk;
    - volatility expansion and contraction;
    - dynamic market behaviour;
    - risk-driven, not direction-driven, trading.
  - Prepare, but do not yet freeze, one simple, explainable forward-validation candidate.
    - Do not freeze a candidate merely to start the 250-day validation clock.
    - Reuse the modular architecture where appropriate.
    - Keep the A021/A022 validation protocol unchanged.
  - Do not search for new entry rules or optimize parameters on the opened 146 days.
  - Keep v3 as the official baseline and continue forward data collection. Preserve all sealed data.
  - Defer option pricing calibration and the minor implementation issues. Use the existing simulated pricing model
    and the four pricing scenarios.
- Category: THESIS (market behaviour) with one candidate design.
- **Proposed candidate:** E019 / config version 19 under `odte-spx-credit-spread`, against v3, named by version in
  every comparison.
- **Data:**
  - Opened: 2026-04-01..11-24 (146 valid days). Exploration only.
  - Sealed: everything after 2026-11-24. 2026-11-25..12-02 is never read.
  - Forward: the validation window of A021/A022 starts at the first open after a candidate is frozen.

## 1. What the record shows (A001–A023)

The findings are grouped by theme. "Supported" means it held under the checks of its analysis; "hypothesis" means
it was found but not confirmed.

| Theme | Finding | Status | Source |
|---|---|---|---|
| **Direction** | v3's side choice shows no edge over a random side (p 0.69). | supported, development | M001, A015 |
| | No indicator predicts the next 60 minutes or the move to 15:45; the VWAP deviation v3 follows is NONE (ρ̄ 0.036). | supported, development | M002, A016 |
| | Direction rules flip sign between periods: E018's move-away lost in both periods, and its swap (A3) was ahead of v3 in development and behind in the reference. | supported for this comparison | A023 |
| **Adverse move (size, not side)** | Six features predict the size of the coming two-sided excursion beyond recent realized volatility, in both the EM and the percent scale: opening range (ρ̄ 0.347), VIX level (0.224), the absolute 30-minute move (0.200), the absolute 30-minute VIX change (0.200), the absolute VWAP deviation (0.121) and the absolute ADD (0.121). | hypotheses (CANDIDATE), development only; confirmation deferred | M002, A016 |
| | Median excursion is lower on positive-gamma days in all 8 cells. | descriptive | A016 |
| | Higher realized volatility related to how far SPX travelled within the session, not to where it ended. | inconclusive | D010, A012 |
| **Timing** | A fixed later start (10:30) made the same days worse; entries later than v3's first eligible step were worse in E005, E009 and E003. | supported | E005, A007, A009 |
| | Earlier entries start farther from the delta-0.10 strike in EM terms, so timing and strike distance are confounded. | supported | M001, A015, A019 |
| **Replacements** | When an entry is blocked and the strategy enters later or on the other side, the replacement is more often worse than the trade it replaced. This held in four experiments. | supported, observational | D012, A011 |
| | E015–E018 lost mostly through what they added or replaced, not through what they removed. | supported | A017–A020, A023 |
| **Exits and pricing** | 23 of 34 stop-losses never touched the short strike. | supported | D002, A005 |
| | Model prices are about 1.7× real fills. | suspected | D003 |
| | With identical entries, net P&L ranges from −5,066 to +3,270 across the pricing grid; simulated P&L is not identifiable without real marks. | confirmed | D011, A006 |
| **Period** | v3 made −475.14 in development and +761.32 in the reference; candidate changes were about ±300 or less. | supported | A020, A023 |
| | Rule effects reversed between periods (walls, score ≥ 6, gamma). | supported | D004, A001 |
| **Method** | One ~50-day period cannot detect gains of the studied size. The protocol needs 250 valid days, a one-sided 5-day block bootstrap with p ≤ 0.05, a mean of at least +8 USD per valid day, and all eight criteria. | approved protocol | A021, A022 |
| | Under mechanism C (loss avoidance), joint adoption at a true +8 is about 0.48; under D (added trades) it is 0. | approved method result | A021, A022 |

## 2. Limits of the earlier strategies

1. **They were built on direction.**
   - v3 scores sides from VWAP, exhaustion, VIX change, ADD and walls.
   - E015–E018 changed how a side is chosen or confirmed.
   - The evidence (M001, M002, A023) does not support any direction forecast at these horizons.
2. **They did not condition on volatility state.**
   - v3 trades the same way on days when the market is repricing risk upward as on quiet days.
   - Its VIX rules give points to a side. They do not ask whether premium should be sold at all.
3. **Static levels, not state.** Fixed thresholds on levels (exhaustion distance, walls, a score of 5) reversed
   between periods (D004).
4. **Changes moved entries.**
   - Every candidate shifted entries in time or side.
   - That mixed several effects at once: replacement cost (D012), strike distance (M001) and the period's own
     features (A020).
   - So a candidate's result could not be attributed to its mechanism.
5. **Modules that rarely acted.** E018's state and risk modules changed 4 and 2 days of 146, so the test was really
   of direction at 10:00 (A023).
6. **The same opened data was reused.** The 146 days have served v3's design, M001–M002 and E015–E018. Their
   results are exploratory.
7. **P&L rests on a pricing model.** Exits are judged on simulated marks (D011). An idea whose benefit runs only
   through exit prices cannot be identified with this data.

## 3. The thesis (a hypothesis under test)

**The motivating idea:**
- A short 0DTE credit spread is paid for carrying the risk that the day moves more than implied volatility priced.
- It may earn that premium on days of volatility contraction or stability, and give it back on days of
  volatility expansion.
- If so, the decision that matters is whether to take the risk today, not which way the market will go.

**The hypothesis E019 tests is narrower:**
- When v3 has already decided to enter, does a large intraday range together with VIX above its opening value
  identify v3 trades worth skipping?
- The variance risk premium explains why a gate of this kind is worth studying. E019 does not test the premium
  itself.

The motivation, in four steps:

1. **The premium.** Index options usually price more movement than then happens: the variance risk premium. A
   short, defined-risk spread far from the money collects it through time decay.
   - v3 wins most trades: win rate about 0.69 in the base cell (A023).
   - It loses through a minority of trades whose average loss is about twice the average win (section 6).
   - How much of that loss is the market reaching the strike, and how much is the stop on simulated marks, is not
     separable with this data: 23 of 34 stopped trades never touched the strike (D002, D011).
2. **When the premium turns negative.** On some days the market reprices risk upward during the session:
   - realized movement already exceeds what the opening implied volatility priced;
   - and implied volatility itself rises (VIX up from the open).

   On such a day, selling premium is selling insurance while the market is buying it at a rising price.
3. **Persistence.** Volatility clusters: a session that has opened with expansion is more likely to keep moving
   than a quiet one. M002 found the same shape in this data: the opening range, the absolute 30-minute move and the
   absolute 30-minute VIX change predict the size of the coming excursion beyond recent realized volatility
   (hypotheses, development only).
4. **Side does not rescue it.** In an expansion the excursion can go either way, and the record shows no reliable
   direction forecast. The risk is two-sided, so the response is to stand aside, not to switch sides.

**What the gate's facts are, and are not.** The two facts together are called the **volatility-expansion proxy
signal**. They stand in for "the day is expanding beyond what was priced", and they are imperfect:
- **VIX is a 30-day implied volatility.** `emDay` converts the opening VIX into a one-day move by √(1/252). It is
  not the 0DTE option's own implied volatility.
- **`vixChange > 0` only says that VIX now is above its opening value.** It does not measure the size of the
  repricing, and it says nothing about the 0DTE options themselves.
- **1.6 is the expected high-low range multiple of an idealized random walk.** Intraday SPX is not one: its
  volatility is U-shaped through the day, and it can jump.

The thresholds stay fixed as approved. The test is of this proxy, not of the underlying idea.

**What decides E019's simulated result besides the proxy:**
- the trades' direction, strikes and exit marks;
- with simulated pricing, the stop can fire without the market reaching the short strike. In the record, 23 of 34
  stop-losses never touched the short strike (D002).

A gate that picks genuinely dangerous days could still fail on model P&L, and the reverse is also possible.

**What the thesis does not claim:**
- it does not claim that quiet days are profitable;
- it does not claim an edge in v3's side choice or timing;
- it does not claim a gain in P&L. It claims a lower exposure to adverse excursions. Whether that is worth +8 USD
  per valid day is the open question that forward validation answers (section 6).

## 4. Candidate E019: v3 with a volatility-expansion gate

**E019 is v3 with one gate applied after v3's own entry decision: the volatility-expansion proxy.** Everything
else is v3's:
- the scoring and its threshold of 5;
- the entry window (10:00–15:00) and the one-entry-per-day limit;
- the side, strike (delta 0.10, width 10) and exits (take-profit 0.25, stop 2.0, exitBy 15:45);
- the pricing model and the four cells.

**The signal.** At the step where v3 returns `OPEN`, the proxy signals **EXPANDING** when both of these hold:

| Fact | Meaning | Condition | Anchor |
|---|---|---|---|
| `rangeEm` (M008 fact, reused unchanged) | SPX high minus low from the first valid bar to T − 5, over EM(elapsed) = emDay × √(elapsed / 390) | ≥ 1.6 | the expected high-low range multiple of an idealized random walk (√(8/π) ≈ 1.596), on the scale of the opening VIX |
| `vixChange` (v3 fact, reused unchanged) | VIX now minus the validated opening VIX | > 0 | VIX is above its opening value |

- Both anchors come from a definition or the sign of a change. Neither is fitted to the opened data. They stay
  fixed (section 3 lists what they do not measure).
- **Why both conditions:** the conjunction is the proxy. Either condition alone is a weaker stand-in:
  - a large range with VIX at or below its opening value is movement the index option market is not marking up;
  - VIX above its opening value in a quiet session is repricing without realized movement.

**The action (implementation invariant: remove only).**
- **Where the gate acts:** only at a step where v3, after all its own checks, returns `OPEN` with a side. That is
  v3's own score, threshold, tie logic, data checks and strike or credit checks.
  - At any other step the gate is not consulted.
  - A step where the proxy reads EXPANDING but v3 would not open does not close the day.
- **What it does:** if the proxy is EXPANDING at that step, the `OPEN` is cancelled, **and no entry is taken later
  that day.**
- **What it never does:** E019 never opens a trade v3 would not open at the same step, on the same side, at the
  same strikes.
- **Why the day closes:** volatility clusters within the session, so a later calm is not a reliable all-clear.
  Waiting for one would also create replacement entries, which the record shows are costly (D012).
- **The consequence:** on every day E019 trades, it takes exactly v3's trade. The candidate can only remove v3's
  trades. It never adds, delays or switches one. The difference against v3 is then purely the removed trades, and
  the result can be attributed to the mechanism.

**When a fact is missing (UNKNOWN):**
- if either fact is missing at v3's `OPEN` step, the gate does not act, and E019 keeps v3's decision;
- a data gap must not change trade frequency;
- E018 had 4 valid days with an invalid emDay.

**Parameters.** Two, both anchored as above: κ = 1.6 and a VIX change above 0. There is no score point, weight or
time parameter.

**Architecture.**
- **What it reuses:** the M008 `EntryPolicy` split, `ModularFacts.rangeEm` and v3's `ScoreEntryPolicy`.
- **What is new:** one gate applied to v3's `OPEN` choice, plus a small strategy class. Core is not changed.
- The plan fixes the class names and the rule expression.
- **v3 parity must hold step for step on every day the gate does not act.** On a gated day, parity holds up to the
  cancelled step, and E019 has no trade after it.
- **Checks of the invariant, in the plan:**
  - tests: an earlier EXPANDING step where v3 would not open does not block the day, and no later step opens
    after a real v3 `OPEN` is cancelled;
  - before scoring: every kept trade's entry identity equals v3's;
  - at scoring, in all four cells: every kept trade's result equals v3's, and each day's difference E019 − v3 is
    exactly minus the removed trade's net P&L.

## 5. Alternatives considered (not proposed)

| Alternative | Why not |
|---|---|
| **A direction module of any kind** (move-away, VWAP, momentum) | No evidence of a direction forecast; closed by the user on this data (A023). |
| **Risk-based side switching** (sell the side away from the risk) | It is a direction decision under another name, and it creates replacements (D012). |
| **Moving the strike farther in expansion** | It changes every trade's credit, so its effect runs through the pricing model (D011). D014's strike shift was not supported. |
| **Exit changes** (stop multiple, time stop) | They are judged on simulated marks, which are not identifiable (D011). Pricing calibration is deferred. |
| **A gate on one fact** (opening range only, or VIX only) | Either alone is not the thesis. VIX rising from the open alone is a common condition, so it would risk removing far more than C6's 20 % (not counted here). |
| **Re-entry after the state calms** | It reintroduces replacement entries (D012) and a timing confound (M001). |

## 6. Feasibility under the unchanged protocol (arithmetic, no new data read)

The protocol is unchanged: 250 valid days, the bootstrap with p ≤ 0.05, an observed mean of at least +8 USD per
valid day, and all eight criteria. A gate that only removes trades faces a narrow path, and this should be known
before anything is frozen.

**C6 caps the removal.** E019's trade count must stay within 80–120 % of v3's, so it can remove at most 20 % of
v3's trades.
- v3's rate in the opened data is 111 trades on 146 days (0.76 per day). Over 250 days that is about 190 trades.
- At most about 38 of them can be removed.

**The +8 bar sets the size.** 250 × 8 = 2,000 USD has to come from the removed trades alone. At 38 removed trades
that is an average of about −52.63 USD per removed trade.

**An illustration of what that means, under one assumption:**
- From A023's published base-cell aggregates for v3 (combined: net 286.18, profit factor 1.096, win rate 0.694),
  the average win is about +42 and the average loss about −88. These are approximate because the inputs are rounded.
- **Assume** the removed winners and losers are each close to v3's average win and loss. Then at a 20 % removal
  about 73 % of the removed trades would have to be losers, against v3's base rate of about 31 %.
- At a 10 % removal (about 19 trades) the removed trades would have to average about −105 each, more than the
  average loss.
- **The actual share needed depends on the sizes of the trades removed, not only on their count.** Removing a few
  large losses can need fewer losers; removing small losses needs more.

**What this means:**
- E019 can reach +8 only if the proxy picks v3 trades whose losses are well above what chance selection would give.
- M002's strongest relation is with excursion size (ρ̄ 0.35), not with losses. A strong loss selection is not
  established.
- **A022's joint adoption rate of 48.3 % is not a bound for E019.** It was measured under specific simulation
  conditions. Mechanism C starts from mechanism B's difference pairs and then drops realized losses at random, so
  it does not set an upper or lower limit on E019's adoption rate.

**In plain terms:** E019 is a clean test of one risk hypothesis, but clearing +8 needs strong loss selection. That
is a reason to decide consciously whether to freeze it (decision D4). It is not a reason to change the gate or the
protocol.

## 7. Outcome-free count (D2, approved once; runs after the plan is approved)

**One count on the opened data, entry identities only.** The denominator is D015's 111 v3 entries. The count reads
the two facts at those entry steps. It reads no P&L, no price path after entry and no exit. It reports, for
development, reference and combined:
- the number of v3 entries the gate would remove;
- the days removed, and the fact values at those steps;
- the entries where either fact is missing ("either fact missing").

This is a data-coverage flag, separate from the gate rule's truth value:
- `All(FALSE, UNKNOWN)` is FALSE, so an entry with `rangeEm` < 1.6 and `vixChange` missing keeps v3's `OPEN`, and its
  rule result is FALSE;
- it still counts as an "either fact missing" entry.

**Stop conditions (fixed):**
- **Removed, combined:** must be **6–22** of the 111 entries.
  - Fewer than 6 means the gate barely acts, and the test would be uninformative (the A023 lesson).
  - More than 22 means C6 would fail by construction.
- **Either fact missing, combined:** at most **11** entries.
- The periods are reported separately but have no band of their own.

**On a stop:** stop and report. E019 is not frozen. The thresholds are not adjusted to fit the band; doing so would
be a parameter search on the opened data.

**On a pass:** the count goes to the user **uncommitted**, with:
- its SHA-256;
- the independent review record.

The runs (D3) wait until the user confirms the count and asks for the commit. Task 6 then checks the approved bytes
against the committed blob (`git show <commit>:<count>`), not a checkout.

**Engineering checks** (as in M008):
- v3 parity step for step on days the gate does not act;
- the gate's facts against an independent Python computation;
- entry identities equal to the count above.

## 8. Exploration run on the opened data (D3: Option B approved)

**Approved form:**
- **When:** after D2 passes and the user confirms the count.
- **Runs:** 4 labels (v3, E019, A1, A2) × 4 pricing cells = 16 runs. Each is made exactly once, from a clean
  commit, and scored once.
- **The screen, in the base cell:**
  - the v3 trades E019 removes must net ≤ 0 in each period separately;
  - C6 and C8 must pass in the combined period.
- **Zero removals in a period:** if E019 removes no trade in a period, the result says explicitly that this period
  gives no screen evidence.
- **A1 (the `rangeEm` condition only) and A2 (the `vixChange` condition only)** are diagnostics. They use the same
  remove-only, close-the-day action.

The options as first drafted are kept below.

**Option A: no run on the opened data.** Freeze after the outcome-free checks and let forward data be the only P&L
evidence.
- **Cleanest:** the opened data cannot flatter or condemn the candidate.
- **Weakness:** a broken or plainly harmful gate would be found only after months.

**Option B: one screen run on the opened data, already decided before it runs.**
- **The runs:** 2 labels (v3, E019) × 4 cells = 8 runs, plus two diagnostic arms × 4 cells (A1: the `rangeEm`
  condition only; A2: the VIX condition only). 16 runs in all, from a clean commit, each run exactly once.
- **Screen, base cell, in each period:** the v3 trades E019 removes must net ≤ 0 (the removal does not cost
  money), and C6 and C8 must hold combined.
- **If the screen fails,** E019 is not frozen and is not modified.
- **If it passes,** that is exploratory support only. The data is not independent: M002's features came from
  development, and v3's reference trades have been seen.
- The arms are descriptive. A1 and A2 are not candidates, and neither replaces E019 whatever their numbers.

**Recommendation: Option B.** One pre-decided look guards against freezing a gate that plainly removes winners,
at the cost of no tuning freedom. The cost is that a pass carries little evidential weight, and that is already
stated.

## 9. Forward validation (A021/A022, unchanged)

- **Frozen together, at one commit:** E019's config and code, this design's decisions, and the scoring script.
  This happens only after the user approves the freeze.
- **Window:** 250 consecutive valid paired days, from the first open after the freeze, with one decision at the end.
- **Test:** the one-sided paired 5-day circular block bootstrap on the base-cell daily difference E019 − v3.
  Adoption needs:
  - p ≤ 0.05;
  - an observed mean of at least +8 USD per valid day;
  - all eight criteria.
  - Lag-1 autocorrelation and the five-day variance ratio are reported as descriptive diagnostics.
- **All four pricing cells** are reported. The base cell decides.
- **v3 runs alongside as the official baseline** over the same days.

## 10. Forward data collection and records

- **v3 stays the official baseline.** Forward data collection continues with the existing raw-data format.
- **Sealed data stays sealed:** everything after 2026-11-24, and 2026-11-25..12-02 is never read.
- **v3-only collection does not count toward a validation window.** The window counts from the first open after a
  freeze.
- **Deferred:**
  - option pricing calibration: D016 on hold, D003 and D011 open;
  - the minor implementation issues M1–M5 of the M008 review;
  - confirmation of M002's six CANDIDATE features.
- **M008 is closed** (A023 APPROVED). Its classes remain as research infrastructure.

## 11. Limitations and risks

- **The thesis's evidence is partly from data already seen.** M002's features come from the development period.
  The anchors avoid fitting, but the choice of facts was informed by that data.
- **U-shaped intraday volatility.** The first half hour is usually the most active, so `rangeEm` ≥ 1.6 at 10:00 is
  not rare on its own. The VIX condition and the count band in section 7 handle this; the anchor is not changed.
- **`vixChange` depends on the validated opening VIX** (D007) and on VIX data quality (D001, D008).
- **Simulated pricing.** The removed trades' value is measured in model P&L in four cells, so the effect size
  carries D003 and D011.
- **Reaching +8 needs strong loss selection** (section 6).
- **The proxy is not the 0DTE implied volatility.** VIX is a 30-day measure, and 1.6 is a random-walk multiple
  (section 3).
- **77 of 148 files start at 09:35** (D013). `rangeEm` then starts from the first valid bar, as in M008.

## 12. Decisions (user, 2026-12-03)

| # | Decision | Approval |
|---|---|---|
| D1 | **Candidate form** | **Approved.** `rangeEm` ≥ 1.6 and `vixChange` > 0, applied only when v3 has completed its own checks and returns `OPEN`. When it triggers, that entry is cancelled and no entry is taken later that day. If either fact is missing, v3's decision stands. |
| D2 | **Outcome-free count** | **Approved once, to run after the implementation plan is approved.** The denominator is D015's 111 v3 entries. Combined, **6–22** must be removed, and at most **11** entries may have a missing fact. Both periods are reported. Past a line: stop and report; the thresholds are not adjusted. **Count approved (user, 2026-12-03):** 7 removed (4 development, 3 reference), 0 with a fact missing; count JSON SHA-256 `ef910cbc9d86b3f141e4a8ed3148dd5dd917ce7779bb2a1e0d38710dc6c1d23f`. |
| D3 | **Screen on the opened data** | **Option B.** After D2 passes and the count is confirmed: 4 labels × 4 pricing cells = **16 runs**, scored once. In the base cell, the removed v3 trades must net **≤ 0** in each period separately, and **C6 and C8** must pass in the combined period. A period with zero removals is reported as giving no screen evidence. A1 and A2 are diagnostics only. **Authorized (user, 2026-12-03):** after the commit, verify the committed count blob, run the 16 runs once, score once, write A024. |
| D4 | **Freezing E019** | **Decided separately after D2 and D3.** A passed screen is exploratory evidence only. If a freeze is approved, the 250 valid paired days of A021/A022 count from the first open after the freeze. **Decided (user, 2026-12-03): not frozen; E019 REJECTED (NO-GO), v3 retained (A024).** The entry-limited off-grid refusal (I2) closes with E019. |
| D5 | **Next step** | **Approved: draft the implementation plan and send it for review.** The current authorization ends at the plan's review. Code, the count and the runs wait for the next approval. |

## 13. Closure and implementation review record (2026-12-03)

This section keeps what the temporary execution ledger held. The E019 code stays in the repository as research
infrastructure: `OpenFilter`, `ExpansionGate`, `ExpansionGatePolicy` and `ExpansionGateOdteStrategy`. Without a
filter, v3 is unchanged; stage 2 parity passed on all 10,220 steps.

**Execution.**
- Tasks 1–5 were run inline. The count was run once and approved (commit `6974ee9`).
- Task 6 ran from a clean clone of `6974ee9`. One launch failed before any run because Java 17 was on PATH; it wrote
  no result (A024 §1).

**Final review.** One independent reviewer (Opus) read the whole implementation before the count.
- It found 0 Critical and 3 Important issues, and agreed with all nine rulings.
- Each fix had a test that failed first:
  - **I1:** the real-time replay looped forever for `asOf` 23:56–23:59, because `LocalTime` wraps at midnight. It
    now steps in minutes of the day and stops at `entryEnd`.
  - **I3:** a test now runs the engine BACKTEST path through the gate and the trace. Two mutants check it: no
    filter, and one gate shared across days.
  - **Minor 1, re-graded Important:** the count report rounded `rangeEm` 1.59996 to "1.6000" next to FALSE. It now
    prints exact values.
- **I2,** the off-grid real-time limit, was recorded as a known limit. It closes with E019.

**Rulings during execution.** Each stood, and none changed a result.
- The real-time regression test was written in Task 2, because its class did not exist in Task 1.
- The two missing-fact cases were tested at the policy and gate level. In the engine, the combination cannot be
  built from a market view.
- The fixture days used small test rule sets with the real gate rule and a stub pricer.
- The count had two extra stops (more than one OPEN on a date, a read outside the span) and a seal guard before
  any file read.
- Stage 3 judged the gate from each step's own facts, with `rangeEm` checked against Python at 1e-9.
- Stage 5 compared whole kept trades, and any unresolved trade stopped the scoring. None occurred.
- C1–C8 reused m008's criteria, relabelled for E019.

**Deferred minors.** These matter only if the gate code is reused.
1. The replay invariant has no case where the gate is TRUE at a step without a v3 OPEN, followed by an ungated
   OPEN. One test comment mislabels FALSE-gate steps.
2. The gate rule's `onUnknown` setting is ignored; `validate` could reject non-default values.
3. `--commit` must be the 7-character id that the manifests carry. The script compares the strings exactly.
4. A real-time `EXPANSION_DAY_CLOSED` does not name the step that closed the day.
5. The day-closed state does not survive a real position taken at the gated step. This is consistent with v3's
   real-time behaviour.
6. A period with zero removals makes the screen an overall FAIL, not a separate NO EVIDENCE verdict.
7. A `ReadGuardError` in full mode is not caught. It exits 1 with a traceback instead of 3, and is practically
   unreachable after stage 1.
8. The `OpenFilter` remove-only contract is not checked at runtime.

