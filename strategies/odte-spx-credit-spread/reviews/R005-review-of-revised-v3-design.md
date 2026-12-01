# R005 — Review of the revised version 3 design (external review, verbatim)

- Review ID: R005
- Reviewed: the version 3 design revised after R004
- Reviewer: another LLM model (external review, provided by the user on 2026-11-30)
- Reviewer's decision: APPROVED, no blocking items, six non-blocking comments (R005-F01 to R005-F06)
- Response by: Claude Opus 5.5 (`claude-opus-5-5`), 2026-11-30
- Design after the response: [v3 spec](../../../docs/superpowers/specs/2026-11-30-odte-spx-v3-diagnostic-facts-design.md), section 12

Its text is reproduced below as provided, without the user's one-line preface.

---

# R005 — TradeEVO Revised V3 Strategy Design Review

## 1. Review Metadata

- Review ID: R005
- Reviewed Design: Revised ODTE-SPX Credit Spread Strategy V3
- Previous Review: R004
- Official Baseline: Strategy Version 2
- Baseline Analysis: A004
- Expected Next Analysis: A005
- Review Decision: APPROVED
- Implementation Readiness: READY
- Outstanding Implementation Blockers: NONE
- Core Framework Changes: NOT REQUIRED
- Trading Decision Changes: NOT ALLOWED


## 2. Overall Assessment

The revised V3 design adequately addresses the substantive
concerns raised in R004.

Option B remains the appropriate approach:

    First improve diagnostic capability.

    Then analyze the available evidence.

    Finally design and evaluate strategy modifications.

The current design is sufficiently complete for implementation.

There is no need for another major design revision,
additional technical indicators or architectural changes.

V3 should remain a diagnostic-only release.

Its purpose is to improve our understanding of the existing
strategy without changing its trading behavior.

The remaining findings in this review are implementation
clarifications and research limitations.

None requires delaying implementation.


## 3. Review of R004 Responses

| Finding | Revised Design Response             | Review   |
|---------|-------------------------------------|----------|
| F01     | Aggregated actual lookback counts   | Accepted |
| F02     | Preserve addChange30m               | Accepted |
| F03     | Numeric validity checks             | Accepted |
| F04     | Opening range start validation      | Accepted |
| F05     | Consistent fixed-horizon timestamps | Accepted |
| F06     | Existing candle convention retained | Accepted |
| F07     | Horizon completeness and UNKNOWN    | Accepted |
| F08     | Exact MAE/MFE and entryEmPts        | Accepted |
| F09     | Rename to nearShortBarCount         | Accepted |
| F10     | Rename to closeOtm                  | Accepted |
| F11     | Calculate MAE/distance in A005      | Accepted |
| F12     | Three fact coverage scopes          | Accepted |
| F13     | Effective pricing configuration    | Accepted |
| F14     | Version-controlled comparison script| Accepted |
| F15     | Size and runtime measurement        | Accepted |
| F16     | Preserve ablation experiments       | Accepted |
| F17     | Candidate-specific validation       | Accepted |

All five required revision areas from R004 have been
substantially addressed.

The remaining limitations are acceptable for the intended
scope of V3.


## 4. Important Improvements

### 4.1 Strict Backward Compatibility

Introducing:

    addChange30mStrict

instead of modifying:

    addChange30m

is the correct decision.

The revised design now establishes a clear compatibility
contract:

    Existing facts:       Unchanged
    Existing rules:       Unchanged
    Existing decisions:   Unchanged
    Existing trades:      Unchanged
    Existing metrics:     Unchanged

    New diagnostic information: Added

This considerably simplifies regression verification.

It also prevents existing strategy configurations and
historical analyses from silently acquiring different
fact semantics.


### 4.2 Full-Horizon Observation

The new completeness handling is appropriate.

The proposed breach semantics are:

    If an observed candle touches or crosses
    the short strike:

        horizonBreached = true

    Else if the defined observation interval
    is complete:

        horizonBreached = false

    Else:

        horizonBreached = null

This prevents missing observations from being incorrectly
interpreted as evidence of strike safety.

The following fields provide useful diagnostic information:

    horizonExpectedBars
    horizonObservedBars
    horizonComplete
    horizonBreached

The distinction between incomplete observations and
confirmed no-breach observations is important.

I also agree with not implementing:

    horizonMaeToInitialDistance

as an additional stored field.

A005 can calculate this metric using:

    horizonMaePts
    entrySpx
    shortStrike

There is no need to store every possible derived statistic.


