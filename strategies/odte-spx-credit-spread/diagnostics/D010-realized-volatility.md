# D010 — Recent realized volatility and later adverse moves: research plan

- Status: APPROVED FOR IMPLEMENTATION after two reviews (2026-12-01; see "Plan review"). Not executed.
- From: D010 (A005); user decision on A011 (2026-12-01): approved for design as the next research step, against
  version 3, reviewed before execution, data after 2026-11-24 preserved for validation
- Category: MARKET_REGIME (diagnostic investigation)
- Scope: diagnosis only. Out of scope:
  - any change to version 3, a new strategy version, a new scoring rule, or a weight or threshold change;
  - a new backtest run or a pricing experiment.
  Inputs are the existing version 3 run, its trace and the raw candles up to 2026-11-24 only.

## Question

A005 found that higher realized volatility over the 30 minutes before entry went with larger adverse SPX moves
after entry:
- ρ 0.33 between `realizedVol30m` and the full-horizon MAE in EM;
- ρ 0.30 for `realizedVsImplied30m`;
- n 46.

Two caveats were attached:
- the sample was v3-selected trades entered at 10:05 or later;
- the association did not show at the fixed 30/60/120-minute distances.

D010 asks three questions:

1. Does the association hold beyond version 3's own trades, within a fixed entry time, and in both periods?
2. Is it more than VIX level?
3. Does it concern reaching the short strike, or only the size of the swing?

If the answer is a clear yes, a single condition is frozen as a hypothesis and validated on data after 2026-11-24.
That would be a separate experiment.

## Data

| Input | Detail |
|---|---|
| Version 3 official run | `20261201-032900-a25a579d` (trace on; 111 trades: development 69, reference 42) |
| Trace | 10,220 rows. 9,939 carry candidates for both sides (`candidates.call` / `candidates.put`, selected by delta exactly as the engine does). 9,719 carry `realizedVsImplied30m`, all of them among the 9,939 |
| Raw candles | `C:/Workspaces/sharedData/ODTE-SPX/rawdata/`, 2026-04-01 to 2026-11-24 only |

Periods: development 04-01..08-31, reference 09-01..11-24, always reported separately.

Predictor coverage (outcome-free counts):

| Version 3 trades | Trades | At 10:00 | With P1 | P1 > 1 | Median P1 |
|---|---|---|---|---|---|
| Development | 69 | 31 | 35 | 5 | 0.54 |
| Reference | 42 | 28 | 11 | 2 | 0.72 |

| Fixed-time rows with P1 and both candidates | 10:30 | 11:00 | 12:00 | 13:00 |
|---|---|---|---|---|
| Development dates (median P1) | 91 (0.536) | 91 (0.544) | 91 (0.417) | 92 (0.339) |
| Reference dates (median P1) | 51 (0.517) | 51 (0.487) | 51 (0.382) | 51 (0.401) |

- The 30-minute facts need 30 minutes of candles, so none of the 10:00 entries have them.
- Only 4 version 3 entries with P1 fall exactly on one of the four fixed times (all at 10:30, in development).
- P1 falls through the day, and an earlier entry also has more time to reach its strike. Every association is
  therefore computed within a fixed clock time.

## Measures

**Predictors** (as of the entry step, from the trace facts):

- **P1 (primary):** `realizedVsImplied30m`, the 30-minute realized volatility divided by VIX scaled to 30 minutes.
- **P2:** `realizedVol30m` (absolute), described only.
- **P3 (descriptive only):** a script-computed since-open realized volatility over 9:30–9:55 at the 10:00 step,
  scaled the same way.
  - It never enters a classification or the replay condition.
  - Parity: where its window coincides with the engine's 30-minute window, it must equal the engine's value.

**Outcomes** (a Python port of `Horizon.observe`, verified against the engine; P&L is not used, see D011):

- **O1, primary:** breach of the short strike by exitBy (`horizonBreached`). It uses no VIX normalization, but
  VIX still influences which short strike the engine selects (delta), so O1 is not entirely free of VIX.
