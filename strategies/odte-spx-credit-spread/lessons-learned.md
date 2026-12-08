# Lessons learned — odte-spx-credit-spread

Short, durable lessons from the research. Each one names where it came from.

- **Check data plausibility, not only presence.** VIX values of 154 and 568 passed as valid and produced the
  largest loss of version 1. Look for one-step spikes in every input before reading P&L. (A001, D001)
- **Change one exit parameter at a time.** Exits went from 0.30/3.0 to 0.25/2.0 in one step, and the −396 effect
  cannot be split between take-profit and stop-loss. (A001, D002)
- **Check a rule effect in both halves before trusting it.** The wall rule, score ≥ 6 and positive gamma looked
  useful over the full period but reversed between April–August and September–November. (A001, D004)
- **A score level can be a proxy for one rule.** Every score ≥ 6 trade had the wall rule TRUE, so "score 6 is
  better" and "the wall rule works" are the same evidence. (A001)
- **Looking at a period uses it up.** A001 looked at 09-01 to 11-24, so it can no longer validate what A001
  proposed. Keep new data for validation. (A001)
- **Model P&L is a comparison, not a forecast.** The model price is about 1.7× real fills on the real trades.
  (A001, D003)
- **Validate derived values, not only the current one.** A bad opening VIX (478) corrupted `vixChange` and the
  day's expected move for a whole day, while the current-VIX check never saw it. (A003, D007)
- **Accept a data fix on correctness, not on a predefined list.** Acceptance criteria for a validation change
  should require that the known anomalies are caught and that every other rejection is reviewed, not that an
  exact set of points changes. (R001)
- **An ablation or window change means a full re-run.** Filtering existing trades misses the trades that would
  have been entered later or on the other side instead. (R001)
- **Keep the observation separate from the hypothesis.** "Most stopped trades were out of the money at exitBy" is
  a fact; "a wider stop is better" is not tested. (R001, D002)
- **Find the root cause of bad data.** The bad VIX values are another index's value in the `vix` field (it
  matches the same point's ADD or TICK). That explained why they come in isolated spikes, and showed that ADD was
  not affected. (R002 response)
- **A fix touches behavior next to the bug.** Skipping rejected VIX points also changed how v1 handled negative
  VIX (held unpriced, entry blocked), which moved one exit and one entry by 5 minutes. List and explain such
  changes rather than treating them as noise. (E001)
- **Check whether a proposed experiment tests what it says.** E009 as first written would also have moved every
  10:00 entry to 10:05, mixing persistence with timing. (R002 response)
- **One bad trade can flip a rule's subgroup result.** In v1 the fake −307 trade sat in the positive-gamma FALSE
  group; after E001 the gamma reading for April–August reversed. Re-check rule evidence after every data fix.
  (A004)
- **Run baselines from a clean commit.** A dirty working tree proves local determinism but not reproducibility.
  (A002, A003)
- **A behavior-preserving release needs its own regression gate.** v3 added 13 facts and 19 trade fields; a
  strict allowlist compare against the official v2 run (0 differences) is what made it safe to adopt. (A005)
- **Price-path outcomes before simulated P&L.** 23 of 34 stop-losses never touched the strike, which the
  model P&L alone could not show. Judge entry changes on the full-horizon fields first. (A005, D002)
- **A conversion convention can flip a conclusion.** Scaling the fill instead of the price before slippage
  turned hold-to-close at 1/1.71 from −101 into +129. State the convention next to every sensitivity number.
  (E004 design review)
- **Exit pricing matters as much as entry pricing.** With identical entries, net P&L ranged from −5,066 to
  +3,270 and its sign followed the mark error relative to the entry error. A real-fill ratio measured at entry
  says nothing about marks. (E004, A006, D011)
- **Fix the classification rules before the run.** Defining per-cell tests, ties, empty groups and the overall
  verdict in advance left no room to choose a reading after seeing the grid. (E004)
- **A subgroup difference among selected trades is not an intervention effect.** Version 3's later entries
  looked safer than its 10:00 entries (A005), but moving the start to 10:30 made the same days' entries worse
  (E005). Test a timing idea with a full re-run on matched days, not by comparing the trades a rule already
  picked. Selection is one explanation; a later entry also changes market conditions, side, strikes and time
  to expiry. (A005, E005, A007, R008)
- **A fixed clock time is not a market condition.** Waiting a fixed time did not improve entries. Look at
  signal reliability and market conditions instead; this is a research direction, not a finding. (R008)
- **A rejected experiment is a result.** It prevents a change that looked plausible and limits overfitting;
  do not follow it with a search over nearby parameter values (e.g. other fixed start times). (R008)
- **Check that the mechanism under test actually happens.** E009 meant to filter short-lived signals, but
  version 3's signals almost always persisted: confirmation removed one trade per period and acted as a
  5-minute delay. Count how often a rule would bind before reading its outcome. (E009, A008)
- **An ablation at a fixed threshold also moves entries.** Removing a rule's points did not only drop trades:
  on many days the strategy opened later, sometimes on the other side, and those replacement entries were worse
  (E003: 8 of 11 and 13 of 20 worse at 60 minutes). Report removed and replacement trades separately; in E005,
  E009 and E003 alike, entries later than version 3's first eligible step were worse. (E003, A009)
- **Keep real-data sanity checks outcome-free until the official run.** In E007 an implementation check of the
  script printed version 3 outcome figures, which revealed the likely verdict before the run. Verify counts,
  dates and signals on real data; leave price-path and P&L fields out until the criteria have been applied.
  (E007, A010)
- **Replacement entries carry a cost of their own.** In all six ablation and timing arms and both periods,
  replacement entries finished closer to the short strike than the trades they replaced more often than not, but
  no mechanism (timing, side switch, strike distance) passed the fixed rules. Any rule that blocks entries must be
  judged with the filter view and the replacement view kept apart. (D012, A011)