### 4.3 Regression Verification

The version-controlled comparison script is an important
improvement to the research infrastructure.

Recommended location:

    scripts/compare-diagnostic-runs.py

The script will be useful for future:

- Diagnostic upgrades.
- Behavior-preserving refactoring.
- Performance improvements.
- Serialization changes.
- Internal implementation changes.
- Strategy framework maintenance.

This is consistent with the long-term objective of
reproducible strategy evolution.


### 4.4 Research Scope

The revised document successfully avoids unnecessary
scope expansion.

V3 does not introduce:

- New trading conditions.
- New thresholds.
- New rule weights.
- New entry gates.
- New market-regime classifications.
- Pricing model recalibration.
- New external data sources.
- Core Framework redesign.
- Automated strategy optimization.

This is the appropriate scope for V3.


## 5. Remaining Findings

Six remaining clarifications are identified below.

None requires a major design revision.


## 6. R005-F01 — Early-Entry Indicator Availability

Priority: MEDIUM

Category: DIAGNOSTIC_COVERAGE

Implementation Blocker: NO


### 6.1 Observation

The proposed 30-minute Trend Efficiency and Realized
Volatility indicators require seven consecutive
five-minute candles.

Under the existing candle availability convention:

    candle.t <= evaluationTime - 5 minutes

these indicators cannot be available at 10:00 when the
first candle is labeled 09:30 or 09:35.


### 6.2 Earliest Possible Availability

| Indicator                 | 09:30 Start | 09:35 Start |
|---------------------------|-------------|-------------|
| Opening Range             | 10:00       | 10:05       |
| SPX Change 30m            | 10:05       | 10:10       |
| Trend Efficiency 30m      | 10:05       | 10:10       |
| Realized Volatility 30m   | 10:05       | 10:10       |
| Realized vs Implied 30m   | 10:05       | 10:10       |

These are earliest possible availability times,
assuming all required data exists and is valid.


### 6.3 Impact

A004 reports:

    Total trades = 111

    Trades entered at 10:00 = 59

    Percentage = 53.2%

Consequently, the 30-minute SPX indicators will be
unavailable for at least 53.2% of actual entry observations.

The maximum possible actual-entry coverage of these
indicators is therefore approximately 46.8%, and
actual coverage may be lower.

This is not an implementation defect.

It is a structural limitation caused by:

- Session start time.
- Existing entryStart.
- Required lookback duration.
- Existing candle availability delay.

This limitation is particularly important because
the strategy frequently enters at its first eligible
evaluation step.


### 6.4 Recommendation

A005 should distinguish:

1. Expected unavailability caused by insufficient
   elapsed session time.

2. Unexpected unavailability caused by missing,
   stale or invalid observations.

3. Actual indicator availability at entry.

Do not classify expected early-session unavailability
as a data-quality failure.

When analyzing these indicators, report:

- Total trades.
- Trades with available indicator values.
- Trades without available indicator values.
- Entry-time distributions for both groups.
- Relevant subgroup sample sizes.

Do not calculate correlations using only later
entries without acknowledging the resulting
selection bias.

No change to entryStart is required in V3.

Do not introduce shorter lookback windows solely
to improve diagnostic coverage at this stage.


## 7. R005-F02 — Full-Horizon Completeness Semantics

Priority: LOW

Category: DIAGNOSTIC_DEFINITION

Implementation Blocker: NO


### 7.1 Observation

The revised design retains the existing conservative
candle-label convention:

    entryTime < candle.t <= exitBy - 5

This is acceptable because V3 is intended to preserve
existing trading behavior and time conventions.

However:

    horizonComplete = true

means that all expected candles under the defined
label convention are present.

It does not necessarily mean every minute of actual
post-entry market activity has been observed.


### 7.2 Timestamp Limitation

If candle timestamps represent starting times:

    The first five minutes after entry may be excluded.

If candle timestamps represent ending times:

    The final five minutes before exitBy may be excluded.

The different first-candle labels do not independently
establish which timestamp convention the data provider
uses.

The underlying timestamp semantics remain unconfirmed.


### 7.3 Recommended Documentation

A005 should describe horizonComplete as:

    Complete observation under the configured
    candle-label convention.

Avoid describing it as:

    Complete observation of every minute of
    actual post-entry market activity.

The latter statement is stronger than the available
evidence supports.


### 7.4 Valid Observation Requirements

Expected bars must represent valid observations,
not merely existing timestamps.

For the new diagnostic metrics, validate the price
fields required by each calculation.

