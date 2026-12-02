# D005 — Market regime at 10:00: research and candidate design

- Status: **APPROVED FOR STAGE A IMPLEMENTATION** (third strategy review, 2026-12-02; see "Design review"). Not
  executed. Both K2 variants are already INSUFFICIENT on development counts (see "Binding preview"), so stage A
  can select only a K1 variant.
- From: D005 ("results depend on the period", A001); user decision on A012 (2026-12-01): begin rule-enhancement
  research with D005, against version 3, reviewed before implementation
- Category: MARKET_REGIME (research toward one rule enhancement)
- Candidate experiment ID reserved: **E013 (version 13)**. E010–E012 and versions 10–12 are already reserved for
  the R003 P1 candidates. E013 is defined only after stage A and reviewed again before it is built.
- Scope:
  - In scope: one small research script (stage A); then, if stage A selects a candidate, one simple rule change
    (stage B); validation on unseen data (stage C).
  - Not in scope: a layered architecture, a broad parameter search, or a new diagnostic framework.

## Question

Can market conditions known at 10:00 improve version 3's entry decision with one simple rule? The rule could do
one of two different things, and they are kept apart:

- **Risk:** today is a day on which any short strike is more likely to be reached, so skip the day.
- **Direction:** today SPX is more likely to move one way, so do not sell the spread on that side. The asymmetry
  between calls and puts is part of this question.

## Why day-level facts at 10:00

- **Version 3 trades at 10:00.** 59 of its 111 entries are at 10:00 (A005). D010 failed partly because its
  predictor did not exist at 10:00.
- **D012:** a condition that blocks one step leads the strategy to enter later instead, and those replacement
  entries were worse. A condition built only from facts that are fixed by 10:00 and stay constant for the day
  decides the whole day at once:
  - K1 removes the day, so no replacement is possible.
  - K2 removes one side for the day. There is no replacement on that side, but the other side may still trade;
    see "K2 at the decision step".

## Facts and verified inputs (all known by 10:00, constant for the day)

| Fact | Definition | Measures |
|---|---|---|
| F1 `gapEm` | (session open − previous close) / `emDay`, signed | direction (sign), risk (size) |
| F2 `openMoveEm` | (close of the 9:55 candle − session open) / `emDay`, signed | direction |
| F3 `prevRangeEm` | (previous high − previous low) / `emDay` | risk |
| F4 `vixOvernightPct` | VIX at the 10:00 step / previous-day VIX − 1 | risk |

`emDay` and the 10:00 VIX come from version 3's control trace row at 10:00. When that row, its `emDay` or its VIX
is missing, the facts that need it are missing (see "Missing input"). 04-01 and 04-02 have no 10:00 row, and four
more development dates have a 10:00 row without `emDay`.

**Input rules.** These rules are the same for the research and for any live rule (D013):

- **Session open.**
  - It comes from the 09:30 candle's open when that candle exists. Only 46 development and 25 reference files
    have one; 77 of 148 files start at 09:35.
  - Otherwise it comes from `market_data.spx.daily_stats.o`. That field equals the 09:30 candle's open on all 71
    files that have both. The open is fixed at 9:30, so using it is not look-ahead.
  - The engine's `spxOpen` (the first candle's open) is **not** used, because on 09:35-start days it is not the
    session open (D013a).
  - A live rule must receive the session open from one of these two sources at decision time. If it has neither,
    the input is missing.
- **Previous-session values** (close, high, low, VIX) come from `market_summary.previous_day`, and only when the
  file's `market_summary` is an object stamped with the same date at or before 10:00 ET (as-of check). Six files
  fail the check (D013b), and their previous-session inputs are missing.
