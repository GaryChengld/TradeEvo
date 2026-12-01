# R003 — Review of A004 and next-version priorities (external review, verbatim)

- Review ID: R003
- Reviewed: A004 and the earlier diagnostic reports; the v2 baseline
- Reviewer: another LLM model (external review, provided by the user on 2026-11-30 when starting the version 3 plan)
- Reviewer's priorities: P1 dynamic VIX/ADD conditions, P2 SPX trend and volatility analysis, P3 layered entry decision
- Response by: Claude Opus 5.5 (`claude-opus-5-5`), 2026-11-30, with the user's decision on the approach
- Design that followed: [v3 spec](../../../docs/superpowers/specs/2026-11-30-odte-spx-v3-diagnostic-facts-design.md)

The review has no ID inside it; R003 is the ID given here. Its text is reproduced below as provided, without the user's
one-line preface. The reviewer did not run backtests.

---

# TradeEVO — Top 3 Strategy Improvement Priorities

## 1. Objective

Based on A004 and the previous diagnostic reports, the primary
objective is to improve Entry Decision Quality rather than
optimize simulated P&L.

The current strategy has three fundamental limitations:

1. Market indicators are evaluated primarily as static conditions.
2. SPX price behavior and market regimes are insufficiently analyzed.
3. Different types of trading conditions are combined into a
   single scoring system.

The proposed improvements are:

| Priority | Improvement                      |
|----------|----------------------------------|
| P1       | VIX and ADD Dynamics             |
| P2       | SPX Trend and Volatility Analysis|
| P3       | Layered Entry Decision System    |

All improvements should use existing market data.

No additional external data sources are required.

Each modification should be independently evaluated before
being integrated into the official strategy baseline.


## 2. Priority 1 — VIX and ADD Dynamics

### 2.1 Diagnosis

The current VIX and ADD rules primarily describe market
conditions rather than how those conditions are evolving.

Current VIX rules:

    CALL:
        currentVix > vixOpen

    PUT:
        currentVix < vixOpen

Current ADD rules:

    CALL:
        ADD < 0

    PUT:
        ADD > 0

These conditions do not sufficiently distinguish:

- Signal strength.
- Short-term direction.
- Momentum.
- Persistence.
- Market deterioration.
- Market recovery.

A001 reports the following results:

| Rule            | TRUE Expectancy | Not TRUE Expectancy |
|-----------------|-----------------|---------------------|
| PUT VIX Falling | -$6.6           | +$15.9              |
| PUT ADD Strong  | -$4.7           | +$9.5               |

These observations do not establish that VIX or ADD are
ineffective indicators.

However, they suggest that the current implementation may
not extract useful information from them.

A004 has not yet fully recomputed these individual rule
statistics after the VIX data correction.


### 2.2 VIX Dynamics

Example:

    Opening VIX = 19

    Scenario A:
        19.0 -> 18.7 -> 18.5 -> 18.2 -> 18.0

    Scenario B:
        19.0 -> 18.0 -> 16.3 -> 17.0 -> 18.0

Both scenarios have the same current VIX and opening VIX.

The existing strategy gives both scenarios the same PUT score.

However:

- Scenario A represents continuously declining volatility.
- Scenario B represents volatility recovering from an
  earlier decline.

The short-term risk characteristics may be significantly
different.

Recommended new facts:

| Fact                 | Description                       |
|----------------------|-----------------------------------|
| vixChange15mPct      | VIX change over the last 15 min   |
| vixChange30mPct      | VIX change over the last 30 min   |

Calculation:

    vixChange15mPct =
        (currentVix - vix15mAgo) / vix15mAgo * 100

    vixChange30mPct =
        (currentVix - vix30mAgo) / vix30mAgo * 100

All calculations must use validated VIX observations.

Initial candidate rules:

    CALL:
        vixChange15mPct > 0

    PUT:
        vixChange15mPct < 0

The existing opening VIX, current VIX and change from
opening VIX should remain available as contextual facts.

The objective is not to eliminate absolute VIX information,
but to incorporate recent market dynamics into the
entry decision.


### 2.3 ADD Dynamics