A timestamp with invalid OHLC values must not
automatically count as a valid observed bar.

Completeness should verify expected timestamps
individually.


### 7.5 Empty Observation Interval

An empty observation interval must not produce
a confirmed no-breach result merely because:

    horizonExpectedBars = 0

    horizonObservedBars = 0

Recommended behavior:

    If no valid observations exist:

        horizonBreached = null

        horizonMaePts = null

        horizonMfePts = null

        horizonMinDistancePts = null

        Other unavailable price-path fields = null

The implementation should explicitly define the
horizonComplete value for an empty expected interval.

Regardless of that convention, no observations must
not be interpreted as confirmed strike safety.


### 7.6 Known Missing Candle on 2026-08-14

The design identifies a missing 13:15 candle
on 2026-08-14.

The expected incomplete-horizon assertion should
apply only when:

- A trade exists on that day.
- The missing timestamp falls inside that trade's
  defined observation interval.

A trade opened after the missing candle should not
automatically be classified as having an incomplete
post-entry observation.


## 8. R005-F03 — Closing Candle Upper Boundary

Priority: LOW

Category: DIAGNOSTIC_DEFINITION

Implementation Blocker: NO


### 8.1 Observation

Section 5.5 currently defines a valid closing candle
using:

    candle.t >= close - 5

This establishes a lower timestamp boundary but
does not establish an upper boundary.


### 8.2 Recommended Definition

Use:

    close - 5 <= candle.t <= close

For the current expiration configuration:

    close = 16:00

the intended valid timestamps are:

    15:55
    16:00

Examples:

| Last Candle | Result  |
|-------------|---------|
| 15:45       | UNKNOWN |
| 15:50       | UNKNOWN |
| 15:55       | Valid   |
| 16:00       | Valid   |
| 16:05       | Invalid |

This prevents accidentally treating a later
observation as the configured closing price.


### 8.3 Early-Close Sessions

I accept the decision not to introduce per-day
session-close support in V3.

For example:

    Configured close = 16:00

    Actual early close = 13:00

    Last candle = 13:00

Under the current V3 configuration:

    closeDistancePts = null

    closeDistanceEm = null

    closeOtm = null

This is acceptable as a documented limitation.

Do not use the earlier price as though it were
the configured 16:00 observation.

Per-day session handling may be addressed in a
separate future implementation.


### 8.4 Settlement Proxy

The field:

    closeOtm

must remain explicitly described as a closing-price
proxy.

It is not a verified official option settlement
outcome.

Do not use closeOtm alone to establish the exact
expiration P&L of a trade.


## 9. R005-F04 — Diagnostic Numeric Validity

Priority: LOW

Category: IMPLEMENTATION

Implementation Blocker: NO


### 9.1 Observation

Section 4.5 appropriately requires:

- Finite inputs.
- Finite outputs.
- Positive prices for logarithmic calculations.
- Valid positive denominators.
- No NaN.
- No Infinity.

Two minor implementation clarifications remain.


### 9.2 Trend Efficiency Zero-Denominator Exception

Trend Efficiency explicitly defines a special case:

    If total absolute price movement is zero:

        trendEfficiency30m = 0

This exception must take precedence over the general
positive-denominator requirement.

Example:

    6000 -> 6000 -> 6000 -> 6000
         -> 6000 -> 6000 -> 6000

Expected result:

    trendEfficiency30m = 0

    realizedVol30m = 0

Do not classify this valid flat-price observation
as missing merely because the ER denominator is zero.


### 9.3 OHLC Validity

Price fields used by the new diagnostic calculations
should be finite and positive.

For high-low-based calculations:

    high >= low

must hold.

Where relevant, verify that closing prices are
consistent with the high-low range.

An invalid observation should not contribute to:

- Opening Range.
- Full-horizon MAE.
- Full-horizon MFE.
- Minimum strike distance.
- Breach detection.
- Near-short-strike bar counts.

These additional checks must apply only to the
new diagnostic calculations.

Do not modify existing V2 facts, validation behavior
or trading decisions.


## 10. R005-F05 — Indirect Impact of D009

Priority: MEDIUM

Category: DATA_QUALITY

Implementation Blocker: NO


### 10.1 Observation

The revised document states that abnormal volume
affects cumulative VWAP but does not affect the
new diagnostic indicators.

This is correct at the indicator-calculation level,
assuming the underlying OHLC prices remain valid.

However, abnormal volume may still indirectly affect
the trades selected for diagnostic analysis.


