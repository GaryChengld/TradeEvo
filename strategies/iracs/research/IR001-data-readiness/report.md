# IR001 report: Existing Data Readiness Audit

Date 2026-12-08. Base `main` `d5fd5f1`. Findings cite the [evidence register](evidence-register.md) as `[Enn]`.
Specification: [specification.md](specification.md).

## A. Executive summary

**Overall data readiness: CONDITIONAL.** SPX 5-minute prices support the proposed price features and the
directional adverse excursion labels. VIX, ADD, TICK and gamma are usable only under stated assumptions.

- 35 features assessed: **4 READY, 30 CONDITIONAL, 0 UNSUPPORTED, 1 UNKNOWN.**
- No value in the archive has verified live-time availability. Every status below rests on the historical replay
  convention [E35], which the owner has not yet accepted for IRACS.
- At 10:00, 30-minute features exist only on some days, or not at all, depending on how the lookback is anchored.
  60-minute features do not exist before 10:30.
- 77 of 148 exposed sessions have no 09:30 candle [E14].
- MR028 labels use the same excursion definition as IRACS for 15, 30, 60 and 120 minutes. They stop at 15:00 and do
  not include a 12:00 decision [E24, E25, E26].
- There is no untouched data for independent validation [E23].
- No issue blocks IR002.

## B. Source inventory

| Area | Source |
|---|---|
| Reader and causal cut | `tradeevo-app/.../strategies/odtespx/DayData.java`, `MarketView.java`, `DiagnosticFacts.java`, `VixValidation.java`, `GammaRegime.java`; skimmed `ModularFacts.java`, `Horizon.java` |
| Data model | `docs/tradeevo-design-architecture.md` (one file per day, closed marker, missing dates recorded) |
| Track A | strategy README, `lessons-learned.md`, `diagnostics/D013-data-quality.md`, data exposure registry, E023 closing report |
| Track B committed | timing methodology, MR008, MR016, MR020, MR025–MR039 records, MR028 code and manifests |
| Track B uncommitted | MR040–MR043 closures, decision log to D126, research handoff |
| Raw schema | one file, 2026-11-02 |
| Not accessed | files after 2026-11-24, outcome tapes, MR039 protected data, the external collector repository |

Identities: see the evidence register. Data schema versions: none recorded in the files [E01]. The registry reports
an overall hash `90076494…efdbb2` for the 148 files (not recomputed).

**Historical calendar.** 148 files from 2026-04-01 to 2026-11-24 are exploratory; the Java engine treats 146 as
valid [E18]. Eight later files are sealed [E22].

## C. Raw data dictionary

| Field | Meaning | Instrument | Time convention | Missing / invalid |
|---|---|---|---|---|
| `candles_5m[].t` | Bar **start**, ET `HH:mm` | — | Complete at `t+5` [E03] | Bar absent |
| `candles_5m[].o,h,l,c` | 5-minute OHLC, index points | SPX (`^GSPC`, Yahoo) | as `t` | Engine drops the bar if any of o,h,l,c,vwap is not finite [E08] |
| `candles_5m[].v` | Share volume | **SPY**, not SPX [E04] | as `t` | Zero possible; not parsed by the engine |
| `candles_5m[].vwap` | Cumulative typical price weighted by SPY volume; a proxy | SPX price, SPY weight | from first kept bar | Starts 09:35 on 77 days |
| `16:00` candle | Closing print, not a bar [E03] | SPX | — | Present on 129 of 148 days; mostly volume 0 |
| `other_indexes_history[].time` | Label of a 1-minute bar, one label for all symbols in the row [E05] | — | Polled about :x0:10 and :x5:10 | Row or key absent |
| `….vix` | Index level, volatility points | CBOE VIX | as `time`; premarket rows exist | Absent, out of range, or another symbol's value [E20] |
| `….add` | Advancers minus decliners | NYSE | as `time` | Absent key; no validation [E10] |
| `….tick` | Upticks minus downticks, a snapshot, not an average | NYSE | as `time` | Absent key; not parsed by the engine |
| `market_summary.timestamp` | Marker of the summary, ISO with offset | — | Not a verified publication time [E17] | Wrong date, late, or absent |
| `market_summary.gex_data.call_wall`, `put_wall` | SPX strike levels | SPX options, method unidentified | one snapshot per day | Absent on 7 of 148 days |
| `….gamma_regime` | One word or free text | — | same snapshot | Engine maps text to positive/negative/mixed by keyword |
| `….gamma_flip`, `net_gex_*`, `largest_*_strike` | Present; units not comparable | — | same snapshot | Not parsed by the engine |
| `market_summary.previous_day`, `premarket`, `dealer_positioning`, `options_flow`, `volatility_surface` | Context and text | mixed | premarket snapshot | Out of IRACS scope without authorization |

