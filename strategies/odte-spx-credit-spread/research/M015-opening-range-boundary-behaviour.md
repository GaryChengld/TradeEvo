# M015 — Opening Range Boundary Behaviour: research design

- **Final status: CLOSED — NO SIGNAL** (user, 2026-12-04, D10; A029 approved in principle).
  - **Readings:**
    - H1 NO SIGNAL;
    - H2 NO SIGNAL;
    - H3 INSUFFICIENT EVIDENCE;
    - H4 NO SIGNAL;
    - shrinking pullbacks INSUFFICIENT OBSERVABLE EVIDENCE.
  - **Phase 4** (Track B join) NOT EXECUTED / DEFERRED; Q3 not evaluated. **Phase 5:** NO CANDIDATE.
  - The code and records are kept as a descriptive market-analysis tool. No E022 or other experiment follows.
- **Status history: revision 1 — direction APPROVED in principle; D1–D6 confirmed with clarifications (user,
  2026-12-04); implementation and synthetic tests AUTHORIZED.**
  - Authorized:
    - the boundary state machine;
    - the causal timing and usable-time checks;
    - the event and state records;
    - matching, evaluation and statistics;
    - tests on synthetic data only;
    - updates to this document and to the index.
  - Not authorized:
    - real-data coverage, or reading new real price paths or P&L;
    - a backtest or the formal scoring;
    - the Track B join;
    - changing v3 or adding a rule;
    - reading sealed data;
    - commit or push.
  - **Implementation and synthetic tests done (2026-12-04, §14).**
  - **Implementation Review approved in principle (user, 2026-12-04).**
    - C1 is approved as a design revision (§6.1).
    - The ten details are confirmed with corrections (§14).
    - Committing locally (no push) and one Phase 2 coverage run from a clean clone are authorized.
    - Still not authorized: outcomes, P&L, excursions, breakout rates, strike touches, scoring, backtests, changes to
      v3 or to H1–H4, tuning on coverage, the Track B join, sealed data, and push.
  - **Phase 2 coverage done once (`e096ea0`, §12). Coverage Review approved (user, 2026-12-04, D9).**
    - The outcome window stays as approved (§8).
    - H3 is INSUFFICIENT EVIDENCE.
    - Shrinking pullbacks are INSUFFICIENT OBSERVABLE EVIDENCE.
    - Authorized:
      - the provenance repair of the script binding, with synthetic tests;
      - a local commit;
      - one coverage run as Provenance Repair / Reproducibility Verification, compared item by item with
        `e096ea0`'s;
      - if it is identical, one Phase 3 scoring and a draft analysis.
    - Not authorized: changing any M015 definition, parameter search, repeated scoring, changing v3, new strategies,
      backtests, new entry or exit rules, the Track B join, starting M016–M019, sealed data, and push.
