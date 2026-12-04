# M008 — Strategy architecture redesign (E018)

- Status: **CLOSED** (user, 2026-12-03, A023 APPROVED): E018 REJECTED (NO-GO), v3 retained; the modular classes
  stay as research infrastructure; E018's direction rule and its swap are closed on the opened data. Result:
  [experiments/E018/result-f162822.md](../experiments/E018/result-f162822.md). Follow-up: M009.
- Earlier status: **APPROVED for an implementation plan, revision 1** (user, 2026-12-03).
  - The section 8 decisions are recorded there.
  - Revision 1 adds:
    - the frozen candle-sampling rules (section 2);
    - H4 aligned with arm A5 (sections 2 and 4);
    - the stop conditions of the outcome-free checks (section 3);
    - the combined-period verdict rules (section 5).
  - Nothing is implemented, counted or run. Implementation, trigger counts and backtests start only after the
    plan is approved.
- From: the user's decision on A022 (2026-12-03).
  - Separate Market State, Direction Selection, Risk Assessment and Entry Timing.
  - Focus on dynamic market behaviour, not on absolute indicator levels or distances.
  - Start simple and limit adjustable parameters. For each module, state the evidence, the hypothesis and the
    module's responsibility.
  - Pre-specify the ablation study.
  - Respect previous negative findings, and do not treat unvalidated hypotheses as facts.
  - Develop one primary candidate for eventual forward validation.
  - Reuse the raw data, strike selection, exits and simulated pricing, and report all four pricing cells.
  - Use a new strategy class in `tradeevo-app`. Do not modify core.
  - Use the opened data for exploration only, and keep the sealed data untouched.
  - +12 USD per valid day or more is an exploratory economic target. It is not an acceptance criterion and not a
    parameter-optimization target.
- Category: ARCHITECTURE.
- **Candidate: E018 / config version 18** under the strategy ID `odte-spx-credit-spread`.
  - It uses its own class, `ModularOdteStrategy`.
  - v3 stays the official baseline and is named explicitly by version in every comparison.
- Data:
  - The opened period 2026-04-01..11-24 is used for exploration only: development 04-01..08-31 and reference
    09-01..11-24.
  - The data after 2026-11-24 stays sealed. The five sealed days 2026-11-25..12-02 are never used.
- Forward validation, if the user approves it later: the frozen A021 protocol unchanged, with the two A022
  diagnostics reported alongside the decision.

## 1. Why a new architecture

v3 adds 11 score items into one number per side and enters when one side reaches 5. Direction, risk and timing
are mixed in that score. The research so far separates them:

| Finding (source) | Consequence for the design |
|---|---|
| No indicator predicted the direction of the next 60 minutes or of the move to 15:45, not even VWAP (M002, A016). v3's side choice showed no edge over a random side (M001 A1, A015). | Direction Selection makes no forecast claim. It is the module with the least evidence, and the ablation tests its effect on the whole entry process. |
| Six features predicted the size of the coming adverse excursion beyond recent realized volatility: opening range, VIX, \|30-minute move\|, \|30-minute VIX change\|, \|VWAP deviation\|, \|ADD\| (M002, CANDIDATE). | Risk comes from how much the market is moving, not from which way. Market State and Risk Assessment use the dynamic ones: range and move size. |
| Fixed later start times, delays and vetoes produced worse replacement entries (E003, E005, E009, D012, E015, E016). | Entry Timing is bounded, and removed entries are reported separately from replacement entries. |
| The delta-0.10 strike's median distance falls from 1.62 EM60 at 10:xx to 0.77 at 14:xx (M001). E017's development gain sat on late v3 entries moved into the morning and did not hold on the reference (A019, A020). | Timing is limited to the morning, and every result is reported by entry hour. |
| E015 (VIX and ADD both against the side), E016 (momentum exhaustion) and E017 (persistent continuation) were rejected or not validated. D005 stage A and D010 were inconclusive. | None of these rules, or their variants, is reused. |
| A single-rule change of about ±300 per period is not detectable on one period (M006). Adoption needs p ≤ 0.05, an observed mean of at least +8 per valid day and all eight criteria over 250 forward days (A021). | The redesign aims at a larger effect, with +12 per day as the exploratory target. Exploration on the opened data is a screen, not evidence. |