**Excluded from intraday decisions:** `daily_stats` (written after the close), the `16:00` print, history rows at or
after 16:00, `positions` and any recorded trade or result, later gamma snapshots, any future observation and any
retrospective label.

Sampling: candles 5 minutes; history about 5 minutes in regular hours; gamma once per day. Historical changes can be
derived for VIX, ADD and TICK from earlier rows of the same day; gamma has no intraday history [E34].

## D. Feature readiness matrix

**Definitions used below.** T is the decision time. `C(t)`, `H(t)`, `L(t)`, `O(t)` are values of the bar labelled
`t`. `Cur = C(T−5)`. "A-form" is the existing Track B lookback (all slots from T−h to T including the anchor slot
[E13]); "B-form" uses only the h/5 bars inside the window and the open of the first of them as the start price.
**Earliest T** is given as *A-form complete / incomplete opening*; B-form is 5 minutes earlier.
Missing input always means *feature absent*, never zero and never a shorter window. All candle features use label
`t`; all point features use the row label `time`.

### Group A: basic market context

| Feature | Definition | Inputs; min lookback | Earliest T | Missing behaviour | Existing implementation; evidence | Status | Limitations |
|---|---|---|---|---|---|---|---|
| TimeOfDay | T in ET | clock; none | 10:00 | — | engine `time`, `minutesToClose`; E09 | **READY** | No early-close marks |
| VIXLevel | latest accepted VIX at or before T | `vix`; none | 10:00 | absent when no accepted value under the chosen policy | `VixValidation`, `MarketView`; E10, E16 | CONDITIONAL | 7.66% of slots missing exactly; fill policy undecided; latency unverified |
| Range15m | max H − min L, last 3 bars | h,l; 15 min | 09:50 / 09:55 | absent on any gap | `completed_range`; E13, E16 | **READY** | — |
| Range30m | same, 6 bars | h,l; 30 min | 10:05 / 10:10 | absent | `completed_range`; E13 | CONDITIONAL | At 10:00 only B-form on complete days |
| Range60m | same, 12 bars | h,l; 60 min | 10:35 / 10:40 | absent | `completed_range`; E13 | CONDITIONAL | Never at 10:00 or 10:15 |
| SessionLocation | (Cur − low) / (high − low) over completed bars of the day | h,l,c; first bar | 09:40 | absent if high = low | `risk_discovery_market.feature`; E14 | CONDITIONAL | Observed range, not the session range, on 77 days |
| VWAPDistance | Cur − vwap(T−5) | c, vwap | 09:40 | absent | engine `spxVsVwapPct`; E04 | CONDITIONAL | SPY-weighted proxy; starts 09:35 on 77 days |

### Group B: directional movement

