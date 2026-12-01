# R004 — Review of the version 3 design (external review, verbatim)

- Review ID: R004
- Reviewed: the first version 3 design (diagnostic facts only), against baseline v2 and A004
- Reviewer: another LLM model (external review, provided by the user on 2026-11-30)
- Reviewer's decision: see "Review Decision" in the text below (approved with minor revisions)
- Response by: Claude Opus 5.5 (`claude-opus-5-5`), 2026-11-30
- Design after the response: [v3 spec](../../../docs/superpowers/specs/2026-11-30-odte-spx-v3-diagnostic-facts-design.md), section 12

Its text is reproduced below as provided, without the user's one-line preface.

---

# R004 — TradeEVO V3 Strategy Design Review

## 1. Review Metadata

- Review ID: R004
- Reviewed Design: ODTE-SPX Credit Spread Strategy V3
- Previous Baseline: Strategy Version 2
- Previous Analysis: A004
- Expected Next Analysis: A005
- Review Decision: APPROVED WITH MINOR REVISIONS
- Trading Decision Changes: NOT ALLOWED
- Core Framework Changes: NOT REQUIRED


## 2. Overall Assessment

Option B is approved.

Version 3 should improve diagnostic capability without
changing any existing trading decisions.

The proposed approach is preferable to immediately replacing
the existing VIX and ADD confirmation rules.

The current dataset contains only 111 trades, and the pricing
model still has substantial uncertainty.

Introducing new trading rules before understanding the
relationships between market behavior and trade quality
could lead to overfitting.

The intended evolution is:

    V1 — Initial Trading Strategy
        |
        v
    V2 — Data Reliability
        |
        v
    V3 — Diagnostic Capability
        |
        v
    A005 — Evidence-Based Analysis
        |
        v
    Future Strategy Candidates

V3 should improve our ability to distinguish:

- Poor entry direction.
- Poor entry timing.
- Insufficient strike safety.
- Temporary adverse price movements.
- Market regime dependency.
- Pricing model errors.
- Exit-related losses.

The proposed implementation is compatible with the existing
MarketView, BacktestReplay, Trade and strategy aggregation
architecture.

No major TradeEVO Core Framework changes are required.


## 3. P1 Review — VIX and ADD Dynamics

Review Decision: APPROVED WITH MINOR CLARIFICATIONS

The proposed indicators are appropriate:

- vixChange15mPct
- vixChange30mPct
- addChange15m
- addChange30m

Using the actual timestamp of the current observation as
the reference for lookback calculations is correct.

Example:

    Evaluation time:       10:30
    Latest valid VIX:      10:25
    Target reference:      10:10
    Allowed reference:     10:05–10:10

This avoids measuring the lookback from an evaluation
timestamp that does not correspond to the actual data.


### 3.1 Actual Lookback Duration

Finding: R004-F01
Priority: LOW

The proposed five-minute tolerance means that a nominal
15-minute change may represent a period of 15–20 minutes.

This difference may affect the distribution of the
resulting indicators.

Recommended optional diagnostic fields:

    vixLookback15mActualMinutes
    vixLookback30mActualMinutes
    addLookback15mActualMinutes
    addLookback30mActualMinutes

To control trace size, these fields may be:

- Recorded only when the actual lookback differs from
  the nominal lookback.
- Included only in entryFacts.
- Reported through aggregated coverage statistics.

This is not an implementation blocker.


### 3.2 Existing addChange30m Definition

Finding: R004-F02
Priority: LOW

The existing MarketView implementation does not impose
an earliest acceptable reference timestamp when calculating
addChange30m.

The revised definition is more appropriate for research.

However, changing an existing fact's meaning may introduce
compatibility issues for other strategy configurations.

Preferred option:

    addChange30m:
        Preserve the existing definition.

    addChange30mStrict:
        Apply the new five-minute reference tolerance.

Alternatively, if there are no other consumers of the
existing fact, changing addChange30m directly is acceptable.

In that case:

- Document the fact definition change.
- Include it in the V2/V3 comparison allowlist.
- Verify that no existing decision rule consumes it.
- Ensure that historical analyses distinguish the two
  definitions.

This is not an implementation blocker.


### 3.3 Data Quality

All VIX change calculations must use validated observations.

Requirements:

- Current observation must be VALID.
- Reference observation must be accepted by VIX validation.
- Reference observation must be inside the permitted window.
- Missing reference observations must produce UNKNOWN.
- Rejected observations must never be used as reference values.
- Previously accepted observations must retain their original
  timestamps.
- No future observations may be used.

D008 remains an outstanding data-source issue.

Dynamic VIX calculations may be particularly sensitive to
incorrect values that happen to pass plausibility validation.


## 4. P2 Review — SPX Trend and Volatility

Review Decision: APPROVED

The proposed indicator set is appropriate.

| Fact                    | Research Purpose                 |
|-------------------------|----------------------------------|
| spxChange30mPts         | Absolute price movement          |
| spxChange30mEm          | Normalized price movement        |
| trendEfficiency30m      | Trend versus oscillation         |
| realizedVol30m          | Recent realized volatility       |
| realizedVsImplied30m    | Relative volatility environment  |
| openingRangePts         | Early-session price range        |
| openingRangeEm          | Normalized opening range         |

There is no immediate need to add more indicators or
additional lookback windows.


### 4.1 Trend Efficiency

The proposed Trend Efficiency Ratio definition is correct.

    ER =
        abs(P6 - P0)
        /
        sum(abs(P[i] - P[i-1]))

Requirements:

- Exactly seven consecutive five-minute closing prices.
- No missing intermediate candles.
- No future candles.
- Return UNKNOWN when the required history is unavailable.
- Return zero when the denominator is zero.

Example A:

    6000 -> 6005 -> 6010 -> 6015
         -> 6020 -> 6025 -> 6030

    Net movement = 30
    Total movement = 30
    ER = 1.0

Example B:

    6000 -> 6020 -> 5995 -> 6025
         -> 6005 -> 6035 -> 6030

    Net movement = 30
    Total movement = 130
    ER = approximately 0.23

Both examples have the same net movement, but substantially
different price-path characteristics.

ER must be interpreted together with price direction
and movement magnitude.

ER alone does not identify whether the market is
trending upward or downward.


### 4.2 Realized Volatility

The proposed definition is appropriate:

    r[i] = ln(P[i] / P[i-1])

    realizedVol30m =
        sqrt(sum(r[i]^2))

Requirements:

- Use the same seven consecutive candles as
  trendEfficiency30m.
- Require positive closing prices.
- Return UNKNOWN when the required history is unavailable.
- Do not annualize the result.
- Document that the metric represents realized volatility
  over the observed 30-minute window.

The definition should remain consistent across future
strategy versions.


### 4.3 Realized vs Implied Volatility

Review Decision: APPROVED

This is a valuable additional diagnostic indicator.

    impliedVol30m =
        vix / 100
        *
        sqrt(30 / (252 * 390))

    realizedVsImplied30m =
        realizedVol30m / impliedVol30m

Interpretation:

    Ratio < 1:
        Observed realized volatility is below the
        VIX-derived volatility estimate.

    Ratio = 1:
        Observed realized volatility approximately
        matches the VIX-derived estimate.

    Ratio > 1:
        Observed realized volatility is above the
        VIX-derived volatility estimate.

Important limitations:

- VIX represents approximately 30-day implied volatility.
- Scaling VIX to a 30-minute horizon is an approximation.
- The result does not represent actual SPX 0DTE
  implied volatility.
- The denominator uses current VIX rather than an
  implied volatility forecast made 30 minutes earlier.
- A ratio above 1 does not establish that options
  are underpriced.
- A ratio below 1 does not establish a profitable
  premium-selling opportunity.

The ratio should remain a descriptive research metric
in V3.

Do not introduce trading thresholds.


### 4.4 Numeric Validity

Finding: R004-F03
Priority: MEDIUM

All newly calculated indicators should explicitly validate:

- Positive prices when logarithms are required.
- Positive denominators.
- Valid expected-move estimates.
- Finite input values.
- Finite calculated results.

NaN and Infinity must not appear in facts or serialized
backtest results.

When calculation is impossible, omit the fact.

This requirement must not modify existing V2 facts
or trading decisions.


## 5. Opening Range Review

Review Decision: APPROVED WITH REQUIRED CLARIFICATION

Finding: R004-F04
Priority: MEDIUM

Using the first six consecutive candles is a practical
way to accommodate the two observed candle timestamp
conventions:

    First candle at 09:30

    or

    First candle at 09:35

However, the current definition could incorrectly accept
a delayed beginning of the trading session.

Example:

    09:45
    09:50
    09:55
    10:00
    10:05
    10:10

These are six consecutive candles, but they do not
represent the first 30 minutes of the session.


### 5.1 Revised Opening Range Definition

Opening Range is available only when:

1. The first regular-session candle has a timestamp
   of 09:30 or 09:35.

2. The six required candles are consecutive.

3. All six candles are available at evaluation time T.

4. All required high and low prices are valid.

Otherwise:

    openingRangeHigh = UNKNOWN
    openingRangeLow  = UNKNOWN
    openingRangePts  = UNKNOWN
    openingRangeEm   = UNKNOWN

The EM-normalized value additionally requires a valid
and positive emDay.

The point-based opening range may still be available
when emDay is missing.


### 5.2 Timestamp Limitation

The underlying candle timestamp convention remains
unconfirmed.

Using six candles accommodates both observed timestamp
patterns, but does not independently prove that the
candles represent the exact intended market interval.

This limitation must be documented in A005.

Do not modify the existing V2 candle availability
convention as part of V3.


## 6. Full-Horizon Observation Review

Review Decision: APPROVED WITH REQUIRED REVISIONS

This is the most important component of V3.

A004 reports that:

- 34 trades exited through stop-loss.
- 30 of those trades were still OTM at exitBy.
- 12 were more than 0.5 EM away from the short strike.

These observations cannot fully distinguish entry
quality, strike safety and exit behavior.

Continuing underlying-price observation after the
actual simulated exit is therefore essential.

Example:

    Entry:                 10:00
    Actual simulated exit: 11:00
    Observation end:       15:45

The actual trade ends at 11:00.

The diagnostic observation continues until 15:45.

This allows the research process to distinguish:

- Poor directional selection.
- Poor entry timing.
- Insufficient initial strike distance.
- Temporary adverse movement.
- Subsequent recovery.
- Breaches that occurred after the actual trade exited.
- Potential pricing-model-induced exits.

All original V2 fields must remain unchanged.


### 6.1 Fixed-Horizon Timestamp Consistency

Finding: R004-F05
Priority: HIGH
Status: REQUIRED BEFORE IMPLEMENTATION

The current design uses different candle availability
rules for full-horizon and fixed-horizon observations.

Full-horizon definition:

    candle.t <= exitBy - 5

Fixed-horizon definition:

    candle.t <= entryTime + N