**What this design does not claim.** It does not claim that dynamic state predicts P&L. Every module hypothesis
below is a hypothesis. The opened data can reject the candidate. It cannot validate it.

## 2. The architecture

At each 5-minute step T in the entry window, the four modules are evaluated in a fixed order. Each one answers a
single question and sees only the facts known at T:

```
Market State ── NORMAL? ──► Direction Selection ── side? ──► Risk Assessment ── LOW for that side? ──► Entry Timing ── enter?
     │ STRESSED / UNKNOWN            │ NONE                          │ HIGH / UNKNOWN                     │ outside window
     ▼                               ▼                               ▼                                    ▼
   no entry at T                   no entry at T                   no entry at T                       no entry at T
```

**What E018 shares with v3:**
- **One entry per day.** After an entry, the modules are still traced but decide nothing.
- **Strike selection, exits, pricing, slippage and costs, with the same settings:** short |delta| ≤ 0.10, width
  10, take-profit 0.25, stop 2.0, exit by 15:45, slippage 0.05.
- **Data validity:**
  - the same `VALID` checks before an entry: SPX, VIX, ADD, call wall and put wall, including the existing GEX
    data checks;
  - the same VIX validation and the D013 data policy;
  - the same price check: the chosen side needs a candidate with a positive credit after slippage.
- Walls and gamma regime are not used to decide whether a side passes.

**Every module records its output at every step** (state, side, risk level, timing), so activations can be
counted by module before any outcome is read.

### Candle sampling (frozen)

- **Labels.** A candle's label is its start time (confirmed 2026-12-02). The bar labelled L covers L to L + 5.
  At decision time T, the latest usable bar is the one labelled T − 5 (the existing `t ≤ T − 5` rule).
- **Exact labels, no substitution.** Endpoints are looked up by their exact labels, counted from T, as in M004.
  - A missing or invalid endpoint makes the fact missing, even when the engine still marks an older SPX price as
    `VALID`.
  - No other bar is used in its place.
- **A valid bar** has finite, positive open, high, low and close, high ≥ low, and the close within [low, high].
  - This is the v3 diagnostic-fact rule (`DiagnosticFacts.validBar`), plus a finite, positive open, which the
    opening fallback needs.
  - The extra open check applies to the M008 facts only. The existing check keeps its behaviour.
- **F is the first valid bar of the day,** in label order. On days without a 09:30 bar, F is normally the 09:35
  bar (D013a; accepted data policy).
- **The facts are defined only for T on the 5-minute grid, with seconds 0.** A real-time T off the grid has no
  module facts and does not enter, as noted for E017.
- **`emDay`** is v3's fact. It must be finite and positive, or all module facts are missing.
- **EM(w)** = `emDay` × √(w / 390), for w minutes. So 1 EM10 = 0.16 `emDay`, the scale M003 and M004 used.
- **No threshold is fitted to data.** Each one is set from this unit, and all three are frozen before any count is
  read.

### Module 1 — Market State (session level, both sides)

- **Responsibility:** decide whether the session is currently in a normal or a stressed state for selling
  premium. It says nothing about side.
- **Fact `rangeEm`:**
  - **Bars:** every bar on the 5-minute grid from F to T − 5. Every one must be present and valid. Any missing or
    invalid bar in between makes the fact missing.
  - **Formula:** `rangeEm` = (max high − min low) / EM(e), with e = T − F in minutes (from the start of F to the
    end of T − 5).
  - It needs T − 5 ≥ F.
- **Rule:** STRESSED if `rangeEm` ≥ 2.5. NORMAL if it is below 2.5. UNKNOWN if the fact is missing.
- **Why 2.5:** a random walk with volatility σ has an expected range of about 1.6 σ√T. 2.5 is about 1.6 times
  that, a session that has already moved much more than the opening implied volatility allows.
