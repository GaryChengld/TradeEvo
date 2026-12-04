# M012 — Market Structure & Trend-based Risk Diagnosis

- **Status: revision 1, DRAFT for the user's review** (2026-12-04). Only the design is authorized. Nothing is
  implemented, read, computed or scored, and there is no new strategy or backtest.
- **Phases, each approved separately:**
  1. design review (this document);
  2. implementation and tests;
  3. the coverage check (Q0);
  4. one scoring, then A027.
- **From: the user, 2026-12-04, after A026.** Study real market structure and continuing trends instead of
  single-point indicators or fixed-window price changes:
  - swing highs and lows (HH, HL, LH, LL);
  - trend persistence and structural breaks;
  - trend weakening and transition;
  - dynamic VIX and ADD confirmation.

  SPX price structure is primary. VIX and ADD are tested separately, for their incremental value only.
- **Revision 1 (user, 2026-12-04), the decisions:**
  - 10:00 coverage: option (a). UNKNOWN is accepted and not worked around.
  - Phase 1 uses only the same day's completed candles; there is no previous-day data.
  - k = 2 only: no k = 3 comparison and no window search.
  - Q-A0 is kept as a core study.
  - Thresholds: at least 10 per group per period, at least 30 days per period for Q-A0, and a breach-rate difference
    of at least 0.15. **These are minimum screening standards for exploration. They do not mean statistical
    significance or independent confirmation.**
- **Constraints (unchanged):**
  - v3 is the official baseline. A025 and A026 stay APPROVED, E020 REJECTED (NO-GO), M011 CLOSED, M010 DEFERRED.
  - Only the opened 146 days (2026-04-01..11-24); nothing after 2026-11-24 is read.
  - No new raw-data parameter. The pricing model is unchanged.
  - The underlying price path is the primary evidence; simulated P&L is an auxiliary economic diagnosis.
  - Development and reference are reported separately. Both are exploratory, not independent validation.
  - Few hypotheses, parameters and degrees of freedom. No parameter search, no best-entry-time search, no
    result-driven rule change.
  - The A021/A022 protocol is unchanged.
  - A025/A026's M and L classes are after-the-fact labels for diagnosis only. They are never a real-time input.

## 1. Entry timing: the principle, and how M012 differs from E005 / A007

**The objective is not later entries, but more reliable entries.** The entry-time distribution is a result of a
better strategy, not a target to optimize.

- v3 enters at the first step whose score reaches the threshold. That is the first qualifying opportunity, not
  necessarily one with enough market information behind it. **59 of its 111 entries are at 10:00. That
  concentration is not taken as an advantage, and future strategies need not keep it.**
- The user's hypothesis, from trading experience: between 11:00 and 12:00, structure, trend, VIX and ADD have had
  more time to form, so more reliable opportunities may exist then. M012 treats this as a hypothesis to examine, not
  an assumption. **It does not presume that later entries are better.**
- **Principles for any later candidate** (recorded here; M012 itself builds none):
  - The earliest entry time is not changed. No fixed entry-time limit is added.
  - The structure confirmation standard is not lowered to keep v3's early-morning trade frequency.
  - The 10:00 UNKNOWN is not forced away. When the market has not given enough information, a strategy may wait.
  - If better market analysis moves entries naturally into 11:00–12:00 and trade quality improves, that is
    acceptable and may be an advantage.
  - A reliable signal that appears early is not refused for being early.
  - A day without a reliable opportunity may have no trade.
- **How this differs from E005 / A007:**

  | | E005 (A007, REJECTED) | M012 |
  |---|---|---|
  | What changed | v3's `entryStart` moved from 10:00 to 10:30; the score logic unchanged | Nothing in v3. A diagnosis of the information that structure carries |
  | How the time is set | by a clock rule | not set; reported per observation step as a description |
  | Result | entries that SPX threatened more (near-strike at 60 minutes 18.8 % → 22.4 %), REJECTED | — |
  | Lesson kept | delay alone does not make an entry better (also D012: later replacement entries are often worse) | later is not assumed to be better; time is not a decision variable |

