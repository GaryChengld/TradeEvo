# D014 — Short-strike selection: research and candidate design

- Status: **Stage A APPROVED FOR IMPLEMENTATION** (user, 2026-12-02, revision 1 after the re-review: v3's wall
  grouping kept, ties beyond, no spot boundary). Two clarifications were added before the first score: the
  reference gate also covers S's reference parity, and the wording of points vs credit. Stages B and C go to E014's
  own design review. Not executed.
- Baseline (2026-12-02): the v3 diagnostic baseline `20261202-184054-98cce0f1` (D015). Stage A's breach outcomes use
  the corrected horizon window (the bars that start at or after entry) through the D010 port at commit `1335c26`.
  The design-stage findings below use entry-time values only, so they are the same on either run.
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
out is **mechanical** and is not accepted as evidence. A **genuine** improvement places the same total shift in
points where it lowers risk more than a random placement does:
- the null keeps, in each period and side, the same number of +5 and −5 point moves (B1);
- W must also keep at least 95 % of version 3's total model credit (B2).

Credit is a floor, not something matched.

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
| **inside** (v3 wall rule FALSE: CALL S < callWall, PUT S > putWall) | 14 | 19 | 6 | 1 |
| **beyond** (v3 wall rule TRUE: CALL S ≥ callWall, PUT S ≤ putWall) | 20 | 16 | 9 | 26 |
| of which the wall is on the far side of spot (CALL wall < SPX, PUT wall > SPX) | 5 | 4 | 5 | 10 |
| of which S equals the wall (a tie, counted as beyond) | 3 | 1 | 0 | 1 |

Combined over both sides: development inside 33, beyond 36; reference inside 7, beyond 35. These counts are the
same on the official run and on the D015 baseline, because they use entry-time values only.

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
- **The groups are version 3's own wall comparison,** exactly as `Evaluator` computes `callShortAboveWall` and
  `putShortBelowWall` for S. If the side's wall is usable at the step:
  - **beyond** (the v3 wall rule is TRUE: CALL S ≥ callWall, PUT S ≤ putWall; equality counts here): the short moves
    **one grid step (5 points) closer** to spot;
  - **inside** (the v3 wall rule is FALSE: CALL S < callWall, PUT S > putWall): the short moves **one grid step
    farther** from spot.
- If the wall is not usable (missing or not as of the step), S is kept (fail-open).
- **No spot boundary.** "beyond" includes trades whose wall is on the far side of spot (CALL wall < SPX, PUT wall >
  SPX): 9 development and 15 reference trades. For these, no wall stands between spot and the strike, yet v3 still
  awards the wall points. They are counted separately in the preview and the results, and are not a separate group.
- The long leg stays 10 points beyond the short (width unchanged).
- **Scoring is unchanged:** the wall rules keep testing the delta strike S, exactly as in version 3. Entry times,
  sides and eligibility are therefore identical to version 3, and only the traded strikes differ.

**Why this rule:**
- One step is the smallest possible change on the grid. It is a fixed constant, and nothing is searched.
- **What W tests.** Version 3's wall rule, as the engine evaluates it, rewards a short at or beyond the wall (2
  points). W asks whether that same classification is also worth acting on in placement. It is not a test of a
  geometric "wall between spot and strike" rule.
  - That rule would need a spot boundary, which gives a third group and different traded strikes on this sample.
  - It would be a different candidate and is not tested here.
  - Keeping v3's inequality keeps the placement rule and the score on one definition.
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

**Primary measure M** = (number of breaches) + (number of near-strike-at-60 events), summed over the trades of a
group.
- **Double counting is intended.** A trade that breaches and is also near the strike at 60 minutes contributes 2.
- **One observable set per component.** Both components have a fixed set of trades, the same for S, W and every
  null draw:
  - breach: the trades with `horizonComplete` true;
  - near-60: the trades with a 60-minute value.

  Neither set depends on the strike, because the candles and the 60-minute bar are the same for any strike. A trade
  outside a set contributes 0 to that component under every strike.
- Every count is reported with its denominator and its exclusions.

**Mechanical null (genuine vs mechanical).**
- Within each period and side, the inside/beyond labels are randomly reassigned among the trades, keeping the
  number of +5 and −5 shifts.
- Each draw applies the same moves to different trades. It therefore controls the **total shift in points**, not the
  credit: a 5-point move changes the model credit by a different amount on each trade.
- So the claim tested is: **at the same total shift in points, W has fewer risk events than a random assignment,
  and keeps the credit floor (B2).** It is not a claim that W is better at equal credit. That would need a
  credit-matching method fixed in advance, which this design does not include.