- **Evidence:** M002's strongest adverse-move CANDIDATE was the opening range (0.347). `rangeEm` extends it to the
  session so far.
- **Hypothesis H1:** entries taken while `rangeEm` < 2.5 have smaller adverse excursions than those taken while it
  is ≥ 2.5, in percent of SPX as well as in EM.

### Module 2 — Direction Selection (side, no forecast)

- **Responsibility:** propose one side, or none. It does not predict where SPX will go.
- **Fact `move30Em`:**
  - **Normal case, when T − 35 ≥ F:** (close of T − 5 − close of T − 35) / EM(30). Both bars must be valid. If
    either is missing or invalid, the fact is missing (an intraday gap).
  - **Opening fallback, when T − 35 < F:** the closing endpoint 30 minutes back, the bar labelled T − 35, lies
    before the first valid bar F. The fact is then (close of T − 5 − open of F) / EM(T − F), and it needs
    T − 5 ≥ F.
  - The fallback can cover exactly 30 minutes, for example F 09:30 at T 10:00.
  - It applies only because that endpoint lies before F, never because of a gap.
  - **Examples:**

    | F | T | Calculation | Minutes |
    |---|---|---|---|
    | 09:30 | 10:00 | close 09:55 − open 09:30 | 30 |
    | 09:35 | 10:00 | close 09:55 − open 09:35 | 25 |
    | 09:35 | 10:05 | fallback | 30 |
    | 09:35 | 10:10 | normal: close 10:05 − close 09:35 | 30 |

- **Rule:**
  - sell the PUT spread if `move30Em` > 0;
  - sell the CALL spread if `move30Em` < 0;
  - no entry at T if it is exactly 0 or missing.
- **Evidence:** none for a directional edge (M001, M002). E017's continuation rule was NOT VALIDATED (A020).
- **Hypothesis H2:**
  - The side the market is moving away from carries less near-term strike risk at entry than the side it is
    moving toward.
  - This is a risk statement, not a drift forecast. M002 does not support or refute it. Arms A2 and A3 measure the
    direction module's effect on the whole entry process (section 4).

### Module 3 — Risk Assessment (step level, the proposed side only)

- **Responsibility:** decide whether the proposed side is safe to open now.
- **Facts:**
  - Let Δ10 = close of T − 5 − close of T − 15. Both bars must be valid, with no fallback. If T − 15 < F, the facts
    are missing.
  - `callImpulseTowardEm` = Δ10 / EM(10).
  - `putImpulseTowardEm` = −Δ10 / EM(10).
  - A positive value means a move toward that side's short strike.
- **Rule:** for the proposed side, HIGH if its impulse fact is ≥ 1.0. UNKNOWN if the fact is missing. LOW
  otherwise.
- **Why 1.0:** a one-expected-move push in 10 minutes toward the short strike.
- **Evidence:**
  - |30-minute move| was a CANDIDATE for adverse excursion (M002).
  - M003 counted a stricter form of this impulse, outcome-free: it also had to be faster than the 10 minutes
    before. That form fired on 279 development window steps, but on none of v3's entries.
  - Here it can bind, because Direction picks the side. The count for this form is not known yet. This is its
    first test.
- **Hypothesis H3:** a fresh impulse toward the strike predicts a larger adverse excursion over the next 60
  minutes than its absence, on the chosen side.

### Module 4 — Entry Timing (bounded)

- **Responsibility:** choose the step. It is the first step in [10:00, 12:00], both ends included, at which the
  state is NORMAL, a side is proposed, its risk is LOW and the v3 validity and price checks pass.
- **Why 12:00:**
  - It keeps entries where the delta-0.10 strike starts farther away in EM terms (M001).
  - It avoids the late-entry dependence that broke E017 (A020).
  - It is a bound, not a fitted value.
- **Hypothesis H4:** ending entries at 12:00 improves results compared with v3's 15:00 window end. Arm A5 tests
  exactly this.

