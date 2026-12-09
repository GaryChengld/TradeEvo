# IR002 feature inventory

All 35 IR001 features. Facts about code are source facts; "canonical" and "reuse" are proposals.
Definitions are in [proposed-feature-dictionary.md](proposed-feature-dictionary.md).

## Source keys

Java, `main` `d5fd5f1`, under `tradeevo-app/src/main/java/com/tradeevo/strategies/odtespx/`:

| Key | File (last changing commit) | Main members |
|---|---|---|
| DD | `DayData.java` (`d9b78cf`) | `parse` 119 |
| MV | `MarketView.java` (`d472f18`) | `latestVix` 72, `computeFacts` 115 |
| DG | `DiagnosticFacts.java` (`f162822`) | `momentum` 82, `spxFacts` 133, `vixChange` 227, `addChange` 236, `reference` 255 |
| MF | `ModularFacts.java` (`f162822`) | `compute`, `range` |
| VV | `VixValidation.java` (`61354af`) | `apply` 52 |
| GR | `GammaRegime.java` (`e3d817e`) | `normalize` 19 |

Python, branch `track-b/initialize-market-research` `ce3e642`, under
`market-research/strategies/odte-spx-credit-spread/src/opportunities/`:

| Key | File | Main members |
|---|---|---|
| PD | `phase1/data.py` | `indexed` 43, `validate_vix` 62, `market_session` 120 |
| FA | `feature_analysis/features.py` | `completed` 145, `features_at` 152 |
| MC | `market_context/features.py` | `aligned_row` 33, `indicator_features` 42, `gamma_features` 74 |
| PM | `pattern_discovery/market.py` | `exact_candles` 18, `entry_features` 49 |
| DS | `daily_structure_features.py` | `price_metrics` 31, `indicator_path` 50 |
| DF | `displacement_features.py` (MR016) | `exact` 61, `rvol` 68, `extended` 217, `build_day` 244 |
| RD | `risk_discovery_market.py` (MR020) | `completed_range` 80, `feature` 88, `path` 108 |

Track A script, `main`: TA = `scripts/m002-feature-effectiveness.py` (`features` 130). It mostly re-reads Java facts.

MR028 reuses MR020's causal features (its specification, Stage A), so no separate MR028 definition exists.

## Notation

T decision time. A bar is named by its **completion** time: `C(T)` is the close of the bar labelled T−5.
`S = C(T)`. Earliest T is *complete / incomplete opening*.
Compatibility codes: **EM** exact match, **UC** equivalent with unit conversion, **DL** different lookback,
**DT** different timestamp convention, **DM** different missing-data behavior, **DD** different mathematical
definition, **ONE** implemented in one system only, **NONE** no existing implementation.
Test evidence names test files or cases found by name. Their assertions were not reviewed and no test was run.
Java / Python columns: a reference alone is an implementation; "variant:" marks a different window or definition.


## Group A: Basic market context

### Definitions

| ID | Feature | IR001 | Meaning | Units | Inputs | Minimum lookback | Earliest T | Proposed canonical |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F01 | TimeOfDay | READY | Decision clock | minutes after 09:30 | clock | none | 10:00 | T − 09:30 |
| F02 | VIXLevel | CONDITIONAL | Implied volatility level now | VIX points | `vix` | none | 10:00 if row T is accepted | accepted `vix` of the row labelled T |
| F03 | Range15m | READY | Price span of last 15 min | points | h, l | slots T−15..T | 09:50 / 09:55 | max H − min L over bars completing T−10..T |
| F04 | Range30m | CONDITIONAL | Price span of last 30 min | points | h, l | slots T−30..T | 10:05 / 10:10 | same, 30 min |
| F05 | Range60m | CONDITIONAL | Price span of last 60 min | points | h, l | slots T−60..T | 10:35 / 10:40 | same, 60 min |
| F06 | SessionLocation | CONDITIONAL | Position of price in the observed day range | fraction 0–1 | h, l, c | from first bar | 09:35 / 09:40 | (S − Lo) / (Hi − Lo), observed |
| F07 | VWAPDistance | CONDITIONAL | Price against the SPY-weighted VWAP proxy | points | c, vwap | 1 bar | 09:35 / 09:40 | S − vwap(T) |