Example:

    Entry time: 10:00
    Target:     10:30

Under the V2 MarketView convention, the latest available
candle at 10:30 is the candle labeled 10:25.

The proposed fixed-horizon definition may instead use
the candle labeled 10:30.

Because these are retrospective diagnostic outcomes,
this does not necessarily introduce look-ahead into
actual trading decisions.

However, it introduces inconsistent time semantics.


### Revised Definition

    targetTime = entryTime + N minutes

    candleCutoff =
        targetTime - CANDLE_DELAY_MINUTES

    referenceCandle =
        Latest eligible candle at or before candleCutoff

Requirements:

- targetTime must not exceed exitBy.
- Reference candle must belong to the post-entry
  observation interval.
- Reference candle must be sufficiently close to
  candleCutoff.
- Recommended maximum reference tolerance: 5 minutes.
- Return UNKNOWN when the reference candle is unavailable.

Apply this consistently to:

    distanceAt30mEm
    distanceAt60mEm
    distanceAt120mEm

The selected convention should be explicitly documented.


### 6.2 First Post-Entry Candle

Finding: R004-F06
Priority: MEDIUM

The current observation range excludes candles whose
timestamps equal entryTime.

    candle.t > entryTime

If the candle timestamp represents its starting time,
the candle labeled 10:00 may represent the market
movement between 10:00 and 10:05.

Excluding that candle could omit the first five minutes
of actual post-entry price movement.

The existing V2 implementation has a similar timestamp
convention for breached and maxMoveTowardShortEm.

Do not modify these original fields in V3.

For the new diagnostic fields, explicitly document
whether the observation represents:

- Actual post-entry market movement.

or:

- Movement measured using the existing conservative
  candle-label convention.

Until the source timestamp convention is confirmed,
retaining the existing convention is acceptable.

However, A005 must acknowledge that the resulting
breach measurements are approximations.


### 6.3 Full-Horizon Data Completeness

Finding: R004-F07
Priority: HIGH
Status: REQUIRED BEFORE IMPLEMENTATION

The current design does not distinguish complete
observation periods from observation periods containing
missing candles.

Example:

    Entry:          10:00
    Observation end:15:45

    Missing candles:
        13:00–14:00

If none of the available candles touches the short
strike, this does not establish that no breach occurred.

Recommended additional fields:

    horizonExpectedBars
    horizonObservedBars
    horizonComplete

Definitions:

    horizonExpectedBars =
        Number of expected five-minute candles in
        the defined observation interval.

    horizonObservedBars =
        Number of valid observed candles in that
        interval.

    horizonComplete =
        All expected candles are present.

Completeness must verify expected timestamps rather
than only comparing the number of candles.

Use the actual session boundaries where available.


### Revised Breach Semantics

    If any observed candle touches or crosses the
    short strike:

        horizonBreached = true

    Else if horizonComplete:

        horizonBreached = false

    Else:

        horizonBreached = UNKNOWN

An incomplete observation can establish that a breach
occurred, but cannot establish that no breach occurred.

A005 must distinguish:

- Confirmed breach.
- Confirmed no breach.
- Unknown due to incomplete observation.

Do not include UNKNOWN observations in the denominator
of a confirmed breach-rate calculation without
explicitly reporting the exclusion.

For incomplete observations, measured MAE, MFE and
minimum strike distance describe only the observed
portion of the interval.

They must not be interpreted as complete-horizon
extreme values.


### 6.4 Horizon MAE and MFE

Finding: R004-F08
Priority: MEDIUM

The definitions should explicitly specify direction,
price references and non-negative boundaries.

For CALL Credit Spread:

    horizonMaePts =
        max(0, highestHigh - entrySpx)

    horizonMfePts =
        max(0, entrySpx - lowestLow)

For PUT Credit Spread:

    horizonMaePts =
        max(0, entrySpx - lowestLow)

    horizonMfePts =
        max(0, highestHigh - entrySpx)

Normalized values:

    horizonMaeEm =
        horizonMaePts / entryExpectedMovePts

    horizonMfeEm =
        horizonMfePts / entryExpectedMovePts

Requirements:

- Use the original entry SPX value.
- Use the original entry expected move.
- Do not recalculate entry expected move using
  subsequent VIX observations.
- MAE and MFE must be non-negative.
- Return UNKNOWN when no valid observation exists.
- Return UNKNOWN for EM-normalized values when
  the denominator is invalid.

Recommended additional field:

    entryExpectedMovePts

This avoids requiring downstream analysis tools to
recalculate the same expected-move estimate.


### 6.5 Minimum Short-Strike Distance

The proposed signed-distance convention is correct.

For CALL Credit Spread:

    distance = shortStrike - SPX

For PUT Credit Spread:

    distance = SPX - shortStrike

Interpretation:

    distance > 0:
        Underlying remains OTM relative to short strike.

    distance = 0:
        Underlying touches the short strike.

    distance < 0:
        Underlying crosses the short strike.

For full-horizon minimum distance:

    CALL:
        horizonMinDistancePts =
            shortStrike - highestHigh

    PUT:
        horizonMinDistancePts =
            lowestLow - shortStrike

Use the same observation interval as horizonBreached.

The following invariant should hold when a breach
has been observed:

    horizonMinDistancePts <= 0

The EM-normalized field must preserve the sign.


### 6.6 Time Near Short Strike

Finding: R004-F09
Priority: LOW

The current definition is:

    minutesNearShort =
        Number of candles touching the designated
        proximity region * 5

This does not represent the exact number of minutes
that SPX remained near the short strike.

