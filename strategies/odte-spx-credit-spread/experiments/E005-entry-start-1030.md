# E005 — Start entries at 10:30

- Status: run on 2026-12-01 from commit `2a038b6`; result **REJECTED** by the criteria below (A007; human decision
  pending). Design approved after two external reviews. E005 itself was approved as the next experiment by the user on
  2026-12-01 (A006).
- From: A001 (D006), R001, R002, A005 (D006 supported on price-path data), A006
- Category: ENTRY_TIMING
- Baseline: version 3 (official), run `20261201-032900-a25a579d` (clean, commit `55d93eb`)
- Candidate: version 4 = version 3 with `entryStart` "10:30" instead of "10:00". Nothing else changes: rules,
  weights, threshold, `entryEnd`, `exitBy`, strikes, exits, pricing, VIX validation.

The question is entry quality: does waiting until 10:30 lead to entries that SPX threatens less afterwards? It is
not whether the simulated P&L improves (A006, D011: simulated P&L depends on unmeasured mark errors).

## Hypothesis

Entries at 10:00 come at the end of the opening range, when the direction of the day is least settled. A005
found that, at the same initial distance to the short strike (median 0.69 EM), 10:00 entries were closer to it
60 minutes later (median 0.70 EM) than 10:05–10:55 entries (0.84 EM). That ordering is pricing-independent.
(E004's C5, which held in 13 of 16 pricing cells, concerns simulated expectancy, not price paths.) If timing is the
cause, starting at 10:30 should give entries with more room after entry,
without simply trading much less.

## What changes mechanically

`maxEntriesPerDay` is 1 and the day starts flat, so:

- A day whose version 3 entry was at 10:30 or later is replayed identically from 10:30 (the evaluation at each step
  only depends on the data and on the state, which is flat until that entry). Version 3 has 25 such trades; they
  must be identical in the candidate. This is a correctness check of the run, not a result.
- A day whose version 3 entry was before 10:30 (86 trades, 50 of them in the development period) either gets a
  later entry, possibly on the other side, or no trade.
- A day without a version 3 trade gets no new trade: its evaluations from 10:30 on are the same as in version 3,
  and none of them opened. A candidate trade on such a day invalidates the comparison (checked by the script).

So the experiment is about the 86 days with an early version 3 entry. This is the matched set.

## Outcomes

Price-path outcomes are primary and are taken from the full-horizon fields that version 3 already records, so no
code change is needed. P&L is secondary.

| Group | Metric |
|---|---|
| Fixed-horizon risk (primary) | `distanceAt30mEm`, `distanceAt60mEm`, `distanceAt120mEm` (signed); near-strike exposure at 60 minutes = share of trades with `distanceAt60mEm` ≤ 0.5 among trades where it is observed; the same distances in points (`× entryEmPts`); observed / total coverage for every horizon |
| Close | share of trades in the money at the close (`closeOtm` false); `closeDistanceEm` |
| Full horizon (secondary, biased) | `horizonBreached`, `horizonMaeEm`, `horizonMinDistanceEm`, `nearShortBarCount`. A later entry has a shorter horizon to 15:45, which favours the candidate; reported, never used alone |
| Trade frequency | trades, days with a trade, days without, per period; entries by time; side changes |
| Initial strike distance | (short − SPX) for calls, (SPX − short) for puts at entry, in points and in entry EM; short delta |
| Simulated P&L (secondary) | net, expectancy, profit factor, max drawdown, stops; under the four symmetric pricing cells (a = b ∈ {0.6, 0.8, 1.0, 1.2}) because of D011. Never an acceptance criterion |

### Matched-day comparison

For each of the 86 matched days, pair the version 3 trade with the candidate's outcome on the same day:

- candidate trade on the same side, on the other side, or no trade (counted);
- for days where both trade: the paired difference candidate − version 3 of the 30-, 60- and 120-minute distances,
  in EM and in points, and of close in the money; reported as the median difference and as the count of days
  where the candidate is better, worse or tied. Each horizon uses only complete pairs (both values observed); the
  number of complete pairs is reported.

Day-level counts are the unit of evidence: one trade per day, so trades and days coincide.

## Data periods

Decisions use the development period (04-01 to 08-31: 95 valid days, 69 version 3 trades, 50 before 10:30). The
reference period (09-01 to 11-24: 51 days, 42 trades, 36 before 10:30) is reported but was examined in A001 and
cannot confirm. The best E005 can reach on this data is PENDING_VALIDATION; validation needs data after
2026-11-24.

Development-period baseline (version 3, 69 trades): median distance at 30 / 60 / 120 minutes 0.722 / 0.699 /
0.694 EM; 13 of 69 trades within 0.5 EM at 60 minutes (all 69 observed); 5 of 69 in the money at the close;
67 of 69 trades have a 120-minute distance; median initial distance 0.693 EM (51.9 points). Reference period:
3 of 42 within 0.5 EM at 60 minutes. The script takes all baselines from the control run, not from these rounded
figures.

**Missing observations.** A fixed horizon past `exitBy` (15:45) is null, so an entry after 14:45 has no 60-minute
distance. A missing value is never counted as safe: rates use observed values only, pairs use complete pairs only,
and coverage (observed / total) is reported for every horizon and run.

## Acceptance criteria (fixed before the run; development period)

The candidate is **PENDING_VALIDATION** if all of the following hold, else **REJECTED** if criterion 1 or 2 fails in
the wrong direction, else **INCONCLUSIVE**. Before that, missing data can force the verdict: it is **INCONCLUSIVE**
if, in the development period, fewer than 90 % of either run's trades have a 60-minute distance, or there are
fewer than 25 complete 60-minute pairs.

All rates are compared as exact fractions of counts (k₁ / n₁ against k₀ / n₀ by cross-multiplication), never as
rounded percentages; rounding is for display only.

1. **Less near-strike exposure at 60 minutes:** the candidate's near-strike rate (observed trades with
   `distanceAt60mEm` ≤ 0.5) is strictly lower than the control's (13 / 69 in development). Equal is not a pass.