- **A correlation among selected trades can shrink on a wider, time-matched sample.** RV/IV correlated 0.37 with
  the negated minimum distance in EM (positive = the spread came closer to the strike) among version 3's
  development trades, but only 0.13 within fixed entry times on all dates, and the sign reversed in the reference
  period. Test a hypothesis found in selected trades on a sample that
  removes the selection and holds entry time fixed before treating it as a condition. (D010, A005, A012)
- **Check predictor coverage at the times the strategy actually trades.** A 30-minute predictor does not exist at
  10:00, version 3's main entry time, so any condition on it could not touch most entries. (D010, A012)
- **Wider swings are not drift.** RV/IV related to how far SPX travelled within the session, not to where it stood
  30–120 minutes later or at the close. Name the outcome a mechanism should move before testing it. (D010, A012)
- **Count coverage on the facts, not on their inputs.** D005's first coverage table counted raw inputs and
  overstated the facts available at 10:00; a missing trace row or `emDay` removes a fact even when the raw file has
  everything else. Recount in the form the rule will see it. (D005 reviews, A013)
- **Check that an input is as of the decision time.** Six market summaries were stamped after 10:00 or on another
  date, and 77 of 148 files had no 09:30 candle. Verify timestamps and sources before calling a fact "known at
  10:00". (D005, D013)
- **A two-condition rule thins the sample fast.** K2 combined a gap with an opening move at tercile cuts and was
  left with 10–16 dates and 5 trades per side, below the fixed minimums before any outcome was read. Check the
  binding counts of a conjunction in the design. (D005, A013)
- **A consistent direction below the fixed strength is not a finding.** The previous day's range pointed the
  expected way on every measure but reached 1.70× against the 2× fixed in advance, on 9 against 10 breaches. Record
  it, do not lower the bar, and do not open held-out data to rescue it. (A013)
- **Check that a timing measure's scale is neutral across the day.**
  - The delta-0.10 strike's median distance falls from 1.62 EM60 in the 10:xx bucket to 0.77 in the 14:xx bucket.
    The 13:xx median (0.98) is already within a 1.0 threshold.
  - M001's timing test (B1) compared v3's mostly early entries with random times of day. Its pre-set EDGE therefore
    mixes timing with the strike's starting distance, and the two cannot be separated.
  - At the design stage, check the scale's drift across the day from entry-time values. Match the time of day, or
    use a scale tied to the strike rule. (M001, A015)
- **Test the strategy against simple benchmarks.**
  - The changes tested earlier did not advance: E003, E005, E007 and E009 were rejected, D005 stage A was
    INCONCLUSIVE, and D014's strike shift was NOT SUPPORTED.
  - M001 then compared v3 with simple benchmarks and did not establish an incremental advantage for its scoring.
  - A benchmark comparison tells whether a strategy's rules add anything beyond simple choices. (A015)
- **M001 summary (development, price paths, for future sessions):**
  - direction A1: this sample shows no edge over a random side (p 0.69). A2 is descriptive, on 7 discordant
    entries;
  - no-trade C1: this sample shows no edge (p 0.87);
  - timing B1: EDGE by the pre-set rule, but it mixes timing with strike distance;
  - D: v3 has the highest M per trade among the listed benchmarks (descriptive).

  Do not retest these on the same data without new evidence. (A015)
- **Separate direction from risk.** In M002 no indicator, not even the VWAP deviation v3 follows, predicted the
  direction of the next 60 minutes or of the move to 15:45, while six predicted the size of the coming excursion
  beyond recent realized volatility. Test the two questions separately before building rules on either. (M002, A016)
- **Check a normalized outcome in a raw scale too.** Dividing by EM puts VIX into the outcome. M002 required each
  result to hold in percent of SPX, with a control free of VIX, before calling it a candidate. (M002, A016)
- **M002 summary (development, price paths, for future sessions):**
  - direction: no CANDIDATE; VWAP benchmark NONE (ρ̄ 0.036); WEAK `tickMean30m` 0.094, `addChange15m` 0.089,
    change from open, `spxChange30mEm`, wall skew; range position INSUFFICIENT (≥ 0.95 with VWAP in every cell);
  - adverse move: CANDIDATE opening range 0.347, VIX 0.224, |30-minute move| 0.200, |30-minute VIX change| 0.200,
    |VWAP deviation| 0.121, |ADD| 0.121; NONE trend efficiency, |TICK mean|, nearest wall;
  - gamma: lower median excursion on positive-regime days in all 8 cells (descriptive).

  Candidates are hypotheses; do not retest the WEAK or NONE features on the same data without new evidence. (A016)
- **Count a rule's effect on the real entries before designing around it.** M003's first idea, an SPX impulse toward
  the short strike, fired on 279 window steps but on none of v3's 69 existing entry steps. That alone does not prove it would
  change no trade: a veto can break a tie at a step where v3 did not enter. Count the hits on the real entries,
  and replay the trace for tie breaks, before building a rule. (M003, A017)
- **Split a veto into avoidance and replacement.** E015's −234.64 in the base cell was −85.12 from removing the
  original entries (6 of 7 were take-profits) and −149.52 from the delayed replacements. The replacements were worse
  than not trading in all four pricing cells. Without the split, the one cell where E015 beat v3 would have looked
  like support. (M003, A017)
- **Check entry identity before reading P&L.** E015's script first checked the dates, a regenerated preview, the
  expected changes and each cell against its base, using entry identities only. Only then did it read P&L, in
  two reconciliations: the control against the baseline, and the unchanged days. Scoring came after all 12
  checks. This kept the result from being shaped by what the P&L showed. (M003, A017)