A candle may touch the region for only a few seconds.

Preferred name:

    nearShortBarCount

Alternatively, retain:

    minutesNearShort

but explicitly describe it as:

    A five-minute-bar-based proximity exposure proxy.

It must not be interpreted as precise elapsed time.

The proposed proximity threshold:

    0.25 * entryExpectedMovePts

is acceptable as a descriptive research assumption.

Do not optimize it in V3.


### 6.7 Close Distance and Expiration Outcome

Finding: R004-F10
Priority: MEDIUM

The final available candle is not necessarily the
actual closing candle.

Example:

    Expected session close: 16:00

    Last available candle: 14:30

The final available price cannot establish whether
the position expired OTM.

Requirements:

- Verify that the final candle corresponds to the
  expected session close under the supported timestamp
  convention.
- Account for early-close sessions where supported.
- Return UNKNOWN if closing observations are incomplete.
- Do not substitute an earlier price without disclosure.

Preferred field name:

    closeOtm

Alternatively:

    expiredOtm

may be retained if clearly documented as a
closing-price-based expiration proxy.

The final SPX candle is not necessarily identical
to the official option settlement value.

This distinction should be retained in A005.


## 7. Optional Additional Diagnostic Indicator

Finding: R004-F11
Priority: LOW

Recommended indicator:

    horizonMaeToInitialDistance

Definition:

    horizonMaeToInitialDistance =
        horizonMaePts / initialShortStrikeDistancePts

Where:

    CALL:
        initialShortStrikeDistancePts =
            shortStrike - entrySpx

    PUT:
        initialShortStrikeDistancePts =
            entrySpx - shortStrike

Interpretation:

    Ratio = 0.25:
        Adverse movement consumed 25% of the
        initial short-strike safety distance.

    Ratio = 0.75:
        Adverse movement consumed 75% of the
        initial short-strike safety distance.

    Ratio = 1.0:
        Adverse movement reached the short strike.

    Ratio > 1.0:
        Adverse movement exceeded the initial
        short-strike safety distance.

Example:

| Trade | Horizon MAE | Initial Distance | Ratio |
|-------|-------------|------------------|-------|
| A     | 20          | 80               | 0.25  |
| B     | 60          | 80               | 0.75  |
| C     | 100         | 80               | 1.25  |

Advantages:

- Easy to interpret.
- Does not require option mark prices.
- Does not require VIX-based EM normalization.
- Directly measures consumption of initial strike distance.

Limitations:

- The selected strike is still indirectly influenced
  by the strike-selection and pricing model.
- Incomplete horizon observations may underestimate
  actual adverse movement.

This field is optional because A005 can calculate it
from existing proposed fields.

Do not expand V3 implementation scope solely to
include this metric.


## 8. Entry Facts Review

Review Decision: APPROVED

The entryFacts addition is valuable.

It allows downstream research to analyze trade-entry
conditions without reading the complete evaluation trace.

Requirements:

- Capture the final Evaluator facts snapshot.
- Include both MarketView facts and evaluator-derived facts.
- Include strike-related facts.
- Include credit-related facts.
- Include wall-comparison facts.
- Include all available new diagnostic facts.
- Preserve original fact values and types.
- Store an immutable snapshot.
- Do not depend on trace being enabled.
- Do not include any information obtained after entry.

The following should hold when trace is enabled:

    trade.entryFacts == entryDecision.facts

Full-horizon observations must remain separate from
entryFacts.

Do not place future outcome information inside
the entry facts snapshot.


## 9. Fact Coverage Review

Finding: R004-F12
Priority: MEDIUM

The proposed factCoverage metric is useful.

However, one aggregate coverage ratio may hide
important availability differences.

Recommended coverage scopes:

### 9.1 Entry Window Steps

All actual evaluation steps inside the configured
entry window.

Purpose:

    Measure general indicator availability.

### 9.2 Eligible Entry Steps

Evaluation steps inside the entry window where:

- No position is open.
- The daily entry limit has not been reached.

This scope should be measured before requiring
market-data validity or score qualification, so that
missing facts remain visible in the denominator.

Purpose:

    Measure indicator availability when the strategy
    could potentially consider an entry.

### 9.3 Actual Entry Steps

Evaluation steps where a simulated trade is opened.

Purpose:

    Measure indicator availability for completed trades.

Recommended structure:

    factCoverage:
        vixChange15mPct:
            entryWindow:
                available: 950
                total: 1000
                coverage: 0.95

            eligibleEntry:
                available: 450
                total: 500
                coverage: 0.90

            actualEntry:
                available: 105
                total: 111
                coverage: 0.946

The numbers above are illustrative.

For every coverage statistic, retain:

- Available observation count.
- Total observation count.
- Coverage ratio.

If the denominator is zero, return UNKNOWN rather
than reporting zero or 100%.

Fact coverage must be calculated independently of
whether trace serialization is enabled.


## 10. Pricing Hash Review

Review Decision: APPROVED WITH MINOR CLARIFICATION

Finding: R004-F13
Priority: LOW

The pricingHash should identify the complete effective
pricing-model configuration.

Include:

- Pricing model ID or type.
- Resolved parameter values.
- Default parameter values as resolved.
- Effective parameter overrides.
- Effective time-model parameters.
- Other settings that affect the selected pricing model.

Exclude:

- Run ID.
- Execution timestamp.
- Output file path.
- Other unrelated run metadata.

Recommended implementation:

    pricingHash =
        SHA-256(canonicalResolvedPricingConfiguration)