- M012 reports how structure information develops through the session (Q0, Q-A0). This describes when information
  forms. **It is not used to choose an entry time, and no time window is selected.**

## 2. Earlier research, and what M012 adds

| Source | What it tested | Market representation | Result |
|---|---|---|---|
| M001, A015 | v3 against simple benchmarks | v3's side, VWAP side | no direction edge (p 0.69) |
| M002, A016 | feature effectiveness for direction and excursion | levels, 15- and 30-minute changes | direction: no CANDIDATE; excursion size: six CANDIDATE (opening range, VIX, \|30-min move\|, \|30-min VIX change\|, \|VWAP deviation\|, \|ADD\|) |
| D005, A013 | day-level regime at 10:00; K2 trend-day side veto | gap, previous range, overnight VIX | INCONCLUSIVE; K2 INSUFFICIENT |
| D006, E005, A007 | a fixed 10:30 start | clock time | REJECTED |
| D010, A012 | realized volatility against adverse excursion | 30-minute realized volatility | INCONCLUSIVE |
| D012, A011 | replacement entries after a block | — | later replacements often worse (observational) |
| M003, E015 | VIX and ADD both against the side, −10 veto | 15-minute changes | REJECTED |
| M004, E016 | momentum exhaustion as score rules | consecutive 10-minute windows | REJECTED |
| M005, E017 | persistent-momentum continuation as score rules | two 10-minute windows, 20-minute net | NOT VALIDATED |
| M008, E018 | modular entry: state, move-away direction, impulse | `rangeEm`, `move30Em`, 10-minute impulse | REJECTED (direction flipped between periods) |
| M009, E019 | volatility-expansion gate | `rangeEm`, `vixChange` | REJECTED |
| M010 (DEFERRED) | side-specific excursion asymmetry, prospective only | fixed times, 30-minute VIX rise, 10-minute momentum | not run |
| M011, E020 | v3's stops (M/L classes); strike-touch stop | the strike as a price level | E020 REJECTED |

No earlier study used swing points or market structure. A search of the repository found none.

**What M012 adds:**
1. **Event-time structure.** Every earlier trend measure was a change over a fixed number of minutes. M012's state
   comes from confirmed swing highs and lows, so its look-back follows how the market actually moved.
2. **Diagnosis of price paths before any rule.** M003–M005, M008 and M009 went straight to a score rule or a gate
   judged on P&L. M012 first asks whether structure carries information. It proposes no candidate.
3. **Exit information, not an exit rule.** E020 changed the stop. Q-B only describes what structure showed at v3's
   stop times.
4. **Not retested:** the M003 veto, the M004/M005 10-minute windows, M008's `move30Em` direction, M009's gate, X1 and
   the stop multiple.
   - M002's fixed-window facts appear only as the comparison benchmark in Q-A0 and Q-VA. They are not M012
     features.

## 3. Market structure: definitions (fixed before any data is read)

### 3.1 Bars and time

- **Bars:** SPX 5-minute candles from `market_data.spx.candles_5m`, the same bars the engine keeps. A bar is
  *valid* under `DiagnosticFacts.validBar` (finite, positive high, low and close, low ≤ close ≤ high).
- **Labels and visibility:** a label L is the bar's start (D015). The bar covers [L, L + 5 min) and **becomes
  visible at the step T = L + 5 min**. At a step T only bars with L ≤ T − 5 min are used.
- **Replay:** the structure is replayed step by step from the first bar of the day. Every step's state is computed
  from what is visible at that step only. Observation steps (Q0, Q-A0) read the replayed state; they do not change
  it.

### 3.2 Swing points (k = 2)

- **Swing high at bar i:** its high is strictly above the highs of the two valid bars before it, and at least the
  highs of the two valid bars after it. **Swing low:** the mirror image on the lows.
- **Three times are stored for every swing:**
  - **occurrence** = L_i. The extreme happened within [L_i, L_i + 5).
  - **confirmation** = the step at which bar i + 2 becomes visible, which is L_i + 15 min.
  - **usable** = the confirmation step. A swing enters the state only at steps T ≥ L_i + 15 min.