- **E015 summary (development, simulated pricing, for future sessions):** a −10 side veto when VIX and ADD both
  moved against the side over 15 minutes. REJECTED; only trade frequency passed. It delayed 7 entries (two switched
  side and both hit stops; the five same-side delays netted +4.28). Do not retest it, or a variant of its point
  value or inequalities, on the same data without new evidence. (A017)
- **A replacement can hurt through what it adds, not what it removes.** E016 removed v3's 12 original entries on the
  changed days (net −198.72 in the base cell) and placed 17 of its own (−929.76). It was below v3 in all four
  pricing cells. Report removal and addition separately, per class. (M004, A018)
- **Check new engine facts against an independent computation before reading P&L.** E016's three momentum facts
  were compared on all 6650 development steps with an exact-label candle preview (presence and value), and v3's
  decisions with the baseline step by step. Only then were the P&L reconciliations run. (M004, A018)
- **E016 summary (development, simulated pricing, for future sessions):** momentum exhaustion (previous 10 minutes
  ≥ 0.16 emDay in the trend, then momentum down by ≥ 0.16) replacing v3's static exhaustion rules. REJECTED; only
  trade frequency passed; changed days 7 better, 11 worse; the four side-switch days carried about −420 of the −731.
  Do not retest it, a threshold or state variant of it, or a removal-only variant chosen from these results, on the
  same data without new evidence. (A018)
- **Check which state a rule actually fires on.** E016 was meant to catch trend exhaustion, but 81.7 % of its 208
  activations were stalls, 16.8 % reversals and 1.4 % deceleration. Report activations by state before reading
  outcomes, and name the rule after what it fires on. (M004, A018)
- **A pass can come mostly from what a rule stops doing.** E017 passed all eight criteria, but in the base cell
  removing v3's original entries on the changed days gave +442.47, while E017's own entries there gave −127.01 (the
  10 added trades −199.38). Its own entries were net negative in three of four pricing cells. Report removal and
  addition before reading a pass as support for the mechanism. (M005, A019)
- **Moving entries earlier changes the strike's starting distance too.** E017's gain was concentrated on late v3
  entries moved into the morning, where the delta-0.10 strike starts farther away in EM terms (M001). Validation of
  such a rule needs a timing-neutral check. (M005, A019)
- **E017 summary (development, simulated pricing, for future sessions):** persistent-momentum continuation (both
  10-minute windows with the trend, |net 20 min| ≥ 0.23 emDay) replacing v3's static exhaustion rules.
  PENDING_VALIDATION; all eight criteria pass; +315.46 against v3 in the base cell, above v3 in all four cells; 16
  better and 11 worse changed days. Not adopted; do not tune it on the same data. (A019)
- **A development pass can rest on a feature of the period.** E017's development gain sat on late v3 entries moved
  into the morning (+586.97 on 7 days with v3 at or after 12:00). The reference period had one such day, and there
  E017 was 284.32 below v3 and NOT VALIDATED. Check before validating whether a gain depends on a situation the next
  period may not contain. (M005, A020)
- **Bind an approval to its inputs.** The E017 reference preview was approved by SHA-256, together with the
  fingerprints of every run, the baseline and every candle file. Scoring rechecked them before reading P&L, so the
  approved evidence and the scored evidence are the same. (A020)
- **A git worktree can break the build's dirty flag.** The git-commit-id plugin marked a clean worktree build as
  dirty, and the stage 1 check refused the runs. Build validation runs from a full clone. (A020)
- **E017 summary (for future sessions):** P20 persistent-momentum continuation replacing v3's static exhaustion
  rules. PENDING_VALIDATION on development (A019), NOT VALIDATED on the reference (A020): 477.00 vs 761.32, profit
  factor 1.443 vs 2.100, 6 better and 7 worse changed days. Do not retest it or a variant of it on 04-01..11-24
  without new evidence. (A020)
- **Read an added-trade loss narrowly.** E017's added trades lost in both periods (17 days, −249.47 in the base
  cell). That says the days this rule picked were poor entries. It does not show that v3's no-trade days in general
  have predictive value. (A020)
- **The period matters more than the rule so far.** v3 itself made −475.14 in development and +761.32 in the
  reference, while E015–E017 changed it by roughly ±300 or less. A single-rule change of that size may not be
  detectable on one period of about 50 trading days; M006 estimates how much data is needed. (A020)
- **The sealed holdout is small.** On 2026-12-03 the data after 2026-11-24 has 5 trading days. Independent
  validation of a new candidate needs forward data, and M006 sets how much, not a guess. The opened data
  (2026-04-01..11-24) serves exploration only. (A020)
- **Incremental entry-rule experiments are paused** (user, 2026-12-03) until the power analysis (M006) is done.
  The strategy architecture (direction, risk, entry timing) is reconsidered after it. (A020)
- **Fix the evidence bar before the candidate.** M006 showed that one ~50-day period with the eight criteria cannot
  detect gains of the size studied (A021). For the next candidate the user fixed, in advance: a one-sided paired
  5-day block bootstrap on the base-cell daily difference, adoption only with p <= 0.05 and an observed mean of at
  least +8 USD per valid day plus the eight criteria, over 250 consecutive valid days with one decision at the end.
  Those values are research choices, not M006 optima. (A021)
- **E018 summary (for future sessions):** M008 modular entry: market state, move-away direction, impulse risk and
  the first eligible step 10:00-12:00, as version 18 (`ModularOdteStrategy`). NO-GO on the opened data (A023): mean
  d -2.67 per valid day in development, -12.19 in the reference; combined net -589.62 vs 286.18; 7 of 8 criteria
  fail. Decision (user, 2026-12-03): REJECTED (NO-GO), v3 retained; E018's direction rule and its swap are closed
  on this data; no new entry-architecture candidates on the opened 146 days; the modular classes stay as research
  infrastructure. (A023)