Example:

    Scenario A:
        +200 -> +400 -> +600 -> +800 -> +1000

    Scenario B:
        +1800 -> +1600 -> +1400 -> +1200 -> +1000

Both scenarios have a current ADD of +1000.

The existing strategy gives both scenarios the same PUT score.

However:

- Scenario A represents strengthening market breadth.
- Scenario B represents weakening market breadth.

Similarly, a negative ADD that is rapidly recovering may
represent a different trading environment from a negative
ADD that continues deteriorating.

Recommended new facts:

| Fact         | Description                       |
|--------------|-----------------------------------|
| addChange15m | ADD change over the last 15 min   |
| addChange30m | ADD change over the last 30 min   |

Calculation:

    addChange15m =
        currentADD - add15mAgo

    addChange30m =
        currentADD - add30mAgo

Initial candidate rules:

    CALL:
        addChange15m < 0

    PUT:
        addChange15m > 0

The current ADD level should remain available as market
context.

Future analysis may distinguish:

    Positive ADD + Rising ADD
        Strengthening positive breadth

    Positive ADD + Falling ADD
        Weakening positive breadth

    Negative ADD + Rising ADD
        Recovering negative breadth

    Negative ADD + Falling ADD
        Deteriorating negative breadth

These conditions should not automatically be treated as
equivalent trading signals.


### 2.4 Initial Experiment Design

Evaluate the following candidates independently.

Baseline:
    Existing V2 strategy.

Candidate A:
    Replace static VIX confirmation with
    15-minute VIX dynamics.

Candidate B:
    Replace static ADD confirmation with
    15-minute ADD dynamics.

Candidate C:
    Use both VIX and ADD dynamics.

Initially retain the existing rule weights:

    VIX weight = 1
    ADD weight = 1

Do not simultaneously modify scoreThreshold,
entryStart or unrelated strategy parameters.

Candidate C should be evaluated after the independent
effects of Candidate A and Candidate B are understood.

The 15-minute and 30-minute windows are initial research
assumptions, not validated optimal parameters.

Do not conduct extensive threshold optimization at
this stage.


### 2.5 Expected Benefit

The intended improvement is to distinguish:

- Strengthening trends from weakening trends.
- Market recovery from market deterioration.
- Current market conditions from earlier conditions.
- Persistent signals from outdated signals.

The strategy should become more sensitive to changes in
market behavior rather than relying exclusively on
static indicator values.

However, dynamic indicators may also be noisy or lagging.

Their usefulness must be established through backtesting.


## 3. Priority 2 — SPX Trend and Volatility Analysis

### 3.1 Diagnosis

A004 shows substantial performance differences between
historical periods.

| Metric        | April-August | September-November |
|---------------|--------------|--------------------|
| Trades        | 69           | 42                 |
| Win Rate      | 62%          | 81%                |
| Net P&L       | -$475        | +$761              |
| Expectancy    | -$6.9        | +$18.1             |
| Profit Factor | 0.79         | 2.10               |

These differences remain after correcting the known
VIX data-quality problems.

The current strategy primarily uses SPX position
relative to VWAP to determine market direction.

Current VWAP rules:

    CALL:
        SPX < VWAP

    PUT:
        SPX > VWAP

These rules cannot adequately distinguish:

- Strong directional trends.
- Weak directional trends.
- Range-bound markets.
- High-volatility markets.
- Low-volatility markets.
- Trend continuation.
- Potential trend reversal.

For example, SPX may rise 30 points through a smooth
directional trend or through repeated large fluctuations.

Both may satisfy the same VWAP condition, but they
represent different holding-period risks.

Market regime dependency is a plausible explanation for
the observed performance differences.

However, pricing model calibration bias and statistical
noise remain alternative explanations.


### 3.2 Recommended New Facts

Initially introduce four core SPX factors.

| Fact                | Description                     |
|---------------------|---------------------------------|
| spxChange30mEm      | Normalized 30-minute movement   |
| trendEfficiency30m  | Directional trend efficiency    |
| realizedVol30m      | Recent realized volatility      |
| openingRangeWidthEm | Normalized opening range        |


### 3.3 Normalized SPX Movement

Raw SPX-point movements are difficult to compare across
different volatility environments.