- **Cross-check** (research only; a live rule cannot do it):
  - The previous close is compared with the archived previous session's 16:00 close (`daily_stats.price`).
  - The previous session is the prior NYSE trading day. The 2026 holidays in range are 04-03, 05-25, 06-19, 07-03,
    09-07 and 11-26, and the archive has no closed-session files (D013d). The check runs only when that day's file
    is in the archive.
  - A disagreement of more than 1 point does not remove the date from the primary analysis, because a live rule
    would have used the value. It affects 3 development dates (04-16, 05-20, 07-28) and 2 reference dates (09-16,
    10-02) among the dates on which F1 is evaluable.
  - **Sensitivity check** (pass condition fixed now):
    - The disputed dates are removed from every variant, because the whole `previous_day` record of that date is
      in doubt, not only its close.
    - The cuts stay frozen at the primary development values; they are not recomputed.
    - The selected winner is not re-ranked. It must again be SUPPORTED (development) by the ordered table,
      including the step 1 minimums, **and** pass the reference check, including its 6-date minimum.
    - If either check fails, the winner is not robust to the input dispute and **nothing advances**.
- **Missing input.** When a fact required by a rule is missing, the rule does not apply that day (fail-open:
  version 3 trades as usual). The day is counted as "not evaluable" in every stage, and the same policy holds for
  a live rule.

Coverage (outcome-free counts, 04-01..11-24). Raw inputs and trace inputs are counted separately, and a fact
is evaluable only when all its inputs exist (the figures in the first review counted raw inputs only and
overstated the facts):

| Input | Development (97 files) | Reference (51 files) |
|---|---|---|
| Raw: session open (09:30 bar or `daily_stats.o`) | 97 | 51 |
| Raw: `market_summary` as-of valid | 85 | 51 |
| Trace: 10:00 row | 95 | 51 |
| Trace: 10:00 row with `emDay` | 91 | 51 |
| Trace: both 10:00 candidates (paired sample H, before complete-path exclusions) | 90 | 51 |
| **Fact F1 gap** | **83** | **51** |
| Fact F1 gap, cross-check not failed | 80 | 49 |
| **Fact F2 opening move** | **91** | **51** |
| **Fact F3 previous range** | **83** | **51** |
| **Fact F4 overnight VIX change** | **82** | **50** |

A date enters H for a variant only when the variant's facts are evaluable and both 10:00 candidates exist; the
script prints that count per variant, and the complete-path exclusions per outcome, in the binding preview.

Excluded sources:

- Fields that may be written after 10:00 or at the end of the day: `daily_stats` other than the open, `options_flow`
  volume fields, and `dealer_positioning` text.
- Previous-day ADD, which covers only 14 reference dates.

The opening range in EM (`openingRangeEm`, existing) is reported for comparison only.

## Outcomes (price paths; the D010 ports, verified against the engine)

- **Risk outcomes:**
  - breach of the short strike by exitBy (complete paths only);
  - minimum distance to the short strike in EM and points (complete paths only);
  - near-strike at 60 minutes (≤ 0.5 EM; units with a 60-minute value only).
- **Direction outcomes:**
  - signed SPX change from 10:00 to 12:00 and to the close, in `emDay`;
  - per date, the call spread's minimum distance minus the put spread's.
- Incomplete observations are excluded from the rate they affect, in every group, and are counted.

## Stage A — research (selection on development only)

**Samples.**
- **H, the main sample:** on every date, the 10:00 control trace row's call and put candidates (paired
  hypothetical spreads).
- **V3:** version 3's actual trades, grouped by the facts of their date and by side.

The unit is the date; dates where the fact is not evaluable are excluded from that candidate and counted.

**Cuts.** Each fact gets one cut, fixed in advance, from development values only:
- the upper tercile boundary of |F1|, F3 and F4 (risk);
- the lower and upper tercile boundaries of F2 (direction).

There are no other thresholds and no search. The boundaries come from `statistics.quantiles(n=3,
method="inclusive")`, and flagged means strictly above the upper cut (or strictly below the lower cut).

**Five candidate variants:**

- **K1 (risk, day skip):** skip the day when the fact is flagged. There are three variants:
  - K1-gap uses |F1|;
  - K1-range uses F3;
  - K1-vix uses F4.