2. **Matched days, EM and points:** among complete 60-minute pairs, the candidate's `distanceAt60mEm` is larger on
   more days than it is smaller (ties excluded) and the median paired EM difference is > 0, **and** the median
   paired difference in points (distance × the trade's own `entryEmPts`) is > 0. The point condition makes sure
   the gain is more room in SPX points, not only a smaller EM denominator at the later entry.
3. **No worse at the close:** the candidate's in-the-money-at-close rate is not higher than the control's
   (5 / 69 in development); equal passes.
4. **Trade frequency:** the candidate keeps at least 70 % of version 3's development trades (≥ 49 of 69). Fewer
   trades would mean the gain comes from trading less, which this test does not ask about.
5. **Initial distance not bought by placement:** the median initial distance in EM is within ±0.05 EM of version
   3's (0.693). Strikes are chosen by delta, so this should hold; if it fails, the result reflects strike
   placement rather than timing.

Rejection is "wrong direction": criterion 1 with a strictly higher near-strike rate than the control, or criterion
2 with more worse days than better ones in EM. A tie in criterion 1 is neither a pass nor a rejection.

**Reference period.** It is reported with the same tables and uses the same "wrong direction" rule. A development
PENDING_VALIDATION is downgraded to INCONCLUSIVE if, in the reference period, the candidate's near-strike rate is
strictly higher than the reference control's (3 / 42), or the candidate's 60-minute EM distance is worse on more
complete pairs than it is better. A negative median paired difference in points alone is reported but does not
downgrade the verdict.

Simulated P&L is not a criterion. A candidate that passes on price paths and loses simulated money is still
PENDING_VALIDATION, with the P&L reported under the four pricing cells.

## Run

1. A clean commit with the candidate config (`experiments/E005/odte-spx-credit-spread-v4.json`: the version 3
   config with `version` 4 and `entryStart` "10:30") and the comparison script.
   The run procedure requires `git status --porcelain` to be empty (untracked files included) before the build,
   and the result file records it: `engineDirty` comes from the build plugin, which ignores untracked files.
2. From that commit, eight runs, each strategy/cell combination exactly once: the version 3 config (control, trace
   on, compared with the archived version 3 run, must PASS) and the candidate (trace on) at identity pricing, and
   both under the symmetric pricing cells a = b ∈ {0.6, 0.8, 1.2} (trace off, six runs).
3. A script in `scripts/` (reusable for E009): checks the runs (same commit, clean, same data and pricing hash,
   strategy configs differ only in `version`, `entryStart` and, for the pricing cells, `trace`/`priceScenario`),
   requires each strategy/cell combination exactly once, asserts that every candidate config has `entryStart`
   "10:30" (and the control "10:00") and that every candidate trade opens at or after 10:30, checks that the 25
   version 3 trades at 10:30 or later are
   identical in the candidate and that the candidate has no trade on a version 3 no-trade date, and builds the
   tables and the criteria verdicts for both periods.

## Tests

- The script: the identity check on post-10:30 days fails if one of those trades differs; a candidate trade on a
  version 3 no-trade date fails; a missing or duplicated strategy/cell run fails; matched-day pairing (same side,
  other side, no trade); complete pairs only; paired differences in EM and points and better/worse/tie counts;
  exact-fraction comparisons; the missing-data INCONCLUSIVE rule (coverage < 90 %, < 25 pairs); each criterion and
  the PENDING_VALIDATION / REJECTED / INCONCLUSIVE rule, including the reference-period downgrade; configuration
  checks.
- Entry time: a candidate config with `entryStart` other than "10:30", or a candidate trade before 10:30, fails.
- Reference period: a development pass is downgraded to INCONCLUSIVE by a strictly higher reference near-strike
  rate or by more worse than better reference 60-minute EM pairs; a mixed result where only the reference median
  paired point difference is negative stays PENDING_VALIDATION (and is reported).
- An identical-outcomes case (candidate = control): criterion 1 ties (neither pass nor reject), criterion 3 passes,
  and the development verdict is INCONCLUSIVE.
- No Java change is planned. If one turns out to be needed, it gets its own tests and the control run proves
  version 3 is unchanged.

## Limitations

- 50 development days are affected; the result is exploratory even if every criterion passes.
- Fixed-horizon distances use the entry's EM, which is about 4 % smaller at 10:30 than at 10:00, so EM distances
  slightly favour later entries; the point distances are reported next to them.
- `entryStart` 10:30 also moves the earliest strike selection; the effect on initial distance is checked
  (criterion 5), not removed.
- The candle time convention is unconfirmed (A005); it affects both runs the same way.
- E005 and E009 are separate candidates from version 3 and are not combined automatically (A006).

## Design review (2026-12-01)

An external model reviewed the first draft; it verified 86 early-entry days (50 in development) and 25 trades at
or after 10:30. All findings were checked and accepted:

| Finding | Response |
|---|---|
| P1: missing fixed-horizon values (entries after 14:45; 2 development trades already lack the 120-minute value) could count as safe | Accepted. Rates over observed values, complete pairs, coverage reported; INCONCLUSIVE below 90 % coverage or 25 pairs |
| P1: rounded thresholds (18.8 %, 7.2 %) would reject an exact tie (13/69 = 18.84 %, 5/69 = 7.25 %) | Accepted. Exact count comparisons against the control per period; identical-outcomes test added |
| P2: the EM criteria can pass with no gain in points (a smaller entry EM alone raises EM distance) | Accepted. Criterion 2 also requires a positive median paired difference in points |
| P2: the run matrix is eight runs, and a candidate trade on a v3 no-trade date must invalidate the run | Accepted. Eight runs, each once; the no-trade-date invariant is checked |
| Wording: E004's 13 of 16 concerns simulated expectancy, the 60-minute ordering comes from A005 | Accepted; hypothesis corrected |

Second review (2026-12-01), "ready to implement", with two points to settle in the script; both accepted:

| Finding | Response |
|---|---|
| Reference-period verdict was open | Same wrong-direction rule: downgrade on a strictly higher reference near-strike rate or more worse than better 60-minute EM pairs; a negative point median alone is reported only. Test for the mixed case |
| Entry time was not validated (a 10:25 config could pass) | The script asserts `entryStart` "10:30" in every candidate config and every candidate trade at or after 10:30 |

## Result

Eight runs from clean commit `2a038b6` (`git status --porcelain` empty before and after the build); all script
checks PASS; the v3 run reproduces the official version 3 run. Tables:
[E005/result-2a038b6.md](E005/result-2a038b6.md).

| Criterion (development) | Result |
|---|---|
| 1 near-strike at 60 minutes | wrong direction: 15/67 vs 13/69 |
| 2 matched days, EM and points | wrong direction: 21 better, 27 worse; median −0.034 EM, −5.0 points |
| 3 in the money at the close | pass: 2/67 vs 5/69 |
| 4 trade frequency | pass: 67 of 69 |
| 5 initial distance | pass: 0.693 vs 0.693 EM |

Reference period: criteria 1 and 2 also in the wrong direction (10/39 vs 3/42; 10 better, 23 worse). Verdict:
**REJECTED**. Simulated P&L is worse in all eight period/pricing comparisons (secondary). Interpretation: A007.