- **A direction rule whose result against v3 flips sign between periods is not supported for adoption.** In this
  comparison, swapping E018's direction (A3) was ahead of v3 in development (+7.91 per day) and behind in the
  reference (-18.62). Before building a candidate on a direction fact, check in an outcome-free diagnostic that it
  behaves the same way in both periods. (A023)
- **A module that never acts is not tested.** At the frozen thresholds, state and risk changed 4 and 2 days of 146,
  so E018 was in effect "direction at 10:00". Report how often each module decides in the preview, and read the
  ablations only for the days it decided. (A023)
- **A by-hour comparison of two strategies does not isolate entry timing.** v3's hour-10 entries made +612.82;
  E018's 133 hour-10 entries lost -589.62 with a higher near-strike rate (21 % vs 14 %). The two groups differ in
  days, sides and minutes at once, so the effect of entering early is not estimated. (A023)
- **A larger loss in the reference period is exploratory, not validation.** E018's deficit was larger in the
  reference (-12.19 vs -2.67 per day). Both periods are opened data, so this is recorded as a same-direction
  exploratory result. (A023)
- **A clean clone with core.autocrlf rewrites committed text files.** Bind an approval to the committed blob
  (`git show <commit>:<file>`), not to a checkout, when the hash is over raw bytes. (A023)
- **Research state after M008 (user, 2026-12-03):** v3 is the official baseline; forward data collection
  continues; the data after 2026-11-24 stays sealed. No entry-rule search or parameter optimization on the opened
  146 days. Option pricing calibration (D016 on hold, D003, D011) and the M008 review minors are deferred; the
  simulated pricing model and the four cells stay in use. The A021/A022 protocol is unchanged, and its 250-day
  window counts only from the first open after a candidate is frozen; a candidate is not frozen merely to start
  it. Next: M009, a risk-driven thesis. (A023, M009)
- **Check what the protocol allows a mechanism to gain before designing it.** Under C6 a gate that only removes
  v3's trades can drop at most 20 % of them, so reaching +8 USD per valid day needs the removed trades to average
  roughly -53 USD, which is mostly losers. Do this arithmetic from published aggregates at design time, without
  new data. (M009)
- **Judge a remove-only gate by the net P&L of what it removes, period by period.** E019's removed v3 trades netted
  -134.05 in development and +156.58 in the reference (all three winners), so the pre-set bound of <= 0 failed. In
  this sample E019 lost less in development and earned less in the reference. The removed trades' win rates (E019
  5/7, A1 9/13, A2 40/56, against v3's 69.4 %) are descriptive and showed no clear separation; the net combines
  frequency and size. (A024)
- **Range and VIX-change facts carry no direction.** 6 of E019's 7 removals were bear call spreads, but `rangeEm`
  measures the size of the range and `vixChange` the VIX change from the open; neither says which way SPX moved.
  Whether adverse-move risk differs by side is an untested hypothesis; it needs an outcome-free diagnostic, not a
  candidate built on the opened data. (A024)
- **Research state after M009 (user, 2026-12-03):** E019 REJECTED (NO-GO), not frozen; v3 stays official; no new
  candidates on the opened 146 days; forward data collection continues; the seal arrangement continues; no
  candidate is approved for freezing, so the 250-day A021/A022 window has not started. M009 is closed. (A024)
- **Run the jar with the JDK it was built for.** The default `java` on PATH (17) refuses the Java 25 class files
  before the application starts. Use `"$JAVA_HOME/bin/java"` in run drivers; a failed launch leaves no result and is
  not a run. (A024)
- **Diagnose the existing strategy before building a new candidate.** M011's Phase 1 on existing records pointed
  to the exit logic and to pricing credibility, a clearer direction than the series of entry-rule candidates
  (E013-E019). (A025)
- **A real-fill ratio is a sample statistic, not a calibration.** On 21 user-chosen positions the median real / model
  mid entry credit was 0.578, but 0.567 in April, 0.607 in May and 1.019 in July. Do not apply it as a uniform
  correction to the model or to backtest P&L; whether the gap is stable across market periods is an open question.
  (A025)
- **Without bid/ask quotes, model error and execution cost cannot be separated.** The entry difference between a
  real fill and the simulated mid is not slippage by itself, and it must not be counted once as a pricing
  correction and again as an execution cost. (A025)
- **Keep counterfactuals on the same basis as what they are compared with.** The base cell's 34 stops lost -2983.20
  net, while holding to expiry was +233.16 gross at the 15:55 proxy; the second is descriptive only and is not X1's
  expected gain. Fewer stops can also mean larger tail losses, so an exit change is judged on tail and drawdown, not
  only on the stops it removes. (A025)
- **Record every hash the result file does not hold.** The scoring result lists the runs and the strategy config;
  the pricing config and the JAR actually used are recorded in the analysis, from a clone with core.autocrlf=false
  so that each file equals its committed blob. (A025)
- **Research state after M011 Phase 1 (user, 2026-12-03):** v3 stays official; M011 Phase 2 runs E020 / X1 only
  (X2 not run), 8 runs, approved X1 definition, pricing model and criteria unchanged, exploratory only; pricing
  credibility is the first open problem but the model is not changed and E020 is not blocked; M010 is DRAFT /
  DEFERRED; forward data collection, the seal arrangement and the A021/A022 protocol are unchanged. (A025)
- **A later stop trades many small losses for a few large ones.** E020 waited for the short strike instead of the
  2 x credit mark: the 22 M stops became take-profits (+2689.55 in the base cell), but the 12 L stops exited at the
  strike for -365.36 on average instead of -102.50, and the net was -131.88. Judge an exit change by the trades it
  makes worse, not only by the stops it removes. (A026)