### Comparison and reuse

| ID | Java | Python | Definition | Timestamp | Missing data | Test evidence | Reuse | Open questions |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F01 | MV:116 `time` | PD:175-196 `nominal` | UC | Track B decides at T+10 s | No missing case | J: none specific; P: T-features | REUSE WITH ADAPTER | None |
| F02 | MV:72-82 `latestVix`; VV:52 | MC:42-71 `level`; PD:62-81 | DM | Both usable at label = T (D1); Track B stamps the decision T+10 s | Java carries the last accepted value up to 10 min; Track B needs the exact label | J: VixValidationTest, DiagnosticFactsTest; P: test_mr015_features | REUSE WITH ADAPTER | D4; O5 |
| F03 | none | RD:80-85; FA:169 (bp); PM:67 | ONE | Same clock: label t = completion t+5 | Track B: UNKNOWN unless every slot is present | P: test_mr020 contiguous | REUSE WITH ADAPTER | O1 |
| F04 | none | RD:80-85; FA:169 (bp) | ONE | Same clock: label t = completion t+5 | Track B: UNKNOWN unless every slot is present | P: test_mr020 contiguous | REUSE WITH ADAPTER | O1, O2 |
| F05 | none | RD:97 (h=60) | ONE | Same clock: label t = completion t+5 | Track B: UNKNOWN unless every slot is present | P: test_mr020 | DEFER | Not in R0–R2 candidates |
| F06 | none (components only: MV:149-162) | RD:91-94; variant in TA:162 (different) | ONE | Same clock: label t = completion t+5 | Java uses every parsed bar; drops a bar without vwap; duplicate fails the day. Track B drops only the duplicated slot | P: test_call_location_confirmation (boundaries, zero range, incomplete opening); test_mr020 | REUSE WITH ADAPTER | Gaps inside the day (O6) |
| F07 | MV:135 (percent of vwap) | FA:157 (bp of vwap) | UC, DM | Same clock: label t = completion t+5 | Java: last bar up to 10 min old; Track B: bar T only | J: MarketViewTest vwap | DEFER | Tier 4 |

## Group B: Directional movement

### Definitions

| ID | Feature | IR001 | Meaning | Units | Inputs | Minimum lookback | Earliest T | Proposed canonical |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F08 | Displacement5m | READY | Net move, 5 min | points | c | slots T−5..T | 09:40 / 09:45 | C(T) − C(T−5) |
| F09 | Displacement15m | READY | Net move, 15 min | points | c | slots T−15..T | 09:50 / 09:55 | C(T) − C(T−15) |
| F10 | Displacement30m | CONDITIONAL | Net move, 30 min | points | c | slots T−30..T | 10:05 / 10:10 | C(T) − C(T−30) |
| F11 | Displacement60m | CONDITIONAL | Net move, 60 min | points | c | slots T−60..T | 10:35 / 10:40 | C(T) − C(T−60) |
| F12 | Sequential10MinuteMovements | CONDITIONAL | Path of the last 30 min in three steps | 3 values, points | c | slots T−30..T | 10:05 / 10:10 | three successive 10-minute differences |
| F13 | DirectionalAcceleration | CONDITIONAL | Change in the rate of movement | points | c | slots T−30..T | 10:05 / 10:10 | [C(T) − C(T−15)] − [C(T−15) − C(T−30)] |
| F14 | MovementEfficiency | CONDITIONAL | Net move over total movement | ratio | c | slots T−30..T | 10:05 / 10:10 | signed net / sum of absolute bar changes |
| F15 | DirectionalPersistence | CONDITIONAL | How one-sided the closes are | fraction | c | undefined | undefined | (up closes − down closes) / bars (proposal only) |

### Comparison and reuse