| Feature | Definition | Inputs; min lookback | Earliest T | Missing behaviour | Existing implementation; evidence | Status | Limitations |
|---|---|---|---|---|---|---|---|
| Displacement5m | Cur − price 5 min earlier | c; 5 min | 09:40 / 09:45 | absent | Track B `returns`; E13 | **READY** | Sign and unit (points or bp) to be fixed |
| Displacement15m | same, 15 min | c; 15 min | 09:50 / 09:55 | absent | Track B `returns`; E13 | **READY** | as above |
| Displacement30m | same, 30 min | c (or o); 30 min | 10:05 / 10:10 | absent | `displacement_30`, `spxChange30mPts`; E12, E13 | CONDITIONAL | Engine version tolerates 35 min |
| Displacement60m | same, 60 min | c (or o); 60 min | 10:35 / 10:40 | absent | none found for 60 min | CONDITIONAL | Never at 10:00 or 10:15 |
| Sequential10MinuteMovements | three successive 10-minute changes ending at T | c; 30 min | 10:05 / 10:10 | absent if any endpoint missing | `momentum` covers two windows (20 min); E12 | CONDITIONAL | Third segment unavailable at 10:00 in A-form |
| DirectionalAcceleration | recent segment change − earlier segment change | c; 20 or 30 min | 09:55 / 10:00 (20 min); 10:05 / 10:10 (30 min) | absent | `spxMomChange10mEm` (20 min), Track B `velocity_delta` (30 min) | CONDITIONAL | Two definitions; the engine one also needs VIX at the open |
| MovementEfficiency | \|net change\| / sum of \|bar changes\| | c; 30 min | 10:05 / 10:10 | absent | `trendEfficiency30m`, Track B `efficiency` | CONDITIONAL | Window to be fixed |
| DirectionalPersistence | not defined (for example, share of closes in one direction) | c; undefined | depends on window | absent | no causal definition found | CONDITIONAL | Definition required |

### Group C: market behaviour development

| Feature | Definition | Inputs; min lookback | Earliest T | Missing behaviour | Existing implementation; evidence | Status | Limitations |
|---|---|---|---|---|---|---|---|
| RangeEvolution | Range15m(T) / Range15m(T−15) | h,l; 30 min | 10:05 / 10:10 | absent; absent if prior range 0 | `prior15`, MR020 C04 | CONDITIONAL | At 10:00 only B-form on complete days |
| VolatilityExpansion | recent volatility above earlier (range ratio > 1 or realized volatility) | h,l,c; 30 min | 10:05 / 10:10 | absent | `realizedVol30m`, MR020 C04 | CONDITIONAL | Definition and threshold open |
| VolatilityCompression | the opposite | same | same | absent | same | CONDITIONAL | same |
| HighDevelopment | new observed highs; time since high | h; first bar | 09:40 | absent | `minutesSinceHigh`, MR016 extensions | CONDITIONAL | Misses 09:30–09:35 on 77 days |
| LowDevelopment | same for lows | l; first bar | 09:40 | absent | `minutesSinceLow`, MR016 | CONDITIONAL | same |
| RetracementMagnitude | distance given back from the observed extreme | h,l,c; first bar | 09:40 | absent | MR016 pullback, `rallyFromLowEm`, `dropFromHighEm` | CONDITIONAL | Reference extreme and unit open |
| PriceMovementReversal | sign change between successive segments | c; 20–30 min | 09:55 / 10:00 or later | absent | MR016 `opposite` state | CONDITIONAL | No frozen definition |
| DistanceFromRecentHigh | highest H in a window − Cur | h,c; window | window dependent | absent | `since_high` (session) | CONDITIONAL | "Recent" window undefined |
| DistanceFromRecentLow | Cur − lowest L in a window | l,c; window | window dependent | absent | `since_low` (session) | CONDITIONAL | same |

### Group D: market participation development