- **An after-the-fact label is a diagnosis, not a decision input.** M (no strike touch later that day) is known only
  after the close; it does not show that a stop was unreasonable when taken, and at that moment an M stop and an L
  stop look alike to the mark rule. (A026)
- **A favourable pricing cell is not evidence for a rule.** E020 gained only in cell 0.6-1.0, where low entry prices
  against higher marks make v3's mark stop fire most often; elsewhere it lost. Drawdown also did not move the same
  way everywhere (lower in 0.6-1.0's reference and whole period). (A026)
- **Research state after M011 (user, 2026-12-04):** A025 and A026 APPROVED; E020 REJECTED (NO-GO), not frozen, its
  implementation and original results kept as the record; M011 complete and closed; X1's touch distance, a stop
  buffer and the stop multiple are not tuned on the opened 146 days; v3 stays official; the pricing model, M010
  (DEFERRED), the seal and the A021/A022 protocol are unchanged. (A026)
- **Find a script's dependencies by following them, not from `sys.modules`.** Helpers loaded with importlib are not
  registered there. M015's first coverage bound only the main script, and a test that registered the modules itself
  hid it. Check the binding in a fresh process, and verify a provenance repair with an item-by-item rerun. (A029)
- **Matching on a tercile leaves distance inside the tercile.** PRESSURE events sat at 0.105 EM60 from the boundary
  and their controls at 0.182, so part of a "behaviour" effect can still be proximity. Report the matched
  covariates' event and control means next to every effect. (A029)
- **A point estimate at the minimum effect is not a result.** H2's +0.151 met the 0.15 minimum, but its Holm p was
  0.039 > 0.025. Without its 5 most favourable days it fell to 0.092, and it was NOT ROBUST across strata. Compare
  the Holm-adjusted p with α once; do not compare it again with a step-down threshold. (A029)
- **A majority of favourable days can still average to zero.** FAILED_BREAKOUT was favourable on 61 % of event
  days, but a few large adverse moves cancelled them. For a credit spread the tail decides, so no rule follows from
  a share of days. (A029)
- **A state seen at a stop is not an early warning.** 24 of 34 stops were BROKEN-TOWARD, but 11 of them entered the
  state at the stop step itself. Any exit study needs the warning time, the P&L when the state appears and its
  frequency in winning trades: all trades, not only the stops. (A029, M016)
- **Research state after M015 (user, 2026-12-04):** A029 approved in principle; M015 CLOSED — NO SIGNAL (H1, H2, H4
  NO SIGNAL; H3 INSUFFICIENT EVIDENCE; shrinking pullbacks INSUFFICIENT OBSERVABLE EVIDENCE). Phase 4 NOT EXECUTED
  / DEFERRED (Q3 not evaluated) and Phase 5 NO CANDIDATE. "Boundary Pressure Beyond Proximity" is recorded as a
  future hypothesis, not opened. No E022; v3 and the VWAP rule are unchanged. M016 Conditional Early Exit & Loss
  Progression is next, design only. M017–M019 stay in the backlog. (A029)
- **Cutting losses is not enough; the cost on winners decides.** M016's C cut 1188.63 from the 22 stops it reached
  and lowered the drawdown and the loss tail. It also exited 25 winners, which gave up 1782.62, so the net was −593.99.
  Every exit at a loss turns a recovering winner into a loss. Measure loss reduction and profit sacrifice together,
  per trade. This rejects the current exit definitions, not active risk management. (A030)
- **An entry score is not automatically a holding monitor.** Held-side score < 5 held on 51 % of held steps. 54 of
  the 74 trades that reached it recovered, and 39 of the 56 items lost at C's triggers were VWAP-side. The score may
  track short-term price moves rather than a loss of the entry case. It both ended trades that would have won and
  blocked useful exits: in two of v3's worst five, B fired but the score stayed at 5. This is not proof that every
  entry condition is unfit for holding. (A030, M020)
- **Two lenses on one price move are not two signals.** Every C trigger came with SPX moving toward the short strike,
  and the lost items were mostly VWAP-side. The score's drop and the mark's rise may reflect the same move, and no
  incremental value of using them together was shown. This is an association, not a cause. Check the overlap before
  combining conditions. (A030)
- **A 5-minute rule cannot reach a 5-minute loss.** The largest stops grew within one step, or within 10 minutes of
  entry, before a two-rise confirmation could exist. In cell 0.6-1.0, 43 of 81 stops came at +5 minutes from the
  pricing scale alone. State the reach of a rule before testing it, and read scale effects as pricing, not market.
  (A030, M021)
- **Research state after M016 (user, 2026-12-05):** A030 APPROVED; M016 CLOSED — NO ADVANTAGE / NO JOINT VALUE (A, B,
  C NO ADVANTAGE); no candidate; the score and CLR thresholds, the worsening count, the historical-maximum condition,
  the mark thresholds and the combinations are not retested; the code stays as a descriptive tool. M020 and M021 are
  registered as backlog. M017 Late-session Risk Management is next, design only. v3, the A021/A022 protocol and the
  seal are unchanged; M018 and M019 stay in the backlog. (A030)
- **Keep hash-bound research records byte-for-byte; check what git stores.** The M016 probe results were written
  with CRLF, and core.autocrlf normalized the committed copy to LF, so the commit no longer matched the recorded
  SHA-256 (fixed in af3f542 with a narrow .gitattributes -text rule). For any file bound by SHA-256: let no tool
  normalize it; hash the staged bytes before the commit; verify from a clean clone after it; never change a recorded
  hash to hide a change. Hash the file bytes, not the git object id. A format such as UTF-8 + LF can be set for new
  outputs, but only before they are first written and hashed; bound historical files are never converted. (A030)
- **A risk rule's value depends on its reach.** M017's late-session exits could act only on positions still open at
  15:00: 4 of 111 in the base cell, 6 distinct trades across the four cells. However large the per-trade effect, such a
  rule can change v3 only a little, and the result can be relied on only a little. Count the trades a rule can reach
  before judging its value. (A031)
- **The positions that reach late in the session may be selected by the exit rules.** Every position still open at
  15:00 was near its short strike (D3 <= 1.0). Positions far from the strike may already have reached the take-profit.
  This is a question for future research, not a verified cause. (A031)
- **A dynamic rule must add value over a simple fixed rule.** M017's B (remaining-EM distance) and A (fixed 15:00 exit)
  were identical in trades, times, fills and P&L, because every survivor met B's condition. A complex rule needs
  variation that separates it from the simple one; when the data has none, it shows no incremental value. Do not
  change a threshold to create that variation. (A031)
- **Late-session results are sensitive to the pricing assumptions.** On 2026-04-15 the same market path reached the
  take-profit in one pricing cell and the stop in another. Do not confirm a risk-management mechanism from a single
  pricing scenario; read model marks with the raw SPX path, the actual strike distance, the remaining-EM distance and
  several scenarios. This is not confirmed real-market P&L. (A031)
- **Less risk exposure is not better performance.** Exiting at 15:00 shortened holding, but in the base cell all 4
  affected trades went on to take-profits: no loss was reduced and 188.42 was given up. Weigh the loss avoided against
  the profit sacrificed. (A031, A030)
- **Validate group membership and required state before accessing group-specific fields.** M017's report-table script
  read the 15:00 state before checking that a trade was in HELD_PAST_1500, so one invalid input stopped it through an
  uncontrolled TypeError instead of its own check. It still failed closed, and the formal tables reproduced byte for
  byte; the defect was recorded and not fixed. In future report and verification code: check the trade's identity and
  group, then that the required fields exist, then compare values; give a controlled, explicit error for invalid
  input; keep fail-closed and create-only behaviour; and include a synthetic invalid-input test for each guard. Code
  that reuses this logic fixes it in the new implementation. (A031)
- **Research state after M017 (user, 2026-12-05):** A031 APPROVED; M017 CLOSED — NO ADVANTAGE / NO DYNAMIC VALUE (A and
  B NO ADVANTAGE), main limitation INSUFFICIENT REACH; valid for the current v3, definitions and opened sample only;
  it does not show that late-session risk, a 15:00 exit, remaining EM or gamma risk management has no value. No
  candidate; v3 and the 15:45 Mandatory Exit are unchanged; no other start time, threshold or parameter search. The
  code stays as a diagnostic tool. M018 14:00 Entry Cutoff is next, design only. M019–M021 stay in the backlog; the
  A021/A022 protocol and the seal are unchanged. (A031)
- **Rule reach bounds a rule's value.** M018's 14:00 entry cutoff could act only on entries at or after 14:00: 2 of
  111 v3 trades, both development-period CALLs. A rule that reaches so few trades can change v3 only a little, and its
  result can be relied on only a little, whatever the per-trade effect. Count the trades a rule can reach before
  judging its value; M017 (4 of 111) and M018 (2 of 111) both ended with INSUFFICIENT REACH. (A032, A031)
- **Judge a time-based constraint against the strategy's actual time distribution.** 59 of 111 v3 entries are at
  10:00, the latest retained entry is at 13:05, there are none at 13:10-13:55 and only 2 at or after 14:00; only 4 of
  111 positions are still open at 15:00 (M017). For the current v3, late-session entry and holding rules have little
  to act on. Another strategy version may distribute its trades differently, so this is a property of v3, not of
  late-session rules. (A032, A031)
- **No affected trade in the reference period means no cross-period evidence.** M018's reference period had no
  REMOVED trade, so its REMOVED net was 0, R2 failed by construction and ADVANTAGE was unreachable before any outcome
  was read. A zero change is not an improvement. Check the per-period coverage counts before scoring and say in
  advance which labels remain reachable; do not change a criterion or a period to make one reachable. (A032)
- **A Remove-only counterfactual can replace a full backtest, but only after the mechanism is verified.** v3 runs each
  day independently with at most one trade per day, so removing a trade (the day becomes NO_TRADE) changes no other
  trade and the candidate is exactly v3's retained trades. M018 verified this at source level before coverage and
  per trade record at scoring (entry <= exit <= 16:00, one trade per day, identities equal across cells, retained
  records unchanged). Without those checks the shortcut is not exact. (A032)
- **Separate the raw model price, the scenario gross credit and the entry fill, and never deduct costs twice.** In
  the engine, entryPrice is the unscaled model price in every cell; a scenario cell's gross credit is
  min(width, a x model price) and its fill is that minus slippage. Gross credit = fill + slippage (checked against
  the formula, never by applying the multiplier again); net entry credit = fill. The round-trip cost is a uniform
  assumed burden (10 USD here, slippage only) and is never deducted from the recorded net P&L again. (A032)
- **A late entry's result may come from the day that produced it, not from the time.** With one entry per day, a
  trade at or after 14:00 marks a day on which no setup qualified earlier. Its outcome mixes the time of entry with
  the market conditions and v3's own selection. Do not attribute it to time itself. (A032)
- **M018's economic finding is one stop loss.** Removing the two late trades raised the base net by 151.48 (286.18 to
  437.66) and lowered the maximum drawdown by 189.82, but almost all of it is the 2026-06-17 stop, 5 minutes after
  entry (75.6-86.1 % of the absolute contribution in every cell); without it the removal costs 38.34 in the base
  cell. Both late entries had a lower credit (54.29 and 52.10 USD against a retained median of 64.26) and a higher
  cost share (18.4 % and 19.2 % against 15.6 %), inside the retained range, and were closer to the short strike in EM
  (0.52 against 0.70). Two trades support no general claim about late-session credit or risk. (A032)