| ID | Java | Python | Definition | Timestamp | Missing data | Test evidence | Reuse | Open questions |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F08 | none | FA:166; DF:258-275 | ONE | Same clock: label t = completion t+5 | Track B: UNKNOWN unless every slot is present | P: test_mr016 exact | DEFER | Not a candidate |
| F09 | none (MF:68-75 is a 10-minute move) | DF:258-275 (bp of S); FA:166 (bp of anchor) | ONE | Same clock: label t = completion t+5 | Track B: UNKNOWN unless every slot is present | P: test_mr016 exact | REUSE WITH ADAPTER | O8 |
| F10 | DG:133-157; MV:141-148; MF:58-67 | DF:258-289; FA:166 | UC, DL, DM | Same clock: label t = completion t+5 | DG accepts a 35-min anchor; MV:141 any older bar; MF falls back to the first open; Track B exact | J: DiagnosticFactsTest, ModularFactsTest; P: test_mr016 | REUSE WITH ADAPTER | O2, O8 |
| F11 | none | none | NONE | — | — | — | DEFER | Not a candidate |
| F12 | variant: DG:82-103 (two steps, ÷ emDay) | none | ONE, DL | Same clock: label t = completion t+5 | Java: needs only its three endpoint bars | J: MomentumFactsTest | REIMPLEMENT INDEPENDENTLY | Drop emDay scaling |
| F13 | variant: DG:82-103 (10 vs 10, ÷ emDay) | variant: DF:284-293 (15 vs 15, bp/min, side-signed) | DD, DL | Same clock: label t = completion t+5 | Java exact endpoints; Track B whole path | J: MomentumFactsTest; P: test_mr016 states | REIMPLEMENT INDEPENDENTLY | O3 |
| F14 | DG:159-184 (unsigned; 0 if flat) | DF:291; FA:177 (15 min); signed, UNKNOWN if flat | DD, DM | Same clock: label t = completion t+5 | Flat path: 0 against UNKNOWN | J: DiagnosticFactsTest | DEFER | Not a candidate |
| F15 | none | none (related only: DS:47 flip count) | NONE | — | — | — | DEFER | No definition |

## Group C: Behaviour development

### Definitions

| ID | Feature | IR001 | Meaning | Units | Inputs | Minimum lookback | Earliest T | Proposed canonical |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F16 | RangeEvolution | CONDITIONAL | Recent range against the range before it | ratio | h, l | slots T−30..T | 10:05 / 10:10 | Range15m(T) / Range15m(T−15) |
| F17 | VolatilityExpansion | CONDITIONAL | Recent range larger than before | boolean | h, l | slots T−30..T | 10:05 / 10:10 | RangeEvolution > 1 |
| F18 | VolatilityCompression | CONDITIONAL | Recent range smaller than before | boolean | h, l | slots T−30..T | 10:05 / 10:10 | RangeEvolution < 1 |
| F19 | HighDevelopment | CONDITIONAL | Whether and when the observed high advanced | minutes; points | h | slots T−15..T plus earlier bars | 09:50 / 09:55 | minutes since high; 15-minute high extension |
| F20 | LowDevelopment | CONDITIONAL | Same for the low | minutes; points | l | slots T−15..T plus earlier bars | 09:50 / 09:55 | mirror of F19 |
| F21 | RetracementMagnitude | CONDITIONAL | Distance given back from the observed extreme | points | h, l, c | from first bar | 09:35 / 09:40 | Hi − S and S − Lo |
| F22 | PriceMovementReversal | CONDITIONAL | Latest step opposes the step before | boolean | c | slots T−30..T | 10:05 / 10:10 | sign(Seg3) × sign(Seg2) < 0 |
| F23 | DistanceFromRecentHigh | CONDITIONAL | Distance below a recent high | points | h, c | window open | window dependent | max H over window − S (window not set) |
| F24 | DistanceFromRecentLow | CONDITIONAL | Distance above a recent low | points | l, c | window open | window dependent | S − min L over window |

### Comparison and reuse