- The null's total model credit is reported (its median, 10th and 90th percentiles) beside W's and S's.
- 2,000 draws, seed 20261202.
- **Lower-tail share, ties included:** p = (1 + number of draws with M_null ≤ M(W)) / 2001. M is an integer, so
  ties are common, and p counts every draw that did as well as W.

**Criteria** (development; ordered, the first matching row decides). The groups combine both sides.

| Step | Result | Condition |
|---|---|---|
| 1 | INSUFFICIENT | Fewer than 12 development trades in either combined group (inside, beyond); or fewer than 10 version 3 events (M of S) on development |
| 2 | NOT SUPPORTED | p > 0.5 (W is not in the better half of the null, ties included) |
| 3 | SUPPORTED (development) | All of B1–B4 hold |
| 4 | INCONCLUSIVE | Otherwise |

- **B1. Genuine selection:** p ≤ 0.10.
- **B2. Not worse than version 3:** M(W) ≤ M(S), and W's total model credit ≥ 0.95 × version 3's.
- **B3. Each side:** M(W) ≤ M(S) for calls and for puts separately.
- **B4. Close:** ITM-at-close count of W ≤ version 3's.

**Reference check.** It runs only if development is SUPPORTED **and** the reference threshold below is met, with the
frozen rule and no recalibration. Only then are any reference outcomes computed:
- W's and the null's reference results;
- the parity check of S's reference outcomes (breach, 60-minute distance, close) against the engine's trades.

Before that, the preview and the checks use reference entry data only: groups, quotes and credit.
- **One W, both sides together.** The threshold is at least 6 reference trades in each combined group (inside,
  beyond). On this sample that is 7 and 35, so it passes.
- **Per side:** CALL 6/9, PUT 1/26. The per-side results are reported as descriptive evidence only. PUT's single
  inside trade is not a reason to stop.
- **Pass:** M(W) ≤ M(S) and p_ref ≤ 0.5 (the same tie-inclusive share, on the reference null).
- **Returns:** PASS, FAIL, or "development only" (when a combined group has fewer than 6 trades). Only PASS
  advances.

**Binding preview** (counts only, printed before any outcome):
- trades per group, side and period;
- the far-side and tie counts;
- whether the reference threshold of 6 per combined group is met (yes/no);
- credit ratios and the null's credit spread;
- wall crossings;
- W tradability: every W credit minus slippage > 0. On this sample the smallest is 0.238, so all are tradable.

## Stage B — the candidate (E014, version 14; only if stage A passes)

Stages B and C are outlined here. Their details belong to E014's own design review. Two points are fixed now:
- **Entry comparison.** Both modes of `compare-diagnostic-runs.py` reject the strike and fill differences E014 is
  meant to have. E014 therefore needs its own check of the entry set: every entry date, time and side, and the
  expected W strike of each one.
- **Stage C entry set.** Before stage C is scored, it must check that the E014 and version 3 entry sets are the
  same. The verdict for a mismatch is fixed in E014's design before any unseen data is read. On unseen data a W can
  still be untradable (price − slippage ≤ 0).

- **Engine change:** a `strikeMode` setting with the value `wallShift`. Scoring still uses the delta strike; only
  the traded strike is shifted. No other setting changes.
- **E014 design:** its own short design, reviewed before implementation. Acceptance criteria for the full run on
  seen data, which is a sanity check, not a validation, are fixed now:
  1. Every entry date, time and side is identical to version 3. Strikes differ exactly as in stage A.
     - The entry check of `Evaluator` (candidate price − slippage > 0, line 127) is applied to the traded W
       candidate, not to S.
     - A replay compares the E014 entries step by step with version 3's (`compare-diagnostic-runs.py`).
     - **Untradable W.** A step where W's price − slippage ≤ 0 is listed separately. The rule is fixed now: such a
       step is **not** entered under W. It must not keep S's quote to stay "identical". The E014 run then has a
       different entry set, so criterion 1 fails and E014 is not accepted in that form. Stage A's preview shows that
       no version 3 trade is in this case today (smallest W credit − slippage 0.238).
  2. M per trade is not higher than version 3's, in development and in the full period.
  3. Total model credit is ≥ 0.95 × version 3's.
  4. Exits may differ, because take-profit and stop-loss are priced on the new strikes. They are reported, and
     P&L is secondary (D011).

## Stage C — validation on unseen data (frozen rule, after 2026-11-24)

- **Runs:** version 3 and E014 on the same unseen dates. Entries are identical by construction, and both use the
  D005 missing-outcome rule (one matched date set per outcome).
- **Observable trade:** a trade in both component sets, that is, with a complete horizon **and** a 60-minute value.
  Only observable trades count toward the stopping rule. M is still computed on each component's own set, as in
  stage A.
