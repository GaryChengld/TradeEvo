# Strategy Analysis & Diagnosis

<!-- Copy to strategies/<id>/analyses/A00N-<topic>.md. See docs/research/README.md for the rules.
     Required after a first backtest: 1 Metadata, 3 Data Quality, 4 Performance, 6 Rule Effectiveness,
     9 Diagnosis, 11 Next Experiment. Fill the others as research goes deeper. -->

## 1. Metadata

- Analysis ID:
- Strategy ID:
- Strategy Version:
- Strategy Hash:
- Run ID:
- Parent / Baseline Run ID:
- Experiment ID:
- Dataset:
- Dataset Hash:
- Backtest Period:
- Engine Version / Commit:
- Working Tree Status: clean / dirty
- Pricing Model (and hash, or the parameters from `manifest.assumptions.pricing`):
- Analysis Date:
- Analyst / LLM Model:
- Previous Analysis IDs:

## 2. Executive Summary

### Overall Assessment

### Key Strengths

### Key Weaknesses

### Primary Research Priority

## 3. Data Quality & Reliability

### Dataset Coverage

- Expected Trading Days:
- Available Trading Days:
- Valid Trading Days:
- Missing Trading Days:
- Skipped Trading Days:

### Data Quality Issues

- Missing SPX:
- Missing / Stale VIX:
- Missing / Stale ADD:
- Missing GEX:
- Invalid Pricing:
- Unresolved Trades:

### Known Limitations

### Reliability Assessment

- Data Reliability: HIGH / MEDIUM / LOW
- Pricing Reliability: HIGH / MEDIUM / LOW
- Statistical Confidence: HIGH / MEDIUM / LOW

Explain the reason for each.

## 4. Performance Analysis

### Overall Performance

| Metric | Current | Baseline | Change |
|--------|---------|----------|--------|
| Trading Days | | | |
| Total Trades | | | |
| Win Rate | | | |
| Net P&L | | | |
| Expectancy | | | |
| Profit Factor | | | |
| Average Win | | | |
| Average Loss | | | |
| Max Drawdown | | | |
| Max Losing Streak | | | |
| Average Holding Time | | | |
| Short Strike Breach Rate | | | |
| Unresolved Trades | | | |

### CALL vs PUT

### Performance by Time Segment

09:30–10:30, 10:30–12:00, 12:00–13:30, 13:30–15:00, 15:00–16:00.

### Performance by VIX Regime

VIX < 15, 15–20, 20–25, ≥ 25.

### Performance by Entry Score

### Performance by Exit Reason

TAKE_PROFIT, STOP_LOSS, CLOSE_RULE, TIME, TIME_LATE, SETTLED_AT_CLOSE, UNRESOLVED.

## 5. Entry Quality Analysis

Report the three layers separately (docs/research/README.md, "Three layers of evaluation"): entry signal and
strike selection without option prices, then exit and pricing.

### Underlying Price Movement

- Maximum adverse movement.
- Maximum favorable movement.
- Short strike breach rate.
- Distance from short strike at exitBy.
- Fixed-horizon underlying price movement.

### Entry Timing

### Missed Opportunities

Opportunities rejected by the score threshold, GATE rules, data quality, the daily entry limit, an existing
position or the entry window. They are research candidates, not confirmed profitable trades.

## 6. Rule Effectiveness Analysis

For each scoring rule:

### Rule: [Rule Name]

- Current Condition:
- Current Weight:
- Evaluated Count:
- TRUE / FALSE / UNKNOWN Count:
- Match Rate:
- Trades When TRUE / FALSE:
- Win Rate When TRUE / FALSE:
- Expectancy When TRUE / FALSE:
- Sample Size:
- Observations:
- Possible Redundancy:
- Assessment: POSITIVE / NEGATIVE / NEUTRAL / INCONCLUSIVE

Do not read correlation as causation. Confirm a rule's contribution with an ablation run.

## 7. Loss Analysis

### Loss Distribution

By size, pattern, direction, time, VIX regime and entry score.

### Representative Losing Trades

- Trade ID:
- Date:
- Entry Time:
- Direction:
- Entry Score:
- Matched Rules:
- Entry Market Conditions:
- Subsequent Market Movement:
- Exit Reason:
- Estimated P&L:
- Observed Problem:
- Possible Explanation:

## 8. Winning Trade Analysis

Recurring characteristics, whether they hold across market conditions, whether the sample supports them, and
whether they could inform a change.

## 9. Diagnosis

### Diagnosis D001 — [Title]

- Category:
- Severity: HIGH / MEDIUM / LOW
- Status: SUSPECTED / SUPPORTED / CONFIRMED / REJECTED / INCONCLUSIVE
- Confidence: HIGH / MEDIUM / LOW

#### Observation

#### Evidence

- Run ID:
- Relevant Metrics:
- Sample Size:
- Supporting Trade IDs:
- Supporting Evaluation Traces:

#### Hypothesis

#### Alternative Explanations

#### Impact

#### Verification Method

#### Related Historical Experiments

## 10. Improvement Candidates

### Candidate C001

- Related Diagnosis:
- Priority:
- Hypothesis:
- Proposed Change:
- Expected Benefit:
- Potential Risk:
- Parameters Affected:
- Required Data:
- Implementation Effort:
- Verification Method:
- Acceptance Criteria:
- Rejection Criteria:

## 11. Recommended Next Experiment

- Experiment ID:
- Baseline Strategy Version:
- Candidate Strategy Version:
- Primary Hypothesis:
- Proposed Configuration Changes:
- Parameters To Keep Unchanged:
- Development Period:
- Validation Period:
- Evaluation Metrics:
- Acceptance Criteria:
- Rejection Criteria:

Prefer one primary hypothesis per experiment.

## 12. Historical Research Context

### Previously Tested Hypotheses

### Previously Rejected Changes

### Unresolved Questions

### Lessons Learned

## 13. Final Recommendation

KEEP_CURRENT / TEST_CANDIDATE / COLLECT_MORE_DATA / FIX_DATA_QUALITY / INVESTIGATE_PRICING / INCONCLUSIVE

### Reason

### Human Decision

PENDING / APPROVED / REJECTED / REVISED