### 10.2 Potential Impact Chain

    Abnormal Volume
            |
            v
    Distorted VWAP
            |
            v
    Incorrect SPX/VWAP Relationship
            |
            v
    Changed Entry Score
            |
            v
    Different Entry Decision
            |
            v
    Different Entry Time or Direction
            |
            v
    Potentially Biased Trade Sample

Even if the new diagnostic indicators are calculated
correctly, the trades selected for analysis may
have been influenced by abnormal VWAP values.


### 10.3 Example

Suppose an abnormal volume observation substantially
changes cumulative VWAP.

The strategy may subsequently evaluate:

    SPX > VWAP

as TRUE instead of FALSE.

This may change the PUT score by two points.

Consequently:

- A trade may be opened that otherwise would
  not have been opened.

- A trade may be rejected that otherwise would
  have been opened.

- A different entry time may be selected.

- A different spread direction may be selected.

The new entry indicators may still be numerically
correct, but the sample containing those indicators
may have been affected by the data-quality issue.

This is a potential mechanism, not a confirmed
historical impact.


### 10.4 Recommendation

Retain D009 as a separately tracked data-quality
diagnosis.

If historical D009 occurrences are discovered during
A005, identify:

- Affected trading days.
- Affected entry evaluations.
- Affected trades.
- Potentially affected VWAP-dependent rule results.
- Whether the issue could influence interpretation
  of the new diagnostic metrics.

Where practical, compare descriptive analysis
with and without identified affected observations.

Any exclusion should be documented and justified
by data quality, not selected because it improves
historical performance.

Do not automatically remove affected trades from
the official baseline.

I agree that the collector problem should not
be fixed as part of V3.


### 10.5 D008 Remains Relevant

The VIX collector field-assignment issue also
remains relevant.

Central VIX validation rejects known implausible
observations.

However, incorrect values that fall within the
configured plausible range may still be accepted.

Dynamic VIX calculations may be particularly
sensitive to such errors.

A005 should retain this limitation when interpreting
VIX change metrics.

Do not interpret successful diagnostic calculations
as evidence that D008 has been resolved.


## 11. R005-F06 — Regression Allowlist Precision

Priority: LOW

Category: REPRODUCIBILITY

Implementation Blocker: NO


### 11.1 Overall Assessment

The proposed comparison script is sufficiently
well defined.

The official comparison reference is correct:

    V2 Run ID:
        20261130-041421-81f7c529

The V3 result must be compared against the original
official V2 run.

A newly generated V2 run using the V3 engine must
not be used as the only reference.


### 11.2 Additional Verification

The comparison script should also verify:

- Identical dataset hash.
- Identical historical period.
- Identical effective pricing configuration.
- Identical trading settings except for the
  strategy version.
- Unique trace alignment keys.
- Exact preservation of existing field values.
- Exact preservation of existing field types.

When comparing trace entries, align using:

    Trading date
    Evaluation timestamp

Verify that each alignment key is unique.

Do not silently overwrite duplicate entries when
building comparison indexes.


### 11.3 Allowlist Field Paths

The allowlist should use explicit field paths
rather than globally ignored field names.

Example:

    Allowed:

        manifest.strategy.version

    Not recommended:

        Ignore every field named "version".

Similarly, adding:

    entryFacts

should not cause the script to ignore unrelated
existing trade fields.

The comparison should distinguish:

- Expected new fields.
- Expected metadata changes.
- Missing original fields.
- Unexpected new fields.
- Unexpected value changes.
- Unexpected type changes.

Do not broadly ignore an entire result section
because that section contains new diagnostic data.


### 11.4 Pricing Configuration

The official V2 run does not necessarily contain
the new pricingHash field.

Therefore, comparing pricingHash alone is insufficient
for verifying V2/V3 pricing equivalence.

Compare the original resolved pricing configuration
against the V3 effective pricing configuration.

The new pricingHash should be recorded for future
comparisons.


### 11.5 Expected Output

The comparison script should report:

    Baseline Run ID:
        20261130-041421-81f7c529

    Candidate Run ID:
        <V3 run ID>

    Dataset Match:
        PASS

    Pricing Configuration Match:
        PASS

    Trading Configuration Match:
        PASS

    Decision Differences:
        0

    Trade Differences:
        0

    Original Fact Differences:
        0

    Rule Result Differences:
        0

    Original Metric Differences:
        0

    Unexpected Field Differences:
        0

    Regression Result:
        PASS

Any unexpected difference should produce a non-zero
exit status.