- **O2, primary:** minimum distance to the short strike in EM (`horizonMinDistanceEm`). For the rules it is
  negated, so that positive = worse.
- **Also reported:**
  - minimum distance in points;
  - MAE in EM and points (A005's outcome);
  - distance at 30, 60 and 120 minutes, and near-strike at 60 minutes (≤ 0.5 EM);
  - close distance, and in the money at the close.

**Complete observation.** O1 and O2 count only when `horizonComplete` is true, meaning every expected 5-minute bar
from entry to exitBy is valid. Otherwise the engine can report a witnessed breach while leaving an unwitnessed
non-breach null, and a partial minimum can miss the closest approach. Incomplete units are excluded from O1 and O2
and counted by slot, side, period and P1 tercile. The fixed-horizon measures use their own nulls.

**VIX and units.** P1 and the EM outcomes both use the entry VIX. For this reason:
- O1 (no VIX normalization, although its strike is VIX-dependent through delta) is primary;
- the minimum distance in points is a robustness condition (rule S4);
- VIX itself is reported as a comparison predictor.

## Samples

- **S1. Version 3 trades** (46 with P1). This re-computes A005, so it confirms the calculation but is not new
  evidence. It is described only.
- **S2. Fixed-time hypothetical spreads (the main sample).**
  - At each of 10:30, 11:00, 12:00 and 13:00, on every date, take the control trace row if it has P1 and both
    candidates.
  - Each side's candidate is a hypothetical spread entered at that step, whatever version 3 decided.
  - Unit: date × slot × side.
  - Rows whose entry spot or VIX is invalid are excluded and counted. This follows the D012 rule: entry facts
    `spx` and `vix` present and positive, with the EM computed by the D012 port.
  - Hypothetical spreads describe price paths only. They are not trades the strategy wanted.
- **S3. The 10:00 step.** P3 against the same hypothetical construction at 10:00, and on version 3's 10:00
  trades. Descriptive.

**Terciles.**
- **Cut points:** per clock time, from development values only: the 1/3 and 2/3 quantiles of P1 over the
  development rows at that time, using Python `statistics.quantiles(values, n=3, method="inclusive")`.
- **Bands:** bottom = P1 ≤ lower cut; top = P1 > upper cut; middle otherwise.
- **Reference:** the development cut points are applied unchanged.

## Analyses

- **A. Association within time** (the primary statistic and the classification).
  - For each slot s and side k, Spearman ρ(s,k) between P1 and an outcome, over that cell's complete units. Ties
    get average ranks.
  - ρ(s,k) is undefined when the cell has fewer than 10 complete units or either variable is constant.
  - The primary statistic is **R̄**, the equal-weight mean of the defined ρ(s,k) over the 8 cells.
  - Breach rates by tercile: tercile assigned within the slot, counts pooled over slots and sides. The ratio is
    the top rate divided by the bottom rate.
  - **Bootstrap:** resample dates with replacement, 2,000 times, seed 20261201. Recompute the same 8 cells and R̄
    each time, and take the 5th and 95th percentiles. Resampling dates keeps each date's slots and sides together.
- **B. Beyond VIX.**
  - Repeat A within VIX halves: per slot, split at the development median VIX of that slot.
  - Report VIX as a predictor (R̄ for VIX).
  - Report the within-slot correlation between P1 and VIX.
  - Show the point-distance and breach results beside the EM results.
- **C. Swing against drift.** For the same units, R̄ for the fixed-horizon distances (30/60/120 minutes) and the
  close, beside O2. This tests whether P1 relates to reaching the strike within the session or only to larger
  excursions.
- **D. What a condition would do to version 3** (descriptive frozen replay; not a strategy test).
  - **Cut table:** for every 5-minute clock time t in the entry window, c(t) = the development upper-tercile cut
    of P1 at t. It is computed exactly like the tercile cuts above, over development trace rows at t that have P1
    and both candidates. It is also listed for times with fewer than 30 such rows (then marked "thin").
  - **Unavailable cut:** a time with no such development rows (10:00: zero rows; every other entry-window time
    has at least 44) has no cut. The script stores it as unavailable without calling the quantile function.
    At such a time the condition is not evaluable and does not block, exactly as for missing P1.
  - **Condition:** at a step with P1, the entry is blocked if P1 > c(t).
    - Missing P1: the condition is **not evaluable and does not block** (fail-open), and the step is counted as
      "not evaluable". This covers every 10:00 step.
    - P3 is not part of the condition.
  - **Original trades:** each version 3 trade is "blocked", "passing", or "not evaluable" (no P1 at its entry
    step).
  - **Replacement for a blocked trade:**
    - Starting at the step after the blocked entry, walk the control trace to the first step where version 3's
      own rules select an entry, using the frozen-replay eligibility of `scripts/e003-rule-ablation.py`
      (`eligible_entry`, nothing ablated).
    - The condition must also not block at that step: P1 ≤ c(t) or P1 missing. A fail-open replacement is
      counted separately.
    - The replacement's strikes are that row's candidate for the side the eligibility selects.
    - If no such step exists before the end of the entry window, the day is "removed".
  - **Reporting:** per period, blocked against passing (filter view, both arms' outcomes), and each replacement
    against its own blocked trade (replacement view). The two views are kept separate. Counts include not
    evaluable, fail-open replacements and removed days.

## What counts as a finding (fixed before execution)

The rules apply to S2 and P1, using the two primary outcomes (O1, O2). They are evaluated in order, and the first
matching row decides.

| Step | Result | Condition (development unless stated) |
|---|---|---|
| 1 | **INSUFFICIENT** | Any of: fewer than 150 complete units; fewer than 6 of the 8 cells with a defined ρ for O2; an empty development tercile; fewer than 15 breaches in the top and bottom terciles together |
| 2 | **NOT SUPPORTED** | R̄(O2) ≤ 0, or the top-tercile breach rate ≤ the bottom-tercile breach rate |
| 3 | **SUPPORTED** | All of S1–S5 below hold |
| 4 | **INCONCLUSIVE (development only)** | S1–S4 hold but the reference has fewer than 60 complete units |
| 5 | **INCONCLUSIVE** | Everything else |

The support criteria:

- **S1. Strength:** R̄(O2) ≥ 0.15, and the bootstrap 5th percentile of R̄(O2) > 0.
- **S2. Breach ratio:** the top-tercile breach rate is ≥ 1.5 × the bottom-tercile rate. If the bottom tercile has
  0 breaches, the ratio counts as met only if the top tercile has at least 5.
- **S3. Robustness:**
  - the mean ρ over the 4 slots is > 0 for calls and for puts separately;
  - the mean over the 2 sides is > 0 in at least 3 of the 4 slots;
  - R̄(O2) is > 0 within each VIX half.
  - An undefined component fails the criterion.
- **S4. Points:** R̄ for the minimum distance in points (negated) is > 0.
- **S5. Reference** (at least 60 complete units, development cut points):
  - R̄(O2) is > 0;
  - and the top-tercile breach rate is above the bottom's.
  - An undefined R̄, or an empty reference tercile, fails S5. A top rate above 0 with a bottom rate of 0 counts as
    above.

P2, P3, MAE, the fixed horizons and analysis D are described, not classified. Each row of the decision table and
each boundary gets a script fixture:
- step order (an adverse development ρ gives NOT SUPPORTED only);
- fewer than 6 defined cells;
- an empty tercile;
- zero bottom breaches with fewer than 5 or at least 5 top breaches;
- an undefined reference R̄;
- fewer than 60 reference units.

The replay also gets a fixture: at a time with an unavailable cut, an entry with missing P1 passes through and is
counted as "not evaluable".

**After a "SUPPORTED" result:**
- The analysis (A012) may propose one frozen hypothesis: P1, the cut table c(t), the fail-open policy, the outcomes
  and the validation criteria.
- It is validated only on data after 2026-11-24, as a separate experiment that is designed and reviewed first.
- At up to 8 S2 units per date, 30 post-11-24 trading dates give about 240 units. A condition on version 3's own
  trades would need far longer, because about 0.3 v3 trades per day carry P1.

Otherwise D010 gets the status matching its result and no hypothesis is advanced.

## How it is computed (no new framework)

- **One script and its tests:** `scripts/d010-realized-volatility.py` with `scripts/test_d010_realized_volatility.py`.
- **Reuse (imported, not copied):**
  - the D012 script's loading, candle and fixed-horizon port;
  - `eligible_entry` from `scripts/e003-rule-ablation.py`.
- **New:** a port of the full-horizon fields from `Horizon.observe`: completeness, breach, minimum distance, MAE,
  MFE and the near-short bar count.
- **Parity:** the port must reproduce the engine for all 111 version 3 trades, including nulls and
  `horizonComplete` (tolerance 1e-9). The P3 parity check applies where the windows coincide.
- **Replay check:** the frozen replay must select version 3's actual entry on every version 3 date when no
  condition is applied.
- **Failing checks:** if any check fails, the script exits 1 and prints no tables.
- **Output:** one Markdown result file, unedited, at `diagnostics/D010/result-<commit>.md`; then the analysis A012.

## Limitations

- **Seen data.** All data up to 2026-11-24 has been seen (A005 found D010 on it), so D010 can refine or weaken the
  hypothesis but cannot confirm it.
- **Hypothetical spreads.** S2 spreads were not chosen by the strategy. Their strikes come from the engine's delta
  selection.
- **Overlapping units.** Slots on the same date share later price paths. The bootstrap resamples whole dates, and
  per-slot results are reported.
- **Clustering in time.** Volatility clusters over days, so a few volatile weeks could dominate. Per-month counts are
  reported.
- **No prices.** Profitability is not addressed.

## Plan review

### First review (external model, 2026-12-01)

The review was read-only: it used predictor coverage through 2026-11-24 and did not execute D010. All findings
were accepted:

| Finding | Response |
|---|---|
| P1: the pooled correlation can reflect time of day (median P1 0.536 at 10:30, 0.339 at 13:00; earlier spreads have more time to reach the strike) | Primary statistic R̄ = equal-weight mean of within-(slot, side) Spearman correlations, bootstrapped by date as the same statistic; terciles assigned within slot; point-distance and breach results kept visible beside EM |
| P1: the replay cut and missing-predictor policy were undefined (only 4 v3 P1 entries fall on a slot; 65 of 111 trades lack P1) | Cut table c(t) per 5-minute clock time from development rows; missing P1 is fail-open and counted, for both original and replacement; P3 excluded from the condition; replacement search defined with `eligible_entry` |
| P1: verdict rules not mutually exclusive | Ordered decision table (insufficient → not supported → supported → development only → inconclusive); empty tercile, zero bottom breaches and undefined reference ρ defined; one fixture per boundary |
| P2: complete observation undefined (witnessed breach kept, unwitnessed non-breach null; partial minimum) | O1 and O2 require `horizonComplete`; exclusions counted by slot, side, period and tercile |
| P3: trace inventory | Corrected to 9,939 rows with both candidates; the 9,719 P1 rows are all among them; fixed-time coverage table added |

### Second review (external model, 2026-12-01): APPROVED FOR IMPLEMENTATION

The second review checked the saved plan, the replay helper and the predictor coverage only. It calculated no
D010 outcomes and did not access the reserved data. Two nonblocking details were applied; the thresholds are
unchanged:

| Detail | Response |
|---|---|
| The 10:00 cut is unavailable (zero development rows with P1 and both candidates; other times ≥ 44), and calling the quantile function on an empty sample would stop the script | Stored as unavailable; the condition is not evaluable there (fail-open); replay fixture added |
| Breach uses no VIX normalization, but VIX influences the selected strike | O1 wording corrected |
