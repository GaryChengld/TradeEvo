# M012 — Market Structure & Trend-based Risk Diagnosis

- **Status: CLOSED — NO SIGNAL** (user, 2026-12-04). A027 is APPROVED.
  - The structure code (`scripts/m012-structure.py`, `scripts/m012-structure-check.py`) is kept for descriptive
    analysis only.
  - v3 stays the official baseline. The closure starts no candidate, parameter search or rerun.
- Phase 4 (one scoring) was DONE (2026-12-04).
  - The scoring ran once from a clean clone of `9e07cf3`: `research/M012/score-9e07cf3.md` / `.json`, unedited.
  - No SIGNAL. Q-A0-C, Q-A0-A, Q-VA-C and Q-VA-A are WEAK; Q-A1 is INSUFFICIENT EVIDENCE.
  - Momentum: by the pre-specified comparison, structure could not be distinguished from 30-minute momentum.
  - Analysis: [A027](../analyses/A027-m012-market-structure.md).
- Phase 3 (Q0 coverage) was COMPLETE and accepted by the user, and Phase 4 was approved separately (2026-12-04).
  - The design (revision 2, `b693389`) was approved by the user on 2026-12-04, together with Phase 2.
  - Phase 2 was accepted by the user, and Phase 3 ran once at `9c0951b` (§13).
  - **Q-A1 is INSUFFICIENT EVIDENCE** at the original thresholds: Q0's coverage leaves at most 2 entries per
    alignment group per period.
  - Q-B keeps all 34 stops in its coverage record. 19 are UNKNOWN at the stop, so only 15 can be described by a known
    structure.
  - Up to Phase 3, no outcome, P&L or M/L label had been read. Outcomes were read only in the one Phase 4 scoring.
    There is no strategy change or backtest.
  - Implementation notes and clarifications are in §12, and the Q0 record is in §13.
- Revision 2 was a DRAFT for review. The direction and main design were approved in principle at revision 1
  (`f68b63b`).
- **Phases, each approved separately:**
  1. design review (this document);
  2. implementation and synthetic-data tests;
  3. the coverage check (Q0);
  4. one scoring, then A027.
- **From: the user, 2026-12-04, after A026.** Study real market structure and continuing trends instead of
  single-point indicators or fixed-window price changes:
  - swing highs and lows (HH, HL, LH, LL);
  - trend persistence and structural breaks;
  - trend weakening and transition;
  - dynamic VIX and ADD confirmation.

  SPX price structure is primary. VIX and ADD are tested separately, for their incremental value only.
- **Decisions (user, 2026-12-04, revisions 1 and 2):**
  - 10:00 coverage: option (a). UNKNOWN is accepted and not worked around.
  - Only the same day's completed candles; there is no previous-day data.
  - k = 2 only: no parameter comparison and no window search.
  - Q0, Q-A0, Q-A1, Q-B and Q-VA are kept.
  - Q-A0 has two measures: directional continuation C and adverse asymmetry A.
  - Q-VA is a stratified comparison.
  - Q-B is descriptive only.
  - The structure definition is not adjusted to keep v3's early-morning trade frequency.
  - Thresholds: at least 10 per group per period, at least 30 days per period for Q-A0, and a breach-rate
    difference of at least 0.15. **These are minimum screening standards for exploration. They do not mean
    statistical significance or independent confirmation.**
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

**Research goals.** M012 answers four questions. It does not design a trading strategy.

| Goal | Question | Where |
|---|---|---|
| 1 | Does market structure describe trends with some persistence? | Q-A0 (C and A); Q0 for when structure forms |
| 2 | Does it give more useful information than a simple fixed-window price change? | Q-A0's comparison with 30-minute momentum (§5.2) |
| 3 | Could it help to recognize counter-trend entries and continuing adverse moves while a position is held? | Q-A1 (entries), Q-B (stops, descriptive) |
| 4 | Do dynamic VIX and ADD changes add to the SPX price structure? | Q-VA |

## 1. Entry timing: the principle, and how M012 differs from E005 / A007

**The objective is not later entries, but more reliable entries.** The entry-time distribution is a result of a
better strategy, not a target to optimize.

- v3 enters at the first step whose score reaches the threshold. That is the first qualifying opportunity, not
  necessarily one with enough market information behind it. **59 of its 111 entries are at 10:00. That
  concentration is not taken as an advantage, and future strategies need not keep it.**
- The user's hypothesis, from trading experience: between 11:00 and 12:00, structure, trend, VIX and ADD have had
  more time to form, so more reliable opportunities may exist then.
  - M012 treats this as a hypothesis to examine, not an assumption. **It does not presume that later entries are
    better.**
  - 11:00–12:00 is not a trading-time target.
- **Principles for any later candidate** (recorded here; M012 itself builds none):
  - The earliest entry time is not changed. No fixed entry-time limit is added, and the entry clock is not
    optimized.
  - The structure confirmation standard is not lowered to keep v3's early-morning trade frequency.
  - The 10:00 UNKNOWN is not forced away. When the market has not given enough information, a strategy may wait.
  - If better market analysis moves entries naturally into 11:00–12:00, that is acceptable. Its reliability and
    economic value must still be judged on actual results.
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
   - M002's fixed-window facts appear only as comparison benchmarks in Q-A0 and Q-VA. They are not M012 features.

## 3. Market structure: definitions (fixed before any data is read)

### 3.1 Bars and time

- **Bars:** SPX 5-minute candles from `market_data.spx.candles_5m`, the same bars the engine keeps. A bar is
  *valid* under `DiagnosticFacts.validBar` (finite, positive high, low and close, low ≤ close ≤ high).
- **Labels and visibility:** a label L is the bar's start (D015). The bar covers [L, L + 5 min) and **becomes
  visible at the step T = L + 5 min**. At a step T only bars with L ≤ T − 5 min are used. The *latest bar* at T is
  the one labelled T − 5.
- **Replay:** the structure is replayed step by step from the first bar of each day. Everything resets at the start
  of a day.
  - Each step's state is computed only from what is visible at that step.
  - Observation steps (Q0, Q-A0) read the replayed state and never change it.

### 3.2 Swing points (k = 2)