Use the existing Canonical JSON mechanism.

Requirements:

- JSON property order must not affect the hash.
- Identical effective configurations must produce
  identical hashes.
- Different effective pricing configurations must
  produce different hashes.
- Different model types must be distinguishable.
- Equivalent explicit and default parameter values
  should produce the same effective-configuration hash.

The engine commit must remain independently recorded.

Identical pricing parameters do not guarantee
identical pricing implementations.


## 11. V2/V3 Regression Review

Review Decision: STRONGLY APPROVED

The most important acceptance criterion is that V3
does not change existing trading behavior.

Expected baseline results:

    Strategy Version: 2

    Valid trading days: 146

    Total trades: 111

    Win rate: 69.4%

    Net P&L: +$286

    Expectancy: +$2.58

    Profit factor: 1.10

    Maximum drawdown: $1,058

These figures are reported V2 results, not independently
executed V3 results.

V3 must reproduce the original unrounded values,
not merely these displayed rounded figures.


### 11.1 Strict Allowlist Comparison

Use the official V2 run:

    20261130-041421-81f7c529

Do not use a new V2 run generated with the V3 engine
as the only comparison reference.

Compare all existing result fields, including:

- Trades.
- Trade entry times.
- Trade exit times.
- Entry directions.
- Short and long strikes.
- Entry prices.
- Exit prices.
- Exit reasons.
- Individual trade P&L.
- Existing MAE and MFE.
- Existing breach measurements.
- Daily summaries.
- Existing metrics.
- Existing group statistics.
- Rule statistics.
- Data-quality statistics.
- VIX rejection records.
- Real-trade comparisons.
- Data errors.
- Warnings.

For every original trace step, compare:

- Date.
- Evaluation time.
- Decision.
- Reason.
- CALL score.
- PUT score.
- Rule results.
- Selected direction.
- Existing candidate information.
- Existing facts.
- Existing quality information.

Align trace steps by date and evaluation timestamp.

Verify that no original trace step is missing and
that no unexpected additional step appears.


### 11.2 Allowed Differences

Allow differences only in explicitly documented
fields, including:

- New diagnostic facts.
- New trade observation fields.
- entryFacts.
- factCoverage.
- Approved addChange30m definition change, if retained.
- Strategy version.
- Strategy hash.
- Engine commit.
- Run ID.
- Run timestamps.
- Newly added pricingHash.
- Other explicitly identified run metadata.

Do not broadly ignore entire sections simply because
they contain new fields.

The comparison must detect unexpected changes in
any existing field.


### 11.3 Regression Comparison Script

Finding: R004-F14
Priority: MEDIUM

The design currently proposes keeping the comparison
script in a scratchpad.

I disagree with this approach.

TradeEVO will repeatedly perform diagnostic upgrades
and behavior-preserving implementation changes.

A reusable comparison script would support future
regression verification.

Recommended location:

    scripts/
        compare-diagnostic-runs.py

The script should:

- Accept baseline and candidate run files.
- Compare existing decision-related fields.
- Apply an explicit allowlist.
- Report missing fields.
- Report unexpected field differences.
- Report changed decisions.
- Report changed trades.
- Report changed metrics.
- Exit with a failure status when unexpected
  differences are detected.

The script should remain simple.

Do not implement a new complex comparison framework.

If the comparison script is not committed, retain
its exact implementation and invocation in a
reproducible research artifact.

A005 should include:

- Comparison command.
- Baseline run ID.
- Candidate run ID.
- Comparison result.
- Allowed differences.
- Unexpected differences.

Expected result:

    Decision differences:    0
    Trade differences:       0
    Existing metric changes: 0
    Rule result differences: 0


## 12. Trace Size and Performance

Finding: R004-F15
Priority: LOW

The proposed trace-growth limit of 30% is reasonable.

Define:

    traceGrowth =
        (v3TraceBytes - v2TraceBytes)
        /
        v2TraceBytes

Requirements:

- Use the same dataset.
- Use the same backtest period.
- Use equivalent trace settings.
- Use the same JSON serialization format.
- Compare uncompressed sizes consistently.

The entryFacts addition is outside the trace section,
so total result growth should also be reported.

Recommended performance statistics:

- Original trace bytes.
- New trace bytes.
- Trace growth percentage.
- Original total result bytes.
- New total result bytes.
- Total result growth percentage.
- Backtest execution time.

No additional strict execution-time threshold is
required for V3.

Avoid introducing complex optimization before
measuring actual performance.

If trace growth exceeds 30%, investigate repeated
or unnecessary diagnostic information before removing
important diagnostic fields.


## 13. A005 Analysis Requirements

Review Decision: APPROVED WITH ADDITIONAL CLARIFICATIONS

A005 should evaluate the usefulness of the new
diagnostic metrics.

Its objective is not to establish that any individual
indicator is profitable.

Its objective is to determine whether the new
indicators provide useful information about:

- Entry quality.
- Price-path risk.
- Strike safety.
- Market environment.
- Trading outcome stability.


### 13.1 Recommended Analysis Dimensions

| Analysis Group           | Purpose                         |
|--------------------------|---------------------------------|
| Winning vs losing        | Relationship with simulated P&L |
| Low MAE vs high MAE      | Underlying adverse movement     |
| Low MFE vs high MFE      | Favorable movement              |
| Breached vs not breached | Strike safety                   |
| CALL vs PUT              | Direction-specific differences  |
| Early vs late entry      | Time dependency                 |
| April-August vs Sep-Nov  | Period stability                |
| Traded vs no-trade days  | Opportunity and selection bias  |
| Rule combinations        | Scoring-system characteristics  |

