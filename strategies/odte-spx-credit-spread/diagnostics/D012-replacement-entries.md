# D012 — Replacement entry degradation: diagnostic research plan

- Status: APPROVED FOR EXECUTION after review (plan 2026-12-01, revised after the review of the same day; see
  "Plan review").
- From: D012; user decision on A010 (2026-12-01); A007, A008, A009, A010
- Category: ENTRY_TIMING (diagnostic investigation)
- Scope: diagnosis only. No change to version 3, no new strategy version, no new scoring factor, no weight or
  threshold change, no new diagnostic framework, no pricing experiment, no new backtest run. Existing run files,
  traces and raw data only.

## Question

In E005, E009, E003a, E003b and E007, whenever a change blocked version 3's original entry and the strategy entered
later the same day instead, the replacement entry was more often threatened afterwards. Why? The candidate
mechanisms are separated as far as the data allow:

- **A. Timing:** the same direction, entered later, does worse.
- **B. Direction:** the replacement takes the other side, and that side does worse.
- **C. Strikes:** the replacement starts closer to its short strike (initial distance), as opposed to SPX moving
  against it afterwards.

A direction change is not assumed wrong; it is measured.

## Data (all existing, all already analysed)

| Experiment | Candidate run | Control |
|---|---|---|
| E005 (10:30 start) | version 4 `20261201-151431-8349f5d7` | |
| E009 9a / 9b (confirmation) | `20261201-171044-0d40a6d8` / `20261201-171056-15d55131` | |
| E003a / E003b (gamma / walls) | `20261201-200503-8086435a` / `20261201-200516-1c0b8e5b` | |
| E007 (VIX) | `20261201-210300-a5e1d4ec` | |
| all | | version 3 official `20261201-032900-a25a579d` (trace on; every experiment's control reproduced it exactly) |

Seven input runs: six candidate arms and one control. Identity-pricing runs only (trace on); pricing cells are not
used. Raw SPX candles from
`C:/Workspaces/sharedData/ODTE-SPX/rawdata/` for the hypothetical paths. Periods: development 04-01..08-31,
reference 09-01..11-24, reported separately. Data after 2026-11-24 is not touched; every hypothesis from D012 needs
it for validation.

## Units

For each experiment, every version 3 trade is classified against the candidate run: **identical**, **replaced**
(the candidate trades the same day but not identically), **removed** (the candidate does not trade that day), or
**added** (candidate only). In all five experiments no candidate entry is earlier than version 3's (checked; if one
is, it is reported and excluded from the replacement analysis). A **replacement pair** is (version 3 trade,
candidate trade) on a replaced day; it is **same-direction** or **opposite-direction**.

## Outcome measures (underlying price paths)

