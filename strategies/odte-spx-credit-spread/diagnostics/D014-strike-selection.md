# D014 — Short-strike selection: research and candidate design

- Status: DRAFT for strategy review. Not executed.
- From: user decision on A013 (2026-12-02): strike selection approved for design; one focused, testable
  candidate against version 3, reviewed before implementation.
- Category: STRIKE_SELECTION
- Candidate experiment ID reserved: **E014 (version 14)**. E013 / version 13 stays reserved and undefined (D005).
- Scope:
  - In scope: one research script with entries held fixed (stage A); if stage A supports it, one strike rule in
    the engine (stage B); validation on unseen data (stage C).
  - Not in scope: a delta or distance search, a width change, an entry rule change, a new diagnostic framework.

## Question

Version 3 picks the short strike as the first 5-point grid strike, walking out from spot, whose model |delta| is
at most 0.10. The long leg is 10 points further. Can strike placement be improved in a way that is a better
**selection of risk**, not just more distance?

A farther strike always breaches less and earns less credit. So a lower breach rate obtained by moving strikes
out is **mechanical** and is not accepted as evidence. A **genuine** improvement places the same amount of
distance (and credit) where it lowers risk more.

## How version 3's strike selection works today

- **Model.** The delta comes from the engine's Black-Scholes pricer, with σ = VIX/100 × multiplier(VIX) × time term
  × skew term. Parameters: `ivMultiplier` 0.42 at `vixRef` 20, clipped to [0.35, 1.0]; `timeSlope` 0.35;
  `putSkew` 0.23; `callSkew` 0. There is no option chain in the raw data, so every delta and credit is a model
  value. The model credit is about 1.7× real fills (D003), which makes credit a comparison, not a forecast (D011).
- **Walls.** The call and put walls come from `market_summary.gex_data`. The engine uses them only when the
  summary is stamped on the trading date at or before the step (`gexRule`). They enter version 3 in two ways:
  - both walls are a required entry input, so without them no entry is made (`DATA_INSUFFICIENT`);
  - in scoring, `call-short-above-wall` and `put-short-below-wall` (2 points each) test the **selected** strike
    against the wall. A different strike can therefore change a score and an entry.

## Design-stage findings (entry-time values only; no outcome was read)

These were computed from version 3's 111 trades with a Python port of the engine's spread pricer. The port
matches the engine on all 19,878 trace candidates (price within 3e-12, delta within 2e-16).

| | Development calls (34) | Development puts (35) | Reference calls (15) | Reference puts (27) |
|---|---|---|---|---|
| Initial distance, points (median) | 48.1 | 53.8 | 44.4 | 58.3 |
| Initial distance, entry EM (median) | 0.65 | 0.73 | 0.60 | 0.75 |
| Short \|delta\| (range) | 0.074–0.097 | 0.081–0.100 | 0.080–0.100 | 0.079–0.100 |
| Short inside the wall (wall beyond the strike) | 14 | 19 | 6 | 1 |
| Short beyond the wall | 20 | 16 | 9 | 26 |

Entry EM = SPX × VIX/100 × √(minutes left / (252 × 390)), the unit of the price-path outcomes. Model entry
credit: median 0.64 (range 0.50–0.83).

What this shows about the three research directions:

1. **Delta-based.** The 0.10 delta is a distance rule in the pricing model's units. Measured in entry EM, it
   depends on things that come from the price calibration, not from risk:
   - side: puts sit about 12 % farther than calls (`putSkew`);
   - VIX level: the strike is farther at higher VIX (multiplier rises with VIX; development medians 0.63 vs 0.68 EM
     for calls, 0.71 vs 0.77 for puts, low vs high VIX half);
   - grid rounding: the actual |delta| runs from 0.074 to 0.100.
2. **Expected-move-based.** A short strike at a fixed multiple of entry EM, with the multiple set per side so that
   total development model credit equals version 3's (calls 0.617 EM, puts 0.714 EM), differs from version 3 by a
   single 5-point step on about half the trades and is identical on the rest. Within this data (VIX 14.6–21) an EM
   rule is the same placement plus grid noise. It is **not a candidate**: it cannot show a difference of any size
   that matters.