Report both absolute and normalized measurements.

Do not rely exclusively on EM-normalized values.


### 13.2 No-Trade Day Analysis

No-trade days do not have an actual entry time,
direction or selected short strike.

Therefore, trade-specific full-horizon metrics
cannot be directly calculated for them.

For V3, no-trade analysis should primarily examine:

- Indicator distributions.
- Score distributions.
- Data availability.
- Market environment.
- Maximum CALL and PUT scores.
- Reasons for entry rejection.

If hypothetical entry outcomes are analyzed,
explicitly define:

- Hypothetical entry time.
- Hypothetical direction.
- Hypothetical strike-selection method.
- Eligibility conditions.
- Observation horizon.

Do not select hypothetical entries retrospectively
based on favorable future outcomes.


### 13.3 Statistical Independence

The 111 historical trades remain a limited sample.

Adding thousands of evaluation trace observations
does not create thousands of independent samples.

Adjacent 15-minute and 30-minute indicators use
substantially overlapping observations.

Multiple evaluation steps within the same trading
day are also correlated.

A005 should:

- Report the number of trades.
- Report the number of unique trading days.
- Report the number of evaluation steps separately.
- Avoid treating correlated observations as independent.
- Report subgroup sample sizes.
- Distinguish exploratory findings from validated findings.
- Avoid excessive subgroup comparisons.
- Avoid excessive threshold searches.

Where practical, use trading-day-level comparisons.

Do not assume that a strong relationship discovered
within the current dataset will generalize to
future trading sessions.


### 13.4 Pricing-Independent Outcomes

The new indicators should primarily be evaluated
against underlying-price outcomes:

- horizonMaePts.
- horizonMaeEm.
- horizonMfePts.
- horizonMinDistancePts.
- horizonMinDistanceEm.
- horizonBreached.
- Fixed-horizon strike distances.
- Initial strike distance consumption.

Simulated P&L remains useful but should not be
the sole outcome used to evaluate entry indicators.

A005 should explicitly distinguish:

- Relationships with underlying market behavior.
- Relationships with simulated trading performance.

A factor associated with simulated profitability
but not with better underlying-price outcomes
may be affected by pricing or exit assumptions.

Conversely, improved strike safety does not
automatically establish better profitability.


### 13.5 Entry-Time and Horizon Effects

Full-horizon observation periods differ according
to entry time.

For example:

    Trade A:
        Entry = 10:00
        Observation end = 15:45

    Trade B:
        Entry = 14:00
        Observation end = 15:45

Trade A has a substantially longer opportunity
to experience adverse movement or breach.

Consequently:

- Full-horizon MAE may depend on observation duration.
- Breach probability may depend on observation duration.
- Minimum strike distance may depend on observation duration.

A005 should compare trades with similar entry times
where appropriate.

Use fixed-horizon measurements to supplement
full-horizon measurements.

Always report the number of observations available
for each fixed horizon.


## 14. E007/E008 and E010-E012 Review

Finding: R004-F16
Priority: MEDIUM

Review Decision: PARTIALLY DISAGREED

The design proposes merging E007 and E008 into
E010–E012.

However, ablation and rule replacement answer
different research questions.

| Experiment       | Research Question                    |
|------------------|--------------------------------------|
| VIX Ablation     | Is VIX better than no VIX rule?      |
| VIX Dynamics     | Is dynamic VIX better than old VIX?  |
| ADD Ablation     | Is ADD better than no ADD rule?      |
| ADD Dynamics     | Is dynamic ADD better than old ADD?  |

Suppose:

    Existing VIX rule expectancy = $2

    Dynamic VIX rule expectancy = $5

    No VIX rule expectancy = $8

The dynamic rule improves upon the existing rule,
but both remain inferior to removing the rule.

Therefore, rule replacement does not establish the
independent contribution of the indicator.

Recommendation:

Retain the original experiments:

    E007 — VIX Rule Ablation

    E008 — ADD Rule Ablation

Change their status to:

    DEFERRED

Do not classify them as superseded by the dynamic
rule experiments.

Their necessity can be reassessed after A005.

This does not expand V3 implementation scope.


### 14.1 Candidate Independence

The future candidate experiments should be defined as:

    E010:
        Replace the VIX confirmation rule only.

    E011:
        Replace the ADD confirmation rule only.

    E012:
        Replace both confirmation rules.

E012 is a combined modification.

It is incorrect to describe all three experiments
as changing only one confirmation rule.

Each candidate should independently branch from
the accepted V3 baseline.

The combined experiment may be executed after
the individual effects are understood.

Do not implement these candidates in V3.


## 15. Validation Dataset Review

Finding: R004-F17
Priority: MEDIUM

The current design states that genuinely unseen
validation data begins on 2026-11-25.

However, the design also discusses abnormal volume
observations on 2026-11-30.

This indicates that some post-November-24 market data
has already been examined.

Data-quality inspection does not necessarily
invalidate an entire trading session for all
future validation purposes.

The important issue is whether information from
that session influenced candidate design.

Recommended validation definition:

    Validation data must not have been used for:

    - Candidate design.
    - Feature selection.
    - Threshold selection.
    - Parameter optimization.
    - Acceptance criteria selection.
    - Candidate performance evaluation.

For each future candidate, record:

- Candidate specification freeze date.
- Acceptance criteria freeze date.
- Development dataset.
- Previously examined reference dataset.
- Validation start date.
- Validation dataset access history, where practical.