- **Revision 1 changes** (from the user's review of revision 0):
  1. §4: each state's start, end, transitions and resets; the order of events within one bar; the exact mirror;
     events kept apart from states; Event Age recorded.
  2. §6: windows, directions and metrics fixed per hypothesis; 0.10 EM60 as the minimum effect for H1, H3 and H4,
     and 0.15 for H2 (fixed before any reading); the side rule; Holm's correction over H1–H4.
  3. §6.2: matching fixed in detail; the distance terciles take their cutpoints from development data only.
  4. §9: how the statistics handle several events in one day, overlapping windows and reused control days.
  5. §9.4: Q5 strike distance in points and in standardized EM, both reported.
  6. **One change to an approved item, for the user to confirm (C1):** H2 now compares PRESSURE with matched
     controls (same step, location and distance), like H1, H3 and H4.
     - The direct comparison of PRESSURE with REJECTION, approved in revision 0, is kept as a descriptive result.
     - Reason: PRESSURE is near the boundary by construction and REJECTION has moved away by construction, so a
       higher breakout rate after PRESSURE would follow from distance alone (§6.1).
- **From:** the user, 2026-12-04, after A028 (E021 NO ADVANTAGE).
  - Study the behaviour of price around the fixed OR High / OR Low: rejection, repeated testing (pressure),
    confirmed breakout, failed breakout, and retest and hold.
  - Study the risk that follows, not static location.
- **Category:** RESEARCH (market behaviour). The primary evidence is the SPX price path. There is no option P&L, no
  backtest and no candidate.
- **Fixed constraints:**
  - v3 stays the official baseline, and the VWAP rule stays.
  - A028 and E021 are closed records.
  - No OR Mid threshold, no v22, and no change to rules, weights, strikes, exits or entry times.
  - M014's range definition is unchanged and is not optimized.
  - Event definitions are never tuned against outcomes.
  - No sealed data is read, and raw data is never modified.
  - The A021/A022 protocol is unchanged.
  - Track B stays independent until a separately registered Phase 4.
- **Allowed conclusions per hypothesis:** SUPPORTED, NO SIGNAL, INSUFFICIENT EVIDENCE, NOT ESTIMABLE.
  - A null result does not lead to parameter changes, new event definitions or a search for new combinations.
  - A supported behaviour would not imply removing the VWAP rule. OR and VWAP are independent references, each
    studied in its own right.

## 1. Review of the proposed logic

| # | Proposal | Assessment | Evidence | Consequence for the design |
|---|---|---|---|---|
| R1 | Do not block a side because of the half of the range SPX is in | Agreed | A028: the 24 blocked trades averaged +2.62 per trade against v3's +2.58 | Static location is only the benchmark that behaviour must beat (§6.2) |
| R2 | Inside the range, both sides stay eligible | Agreed; this is v3 today | — | No rule |
| R3 | OR High / Low act as resistance / support | A hypothesis | A016: the opening-range width is the strongest two-sided excursion predictor (ρ̄ 0.347) | Width is a control (§9.2) |
| R4 | A rejection favours the side whose strike lies beyond that boundary | Plausible. Trap: a confirmed rejection already contains a move away | — | Outcomes start after the usable step; controls are distance-matched (§6.2, §8) |
| R5 | A confirmed breakout changes risk | Close to momentum continuation | M005/E017 NOT VALIDATED; M008 flipped between periods; A027 | The momentum benchmark and stratum apply (§9.2) |
| R6 | Behaviour matters more than location | The core question | — | All primaries hold location and distance fixed |
| R7 | Complement VWAP, do not duplicate it | Essential | A016 (range position ρ ≥ 0.95 to VWAP); A028 | Redundancy screen (§7.3) |

**Timing (from approved, outcome-free records).**
- v3 enters at 10:00 on 59 of 111 entries, between 10:05 and 10:55 on 38, and at 11:00 or later on 14.
- The first bar after the range (labelled 10:00) becomes visible at 10:05. No boundary behaviour can exist at a
  10:00 entry.
- So M015 works at **market level**, at every 5-minute step.
- If behaviour proves informative, its most natural use is **risk management of open positions** (the backlog of
  M016–M018, §13).
- M015 designs no exit rule. It never delays v3's entries to wait for behaviour.

## 2. Relationship to earlier work

| Source | What it established | What M015 does differently |
|---|---|---|
| A016 (M002) | Direction from VWAP, change from open or range position: NONE or WEAK, and redundant. Two-sided excursion: opening range strongest. That used the old 09:35–10:05 range on 09:35 days. | M014's fixed range; side-specific excursion after events. A016's predictors become controls. |
| A027 (M012) | Swing structure: NO SIGNAL; not separable from 30-minute momentum; UNKNOWN at 10:00 | Fixed levels, fewer parameters, usable from 10:05. Reuses M012's timing, VIX/ADD rules, day unit and bootstrap. |
| A028 (E021) | The static OR Mid guard is NO ADVANTAGE; it overlaps VWAP | No location filter. Location is the benchmark. |
| M010 (DEFERRED) | Side-specific outcomes U / D at fixed times (prospective design) | Reuses its outcome timing (§8) on opened data, for exploration only. M010's prospective plan is untouched. |
| M013 (BACKLOG) | Wall protection between SPX and the strike | Q5 has the same structure with OR boundaries. M013 stays deferred. |

## 3. Static position, dynamic behaviour, events and states

- **Static position** at step T needs no history:
  - location (INSIDE, BEYOND or OPPOSITE, per side; §4.5);
  - the distance from the latest close to the boundary;
  - the position inside the range.

  These are the benchmarks.
- **Dynamic behaviour** needs the bar sequence since 10:00. It is represented twice:
  - **Events** happened once, at a step, and carry three times: origin, deciding bar and usable step.
    - An event is a fact about the past. It is never "current".
    - Its **Event Age** at step T is T minus its usable step.
  - **States** hold at step T. Each state has a start step and a **State Age** (T minus the start step).
- **No expiry.** A REJECTED state from 10:20 is still REJECTED at 14:00 unless a later bar changed it. Its age
  (220 minutes) is recorded with it.
  - That a morning rejection still means anything in the afternoon is **not assumed**. Outcomes are described by
    State Age (§9.4).
  - No age threshold is used as a filter.

## 4. Event and state model (fixed before any data is read)

### 4.1 Bars, levels and time

- **Bars:** SPX `candles_5m`, valid under M014's `valid_bar`. A label that occurs twice counts as invalid.
  - A bar labelled L becomes visible at the step L + 5. At step T the latest bar is the one labelled T − 5.
- **Levels:** H = OR High and Lo = OR Low from M014 (FULL 09:30–09:55 or SHORT 09:35–09:55, COMPLETE at 10:00).
  - If the range is not COMPLETE, the day is UNKNOWN with M014's reason, and no state or event is defined.
- **Event bars:** the bars labelled 10:00 … 15:55, processed at the steps 10:05 … 16:00. The range bars never create
  events.
- **Numbers:** exact decimals (M014). There is no tolerance band.
- **Whole-range bar:** a bar with high ≥ H and low ≤ Lo is flagged AMBIGUOUS (§4.4).

### 4.2 The exact mirror

- Both sides run **the same state machine**. The high side uses the bar (high, low, close) and the level H.
- The low side runs it on the negated bar (−low, −high, −close) and the level −Lo. Negating decimals is exact.
- So every rule below, written for the high side, is the low-side rule with "above" and "below" exchanged, by
  construction.
- The two sides are processed independently for every bar: first the high side, then the low side. TWO_SIDED is
  set after both.
- The independent second replay (§5) implements the low side explicitly, without negation, to check the mirror.

### 4.3 States: start, end, transitions and resets (high side; the low side is the mirror)

| State | Starts | Ends at | Notes |
|---|---|---|---|
| UNTESTED | the 10:00 step | the first TEST or BREAK | start step 10:00 |
| TESTED | TEST, from UNTESTED, REJECTED, FAILED or REVERSED | PRESSURE, REJECTION or BREAK | opens a test **cycle** (cycle number + 1; test count 1; reference bar = this bar) |
| PRESSURE | PRESSURE, a new test while TESTED or PRESSURE | REJECTION or BREAK; a further test stays PRESSURE (another PRESSURE event; test count + 1) | reference bar = the newest test bar; pullback depths recorded |
| REJECTED | REJECTION | TEST or BREAK | ends the cycle |
| BREAK_PENDING | BREAK, from any state not beyond (UNTESTED, TESTED, PRESSURE, REJECTED, FAILED, REVERSED) | HOLD or FAILED_BREAKOUT | ends any open cycle; break count + 1 |
| HELD | HOLD | BREAKOUT_REVERSAL | RETEST_HELD events while it lasts |
| FAILED | FAILED_BREAKOUT | TEST or BREAK | — |
| REVERSED | BREAKOUT_REVERSAL | TEST or BREAK | — |

**Resets.**
- The cycle record (test count, reference bar, pullbacks) is cleared when a cycle ends, which happens at REJECTION or
  BREAK.
- Cycle number, break count and TWO_SIDED last for the whole day.
- Everything resets at the start of each day.

**Missing or invalid latest bar.**
- The output for that step is UNKNOWN (no current bar) and the location is UNKNOWN.
- The state, the cycle and any pending break are unchanged, and no event occurs.
- A pending break is decided by the next valid bar. The gap in minutes is recorded on the event.

### 4.4 Order of evaluation within one bar (per side; the first rule that applies decides, and a bar gives at most one event per side)

| Order | Condition | State | Event → new state |
|---|---|---|---|
| P0 | the bar is missing or invalid | any | none (§4.3) |
| P1 | close > H | BREAK_PENDING | HOLD → HELD |
| P1 | close > H | HELD | RETEST_HELD if low ≤ H (stays HELD); otherwise none |
| P1 | close > H | any other | BREAK → BREAK_PENDING |
| P2 | close ≤ H | BREAK_PENDING | FAILED_BREAKOUT → FAILED |
| P3 | close ≤ H | HELD | BREAKOUT_REVERSAL → REVERSED |
| P4 | not AMBIGUOUS and high ≥ H | TESTED or PRESSURE | PRESSURE → PRESSURE |
| P4 | not AMBIGUOUS and high ≥ H | UNTESTED, REJECTED, FAILED or REVERSED | TEST → TESTED |
| P5 | not AMBIGUOUS and close < low of the reference bar | TESTED or PRESSURE | REJECTION → REJECTED |
| P6 | otherwise | any | none |

**Consequences of this order.**
- A bar that closes back inside after a break gives FAILED_BREAKOUT or BREAKOUT_REVERSAL only. It is not also a TEST.
- A bar that touches the boundary is a test (P4) even if it closes far below the old reference low. A rejection
  always needs a later bar.
- An AMBIGUOUS bar can only give the close-based events (P1–P3). It never gives TEST, PRESSURE or REJECTION, and it
  leaves the reference bar unchanged.
- **Ties:**
  - a close exactly at H is not beyond;
  - a high exactly at H is a test;
  - a close exactly at the reference low is not a rejection.
- **Both sides in one bar:**
  - each side gives at most one event;
  - for example, a bar can give FAILED_BREAKOUT on the high side and BREAK on the low side;
  - both are recorded at the same usable step, high side first.

### 4.5 Times and attributes

**Three times for every event.**
- **origin:** the first bar of its pattern.
  - TEST and BREAK: the bar itself.
  - PRESSURE and REJECTION: the cycle's first test bar.
  - HOLD and FAILED_BREAKOUT: the break bar.
  - RETEST_HELD and BREAKOUT_REVERSAL: the hold bar.
- **bar:** the deciding bar's label.
- **usable:** bar + 5. This is also the confirmation step.

Earliest usable steps: TEST and BREAK at 10:05; PRESSURE, REJECTION, HOLD and FAILED_BREAKOUT at 10:10.

**Location of a side at T** (from the latest close):
- BEYOND: past this side's boundary;
- OPPOSITE: past the other boundary;
- INSIDE;
- UNKNOWN: no current bar.

BEYOND on the high side holds exactly when the state is BREAK_PENDING or HELD. The script asserts this at every step.

**Per side at each step:**
- state and state start;
- cycle number and test count;
- break count;
- the last event (type and usable step) and the first usable step of each event type so far;
- the pullback depths of the open cycle.

**Per day:** AMBIGUOUS bars, and TWO_SIDED.
- TWO_SIDED becomes known at the usable step of the second side's first BREAK, never earlier.
- From then on each step records the first side, its break bar and usable step, the second side, its break bar and
  usable step, and the step at which TWO_SIDED became available. Steps before it carry no TWO_SIDED value. The
  day's final classification never marks an earlier step.

**Pullback before test n** (n ≥ 2; revised 2026-12-04, Implementation Review: no intrabar order is inferred).
- **Depth:** H minus the lowest low of the bars **strictly between** test bar n − 1 and test bar n. Their position in
  time is known, whatever the order of high and low inside each of them.
- **Status:**
  - INCOMPLETE: a bar between is missing. The depth, if any, is a lower bound.
  - AMBIGUOUS: no bar between, or an AMBIGUOUS bar between, or either test bar's own low lies below that lowest
    low. The true depth would depend on the order inside a bar, so the depth (if any) is only a lower bound.
  - CONFIRMED: otherwise.
- Also recorded: the number of bars between, and the minutes between the end of test bar n − 1 and the start of test
  bar n (the pullback's duration).
- The depth is in points. EM60 units (at the event's usable step; UNKNOWN when VIX is unknown) and OR-width units are
  reported with it in Phase 3.
- **Shrinking flag** of a cycle at each PRESSURE:
  - NOT_APPLICABLE with fewer than two pullbacks (fewer than three tests);
  - UNKNOWN if any pullback is not CONFIRMED;
  - SHRINKING if every depth is strictly smaller than the one before;
  - NOT_SHRINKING otherwise.
  - It is never TRUE by default.
- **Descriptive only:** no parameter, rule or PRESSURE definition depends on it.

### 4.6 Parameters (complete list)

- tolerance band: none;
- hold: two consecutive valid closes beyond;
- rejection reference: the low of the newest test bar;
- event bars: those labelled 10:00–15:55;
- no expiry.

Nothing else.

## 5. Data, availability and look-ahead

- **Data:** the 148 raw files for 2026-04-01..11-24; 146 valid days.
  - 2026-04-01 and 04-02 are excluded as engine data-error days, as in M014.
  - The data are SPX `candles_5m`, and VIX and ADD from `other_indexes_history`, under M012 §4's rules: as-of, stale
    after 10 minutes, 5-minute anchor tolerance, and VIX validation.
  - Gamma and Walls are not used.
- **Read guard:** no file after 2026-11-24 is opened. The dates read and every raw file's SHA-256 are recorded.
- **Look-ahead:**
  - States are replayed step by step from visible bars only. Earlier steps are never rewritten.
  - Every use of an event asserts that its usable step is at or before the observation step.
  - Matching, strata and controls use only values known at T (§6.2).
  - Outcome bars start strictly after T (§8).
- **Second replay:** `scripts/m015-or-boundary-check.py` is a separate minimal implementation with an explicit low
  side.
  - It must agree on every event and every step's states, on every synthetic case now and on every real day in
    Phase 2.
  - Any mismatch stops the phase.

## 6. Hypotheses, measures and matching

### 6.1 Primary hypotheses (fixed; exploratory on opened data)

**Common definitions.**
- **Observation:** the **first** occurrence of the event type per side per day, observed at its usable step T.
  - T must lie in 10:05–14:40, so that the 60-minute outcome ends with the bar labelled 15:40.
  - Later events are counted in coverage only.
- **Mirrored coordinates:** each side's quantities are written as for the high side. For the low side, "upward"
  means "downward".
- **U60:** the excursion in the direction through this side's boundary (upward for the high side, downward for the
  low side), over the 60-minute window, in EM60(T) units (§8).
- **B60:** 1 if any outcome bar closes beyond this side's boundary, else 0.

| ID | Event | Prediction window | Direction of the measured move | Metric | Expected sign of (event − controls) | Minimum effect |
|---|---|---|---|---|---|---|
| H1 | REJECTION | 60 min after T | toward and through the rejected boundary | U60 | negative (risk toward the boundary lower) | 0.10 EM60 |
| H2 | PRESSURE (first per day) | 60 min | a close beyond that boundary | B60 (rate) | positive (more breakouts) | 0.15 (absolute rate difference) |
| H3 | HOLD | 60 min | in the breakout direction | U60 | positive (continuation) | 0.10 EM60 |
| H4 | FAILED_BREAKOUT | 60 min | in the **original breakout direction** (upward after a failed upward breakout) | U60 | negative (risk in the failed direction lower) | 0.10 EM60 |

**Descriptive companions** (no reading):
- PRESSURE against REJECTION directly, on B60 (revision 0's H2);
- BREAKOUT_REVERSAL, RETEST_HELD and TWO_SIDED;
- PRESSURE's pullback shrinkage.

**Design revision C1: H2's primary comparison (approved by the user on 2026-12-04, in the Implementation Review,
before any real-data coverage, outcome or result was read).** This is a revision of the research design, not an
implementation detail. `H2_PRIMARY = "matched"`.

1. **What is compared.**
   - Event: the first PRESSURE of a side on a day (a second test of the open cycle before it resolved). It is
     observed at its usable step T in 10:05–14:40, with the latest close INSIDE and VIX known at T.
   - Controls: the observations of §6.2 at the same step T, side, period, location (INSIDE) and distance tercile,
     on other days, with no PRESSURE on that side at or before T that day.
2. **Controls may include REJECTION.**
   - A control is defined only by the absence of a PRESSURE, so it can be in any state at T: UNTESTED, TESTED (one
     test), REJECTED (after a single test), FAILED or REVERSED.
   - The controls' states at T are reported in coverage.
3. **Numerator and denominator.**
   - For an event, B60 is 1 or 0. For its controls, the control rate is the number of control observations with
     B60 = 1 divided by the number of control observations with a resolved outcome.
   - diff = event B60 − control rate. Day statistic = the mean over the day's events (at most two sides).
   - θ = the mean over event days: a day-level average difference in breakout probability, not a pooled ratio.
4. **Breakout confirmation.** A single close beyond the boundary by an outcome bar, known at that bar's end. This is
   the BREAK definition. A HOLD (two closes) is not required.
5. **Window.** The outcome bars of §8: labelled T + 5 … T + 60 (the period T + 5 to T + 65). The start is the
   close of the bar labelled T. The same window applies to events and controls.
6. **Minimum effect:** a difference of 0.15 in probability, fixed before any reading.
7. **What it can support.**
   - Only: "after the first PRESSURE, a close beyond the boundary within the window is more likely than at
     comparable moments (same time, side, distance, inside) without a PRESSURE that day".
   - That is, whether PRESSURE adds information beyond proximity.
   - It does **not** test whether PRESSURE raises the breakout risk compared with REJECTION. A conclusion may not
     claim that.
   - PRESSURE against REJECTION (revision 0's H2) is computed and reported as **descriptive only**: B60 rates, day
     counts and the difference. It is confounded by distance, since a rejection has already moved away. It has no
     reading, no p-value and no part in Holm.
   - The comparison is never chosen by result. Both are reported with effects, sample sizes and limits.

H1–H4 stay the four primary hypotheses under Holm (m = 4). No other formal test is added.

### 6.2 Matched controls

The controls of an event observation (day d, side s, step T, period p) are the observations that meet every
condition below.
- **The same period p.** Development events have development controls, and reference events have reference
  controls. Reference data never shapes development.
- The same step T and the same side s.
- A different day.
- **The same location** (INSIDE, or BEYOND for H3).
- **The same distance tercile.**
  - The distance is the latest close's distance to this side's boundary, in EM60(T) units, signed positive toward the
    inside.
  - The **cutpoints** are the 1/3 and 2/3 quantiles (numpy's linear method) of that distance over **all development
    observations** (both sides, mirrored, every step 10:05–14:40).
  - They are computed per (location, time bucket), with time buckets 10:05–10:55, 11:00–12:55 and 13:00–14:40.
  - A value equal to a cutpoint belongs to the lower tercile.
  - The cutpoints are fixed in Phase 2, before any outcome is read, and used unchanged for both periods.
- **No event of the hypothesis's type** on that side at or before T that day.
  - For H3, a control is therefore BEYOND without a hold: a first close beyond, unconfirmed.
- The latest bar is valid, and VIX is known at T.

**Never used:** any later bar, outcome or P&L.

**Rules for using controls.**
- An event needs **at least 3 control days**. Otherwise it is dropped and counted.
- If fewer than 10 event days remain in either period, the result is INSUFFICIENT EVIDENCE.
- Controls with an UNRESOLVED outcome (a missing outcome bar) are not used and are counted. Bar availability is not
  an outcome value.
- **One day can serve as a control for many events.** The bootstrap therefore resamples control days together with
  event days (§9.1).

### 6.3 Benchmarks reported with every primary result

- the matched-control mean itself (static location);
- VWAP deviation;
- the 30-minute move;
- VIX level and 30-minute change;
- ADD level and 15-minute change;
- 30-minute realized volatility;
- time bucket;
- OR width;
- range type.

All of them are values at T.

## 7. Coverage (Phase 2, outcome-free)

### 7.1 Measures

**Events.**
- Event counts and distinct days by type × side × range type × period × time bucket.
- The earliest usable step per type, and minutes from origin to usable.

**At v3's 111 entries** (from a pre-extracted file holding only date, entry time, side, spx, short strike and
`entryEmPts`):
- the state of each side at the entry step, by time bucket;
- the 59 entries at 10:00 shown separately.

**At v3's 34 base-cell stop times:** the states only. M/L labels are not read.

**Data.**
- VIX and ADD availability at the events.
- AMBIGUOUS bars, gaps, and days where the range is UNKNOWN (with reasons).

**Matching.**
- The fixed tercile cutpoints (§6.2).
- The number of controls per primary event, and the event days remaining with at least 3 controls, per period.

**Redundancy and strike distance.**
- The redundancy ρ (§7.3).
- The hypothetical strike distances for Q5 (§9.4).

**Added in the Implementation Review (user, 2026-12-04; all outcome-free).**
- Day classes (FULL, SHORT, closed, data error, range UNKNOWN with reason) by period, and the dropped bar records.
- Events by clock hour, first usable times by side and period, and pullback statuses.
- At v3's entries:
  - the event types already usable at the entry step (usable ≤ entry step) on the threatened side and on the other
    side;
  - the latest own-side event and its age;
  - all of it split 10:00 / later and CALL / PUT.
- Per hypothesis:
  - the funnel from each side-day's first event to an observation (outside the window, VIX unknown at T);
  - events and controls by period and side;
  - control-day reuse;
  - the controls' states at T;
  - the Spearman values with their sample sizes;
  - the eligibility for scoring.
- **Not included:** events during open positions. Position monitoring is not in this section's approved scope, and a
  position's exit time depends on its outcome.

### 7.2 Withheld until Phase 3

Withheld: transitions, conditional sequences (what follows a TEST, a PRESSURE or a BREAK), hold and failure shares,
and state durations. These are outcomes of H2 and Q1.

### 7.3 Stop rules (fixed; no retuning)

- **INSUFFICIENT EVIDENCE:** fewer than 10 distinct event days with at least 3 controls in either period.
- **NOT ESTIMABLE:**
  - The rank correlation (Spearman) is computed in each period over the matched set: the events and their distinct
    controls.
  - It is computed between the indicator (event = 1, control = 0) and the mirrored VWAP deviation at T, and between
    the indicator and the mirrored 30-minute move at T.
  - If |ρ| ≥ 0.7 for either, in either period, the hypothesis is NOT ESTIMABLE.
  - **Reading:** the design cannot separate the behaviour from VWAP or momentum. This does **not** show that the
    behaviour lacks predictive value.
- If all four hypotheses are stopped, Phase 3 is not proposed.

## 8. Outcomes (Phase 3; M010's timing)

**Scale, known at T.**
- S_T is the close of the bar labelled T − 5.
- VIX_T is the as-of value (UNKNOWN if older than 10 minutes, and then the observation is ineligible).
- **EM60(T) = S_T × VIX_T / 100 × √(60 / (252 × 390)).**
- All excursions and distances, at every horizon, are in EM60(T) units, so a single scale holds for each
  observation. The minimum effects refer to this unit.
- Percent of S_T is also reported.

**Start and bars.**
- The start price S0 is the close of the bar labelled T, visible at T + 5. That bar's high and low are not outcome
  values.
- The outcome bars are labelled T + 5 … T + h, for h = 15, 30 or 60 (60 is primary).
- All outcome bars must be valid. Otherwise the observation is UNRESOLVED and counted.

| Symbol (mirrored) | Definition |
|---|---|
| U_h | max(0, highest high − S0) / EM60(T); low side: max(0, S0 − lowest low) / EM60(T). The direction through this side's boundary; CALL-side adverse for the high side |
| D_h | the opposite direction, same form |
| R_h | (close of bar T + h − S0) / EM60(T), mirrored; descriptive |
| B_h | an outcome bar closes beyond this side's boundary |
| to 15:40 | U, D and B to the bar labelled 15:40; descriptive (an open spread's holding period) |

Realized outcomes are never predictors, strata or controls.

**Time semantics, checked in the Implementation Review (2026-12-04).** No definition is changed here.
- **Evaluation at T.** The last completed bar is the one labelled T − 5. It covers T − 5 to T and is the only new
  price information at T.
- **The bar labelled T** covers T to T + 5. It is the first price movement after the evaluation. It is not
  available at T, so it can never feed a signal. Using it to evaluate what follows T would be allowed (feature
  availability is not the outcome window).
- **Why the window excludes it.** §8 keeps M002 / M010's convention: the outcome starts at the close of the bar
  labelled T, at T + 5. M002's reason is that intraday points labelled T arrive about 10 seconds after T. The
  outcome therefore starts only after everything the signal uses has certainly arrived. In M015, VIX at T (EM60's
  scale) is such a point.
- **Is it the approved window?** Yes. The code implements §8 exactly, which was approved in revision 1. §6.1's
  "60 minutes after T" means the outcome bars T + 5 … T + 60 (T + 5 to T + 65).
- **Is the first movement after T missed?** Yes, by construction: T to T + 5 is in no outcome. A breakout or
  excursion that happens only inside the bar labelled T, and is not followed by a later bar, is not counted. This
  is a limitation of interpretation for credit-spread risk: a v3 position entered at T is exposed from T, and the
  engine's trade path (`Horizon`, strike touch) starts with the bar labelled T.
- **Do all groups use the same window?** Yes. Events and controls of every hypothesis, Q2, Event Age and Q5(b) use
  the same bars, so the comparisons are like for like.
- **Q5(a)** describes v3's actual trades. All of its fields (`maxMoveTowardShortEm`, the stop, and the close through
  the protecting boundary) follow the engine's trade path and include the bar labelled T. Q5(a) and Q5(b) are
  therefore not directly comparable on timing.
- **Open decision for the user, before Phase 3.** Keep §8 (the default, as approved), or revise the outcome window
  to start at S_T with the bar labelled T included. Coverage reads no outcome, so its numbers do not depend on this
  choice. A revision would change the scripts, and §12 requires that scoring runs from the coverage's scripts, so
  coverage would then have to be rerun from the revised commit. That rerun would produce identical coverage values.
- **Decided (user, 2026-12-04, D9): §8 stays unchanged.**
  - The window is T + 5 … T + 60. No other window is added, and no window is chosen by its results.
  - The limitation is accepted for three reasons:
    - the window was fixed before any real result;
    - events and controls use the same window;
    - M015 studies market behaviour; it is not a trading backtest.
  - The formal report must state four things:
    - the results do not represent the full 60-minute risk after entry;
    - Q5(a) and Q5(b) start their price paths at different points;
    - Q5(a) and Q5(b) cannot be compared as equivalent;
    - a future entry or exit experiment must use the full price path that matches the trade's execution time.

## 9. Statistics, multiplicity and readings

### 9.1 Primary statistic and uncertainty

**Event-level difference.**
- diff_e = y_e − (mean of y over e's control days), where y is U60 or B60.
- An event day's statistic is the mean of its diffs: at most two, the high and the low side.
  - Two hypotheses may observe the same day with overlapping windows. Each hypothesis is evaluated on its own
    observations only.
  - Within a hypothesis there is at most one observation per side per day.
- **θ** = the mean of the event-day statistics. Per period, and combined.

**Bootstrap:** M007's 5-day circular block scheme, B = 20000, seed 20261203.
- It runs over **all eligible days of the period** in calendar order, not just the event days. Per period
  separately, and over the combined ordered sequence.
- In each replicate a day's multiplicity weights both its event observations and its use as a control. So control
  means are recomputed from the resampled days, and the reuse of control days is part of the uncertainty.
- An event whose resampled controls cover fewer than 3 distinct days drops out of that replicate.
- **Basic 95 % interval:** (2θ − q97.5, 2θ − q2.5).
- **One-sided p in the hypothesized direction s (centred bootstrap):**
  p = (1 + #{s·(θ*_b − θ) ≥ s·θ}) / (B_valid + 1).

**Multiplicity:** Holm's correction over the family H1–H4.
- m = 4 always. A hypothesis that is INSUFFICIENT EVIDENCE or NOT ESTIMABLE enters with p = 1.
- Family one-sided α = 0.025. For a single test, this matches a 95 % two-sided interval excluding 0.

**Readings** (fixed; the first that applies):
1. **INSUFFICIENT EVIDENCE** (§7.3).
2. **NOT ESTIMABLE** (§7.3).
3. **SUPPORTED** if all of these hold:
   - (a) the Holm-adjusted p ≤ 0.025;
   - (b) the combined effect s·θ ≥ the minimum effect: 0.10 EM60 for H1, H3 and H4; 0.15 for H2;
   - (c) both periods' estimates are in the hypothesized direction;
   - (d) **no side conflict.**
     - A side conflict means both sides have at least 10 event days combined, and one side's estimate is opposite
       to the hypothesis by at least the minimum effect.
     - If a side has fewer than 10 days, the side check is reported as not possible.
4. **NO SIGNAL** otherwise.
   - If both periods are in the hypothesized direction, it is annotated "direction consistent, not established".

Always reported:
- θ per period and combined, with intervals;
- unadjusted and adjusted p;
- event days, dropped events and controls per event;
- each side's estimate.

### 9.2 Incremental information (Q4) and confounders

**Strata.** For each hypothesis, θ is recomputed in strata, restricting the events while the controls stay as
matched:
- VWAP on the boundary side or not;
- the sign of the 30-minute move;
- OR width above or below the development median, per range type;
- VIX above or below the development median;
- time bucket;
- range type.

**Readings.**
- **ROBUST:** the same sign in every stratum with at least 5 event days. Otherwise NOT ROBUST.
- These are readings of the primary result, not new tests.
- The redundancy screen is in §7.3.

| Confounder | Handling |
|---|---|
| narrow ranges are tested and broken more often | width stratum; type reported separately |
| a rejection contains a move away | outcomes after T; distance-matched controls |
| a break is momentum by construction | 30-minute momentum stratum, redundancy screen |
| volatile days have more events and larger moves | EM scaling; VIX stratum |
| later events have less time left | same-step controls; fixed horizon |
| SHORT days miss the first 5 minutes | range type reported separately and as a stratum |
| repeated intraday observations | first occurrence per day; day as the unit; days resampled |

### 9.3 VIX and ADD (descriptive only; pure price action comes first)

- At each primary event:
  - the **event-anchored** change from the origin bar's end (anchor tolerance 5 minutes) to T, for VIX in percent
    and ADD in points;
  - M012's confirmation class (CONFIRMED, NONE, CONFLICT or UNKNOWN), in the direction toward the boundary (up for
    the high side);
  - the fixed-window benchmarks: VIX over 30 minutes, ADD over 15 minutes, and both levels.
- Outcomes and matched differences are tabulated by class.
- There is no test and no confirmation rule. A relationship worth testing would be registered later as its own
  hypothesis.

### 9.4 Descriptive questions

**Q1, boundary behaviour.**
- The resolution of TEST cycles: REJECTION, BREAK, or unresolved by 15:55, with the test count.
- After a BREAK: HOLD, FAILED_BREAKOUT or unresolved.
- After a HOLD: RETEST_HELD and BREAKOUT_REVERSAL.
- State durations.
- All by range type, period and time bucket.

**Q2, side-specific risk.**
- U, D, R and B at 15, 30 and 60 minutes, and to 15:40, for every event type.
- By side, with day counts.

**Event Age.**
- Mean U60 by state × State Age bucket: 0–25, 30–85 and ≥ 90 minutes, fixed now.
- Day means, every step in the window. Descriptive only.

**Q5, strike protection (descriptive; not a trade backtest; no change to v3's strike selection).**
- **Strike distance**, fixed in Phase 2 from the 111 base-cell entries (outcome-free):
  - **standardized:** k = median of |short strike − SPX| / `entryEmPts`, where `entryEmPts` is the engine's EM over
    the remaining minutes to 16:00 at entry;
  - **points:** k_pts = median of |short strike − SPX|.
  - Both are reported. The standardized one is primary, because the same points mean different risk at different
    times and VIX levels.
- **(a) v3 entries.**
  - Protected means SPX < H < short strike (CALL), or short strike < Lo < SPX (PUT), at entry.
  - It is compared within terciles of the standardized strike distance, by side and entry-time bucket.
  - Outcomes: `maxMoveTowardShortEm`, `distanceAt60mEm`, a stop, and a close through the protecting boundary.
- **(b) Market level** at the steps 10:30, 11:30, 12:30 and 13:30:
  - a hypothetical strike S_T ± k × EMrem(T), and a points version S_T ± k_pts;
  - protected means INSIDE, with the boundary strictly between S_T and the strike;
  - outcome: the strike is reached (a high or low at or past it) within 60 minutes and to 15:40;
  - rates by step × side × protected, with day counts and a descriptive Fisher p.

**Q6, v3's stop times (descriptive).**
- For each of the 34 base-cell stops, the threatened side's state, State Age, last event and its age, location and
  TWO_SIDED, all at the stop step.
- Groups:
  - BROKEN-TOWARD (BREAK_PENDING or HELD);
  - TESTING (TESTED or PRESSURE);
  - RESOLVED-AWAY (REJECTED, FAILED or REVERSED);
  - UNTESTED.
- M against L (A025's classes, via `stop_class`, read only in Phase 3) with a descriptive Fisher p. M/L are never
  inputs. No exit rule is designed.

## 10. Track B (Market Opportunity Research)

- Track B's outputs were not read and stay unread until Phase 4. M015's definitions, coverage and scoring are
  completed independently.
- **Q3 (opportunity) is answered only by a Phase 4 join that is:**
  - registered as its own design, with the method and metrics fixed before it runs;
  - approved separately;
  - never a reason to change M015's or Track B's definitions, code or plans.
- M015's main conclusions must stand without Track B.

## 11. Expected limitations

- No event at 10:00 entries. Events are usable from 10:05–10:10.
- 146 days (95 + 51). Rarer events may be INSUFFICIENT EVIDENCE.
- H3's controls (unconfirmed breaks at the same step) may be scarce.
- Opened data: any finding is a screen for prospective validation, not an edge.
- Overlap with VWAP and momentum may make results NOT ESTIMABLE. That is a limit of the design, not a negative
  result.
- 5-minute bars hide the order of extremes within a bar (AMBIGUOUS bars).
- Pooling sides assumes symmetry. Sides are reported separately, and the side rule applies.
- Market-level outcomes are not spread P&L.

## 12. Sequence (each phase approved separately)

1. Design (revision 1). **Implementation and synthetic tests: done (§14).**
2. Implementation Review: **approved in principle** (user, 2026-12-04). The confirmations and corrections of §14
   were done before the commit.
3. Phase 2 coverage (outcome-free), from a clean clone of the implementation commit, with full provenance and the
   second replay on every day: **authorized once** (user, 2026-12-04). Then a coverage review.
   - **Done (2026-12-04)** from a clean clone of `e096ea0`. Results: `research/M015/coverage-e096ea0.md` and
     `.json`. Summary: `research/M015/coverage-e096ea0-summary.md`.
   - Second replay: 0 mismatches on 146 days.
   - Stop rules: H1, H2 and H4 may proceed. H3 is INSUFFICIENT EVIDENCE (9 reference event days).
   - The report's script binding listed only the main script. The hashes of every loaded script are given in the
     summary. A fix is pending the user.
   - No definition changes afterwards.
   - The one exception is the outcome-window decision of §8, if the user takes it before Phase 3.
   - **Coverage Review approved (user, 2026-12-04, D9).** The outcome window stays (§8).
   - **Provenance note.** `e096ea0`'s coverage is the formal coverage record and is kept unchanged: its input,
     JSON, Markdown and summary, with the 12 hashes added in the summary. Its provenance record is incomplete, but
     the clean clone and the commit hash fix the code it ran. This is a gap in the provenance record, not an error
     in the research results.
3a. **Provenance Repair / Reproducibility Verification** (authorized once; not a new exploratory coverage).
   - The script binding records the repo-relative path and full SHA-256 of every project script the run loads,
     sorted by path (§14).
   - The repair touches provenance and its tests only.
   - Steps:
     1. Commit locally.
     2. Run coverage once from a new clean clone, with the same input file.
     3. Compare it with `e096ea0`'s run item by item: day classes and dropped records, every event and its times,
        every step's states, pullbacks, TWO_SIDED, v3 entry states, observations, matched control sets, tercile
        cutpoints, eligibility, redundancy, Q5's strike distance and Q6's stop-time states.
   - Only the commit, the script binding, the provenance metadata and the run's timestamp may differ.
   - Any other difference stops M015 before Phase 3, with a difference report.
4. Phase 3: one scoring of H1–H4 and the descriptive questions, from the same scripts. An analysis follows.
   - **Authorized once** (user, 2026-12-04, D9), if and only if step 3a finds the coverages identical.
   - H1, H2 and H4 are scored. H3 stays INSUFFICIENT EVIDENCE with p = 1 in Holm, and m = 4.
   - Every definition stays as fixed, including Q5's distance (k = 0.6975, k_pts = 51.94).
   - **Done (2026-12-04).**
     - **Step 3a:** the provenance repair was committed as `761807a`. The reproducibility run was IDENTICAL to
       `e096ea0`'s coverage on every compared item (`research/M015/coverage-repro-761807a-compare.md`).
     - **Phase 3:** scored once from a clean clone of `761807a` (`research/M015/score-761807a.md` / `.json`).
     - **Results:** H1, H2 and H4 NO SIGNAL (H1 and H2 "direction consistent, not established"); H3 INSUFFICIENT
       EVIDENCE.
     - **Analysis:** A029, approved in principle (D10).
     - **Scoring-rule check** (A029 §3a, user's request): one-sided p; Holm-adjusted p compared once with the
       family α = 0.025 (equivalent to raw p against 0.025 / (m − i + 1)). It agrees with §9.1, with no conflict.
       H2: 0.0388 > 0.025.
5. Phase 4: the Track B join, separately registered. **NOT EXECUTED / DEFERRED** (user, D10). Q3 was not evaluated.
6. Phase 5: at most one candidate proposal, only with evidence. **NO CANDIDATE** (D10).

## 13. Decisions recorded (user, 2026-12-04) and backlog

| ID | Decision |
|---|---|
| D1 | Tolerance 0; hold = 2 closes; rejection by the newest test bar; no expiry; shrinking pullbacks descriptive. Clarified in §4: states, order within a bar, mirror, events against states, Event Age. |
| D2 | A minimum effect of 0.10 EM60 for H1, H3 and H4; for H2 a rate difference of 0.15, fixed before reading. Effects and intervals are always reported. |
| D3 | H1–H4 approved; sides pooled by mirroring and reported separately, with the side-conflict rule; Holm over H1–H4. H2's comparison set is change C1, for confirmation. |
| D4 | Same step, location and distance tercile; at least 3 control days; the details in §6.2; the 0.7 redundancy screen read as "not separable". |
| D5 | VIX/ADD descriptive only. |
| D6 | v3's median entry strike distance, standardized (primary) and in points, fixed in Phase 2. |
| D7 | Implementation Review (2026-12-04): approved in principle. C1 approved as a design revision before any real result (§6.1). The ten implementation details confirmed, with the clarifications in §14. VIX UNKNOWN must not stop behaviour detection. The outcome window checked against §8, with no change made (§8, "Time semantics"). The limits of the checks stay in the record. |
| D8 | Research aim (used only to read results; no new hypothesis, measure or criterion): for a credit spread the risk is a large move toward the short strike. Trend continuation is not the same as a good trade, and a range market is not unsuitable by default; a steady range can offer CALLs near OR High and PUTs near OR Low. M015 does not repeat M012 (A027, CLOSED, NO SIGNAL): no swing-point parameters, no rerun of M012, no parameter search. |
| D9 | Coverage Review (2026-12-04): approved. **Outcome window:** §8 unchanged (T + 5 … T + 60), with the limitation stated in the report (§8). **Provenance repair:** approved, with an item-by-item reproducibility check before Phase 3 (§12, 3a). **H1, H2, H4:** proceed to scoring. H2's primary comparison stays PRESSURE against matched controls; PRESSURE against REJECTION is descriptive. **H3:** INSUFFICIENT EVIDENCE (140 of 166 observations lack 3 control days). Nothing is relaxed: minimum days, minimum controls, matching, the HOLD definition, pooling of periods. H3 enters Holm with p = 1, m = 4. This does not mean HOLD has no predictive value; this study cannot evaluate it. **Shrinking pullbacks:** INSUFFICIENT OBSERVABLE EVIDENCE (NOT_APPLICABLE 87, UNKNOWN 36, NOT_SHRINKING 1, SHRINKING 0). The pullback definition, confirmation rule and PRESSURE are unchanged; AMBIGUOUS never replaces CONFIRMED, and no intrabar order is inferred. This does not mean shrinking pullbacks do not exist; the data and definitions cannot identify them reliably. **Low redundancy** (max \|ρ\| 0.22 / 0.08 / 0.13 / 0.15) shows that no event triggered the screen. It does not show predictive power, independent information, better profit or lower risk. **Q6:** 24 of 34 stops (70.6 %) are BROKEN-TOWARD. It stays descriptive: the state at a stop does not predict the stop, it may form before or with the stop, winning trades are not compared, and no exit rule follows. **Phase 3** is authorized once if the reproducibility check is identical. |
| D10 | A029 / Phase 3 (2026-12-04): approved in principle. **M015 CLOSED — NO SIGNAL**, with each reading kept (H1 NO SIGNAL, H2 NO SIGNAL, H3 INSUFFICIENT EVIDENCE, H4 NO SIGNAL, shrinking pullbacks INSUFFICIENT OBSERVABLE EVIDENCE). No formal rule or candidate. The provenance repair and the IDENTICAL reproducibility result accepted; all records kept, no rerun or rescoring. The scoring-rule check passed (A029 §3a). **H1:** no Boundary Rejection Rule; OR Low not selected alone; the definition unchanged. **H2:** recorded as the future candidate hypothesis *Boundary Pressure Beyond Proximity*, not opened. On the current 146 days there is no change to strata, matching, PRESSURE, test-count thresholds or horizon, and no recomputation; a future study needs an independent design and new non-sealed research data. **H3:** not shown ineffective. **H4:** no rule from the share of favourable days. **Q6:** 11 of 24 BROKEN-TOWARD stops entered the state at the stop step and 13 before it; BROKEN-TOWARD is candidate diagnostic information for M016, not an exit condition; M016 studies all 111 trades. **Phase 4** NOT EXECUTED / DEFERRED (Q3 not evaluated); **Phase 5** NO CANDIDATE; no E022; v3 and the VWAP rule unchanged. |

**Backlog (Dynamic Position Risk Management).** These were registered in the index as separate research numbers
after M015. Not started, not designed.
- M016 Conditional Early Exit. Questions registered from M015's Q6 (D9); none is computed in M015:
  1. when BROKEN-TOWARD first appears;
  2. the time from it to the original stop;
  3. the current P&L when it appears;
  4. whether the loss keeps growing after it;
  5. how often the same state appears in winning trades;
  6. whether the original market conditions have stopped holding;
  7. how much loss an early exit would save, and how much profit it would give up.
  - **D10 update:** M016 is the next research focus, "Conditional Early Exit & Loss Progression".
    - It covers all 111 v3 trades, not only the stops.
    - It adds the real early-warning time, whether the state persists or recovers, and the profit given up.
    - Design only for now: see its own design document.
- M017 Late-session Risk Exit;
- M018 14:00 Entry Cutoff.

**Backlog (2026-12-04, Implementation Review): M019 Opening Gap Behaviour & Intraday Risk.**
- Registered as a direction only: gap up / down, hold, rejection, partial and full fill, gap-boundary protection,
  and the relation to the opening range.
- It first needs the reliability of the previous close and the real open to be confirmed (see D013's findings).
- No rule is designed, no data is read and nothing is run.
- **Future candidate hypothesis (D10): Boundary Pressure Beyond Proximity.**
  - Does a fresh PRESSURE carry breakout information that distance to the boundary does not?
  - Not opened. It needs an independent design and new research data that is not reserved for sealed validation.
- None of M016–M019 is part of M015. v3 stays the official baseline, and the A021/A022 validation protocol is
  unchanged.

## 14. Implementation (synthetic tests only; for the Implementation Review)

**Files** (nothing was run on real data before the Phase 2 commit):
- `scripts/m015-or-boundary.py`: the replay (§4), facts at T, outcomes (§8), matching (§6.2), bootstrap, Holm and
  readings (§9.1), strata (§9.2), descriptive questions (§9.3, §9.4), and the subcommands `extract`, `coverage`
  and `score`.
- `scripts/m015-or-boundary-check.py`: the second replay. It shares no code with the main script, and its low side
  is written out without negation. It also recomputes every PRESSURE's pullbacks and the TWO_SIDED record from the
  candles.
- `scripts/test_m015_or_boundary.py`: 70 synthetic tests (47 at the first review, 12 added after it, and 11 in the
  provenance repair).

**Provenance repair (after the Coverage Review, 2026-12-04, D9).**
- **The defect.** `e096ea0`'s `code_binding()` looked for loaded scripts in `sys.modules`. The helpers are loaded
  with `importlib` and never registered there, so only the main script was listed. The synthetic test missed this
  because the test file registers the modules itself.
- **The fix.** The binding follows module-level module references from the main script and the second replay,
  transitively. It records every project script reached, by repo-relative path and full SHA-256, sorted by path.
  The design document is recorded the same way.
- **Coverage and scoring also record a `provenanceRecord` block** with:
  - the commit;
  - the design and every script;
  - the raw-data hash;
  - the base run (id and SHA-256);
  - the coverage input;
  - for scoring, the coverage report and its commit;
  - the Python and numpy versions (metadata only).
- **Checks.** Each one stops the run with no output.
  - All checks run before any raw file is read, except the end-of-run check.
  - Coverage stops if the extracted input does not come from the base run.
  - Scoring stops in any of these cases:
    - a script or the design differs from the coverage run (a changed hash, a missing script, an extra script);
    - the base run's SHA-256 differs from the one the coverage input was extracted from;
    - either provenance is not confirmed.
  - **End-of-run check:** both runs recompute the binding at the end and stop if anything changed or another script
    was loaded during the run.
- **Tests (11):**
  - a new Python process records every file loaded through `importlib`, and the binding lists exactly those plus the
    main script (12 files);
  - the in-process and fresh-process bindings are equal;
  - a change to a helper loaded only indirectly (`d012`, through `d010` → `m011` → `m012`) is detected;
  - scoring accepts the coverage's code and stops on every kind of difference;
  - both runs stop on failed provenance before reading data, and stop with no output if the code changes during the
    run;
  - on `e096ea0`'s code, the fresh-process binding check fails (the defect).
- **Unchanged:** the state machine, event definitions, matching, outcome window, eligibility, bootstrap, Holm,
  minimum effects and reading rules. Section 3a of §12 verifies this on real data.

**Corrections after the Implementation Review (2026-12-04).**
- **Missing bars in the replay.** The replay did not pass a missing bar to the per-side machine. No state or event
  was affected (P0 changes neither), but the gap between two tests was not recorded. The second replay's new
  pullback check found it on the random days. It is now fixed: P0 runs for every missing bar.
- **Pullbacks** no longer depend on the order of high and low inside a bar (§4.5). They carry a status, a duration
  and the number of bars between, and the shrinking flag needs two CONFIRMED pullbacks.
- **TWO_SIDED** carries its first and second side, their break bars and usable steps, and its availability step.
  It is asserted to appear only at the second side's first break.
- **VWAP side** is the exact Decimal comparison of the latest close with its VWAP.
- **Dropped bar records** (duplicate labels, invalid bars, unparsable labels) are recorded with date, label and
  reason.
- **Q6** keeps every stop and reports the identified and unidentified counts. UNKNOWN groups are left out of the
  Fisher table only.
- **Q5(b)** reports the missing (unresolved) observations of every row.
- **Coverage** adds, outcome-free:
  - day classes by period;
  - event times by clock hour, first usable times by side and period;
  - the events already usable at each v3 entry, and the latest own-side event's age;
  - the funnel from each side-day's first event to an observation;
  - matched events and controls by period and side, control-day reuse and the controls' states;
  - the eligibility of each hypothesis.
- **Provenance:** the SHA-256 of the design document and of every script loaded is recorded. Scoring stops if any
  of them differs from the coverage run.
- **Position monitoring** (events during open positions) is not in §7.1's approved scope, and is not computed. A
  position's exit time depends on its outcome. This belongs to M016 if it is ever registered.

**The ten implementation details, as confirmed (user, 2026-12-04).**
1. **Q5(b) window:** §8's window, T + 5 … T + 60, the same for every group. The time semantics and the open
   decision are in §8.
2. **VWAP stratum:** "toward" means the latest completed bar's close is strictly on the boundary's side of that
   bar's VWAP (above it for the high side), by exact comparison.
   - A close equal to VWAP goes to "at or away".
   - An unknown value is the group UNKNOWN. It is reported but not part of the ROBUST reading. An eligible
     observation always has VWAP, since a valid bar requires it.
   - The VWAP rule of v3 is unchanged.
3. **Shrinking pullbacks:**
   - Each depth must be strictly smaller than the one before. This needs at least two pullbacks (three tests),
     all CONFIRMED.
   - The flag is otherwise NOT_APPLICABLE or UNKNOWN, never TRUE by default.
   - Test count, each depth, duration and bars between are kept.
   - Descriptive only.
4. **AMBIGUOUS bars:**
   - They never give TEST, PRESSURE or REJECTION.
   - A pullback that has one between its tests, or whose depth might lie inside a test bar, is AMBIGUOUS. Its
     depth is only a lower bound.
   - Tested on synthetic days, on both sides.
5. **Missing bar / VIX UNKNOWN:** the three layers are separate.
   - (A) Behaviour detection, the replay, uses SPX bars only. A missing bar pauses the state (P0) and is recorded.
     VIX never enters the replay: a test removes all VIX points from 30 random days and gets identical records.
   - (B) Risk normalization: without VIX at T, EM60 and the EM-scaled facts are UNKNOWN. The price facts (S_T,
     VWAP and its side) are kept.
   - (C) Statistical eligibility: §6.2 requires VIX known at T, so that step is not an observation. It is counted
     as "VIX unknown". Coverage reports how many first events are lost this way.
   - Before this review, the implementation already skipped only the observation, never the state machine. This is
     now tested.
6. **Duplicate labels:** invalid, never chosen or merged. The bar is missing, and the record is listed with date,
   label and reason. The missing-bar rules apply.
7. **Q5(b) Fisher test:**
   - It compares protected against not protected within one version, step and side.
   - The numerator is the observations whose strike was reached; the denominator is the resolved observations.
     Unresolved observations are counted as missing.
   - A row has at most one observation per day. The same day appears in other rows (steps, sides, versions), so
     rows are not independent.
   - Descriptive only: no new hypothesis and no change to strike selection.
8. **TWO_SIDED:** known only from the second side's first break, with both sides' times recorded. Day counts use the
   availability step. Descriptive, with no prior view that it is bad for trading.
9. **Q6:** a stop step without a valid bar is UNKNOWN. This means neither a failed structure nor no risk event. All
   34 stops are kept, and the identified and unidentified counts are reported.
10. **H2:** both comparisons are computed. Matched is the primary (C1, §6.1), and PRESSURE against REJECTION is
    descriptive. The choice is fixed before any result.

**What the tests cover.**
- Every row of §4.4 in order: touch at the level, closes at the level, rejection against the newest test bar,
  pressure with pullbacks, a break with tests before, a missing bar during a pending break, failed break followed by
  a new test, hold, retest held, reversal and a new cycle, whole-range bars, both sides in one bar and TWO_SIDED, an
  UNKNOWN range, and the 10:00 record.
- **The exact mirror:** 150 random days reflected about a price give the same events with the sides exchanged.
- **Causality:** on 60 random days, the records up to a cut are identical with and without the later bars. A planted
  future event raises the look-ahead error. Facts at T ignore the bar labelled T. Outcomes ignore the high and low
  of the bar labelled T.
- **Second replay:** it agrees on 400 random days with 8 % missing bars, on events, step states, pullbacks and
  TWO_SIDED. A deliberate difference is reported.
- **Pullbacks without intrabar order:** consecutive test bars, a test bar's own low below the bars between, an
  AMBIGUOUS bar between, a missing bar between, an unknown pullback making the flag UNKNOWN, and the low-side
  mirror.
- **VIX and VWAP:** VIX never changes the replay, and a VIX gap skips only the observation (with price facts kept).
  The VWAP side is exact, with equality and UNKNOWN handled.
- **Data:** duplicate, invalid and unparsable bar labels are recorded and treated as missing.
- **Matching:** cutpoints from development only, a tie goes to the lower tercile, every control condition, and
  fewer than 3 control days.
- **Statistics:**
  - the bootstrap counts reproduce M007's draws;
  - Holm with p = 1 for stopped hypotheses;
  - Spearman with ties;
  - every reading rule in order, including the side conflict and the redundancy screen;
  - a synthetic effect is SUPPORTED, while a zero effect and one below the minimum are not.
- **End to end:** synthetic raw files, a closed day and a sealed decoy after 2026-11-24. The decoy is never opened.
  Coverage runs with `outcomes()` replaced by a function that fails, so it is shown to be outcome-free. Outputs are
  create-only. Scoring runs on the coverage file as written.

**Limits of the checks** (kept in the record, as the user asked):
- The two replays and the tests have the same author. Their agreement shows internal consistency, not independent
  research evidence.
- The implementation was not written strictly test-first (TDD). The tests were written after the code, and the
  problems they found are listed above.
- Before Phase 2, nothing had been checked on real data.
- Before Phase 2, the run subcommands had run only on synthetic files with provenance checks off.