A 20-point movement may be significant on a low-volatility
day but relatively insignificant on a high-volatility day.

Proposed calculation:

    spxChange30mEm =
        (currentSPX - spx30mAgo) / emDay

Where:

    emDay = Estimated full-day expected move
            based on validated opening VIX.

Retain the original SPX-point movement as well.

This fact describes both the direction and relative
magnitude of recent market movement.

Expected-move normalization remains dependent on the
quality of the VIX-based volatility estimate.


### 3.4 Trend Efficiency Ratio

Trend Efficiency Ratio measures how directly price
moves from one point to another.

Calculation:

    TrendEfficiency =
        abs(currentPrice - initialPrice)
        /
        sum(abs(price[i] - price[i-1]))

For a 30-minute window with 5-minute observations:

    trendEfficiency30m =
        abs(P6 - P0)
        /
        (
            abs(P1 - P0)
          + abs(P2 - P1)
          + abs(P3 - P2)
          + abs(P4 - P3)
          + abs(P5 - P4)
          + abs(P6 - P5)
        )

Interpretation:

    ER close to 1:
        Highly directional price movement.

    ER close to 0:
        Predominantly oscillating price movement.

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

Both examples have the same net movement.

However, their market structures are substantially different.

Trend Efficiency does not determine direction by itself.

Use it together with spxChange30mEm.

If total absolute movement is zero, define ER as zero
and document that convention.


### 3.5 Realized Volatility

VIX describes implied volatility over a substantially
longer horizon than the current 0DTE holding period.

Recent realized volatility describes actual price
fluctuations in the underlying market.

Proposed initial metric:

    r[i] = ln(P[i] / P[i-1])

    realizedVol30m =
        sqrt(sum(r[i]^2))

Use completed observations within the preceding
30-minute window.

The initial value represents unannualized realized
volatility over that window.

Use a consistent definition throughout the research.

Realized volatility may help distinguish:

- Smooth price movement.
- Excessive price fluctuations.
- Volatility expansion.
- Volatility compression.

A004 reports:

    Stop-loss trades = 34

    Still OTM at exitBy = 30

    More than 0.5 EM away from the short strike
    at exitBy = 12

These observations suggest that price-path risk deserves
additional analysis.

A trade may ultimately remain OTM but experience
substantial adverse movement during the holding period.

However, the current evidence does not establish that
realized volatility caused the stop-loss outcomes.

Pricing uncertainty remains an important alternative
explanation.


### 3.6 Opening Range

The opening range provides information about early
market behavior.

Define:

    Opening Range:
        09:30 - 10:00 ET

    openingRangeHigh =
        Highest SPX price within the opening range.

    openingRangeLow =
        Lowest SPX price within the opening range.

    openingRangeWidth =
        openingRangeHigh - openingRangeLow

    openingRangeWidthEm =
        openingRangeWidth / emDay

This factor describes the size of early market
fluctuations relative to the estimated daily
expected move.

For example:

    Expected Move = 60 points

    Day A:
        Opening Range = 15 points
        Opening Range / EM = 0.25

    Day B:
        Opening Range = 45 points
        Opening Range / EM = 0.75

These represent different early-session environments.

However, expected move is not a fixed daily movement
budget.

A large opening range does not mean the remaining
session will necessarily have lower volatility.

The opening range must only become available after
all required candles have been completed and are
available to the strategy.

Do not introduce look-ahead bias at 10:00.


### 3.7 Initial Research Approach

Initially calculate and record these facts in the
evaluation trace.

Do not immediately assign additional score weights.

Analyze their distributions across:

- Winning trades.
- Losing trades.
- CALL trades.
- PUT trades.
- No-trade days.
- Early-entry trades.
- Later-entry trades.
- Historical periods.
- Different volatility environments.

Evaluate their relationships with:

- Full-horizon underlying MAE.
- Minimum short-strike distance.
- Full-horizon short-strike breach rate.
- Stop-loss frequency.
- Expectancy.
- Maximum drawdown.

Only introduce trading conditions when the data
provides sufficient evidence.

No arbitrary Trend Efficiency or realized volatility
threshold should be selected at this stage.


### 3.8 Expected Benefit