- **K2 (direction, side veto for the day):** on a trend day, version 3 may not sell the spread on the side SPX is
  moving toward. There are two variants:
  - **K2-call** applies on up days: F1 > 0 and F2 > the upper F2 cut. The call side is vetoed.
  - **K2-put** applies on down days: F1 < 0 and F2 < the lower F2 cut. The put side is vetoed.

**K2 at the decision step** (fixed behaviour; it binds any K2 design, although both K2 variants are already
INSUFFICIENT on this data, so stage A does not run the K2 replay).
- The vetoed side is ineligible for the whole day, as if its score could not reach the threshold. At each step
  version 3's decision runs with only the other side eligible.
- Removing a side can also **create** an entry. Version 3's `eligible_entry` (e003) rejects a step on which both
  sides qualify with equal scores; with one side removed, that step can become an entry on the allowed side.
- Both policies (version 3 and K2) are therefore replayed from the first eligible step on every flagged day, and
  each flagged day falls into exactly one category:
  - **retained:** both enter with the same time, side and strikes;
  - **earlier entry:** K2 enters on the allowed side before version 3's entry;
  - **same-step replacement** and **later-step replacement:** version 3 entered the vetoed side, and K2 enters
    the allowed side at the same step or later;
  - **new entry on a version 3 no-trade day;**
  - **removed:** version 3 entered and K2 does not;
  - **no trade in either.**
- Replacements, earlier entries and new entries are reported apart from the filter view.

**Criteria per variant** (development; ordered, the first matching row decides):

| Step | Result | Condition |
|---|---|---|
| 1 | INSUFFICIENT | Fewer than 12 flagged evaluable dates; or fewer than 8 version 3 trades on flagged dates (K2: version 3 trades on the vetoed side on flagged dates) |
| 2 | NOT SUPPORTED | K1: the flagged dates' breach rate in H (both sides together) ≤ the unflagged rate. K2: the direction contrast DD (below) ≤ 0 |
| 3 | SUPPORTED (development) | All of A1–A3 hold |
| 4 | INCONCLUSIVE | Otherwise |

The support criteria:

- **A1. Effect on H.**
  - K1: the flagged breach rate is ≥ 2× the unflagged rate, for calls and puts together, and higher for each side
    separately. When the unflagged rate is 0, the 2× condition is met if the flagged group has at least 3
    breaches.
  - K2: two conditions, both required:
    - the direction contrast **DD = (vetoed side's flagged rate − its unflagged rate) − (allowed side's flagged
      rate − its unflagged rate)**, computed on the paired 10:00 candidates, is > 0;
    - the vetoed side's flagged breach rate is ≥ 2× its unflagged rate (or at least 3 breaches when the unflagged
      rate is 0).
    So a day on which both sides get worse equally does not pass.
- **A2. Not just the size of the move:** the median minimum distance in points is smaller on flagged dates.
  - K1: for both sides together.
  - K2: for the vetoed side, by more than for the allowed side.
- **A3. Version 3's own trades:**
  - K1: version 3's trades on flagged dates have a higher breach rate and a higher near-strike-at-60 rate than its
    other trades.
  - K2-call: version 3's call trades on flagged up days against its other call trades, on the same two rates.
  - K2-put: likewise for puts.
  - The V3 sample is **all** of version 3's trades. D010's `s1_units` is not reused for it, because it requires a
    30-minute volatility reading and would drop all 59 entries at 10:00; only D010's outcome calculations are
    reused.

**Selection** (development only).
1. **Rank:** among the variants that are SUPPORTED (development), rank by the **risk difference** in H: the
   flagged breach rate minus the unflagged rate.
   - K1: both sides together.
   - K2: DD.
   - The difference is defined when a rate is 0, which a ratio is not.
2. **Ties:** broken in the fixed order K1-vix, K1-range, K1-gap, K2-put, K2-call. This covers the two K2 sides and
   ties between the families.