- **Swing high at bar i:** its high is strictly above the highs of the two bars before it, and at least the highs
  of the two bars after it. **Swing low:** the mirror image on the lows.
- **Three times are stored for every swing:**
  - **occurrence** = L_i. The extreme happened within [L_i, L_i + 5).
  - **confirmation** = the step at which bar i + 2 becomes visible, which is L_i + 15 min.
  - **usable** = the confirmation step. A swing enters the structure only at steps T ≥ L_i + 15 min.
- **Equal extremes inside the window:** strict on the left and not strict on the right, so the first of two equal
  highs (or lows) is the swing.
- **A bar that is both a swing high and a swing low** (an outside bar against all four neighbours) is **not used as
  a swing**. The order of the two extremes inside the bar is unknowable. Q0 counts it as "ambiguous outside bar".
  - It follows that at most one swing is confirmed at any step. Each bar's swing confirms at its own step, and an
    outside bar gives none.
- **Missing or invalid bars:** a swing is confirmed only if all five bars i − 2 … i + 2 are present and valid.
  Missing labels inside the session count as missing.
  - A gap does not reset the structure. What a gap does at the current step is set out in §3.5, step 1.
  - No gap-length reset is defined, because it would add a parameter. Q0 reports gap lengths.
- **Why k = 2:** it is the smallest symmetric window that rejects a single-bar spike (D001/D009-type data issues) and
  keeps the confirmation lag at 15 minutes. It is fixed by this argument, not by data.

### 3.3 Retained swings and alternation

- The structure keeps a **retained swing sequence** that alternates between highs and lows.
- **A confirmed swing is handled in one of three ways:**
  - **NEW:** its type differs from the last retained swing. It is appended.
  - **REPLACEMENT:** its type equals that of the last retained swing and it is more extreme (a higher high or a
    lower low). It replaces that swing.
  - **DISCARDED:** its type equals that of the last retained swing and it is not more extreme (including equal). It
    is ignored. **A discarded swing gets no label, causes no event and changes nothing.**
- **Labels:** a NEW or REPLACEMENT swing is labelled against the previous retained swing of the same type:
  - HH, LH or EQ for a high;
  - HL, LL or EQ for a low;
  - EQ means exact price equality, with no tolerance band.

  A replacement is relabelled against the swing before the one it replaced.
- **Earlier steps are never rewritten.** Every step's record is as-of that step.

### 3.4 Internal state, output state, base class

- **The internal record of a day** is reset at the start of each day and updated only by §3.5. It holds:
  - the retained swings;
  - the **internal state**: FORMING, UP, DOWN, RANGE-EXPANSION, RANGE-COMPRESSION, RANGE-EQUAL or BROKEN;
  - the **parent trend** p ∈ {up, down, none}, which drives the protecting swing and breaks;
  - the **last trend** ∈ {up, down, none}, the direction of the most recent UP or DOWN state that day. It is used
    only to name events;
  - the **protecting swing**;
  - the **break record** (while BROKEN) and the **last break record** (after resolution);
  - the **trend age**;
  - the **state entry step**.
- **The output state at step T** is what every question reads:
  - **UNKNOWN (no current bar)** if the latest bar is missing or invalid;
  - otherwise **UNKNOWN (insufficient swings)** if the internal state is FORMING;
  - otherwise the internal state.

  The output state never changes the internal record. Example: UP → BROKEN → (latest bar missing: output UNKNOWN,
  internal still BROKEN with its parent trend, break record and protecting-swing history) → data back: output
  BROKEN.
- **Base class** from the last two retained highs and the last two retained lows. With fewer than two of either it
  is FORMING.

  | Last high | Last low | Base class |
  |---|---|---|
  | HH | HL | UP |
  | LH | LL | DOWN |
  | HH | LL | RANGE-EXPANSION |
  | LH | HL | RANGE-COMPRESSION |
  | EQ on either side | | RANGE-EQUAL |

- **Parent trend p:**
  - UP sets p = up, and DOWN sets p = down;
  - RANGE-COMPRESSION keeps p;
  - RANGE-EXPANSION, RANGE-EQUAL and FORMING set p = none;
  - BROKEN keeps the p it broke from until resolution. At resolution p is set by the new base class.
- **Protecting swing:**
  - with p = up, the latest retained swing low; with p = down, the latest retained swing high;
  - with p = none, or while BROKEN, there is none;
  - after a resolution it is the latest retained swing of the new state.

### 3.5 Transitions (in this order at each step T)

1. **No current bar.** If the latest bar is missing or invalid, the output is UNKNOWN (no current bar) and the step
   ends. The internal record is unchanged.
   - No swing can be confirmed at this step, because its confirming bar is the missing one.
   - No close is checked.
2. **Break check, against the protection carried from the previous step.** It applies if the internal state is UP,
   DOWN, or RANGE-COMPRESSION with p ≠ none:
   - with p = up, the latest bar **closes** below the protecting swing low;
   - with p = down, it closes above the protecting swing high.

   If so, the internal state becomes **BROKEN** in the break direction. The break record stores:
   - the break bar and step;
   - the direction;
   - the broken swing;
   - the parent trend.

   **Why the break is checked before new swings.** The latest bar is also the confirming bar of any swing confirmed
   at T.
   - If the new swing were applied first, it could relabel the structure and clear p. For example, an LL confirmed
     in UP gives RANGE-EXPANSION with p = none. A close through the old protecting low by that same bar would then
     be missed.
   - A break is defined against the protection in force before this step, whatever the new swing is.
     - A NEW swing low's confirming bar never closes below that swing's low. So when a NEW low is confirmed together
       with a break, the new low is itself an LL. (Mirrored for a high in a down-trend.)
     - A REPLACEMENT low can lie below the old protecting low while the confirming bar closes between the two. The
       break still stands, because the protecting low in force was closed through. Applying the replacement first
       would have hidden that break.
3. **Apply the swing confirmed at T, if any** (§3.3: NEW, REPLACEMENT or DISCARDED; at most one per step).
   - **DISCARDED:** nothing changes.
   - **If the internal state is BROKEN** (including a break found in step 2 of this step): it stays BROKEN until the
     **retained** swings include at least one high and one low whose **occurrence is after the break bar**.
     - A REPLACEMENT counts if its own occurrence is after the break bar. Discarded swings never count. The rule uses
       retained swings because they are the sequence that defines the base class.
     - When met, the state resolves to the base class (§3.6 names the event).
   - **Otherwise:** the internal state becomes the base class.