| ID | Java | Python | Definition | Timestamp | Missing data | Test evidence | Reuse | Open questions |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F16 | none | RD:97-98 (anchored); PM:73-77 (bars only) | ONE | Same clock: label t = completion t+5 | Zero denominator: UNKNOWN in both Python forms | P: test_mr020, test_mr004 | REUSE WITH ADAPTER | O1: the two Python forms differ at 10:00 |
| F17 | none (level only: DG:186 realizedVol30m) | RD:162 (C04); DS:117 | ONE | Same clock: label t = completion t+5 | Track B: UNKNOWN unless every slot is present | P: test_mr020 | DEFER | Function of F16 |
| F18 | none | variant: PM:77 ratio below 1 | ONE | Same clock: label t = completion t+5 | Track B: UNKNOWN unless every slot is present | P: test_mr004 | DEFER | Function of F16 |
| F19 | MV:149-162 `minutesSinceHigh` | DF:217-241 `extended` | DT, DM | Python counts from completion time (+10 s); Java from labels | Java uses every parsed bar; drops a bar without vwap; duplicate fails the day. Track B drops only the duplicated slot | P: test_mr016 prefix; J: none found | REUSE WITH ADAPTER | O4 |
| F20 | MV:149-162 | DF:217-241 | DT, DM | As F19 | Java uses every parsed bar; drops a bar without vwap; duplicate fails the day. Track B drops only the duplicated slot | As F19 | REUSE WITH ADAPTER | O4 |
| F21 | MV:166-167 (÷ emDay) | DF:235; RD:96 | UC, DM | Same clock: label t = completion t+5 | Java needs a valid VIX for emDay | P: test_call_location_confirmation extrema | DEFER | Not a candidate |
| F22 | none | variant: DF:102-114 `opposite`; PM:35-46 `reversal` (thresholds) | ONE | Same clock: label t = completion t+5 | Track B: UNKNOWN unless every slot is present | P: test_mr016 states, test_mr004 | DEFER | Existing forms carry study thresholds |
| F23 | variant: MV:166-167 (session, ÷ emDay) | variant: RD:96 (session) | UC | Same clock: label t = completion t+5 | Java uses every parsed bar; drops a bar without vwap; duplicate fails the day. Track B drops only the duplicated slot | None for a rolling window | DEFER | "Recent" undefined (O4) |
| F24 | variant: MV:166-167 | variant: RD:96 | UC | Same clock: label t = completion t+5 | Java uses every parsed bar; drops a bar without vwap; duplicate fails the day. Track B drops only the duplicated slot | As F23 | DEFER | As F23 |

## Group D: Participation development

### Definitions

| ID | Feature | IR001 | Meaning | Units | Inputs | Minimum lookback | Earliest T | Proposed canonical |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F25 | ADDChange15m | CONDITIONAL | Breadth change, 15 min | issues | `add` | rows T−15..T | 09:50 (09:55 if 09:35 missing) | ADD(T) − ADD(T−15) |
| F26 | ADDChange30m | CONDITIONAL | Breadth change, 30 min | issues | `add` | rows T−30..T | 10:05 | ADD(T) − ADD(T−30) |
| F27 | TICKChanges | CONDITIONAL | Change between TICK snapshots | issues | `tick` | rows T−15..T | 09:50 | TICK(T) − TICK(T−15) |
| F28 | RelativeVolume | CONDITIONAL | SPY volume against the same slot earlier | ratio | `v` | 20 earlier sessions | after warm-up | not defined under D7 |
| F29 | VIXChange15m | CONDITIONAL | VIX change, 15 min | VIX points | `vix` | rows T−15..T | 09:50 | VIX(T) − VIX(T−15) |
| F30 | VIXChange30m | CONDITIONAL | VIX change, 30 min | VIX points | `vix` | rows T−30..T | 10:05 | VIX(T) − VIX(T−30) |
| F31 | RelationshipBetweenPriceAndParticipation | CONDITIONAL | Agreement of price and breadth changes | sign −1, 0, 1 | c, `add` | slots T−15..T | 09:50 / 09:55 | sign(Disp15) × sign(ADDChange15) |

### Comparison and reuse

