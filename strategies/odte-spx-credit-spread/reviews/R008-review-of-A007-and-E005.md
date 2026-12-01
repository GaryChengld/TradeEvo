# R008 — Review of A007 and E005 (external review, verbatim)

- Review ID: R008 (the reviewer's numbering; R006 and R007 were not assigned in this repository — the E004 and E005
  design reviews are recorded in their experiment documents)
- Reviewed: A007, E005 result
- Reviewer: another LLM model (external review, provided by the user on 2026-12-01)
- Reviewer's decision: APPROVED WITH COMMENTS; E005 REJECTED; version 4 not accepted; E009 approved for design
- Response by: Claude Opus 5.5 (`claude-opus-5-5`), 2026-12-01
- The reviewer's section 15 is a *recommended* human decision; the user's own decision is recorded in A007

Its text is reproduced below as provided, without the user's one-line preface.

---

# R008 — Review of A007 and E005

## 1. Review Decision

- Review Status: APPROVED WITH COMMENTS
- E005: REJECTED
- Version 4: NOT ACCEPTED
- Official Baseline: V3 remains unchanged
- Next Experiment: E009 — Entry Persistence
- E002 / E006: DEFERRED

Accept the rejection of E005 and proceed with the design of E009.

E005 failed its predefined primary entry-quality acceptance criteria.
There is no justification for adopting V4 or retrospectively changing
the acceptance criteria.

## 2. Assessment of E005 Results

The experiment appears to have been conducted correctly based on the
reported results:

- All eight runs originated from clean commit `2a038b6`.
- The V3 control reproduces the archived V3 baseline exactly.
- All comparison-script checks passed.
- All 25 V3 trades entered at or after 10:30 remain identical.
- No new trades occurred on V3 no-trade days.
- No candidate entries occurred before 10:30.

### Development Period

| Metric | V3 | V4 | Assessment |
|---|---:|---:|---|
| Near-strike exposure at 60 min | 13/69 (18.8%) | 15/67 (22.4%) | FAIL |
| Matched-day improvement | — | 21 better / 27 worse | FAIL |
| Median paired EM difference | — | -0.034 EM | Negative |
| Median paired point difference | — | -5.0 points | Negative |
| Close ITM | 5/69 | 2/67 | PASS |
| Trade count | 69 | 67 | PASS |
| Median initial strike distance | 0.693 EM | 0.693 EM | PASS |

### Reference Period

The adverse direction is consistent with the development period:

- Near-strike exposure increases from 3/42 (7.1%)
  to 10/39 (25.6%).
- Matched-day comparison: 10 better and 23 worse.
- Simulated P&L deteriorates under all four pricing scenarios.

The reference-period results provide additional descriptive evidence
against the candidate, although this period is not independent
out-of-sample validation data.

### Conclusion

Both primary acceptance criteria failed in the wrong direction.

The improvement in closing ITM rate does not override the failure of
the predefined primary criteria.

Simulated P&L is secondary evidence and is not required to justify
the rejection.

E005 should therefore remain REJECTED.

## 3. Research Interpretation

E005 is an unsuccessful strategy candidate but a successful research
experiment.

A005 identified an observational relationship:

    Trades naturally entered later by V3 appeared to have better
    post-entry price-path characteristics.

E005 tested a different question:

    Would forcing the existing strategy to enter later improve
    entry quality?

The answer, for the tested modification and historical dataset,
is negative.

The naturally occurring early-entry and late-entry groups are not
necessarily comparable. They may represent different market
conditions and different types of signals.

This illustrates the selection-bias concern raised in R005.

However, selection bias should not be treated as the only proven
explanation. Delaying entries may also change:

- Market conditions at entry.
- Selected trading direction.
- Strike selection.
- Remaining time to expiration.
- Available trading opportunities.

The important lesson is that observational subgroup differences
cannot directly establish the effect of modifying a strategy.

## 4. Diagnosis D006 — Required Clarification

Do not reject the entire entry-timing research direction.

Separate the original observations from the tested hypothesis.

| Statement | Status |
|---|---|
| V3 entries are concentrated at 10:00 | CONFIRMED |
| Naturally later entries have better performance on some metrics | SUPPORTED |
| Changing entryStart from 10:00 to 10:30 improves entry quality | REJECTED |
| All forms of delayed entry are ineffective | NOT TESTED |

Suggested diagnosis wording:

    The hypothesis that delaying the fixed entry start from
    10:00 to 10:30 improves entry quality is rejected by E005.

    The original observational differences remain valid, but
    they do not establish that later entry itself improves
    trading outcomes.