The script should remain simple and focused on
diagnostic-only regression verification.

There is no need to develop a general-purpose
comparison framework.


## 12. A005 Analysis Review

Review Decision: APPROVED

The proposed A005 analysis plan is appropriate.

Prioritizing underlying-price outcomes over simulated
option P&L is consistent with the primary objective
of improving entry quality.


### 12.1 Evidence Levels

A005 should distinguish three levels of research
evidence.

Level 1 — Descriptive Evidence

    An indicator differs between groups of existing
    trades or market observations.

Example:

    Losing trades have higher realized volatility
    than winning trades.

This is an observed association.


Level 2 — Predictive Hypothesis

    An indicator has a potentially useful relationship
    with subsequent underlying market behavior.

Example:

    Higher realized volatility at entry may be
    associated with greater subsequent adverse
    SPX movement.

This is a candidate research hypothesis.


Level 3 — Validated Contribution

    Changing a strategy rule based on the indicator
    improves relevant outcomes under controlled
    experiments and independent validation.

Example:

    A predefined volatility condition improves
    entry quality in a complete candidate backtest
    and subsequently performs acceptably on
    genuinely unseen data.

This requires additional evidence.

V3 and A005 can primarily provide Levels 1 and 2.

They cannot independently establish Level 3.


### 12.2 Recommended Analysis Sequence

A005 should initially examine:

    Indicator at Entry
            |
            v
    Subsequent Underlying Movement
            |
            v
    Strike Safety
            |
            v
    Simulated Exit Outcome
            |
            v
    Simulated P&L

This sequence reduces reliance on simulated
option pricing when evaluating entry conditions.

Primary outcomes:

- horizonMaePts
- horizonMfePts
- horizonMaeEm
- horizonMfeEm
- horizonMinDistancePts
- horizonMinDistanceEm
- horizonBreached
- distanceAt30mEm
- distanceAt60mEm
- distanceAt120mEm
- nearShortBarCount
- closeDistancePts
- closeOtm

Secondary outcomes:

- Simulated P&L.
- Stop-loss frequency.
- Take-profit frequency.
- Holding period.
- Expectancy.

The analysis should not assume that improved
underlying-price outcomes automatically produce
improved option-trading profitability.


### 12.3 Entry Selection Bias

The existing 111 trades were selected by the V2
scoring system.

They are not a random sample of all possible
trading opportunities.

This creates an important limitation.

An indicator may demonstrate a favorable
relationship within trades selected by V2, but
that relationship may not generalize to:

- Earlier opportunities rejected by V2.
- Later opportunities rejected by V2.
- Days without trades.
- Alternative trade directions.
- Different strike selections.
- Different rule combinations.

Similarly, an indicator may appear ineffective
within V2-selected trades because V2 has already
restricted the observed sample.

Therefore:

    Analysis of existing trades

is not equivalent to:

    Analysis of a modified trading strategy.

A005 should explicitly acknowledge this distinction.


### 12.4 Candidate Backtests

The subsequent E010-E012 experiments must perform
complete backtests.

Do not estimate the effect of replacing VIX or ADD
confirmation rules by simply filtering the existing
111 V2 trades.

A rule replacement may change:

- Whether a trade occurs.
- Entry time.
- Entry direction.
- Entry score.
- Selected short strike.
- Selected long strike.
- Simulated entry credit.
- Holding period.
- Exit outcome.

These effects must be evaluated through complete
strategy replay.


### 12.5 Early-Entry Coverage Bias

The 30-minute SPX indicators cannot be evaluated
for most 10:00 entries.

Consequently, their available-entry samples may
have a substantially different entry-time
distribution from the full trade sample.

A005 should report:

- Indicator coverage by entry time.
- Indicator coverage by period.
- Indicator coverage by CALL/PUT direction.
- Number of available observations.
- Number of excluded observations.

Do not compare a later-entry subset against the
entire baseline without acknowledging this
difference.

Where practical, compare observations with similar
entry times.


### 12.6 Horizon Duration Bias

Full-horizon outcomes depend on how much time
remains between entry and exitBy.

Example:

    Trade A:

        Entry = 10:00

        Observation end = 15:45

        Observation duration = 345 minutes


    Trade B:

        Entry = 14:00

        Observation end = 15:45

        Observation duration = 105 minutes

Trade A has considerably more opportunity to
experience:

- Adverse price movement.
- Favorable price movement.
- Short-strike breaches.
- Near-strike exposure.