- **Equal extremes inside the window:** strict on the left and not strict on the right, so the first of two equal
  highs (or lows) is the swing.
- **Equal successive swings:** a swing high exactly equal to the previous swing high is labelled **EQ**. The same
  applies to lows. There is no tolerance band, only exact price equality.
- **A bar that is both a swing high and a swing low** (an outside bar against all four neighbours) is **not used as
  a swing**. The order of the two extremes inside the bar is unknowable. It is counted in Q0 as "ambiguous outside
  bar".
- **Missing or invalid bars:**
  - No swing is confirmed if any of the five bars i − 2 … i + 2 is missing or invalid. Missing labels inside the
    session count as missing.
  - A gap does **not** reset the structure. Confirmed swings stay, so continuity is broken only where a gap blocks a
    swing.
  - At a step whose latest bar (label T − 5) is missing or invalid, the state is **UNKNOWN (no current bar)** for
    that step only.
  - No gap-length reset is defined, because it would add a parameter. Q0 reports gap lengths.
- **Alternation:** swings must alternate between highs and lows.
  - If a new swing of the same type as the last one is confirmed, the more extreme of the two is kept (the earlier
    one if they are equal). It takes effect from the later confirmation step.
  - Earlier steps' states are never rewritten: the record is as-of.
- **Why k = 2:** it is the smallest symmetric window that rejects a single-bar spike (D001/D009-type data issues) and
  keeps the confirmation lag at 15 minutes. It is fixed by this argument, not by data.

### 3.3 Labels, base class and states

- **Labels:** each confirmed swing high is HH, LH or EQ against the previous confirmed swing high. Each swing low is
  HL, LL or EQ against the previous swing low.
- **Base class** (needs at least two confirmed highs and two confirmed lows; otherwise UNKNOWN):

  | Last high | Last low | Base class |
  |---|---|---|
  | HH | HL | UP |
  | LH | LL | DOWN |
  | HH | LL | RANGE-EXPANSION |
  | LH | HL | RANGE-COMPRESSION |
  | EQ on either side | | RANGE-EQUAL |

- **States:** UP, DOWN, RANGE (sub-types EXPANSION, COMPRESSION, EQUAL, which are kept separate in every record),
  BROKEN (with a direction), and UNKNOWN (with a reason).
- **Parent trend** p ∈ {up, down, none}:
  - UP sets p = up, and DOWN sets p = down;
  - RANGE-COMPRESSION keeps p;
  - RANGE-EXPANSION and RANGE-EQUAL set p = none;
  - BROKEN keeps p until the break is resolved.
- **Protecting swing:** with p = up, the latest confirmed swing low; with p = down, the latest confirmed swing high.
  With p = none there is none.

### 3.4 State transitions (in this order at each step T)

1. **No current bar:** if the latest bar is missing or invalid, the state is UNKNOWN (no current bar) for this step.
   Swings and the parent trend are kept, and the step ends.
2. **New swings:** the swings confirmed at T are applied in order of occurrence, with alternation.
   - **If the state is not BROKEN:** the state becomes the base class. UNKNOWN stays until there are at least two
     highs and two lows.
   - **If the state is BROKEN:** it stays BROKEN until **at least one swing high and one swing low whose occurrence is
     after the break bar** have been confirmed. The state is then resolved to the base class:
     - **RECOVERY** if it equals the parent trend (UP after a break of an up-trend);
     - **REVERSAL** if it is the opposite trend;
     - **RANGE** with its sub-type otherwise.

     In all three cases p is then set by the base class as above.
3. **Break check:** this applies when the state is not BROKEN and p ≠ none. The latest visible bar is checked:
   - with p = up, a **close** below the protecting swing low;
   - with p = down, a close above the protecting swing high.

   If so, the state becomes **BROKEN** in the break direction, from this step. The break bar and step are stored.
   - A close is used, not a wick, so a break has no extra lag beyond the bar's completion.
   - New swings are applied before the break check. A newly confirmed swing cannot be closed through by its own
     confirming bars.