- **Research state after M018 (user, 2026-12-05):** A032 APPROVED; M018 CLOSED — MIXED / INSUFFICIENT REACH (R2 failed
  by construction, R4 failed, R3, R5 and R6 passed, R7 descriptive); valid for the current v3, definitions and opened
  sample only; one of the two late outcomes was partly known before scoring. No candidate, no E-series experiment; v3,
  the entry window and the 15:45 Mandatory Exit are unchanged; no other cutoff was tested. The 14:00 cutoff stays a
  studied design direction with its full results, and the code stays as a diagnostic tool. M019-M021 stay in the
  backlog; the A021/A022 protocol and the seal are unchanged. (A032)
- **Verify provenance before parsing anything.** In E008 Phase 2 one pinned run file was parsed for its strategy keys
  before its SHA-256 was checked. The hash matched afterwards, but the order was wrong, and the user accepted it only
  as a recorded ACCEPTED PROCESS DEVIATION, never as compliance. Order every study as verify provenance → parse →
  project → coverage → execute → score, and stop on any new provenance deviation. (A033)
- **A randomized control answers a different question from an ablation.** Removing ADD (v22) raised the base net by
  508 USD, yet real ADD ranked only 0.363 against ADD shuffled across days. The ablation changes the whole entry
  selection (fewer trades, later and opposite-side replacements); the shuffle keeps a point of the same frequency and
  asks whether its placement carries information. Report both; neither alone measures a rule's value. (A033)
