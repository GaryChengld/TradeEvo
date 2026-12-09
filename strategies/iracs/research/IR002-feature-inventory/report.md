# IR002 report: Existing Feature Inventory

Date 2026-12-08. Base `main` `d5fd5f1`; Python from Track B `ce3e642`. Findings cite the
[evidence register](evidence-register.md) as `[Gnn]`. Definitions proposed here are **not frozen**.

## A. Executive summary

- All 35 features assessed. Java computes 19 (4 only as a variant), Python 31 (5 as a variant), 18 appear in both,
  3 in neither. **None is an exact match** between the two [G01].
- For the 12 R0–R2 candidate features: 10 can be reused with an adapter (all from the Track B definitions or their
  equivalents), 2 need a new implementation (three 10-minute segments, acceleration). Nothing can be reused as-is.
- Under the accepted lookback convention, R0, R1 and R2 are all first complete at **10:05** (complete opening) or
  **10:10** (incomplete). The entry window is unchanged; the models are simply not ready before then.
- Acceleration is an exact combination of other candidate features.
- The 146-versus-148 difference is **resolved**: the Java reader rejects two April days because of premarket VIX
  history rows.
- Nothing blocks IR003.

## B. Source inventory

Source files, members and commits are listed at the top of the [feature inventory](feature-inventory.md).

| Source | Input contract | Output contract | Timestamp / lookback | Missing data | Strategy dependency |
|---|---|---|---|---|---|
| Java reader and view (DD, MV) | One day's JSON; candles need o,h,l,c,vwap | Fact map at T | `t ≤ T−5`, `time ≤ T` | VALID/MISSING/STALE/INVALID; 10-minute carry | Inside the V3 strategy package; package-private |
| Java facts (DG, MF) | Parsed candles and points | Named facts, absent if not computable | Mixed: exact, tolerant, unbounded | Absent fact | MF and parts of DG exist for specific experiments (v3, M008, M004) |
| Track B grid (PD) | One day's JSON plus `phase-01.json` | Slot map keyed by completion | Slot + 10 s | Missing slot; rejected VIX reason | Includes study settings (spreads, policies) in the same config |
| Track B features (FA, MC, PM, DS, DF, RD) | Slot map | Feature dicts | Exact slots | `None` | Several modules mix calculations with study thresholds, patterns and side signs |
| MR028 | MR020 causal tape | Labels | as MR020 | UNKNOWN labels | Condition definitions and SLR limits are study parameters |

**Calculation against policy.** Reusable calculations: exact-window access, ranges, close differences, observed
extremes, VIX validation. Not to be inherited: V3 score rules and thresholds, `price_state` thresholds, pattern
classes, adverse-quarter and 10 bp exposures, expansion and opening-range guards, ADD override rules.

## C. Existing feature inventory

See the [feature inventory](feature-inventory.md): two tables per group covering the 17 requested columns.

## D. Java / Python definition comparison

| Topic | Java | Python | Class |
|---|---|---|---|
| VIX level | latest accepted ≤ 10 min old | accepted at exact row | DIFFERENT MISSING-DATA BEHAVIOR |
| 30-minute displacement | three forms: tolerant 35-minute anchor, unbounded anchor, first-open fallback | exact slots | DIFFERENT LOOKBACK, MISSING-DATA |
| 15-minute displacement and range | none (the "impulse" is 10 minutes) | exact | IMPLEMENTED IN ONE SYSTEM ONLY [G06] |
| Session location | none; components only | `(S−Lo)/(Hi−Lo)` | ONE; the Track A script's "range position" is a different quantity |
| Sequential movement | two 10-minute steps ÷ emDay | none | ONE, DIFFERENT LOOKBACK [G05] |
| Acceleration | 10 vs 10, ÷ emDay | 15 vs 15, bp per minute, side-signed | DIFFERENT MATHEMATICAL DEFINITION [G07] |
| Efficiency | unsigned, flat = 0 | signed, flat = unknown | DIFFERENT MATHEMATICAL DEFINITION |
| VIX change | percent | points, all rows required | DIFFERENT MATHEMATICAL DEFINITION |
| ADD change | endpoint with 5-minute tolerance | all rows required | DIFFERENT LOOKBACK, MISSING-DATA |
| Wall distance | points, call = wall − spot | bp, call = spot − wall | EQUIVALENT WITH UNIT CONVERSION (and sign) |
| Gamma regime | keywords in text | sign of net GEX range | DIFFERENT MATHEMATICAL DEFINITION [G08] |