Therefore, full-horizon MAE and breach rates
should not be interpreted independently of
observation duration.

Use fixed-horizon metrics to supplement
full-horizon measurements.

Report available sample sizes for each horizon.


### 12.7 Statistical Independence

The existing sample remains limited:

    111 trades

    146 valid trading days

Adding thousands of evaluation steps does not
create thousands of independent observations.

Adjacent observations contain overlapping
lookback windows.

Observations from the same trading day are
also correlated.

The proposed distinction between:

- Trade count.
- Trading-day count.
- Evaluation-step count.

is correct.

Continue to avoid:

- Excessive subgroup comparisons.
- Extensive threshold searches.
- Treating correlated observations as independent.
- Presenting exploratory results as validated
  strategy contributions.


### 12.8 Root-Cause Interpretation

A005 should identify plausible explanations
for trading outcomes.

It should not claim that observational
relationships establish the root cause of
individual losses.

For example:

    High realized volatility is associated
    with losing trades.

does not independently establish:

    High realized volatility caused the losses.

Alternative explanations may include:

- Entry timing.
- Entry direction.
- Strike-selection characteristics.
- Market regime.
- Simulated pricing.
- Exit rules.
- Historical sample differences.

A005 should retain these distinctions.


## 13. Future Experiment Design

Review Decision: APPROVED

The revised experiment structure is appropriate.


### 13.1 Preserve Ablation Experiments

Retain:

    E007 — VIX Rule Ablation

    E008 — ADD Rule Ablation

Status:

    DEFERRED

This correctly preserves the distinction between:

    Is this indicator useful?

and:

    Is the new implementation of this indicator
    better than the existing implementation?

The necessity of E007 and E008 can be reassessed
after A005.


### 13.2 Dynamic Rule Candidates

Retain the proposed independent candidate structure:

    V3 Diagnostic Baseline
        |
        +-- E010: VIX Dynamics Replacement
        |
        +-- E011: ADD Dynamics Replacement
        |
        +-- E012: Combined VIX and ADD Dynamics

E010:

    Modify VIX confirmation only.

E011:

    Modify ADD confirmation only.

E012:

    Modify both confirmation rules.

E012 should be evaluated after the individual
effects of E010 and E011 are understood.

Each candidate must retain the unchanged V3
baseline as its comparison reference.

The candidate specifications and acceptance
criteria should be frozen before candidate
backtests are performed.

Do not implement these experiments as part of V3.


### 13.3 Layered Decision Architecture

I agree with deferring P3.

The existing GATE rule capability may be sufficient
for initial experiments involving:

- Market environment eligibility.
- Independent risk conditions.

A new architecture should not be introduced
before establishing the usefulness of the
underlying conditions.

No Core Framework change is currently required.


## 14. Validation Dataset Review

Review Decision: APPROVED

The revised validation definition is appropriate.

Validation observations must not have been used for:

- Candidate design.
- Feature selection.
- Threshold selection.
- Parameter optimization.
- Acceptance criteria selection.
- Candidate performance evaluation.

For every future candidate, preserve:

- Candidate specification freeze date.
- Acceptance criteria freeze date.
- Development dataset.
- Previously examined reference dataset.
- Validation start date.
- Validation dataset access history.

The document appropriately discloses that some
post-November-24 observations have already been
used for real-time evaluation, V2 scoring analysis
and data-quality investigation.

Whether these observations qualify as independent
validation data must be determined separately
for each future candidate.

Until sufficient independent validation evidence
is available, results should remain:

    PENDING_VALIDATION

or:

    INCONCLUSIVE

Historical improvement alone must not automatically
promote a candidate to the official strategy.


## 15. Trace Size and Performance

Review Decision: APPROVED

The proposed trace-growth target remains reasonable:

    Target trace growth <= 30%

Treat this as an engineering target.

If the target is exceeded:

1. Identify repeated diagnostic information.

2. Identify unnecessary serialization overhead.

3. Review whether information can be aggregated
   without losing research value.

4. Measure the impact of potential improvements.

Do not automatically remove important diagnostic
fields merely to satisfy the target.

Report:

- V2 trace bytes.
- V3 trace bytes.
- Trace growth percentage.
- V2 total result bytes.
- V3 total result bytes.
- Total result growth percentage.
- Backtest execution time.

The comparison must use equivalent:

- Dataset.
- Historical period.
- Trace settings.
- Serialization format.

There is no immediate need to introduce a strict
execution-time threshold.

Measure before optimizing.


## 16. Additional Implementation Tests