- **A rank in a randomization distribution is not a p-value, and no difference is not equivalence.** E008's labels
  describe v3's position among 1000 seeds on the same sessions. They neither prove ADD useless nor make any seed a
  candidate; no seed is recommended. (A033)
- **Fix the reach decision before any economic result.** E008 recorded REACH ADEQUATE before Phase 3 economics and
  never changed it. Adequate reach means enough real decision changes, not adequate power, independent samples or
  forward-validation power. (A033)
- **Count the decision-binding trades before judging a scoring rule.** 57 of v3's 111 trades open only because of
  ADD's point; they lost 531 USD while the other 54 made 817, and held 78 % of the stop overshoot. A point that is only
  "triggered" is not one that decides the entry. The grouping is observational, and the sign of the binding group's
  net changed with pricing (+478 in a1.0-b0.6). (A033)
- **Period reversal limits every conclusion on this sample.** Removing ADD improved development and worsened reference
  in all four pricing cells; real ADD ranked 0.170 against the shuffle in development and 0.851 in reference. A
  result that flips between the two opened periods supports further investigation, not a rule change. (A033)
- **State formal and descriptive tolerances and cross-check them.** E008's formal ranks used 1e-6 on exact fractions,
  its descriptive counts 1e-9 on floats. A closing check found one tie in one path measure (rank 0.6945 against 0.695)
  and no endpoint difference. State the tolerance next to every count. (A033)
- **Large research data need a second verified copy.** E008's 8,063 Phase 3 files (about 722 MB) exist only on drive
  C:; only the small records are in the repository. Record BACKUP NOT AVAILABLE as a known risk until a verified second
  location exists, and keep create-only storage manifests so any later change is detectable. (A033)
- **Research state after E008 (user, 2026-12-06):** A033 APPROVED; E008 CLOSED — MIXED / INCONCLUSIVE (M4), REACH
  ADEQUATE; v22 EXPERIMENTAL / NOT ADOPTED; v3 unchanged and the official baseline. ADD is PRIORITY FOR FURTHER
  INVESTIGATION: no early deletion, no weight increase, no random seed. Next: E022 ADD Confirmation Threshold & Neutral
  Zone (design revision 0 approved; implementation and synthetic tests authorized). M019-M021 stay in the backlog; the
  A021/A022 protocol and the seal are unchanged. (A033)
- **Synthetic fixtures must match real historical artifact contracts.** E022's first Phase 2A stopped because the code
  looked up E008's storage manifest under a `phase2/` prefix that the real manifest does not use; the unit-test
  fixture had been written with the same prefix, so code and fixture shared the wrong assumption and mutation testing
  (which only checks that tests notice changes to the code) could not see it. When new research reuses a historical
  file, test the reader against the real file's schema, relative-path convention, required fields, version, hash
  representation and storage-root semantics: a small committed non-economic projection of the real record is enough
  (E022 design §22.11).
- **A test's expected value must not come from the thing under test.** E022's second Phase 2 stop: the engine prints
  an abbreviated commit, the code demanded the full one, and the end-to-end test took its expected commit from the
  same run manifest, so it could not fail. Take the expected identity from an independent source (the Git object
  database or the bindings) and use real engine output, in the same way as the stored-artifact lesson above (E022
  design 22.12).
- **ADD rule strength (E022, A034).** A numeric confirmation threshold can matter more than the sign of a signal: with
  a +-150 neutral zone the base net rose 286.18 -> 371.32 but only 12 days changed, the reference period went
  -6.82 and one day carried the result (R3 and R8a failed, INSUFFICIENT REACH). The result is MIXED, not a candidate.
- **Non-monotonic quality.** The 57 ADD-binding trades do not improve steadily with strength: 500-1000 was worst
  (-426.25, 17 trades), above 1000 positive (+265.62, 13 trades). The aggregation S <= 1000 (44 trades, -796.66) is a
  post-hoc description, not a test, and no causal advantage of strong ADD is shown.
- **Sensitivity is not selection.** +-500 met every descriptive check (+349.13, reference +97.91, 4 of 4 pricing,
  105/111 trades) and is recorded as a PROMISING EXPLORATORY FINDING that REQUIRES INDEPENDENT VALIDATION. It was not
  the primary candidate, so it is not promoted, and rescoring the same 146 days is not independent validation.