**Stale swings.** A swing stops influencing the state in four ways:
- (a) Only the last two highs and the last two lows enter the base class.
- (b) A protecting swing that was closed through never protects again. After a break, protection is recomputed only
  from swings that occurred after the break bar.
- (c) A pre-break swing can still be the reference against which the first post-break swing is labelled. A new low
  below a broken HL is LL, which is how the break shows in the labels.
- (d) Swings never carry over to another day. There is no age-based expiry, since that would be a parameter.

### 3.5 Structure evolution (event labels for the record)

| Event | Definition |
|---|---|
| Trend formation | the state enters UP or DOWN from UNKNOWN, RANGE or BROKEN (by REVERSAL) |
| Trend continuation | a new swing is confirmed and the state stays UP (an HH or HL) or DOWN (an LH or LL). The **trend age** (consecutive agreeing swings since formation) increases |
| Trend weakening | UP or DOWN changes to RANGE-COMPRESSION (the parent trend is kept) |
| Structural break | the state becomes BROKEN (§3.4 step 3) |
| Trend recovery | BROKEN resolves to the parent trend |
| Trend reversal | BROKEN resolves to the opposite trend |

- Every event is stored with its step, together with the swing or bar that caused it.
- The first version needs no richer trend model. These labels keep the definitions consistent for later research.

### 3.6 Alignment with a credit spread's side

For a position or a hypothetical side, the short strike is above SPX for a bear call (CALL) and below it for a bull
put (PUT).

| Alignment | Rule |
|---|---|
| AGAINST | the trend runs toward the short strike: UP for a CALL, DOWN for a PUT |
| WITH | the trend runs away from the short strike: DOWN for a CALL, UP for a PUT |
| RANGE-EXPANSION, RANGE-COMPRESSION, RANGE-EQUAL | kept separate |
| BROKEN-TOWARD / BROKEN-AWAY | a break whose direction runs toward or away from the short strike |
| UNKNOWN | with its reason |

"Do not sell a CALL in a persistent up-trend, nor a PUT in a persistent down-trend" is AGAINST. Persistence is
described by the trend age.

## 4. Dynamic VIX and ADD (auxiliary)

- **Source:** `other_indexes_history`. VIX values pass the existing validation (D001/D007).
- **As-of value at time t:** the last usable point at or before t.
  - Usable means a VIX that passes validation, or any ADD value.
  - Older than 10 minutes means **STALE**, which is the engine's `maxVixAgeMinutes` / `maxAddAgeMinutes` (10). A
    stale or missing value is UNKNOWN.
  - Only points whose time is at or before the current step T are ever read.
- **Anchor of a swing:** the end of the swing bar, L_i + 5 min. This is when the extreme's bar closed.
  - The anchor value is the last usable point in [anchor − 5 min, anchor]. That is the engine's
    `TOLERANCE_MINUTES` rule for reference points.
  - It is used only at steps T ≥ the swing's confirmation (L_i + 15), so it is known by then.
- **Recorded measures**, for VIX in percent and ADD in points:
  - **current leg:** from the last confirmed swing's anchor to T. The net change and the path efficiency (|net| /
    sum of |changes| between consecutive as-of values on the 5-minute grid; 0..1). The efficiency is UNKNOWN if any
    grid value in the leg is UNKNOWN, and 0 / 0 (no change) is recorded as UNKNOWN;
  - **completed legs:** the net change and efficiency between consecutive confirmed swings, stored per swing;
  - **since the last state change:** from the step of the last state change (formation, break, recovery, reversal,
    weakening) to T.
- **Confirmation** (descriptive state, one rule):
  - for UP or a break up: CONFIRMED if the current-leg VIX change is < 0 and the ADD change is > 0;
  - for DOWN or a break down: the reverse;
  - CONFLICT if one agrees and the other does not; NONE if both oppose; UNKNOWN if either is UNKNOWN.
- **Relation to M002:** M002's fixed-window facts (`vixChange30mPct`, `addChange15m`) are computed on the same steps.
  They are reported as a **benchmark** next to the anchored measures. The question is whether the anchored measures
  add anything, not whether they correlate.
- **Not presumed:** dynamic measures are not assumed to beat levels. The VIX level and the ADD level are reported
  alongside. No composite score is built.