The revised test plan is sufficient.

The following small edge cases should be covered
where not already implemented.


### 16.1 Early-Entry Availability

- 09:30 first candle with evaluation at 10:00.
- 09:30 first candle with evaluation at 10:05.
- 09:35 first candle with evaluation at 10:00.
- 09:35 first candle with evaluation at 10:05.
- 09:35 first candle with evaluation at 10:10.

Verify that indicator availability follows the
defined candle availability convention.

Expected early-session unavailability must not
produce incorrect values.


### 16.2 Horizon Completeness

- Empty expected observation interval.
- Expected timestamp with invalid required prices.
- Complete observation under the label convention.
- Incomplete observation with confirmed breach.
- Incomplete observation without confirmed breach.
- Missing candle before entry.
- Missing candle inside the observation interval.
- Missing candle after the observation interval.

Verify that missing data is not interpreted
as confirmed no-breach evidence.


### 16.3 Closing Observations

- Last candle exactly at close - 5.
- Last candle exactly at close.
- Last candle earlier than close - 5.
- Last candle later than close.
- Early-close session under the current fixed
  close configuration.

Verify that observations outside the permitted
closing interval do not produce closeOtm.


### 16.4 Numeric Validity

- Flat-price Trend Efficiency returns zero.
- Flat-price realized volatility returns zero.
- Invalid high-low relationship.
- Non-positive required prices.
- Invalid expected-move denominator.
- Non-finite calculation result.

Verify that new diagnostic validation does not
change existing V2 facts or decisions.


### 16.5 Regression Comparison

- Identical dataset hashes.
- Different dataset hashes.
- Identical effective pricing configuration.
- Unexpected pricing configuration difference.
- Unexpected trading-setting difference.
- Duplicate trace alignment key.
- Missing original fact.
- Changed original fact value.
- Changed original fact type.
- Allowed new diagnostic field.
- Unexpected field outside the allowlist.

The comparison script must fail when unexpected
differences are detected.


## 17. V3 Acceptance Criteria

The most important acceptance requirement remains:

    V3 trading behavior must be identical to
    official V2 trading behavior.


### 17.1 Expected Baseline Results

| Metric             | Official V2 | Expected V3 |
|--------------------|-------------|-------------|
| Valid Trading Days | 146         | 146         |
| Total Trades       | 111         | 111         |
| CALL Trades        | 49          | 49          |
| PUT Trades         | 62          | 62          |
| Win Rate           | 69.4%       | 69.4%       |
| Net P&L            | +$286       | +$286       |
| Expectancy         | +$2.58      | +$2.58      |
| Profit Factor      | 1.10        | 1.10        |
| Maximum Drawdown   | $1,058      | $1,058      |

These are reported V2 baseline results and
expected V3 acceptance targets.

They are not independently executed V3 results.

The comparison must use original unrounded
values rather than the displayed rounded values.


### 17.2 Required Regression Results

    Decision Differences:

        0

    Trade Differences:

        0

    Original Fact Differences:

        0

    Rule Result Differences:

        0

    Original Metric Differences:

        0

    Unexpected Field Differences:

        0


### 17.3 Additional Acceptance Requirements

- Official run generated from a clean commit.
- Same dataset and historical period.
- Same effective trading configuration.
- Same effective pricing configuration.
- All existing tests pass.
- All new diagnostic tests pass.
- All new entry indicators are causal.
- Missing history produces UNKNOWN.
- Incomplete horizon observations are identified.
- entryFacts is independent of trace serialization.
- factCoverage is independent of trace serialization.
- Effective pricing hash is recorded.
- Trace and total result growth are reported.
- Comparison procedure is reproducible.
- A005 records diagnostic limitations.

Improved P&L is not an acceptance criterion.

Any change to existing trading behavior must
be treated as a regression failure.


## 18. Remaining Findings Summary

| ID        | Finding                           | Priority | Blocking |
|-----------|-----------------------------------|----------|----------|
| R005-F01  | Early-entry indicator availability| MEDIUM   | NO       |
| R005-F02  | Horizon completeness semantics    | LOW      | NO       |
| R005-F03  | Closing candle upper boundary     | LOW      | NO       |
| R005-F04  | Numeric validity edge cases       | LOW      | NO       |
| R005-F05  | Indirect impact of D009           | MEDIUM   | NO       |
| R005-F06  | Regression allowlist precision    | LOW      | NO       |

All six findings can be addressed during implementation,
testing or accompanying documentation.

None requires another major design revision.