The strategy should gain the ability to distinguish
market conditions that have similar current prices
but different price behavior.

The intended improvement is to move from:

    Price Position

to:

    Market Behavior

This may provide a foundation for future market-regime
classification without requiring additional data sources.


## 4. Priority 3 — Layered Entry Decision System

### 4.1 Diagnosis

The current strategy combines different types of
conditions into one additive scoring system.

Current PUT scoring example:

| Rule                 | Weight |
|----------------------|--------|
| SPX Above VWAP       | 2      |
| Down Exhaustion      | 2      |
| VIX Falling          | 1      |
| ADD Strong           | 1      |
| Short Below Put Wall | 2      |
| Positive Gamma       | 1      |

Entry condition:

    Total Score >= 5

This allows different combinations of market conditions
to produce the same entry score.

Example A:

    Above VWAP         +2
    VIX Falling        +1
    ADD Strong         +1
    Positive Gamma     +1

    Total Score         5

Example B:

    Above VWAP         +2
    Short Below Wall   +2
    VIX Falling        +1

    Total Score         5

Example C:

    Down Exhaustion    +2
    Short Below Wall   +2
    Positive Gamma     +1

    Total Score         5

These combinations represent different trading
hypotheses.

- Example A primarily represents direction confirmation.
- Example B combines direction and strike positioning.
- Example C combines potential trend reversal and
  strike positioning.

However, the current scoring system treats them as
equivalent entry opportunities.

There is insufficient evidence that these combinations
have equivalent predictive value or risk characteristics.


### 4.2 Evidence from A004

The relationship between entry score and expectancy
is not stable across historical periods.

| Score | April-August | September-November |
|-------|--------------|--------------------|
| 5     | -$13.8       | +$28.0             |
| >= 6  | +$11.3       | +$3.6              |

Higher scores performed better in the first period
but worse in the second period.

Positive Gamma also demonstrates potentially problematic
conditional performance.

| Gamma Condition | April-August | September-November |
|-----------------|--------------|--------------------|
| TRUE            | -$10.6       | +$5.8              |
| Not TRUE        | +$9.1        | +$30.4             |

Positive Gamma currently increases both CALL and PUT
scores.

This allows a market-environment condition to compensate
for insufficient directional evidence.

For example:

    Direction and other conditions = 4
    Positive Gamma                 = 1

    Total Score                    = 5

The resulting trade becomes eligible even though its
directional conditions may be insufficient.

The observed Gamma results do not establish a negative
causal contribution.

Nevertheless, they illustrate a potential structural
limitation of the unified scoring system.


### 4.3 Proposed Decision Architecture

Separate the entry decision into four logical stages.

    Stage 1: Market Environment
                |
                v
    Stage 2: Direction Selection
                |
                v
    Stage 3: Entry Timing
                |
                v
    Stage 4: Risk and Strike Safety
                |
                v
    ENTER CALL / ENTER PUT / WAIT / NO TRADE

The objective is not necessarily to eliminate scoring.

The objective is to prevent unrelated types of evidence
from automatically compensating for one another.


### 4.4 Stage 1 — Market Environment

Purpose:

    Determine whether current market conditions are
    appropriate for the strategy.

Potential factors:

- Current VIX level.
- Realized volatility.
- Trend efficiency.
- Opening range relative to expected move.
- Gamma regime.
- Time segment.
- Recent volatility expansion.

Possible classifications:

    TRENDING
    RANGE_BOUND
    HIGH_VOLATILITY
    LOW_VOLATILITY
    UNCERTAIN

These classifications are conceptual research candidates.

Do not implement complex market-regime classification
until supporting evidence is available.

Potential outputs:

    MARKET_ELIGIBLE
    MARKET_INELIGIBLE
    MARKET_UNCERTAIN

Positive Gamma should be evaluated as market-environment
information rather than automatically being treated as
directional confirmation.

Whether it should become an independent condition
remains an empirical question.


### 4.5 Stage 2 — Direction Selection

Purpose:

    Determine whether CALL or PUT credit spread
    has more favorable directional conditions.

Potential factors:

- SPX recent trend.
- SPX relative to VWAP.
- VWAP slope.
- VIX dynamics.
- ADD dynamics.
- SPX/VIX/ADD confirmation.
- SPX/VIX/ADD divergence.