4. **Events and counters** are set from the change of the internal state at this step (§3.6).

**Reachable changes in one step.** At most one swing is applied per step, and it changes either the last high or the
last low.
- From UP (HH, HL), one step can lead to RANGE-COMPRESSION (a new LH), RANGE-EXPANSION (a new LL with no close
  break), RANGE-EQUAL or BROKEN. **UP cannot become DOWN in one step**, and DOWN cannot become UP.
- A reversal therefore always passes through a RANGE state or BROKEN, and §3.6 records its path.

**Stale swings.** A swing stops influencing the state in four ways:
- (a) Only the last two retained highs and the last two retained lows enter the base class.
- (b) A protecting swing that was closed through never protects again. After a break, protection comes only from
  the state reached at resolution.
- (c) A pre-break swing can still be the reference against which the first post-break swing is labelled. A new low
  below a broken HL is LL, which is how the break shows in the labels.
- (d) Swings never carry over to another day. There is no age-based expiry, since that would be a parameter.

### 3.6 Events and reset rules

| Event | When (at the step of the internal change) |
|---|---|
| FORMATION | UP or DOWN is entered and the day has no last trend yet |
| CONTINUATION | the state stays UP or DOWN and a **NEW** retained swing with an agreeing label is added (HH or HL in UP, LH or LL in DOWN) |
| WEAKENING | UP or DOWN changes to RANGE-COMPRESSION (p kept) |
| RANGE ENTRY | UP or DOWN changes to RANGE-EXPANSION or RANGE-EQUAL (p cleared), or BROKEN resolves to a RANGE state |
| BREAK | the state becomes BROKEN (§3.5 step 2) |
| RECOVERY | UP or DOWN is entered in the **same** direction as the last trend, after the day had left it (via weakening, range or break) |
| REVERSAL | UP or DOWN is entered in the **opposite** direction to the last trend (via weakening, range or break) |

- Every event is stored with its step, its path (via weakening, range or break) and the swing or bar that caused it.
- A REPLACEMENT that leaves the state unchanged causes no event. One that changes the base class causes the event
  of that change.
- **Reset rules:**
  - **Trend age:** set to 0 when UP or DOWN is entered (FORMATION, RECOVERY, REVERSAL). It increases by 1 with each
    CONTINUATION. Replacements and discarded swings do not change it. Outside UP and DOWN it is undefined.
  - **State duration:** minutes since the state entry step. It resets on every internal state change, including
    entering and leaving BROKEN. Steps whose output is UNKNOWN (no current bar) do not reset it; time keeps running.
  - **Break record:** created at BREAK and unchanged while BROKEN, including across missing bars. At resolution it
    becomes the **last break record**, which is kept for the rest of the day or until a newer break.
  - **Last trend:** set whenever UP or DOWN is entered. It is never cleared within the day.
  - **Parent trend and protecting swing:** as in §3.4.
  - **Day boundary:** everything resets.
- The first version needs no richer trend model. These definitions keep the states consistent for later research.

### 3.7 Alignment with a credit spread's side

For a position or a hypothetical side, the short strike is above SPX for a bear call (CALL) and below it for a bull
put (PUT). Alignment uses the output state.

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
  - **current leg:** from the anchor of the last retained swing to T: the net change, and the path efficiency;
    - path efficiency = |net| / sum of |changes| between consecutive as-of values on the 5-minute grid, between 0
      and 1;
    - it is UNKNOWN if any grid value in the leg is UNKNOWN, and when there is no change (0 / 0);
  - **completed legs:** the net change and efficiency between consecutive retained swings, stored per swing;
  - **since the last state change:** from the state entry step to T.
- **Confirmation** (one rule, on the current-leg net changes):
  - **CONFIRMED:** both strictly in the trend's direction. For UP or a break up, the VIX change < 0 and the ADD
    change > 0. For DOWN or a break down, the reverse.
  - **NONE:** both strictly against it.
  - **CONFLICT:** every other case with both values known. That includes one for and one against, and **any change of
    exactly 0**.
  - **UNKNOWN:** either value UNKNOWN.
  - NOT CONFIRMED = NONE or CONFLICT.
- **Relation to M002:** M002's fixed-window facts (`vixChange30mPct`, `addChange15m`) are computed on the same steps,
  as a **benchmark** next to the anchored measures (§5.5).
- **Not presumed:** dynamic measures are not assumed to beat levels. The VIX level and the ADD level are reported
  alongside. No composite score is built.

## 5. Questions: primary, descriptive and SIGNAL rules

| | Question | Kind | SIGNAL tests |
|---|---|---|---|
| Q0 | coverage and information availability | information check, outcome-free | none |
| Q-A0 | structure persistence (market level) | **primary** | 2: Q-A0-C, Q-A0-A |
| Q-A1 | entry quality at v3's entries | **primary** (with mandatory confounding report) | 1: AGAINST vs WITH breach |
| Q-B | exit risk at v3's stop times | descriptive only | none |
| Q-VA | incremental value of VIX/ADD | **primary, after Q-A0** | 2: Q-VA-C, Q-VA-A |

- **Five SIGNAL tests in total, all fixed here** (§6.3 discusses chance findings).
- Every other number is descriptive or an interpretation reading with a fixed rule. None can produce a SIGNAL.
- **Answers:** SIGNAL, WEAK, NONE or INSUFFICIENT EVIDENCE. INSUFFICIENT EVIDENCE is recorded whenever a minimum
  count is not met, with no lowering of standards and no forced candidate.
- **A SIGNAL does not authorize a candidate.** It only allows a later proposal of one candidate design for the
  user's approval. M012 builds no strategy.

### 5.1 Q0 — coverage (Phase 3; outcome-free)

**Inputs:**
- the candles;
- `other_indexes_history`;
- a **pre-extracted file** of v3's base-cell entries (date, entry time, side) and its 34 stops (date, entry time,
  side, stop time).
  - It is written by a separate extraction step from A024's run. The file holds no strike, P&L, M/L label, exit
    fill, price-path measure or any other field.
  - Q0 reads only this file, and its SHA-256 is recorded.