## 5. Questions: primary, descriptive and SIGNAL rules

| | Question | Kind | SIGNAL possible |
|---|---|---|---|
| Q0 | coverage and information availability | information check, outcome-free | no |
| Q-A0 | structure persistence (market level) | **primary** | yes: Q-A0-dir and Q-A0-adv |
| Q-A1 | entry quality at v3's entries | **primary** (with mandatory confounding report) | yes: AGAINST vs WITH breach |
| Q-B | exit risk at v3's stop times | descriptive only | no |
| Q-VA | incremental value of VIX/ADD | **primary, run after Q-A0** | yes |

- Every other number is descriptive. The answers are SIGNAL, WEAK, NONE or INSUFFICIENT EVIDENCE.
- **A SIGNAL only allows a later proposal of one candidate design for the user's approval.** M012 builds no strategy.
  An INSUFFICIENT EVIDENCE answer is recorded as such. Standards are not lowered and no candidate is forced.

### 5.1 Q0 — coverage (Phase 3; outcome-free)

What Q0 reads:
- the candles;
- `other_indexes_history`;
- v3's entry times and sides, and its stop times and sides. Stop times are taken from A024's runs.

What it never reads: M/L labels, P&L, exit reasons other than identifying the 34 stops, or any bar after the step
being described.

Reported by period (development, reference, combined):
1. the share of each state (and of UNKNOWN by reason) at **every 5-minute step from 09:35 to 15:45**. The steps
   10:00, 10:30, 11:00, 11:30 and 12:00 are highlighted, and all steps are kept;
2. the distribution of each day's first known state step;
3. the distribution of each day's first UP or DOWN step;
4. the state at v3's 111 entries, and at its 34 stop steps (state only);
5. the UNKNOWN reasons:
   - fewer than two highs or lows;
   - no current bar;
   - a swing blocked by a gap;
   - an ambiguous outside bar;
   - a missing or invalid day;
6. the coverage of VIX/ADD anchors (missing or stale);
7. gap lengths.

**Purpose:** to see how long structure takes to form and whether information grows through the session. **It is not
a search for an entry time, and no parameter (k or any other) is changed after Q0.**

**Expected from the definition:**
- At 10:00 the visible bars are 09:30–09:55. Only 09:40 and 09:45 can be swings, so there cannot be two highs and two
  lows. The state is therefore UNKNOWN at 10:00 on every day; the earliest possible known state is 10:10.
- This is accepted (option a). It is not a failure of the study.

### 5.2 Q-A0 — structure persistence (market level; primary)

- **Sample:** every valid day of the opened 146, independent of v3's entries, sides and trades. The days are the
  common valid dates, with D015's data errors excluded.
- **Observation steps (fixed):** 10:00, 10:30, 11:00, …, 14:30 (ten steps).
  - **Horizon H = 60 minutes at every step.** The outcome bars are labelled T … T + 55, all after T.
  - 14:30 + 60 = 15:30 ≤ 15:45, so every step has the full horizon. Later steps are not favoured by less remaining
    time.
- **Units:**
  - EM60 = `emDay` × √(60/390) (the engine's `emDay` from the VIX open; M004's unit argument);
  - P_T = the close of the latest visible bar.
  - A step without `emDay`, without P_T or with a missing outcome bar is excluded and counted.
- **Trend direction d at T:** +1 for UP and −1 for DOWN. For BROKEN, d = the break direction, reported separately.
  RANGE and UNKNOWN steps have no d.
- **Continuation (directional), the Q-A0-dir measure:**
  - C = d × (close of the bar labelled T + 55 − P_T) / EM60;
  - C > 0 means the trend continued; C < 0 means it reverted.
- **Adverse movement asymmetry, the Q-A0-adv measure:**
  - X_trend = the largest move from P_T in direction d within the horizon (high for d = +1, low for d = −1), and
    X_counter the same in the other direction, both / EM60;
  - A = X_trend − X_counter.
  - X_trend is the adverse excursion that a spread sold AGAINST the trend would face, and X_counter the one a spread
    sold WITH it would face.