Possible outputs:

    CALL
    PUT
    NEUTRAL

A Direction Score may still be useful.

However, its responsibility should be limited to
evaluating directional evidence.

Market-environment conditions should not automatically
substitute for directional evidence.


### 4.6 Stage 3 — Entry Timing

Purpose:

    Determine whether the current evaluation time
    represents an appropriate entry opportunity.

Potential factors:

- Signal persistence.
- Pullback behavior.
- Trend exhaustion.
- Momentum changes.
- Recent volatility expansion.
- Indicator divergence.
- Distance from recent highs or lows.

Possible outputs:

    READY
    WAIT
    INVALIDATED

A valid directional signal does not necessarily mean
that the current moment is an appropriate entry time.

For example:

    Direction = PUT

    Market trend = Upward

    Recent VIX = Rapidly increasing

    Recent ADD = Deteriorating

The strategy may have valid overall directional
evidence but insufficient entry-timing confirmation.

Trend-following and reversal-based entry conditions
should also be distinguished where practical.


### 4.7 Stage 4 — Risk and Strike Safety

Purpose:

    Determine whether the proposed spread has
    acceptable risk characteristics.

Potential factors:

- Distance from SPX to short strike.
- Distance relative to remaining expected move.
- Gamma Wall position.
- Short-strike buffer beyond the wall.
- Remaining time to expiration.
- Recent realized volatility.
- Spread width.

Possible outputs:

    RISK_ACCEPTABLE
    RISK_UNACCEPTABLE

A favorable Direction Score should not automatically
compensate for unacceptable strike risk.

Similarly, a safe-looking strike should not automatically
compensate for insufficient directional or timing evidence.

Gamma Walls should be treated as potential market
structure information rather than guaranteed support
or resistance.


### 4.8 Conceptual Decision Logic

    if marketEnvironment == MARKET_INELIGIBLE:

        return NO_TRADE

    direction = evaluateDirection()

    if direction == NEUTRAL:

        return WAIT

    timing = evaluateEntryTiming(direction)

    if timing != READY:

        return WAIT

    candidate = selectStrikes(direction)

    risk = evaluateRisk(candidate)

    if risk != RISK_ACCEPTABLE:

        return WAIT

    return ENTER(direction, candidate)

This is a conceptual architecture, not a finalized
strategy specification.

The precise conditions for every stage must be supported
by research.

Do not immediately implement all four stages with
arbitrary thresholds.


### 4.9 Expected Benefit

The intended improvement is to separate four
fundamentally different questions:

1. Is the market environment appropriate?
2. Which direction is more favorable?
3. Is now an appropriate entry time?
4. Is the selected strike sufficiently safe?

The strategy should evolve from:

    Unified Additive Scoring

to:

    Structured Entry Decision Making

This may improve:

- Interpretability.
- Rule independence.
- Diagnostic capability.
- Entry consistency.
- Risk control.
- Future strategy evolution.


## 5. Recommended Implementation Sequence

The three priorities should not be implemented
simultaneously.

### Phase 1 — Dynamic VIX and ADD

Scope:

- Add short-term VIX changes.
- Add short-term ADD changes.
- Independently evaluate dynamic confirmation rules.
- Retain existing rule weights initially.
- Retain the existing decision architecture.

Purpose:

Determine whether market indicator dynamics provide
more useful information than static conditions.


### Phase 2 — SPX Market Behavior

Scope:

- Add normalized SPX movement.
- Add Trend Efficiency Ratio.
- Add realized volatility.
- Add normalized opening range.
- Record new facts in evaluation traces.
- Analyze their relationships with trade quality.

Initially avoid changing entry decisions.

Purpose:

Determine which market behavior factors have useful
and relatively stable predictive or explanatory value.


### Phase 3 — Decision Architecture

Scope:

- Review the evidence accumulated in Phases 1 and 2.
- Separate market environment from directional evidence.
- Separate directional evidence from entry timing.
- Separate strike safety from direction scoring.
- Introduce independent decision stages incrementally.

Purpose:

Prevent unrelated trading conditions from being treated
as interchangeable score contributions.