### Parameters and how the rules are expressed

There are three adjustable parameters: `rangeEm` ≥ 2.5, impulse ≥ 1.0 and the entry end 12:00. All three are
frozen. All the other settings are v3's.

**Inclusive boundaries:** STRESSED and HIGH include the threshold, and the window includes both ends. The values
are compared as exact decimals, the core rule semantics.

**The modules are JSON rules of the core types, with E018 actions.** Each ablation arm is then a config change
only:

| Action | Rule in E018 |
|---|---|
| `STATE_BLOCK` | Compare `rangeEm` ≥ 2.5 |
| `DIRECTION_PUT` | Compare `move30Em` > 0 |
| `DIRECTION_CALL` | Compare `move30Em` < 0 |
| `RISK_BLOCK_PUT` | Compare `putImpulseTowardEm` ≥ 1.0 |
| `RISK_BLOCK_CALL` | Compare `callImpulseTowardEm` ≥ 1.0 |

**How the actions combine:**
- A block rule that is TRUE or UNKNOWN blocks the step.
- A side is proposed only if exactly one direction rule is TRUE and none is UNKNOWN.
- `entryEnd` 12:00 is a setting.
- Changing a parameter would be a new candidate and a new design.

## 3. Outcome-free checks (before any P&L)

These checks read entry-time values and entry identities only, never exits or P&L. They follow the M003 and
E015–E017 practice. The preview stage uses the D015 v3 baseline trace (`20261202-184054-98cce0f1`), restricted to
2026-04-01..11-24, and the raw candles of those dates.

### 3.1 Preview, before any run

The preview replays E018 and the five arms from the v3 trace. It uses the trace's validity reasons and candidates
for the v3 checks, and the candles for the module facts. Only the first entry of each day matters, so no exit is
needed.

**Descriptive outputs** (reported, no threshold):
- fact availability at 10:00 and at every window step, split into missing bar, not yet available and invalid
  `emDay`;
- module activations: STRESSED steps and days, sides proposed, HIGH steps by side, blocked steps by module;
- entries by hour and by period;
- entry identity classes against v3 for E018 and each arm: same side and time, earlier or later on the same side,
  other side, added, removed;
- the dates on which each module decides E018's entry, that is, where the arm without it differs.

**Hard stops.** The work stops, nothing is run, and the result goes to the user:
1. **Seal:** any file dated after 2026-11-24 is opened, or any date outside 04-01..11-24 enters a count.
2. **C6 stop line:** E018's entry count n18 against v3's n3 over the combined opened period is outside 80–120 %,
   that is, 5·n18 < 4·n3 or 5·n18 > 6·n3. The per-period counts are descriptive.
3. **Self-check failure:** the preview's v3 replay does not reproduce v3's own entries in the baseline trace.

**Review flags.** The preview goes to the user with the flag, and the user decides before any run:
- a module is a no-op: A1, A4 or A5 gives exactly E018's entry identities on every day;
- any of the four module facts is available at the 10:00 step on fewer than 90 % of valid days.

**The preview always goes to the user before any run (user gate).** No threshold is changed because of it.

### 3.2 After the runs, before any P&L

Each stage runs only if the previous one passed:
1. **Runs:** a clean commit, the frozen configs, exact spans and the seal.
2. **v3 step parity:** the new v3 (1, 1) run equals the D015 baseline in decisions, reasons, sides, candidates,
   scores, rule results and facts over 04-01..11-24.
3. **Fact and module parity:** in every (1, 1) trace of E018 and the arms, at every step:
   - the four module facts equal an independent Python computation under section 2's sampling rules, in presence
     and value (tolerance 1e-9);
   - the module outputs equal the Python outputs exactly.
4. **Entry identities:**
   - every arm's (1, 1) run equals its preview;
   - every other pricing cell has the same entry identities as its (1, 1) run.

**If stage 3 or 4 fails:** the work stops before P&L. The mismatch goes to the user.
- If the code departs from this specification, the fix is a code change with a regression test, followed by a new
  commit and a full re-run of every run.