As the engine defines them (`Horizon`): signed distance to the short strike at 30, 60 and 120 minutes and at the
close, in points and in EM (the entry's own expected move, `spx × vix / 100 × √(minutesLeft / (252 × 390))`),
near-strike at 60 minutes (≤ 0.5 EM), in the money at the close. Primary horizon: 60 minutes. Points and EM are
reported side by side because EM shrinks later in the day: the same point distance is a larger EM distance for a
later entry, so EM favours later entries and points do not.

**Decomposition used in C (exact by construction):** distance at h = initial distance − adverse SPX move over h,
where initial distance = short strike − entry SPX (call) or entry SPX − short strike (put), and adverse move = SPX
change toward the short strike between entry and the candle the engine reads at h. So a paired difference in
distance at 60 minutes splits into a difference in initial distance and a difference in adverse move, in points
(and each term divided by its own EM).

## Analyses

**E. Three arms (kept from E007).** Per experiment and period: B = version 3, F = filter-only (version 3 minus the
blocked trades, i.e. its identical trades), C = candidate. Near-strike and in-the-money events with C − B =
(F − B) + (C − F). Replacement exposure is C − F; replacement quality is each replacement paired against its own
version 3 trade (B). Reproduces the E007 tables for E007 and extends them to the other four.

**A. Timing.** Same-direction replacement pairs: paired difference candidate − version 3 at 30/60/120/close, points
and EM, better/worse counts, medians, by entry delay (5–15, 20–60, > 60 minutes).

**B. Direction.** Opposite- vs same-direction pairs: the same paired outcomes. For each pair, the change between the
version 3 entry step and the replacement step in: call and put scores, which rules changed (VWAP side, exhaustion,
VIX vs open, ADD sign, positive gamma, wall rules), SPX move (points and EM), `spxVsVwapPct`, `vixChange`, `add`,
`gammaRegime`, `change30mPct`, `realizedVol30m`, all from the control trace rows at those two times. At the
replacement timestamp both the **control** scores (version 3 weights) and the **candidate** scores (from the
candidate's trace) are shown: for E003 and E007 the candidate scores the same market differently, so this separates
a change in market conditions from a change in how the same conditions were scored. Descriptive: what had changed
when the strategy switched sides, and did SPX then continue in the direction of the original trade's thesis?

**C. Strikes.** For every replacement pair: initial distance (points, EM), short delta, and the decomposition above.
Is the replacement worse because it starts closer, or because SPX moves more against it?

**D. Counterfactuals (hypothetical, labelled as such).** For every replacement pair, four price paths:

| Cell | Time | Direction | Source |
|---|---|---|---|
| OO | original (version 3's) | original | actual version 3 trade |
| RO | replacement | original | hypothetical: the control trace row's candidate **for the original direction** at the replacement time |
| RR | replacement | replacement | actual candidate trade |
| OR | original | replacement | hypothetical: the control trace row's candidate **for the replacement direction** at the original time |

Each hypothetical cell takes the candidate of the direction the cell names, never "the other side". On a
same-direction pair, therefore, OR = OO and RO = RR (checked on every same-direction pair; script fixture), and both
direction contrasts are exactly zero. Timing effect with the direction held = RO − OO; direction effect at the
replacement time = RR − RO (and at the original time = OR − OO). These are price-path comparisons of spreads the strategy did not necessarily want to open
(below threshold or on the losing side); they say what the path did, not what the strategy should have done, and
no causal claim is made from them. Strikes come from the trace's candidates (selected by delta exactly as the
engine does); no P&L is computed.

**F. Sample independence.** The five experiments overlap heavily (the same version 3 trades are blocked in several).
Report the overlap matrix of replaced and removed dates. Pooled results count each market day once, in two steps:

1. **Collapse identical replacements within a date.** Pair records with the same version 3 trade and the same
   replacement trade (time, side, strikes) are one distinct replacement, keeping the list of experiments it came from
   (e.g. every development replacement of 9a also appears identically in 9b; the reviewer counted 217 development
   pair records on 68 dates, but 148 distinct replacement trades).
2. **One value per date:** the median over the date's distinct replacements.

Sign counts and medians are given on these unique dates. A date with both same- and opposite-direction replacements
(about 23 in development) contributes to each direction subgroup, using only its replacements of that kind; the
number of such dates is reported, and the two subgroups are not treated as independent of each other. The
per-experiment tables are kept as well.

## How the analysis is computed (no new framework)

One script, `scripts/d012-replacement-diagnostics.py`, with tests, reading the six run files and the raw candles.
It ports the engine's fixed-horizon and close measures for a given (date, time, side, short strike, entry SPX,
VIX) and is valid only if it **reproduces the engine exactly** for every actual trade in the seven runs (distances
at 30/60/120/close, entry EM, near-strike; tolerance 1e-9), **including missing values**: a horizon the engine
leaves empty must be empty in the port, and vice versa. Complete-pair counts are reported per horizon (several
120-minute pairs are incomplete). It also checks that each candidate trade's strikes equal
the control trace's candidate for its side at its entry time, so the hypothetical RO and OR strikes come from the
same selection. If either check fails, no table is produced. Output: one Markdown result file, unedited.

## What counts as a finding (fixed before execution)

Exploratory, so no verdicts; but to avoid reading noise as mechanism, each **directional contrast** (timing RO − OO
on same-direction pairs; direction RR − RO and OR − OO on opposite-direction pairs; the observed replacement −
version 3 difference for same- and opposite-direction pairs; initial distance and adverse move in C) is classified
from the unique-date values at the 60-minute horizon, computed mechanically by the script:

1. **Enough data:** at least 10 development dates with a complete, non-tied value (ties and incomplete pairs do not
   count toward the 10).
2. **Clear direction in development:** better and worse dates differ by at least one third of the non-tied dates
   (e.g. 7 vs 3, 14 vs 7), and the median of the non-zero values has the same sign.
3. **Points and EM agree:** criteria 2 holds with the same sign in points and in EM. If they disagree, the contrast is
   at most **inconclusive** (the EM time effect may be described, but it does not rescue the finding).
4. **Reference agrees:** in the reference period, better vs worse dates in points point the same way as in
   development (strictly more on the same side) and the reference median in points has the same sign. With fewer
   than 5 non-tied reference dates the contrast is labelled **development only** and cannot be "supported".
5. **Not driven by one experiment family:** recompute the development better/worse direction in points leaving out
   each family in turn (E005; E009 = 9a and 9b together; E003a; E003b; E007); the direction must stay the same,
   with more dates on the same side, in every leave-one-out.

The mechanism's claimed direction is fixed per contrast: for every distance contrast it is "the later / replacement
cell is closer to its short strike" (a negative difference); in C, "the replacement starts closer" (negative
initial-distance difference) and "SPX moves more against the replacement" (positive adverse-move difference).