| Feature | Definition | Inputs; min lookback | Earliest T | Missing behaviour | Existing implementation; evidence | Status | Limitations |
|---|---|---|---|---|---|---|---|
| ADDChange15m | ADD(now) − ADD(15 min earlier) | `add`; 15 min | 10:00 | absent | `addChange15m`; E12, E16 | CONDITIONAL | Slot gaps; latency; engine tolerates 20 min |
| ADDChange30m | same, 30 min | `add`; 30 min | 10:00 if a 09:30 row has ADD | absent | `addChange30mStrict` | CONDITIONAL | Availability of an ADD value at 09:30 not measured |
| TICKChanges | change between TICK snapshots | `tick`; undefined | window dependent | absent | Track B only | CONDITIONAL | Sparse noisy snapshot; engine does not read it |
| RelativeVolume | SPY bar volume / same-slot median of earlier sessions | `v`; 20 earlier sessions | after warm-up | absent in warm-up or zero volume | `rvol` (MR016) | CONDITIONAL | Needs previous-session data, which is not authorized; SPY proxy |
| VIXChange15m | VIX(now) − VIX(15 min earlier), accepted values | `vix`; 15 min | 10:00 | absent | `vixChange15mPct` | CONDITIONAL | As VIXLevel |
| VIXChange30m | same, 30 min | `vix`; 30 min | 10:00 | absent | `vixChange30mPct` | CONDITIONAL | As VIXLevel |
| RelationshipBetweenPriceAndParticipation | agreement or divergence of price and ADD/TICK/volume changes | c plus above; as above | as above | absent | MR004 ADD divergence pattern | CONDITIONAL | No frozen general definition; inherits all input limits |

### Group E: gamma context

| Feature | Definition | Inputs; min lookback | Earliest T | Missing behaviour | Existing implementation; evidence | Status | Limitations |
|---|---|---|---|---|---|---|---|
| DistanceToCallWall | call wall − Cur | GEX, c | 10:00 | absent without same-day stamp ≤ T | `distCallWallPts`; E17 | CONDITIONAL | 136/148 days usable; snapshot likely built from the prior close |
| DistanceToPutWall | Cur − put wall | GEX, c | 10:00 | same | `distPutWallPts` | CONDITIONAL | same |
| GammaRegime | normalized regime word | GEX text | 10:00 | same | `GammaRegime.normalize` | CONDITIONAL | Keyword mapping of free text; method unknown |
| GammaSnapshotAge | T − time the snapshot was observed | marker timestamp | — | — | none | **UNKNOWN** | The marker is not a verified observation or publication time |

## E. Causality and timestamp assessment

| Time | Convention |
|---|---|
| Candle start | label `t` |
| Candle completion | `t+5` |
| Observation (VIX/ADD/TICK) | label `time`; captured about 10 s later, possibly delayed more [E05] |
| Decision | T on the 5-minute grid |
| Feature availability | candles with `t ≤ T−5`; points with `time ≤ T`; GEX stamped the same day at or before T [E09] |

At 10:00 the last usable candle is 09:55. The candle labelled 10:00 is not complete and must not be used.

| Requirement | Assessment |
|---|---|
| 1 No incomplete candle | Met by the `t ≤ T−5` cut |
| 2 No future session high/low | Met when extremes are taken over the cut candles only |
| 3 No future VWAP | Met: use `vwap` of the candle labelled T−5 |
| 4 No future VIX/ADD/TICK | Met by label; **not proven by receipt time** [E06, E33] |
| 5 No later gamma backfill | Met by the engine's stamp check; the stamp itself is unverified |
| 6 Missing is not zero | Met in reader and Track B; IRACS must keep it |
| 7 Gaps | Exact-slot lookbacks should return absent. Engine tolerances differ [E12] |
| 8 Stale values | Engine: STALE beyond 10 minutes. Track B: no fill. Undecided for IRACS |
| 9 Duplicates / disorder | Engine fails the whole day (04-01, 04-02). Source revisions can vanish before export |

**Inconsistencies found (not modified):**

1. VIX/ADD fill: engine carries a value up to 10 minutes; Track B requires the exact label [E11].
2. Lookback matching: engine tolerance of 5 minutes for VIX/ADD/30-minute SPX facts; `change30mPct` has no lower
   bound; `momentum` and Track B are exact [E12, E13].