- The specification and the thresholds are not changed.

## 4. Pre-specified ablation

Each arm is a full run of E018 with one module replaced by a neutral version. All arms run in the four pricing
cells (entry, mark) (1, 1), (0.6, 0.6), (0.6, 1.0) and (1.0, 0.6). There are three kinds of arm:
- **Module removal (A1, A4):** a module is removed.
- **Direction replacement (A2, A3):** the direction rule is replaced. The differences among E018, A2 and A3 show
  the direction module's effect on the whole entry process, including which steps pass state, risk and timing.
- **Window extension (A5):** the entry window is extended to v3's 15:00. It answers only whether the 12:00 end
  improves results (H4).

| Arm | Change from E018 | Question |
|---|---|---|
| A0 | none (E018) | — |
| A1 | no `STATE_BLOCK` rule | Does the state filter add anything (H1)? |
| A2 | direction rules on `spxVsVwapPct` (PUT if > 0, CALL if < 0), v3's VWAP side | How does the move-away side compare with v3's main side input (H2)? |
| A3 | direction rules swapped (PUT if `move30Em` < 0, CALL if > 0) | Does the side matter at all (H2)? |
| A4 | no `RISK_BLOCK_*` rules | Does the impulse check add anything (H3)? |
| A5 | `entryEnd` 15:00 | Does ending at 12:00 improve results (H4)? |

**Rules for the ablation:**
- **The arms are diagnostics, not candidates.** No arm can replace E018, and no combination of arms is tried.
  Picking the best arm on the opened data would be the optimization this design avoids.
- **Every comparison is against A0 and against v3,** on the same days.
- **Each comparison is split into removed entries and added or replacement entries,** each class reported
  separately (A017–A019).
- **Results are reported by period** (development, reference, combined) **and by entry hour.**
- **What a module "contributes"** is read descriptively, as the base-cell daily difference A0 − arm with its
  dispersion. It is not tested for significance: about 146 days cannot detect the effects in question (M006).

## 5. Exploration on the opened data, and the go / no-go for forward validation

**Daily difference.**
- **A valid day** is a date in both runs' `dataDates` without a data error. The day's value is its base-cell net
  P&L, and a day without a trade counts 0.
- **d** = E018 − v3 per valid day.

**The exploration report** gives, for E018 against v3:
- d: mean, median and SD, the observed mean against the +8 bar and the +12 target, by period;
- the eight criteria on the combined period, with the verdict rules below, and per period descriptively;
- all four pricing cells;
- the removal and addition decomposition;
- results by entry hour and by state, side and risk activation;
- the A0 − arm comparisons of section 4;
- the two A022 dependence diagnostics on the combined d, as descriptive values (`161bb08` algorithm).

**The combined-period criteria** use the A020 reference rules, applied to 04-01..11-24:
- C1–C8 as in A020, with E018 in place of v17;
- C6 uses the run-derived band 5·n18 ≥ 4·n3 and 5·n18 ≤ 6·n3;
- C8 is the near-strike rate at 60 minutes, not higher than v3's. Both denominators must be positive, and a
  missing observation on a changed-day trade blocks it.
- **Sample size:** fewer than 5 changed days or fewer than 20 v3 trades gives INSUFFICIENT.
- **Unresolved trades in the base cell** make C1, C3, C4 and C5 not evaluable. A cell with an unresolved trade in
  either run does not count for C2.
- **The verdict, in priority order (the first matching row decides):**

  | Order | Condition | Verdict |
  |---|---|---|
  | 1 | fewer than 5 changed days, or fewer than 20 v3 trades | INSUFFICIENT |
  | 2 | all changed days resolved, and C7 has more worse days than better | FAIL |
  | 3 | no unresolved trade in the base cell, and C1 fails | FAIL |
  | 4 | C1–C8 all pass | PASS |
  | 5 | otherwise | INCONCLUSIVE |