**Q0 never reads:** P&L, M/L labels, future price-path measures, or any bar after the step being described.

**Independent check:** the second state-replay implementation (§7) runs on every step of every day in Q0. Any
mismatch stops Q0.

**Reported by period** (development, reference, combined):
1. the share of each output state (and of UNKNOWN by reason) at **every 5-minute step from 09:35 to 15:45**. The
   steps 10:00, 10:30, 11:00, 11:30 and 12:00 are highlighted, and all steps are kept;
2. the distribution of each day's first known state step;
3. the distribution of each day's first UP or DOWN step;
4. the output state at v3's 111 entries and at its 34 stop steps (state only);
5. the UNKNOWN reasons:
   - insufficient swings;
   - no current bar;
   - a swing blocked by a gap;
   - an ambiguous outside bar;
   - a missing or invalid day;
6. the coverage of VIX/ADD anchors (missing or stale);
7. gap lengths;
8. the counts of events by type.

**Purpose:** to see how long structure takes to form and whether information grows through the session. **It is not
a search for an entry time, and no parameter (k or any other) is changed after Q0.**

**Expected from the definition:**
- At 10:00 the visible bars are 09:30–09:55. Only 09:40 and 09:45 can be swings, so there cannot be two highs and two
  lows. The output is therefore UNKNOWN at 10:00 on every day. The theoretical earliest known state is 10:15, and
  10:20 on days without the 09:30 bar (corrected after Q0; erratum E1 in §12).
- This is accepted (option a). It is not a failure of the study.

### 5.2 Q-A0 — structure persistence (market level; primary)

- **Sample:** every valid day of the opened 146, independent of v3's entries, sides and trades. The days are the
  common valid dates, with D015's data errors excluded.
- **Observation steps (fixed):** 10:00, 10:30, 11:00, …, 14:30 (ten steps).
  - **Horizon H = 60 minutes at every step.** The outcome bars are labelled T … T + 55, all after T.
  - 14:30 + 60 = 15:30 ≤ 15:45, so every step has the same full horizon. Later steps are not favoured by less
    remaining time.
- **Units and normalization (once):**
  - EM60 = `emDay` × √(60/390) (the engine's `emDay` from the VIX open; M004's unit argument);
  - P_T = the close of the latest bar.
  - Every price distance below is in index points divided once by EM60.
  - The momentum benchmark uses only a **sign**, so nothing is normalized twice.
- **Exclusions:** a step without `emDay` or P_T, or with any missing or invalid outcome bar, is excluded and counted.
  Nothing is imputed.
- **Direction d at T:** +1 for UP and −1 for DOWN. For BROKEN, d = the break direction, reported separately. RANGE
  and UNKNOWN steps have no d.
- **Q-A0-C, directional continuation:**
  - C = d × (close of the bar labelled T + 55 − P_T) / EM60;
  - C > 0 means the trend continued; C < 0 means it reverted.
- **Q-A0-A, adverse asymmetry:**
  - X_trend = max(0, max over the horizon bars of d × (extreme − P_T)) / EM60. The extreme is the high for d = +1
    and the low for d = −1.
  - X_counter = max(0, max over the horizon bars of −d × (opposite extreme − P_T)) / EM60.
  - Both are floored at 0.
  - A = X_trend − X_counter.
  - X_trend is the adverse excursion that a spread sold AGAINST the trend would face, and X_counter the one a spread
    sold WITH it would face.
- **Magnitude by state (descriptive):** the two-sided excursion max(X_up, X_down) for UP, DOWN, each RANGE sub-type,
  BROKEN and UNKNOWN.
- **Day value:** each day's value is the mean of C (or A) over its eligible UP and DOWN steps. A day is eligible if it
  has at least one.
- **SIGNAL (each of Q-A0-C and Q-A0-A; thresholds as approved):**
  - the mean daily value has the same sign in development and reference;
  - the combined 95 % interval (§6) excludes 0;
  - at least 30 eligible days in each period.

  The sign is reported either way (persistence or reversion). Otherwise WEAK (same sign, interval includes 0), NONE
  (signs differ) or INSUFFICIENT EVIDENCE (fewer than 30 eligible days).
- **Interpretation readings (fixed rules; no new SIGNAL):**
  - **By direction:** C and A are reported separately for UP steps and for DOWN steps, by period. If the UP and DOWN
    means have opposite signs in either period, the result is read as "driven by one side".
  - **Against 30-minute momentum:** d_mom = the sign of M002's `spxChange30mEm`, on the same steps with the same
    60-minute horizon, gives C_mom and A_mom.
    - A step where `spxChange30mEm` is missing or 0 has no d_mom and is excluded from this comparison only, and
      counted.
    - The day-level paired differences **C − C_mom** and **A − A_mom** are reported with their intervals.
    - **"Beyond momentum"** if a difference has the same sign in both periods and its combined interval excludes 0.
      Otherwise "not distinguishable from 30-minute momentum".
  - **Breaks:** BROKEN steps get C and A with d = the break direction. They are reported separately and not pooled.
- **Three different conclusions, never merged:**
  1. **Structure is related to future price movement:** a SIGNAL on Q-A0-C or Q-A0-A.
  2. **Structure is better than simple 30-minute momentum:** the "beyond momentum" reading. A SIGNAL without it does
     not show this.
  3. **Structure has economic value for trading:** **not tested by Q-A0.** Q-A1's simulated P&L is descriptive.
     Only a later candidate, evaluated under the A021/A022 protocol, could show it.
- **Per-step report:** every one of the ten steps is shown, with counts, state shares, C, A, C − C_mom and A − A_mom
  by period. 11:00–12:00 may be discussed. No step or window is selected, and no per-step SIGNAL is computed.

### 5.3 Q-A1 — entry quality at v3's entries (primary, with confounding report)

- **Sample:** v3's 111 base-cell entries (49 CALL, 62 PUT; at most one per day). The other cells have the same
  entries.
- **Groups:** WITH, AGAINST, RANGE-EXPANSION, RANGE-COMPRESSION, RANGE-EQUAL, BROKEN-TOWARD, BROKEN-AWAY, UNKNOWN
  (by reason). The trend age is reported within WITH and AGAINST.