Until sufficient genuinely unseen observations
are available, candidate results should remain:

    PENDING_VALIDATION

or:

    INCONCLUSIVE

Do not automatically promote a candidate to the
official strategy because historical results improve.


## 16. Additional Tests

The proposed test coverage is generally appropriate.

Add the following cases where not already covered.


### 16.1 Market Indicators

- Reference point exactly at the target timestamp.
- Reference point exactly at the earliest permitted time.
- Reference point outside the permitted tolerance.
- Different current timestamps for VIX and ADD.
- Latest VIX rejected but an earlier accepted value
  remains valid.
- Invalid or non-positive price for logarithmic calculations.
- Invalid expected-move denominator.
- Non-finite calculated result.
- Missing intermediate SPX candle.
- Insufficient lookback history.


### 16.2 Opening Range

- First candle at 09:30.
- First candle at 09:35.
- First candle at 09:40 or later.
- Missing first regular-session candle.
- Missing intermediate opening-range candle.
- Sixth candle not yet available.
- Sixth candle available.
- Point-based range available but emDay unavailable.


### 16.3 Full-Horizon Observation

- CALL trade with no breach.
- PUT trade with no breach.
- Breach after actual simulated exit.
- Breach exactly at the short strike.
- Breach during an incomplete observation period.
- No observed breach during an incomplete period.
- No valid post-entry candles.
- Missing intermediate candles.
- Missing final observation candle.
- Negative signed minimum strike distance.
- MAE equal to zero.
- MFE equal to zero.
- Correct direction-specific MAE and MFE.
- Fixed horizon exactly equal to exitBy.
- Fixed horizon after exitBy.
- Fixed-horizon reference outside tolerance.
- Incomplete closing data.
- Valid closing data.
- Early-close session where supported.


### 16.4 Entry Facts and Coverage

- entryFacts equals the final entry decision facts.
- entryFacts exists with trace disabled.
- entryFacts does not change after entry.
- Future outcome fields are excluded from entryFacts.
- Coverage is calculated with trace disabled.
- Missing facts reduce coverage.
- Zero coverage denominator is handled correctly.
- Actual-entry coverage denominator matches trade count.


### 16.5 Pricing Hash

- Identical effective configurations produce identical hashes.
- Different JSON property ordering produces identical hashes.
- Different effective overrides produce different hashes.
- Different pricing model types are distinguished.
- Equivalent explicit and default settings produce
  identical effective-configuration hashes.
- Unrelated run metadata does not affect pricingHash.


### 16.6 Regression

- Existing example data produces identical decisions.
- Existing example data produces identical trades.
- Original facts remain unchanged except for explicitly
  approved definition changes.
- Official historical V2 and V3 runs have identical
  original trading results.
- No changes occur when trace serialization is disabled.
- Unexpected field differences fail the comparison.


## 17. Review Findings Summary

| ID        | Finding                          | Priority |
|-----------|----------------------------------|----------|
| R004-F01  | Actual lookback duration         | LOW      |
| R004-F02  | addChange30m compatibility      | LOW      |
| R004-F03  | Numeric validity                 | MEDIUM   |
| R004-F04  | Opening range start validation   | MEDIUM   |
| R004-F05  | Fixed-horizon time consistency   | HIGH     |
| R004-F06  | First post-entry candle          | MEDIUM   |
| R004-F07  | Horizon data completeness        | HIGH     |
| R004-F08  | Exact MAE/MFE definitions         | MEDIUM   |
| R004-F09  | Near-strike exposure semantics   | LOW      |
| R004-F10  | Closing observation validity     | MEDIUM   |
| R004-F11  | MAE / initial strike distance    | LOW      |
| R004-F12  | Coverage scopes                  | MEDIUM   |
| R004-F13  | Effective pricing hash            | LOW      |
| R004-F14  | Reusable regression script       | MEDIUM   |
| R004-F15  | Trace growth measurement         | LOW      |
| R004-F16  | Ablation vs replacement           | MEDIUM   |
| R004-F17  | Validation dataset boundaries     | MEDIUM   |


## 18. Required Changes Before Implementation

The following five areas should be addressed before
starting implementation.

### Required Change 1 — Fixed-Horizon Time Semantics

- Unify candle availability conventions.
- Define reference timestamp tolerance.
- Define behavior when reference candles are missing.
- Define exact observation boundaries.


### Required Change 2 — Horizon Data Completeness

Add:

    horizonExpectedBars
    horizonObservedBars
    horizonComplete

Define UNKNOWN handling for incomplete observations.

Do not interpret missing observations as evidence
that no breach occurred.


### Required Change 3 — Opening Range Validation

Require:

- Valid first regular-session candle timestamp.
- Six consecutive candles.
- Causal availability.
- Valid price observations.


### Required Change 4 — Exact Outcome Definitions

Clarify:

- Non-negative MAE and MFE.
- Direction-specific calculations.
- Signed short-strike distances.
- Empty observation intervals.
- Near-strike exposure semantics.
- Closing observation validity.
- Expiration proxy limitations.


### Required Change 5 — Reproducible Regression

- Implement strict allowlist comparison.
- Compare against the official V2 run.
- Preserve the comparison procedure.
- Prefer a reusable version-controlled script.
- Report all unexpected differences.

The remaining findings are recommendations and
should not unnecessarily delay implementation.


## 19. Scope Control

Version 3 must remain a diagnostic-only release.

Do not introduce:

- New trading rules.
- New score weights.
- New score thresholds.
- New entry gates.
- New market-regime classifications.
- New entry windows.
- New strike-selection conditions.
- New stop-loss settings.
- New take-profit settings.
- Entry-confirmation persistence.
- Pricing model recalibration.
- New data sources.
- Automatic strategy optimization.

Do not implement E010–E012 in V3.

Do not change the existing VIX validation behavior.

Do not modify the candle timestamp convention used
by existing decisions.

Do not fix unrelated collector problems as part of
this release.

D008 and D009 should remain separately tracked.

The primary purpose of V3 is better observation,
not different trading behavior.


## 20. Acceptance Criteria

V3 is acceptable only when:

1. The official V3 run is generated from a clean commit.

2. The same dataset and historical period are used.

3. All 111 original trades remain identical.

4. All original entry and exit decisions remain identical.

5. All original trade P&L values remain identical.

6. All original metrics remain identical.

7. All original rule results and scores remain identical.

8. No unapproved existing fact changes occur.

9. New entry indicators are calculated causally.

10. Missing history produces UNKNOWN rather than
    undocumented substitution.

11. Full-horizon observations explicitly represent
    data completeness.

12. entryFacts is independent of trace serialization.

13. pricingHash identifies the effective pricing model.

14. Fact coverage is reported with observation counts.

15. Trace growth is measured against the V2 baseline.

16. All existing and new tests pass.

17. The regression comparison reports zero unexpected
    differences.

18. A005 records the verification results and the
    limitations of the new indicators.

Improved trading performance is not an acceptance
criterion.

Any trading-performance difference is a regression
failure, not a successful strategy improvement.


## 21. Review Scope and Limitations

This review is based on:

- The proposed V3 design document.
- Previous A001–A004 diagnostic reports.
- The existing V2 strategy configuration.
- Existing implementation code, including:
    - MarketView.java
    - BacktestReplay.java
    - OdteSpxCreditSpreadStrategy.java
    - DayData.java

The original raw market dataset and complete
backtest results have not been independently examined.

No V3 implementation has been executed.

No V3 backtest has been performed.

The following have not yet been verified:

- New indicator coverage.
- Horizon observation completeness.
- Actual trace growth.
- Runtime overhead.
- V2/V3 result equivalence.
- Statistical usefulness of the new indicators.

The additional fields, tolerance recommendations
and review priorities are reviewer recommendations.

They are not previously approved requirements or
validated trading improvements.


## 22. Final Review Decision

    APPROVED WITH MINOR REVISIONS

Architecture Change:

    NOT REQUIRED

Trading Decision Change:

    NOT ALLOWED

Implementation Readiness:

    READY AFTER REQUIRED REVISIONS

The proposed V3 design is appropriately scoped.

There is no need to introduce additional technical
indicators or redesign the strategy architecture.

The most valuable components of V3 are:

1. Dynamic VIX and ADD observations.

2. SPX trend and realized-volatility observations.

3. Full-horizon underlying-price observations.

4. Complete entry facts.

5. Strict decision-preserving regression verification.

V3 should become a stronger research baseline,
not a different trading strategy.

The success of V3 should not be measured by whether
the new indicators identify profitable trades.

It should be measured by whether A005 can reliably
explain:

- Why existing trades were profitable.
- Why existing trades were unprofitable.
- Which losses were associated with poor entry quality.
- Which losses were associated with price-path risk.
- Which trades had insufficient strike safety.
- Which outcomes may have been influenced by
  simulated pricing and exit assumptions.
- Which market characteristics have sufficiently
  consistent relationships with future trade risk.

Reliable observation must precede strategy modification.

After the required revisions are addressed,
proceed with V3 implementation and A005 analysis.


---

## Response

Response to the R004 findings, as recorded in section 12 of the v3 spec. The spec was revised accordingly and then
sent for review again (R005).

| ID | Point | Response |
|---|---|---|
| F01 | Actual look-back length | Partly accepted: it is not in each step's facts (to limit trace size); it is counted in the coverage report as exactly N minutes versus more than N minutes (spec 4.1, section 6) |
| F02 | `addChange30m` compatibility | Preferred option taken: the existing metric is unchanged and a new `addChange30mStrict` is added (spec 4.2) |
| F03 | Numeric validity | Accepted (spec 4.5) |
| F04 | Start of the opening range | Accepted (spec 4.4) |
| F05 | Time convention for fixed-horizon distances | Accepted (spec 5.4) |
| F06 | First candle after entry | The existing convention is kept and stated to be an approximation (spec 5.1) |
| F07 | Observation completeness | Accepted (spec 5.2, 5.3) |
| F08 | Exact definition of MAE and MFE | Accepted, and `entryEmPts` is added (spec 5.1, 5.3) |
| F09 | Meaning of time near the strike | Accepted, renamed `nearShortBarCount` (spec 5.3) |
| F10 | Close outcome | Accepted, renamed `closeOtm`; early-close days are not supported per day (spec 5.5) |
| F11 | MAE divided by initial distance | Not implemented: A005 can compute it from the entry SPX, the strike and `horizonMaePts` |
| F12 | Coverage scopes | Accepted (spec section 6) |
| F13 | Pricing hash | Accepted (spec section 6) |
| F14 | Reusable comparison script | Accepted, kept in the repository as `scripts/compare-diagnostic-runs.py` (spec section 8) |
| F15 | Size and run time | Accepted (spec section 8) |
| F16 | Ablation versus replacement | Accepted: E007 and E008 are DEFERRED until A005 (spec section 10) |
| F17 | Validation data boundary | Accepted (spec section 10) |