3. Opening: the engine's opening range accepts a 09:35 start; Track B marks those days incomplete.
4. The engine drops a whole price bar when only `vwap` is unusable.
5. Calendar: 146 (engine) against 148 (Track B) [E18].
6. The engine reads neither TICK nor volume [E08].

## F. Entry window and lookback readiness

`All` = all 148 exposed dates; `C` = the 71 complete-opening dates only; `—` = none. SPX only, A-form then B-form.

| Window | 10:00 | 10:15 | 10:30 | 11:00 | 11:30 | 12:00 |
|---|---|---|---|---|---|---|
| 5 and 15 min | All / All | All / All | All / All | All / All | All / All | All / All |
| 20 min (two 10-minute segments) | All / All | All / All | All / All | All / All | All / All | All / All |
| 30 min | — / C | All / All | All / All | All / All | All / All | All / All |
| 60 min | — / — | — / — | — / C | All / All | All / All | All / All |
| Observed session range | All | All | All | All | All | All |
| Complete session range | C | C | C | C | C | C |

The A-form row for 20 minutes at 10:00 relies on the 09:40 completion slot (bar labelled 09:35), which every file has.

VIX, ADD and TICK changes can be formed at every listed clock only where both rows exist (about 7% of slots are
missing [E16]). Gamma is usable on 136 of 148 dates at 10:00 [E17].

- **Session open as anchor.** The 09:30 open is valid only on the 71 complete days. On the other 77 the 09:35 open
  is not the session open, and `daily_stats.o` is end-of-day data [E15].
- **Consecutive bars.** A rolling calculation requires every slot in its window. A gap gives an absent feature.
- No lookback is shortened and no premarket or previous-session data is substituted.
- The 10:00, 10:15 … results rest on documented coverage [E13, E14, E16]; IR001 ran no new count.

## G. Historical data limitations

| Limitation | Evidence | Implication for directional risk estimation |
|---|---|---|
| 77 of 148 sessions miss the opening bar | E14 | Location, extremes, VWAP and early lookbacks differ between two day types; restricting to 71 halves the sample |
| 148 sessions (about 7.8 months), one market period | E21 | Few independent days; tail quantiles and joint multi-horizon probabilities are weakly supported. Marks within a day overlap, so dates, not marks, are the unit |
| All dates already used, some for pricer calibration | E21 | Every IRACS result on them is exploratory |
| No untouched data | E22, E23 | No independent validation is possible now |
| VIX/ADD/TICK slots about 7% missing | E16 | Models using them have a smaller or filled calendar |
| Invalid VIX values and cross-symbol writes | E10, E20 | A plausible wrong value can pass; ADD/TICK are unchecked |
| No receipt times; rows can be revised before export | E05, E06 | Backtest may use values that were not visible live |
| 04-01 and 04-02 disordered | E18 | Calendar must be stated |
| No holiday or early-close marks | E19 | Horizons near an early close would be mislabelled unless the calendar is checked |
| 5-minute bars | E25 | Excursion size is known, intrabar order is not |
| Incomplete option valuation paths (MR034, MR037: 1,588 of 5,195 positions complete) | E29 | Matters for IR003 onward, not for SPX labels |
| Data and archives only on drive C, no backup | REG | Loss would end reproducibility |

The 148 / 71 / 77 figures are earlier research figures, not a new census.

## H. R0 / R1 / R2 readiness