Do not immediately initiate experiments searching for alternative
fixed entry-start times such as 10:15, 10:20 or 10:45.

Such a search would increase the risk of overfitting without
addressing the underlying market conditions.

## 5. Lessons Learned

Add the following principles to `lessons-learned.md`:

### Observational Differences Are Not Strategy Effects

Performance differences between subgroups of trades selected by an
existing strategy do not establish that modifying the strategy to
produce more trades in the better-performing subgroup will improve
the strategy.

A hypothesis derived from observational analysis must be evaluated
through an independent strategy experiment and full replay.

### Fixed Time Versus Market Conditions

Waiting for a fixed amount of time does not necessarily improve
entry quality.

Future research should investigate whether entry timing can be
improved through market conditions and signal reliability rather
than arbitrary clock-time restrictions.

This remains a research direction, not a validated strategy finding.

### Rejected Experiments Are Valuable

An experiment that rejects a plausible hypothesis contributes to
strategy evolution by preventing unnecessary modifications and
reducing the risk of overfitting.

## 6. Next Experiment — E009 Entry Persistence

APPROVED FOR DESIGN.

E005 and E009 test fundamentally different hypotheses.

E005:

    Wait until a fixed time before permitting an entry.

E009:

    Require the entry signal to remain eligible across consecutive
    evaluation steps before permitting an entry.

The rejection of E005 does not invalidate the E009 hypothesis.

E009 investigates signal reliability rather than fixed entry timing.

### Research Hypothesis

Requiring two consecutive eligible signals in the same direction
may reduce entries caused by short-lived or unstable signals.

This may improve entry quality without requiring all trades to
be delayed until a fixed time.

The hypothesis must be tested, not assumed to be true.

## 7. E009 Candidate Design

Retain both previously proposed candidates.

### Candidate 9a — Pre-window Confirmation Allowed

- entryStart = 10:00
- entryConfirmationSteps = 2
- The 09:55 evaluation may count as the first confirmation.
- No actual entry is permitted before 10:00.
- Earliest possible entry remains 10:00.

Example:

| Time | Eligible Direction | Confirmation | Decision |
|---|---|---:|---|
| 09:55 | PUT | 1 | WAIT |
| 10:00 | PUT | 2 | ENTER PUT |

Candidate 9a is the preferred research candidate because it
preserves the possibility of entering at 10:00.

It provides a cleaner test of signal persistence than a candidate
that mechanically delays every 10:00 entry.

### Candidate 9b — Confirmation Within Entry Window

- entryStart = 10:00
- entryConfirmationSteps = 2
- Confirmation begins only within the entry window.
- The 09:55 evaluation cannot count.
- Earliest possible entry is 10:05.

Example:

| Time | Eligible Direction | Confirmation | Decision |
|---|---|---:|---|
| 09:55 | PUT | 0 | OUTSIDE WINDOW |
| 10:00 | PUT | 1 | WAIT |
| 10:05 | PUT | 2 | ENTER PUT |

Candidate 9b combines signal persistence with a minimum mechanical
entry delay.

The interpretation of its results must account for that difference.

Comparing 9a and 9b may help distinguish persistence effects from
entry-window effects, but does not completely isolate them.

## 8. E009 Implementation Requirements

Both candidates must independently branch from V3.

Keep all unrelated settings unchanged:

- Entry Start
- Entry End
- Score Threshold
- Rule Weights
- Direction Selection Logic
- Short Delta
- Spread Width
- Strike Selection Logic
- Stop Loss Multiple
- Take Profit Fraction
- Pricing Model
- VIX Validation
- Maximum Entries Per Day

Confirmation requirements:

1. Both evaluation steps must satisfy the existing entry eligibility
   conditions.
2. Both steps must select the same trading direction.
3. The steps must be consecutive according to `stepMinutes`.
4. Missing, stale or invalid data must reset confirmation.
5. A direction change must reset confirmation.
6. An ineligible signal must reset confirmation.
7. Confirmation must not carry across trading days.
8. Strikes and estimated credits must be calculated using the data
   available at the confirmed entry step.
9. No future information may be used.
10. Real-time evaluation and backtest evaluation must use equivalent
    confirmation logic.
11. The default single-step confirmation must reproduce V3 exactly.

Do not optimize the number of confirmation steps at this stage.

## 9. E009 Evaluation Framework

The existing E009 document predates A005, A006 and A007 and must
be revised accordingly.

### Primary Metrics — Entry Quality

Reuse the E005 evaluation methodology where applicable:

- Signed strike distance at 30, 60 and 120 minutes.
- Near-strike exposure at 60 minutes.
- Fixed-horizon underlying MAE, where available.
- Matched-day strike-distance differences.
- Distance in both SPX points and EM.
- Initial strike distance.
- Close ITM rate.
- Trade frequency.
- Fixed-horizon observation coverage.

### Secondary Metrics — Full-Horizon Risk

- Horizon MAE.
- Horizon MFE.
- Horizon breach rate.
- Minimum strike distance.
- Near-short-strike bar count.

Interpret full-horizon metrics carefully because delayed entries
have shorter remaining observation periods.

### Secondary Metrics — Simulated Performance

- Net P&L.
- Expectancy.
- Expectancy per valid trading day.
- Profit factor.
- Maximum drawdown.
- Stop-loss frequency.

Report simulated performance under the four symmetric E004 pricing
scenarios where practical.

Following A006 and D011, simulated P&L must NOT be a formal
acceptance or rejection criterion for E009.

## 10. Matched-Day Analysis

Evaluate all valid trading days, not only executed trades.

For each candidate, classify days as:

| V3 | Candidate | Category |
|---|---|---|
| Trade | Trade | Matched trade |
| Trade | No Trade | Removed trade |
| No Trade | Trade | Added trade |
| No Trade | No Trade | No trade |

For matched trades, additionally report:

- Same direction or changed direction.
- Entry-time difference.
- Confirmation delay.
- Initial strike-distance difference.
- Fixed-horizon strike-distance difference.
- Better / worse / tied outcome counts.
- Median paired differences in EM and SPX points.

For removed trades, examine whether confirmation filtered out
higher-risk trades or merely reduced trading opportunities.

Report both per-trade and per-valid-day risk measures.

Do not conclude that confirmation improves entry quality simply
because it reduces the number of trades.

## 11. Acceptance Criteria

Define and freeze the acceptance and rejection criteria before
running E009.

The criteria should prioritize:

- Improved fixed-horizon entry quality.
- Improved matched-day outcomes.
- Improvement in both EM and absolute SPX points.
- No unacceptable deterioration in closing risk.
- Sufficient trade-frequency retention.
- Sufficient observation coverage.
- No material deterioration in the reference period.

Reuse the principles established in E005, but do not automatically
copy its numerical thresholds without considering the different
research hypothesis.

A candidate may reach PENDING_VALIDATION if it passes the
predefined historical-data criteria.

Final ACCEPTED status requires validation on genuinely unseen
data that has not influenced candidate design or threshold selection.

Do not retrospectively change acceptance criteria.

## 12. Experiment Scope Control

Do not introduce any of the following during E009:

- New scoring factors.
- New diagnostic framework.
- VIX / ADD dynamic replacement rules.
- Score threshold optimization.
- Rule weight optimization.
- Strike delta optimization.
- Stop-loss optimization.
- Take-profit optimization.
- Pricing model recalibration.
- Additional confirmation-step variants.
- Combination with other strategy modifications.

E009 should remain a controlled experiment of entry persistence.

Submit the revised E009 design for strategy review before
implementation.

## 13. Updated Research Priorities

| Priority | Experiment | Status |
|---|---|---|
| P0 | V3 Official Baseline | ACCEPTED |
| P0 | E004 Pricing Sensitivity | ACCEPTED |
| P0 | E005 Fixed Entry Delay | REJECTED |
| P1 | E009 Entry Persistence | NEXT |
| P2 | E003 Gamma / Wall Ablation | PLANNED |
| P3 | E007 VIX Ablation | PLANNED |
| P3 | E008 ADD Ablation | PLANNED |
| P4 | Realized Volatility Risk Conditions | RESEARCH |
| Deferred | E002 Stop Loss Multiple | DEFERRED |
| Deferred | E006 Take Profit | DEFERRED |
| Deferred | E010–E012 Dynamic VIX / ADD Rules | DEFERRED |
| Parallel | Real Option Quote Collection | CONTINUE |

All future candidates should independently branch from V3
unless a new official baseline is explicitly approved.

## 14. Review Findings Summary

| ID | Severity | Finding |
|---|---|---|
| R008-F01 | HIGH | Accept E005 rejection according to predefined criteria |
| R008-F02 | MEDIUM | Narrow D006 rejection to the tested 10:30 modification |
| R008-F03 | MEDIUM | Do not treat selection bias as the only proven explanation |
| R008-F04 | HIGH | Update E009 baseline from V2 to V3 |
| R008-F05 | HIGH | Remove simulated P&L from E009 acceptance criteria |
| R008-F06 | HIGH | Use fixed-horizon and matched-day entry-quality analysis |
| R008-F07 | MEDIUM | Distinguish persistence from mechanical entry delay |
| R008-F08 | HIGH | Freeze acceptance criteria before running E009 |
| R008-F09 | MEDIUM | Evaluate removed trades and trading-frequency effects |
| R008-F10 | MEDIUM | Preserve genuinely unseen validation data |