- **Outcomes (price path).** Each is computed by the script from the candles, with its coverage rule:
  - **breach** (primary), using bars labelled from the entry step to 15:40:
    - TRUE if any present, valid bar reaches the short strike;
    - FALSE only if every bar in that range is present and valid and none reaches it;
    - otherwise **UNRESOLVED**, which is excluded from the rate and counted per group;
  - **maximum adverse excursion** toward the short strike / `emDay`, and the **share of the initial cushion used**
    (adverse excursion / initial distance). Both need every bar in the range, or they are missing and counted;
  - **short-strike distance at 60 minutes** / `emDay`, from the close of the bar labelled entry + 55:
    - missing if entry + 60 minutes is after 15:45 (entries after 14:45) or that bar is missing or invalid, and
      counted;
    - it uses the engine's `distanceAt60mEm` definition. Disagreements with the trade's field are reported as a
      consistency check.
- **Covariates reported per group (possible confounders):**
  - the entry step and the minutes left to 15:45;
  - the initial short-strike distance / `emDay`;
  - the VIX level and `openingRangeEm` (M002's strongest excursion predictor), with a median split per period from
    the entries' own known values;
  - the side.
- **Auxiliary economics:** v3's simulated net P&L per group in the four cells (A024's runs), descriptive.
- **SIGNAL (thresholds as approved):**
  - AGAINST has a higher breach rate than WITH in both periods;
  - the difference is at least 0.15 over the combined sample;
  - each of AGAINST and WITH has at least 10 resolved entries per period.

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

- **Purpose:** to describe how structure information known at v3's stop times relates to the later price path. **No
  correspondence is assumed in advance.**