3. **Wall-aware, absolute.** Moving the short out to the wall whenever the wall lies beyond it would move 33
   development trades, by a median of about 1 EM. That would give up most of the credit, so it is mechanical by
   construction. With a bound of at least half the original credit, it moves **1** development trade. It is **not
   a candidate**.

So the only direction that both applies to many trades and keeps credit roughly unchanged is to use the wall to
**reallocate** a small amount of distance between trades. That is the candidate.

## Candidate rule W (wall-conditioned one-step shift)

- Compute version 3's delta strike S (unchanged).
- If the side's wall is usable at the step:
  - **inside** (the wall lies beyond S, so no wall stands between spot and the strike): the short moves **one grid
    step (5 points) farther** from spot;
  - **beyond** (the wall lies between spot and S): the short moves **one grid step closer** to spot.
- If the wall is not usable (missing or not as of the step), S is kept (fail-open).
- The long leg stays 10 points beyond the short (width unchanged).
- **Scoring is unchanged:** the wall rules keep testing the delta strike S, exactly as in version 3. Entry times,
  sides and eligibility are therefore identical to version 3, and only the traded strikes differ.

**Why this rule:**
- One step is the smallest possible change on the grid. It is a fixed constant, and nothing is searched.
- The direction follows version 3's own premise for the wall rules: a wall between spot and the short strike
  protects it (the rules award 2 points). W tests whether that premise is also worth acting on in placement.
- Credit stays roughly unchanged. Model credit relative to version 3, entry-time:
  - development calls ×1.07, puts ×0.99;
  - reference calls ×1.08, puts ×1.18 (26 of 27 reference puts are beyond the wall).

**Wall-score effects (counted, not used):** a one-step shift crosses the wall on 5 development and 1 reference
trades. A variant that re-scored with the traded strike would change those scores, and possibly the entries. It
would be a different, full-strategy experiment and is not part of E014.

## Stage A — research with entries held fixed (development first)

**Sample.** Version 3's 111 trades with their own date, time, side, entry SPX and VIX. For each trade, three
strikes:
- S, version 3's strike, which must reproduce the trade (parity);
- W's strike;
- for the null, the strikes of random reassignments (below).