3. **One winner:** only the top-ranked variant goes on.
4. **Reference check of that one winner,** using the development cuts:
   - K1: the flagged breach rate is above the unflagged rate in H.
   - K2: DD > 0.
   - With fewer than 6 flagged reference dates, the result is "development only" and nothing advances.
   - If the winner fails the reference check, **nothing advances**. The runner-up is not tried.
5. **Sensitivity:** the winner must pass the cross-check sensitivity check defined under "Input rules"
   (SUPPORTED in development and the reference check passed, with the disputed dates removed and the cuts
   frozen); otherwise nothing advances.
6. **Outcome:** D005 records the result. A winner that passes becomes the E013 design.

**Binding preview.** Before any outcome is read, the script prints for each variant:
- the evaluable and flagged dates, and the flagged dates in H;
- version 3's trades on flagged dates (K2: on the vetoed side).

These are counts only, so a non-binding variant is visible first (E009 lesson). The development counts were
computed in the second review and verified here, from entry-time inputs and decisions only, before any outcome:

| Variant | Evaluable dates | Flagged dates | Version 3 trades on flagged dates | Step 1 |
|---|---|---|---|---|
| K1-gap | 83 | 28 | 21 | passes |
| K1-range | 83 | 28 | 23 | passes |
| K1-vix | 82 | 27 | 26 | passes |
| K2-call | 83 | 16 | 5 (calls) | **INSUFFICIENT** (< 8 trades) |
| K2-put | 83 | 10 | 5 (puts) | **INSUFFICIENT** (< 12 dates, < 8 trades) |

- Both K2 variants are recorded as **INSUFFICIENT** now. The thresholds are kept as written and their outcomes
  are not computed.
- The direction question (K2) and its CALL/PUT asymmetry therefore stay open: this data cannot test them at the
  fixed minimums. The asymmetry is still checked for K1, whose A1 requires a higher breach rate on each side
  separately.
- Stage A compares only the three K1 variants. The ranking, tie order and reference check below are unchanged.

## Stage B — the candidate (E013, version 13; only if stage A selects one)

- **The change:** one rule, added to version 3's config.
  - K1: a day gate.
  - K2: a side gate with the decision-step behaviour above.
  - The cut is the development tercile boundary from stage A, written as a constant.
  - The missing-input policy is fail-open.
- **Engine work:**
  - parse the session open and `previous_day` with the as-of check;
  - compute the fact;
  - add a generic gate rule.
  This needs no new framework.
- **Design document:** E013 gets its own short design, reviewed before implementation. Its acceptance criteria
  for the full-period run on seen data are fixed now; that run is a sanity check, not a validation:
  1. On unflagged and not-evaluable days, all version 3 trades are identical. For K2, a retained other-side trade
     on a flagged day also counts as identical; replacements, earlier entries and new entries are reported
     separately.
  2. Near-strike events per valid day and breaches per valid day are lower than version 3's in development.
  3. Near-strike per trade is not higher than version 3's.
  4. At least 60 % of version 3's trades are **retained identically** (same date, time, side and strikes).
     Replacements, earlier entries and new entries do not count toward the 60 %.
- **Missing outcomes** (fixed now; the same rule in stages B and C):
  - Each outcome has its own matched date set. A date is in the set when every trade that **either** run executed
    on that date has the observation the outcome needs: a complete path for breach and minimum distance, a
    60-minute value for near-strike.
  - A run with no trade on a date contributes zero events on that date.
  - Both runs are scored on the same matched set, so a missing observation can never remove a date from one run
    only. The dates dropped from each set are counted and reported.
  - "Per valid day" uses the matched set of that outcome as its denominator; "per trade" uses the trades on it.
  - If a required rate or DD cannot be computed (an empty set, or an empty flagged or unflagged group in H), the
    result is **INSUFFICIENT**, not a pass or a fail, and the user decides.
- **P&L:** reported as secondary (D011).

## Stage C — validation on unseen data (frozen rule, after 2026-11-24)