- **Entry reselection cost.** Raising the confirmation threshold delayed 9 of 12 changed entries in the same
  direction and cost -131.25; the gain (+216.39) came from 3 opposite-side replacements. Three cases do not justify a
  reverse-direction rule (compare D012).
- **Direction versus eligibility.** Whether to trade and which side to choose may need different mechanisms; nothing
  here proves that, it is a future hypothesis (M020).
- **Reach limits a combined gain.** A combined improvement can rest on a handful of reference days (arm C: 2 changed
  reference days, frozen minimum 3). Keep the INSUFFICIENT REACH limit next to the result and do not re-judge reach
  after seeing the economics.
- **A threshold can change a contaminated day's score, not the data.** 2026-06-30 (L3) contributed -21.68 to arm C,
  so the contamination caveat did not trigger; this says nothing about whether contamination has no economic effect.
  Threshold effects do not replace data-quality validation.
- **Historical artifact compatibility (E022 STOPs).** Two formal STOPs and one script defect, kept apart: (1) the
  storage-relative path assumption (STOP r1), (2) the short versus full Git commit representation (STOP r2), and (3)
  `java -jar ... --version` starting the service and hanging (a clone-script defect, not a STOP). Test fixtures must
  not copy an unverified interface assumption of the code (see the two lessons above).
- **Verify a ratio's definition before quoting it.** The Phase 3 review quoted "about 78 %" for +-500 against
  removing ADD; the defined capture ratio (arm - v3) / (B - v3) is 68.7 % (D 37.9 %, C 16.8 %). 78.4 % was E008's
  trade retention. A closing script now recomputes every quoted figure from the frozen records (57 claims, 0
  mismatches). (A034)
- **Research state after E022 (user, 2026-12-07):** A034 APPROVED; E022 CLOSED - MIXED, INSUFFICIENT REACH; v23, v24,
  v25 EXPERIMENTAL / NOT ADOPTED; v3 unchanged and the official baseline; E008 CLOSED; A021 / A022 and Track B
  unchanged. Backlog: M021 priority 1, M022 (positive gamma randomized control) priority 2, M023 (+-500 independent
  validation); M019, M020 stay in the backlog. (A034)
- **Event frequency is not event severity (M021).** v25 cut total gross overshoot 16.0% but per stop only 1.5% (24.80 -> 24.42):
  the gain is almost entirely fewer stops (-123.98 of -134.93). Report count and per-event severity separately before reading a
  total as milder losses. (A035)
- **Entry reselection risk (M021).** Blocking an original entry can produce a replacement entry with a different outcome: the four
  new v25 stop days were same-side replacements of v3 take-profits (paired net -476.27, own net -292.66). Identity removal is not
  risk mitigation. Observed on small groups; no wait time or cooldown was searched. (A035)
- **Persistent risk (M021).** After the Development Baseline upgrade 25 of v3's 34 stop days and 5 rapid-10 days remain, identical
  trade and result. An upgrade can leave most of the original risk in place. (A035)
- **Concentration of a total is not higher unit risk (M021).** ADD (500,1000]: v25 has 410.21 overshoot vs 283.34 in v3 because 10 more
  trades sit in the group; stop rate (39.1% vs 39.4%) and overshoot per stop (31.48 vs 31.55) are unchanged. Report trades, stops,
  rate, per stop and per trade together. (A035)
- **Limited feature variation (M021).** 109 of 111 v3 and 103 of 105 v25 trades share one distance / expected-move band, so the
  distance question is UNANSWERABLE; it does not mean there is no relationship. (A035)
- **Pricing sensitivity can change a risk conclusion (M021).** In a0.6-b1.0 v25 overshoot is 16.59 higher although it is lower in the other
  three cells; keep the unfavourable cell in every summary. (A035)
- **File-based provenance (M021).** M021 ran from the working tree and is bound by file SHA-256, not by an implementation commit. Say
  so, never describe it as a clean-clone run, and do not edit an executed script and keep its execution identity. (A035)
- **A reported figure needs its definition (M021).** "-408.86" is a sum over 146 days of (v25 - v3 observed loss); "-476.27" is a
  paired daily difference, not the new trades' own net (-292.66); "66/28/6" is v3 stop trades' loss shares. Closing recomputes them
  from the frozen records in a separate create-only output. (A035)
- **Contract selection interaction (E023).** Changing the target credit changes delta, the short-leg distance, the
  Gamma Wall score, entry eligibility and the replacement entry. The old scoring rules' effectiveness does not carry over to a
  new contract basis. (E023)
- **Practical suitability is not economics (E023).** A G2 pass is not a G3 or G4 pass. (E023)
- **Absolute and normalized risk can disagree (E023).** Dollar risk and risk normalized by entry credit can move in
  opposite directions. (E023)
- **Execution protocol compliance (E023).** The frozen design and every later execution authorization are both binding
  research constraints. When they conflict, or the actual execution cannot meet the authorization, STOP and ask for a
  ruling. Writing the deviation into a record file does not replace the STOP and the human approval, even when no effect on
  the result is expected. (E023, EPD-1)
- **Entry identity is not execution mechanism (E023).** Identical resulting entries do not make the mechanism compliant;
  checking outcomes afterwards does not replace freezing the identity when that was required beforehand. (E023, EPD-1)
- **Evidence eligibility (E023).** Evidence can be accepted or withdrawn run by run. Keep non-compliant evidence, but do
  not use it for a formal evaluation, and do not ignore a deviation because the conclusion would be the same. (E023, EPD-1)
- **A common trading specification is not a strategy (E023).** The 1.10 credit-first conditions may serve future research
  designs; that adopts none of v26, v27 or v28. (E023)