No research-design blocker prevents preparation of the revised
E009 specification.

## 15. Recommended Human Decision — A007 / E005

Status: APPROVED

### E005 — REJECTED

- Accept the rejection of the fixed 10:30 entry-start candidate.
- Do not adopt version 4 as the official baseline.
- Keep V3 unchanged with `entryStart = "10:00"`.
- Do not modify the acceptance criteria retrospectively.
- Do not initiate a search for alternative fixed entry-start times.

### E009 — APPROVED FOR DESIGN

- Proceed with the revised E009 Entry Persistence design.
- Use V3 as the official baseline.
- Retain both independently evaluated candidates, 9a and 9b.
- Test two consecutive eligible signals in the same direction.
- Prioritize signal persistence rather than mechanical entry delay.
- Keep all unrelated strategy parameters unchanged.
- Reuse E005 fixed-horizon and matched-day evaluation principles.
- Treat simulated P&L as a secondary metric.
- Define acceptance and rejection criteria before running.
- Preserve genuinely unseen validation data.
- Submit the revised design for strategy review before implementation.

### Other Decisions

- E002 and E006 remain deferred.
- Continue real option quote collection independently.
- Preserve V3 as the official baseline.
- Preserve the rejected V4 candidate and its results.
- Commit A007, E005 results and related research documentation
  after human confirmation.
- Update the research index and lessons learned accordingly.

## 16. Final Recommendation

KEEP_CURRENT_AND_TEST_NEXT_CANDIDATE

Keep V3 unchanged and proceed with E009 design.

The primary research objective remains:

    Improve entry signal quality rather than optimize simulated
    exit profitability.

E005 demonstrates that rejecting an ineffective modification is
an important part of strategy evolution.

Future strategy improvements should increasingly investigate
market conditions, signal reliability and risk characteristics
rather than arbitrary fixed-time restrictions.

Every proposed improvement must still be evaluated independently
through controlled experiments.

## 17. Review Scope and Limitations

This review is based on:

- The reported E005 experiment results.
- The E005 specification available in GitHub.
- The existing E009 specification.
- Previous findings from A005 and A006.
- Previous strategy reviews.

The complete A007 report and detailed E005 result file have not
yet been committed to GitHub and were not independently inspected.

The raw data, complete backtest JSON files and implementation
correctness have not been independently verified.

Technical verification, calculation correctness and implementation
review should be handled separately by Codex.

The recommended Human Decision remains subject to the user's
final approval.

---

## Response

| Finding | Response |
|---|---|
| R008-F01 Accept the E005 rejection per the predefined criteria | Agreed; no criterion is changed after the run. The human decision is the user's (A007) |
| R008-F02 Narrow D006's rejection to the tested 10:30 change | Accepted. The research index now separates the observations (crowding at 10:00 CONFIRMED; naturally later entries looked better SUPPORTED) from the tested hypothesis (a fixed 10:30 start improves entry quality: REJECTED); other forms of delay NOT TESTED. No search over other fixed start times |
| R008-F03 Selection bias is not the only proven explanation | Accepted. A007 is not edited (analyses are immutable); this response and the index record that a later entry also changes market conditions, side, strikes and time to expiry. Lessons learned are worded accordingly |
| R008-F04 E009 baseline v2 → v3 | Accepted (E009 revised) |
| R008-F05 No simulated P&L in E009's criteria | Accepted |
| R008-F06 Fixed-horizon and matched-day evaluation | Accepted; E009 reuses the E005 method, extended to all valid days (matched / removed / added / no trade) |
| R008-F07 Distinguish persistence from mechanical delay | Accepted. The revised E009 notes that persistence itself delays almost every entry by at least one step: version 3 enters at the first eligible step, so a confirmed entry is at the same time only for 9a at 10:00 with an eligible 09:55 step |
| R008-F08 Freeze criteria before the run | Accepted |
| R008-F09 Removed trades and frequency | Accepted; removed trades are analysed with their version 3 outcomes |
| R008-F10 Preserve unseen validation data | Accepted; data after 2026-11-24 remains reserved |

Lessons learned: the three principles are added in shortened form.