**Outcomes per trade, for each strike** (the D010/D012 ports, checked against the engine on version 3's strikes):
- initial distance in points and entry EM, model short delta and model credit;
- breach of the short strike by exitBy (complete paths only);
- minimum distance in points and EM (complete paths only);
- near-strike at 60 minutes (≤ 0.5 EM; trades with a 60-minute value);
- near-strike bars to exitBy (≤ 0.25 EM);
- ITM at the close.

**Primary measure M** = breaches + near-strike-at-60 events, summed over the trades of a group. Both count events
toward the short strike, and together they give more events than breaches alone. Every count is reported with
its denominator and its exclusions.

**Mechanical null (genuine vs mechanical).**
- Within each period and side, the inside/beyond labels are randomly reassigned among the trades, keeping the
  number of +5 and −5 shifts.
- Each draw applies the same moves to different trades, so it has the same mechanics. Only the link to the wall is
  broken.
- 2,000 draws, seed 20261202. The null distribution of M gives its median and 10th percentile.

**Criteria** (development; ordered, the first matching row decides):

| Step | Result | Condition |
|---|---|---|
| 1 | INSUFFICIENT | Fewer than 12 development trades in either group (inside, beyond); or fewer than 10 version 3 events (M of S) on development |
| 2 | NOT SUPPORTED | M(W) ≥ the null median |
| 3 | SUPPORTED (development) | All of B1–B4 hold |
| 4 | INCONCLUSIVE | Otherwise |

- **B1. Genuine selection:** M(W) ≤ the null's 10th percentile.
- **B2. Not worse than version 3:** M(W) ≤ M(S), and W's total model credit ≥ 0.95 × version 3's.
- **B3. Each side:** M(W) ≤ M(S) for calls and for puts separately.
- **B4. Close:** ITM-at-close count of W ≤ version 3's.

**Reference check** (only if development is SUPPORTED; frozen rule, no recalibration):
- M(W) ≤ M(S) and M(W) below the reference null's median.
- Fewer than 6 reference trades in either group gives "development only", and nothing advances. Reference puts
  have 1 inside trade, so the reference check is expected to be "development only" for puts.
- Pass the reference check, or nothing advances.

**Binding preview** (counts only, printed before any outcome): trades per group, side and period; credit ratios;
wall crossings.

## Stage B — the candidate (E014, version 14; only if stage A passes)

- **Engine change:** a `strikeMode` setting with the value `wallShift`. Scoring still uses the delta strike; only
  the traded strike is shifted. No other setting changes.
- **E014 design:** its own short design, reviewed before implementation. Acceptance criteria for the full run on
  seen data, which is a sanity check, not a validation, are fixed now:
  1. Every entry date, time and side is identical to version 3. Strikes differ exactly as in stage A.
  2. M per trade is not higher than version 3's, in development and in the full period.
  3. Total model credit is ≥ 0.95 × version 3's.
  4. Exits may differ, because take-profit and stop-loss are priced on the new strikes. They are reported, and
     P&L is secondary (D011).

## Stage C — validation on unseen data (frozen rule, after 2026-11-24)

- **Runs:** version 3 and E014 on the same unseen dates. Entries are identical by construction, and both use the
  D005 missing-outcome rule (one matched date set per outcome).
- **Scoring date:** scored once, at the first date with ≥ 40 unseen trading days and ≥ 12 observable trades in each
  group. If that has not happened after 120 unseen trading days, the result is INSUFFICIENT and the user decides.
- **Criteria:** M(W) ≤ M(S); M(W) below the null median on the unseen trades; credit ≥ 0.95 × version 3's.
- **Result:** CONFIRMED, NOT CONFIRMED or INSUFFICIENT.

## How it is computed (no new framework)

- **Script:** one script and its tests, `scripts/d014-strike-selection.py`. It reuses the D010/D012 ports and
  adds:
  - a port of the Black-Scholes spread pricer and delta, checked on all trace candidates;
  - the shift rule and the null.
- **Checks:**
  - pricer and delta parity on the trace candidates;
  - the port reproduces version 3's strike and credit for all 111 trades;
  - horizon and measures parity;
  - no read after 2026-11-24;
  - binding counts equal the values in this design.
  If a check fails, the script exits 1 and prints no tables.
- **Preview:** `--preview` prints the binding counts only.
- **Output:** `diagnostics/D014/result-<commit>.md`, then analysis A014.

## Limitations

- **Small samples.** Development has 69 trades and perhaps 20–25 events (M). A one-step shift changes few
  outcomes, so the most likely result is INCONCLUSIVE. That would itself be informative: the placement rule would
  then matter less than the distance level.
- **Model credit only.** Credit and delta come from the calibrated model. Real quotes (collection continues) are
  needed before any credit claim.
- **Seen data.** Version 3's trades were seen in earlier analyses, and the direction of the rule follows version
  3's wall premise, which E003b and D004 examined. W's placement outcomes have not been computed.
- **Walls.** One value per day, from the summary at or before the step. Walls are a required entry input, so the
  12 D013b dates have no version 3 trades and do not enter D014. Every version 3 trade has a usable wall, so the
  fail-open branch of W is not used on this sample.

## Design calls for review

1. **The three directions** are assessed at the design stage on entry-time data. Delta and EM coincide up to one
   grid step at matched credit, and absolute wall moves are mechanical. W is the one candidate.
2. **W shifts by one grid step,** credit-neutral by construction. Scoring stays on the delta strike, so entries
   are identical. Re-scoring would be a separate, full-strategy experiment.
3. **Mechanical vs genuine** is judged against a null that applies the same shifts to randomly chosen trades, and
   against version 3 at no lower credit.
4. **M = breaches + near-strike-at-60 events** is the primary measure. Distances, deltas, credit, near-strike bars
   and ITM at the close are reported.
5. **Stage C** is scored once, after ≥ 40 unseen days and ≥ 12 observable trades per group.