| ID | Java | Python | Definition | Timestamp | Missing data | Test evidence | Reuse | Open questions |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F25 | DG:236-247, 255 | MC:43-54; DS:50-61 | DL, DM | Both usable at label = T (D1); Track B stamps the decision T+10 s | Java: current up to 10 min old, reference up to 5 min older; Track B: all rows | J: DiagnosticFactsTest; P: test_mr015_features | DEFER | Tier 4 |
| F26 | DG `addChange30mStrict`; MV:176-186 (unbounded) | DS:55-61 | DL, DM | Both usable at label = T (D1); Track B stamps the decision T+10 s | Research grid starts at 09:35, so no 09:30 row | J: DiagnosticFactsTest | DEFER | Tier 4 |
| F27 | none (tick not parsed) | MC:42-63; DS:50-61; TA:147-154 (level, mean) | ONE | Both usable at label = T (D1); Track B stamps the decision T+10 s | Track B: UNKNOWN unless every slot is present | P: test_mr015_features | DEFER | Tier 4 |
| F28 | none | DF:68-75, 81-99 | ONE | Same clock: label t = completion t+5 | Warm-up and zero volume give none | P: test_mr016 volume | DEFER | D7 excludes the previous-session baseline |
| F29 | DG:227-234 (percent) | MC:50 (points) | DD, DL, DM | Both usable at label = T (D1); Track B stamps the decision T+10 s | As F02 and F25 | J: DiagnosticFactsTest | DEFER | Tier 4 |
| F30 | DG:227-234 (percent); MV:171-173 (from open) | DS:55-61 (points) | DD, DL, DM | Both usable at label = T (D1); Track B stamps the decision T+10 s | As F26 | J: DiagnosticFactsTest | DEFER | Tier 4 |
| F31 | none (only inside strategy rules) | MC:96-102, 158-161; DS:63-66 | ONE | Both usable at label = T (D1); Track B stamps the decision T+10 s | Track B: UNKNOWN unless every slot is present | P: test_mr009, test_mr010 | DEFER | Tier 4 |

## Group E: Gamma context

### Definitions

| ID | Feature | IR001 | Meaning | Units | Inputs | Minimum lookback | Earliest T | Proposed canonical |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F32 | DistanceToCallWall | CONDITIONAL | Call wall relative to price | points | GEX, c | snapshot | 10:00 | wall − S |
| F33 | DistanceToPutWall | CONDITIONAL | Price relative to put wall | points | GEX, c | snapshot | 10:00 | S − wall |
| F34 | GammaRegime | CONDITIONAL | Sign of reported dealer gamma | category | GEX | snapshot | 10:00 | none proposed |
| F35 | GammaSnapshotAge | UNKNOWN | Age of the snapshot observation | minutes | marker | — | — | none |

### Comparison and reuse

| ID | Java | Python | Definition | Timestamp | Missing data | Test evidence | Reuse | Open questions |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F32 | MV:193 | MC:85 (S − wall, bp); DS:151 | UC, DM | Java stamp <= T; Track B stamp <= T+10 s | Java needs both walls; Track B each level separately | J: EvaluatorEntryTest wall comparison; P: test_mr009 gamma | DEFER | D8 |
| F33 | MV:194 | MC:85; DS:151 | UC, DM | Java stamp <= T; Track B stamp <= T+10 s | As F32 | As F32 | DEFER | D8 |
| F34 | GR:19 (keywords in text) | MC:81-82 (sign of net_gex min and max) | DD | Java stamp <= T; Track B stamp <= T+10 s | Different source fields | J: GammaRegimeTest; P: test_mr009 | DEFER | D8; which source |
| F35 | none | none (marker second kept: MC:83) | NONE | — | — | — | UNKNOWN | Observation time is not recorded |

## Counts

| Measure | Count |
| --- | --- |
| Features assessed | 35 |
| With a Java implementation (incl. variants) | 19 |
| of which variant only | 4 |
| With a Python implementation (incl. variants) | 31 |
| of which variant only | 5 |
| In both | 18 |
| Java only | 1 |
| Python only | 13 |
| Neither | 3 |
| Exact definition matches | 0 |
| In both and differing in some way | 18 |
| REUSE AS-IS | 0 |
| REUSE WITH ADAPTER | 10 |
| REIMPLEMENT INDEPENDENTLY | 2 |
| DEFER | 22 |
| UNKNOWN | 1 |