- **Scoring date:** scored once, at the first date with ≥ 40 unseen trading days and ≥ 12 observable trades in each
  combined group (inside, beyond).
  - If that has not happened after 120 unseen trading days, the result is INSUFFICIENT and the user decides.
  - If at the scoring date a required denominator is empty (a component set without trades, or a null without
    defined draws), the result is INSUFFICIENT. No outcome is computed after it.
- **Criteria:** M(W) ≤ M(S); p ≤ 0.5 on the unseen trades (the same tie-inclusive share); credit ≥ 0.95 × version
  3's.
- **Result:** CONFIRMED, NOT CONFIRMED or INSUFFICIENT.

## How it is computed (no new framework)

- **Script:** one script and its tests, `scripts/d014-strike-selection.py`. It reuses the D010/D012 ports and
  adds:
  - a port of the Black-Scholes spread pricer and delta, checked on all trace candidates;
  - the shift rule and the null.
- **Checks:**
  - pricer and delta parity on the trace candidates;
  - the port reproduces version 3's strike and credit for all 111 trades;
  - horizon and measures parity of S: on development trades in the main run; on reference trades only when the
    reference check is reached (development SUPPORTED and the combined threshold met);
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
2. **W shifts by one grid step.**
   - The groups are version 3's own wall comparison (≥ / ≤, ties beyond), with no spot boundary.
   - Far-side walls are counted, not separated.
   - Scoring stays on the delta strike, so entries are identical. Re-scoring would be a separate, full-strategy
     experiment.
3. **Mechanical vs genuine** is judged against a null that applies the same shifts to randomly chosen trades.
   - The claim is about the same total shift in points, with a credit floor. It is not about equal credit.
   - B1 uses the tie-inclusive lower-tail share p ≤ 0.10.
4. **M = breaches + near-strike-at-60 events.**
   - A trade can count twice.
   - Each component has one strike-independent observable set.
   - Distances, deltas, credit, near-strike bars and ITM at the close are reported.
5. **The reference check** tests one W, with both sides together (≥ 6 per combined group). Per-side results are
   descriptive.
6. **Stage B** applies the tradability check to W. An untradable W is not entered, and that fails criterion 1.
7. **Stage C** is scored once.
   - Scoring needs ≥ 40 unseen days and ≥ 12 observable trades (both components) per combined group.
   - An empty required denominator gives INSUFFICIENT.

## Strategy review (2026-12-02) — findings and changes

The reviewer confirmed the references to the new baseline and to D015's corrected window. They checked the 111
trades' groups on entry data and found the same counts as this design.

| # | Finding | Verified | Change |
|---|---|---|---|
| 1 | The groups (v3's ≥ / ≤) do not match "a wall between spot and strike": 9 development and 15 reference trades have the wall on the far side of spot; 5 ties are unassigned | Yes (entry-time recount: far side 5+4 and 5+10; ties 3+1+0+1) | Chosen: v3's own inequality, ties beyond, no spot boundary; far-side and tie counts reported; the explanation rewritten. The spot-bounded rule is a different candidate |
| 2 | The null fixes points, not credit; a discrete percentile with ties overstates B1 | Yes | The claim is limited to equal shift points with a credit floor; the null credit distribution is reported; B1 and the other null tests use p = (1 + #{M_null ≤ M(W)}) / 2001 |
| 3 | The reference threshold of 6 can be read per side or combined | Yes (combined 7 / 35; per side CALL 6/9, PUT 1/26) | Frozen: one W, both sides combined; per-side results descriptive; the preview prints whether the threshold is met; reference results only after development SUPPORTED |
| 4 | Scoring on S does not guarantee identical entries: `Evaluator.java:127` requires price − slippage > 0 | Yes (slippage 0.05; smallest W credit − slippage 0.238 on this sample) | Stage B checks tradability on W and replays the entries; an untradable W is listed and not entered, which fails criterion 1 |
| 5 | M's missing handling and Stage C's counting need executable rules | Yes | Double counting stated; one strike-independent observable set per component for S, W and the null; Stage C observable = both components; an empty denominator gives INSUFFICIENT |

## Re-review (2026-12-02) — decision and clarifications

- Kept: version 3's wall grouping, with ties counted as beyond and no spot boundary. Far-side walls and ties stay
  counted separately. Stage A is approved for an implementation plan, with no further strategy review.
- **Clarification 1.** The reference gate (development SUPPORTED and at least 6 per combined group) also governs S's
  reference parity check (breach, 60-minute distance, close). Before the gate, only reference entry data is used.
- **Clarification 2.** The Question section now matches B1 and B2: the null keeps the ± 5-point move counts per
  period and side, and W must keep at least 95 % of version 3's total model credit.
- Stages B and C are left to E014's design review. The entry-set check (the comparison modes reject the intended
  strike differences) and stage C's entry-set verdict are noted under Stage B.