- **Eligible dates:** every trading date after 2026-11-24 with a data file. Both runs (version 3 and E013) use the
  same dates. Not-evaluable dates stay in both runs and trade identically.
- **Denominator:** **version 3 baseline trades the frozen rule would veto.**
  - K1: version 3 trades on flagged dates.
  - K2: version 3 trades on the vetoed side on flagged dates.
  E013 itself executes none of these trades, so they are counted on the baseline.
- **Scoring date:** the first date on which both of these have accrued:
  - at least 40 unseen trading days;
  - at least 8 such baseline trades that are observable, i.e. whose dates are in the matched sets of both breach
    and near-strike (stage B, "Missing outcomes").
  Scoring happens once, at that date. If 8 observable vetoed baseline trades have not accrued by 120 unseen
  trading days, the result is INSUFFICIENT and the user decides.
- **Rates:** the stage B missing-outcome rule applies unchanged: one matched date set per outcome, shared by both
  runs, with the dropped dates counted. In H, incomplete observations are excluded from the rate they affect, in
  every group, and counted.
- **Criteria:**
  - the stage B criteria 2–4 on the unseen dates;
  - on H, the flagged dates' breach rate is above the unflagged dates' (K1), or DD > 0 (K2).
- **Results:** CONFIRMED, NOT CONFIRMED, or INSUFFICIENT when a required rate or DD cannot be computed at the
  scoring date. Nothing in the rule changes between stage B and stage C.

## How it is computed (no new framework)

- **One script and its tests:** `scripts/d005-market-regime.py`. It reuses the D010 script's ports, loading,
  replay and report helpers (imported, not copied), and adds the facts and the input checks.
  Stage A needs no replay: K1 removes whole days, and the K2 variants are INSUFFICIENT.
- **Checks:**
  - the ports' parity on the 111 trades;
  - `daily_stats.o` equals the 09:30 candle's open wherever both exist;
  - the as-of check is applied;
  - no read after 2026-11-24.
- **Failing checks:** if any check fails, the script exits 1 and prints no tables.
- **Output:** `diagnostics/D005/result-<commit>.md`, then the analysis A013.

## Limitations

- **Seen data.** All data up to 2026-11-24 has been seen in earlier analyses, but these facts were never
  examined. Stage A selects on development only, the reference is a single check of the winner, and only stage C
  validates.
- **Sample size.** Development has 82–91 evaluable dates per fact, so a tercile is about 27–30 dates. Breach
  counts will be small; the thresholds (12 dates, 8 trades, 2×, a positive DD) are set for that, and they already
  exclude both K2 variants.
- **Hypothetical spreads.** H uses the engine's delta-selected candidates at 10:00. They describe price paths, not
  trades the strategy chose.
- **Multiple comparison.** Five variants are compared, a small multiple comparison. The single-winner rule, the
  reference check and stage C guard against it.
- **Data quality.** The previous-day inputs have known collector issues (D013), and the fixes belong at the
  source.

## Design calls for review

1. **Day-constant facts only,** with verified inputs and a fail-open missing-input policy, the same in research
   and live.
2. **Session open from the 09:30 bar or `daily_stats.o`;** the engine's first-candle open is not used.
3. **Five variants with one fixed tercile cut each.** Ranking by risk difference on development only, then one
   winner checked on the reference.
4. **K2 requires a direction contrast** (DD > 0) on the paired candidates. The veto removes the side before the
   decision, and both policies are replayed from the first eligible step. Both K2 variants are INSUFFICIENT on
   this data and are kept as recorded, without lowering the minimums.
5. **Stages B and C** count only identically retained trades toward the 60 % floor, score both runs on one
   matched date set per outcome, use baseline vetoed trades as the stage C denominator, and score once at the
   first date that meets both conditions.

## Design review

### First review (external model, 2026-12-01)

Decision: revise before stage A. The A012 record and the D010 closure were found consistent. The day-level K1
design and the post-11-24 validation reserve were kept. All findings were verified against the archive and
accepted:

| Finding | Response |
|---|---|
| High: previous-day inputs not shown to be available at 10:00 (08-19/20/21 summaries stamped the next day) | As-of check (same date, ≤ 10:00); six files fail it (also 04-01, 04-06, 04-17), recorded as D013b; prior NYSE session defined with the 2026 holidays; cross-check against the archived session (5 disagreements among as-of-valid dates) as a sensitivity check; coverage recounted per fact; missing input is fail-open and not evaluable, in research and live |
| High: the 09:30 candle is absent on 77 of 148 files | Session open from the 09:30 bar or `daily_stats.o` (equal on all 71 files with both); the engine's first-candle `spxOpen` is not used (D013a); coverage recounted |
| High: K2 could pass when both sides deteriorate equally | Direction contrast DD on the paired 10:00 candidates must be > 0; A2 is likewise relative; the reference check of DD is frozen; version 3 calls compared with calls and puts with puts |
| High: the reference took part in selection | The five variants are ranked on development only by risk difference (defined at a zero rate); fixed tie order across families and K2 sides; one winner checked on the reference; on failure nothing advances |
| Medium: K2 decision-step behaviour undefined | The vetoed side is removed before the decision; same-step, later-step and no-replacement cases are counted in a frozen replay; a retained other-side entry counts as unchanged |
| Medium: validation denominator and stopping rule | Denominator = baseline version 3 trades the frozen rule would veto; scored once at the first date with ≥ 40 unseen trading days and ≥ 8 such trades (INSUFFICIENT after 120 days); same eligible dates and incomplete-observation rules in both runs |
| Record: E010/v10 already reserved | Candidate renumbered E013 / version 13 |
| Record: lesson wording | `lessons-learned.md` now says "negated minimum distance in EM" |

### Second review (external model, 2026-12-02)

Decision: revise before stage A. The first review's issues (reference-period selection, the K2 direction
contrast, the E013 reservation) were found resolved, and the A012 record, index and lessons consistent. All
findings were verified from entry-time inputs and decisions only (no outcome computed, no date after 11-24 read)
and accepted:

| Finding | Response |
|---|---|
| High: the coverage table counted raw inputs, not the facts at 10:00; both K2 variants already fall below the development minimums | Coverage recounted per fact with the trace inputs (development F1 83, F2 91, F3 83, F4 82; reference 51/51/51/50), and raw, trace and paired-candidate coverage shown separately; the reviewer's figures were reproduced exactly. K2-call (16 dates, 5 call trades) and K2-put (10 dates, 5 put trades) are recorded as INSUFFICIENT before any outcome, with the thresholds unchanged; stage A compares only the three K1 variants |
| Medium: the K2 replay omitted earlier entries and new entries on version 3 no-trade days (`eligible_entry` rejects ties) | Both policies are replayed from the first eligible step; retained requires the same time, side and strikes; earlier entry and new entry on a no-trade day added as categories; the 60 % floor counts identically retained trades only |
| Medium: missing outcomes could change the stage B or C verdict | One matched date set per outcome, shared by both runs, where every executed trade has the observation and a no-trade day counts as zero events; the stage C trigger counts observable vetoed trades only; a rate or DD that cannot be computed gives INSUFFICIENT |
| Medium: the cross-check sensitivity had no unambiguous pass condition | Cuts frozen at the primary values; disputed dates removed from every variant; the same winner must again be SUPPORTED in development and pass the reference check; otherwise nothing advances |

### Third review (external model, 2026-12-02)

Decision: **APPROVED FOR STAGE A IMPLEMENTATION.** All four findings of the second review were found resolved.
The reviewer reproduced the development binding counts (K1-gap 28 / 21, K1-range 28 / 23, K1-vix 27 / 26, K2-call
16 / 5, K2-put 10 / 5) and the factor coverage. Stage A compares the three K1 day-skip variants; the direction
question stays open. One implementation note, recorded under A3: the V3 sample is built from all version 3
trades, reusing D010's outcome calculations but not `s1_units`. No further design revision.