| | R0 basic | R1 context | R2 behaviour |
|---|---|---|---|
| Raw inputs | clock, `vix`, SPX h,l | R0 + SPX c (and o for B-form) | R1 inputs |
| Minimum lookback | the chosen range window | max of range and displacement windows | at least 30 min for three segments and range evolution |
| Earliest T on all dates | 10:00 with a 15-minute window; 10:10 with 30 | same | 10:10 (30 min); 10:40 if 60 min is used |
| Missing-data exposure | VIX about 7.7% of slots | VIX | VIX, plus any SPX gap in a longer window |
| Opening-history dependency | none for 15 min | location depends on it | location, high/low development |
| Status | CONDITIONAL | CONDITIONAL | CONDITIONAL |
| Existing implementation | engine VIX, Track B range | Track B location and displacement | partial; several definitions missing |
| Known blockers | VIX policy; range window | opening policy; displacement anchor | definitions of acceleration, evolution, development |

**Common comparison calendar.** Feasible. For a fair comparison all three models need the same dates and clocks,
set by the most demanding one (R2). With 30-minute features, clocks from 10:15 cover all 148 dates under either
form (A-form already from 10:10). Including 10:00 means either dropping 77 dates (B-form) or having no 30-minute
feature at that clock. The choice belongs to the owner; it was not made here. No model was designed, fitted or
evaluated.

## I. Future risk label readiness

| Label | From existing SPX data | From MR028 artifacts |
|---|---|---|
| Put and Call, 15 / 30 / 60 min | Supported | Same definition; supported for all 3,552 decisions per side |
| Put and Call, 120 min | Supported | 3,544 of 3,552 per side |
| Through 15:45 (diagnostic) | Supported in principle: last bar labelled 15:40. Coverage not measured | **Not stored**; the stored deadline is 15:00 [E26] |
| Decision at 12:00 | Supported in principle | **Not a mark** [E24] |

- **Anchor.** `DecisionSPX = C(T−5)`, the close of the last completed bar. Anchor-bar extremes are excluded [E25].
- **Continuity.** Every bar from the one labelled T to the one labelled T+h−5 must exist; otherwise the label is
  unknown. A known threshold failure with an incomplete horizon is a failure in MR028's SLR; IRACS must choose its
  own rule.
- **Definitions.** MR028 matches `max(0, DecisionSPX − min Low)` for puts and `max(0, max High − DecisionSPX)` for
  calls. Its SLR limits (5/10/15/20 points) are MR028 parameters, not IRACS thresholds.
- **Reuse.** `future-risk.jsonl.gz` could be reused for 15 to 120 minutes on its 24 clocks after authentication
  against `market-freeze.json` [E27]. It was not opened or re-hashed.
- **Not premium risk.** Underlying excursion says nothing directly about the 100%-of-credit stop [E32]. ADR also
  needs the initial short strike distance, which depends on the pricer and the 1.10 premium target (IR003). Archived
  PCV2 positions used a different construction (net credit 1.00 to 1.20) and cannot stand in for it.
- **Separation.** Causal features and future labels stay in separate files and code paths, as MR028 does
  (`causal.jsonl.gz` and `future-risk.jsonl.gz`).

No label was generated.

## J. Existing infrastructure reusability (high level)

| Capability | Candidate | Note |
|---|---|---|
| Daily file reader | `DayData` (Java); Track B source readers (Python) | Java lacks TICK and volume |
| Causal cut and quality states | `MarketView`, `Quality` | Its fill tolerances need a decision |
| VIX validation | `VixValidation` | Deterministic, causal |
| Exact-slot features | Track B `exact`, `completed_range`, `risk_discovery_market.feature` | On another branch, not on `main` |
| Risk paths and labels | `risk_discovery_market.path`, `multi_horizon_paths`; `Horizon` (Java, per trade) | 15:00 deadline in Track B |
| Calendar and manifests | engine `RunManifest`; Track B run manifests and receipts | Both hash inputs |
| Valuation archive readers | MR035 to MR037 | For IR003 and later |
| Deterministic research artifacts | MR028 double-run reproduction | Pattern worth keeping |

## K. Blockers and open questions

No item is classed BLOCKER for the next task.