- **Structural break:** BROKEN steps get C and A with d = the break direction. Does price continue the way it broke?
  They are reported separately and are not pooled with UP/DOWN.
- **Magnitude by state (descriptive):** the two-sided excursion max(X_up, X_down) / EM60 for UP/DOWN, each RANGE
  sub-type, BROKEN and UNKNOWN.
- **Benchmarks:**
  - (1) zero, which is no structure effect;
  - (2) **fixed-window momentum:** d_mom = the sign of M002's `spxChange30mEm` on the same steps, giving C_mom and
    A_mom;
  - (3) RANGE steps for the magnitude.
- **Dependence:** the trading day is the unit.
  - Each day's value is the mean over its eligible steps.
  - Intervals use M007's 5-day circular block bootstrap over days (B = 20000, seed 20261203, basic interval;
    descriptive).
  - Steps within a day are never treated as independent.
- **SIGNAL (each of Q-A0-dir and Q-A0-adv):**
  - the mean daily value has the same sign in development and reference;
  - the combined 95 % interval excludes 0;
  - at least 30 eligible days in each period.

  The sign is reported either way (persistence or reversion). Otherwise WEAK (same sign, interval includes 0), NONE
  (signs differ) or INSUFFICIENT EVIDENCE (fewer than 30 days).
- **Reading against momentum (does not change the SIGNAL):** the day-level paired difference C − C_mom on steps where
  both exist. If its sign differs between the periods, the SIGNAL is reported as "not distinguishable from 30-minute
  momentum".
- **Per-step report:** every one of the ten steps is shown, with counts, state shares, C and A by period. 11:00–12:00
  may be discussed. No step or window is selected, and no per-step SIGNAL is computed.

### 5.3 Q-A1 — entry quality at v3's entries (primary, with confounding report)

- **Sample:** v3's 111 base-cell entries (49 CALL, 62 PUT). The other cells have the same entries.
- **Groups:** WITH, AGAINST, RANGE-EXPANSION, RANGE-COMPRESSION, RANGE-EQUAL, BROKEN-TOWARD, BROKEN-AWAY, UNKNOWN
  (by reason). The trend age is reported within WITH and AGAINST.
- **Outcomes (price path), with bars labelled from the entry step to 15:40:**
  - **primary: breach** of the short strike;
  - the maximum adverse excursion toward the short strike / `emDay`;
  - the short-strike distance at 60 minutes (`distanceAt60mEm`);
  - the share of the initial cushion used (adverse excursion / initial distance).
- **Covariates reported per group (possible confounders):**
  - the entry step and the minutes left to 15:45;
  - the initial short-strike distance / `emDay`;
  - the VIX level and `openingRangeEm` (M002's strongest excursion predictor), with a median split per period;
  - the side.
- **Auxiliary economics:** v3's simulated net P&L per group in the four cells (A024's runs).
- **SIGNAL (thresholds unchanged):**
  - AGAINST has a higher breach rate than WITH in both periods;
  - the difference is at least 0.15 over the combined sample;
  - each of AGAINST and WITH has at least 10 entries per period.

  Otherwise WEAK or NONE, or **INSUFFICIENT EVIDENCE** if a count is short.
- **Interpretation rule (does not change the thresholds):**
  - A Q-A1 result is an association inside v3's selected trades, not an independent predictive advantage of
    structure.
  - It is read as structure-specific only if Q-A0 points the same way and the covariates do not differ between
    AGAINST and WITH in a way that explains it. The covariate table is mandatory.
- **Expected limits:**
  - All 59 entries at 10:00 are UNKNOWN, which leaves at most 52 entries to share among the groups. INSUFFICIENT
    EVIDENCE is likely.
  - This is not a failure of structure research.
  - A future candidate could enter at other times, on other sides and at other frequencies. v3's trades do not
    represent all potential opportunities, which is one reason Q-A0 does not depend on them.

### 5.4 Q-B — exit risk at v3's stop times (descriptive only)