**Go / no-go (fixed now; a screen, not a decision).** Freezing E018 for forward validation is recommended to the
user only if all of the following hold:
1. The base-cell mean of d is **strictly greater than 0** in **both** the development and the reference period. An
   unresolved base-cell trade in a period makes this condition fail.
2. The combined-period verdict is PASS.
3. The base-cell net P&L of E018's own entries on the changed days, the added and replacement trades together, is
   strictly greater than 0. A pass that comes mainly from removing v3's entries is not enough (lesson from E017).
4. All the checks of section 3 passed, with no threshold changed.

**Otherwise:**
- E018 is recorded as not advanced, and no variant is tried on the same data.
- The ablation results are kept as descriptive evidence for a future design.
- +12 is reported against the observed mean, but it is not a gate.

**What a "go" means.** Only that the candidate is worth a year of forward data. The decision itself comes from
the A021 protocol on 250 new valid days.

## 6. Implementation outline (the plan fixes the details)

- **Class:** `com.tradeevo.strategies.odtespx.ModularOdteStrategy` in `tradeevo-app`.
  - It reuses v3's data loading and validity, `StrikeSelector`, pricing, exits, the backtest replay, `Horizon` and
    the result output.
  - It replaces only the entry decision with the four modules.
  - The v3 class keeps its behaviour, and v3 step parity (section 3.2) checks this.
- **Configs** under `experiments/E018/`: the E018 config (version 18, strategy ID `odte-spx-credit-spread`), the
  five arm configs and their pricing cells.
- **No core change.** The module facts are computed in the class and appear in the trace with the module outputs.

## 7. Limitations and risks

- **The opened data is heavily used.** D005, D010, D014, M001–M005 and E015–E017 all read it. Any pattern found on
  it is weak evidence. This is why the parameters are set from scales and only the go / no-go is pre-set.
- **H2 has no support.** Direction may simply not matter. Arms A2 and A3 will show that, and the architecture
  still stands if risk and state carry the effect.
- **The 30-minute move is noisy at 10:00.** At 10:00 it covers 25–30 minutes from F (D013a).
- **`rangeEm` needs every bar from F.** One gap makes it missing for the rest of the day, which blocks entries.
  Its coverage is a preview review flag.
- **Pricing is simulated.** The model is suspected to be about 1.7× real fills (D003), and real quotes are on hold
  (D016). Economic size is read across the four cells, not from the base cell alone.
- **C6 and C8 are unchanged.** If E018's frequency or near-strike profile differs structurally from v3, it can fail
  them even with better P&L. The user accepted that cost in A021.
- **A morning-only window** changes the trade mix by hour. The by-hour report is required for that reason.

## 8. Decisions (user, 2026-12-03)

1. **Direction:**
   - The primary rule sells the side the market is moving away from: PUT when the 30-minute move is up, CALL when
     it is down, and no entry at the step when it is flat or missing.
   - A2 keeps v3's VWAP side, and A3 keeps the opposite choice. The differences among the three are diagnostics of
     the direction module's effect on the whole entry process.
2. **Thresholds:**
   - `rangeEm` ≥ 2.5, impulse ≥ 1.0 EM10, and 12:00 inclusive are accepted. All three are frozen before the first
     trigger counts are seen.
   - An abnormal trigger rate or frequency is a review finding and goes back to the user.
3. **Walls and gamma:**
   - Both stay out of Risk Assessment. v3's GEX data validity checks are kept.
   - Wall distance and gamma regime do not take part in E018's risk decision.
4. **Both periods positive:**
   - Kept. The base-cell mean daily paired difference must be strictly greater than 0 in both the development and
     the reference period.
   - The other screening conditions are a combined-period C1–C8 PASS, positive net P&L of the candidate's added
     and replacement trades, and passed outcome-free checks.
   - This is a screen for entering forward validation.
5. **Strategy ID:** E018 is config version 18 under `odte-spx-credit-spread`, using its own `ModularOdteStrategy`
   class. v3 remains the official baseline and is named by version. The existing version and entry-identity
   comparisons carry over to the same research line.