This phase should start only after the usefulness of
the underlying factors has been evaluated.


## 6. Parameters to Keep Unchanged

During the initial experiments, retain the following
V2 baseline parameters:

| Parameter          | Value     |
|--------------------|-----------|
| entryStart         | 10:00     |
| entryEnd           | 15:00     |
| exitBy             | 15:45     |
| stepMinutes        | 5         |
| maxEntriesPerDay   | 1         |
| scoreThreshold     | 5         |
| shortDelta         | 0.10      |
| width              | 10        |
| strikeStep         | 5         |
| takeProfitFraction | 0.25      |
| stopLossMultiple   | 2.0       |
| Pricing Model      | Unchanged |

Retain existing:

- Data validation.
- Slippage assumptions.
- Commission assumptions.
- Strike-selection logic.
- Exit logic.

The objective is to isolate the effect of entry
logic improvements.

Do not simultaneously optimize:

- Entry window.
- Stop-loss.
- Take-profit.
- Delta.
- Spread width.
- Rule weights.
- Score threshold.


## 7. Evaluation Criteria

Because live entries and exits are manually executed,
the primary research objective should be Entry Quality.

Evaluate each candidate using both pricing-independent
and pricing-dependent metrics.


### Primary Metrics

- Full-horizon underlying MAE.
- Full-horizon underlying MFE.
- Minimum short-strike distance.
- Full-horizon short-strike breach rate.
- Distance from short strike at exitBy.
- Time spent near the short strike.
- Trading frequency.
- Performance stability across historical periods.


### Secondary Metrics

- Expectancy.
- Profit factor.
- Maximum drawdown.
- Win rate.
- Stop-loss frequency.
- Net P&L.
- Average P&L per valid trading day.
- Pricing sensitivity.

Expected-move-normalized metrics remain dependent on
the VIX-based expected move estimate.

Retain absolute SPX-point measurements as well.

Continue observing underlying market behavior after
the simulated trade has exited.

Do not evaluate entry quality exclusively through
simulated option P&L.


## 8. Data and Implementation Requirements

All new facts must be calculated causally.

Requirements:

- Use only observations available at evaluation time.
- Use completed and available SPX candles.
- Use validated VIX observations.
- Respect observation timestamps.
- Respect existing maximum data-age settings.
- Do not use future observations.
- Do not silently substitute unavailable historical data.
- Report missing or insufficient lookback history.
- Define behavior when required facts are UNKNOWN.
- Preserve original raw data.
- Preserve historical strategy versions.
- Add unit and regression tests.
- Maintain deterministic backtesting.

The first implementation should remain simple.

Avoid adding excessive numbers of:

- Time windows.
- Thresholds.
- Rule weights.
- Market-regime classifications.
- Interacting parameters.

The current sample size does not support extensive
multi-parameter optimization.


## 9. Research and Validation Requirements

Each candidate must be evaluated against an unchanged
official baseline.

For each experiment, record:

- Experiment ID.
- Related diagnosis.
- Hypothesis.
- Baseline configuration.
- Candidate configuration.
- Changed facts.
- Changed rules.
- Dataset hash.
- Engine commit.
- Pricing-model configuration.
- Backtest run ID.
- Evaluation metrics.
- Analysis and diagnosis.
- Acceptance or rejection decision.
- Lessons learned.

Do not accept a modification solely because it produces
higher historical P&L.

Historical observations should be used for development
and hypothesis generation.

Use genuinely unseen data for subsequent validation.

The September-November period examined in A001-A004
cannot be treated as an untouched holdout.

If evidence is insufficient, classify the experiment as:

    INCONCLUSIVE

or:

    PENDING_VALIDATION

rather than forcing a strategy modification.


## 10. Outstanding Data Quality Issue

D008 remains unresolved at the data-source level.

The collector can write other index values into
the VIX field.

E001 rejects known implausible observations but cannot
guarantee detection of incorrect values that happen
to fall within a plausible VIX range.

This issue must remain tracked separately.

Dynamic VIX calculations may be particularly sensitive
to incorrect observations.

Do not interpret improved strategy performance as
evidence that the underlying collector issue has
been resolved.


## 11. Review Scope and Limitations