- **Sample:** the 34 base-cell stops (A024's run). The distinct stop events of the other three cells are reported
  once each.
- **At each stop step T_s, using only what was known then:**
  - the state and alignment at T_s, and at entry;
  - the sequence of state changes during the holding period, with steps;
  - the most recent break: its step, its direction relative to the position, and the minutes before T_s;
  - the swings confirmed since entry: their labels (HL/LH etc.) and whether a counter-swing has formed (for a CALL,
    an LH; for a PUT, an HL). A counter-swing would mean that a rally or pullback toward the strike has ended;
  - **persistence of the adverse move:**
    - the number of consecutive completed bars closing toward the strike up to T_s;
    - the path efficiency of SPX from entry to T_s (|net| / sum of |bar-to-bar changes|);
    - the distance moved toward the strike since entry / `emDay`;
  - VIX and ADD: the current-leg and since-entry changes, efficiencies and confirmation state (§4).
- **Descriptive categories** (from known information, not from M/L):
  - **adverse trend confirmed** (AGAINST at T_s);
  - **counter-move inside an opposing trend** (WITH at T_s while price moved toward the strike);
  - **structure broken toward the strike** (BROKEN-TOWARD);
  - **recovered** (a recovery to the trend away from the strike during the holding period);
  - RANGE sub-types;
  - UNKNOWN.
- **Outcome labels (read only in Phase 4):** M (temporary) and L (persistent) from A025/A026. These are
  after-the-fact labels.
- **Report:** a table per stop, and the L share by category with a Fisher exact p-value as a description.
  **No SIGNAL. No exit rule is proposed.**
  - The four dates that dominated E020's losses are not used to design any condition.
  - X1, the stop multiple and the touch distance are not retested.

### 5.5 Q-VA — incremental value of VIX/ADD (primary; after Q-A0)

- **Rows:** Q-A0's UP and DOWN steps.
- **Question:** given the SPX structure state and the known volatility information, does the VIX/ADD confirmation
  state (§4) change continuation C or asymmetry A?
- **Control strata (fixed):** state (UP, DOWN) × `openingRangeEm` above or below its median within the period. The
  median comes from the steps' own known values, not from outcomes.
- **Measure:** within each stratum, the day-level mean difference between CONFIRMED steps and NOT CONFIRMED steps
  (NONE or CONFLICT). UNKNOWN steps are excluded and counted. The strata are combined
  with weights equal to the number of days having both groups.
- **SIGNAL:**
  - the same sign in both periods;
  - at least 10 days with both groups present per period (summed over the strata);
  - the combined interval excludes 0 (same bootstrap as Q-A0).

  **WEAK** if the sign agrees but the interval or a count falls short.
- **Benchmark, reported beside it:**
  - the same stratified test with M002's fixed-window signs (`vixChange30mPct`, `addChange15m`) in place of the
    anchored ones;
  - the VIX and ADD levels.

  This shows whether the anchored measures add anything beyond the fixed windows. It does not change the SIGNAL.
- **Not built:** no combination with structure into a score.

## 6. Degrees of freedom (complete list)

| Choice | Value | Fixed by |
|---|---|---|
| bar size | 5 minutes | the data |
| swing window k | 2 | §3.2 |
| tie and outside-bar rules | §3.2 | stated before data |
| break trigger | close through the protecting swing | §3.4 |
| VIX/ADD staleness / anchor tolerance | 10 / 5 minutes | the engine's existing settings |
| Q-A0 steps | 10:00–14:30 every 30 minutes | equal 60-minute horizon inside 15:45 |
| horizon | 60 minutes (Q-A0); to 15:40 for entries (Q-A1) | `distanceAt60mEm` and exitBy |
| minimum counts | 10 per group per period; 30 days per period (Q-A0) | user, 2026-12-04 |
| breach-rate difference | 0.15 | user, 2026-12-04 |
| Q-VA control | `openingRangeEm` median split | M002's strongest excursion predictor |
| bootstrap | M007 scheme, basic interval | earlier approved practice |

- Nothing else is computed. There is no k = 3, no other horizon, no other step grid and no threshold variant.
- **Effect of revision 1 on the SIGNAL rules:**
  - Q-A0 now has two measures, directional and adverse, each with the rule stated in §5.2. It previously had one.
  - Q-VA now uses a stratified, incremental test instead of a CONFIRMED versus NOT CONFIRMED difference.
  - The Q-A1 thresholds are unchanged.
  - The interpretation rules (momentum benchmark, confounding) do not change any threshold.

## 7. Look-ahead and data safeguards

- **Recorded times:** every swing, state and event carries its occurrence, confirmation and usable step. The script
  asserts at every use that the step is at or after the usable step.
- **Synthetic tests**, written first in Phase 2:
  - a swing appears only at L + 15;
  - an uncompleted bar never counts;
  - the tie rule holds, and an outside bar is not used;
  - alternation never rewrites an earlier step;
  - a gap blocks a swing but does not reset the structure;
  - a break only happens on a completed close;
  - BROKEN resolves only after a post-break high and low, into RECOVERY, REVERSAL or RANGE;
  - the VIX/ADD as-of and stale rules hold;
  - outcome bars start at T.
- An independent second implementation of the state replay is checked against the main one on the synthetic cases
  and, in Phase 4, at every observation step.
- The `d010` / `d012` read guard is reused: no file after 2026-11-24 is opened, and the dates read are reported.
- The inputs are bound by SHA-256: A024's four v3 runs, D015, the A025 and A026 results, and the script commit (a
  clean clone, `core.autocrlf=false`).