Python is not uniform either: two lookback forms [G03] and two basis-point denominators [G04].

## E. Proposed canonical feature definitions

See the [proposed feature dictionary](proposed-feature-dictionary.md). In short: SPX points, signed upward, exact
completed-bar windows, no expected-move scaling, no fallbacks, UNKNOWN when anything required is missing.

Answers to the priority questions:

- **Session location:** spot is the last completed close; extremes are over observed current-session bars from the
  first one; a zero range is UNKNOWN; gaps are counted. "Complete" location exists only with every slot present, so
  never on incomplete-opening days.
- **Displacement:** close-to-close, exact elapsed time, no open anchor, no nearest bar, points.
- **Range:** highest high minus lowest low of the h/5 bars after the anchor; anchor slot required (O1); zero is a
  valid value and differs from net displacement.
- **Sequential movement:** supported by the exact-slot infrastructure; needs seven slots; its three parts sum to
  the 30-minute displacement.
- **Acceleration:** 15 vs 15 proposed, because it is the Track B form (D2); positive means upward acceleration.
- **Range evolution:** recent over previous 15-minute range, zero denominator UNKNOWN.
- **High/low development:** time since the observed extreme and the 15-minute extension of it; no swing points.
- **VIX/ADD/TICK:** exact rows. The Java selection logic would need to change to meet D1 and D4; it is not modified.
- **Volume and VWAP:** the supplied cumulative `vwap` is a SPY-volume-weighted proxy; neither system computes a
  rolling VWAP; relative volume needs previous sessions and is ruled out by D7.

## F. Timestamp and lookback differences

| Item | Java | Track B | Proposed |
|---|---|---|---|
| Bar identity | start label | completion time | completion time |
| Decision instant | T | T + 10 s | T (a row labelled T counts as available, D1) |
| Row availability | `time ≤ T`, latest | row labelled exactly T | exact |
| Window | exact, tolerant and unbounded forms coexist | exact slots (two forms) | exact, anchored |
| First slot | first bar; premarket rows readable | 09:35 | 09:35 |
| Gamma | stamp ≤ T | stamp ≤ T + 10 s | excluded (D8) |

## G. Missing-data convention differences

| Case | Java | Track B | Proposed |
|---|---|---|---|
| Missing value | fact absent; entry may be blocked | `None` | UNKNOWN |
| Stale value | used up to 10 minutes, then STALE | never used | never used; age recorded |
| Invalid VIX | skipped, earlier value used | slot rejected with reason | slot UNKNOWN with reason |
| Invalid price bar | dropped only if non-finite (some facts check consistency) | dropped if inconsistent | Track B |
| Missing `vwap` | whole bar dropped | bar kept | bar kept [G10] |
| Duplicate time | whole day fails | slot dropped | slot dropped |
| Out-of-order | whole day fails | accepted | accepted and flagged [G11] |

The "Java" column is what an adapter would have to change; no code was modified.

## H. Feature dependency and redundancy assessment

See the [dependency map](feature-dependency-map.md). The main points: segments sum to the 30-minute displacement;
15-vs-15 acceleration equals `2 × displacement15m − displacement30m`; range evolution is a ratio of two ranges;
session location is a function of the two extreme distances.

## I. R0 / R1 / R2 candidate mapping

| Model | Features | First complete T |
|---|---|---|
| R0 | F01 TimeOfDay, F02 VIXLevel, F03 Range15m, F04 Range30m | 10:05 / 10:10 |
| R1 | R0 + F06 SessionLocation, F09 Displacement15m, F10 Displacement30m | 10:05 / 10:10 |
| R2 | R1 + F12 segments, F13 acceleration, F16 range evolution, F19 and F20 high/low development | 10:05 / 10:10 |

Because the three share one readiness time, a common comparison population needs no extra restriction beyond R0's.
By the reported figures, 3,327 of 3,552 decision marks are ready on SPX price alone [G17]. With the exact-row VIX
rule the joint number is between 3,055 and 3,261 (at most 272 slots without VIX [G18]; at least the 66 ready marks
on the three days with none). The exact number needs a census, which was not run.

## J. Reusability recommendations