None requires introducing additional trading conditions.

None requires modifying existing strategy decisions.


## 19. Implementation Recommendation

Freeze the revised V3 design.

Proceed with implementation using the existing
TradeEVO architecture.

Recommended implementation scope:

1. Add dynamic VIX and ADD diagnostic facts.

2. Add SPX trend and volatility diagnostic facts.

3. Add opening-range diagnostic facts.

4. Add full-horizon price observations.

5. Add immutable entryFacts snapshots.

6. Add fact coverage statistics.

7. Add effective pricingHash.

8. Implement the regression comparison script.

9. Add the specified unit and regression tests.

10. Execute the official V3 backtest from a clean
    commit.

11. Compare V3 against the official V2 run.

12. Generate A005.

13. Record the review and implementation results
    in the research index.

Do not expand implementation scope beyond the
diagnostic objectives.

Do not implement E010-E012 yet.

Do not modify the official trading behavior.


## 20. Review Scope and Limitations

This review is based on:

- The revised V3 design document.
- The previous R004 review.
- Previously reviewed V2 implementation code.
- The existing A001-A004 research reports.
- The reported official V2 baseline.

The following have not been independently verified:

- The original raw market dataset.
- Actual candle timestamp semantics.
- Actual indicator availability.
- Actual horizon observation completeness.
- Actual historical D009 occurrences.
- V3 implementation correctness.
- V3 execution performance.
- V2/V3 result equivalence.
- V3 test results.
- Statistical usefulness of the new indicators.

No V3 implementation has been executed as part
of this review.

No new backtest has been independently performed.

The six remaining findings are design and
implementation recommendations.

They are not observed V3 implementation failures.

The review approval applies to the revised design.

It does not constitute acceptance of an implementation
that has not yet been tested.


## 21. Final Review Decision

    Review Decision:

        APPROVED


    Previous R004 Required Revisions:

        ADDRESSED


    Outstanding Implementation Blockers:

        NONE IDENTIFIED


    Further Major Design Revision:

        NOT REQUIRED


    Core Framework Changes:

        NOT REQUIRED


    Trading Decision Changes:

        NOT ALLOWED


    Implementation Readiness:

        READY FOR IMPLEMENTATION


The revised V3 design is appropriately scoped and
sufficiently complete.

There is no need to introduce additional technical
indicators, expand the architecture or change
trading conditions at this stage.

The most valuable outcome of V3 will be improved
research capability.

A005 should help determine:

- Which market conditions are associated with
  better entry quality.

- Which conditions are associated with greater
  adverse price movement.

- Which trades have insufficient strike safety.

- Which losses may be related to simulated
  pricing or exit behavior.

- Which indicators have sufficiently consistent
  relationships with subsequent underlying
  market behavior to justify controlled
  strategy experiments.

The success of V3 is not measured by improved
profitability.

It is measured by:

    Reliable diagnostic observations.

    Reproducible research results.

    Preserved trading behavior.

    Better-informed strategy hypotheses.

The central principle remains:

    V3 should improve our understanding
    of the existing strategy,

    not change the strategy itself.

Proceed with implementation, regression verification
and A005 analysis.


---

## Response

R005 approved the revised design with no blocking items. Its six non-blocking comments were all incorporated, as
recorded in section 12 of the v3 spec.

| ID | Point | Response |
|---|---|---|
| R005-F01 | Earliest availability of indicators after the open | An availability table and a `notYetAvailable` count are added; A005 separates structural gaps (too little history after the open) from data gaps (spec 4.3, sections 6 and 10) |
| R005-F02 | Meaning of completeness | `horizonComplete` means complete under the label convention only; invalid candles do not count as observed; an empty interval is never read as "did not touch"; the missing 13:15 candle on 2026-08-14 affects only trades whose interval contains it (spec 5.2, section 7) |
| R005-F03 | Upper bound for the close candle | Changed to `close - 5 <= t <= close` (spec 5.5) |
| R005-F04 | Numeric edge cases | On a flat window trend efficiency and realized volatility are 0, not missing; the candle validity check applies only to the new metrics (spec 4.3, 4.5) |
| R005-F05 | Indirect effect of D009 on the trade sample | Written into spec section 7 and the A005 requirements. D009 is recorded as a possible mechanism, not a confirmed effect; to be checked in A005 |
| R005-F06 | Precision of the comparison whitelist | The comparison script gets precondition checks, unique alignment keys, type comparison, a whitelist of explicit field paths and a fixed output format (spec section 8) |