- **Scope:** no engine change and no backtest. One Python script, `scripts/m012-structure.py`, with its tests.

## 8. Phases (each approved separately)

1. **Design review** (this document).
2. **Implementation and tests:** the replay, the states, the events, VIX/ADD and the outcomes, all on synthetic data.
   No real data is read. Then an independent review.
3. **Q0 coverage report** (outcome-free) from a clean commit, for review. No parameter changes afterwards.
4. **One scoring** of Q-A0, Q-A1, Q-B and Q-VA from the same clean commit. The original result is kept unchanged.
   Analysis A027 follows.

## 9. Consistency checks of this design

- **10:00:** UNKNOWN at 10:00 on every day (§5.1) agrees with the principle in §1 (UNKNOWN is not forced away), with
  Q-A1's expected INSUFFICIENT EVIDENCE and with Q-A0, which keeps 10:00 among its steps.
- **States:** BROKEN is reachable only with a parent trend (UP, DOWN or COMPRESSION from a trend). It leaves only by
  the resolution rule. UNKNOWN (no current bar) is per step and does not erase swings, so the state machine has no
  dead end.
- **Timing:**
  - swings are usable at L + 15, breaks at L + 5 (the completed close), and VIX/ADD anchors at L + 5;
  - every value used at T is from at or before T;
  - outcomes use only bars labelled ≥ T.
- **Statistics:**
  - Q-A0 and Q-VA use the day as the unit with a block bootstrap. Q-A1 has at most one trade per day.
  - Q-B is descriptive.
  - Only the four SIGNAL rules in §5 can produce a SIGNAL. Everything else is labelled descriptive.
- **Phases:** Q0 reads stop times but no M/L labels, P&L or price outcomes. M/L labels are read only in Phase 4.
  No step changes a definition after data has been read.

## 10. Long-term direction (not authorized by M012)

- **Possible future architecture:** Market Structure → Trend State & Evolution → Dynamic VIX / ADD Confirmation →
  Entry Decision / Exit Risk Assessment.
  - It would be a reusable market-analysis module, not a filter attached to v3.
- **Separate validation of uses:** the module may inform both entries and exits, but each use is validated
  separately. Entry and exit would never change at the same time, so an improvement can be attributed.
- **Direction:** from "open when the score reaches the threshold" toward "open when market information is
  sufficient and conditions are reliable" (§1).
- This section records the direction only. It authorizes no implementation, candidate or engine change.

## 11. Not in M012

- No new strategy, candidate, score, veto or exit rule. No backtest, no P&L optimization, and no entry-time limit or
  search.
- No change to the pricing model, the engine, the raw data or the seal. No previous-day data.
- M010 stays DEFERRED. The A021/A022 protocol is unchanged.
- M and L never enter any state, measure or rule.