These recommendations are based on:

- A001 Baseline Analysis.
- A003 Clean Baseline.
- A004 V2 VIX Validation.
- Current V2 strategy configuration.
- Previous independent diagnostic reviews.

At the time of this review:

    Strategy Version = 2
    Total Trades = 111
    Win Rate = 69.4%
    Profit Factor = 1.10
    Expectancy = +$2.58
    Net P&L = +$286

Pricing reliability remains LOW.

The reported median model-to-real-fill ratio is 1.71
across 20 real trades.

The raw market data and complete evaluation traces
have not been independently analyzed in this review.

No new backtests have been executed.

The proposed factors, lookback windows and decision
architecture are research hypotheses.

Their usefulness has not yet been established.

The proposed priorities represent reviewer judgment,
not a statistically validated optimal research order.

These recommendations concern strategy research and
software development, not validated live-trading advice.
The reviewer is not a financial advisor.


## 12. Final Recommendation

Priority 1:

    VIX and ADD Dynamics

    Move from:
        Static Indicator Conditions

    To:
        Dynamic Market Confirmation


Priority 2:

    SPX Trend and Volatility Analysis

    Move from:
        Price Position

    To:
        Market Behavior Analysis


Priority 3:

    Layered Entry Decision System

    Move from:
        Unified Additive Scoring

    To:
        Structured Decision Making


The recommended strategy evolution is:

    Static Indicators
            |
            v
    Dynamic Indicators
            |
            v
    Market Behavior Analysis
            |
            v
    Layered Entry Decisions
            |
            v
    Improved Entry Quality


If only one modification can be implemented initially,
start with VIX and ADD dynamics.

This directly addresses the limited use of existing
market information without requiring a major redesign
of the strategy framework.

The long-term objective is to enable TradeEVO to
understand not only:

    What is the current market state?

But also:

    How is the market state changing?

    Are different indicators confirming each other?

    Is the current direction sufficiently supported?

    Is the current moment appropriate for entry?

    Is the proposed strike sufficiently safe?

The strategy should evolve from identifying market
conditions that match predefined rules toward identifying
trading opportunities with demonstrated predictive value
and acceptable risk.

Reliable evidence must precede strategy complexity.


---

## Response

The user chose option B from three ways to use this review: strategy version 3 adds diagnostic facts only, then
analysis A005 reads them, and only then are the P1 candidates designed. Option A (go straight to P1 candidates)
was not chosen. Details are in the v3 spec, sections 1 to 3 and 10.

| Reviewer's priority | Response |
|---|---|
| P1 Dynamic VIX and ADD conditions | **Accepted as the first improvement, but the rules wait for evidence.** Version 3 only computes the short-term changes: `vixChange15mPct`, `vixChange30mPct`, `addChange15m` and `addChange30mStrict` (a strict 30-minute definition under a new name, because the existing `addChange30m` keeps its meaning). The candidate rules are planned as E010 (VIX only), E011 (ADD only) and E012 (both), each branching from v3 and not started |
| P2 SPX behavior and regime analysis | **Accepted for facts, not for rules.** Version 3 adds the 30-minute SPX change (points and EM), trend efficiency, realized volatility and its ratio to VIX, and the opening range. No threshold is chosen and there is no regime classification |
| P3 Layered entry decision | **Deferred.** To be designed after the P1 and P2 evidence. It can be tried first with the existing `GATE` rule type in the JSON, without an architecture change |
| Principle: reliable evidence must precede strategy complexity | **Adopted.** Version 3 changes no entry or exit decision, and its regression check requires every trade and every original fact to match the official v2 run exactly |

What version 3 adds beyond the review: a full observation of each trade's underlying price path from entry to
`exitBy` regardless of when the trade exited (fields that do not depend on option prices), `entryFacts` on every
trade, fact coverage reporting, and a pricing configuration hash in the run manifest. The reason is that A005 has to
tell apart losses caused by entry quality, by the price path, by strikes too close, and by pricing or exit
assumptions.

Consequences for the plan: E007 and E008 (ablation of the VIX and ADD confirmation rules) are set to DEFERRED until
A005 (see R004-F16). Version 3 is not an improvement of results and claims none.