- **Sample:** the 34 base-cell stops (A024's run). The distinct stop events of the other three cells are reported
  once each.
- **At each stop step T_s, using only what was known then:**
  - the output state and alignment at T_s, and at entry;
  - the sequence of internal state changes and events during the holding period, with steps;
  - the last break record: its step, its direction relative to the position, and the minutes before T_s;
  - the swings retained since entry: their labels (HL, LH etc.), and whether a counter-swing has formed since entry
    (for a CALL an LH, for a PUT an HL);
  - **persistence of the adverse move:**
    - the number of consecutive completed bars closing toward the strike up to T_s;
    - the path efficiency of SPX from entry to T_s (|net| / sum of |bar-to-bar changes|);
    - the distance moved toward the strike since entry / `emDay`;
  - VIX and ADD: the current-leg and since-entry changes, their efficiencies and the confirmation state (§4).
- **Descriptive categories**, from known information only:
  - **AGAINST at T_s:** the structure trends toward the strike;
  - **WITH at T_s while price moved toward the strike:** the move toward the strike runs against the prevailing
    structure;
  - **BROKEN-TOWARD**;
  - **counter-swing formed since entry.** An LH (CALL) or an HL (PUT) **may indicate** that the move toward the
    strike paused. It does not show that the rally or pullback has ended;
  - **RECOVERY or REVERSAL during the holding period**;
  - the RANGE sub-types;
  - UNKNOWN.
- **Outcome labels** (read only in Phase 4; after the fact; A025's definitions):
  - **M:** after the stop, the short strike was not touched again that day, and the settlement proxy ended out of
    the money;
  - **L:** the short strike was touched after the stop.

  They describe the later price path only. M is **not** defined as a temporary adverse move and L **not** as a
  persistent adverse trend.
- **Report:** a table per stop, and the L share by category with a Fisher exact p-value as a description.
  - **No SIGNAL. No exit rule is proposed.**
  - The few dates with E020's largest losses are not used to design any condition.
  - X1, the stop multiple and the touch distance are not retested.

### 5.5 Q-VA — incremental value of VIX/ADD (primary; after Q-A0)

- **Rows:** Q-A0's UP and DOWN steps (same steps, same 60-minute horizon, same C and A).
- **Question:** under the fixed controls below, is the VIX/ADD confirmation state (§4) associated with C or A?
- **Strata (fixed):** state (UP, DOWN) × `openingRangeEm` at or below / above its median within the period. The
  median is taken over the eligible steps' own known values, not over outcomes.
- **Day statistic:**
  1. For each day and stratum that has both CONFIRMED and NOT CONFIRMED steps, take the difference of their means.
     UNKNOWN steps are excluded and counted.
  2. The day value is the mean of these differences over the strata present that day, each with equal weight.
  3. A day with no such stratum is not eligible.
- **Counting:** minimum counts are **distinct trading days**. A day that appears in several strata counts once.
  - An eligible day has both groups (CONFIRMED and NOT CONFIRMED) in at least one stratum. That makes the approved
    minimum of 10 per group per period a minimum of 10 eligible distinct days per period.
- **SIGNAL, one rule each for Q-VA-C and Q-VA-A, both always reported:**
  - the mean day value has the same sign in development and reference;
  - the combined 95 % interval (§6) excludes 0;
  - at least 10 eligible distinct days in each period.

  Otherwise WEAK (same sign, interval includes 0), NONE (signs differ) or INSUFFICIENT EVIDENCE (fewer than 10 days).
  **Neither measure is chosen after the results.**
- **Benchmarks, reported beside it:**
  - the same stratified statistic with M002's fixed-window signs (`vixChange30mPct`, `addChange15m`), classified by
    the same strict-sign rule, in place of the anchored ones;
  - the VIX and ADD levels by group.
- **Scope of the conclusion:**
  - A Q-VA SIGNAL means only that, under these controls, dynamic VIX/ADD confirmation is **conditionally
    associated** with the outcome.
  - Comparing it with the fixed-window version does **not** prove information independent of those indicators.
  - No complex model, combination into a score, or parameter search is used to go further.

## 6. Statistical conventions

### 6.1 Units, ordering and missing data

- **Unit of analysis:** the trading day for Q-A0 and Q-VA. Steps within a day are never treated as independent.
  Q-A1 has at most one trade per day.
- **Eligible days:**
  - A day is eligible for a statistic if it has at least one eligible observation for it.
  - Ineligible, missing or closed days are dropped. Nothing is imputed, and the drops are counted.
- **Bootstrap:** M007's 5-day circular block bootstrap (B = 20000, seed 20261203, basic 95 % interval; descriptive).
  - The blocks run over the **eligible days in calendar order**, so neighbouring trading days stay together and gaps
    are skipped. Blocks wrap from the last eligible day to the first.
  - Periods are resampled separately for the per-period intervals, and over the combined ordered sequence for the
    combined interval.
- **Q-A1 and Q-B:** counts and rates with descriptive Fisher exact p-values. There is no bootstrap.

### 6.2 Degrees of freedom (complete list)

| Choice | Value | Fixed by |
|---|---|---|
| bar size | 5 minutes | the data |
| swing window k | 2 | §3.2 |
| tie, outside-bar, gap and alternation rules | §3.2, §3.3 | stated before data |
| break trigger and step order | close through the protecting swing, checked before new swings | §3.5 |
| VIX/ADD staleness / anchor tolerance | 10 / 5 minutes | the engine's existing settings |
| confirmation zero rule | 0 is CONFLICT | §4 |
| Q-A0 steps | 10:00–14:30 every 30 minutes | equal 60-minute horizon inside 15:45 |
| horizon | 60 minutes (Q-A0, Q-VA); to 15:40 for breach (Q-A1) | `distanceAt60mEm` and exitBy |
| minimum counts | 10 per group per period (Q-A1; for Q-VA as 10 eligible distinct days); 30 eligible days per period (Q-A0) | user, 2026-12-04 |
| breach-rate difference | 0.15 | user, 2026-12-04 |
| Q-VA strata | state × `openingRangeEm` median | M002's strongest excursion predictor |
| bootstrap | M007 scheme, basic interval | earlier approved practice |

- Nothing else is computed. There is no other k, horizon, step grid or threshold variant.
- **Changes in revision 2 that touch the SIGNAL rules:**
  - Q-VA now has two stated tests (C and A), each always reported. Its day statistic is defined, and its minimum
    (still 10) counts distinct days, so a day in several strata counts once.
  - All thresholds are unchanged: Q-A0, Q-A1 and Q-VA. Q-B stays descriptive only.
  - The momentum and one-side readings are interpretation rules, not SIGNAL tests.

### 6.3 Multiple tests and chance findings

- There are five SIGNAL tests (Q-A0-C, Q-A0-A, Q-A1, Q-VA-C, Q-VA-A), plus many descriptive tables.
- Suppose structure had no effect, each test still had a 2.5–5 % chance of a SIGNAL by accident, and the tests were
  independent. Then at least one accidental SIGNAL among five would have a chance of about 12–23 % (1 − 0.975⁵ to
  1 − 0.95⁵). The tests share data, so this is only an order of magnitude. Among the
  descriptive tables, some striking patterns are expected by chance.
- **A SIGNAL is an exploratory screen on opened data, not independent validation.** It does not authorize a
  candidate. Any candidate would need its own design, approval and the A021/A022 protocol on prospective data.

## 7. Look-ahead and data safeguards

- **Recorded times:** every swing, state, event and break carries its occurrence, confirmation and usable step. The
  script asserts at every use that the step is at or after the usable step.
- **Synthetic tests** (written first in Phase 2), one or more each:
  - a swing appears only at L + 15, and an uncompleted bar never counts;
  - the tie rule holds; an outside bar is not used; a gap blocks a swing but does not reset the structure;
  - NEW, REPLACEMENT and DISCARDED handling. **A discarded swing changes no label, trend age or event. A replacement
    that keeps the state adds no CONTINUATION and no age;**
  - **internal and output state:** UP → BROKEN → missing bar (output UNKNOWN, internal BROKEN; parent trend, break
    record and resolution progress kept) → data back (output BROKEN);
  - **break before swings:** an LL confirmed at the same step as its confirming bar closes below the old HL gives
    BROKEN, not RANGE-EXPANSION. A replacement low below the old HL, with the confirming bar closing between the
    two, also gives BROKEN;
  - BROKEN resolves only with a retained post-break high and low. A replacement counts only if its own occurrence is
    after the break bar. The result is RECOVERY, REVERSAL or RANGE ENTRY;
  - **reversal without a break:** UP → RANGE-COMPRESSION (WEAKENING) → DOWN is recorded as REVERSAL via weakening.
    UP never becomes DOWN in one step;
  - reset rules: trend age, state duration (not reset by output UNKNOWN), break record and last break record, last
    trend, day boundary;
  - VIX/ADD: the as-of and stale rules, the anchor tolerance, and the confirmation classes including a change of 0;
  - outcomes: the bars start at T, X is floored at 0, there is a single EM normalization, and breach can be
    UNRESOLVED;
  - the bootstrap order over eligible days.
- **Independent second replay:** a separate, minimal implementation of §3. It is compared with the main one on every
  synthetic case (Phase 2), on every step of every day (Phase 3, Q0) and at every observation step (Phase 4). Any
  mismatch stops the phase.
- **Read guard:** the `d010` / `d012` guard is reused. No file after 2026-11-24 is opened, and the dates read are
  reported.
- **Input binding:** by SHA-256 — A024's four v3 runs, D015, the A025 and A026 results, the pre-extracted Q0 file and
  the script commit (a clean clone, `core.autocrlf=false`).
- **Scope:** no engine change and no backtest. One Python script, `scripts/m012-structure.py`, with its tests.

## 8. Phases (each approved separately)

1. **Design review** (this document).
2. **Implementation and synthetic-data tests:** the replay, the states, events, VIX/ADD, the outcomes, the second
   replay and the extraction step. No real data is read. Then an independent review.
3. **Q0 coverage report** (outcome-free) from a clean commit, with the second-replay check on every step. Then a
   review. No parameter or definition changes afterwards.
4. **One scoring** of Q-A0, Q-A1, Q-B and Q-VA from the same clean commit. M/L labels and P&L are read only here. The
   original result is kept unchanged. Analysis A027 follows.

## 9. Consistency checks of this design

- **10:00:** the output is UNKNOWN at 10:00 on every day (§5.1). This agrees with:
  - the principle in §1 (UNKNOWN is not forced away);
  - Q-A1's expected INSUFFICIENT EVIDENCE;
  - Q-A0, which keeps 10:00 among its steps.
- **State model:**
  - Every internal state has an exit. FORMING leaves with two highs and two lows; BROKEN leaves by resolution.
  - The output UNKNOWN (no current bar) never touches the internal record.
  - UP and DOWN cannot switch in one step, and every reversal is named with its path.
  - The break is checked before new swings, so no break of the old structure is skipped.
- **Timing:**
  - swings are usable at L + 15, breaks at L + 5 (the completed close), and VIX/ADD anchors at L + 5;
  - every value used at T is from at or before T;
  - outcome bars are labelled ≥ T.
- **Statistics:**
  - Q-A0 and Q-VA use the distinct trading day as the unit, with an ordered block bootstrap over eligible days. Their
    minimums (30 and 10 days) count distinct days.
  - Q-A1 has at most one trade per day, with UNRESOLVED and missing outcomes excluded and counted.
  - Q-B is descriptive.
  - Exactly five SIGNAL tests exist (§5). Everything else is descriptive or a fixed interpretation reading.
- **Units:** C, A, X and the excursions are points / EM60. Q-A1 uses points / `emDay`, the same as
  `distanceAt60mEm`. Momentum enters only as a sign.
- **Phases:**
  - Q0 reads only the pre-extracted entry and stop times and sides. It reads no strikes, P&L, M/L labels or future
    path measures.
  - M/L labels and P&L are read only in Phase 4.
  - No definition changes after data has been read.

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

- No new strategy, candidate, score, veto or exit rule. No backtest, no P&L optimization, and no entry-time limit,
  clock optimization or search.
- No change to the pricing model, the engine, the raw data or the seal. No previous-day data.
- M010 stays DEFERRED. The A021/A022 protocol is unchanged.
- M and L never enter any state, measure or rule.

## 12. Phase 2: implementation notes (2026-12-04)

**Files**
- `scripts/m012-structure.py`: the main implementation. Its subcommands:
  - `extract`: the Q0 input file;
  - `q0`: Phase 3;
  - `score`: Phase 4.
- `scripts/m012-structure-check.py`: the independent second replay.
  - It was written by a separate agent from §3 alone, without seeing the main code, and uses the standard library
    only.
  - It is compared field by field with the main replay on every step:
    - the output, reason, internal state, parent and break direction;
    - the trend age and events;
    - the swing check, the swing confirmed at the step, the last retained swing and the protecting price;
    - the state entry step, the break record and the changes made at the step.
- `scripts/test_m012_structure.py` and `scripts/test_m012_structure_check.py`: synthetic-data tests only.

**User's checks (Phase 2 approval)**
- **First swings:** the first swing of each type gets no label (no HH, HL, LH or LL). The state stays UNKNOWN
  (insufficient swings) until two highs and two lows are retained.
- **Missing latest bar:** the output is UNKNOWN (no current bar), and the internal record is untouched. Tested with
  UP → BROKEN → missing bar → BROKEN.
- **As-of records:** each step's record is a copy. Later replacements never rewrite earlier steps. This is tested,
  together with truncation invariance: removing every bar after T − 5 leaves the record at T unchanged.
- **Beyond momentum:** a paired difference reads STRONGER THAN 30-MINUTE MOMENTUM only if it has the sign of the
  structure's own combined effect in both periods and the interval lies on that side. A difference of the opposite
  sign reads WEAKER THAN OR DIFFERENT FROM 30-MINUTE MOMENTUM. Neither reading is a SIGNAL.
- **M class:** M is A025's definition, implemented by A025's own `stop_class`:
  - the full price path is observed before and after the stop;
  - the short strike was not touched before the stop, nor after it that day;
  - the settlement proxy is out of the money.

  Scoring stops if the recomputed base-cell classes differ from A025's (22 M, 12 L).
- **§6.3:** the 12–23 % is an illustrative calculation under stated assumptions (no effect, independent tests). It is
  not a measured false-positive rate.

**Clarifications made during implementation.** None changes a threshold or a SIGNAL rule.

| # | Point | Decision | Effect |
|---|---|---|---|
| 1 | BROKEN resolving to a RANGE state | parent trend = none, RANGE-COMPRESSION included. A broken trend is not carried into a range | fewer later "breaks" of an already broken trend |
| 2 | Swing on the break bar itself | does not count toward resolution (occurrence strictly after the break bar, as §3.5) | resolution may come one swing later |
| 3 | Swing price | the pivot bar's high or low; the break compares the latest close | as §3 |
| 4 | Swing window before 09:30 | "NOT YET", kept apart from an in-session "GAP". On days whose first bar is 09:35 (D013), the 09:40 swing is blocked, and Q0 counts the leading missing bars | structure forms later on those days; reported, not worked around |
| 5 | State changes without a named event (e.g. FORMING → RANGE) | no event, but the state duration resets and the change is recorded | descriptive only |
| 6 | Q-A1 distance at 60 minutes | two values are reported: the engine's `distanceAt60mEm` (entry EM, the engine's reference rule, checked against the trade field) and §5.3's strict bar entry + 55 / `emDay` | descriptive only; breach stays the primary measure |
| 7 | Q-B categories | non-exclusive flags. The L share compares L with M; other A025 classes are counted. The other three cells' distinct stop events are reported separately | descriptive only |
| 8 | Engine facts | `emDay`, `spxChange30mEm`, `openingRangeEm`, `vixChange30mPct`, `addChange15m`, VIX and ADD come from the base A024 run's trace (every step to 15:45). The engine's data-error days are excluded | no new raw-data parameter |
| 9 | VIX / ADD point times | seconds are kept. A point at 10:00:40 is not visible at the 10:00 step, and age is counted in whole minutes, as `MarketView` does | removes up to 59 seconds of look-ahead |
| 10 | Entry and stop times | must lie on the 5-minute grid, otherwise the run stops | no rounding toward later steps |
| 11 | Q-A1 WEAK | AGAINST above WITH in both periods, but the combined difference is below 0.15 | as §5.3 |
| 12 | SIGNAL interval | the combined interval must lie on the side of the shared period sign | stricter than "excludes 0" |
| 13 | UNKNOWN groups | split by reason: insufficient swings, no current bar, day not available | as §5.3 |

**Reproducibility and safeguards**
- **Read guard:** both readers refuse any date after 2026-11-24. Later files are never opened, and the dates read
  are reported.
- **Input binding:** every raw file read is bound by its byte SHA-256, with one overall hash. The extracted file,
  the four runs, D015, the A025 and A026 results and the Q0 report are bound by SHA-256.
- **Phase 3 to Phase 4:** scoring requires the Q0 report with confirmed provenance and identical raw files.
  `scripts/` must be identical at Q0's commit and at the scoring commit; documents may be committed in between.
  Both commits are recorded.
- **Clean clone:** both drivers stop unless git confirms a clean clone with `core.autocrlf=false`. The current
  working copy uses `core.autocrlf=true`, so Phase 3 must run from a separate clean clone.
- **Outputs:** create-only; nothing is written until both files render.
- **Q0 input:** the extracted file holds only dates, entry and stop times and sides. Extraction checks the base run
  (status, seal, 111 entries, 34 stops). Q0 reads no strikes, P&L, M/L labels or outcomes.
- **Look-ahead checks:** a swing anchor before its confirmation, an outcome bar before T, or a record after the stop
  stops the run.

**Tests (synthetic only)**
- **Main suite:** 61 tests, including:
  - property checks over 600 random days;
  - the cross-check against the second replay on every field over 400 random days, plus each scenario;
  - end-to-end runs of Q0 and scoring on temporary synthetic files;
  - scoring's guards: the scripts must match, the raw files must match, and the base classes must match A025.
- **Second replay's own suite:** 19 tests. Both suites pass, 80 tests in total.
- **Injected bugs:** five deliberate errors (swing before the break check, a replacement counted as continuation, a
  missing bar resetting the state, a first swing labelled, X not floored at 0) each make the suite fail.

v3, its weights, entry time, strikes, exits, the engine and the pricing model are unchanged. There is no v21, and
M012 builds no strategy.

**Erratum E1 (2026-12-04, after Q0; approved by the user)**
- **Original text:** §5.1 said "the earliest possible known state is 10:10".
- **Correction:** under the approved definition the theoretical earliest known state is **10:15**, and **10:20** on
  days without the 09:30 bar. The reasons:
  - a swing needs two bars on each side, so two swings of the same type are at least three bars apart;
  - the base class needs two retained highs and two retained lows, which alternate;
  - the first candidate is 09:40 (09:45 without the 09:30 bar). The earliest pattern is therefore H 09:40, L 09:45,
    H 09:55, L 10:00, confirmed at 10:15.
- **Check:** a synthetic replay with the committed code reaches a known state at 10:15 with the 09:30 bar, and at
  10:20 without it.
- **In the sample:** the earliest known state was **10:25** (3 days).
- **Scope:** only the expectation's wording changed. The definition, the code and every threshold stay as approved.
  The 10:00 statement (UNKNOWN on every day) was right and is unchanged.

## 13. Phase 3: Q0 coverage (2026-12-04)

**Run**
- Q0 ran once, outcome-free, from a separate clean clone (`core.autocrlf=false`) at
  `9c0951b508f642cdc1795a7267f889871f5c11fd`.
- Inputs:
  - the extraction file `research/M012/q0-input-9c0951b.json` (111 entries, 34 stops; date, times and side only);
  - the 148 raw files of 2026-04-01 … 2026-11-24, each bound by SHA-256 in the report.
- The second replay matched on every step of all 148 days.
- **Record:** `research/M012/q0-9c0951b.md` / `.json` (the formal output, unchanged). The summary is
  `q0-9c0951b-summary.md`.
- The user reviewed and accepted Q0 on 2026-12-04.

**Main facts** (combined; by period in the record)
- **10:00:** UNKNOWN on all 148 days.
- **First known state:** earliest 10:25, median 11:20, latest 13:00. Known on 31 % of days at 11:00, 62 % at 11:30
  and 89 % at 12:00 (descriptive only).
- **First UP or DOWN:** median 11:30.
- **v3's 111 entries:** 100 are UNKNOWN (insufficient swings). 76 are before 10:15, so they can never have a state.
- **v3's 34 stops:** 19 are UNKNOWN at the stop step, and 15 have a known state.
- **VIX / ADD anchor coverage:** 95.6 % and 95.8 %. It is above 99 % in the reference period and about 93.7 % in
  development, partly because of 130 steps whose history was unusable.

**Consequences at the original definitions and thresholds**
- **Q-A1:** INSUFFICIENT EVIDENCE. WITH and AGAINST have at most 2 entries in development and 0 in reference, below
  the minimum of 10 resolved per group per period.
- **Q-B:** the coverage record keeps all 34 stops. Only the 15 with a known state can be described by structure.
- **Q-A0** (market level, independent of v3's entries):
  - its primary UP/DOWN sample has no observation at 10:00;
  - at 10:30, 4 days have a known structure (1 UP, 2 DOWN, 1 RANGE-EXPANSION), so the primary test has at most 3
    candidate observations at 10:30;
  - the final counts are set only by the approved data-eligibility rules in Phase 4.

**Descriptive note: the 09:30 bar** (user-approved, after Q0)
- **Files:** `research/M012/q0-0930-split-9c0951b.md` / `.json`, written by `research/M012/q0-0930-split.py`. The script
  is outside `scripts/`, so the Phase 4 script binding is unaffected.
- **How it was run:**
  - It re-read only the 148 files bound by Q0, checking each SHA-256 against Q0's before and after reading.
  - It used the clone's code unchanged, with the second replay (0 mismatches).
  - Its split adds up exactly to Q0's first-known distributions.

| | days | median first known | mean (min after 09:30) | known by 11:00 / 12:00 |
|---|---|---|---|---|
| with the 09:30 bar | 71 | 11:15 | 112.0 | 25 / 61 |
| without the 09:30 bar | 77 | 11:20 | 112.7 | 21 / 70 |

- **Reading:** the observed difference is small (about 0.7 minutes in the mean, one step in the median). It is a
  description of two groups of days, not an effect estimate. The groups may differ in other ways, so the difference
  is not attributed to the missing bar alone.
- **Definition-level effect:** losing the 09:40 candidate moves the theoretical earliest known time from 10:15 to
  10:20.