| ID | Class | Description | Evidence | Affects | Severity | Proposed resolution | Authorization needed |
|---|---|---|---|---|---|---|---|
| D1 | DESIGN DECISION REQUIRED | Availability convention for VIX/ADD/TICK: row labelled ≤ T, or one slot later as a conservative delay | E05, E06, E33 | IR004, IR005, IR009 | High | Accept ≤ T as primary and require a one-slot-delay sensitivity | Owner |
| D2 | DESIGN DECISION REQUIRED | Lookback form (A or B) and what happens at early clocks where a feature is absent | E13 | IR004, IR005, IR011 | High | A-form (exact, already reproduced); no admission while a required feature is absent | Owner |
| D3 | DESIGN DECISION REQUIRED | Treatment of the 77 days without 09:30 | E14 | IR004, IR005 | High | Keep them, define features on observed bars, report both groups | Owner |
| D4 | DESIGN DECISION REQUIRED | VIX missing or rejected: exact label or last accepted up to 10 minutes | E11, E16 | IR005 | Medium | Decide before IR005; record the age as a field | Owner |
| D5 | DESIGN DECISION REQUIRED | Entry window end: is 12:00 a decision (25 clocks) or excluded (24, as MR028) | E24 | IR003, IR004, IR011 | Medium | Owner states the convention | Owner |
| D6 | DESIGN DECISION REQUIRED | Calendar of 146 or 148 dates | E18 | IR004, IR007 | Low | 146, excluding the two disordered files | Owner |
| D7 | DESIGN DECISION REQUIRED | Whether previous-session or premarket data may ever be used (needed for RelativeVolume) | §8.6 of the assignment | IR002, IR005 | Low | Keep excluded | Owner |
| D8 | DESIGN DECISION REQUIRED | Whether gamma is considered at all; R0 to R2 do not need it | E17 | IR002, IR005 | Low | Leave out of the first models | Owner |
| L1 | NON-BLOCKING LIMITATION | **MR040–MR043, the handoff and D126 are uncommitted and sit in a Temp folder.** `track-b-checkpoint-mr039` does not include them | E30 | IR008, evidence preservation | High | Commit or back up in a Track B session | Owner |
| L2 | NON-BLOCKING LIMITATION | No verified live-time availability for any series | E06, E33 | all | High | State it with every result | — |
| L3 | NON-BLOCKING LIMITATION | MR028 artifacts end at 15:00 and omit 12:00 | E24, E26 | IR004 | Medium | New label generation, once authorized | Owner (later task) |
| L4 | NON-BLOCKING LIMITATION | No independent validation data | E23 | IR010 onward | High | Treat all results as exploratory | — |
| L5 | NON-BLOCKING LIMITATION | Track B code and records are not on `main` | TB identity | IR002, IR008 | Medium | Decide reuse mechanism in IR008 | Owner |
| F1 | FUTURE RESEARCH REQUIRED | Coverage of 15:45 paths and of VIX/ADD changes at each clock | §I, §F | IR004 | Medium | Outcome-free census in IR004 | Owner |
| F2 | FUTURE RESEARCH REQUIRED | Definitions of persistence, reversal, expansion, "recent" high/low | §D | IR002, IR005 | Medium | Propose in IR005 before looking at results | Owner |
| F3 | FUTURE RESEARCH REQUIRED | Whether underlying risk relates to the premium stop under the IRACS construction | E32 | IR003, IR006, IR010 | High | Study after IR003 | Owner |

The strike selection convention, premium tolerance and strike rounding remain open and belong to IR003.

## L. Recommendations for IR002

1. Inventory both implementations (Java on `main`, Python on Track B) for each feature in section D, with the
   lookback rule and fill rule of each.
2. Flag every definition that differs between them before recommending reuse.
3. Treat the exact-slot rule as the candidate standard and list what would change in the Java facts.
4. List definitions that do not exist (persistence, reversal, recent high/low, general price-participation relation).
5. Do not copy V3 score rules or thresholds into IRACS; inventory calculations only.
6. Answer D1 to D4 first if possible; they change which definitions are compatible.