| Class | Features | Required changes | Risks | Affects |
|---|---|---|---|---|
| REUSE AS-IS | none | — | — | — |
| REUSE WITH ADAPTER | F01, F02, F03, F04, F06, F09, F10, F16, F19, F20 | own reader; points; D1/D4 row selection; separate calculation from study thresholds | silent drift while porting; Track B code is not on `main` | IR004, IR008, IR013 |
| REIMPLEMENT INDEPENDENTLY | F12, F13 | new, simple close differences | none significant | IR005, IR013 |
| DEFER | 22 others | — | definitions may diverge again later | later research |
| UNKNOWN | F35 | observation time must be collected | — | future data work |

Also reusable and not features: `VixValidation` (deterministic and causal), Track B's sealed-date guard
(`SEALED_AFTER`, PD:12, 101-106) and MR028's separation of causal and future tapes.

**Parity check to require later:** where an IRACS value matches a Track B definition (ranges, location,
displacement), compare against the MR020 causal tape before using it.

## K. Historical calendar discrepancy

**Resolved.**

| Question | Answer |
|---|---|
| Excluded dates | 2026-04-01 and 2026-04-02 |
| Where excluded | Java `DayData` time-order check; the engine skips the day [G11, G12] |
| Reason | duplicate or out-of-order row in `other_indexes_history`, at 09:10 and 09:00 |
| Class | **data reader behavior**. Not date filtering, missing market data or option valuation |
| Affected calculations | every Java fact, trade and metric on those days. Track B includes both in market and economic studies |
| Market-risk or economics | Both for Java runs. The rows are premarket, so under D7 they do not enter IRACS intraday features |
| Unresolved detail | duplicated or merely out of order [G12]; Track A records disagree on candles vs history [G13] |

Separate calendars, from existing reports (not a new census):

| Calendar | Dates | Basis |
|---|---|---|
| Authorized research | 148 | D6 |
| Feature-supported, SPX only | 148 | MR028, MR039 |
| Feature-supported, with exact VIX | at most 145 | 04-07, 04-14, 05-05 have no VIX [G14] |
| Risk-label-supported (15–120 min) | 148 | MR028 (all marks through 60 min; 3,544 of 3,552 at 120) |
| Common model evaluation | at most 145 | R0 uses VIX; exact mark count needs a census |
| Option-economics-supported | not determined for IRACS | IR003. MR001 found 145 analyzable days for its own construction |

The 148 are the files held. MR001 reported 17 market days in the interval with no file [G15].

## L. Implementation blockers

No blocker for IR003 or for designing IR004/IR005. Before IR013 these must exist: an IRACS reader following the
agreed rules, ports of the Track B calculations (or a decision to run them in Python), and the two new features.

## M. Unresolved design decisions

| ID | Question | Proposal | Needed by |
|---|---|---|---|
| O1 | Require the anchor slot for ranges and range evolution, whose arithmetic does not use it? Without it, F03/F04/F16 would exist at 10:00 on complete-opening days | Require it (matches MR020/MR028 and D2) | IR004 |
| O2 | What happens at 10:00 and 10:05, when no model is complete? | No admission while a required feature is UNKNOWN; the window stays as set | IR005, IR011 |
| O3 | Acceleration 15 vs 15 or 10 vs 10; keep it although it is an exact combination of other inputs? | 15 vs 15; keep for now, decide the model form first | IR005 |
| O4 | High/low development as time-since plus 15-minute extension? Window for "recent" high/low? | As proposed; leave "recent" distances deferred | IR005 |
| O5 | May premarket VIX rows seed the plausibility check (both systems do), given D7? | Allow for validation only, never as a feature value | IR004 |
| O6 | Reader rules for duplicates, disorder and inconsistent bars | Track B rules plus a disorder flag | IR004 |
| O7 | Where will IRACS calculations live: Java (TradeEvo strategies are Java classes) or Python research code? | Decide in IR008; research can precede it | IR008 |
| O8 | Relative price unit | basis points of current spot, if one is needed at all | IR005 |
| D4 | Bounded last-valid VIX policy | still deferred | IR005 |

## N. Recommendations for IR003

1. Establish how the existing pricer takes spot, volatility and time, and what it does when VIX at T is UNKNOWN,
   since entry pricing shares that dependency.
2. Define strike selection for a 1.10 short-leg premium, tolerance and rounding, and compare with the archived
   PCV2 construction (net credit 1.00 to 1.20) without reusing its positions.
3. State whether valuation to 15:45 is supported; earlier archives stop at 15:00.
4. Keep option-economics support as its own calendar. Do not drop market-risk dates for it.
5. Check whether 2026-04-01 and 04-02 can be priced under an IRACS reader.
6. Do not request prices for dates after 2026-11-24.