**Supported** = 1–5 all hold, in the claimed direction. **Inconclusive** = 1 holds but any of 2–5 fails (or development only). **Not
supported** = 1 holds and development points the opposite way to the mechanism's claim, or the median is 0.
**Insufficient** = 1 fails. A supported pattern becomes at most a short
**strategy hypothesis** (e.g. "after the first eligible step passes, a later step on the other side is worse than
waiting for the original side"), each to be designed, reviewed and validated on data after 2026-11-24 as a separate
experiment. The analysis (A011) proposes a small number of such hypotheses, or none, and reassesses E008.

## Deliverables

- `scripts/d012-replacement-diagnostics.py` and its tests (parity checks included).
- `diagnostics/D012/result-<commit>.md`: script output, unedited.
- `analyses/A011-d012-replacement-entries.md`: findings by mechanism A–F, supported / not supported per the rules
  above, up to three strategy hypotheses, recommendation on E008.

## Limitations

- All data has been seen in earlier analyses; D012 can generate hypotheses but not confirm them.
- Counterfactual cells use strikes the strategy did not choose to trade; they describe price paths only.
- Timing, direction, strike distance and market state remain correlated; the decomposition and counterfactuals
  separate them descriptively, not causally.
- Small samples: development replacements range from 11 (E003a) to 68 (E009 9b) per experiment; 148 distinct
  replacement trades on 68 unique dates after overlap.

## Plan review (2026-12-01)

Review (external model): worth running after three corrections. The reviewer confirmed that the seven input files
are present, every replacement pair has an observed 60-minute outcome, and the control trace holds the strikes for
both hypothetical directions. All findings accepted:

| Finding | Response |
|---|---|
| P1: OR took "the other side", inventing a direction effect on same-direction pairs | Each hypothetical cell takes the candidate of the direction it names; fixture OR = OO and RO = RR on same-direction pairs |
| P1: a date's median let identical replacements (all 9a development replacements also in 9b) vote twice | Identical replacements collapsed within a date before the median, keeping experiment labels; mixed-direction dates contribute to each subgroup, counted and flagged |
| P1: "supported" not reproducible (ties counted toward the minimum; reference statistic, points vs EM, single-experiment dependence undefined) | Minimum of 10 complete non-tied development dates per contrast; reference agreement on better/worse and median sign in points; points/EM disagreement caps at inconclusive; leave-one-family-out (9a and 9b one family) |
| Control scores alone cannot explain an E003/E007 side switch | Control and candidate scores both shown at each replacement timestamp |
| Seven inputs; parity for missing values; incomplete 120-minute pairs | Seven runs named; parity includes missing values; complete-pair counts per horizon |
