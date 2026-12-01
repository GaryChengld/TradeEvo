# E003 — Positive-gamma and wall rule ablation

- Status: run on 2026-12-01 from commit `ab01492`; both candidates **REJECTED** by the criteria below (A009); rejection
  accepted by the user (2026-12-01). Design revised after the strategy review of the same day (see "Design review"). Ordered first among the
  remaining entry-side work by the user's decision on A008 (2026-12-01).
- From: A001 candidate C003, D004; A004, A006 (C7a, C7e, C7f); A008; user decision on A008
- Category: RULE_WEIGHT
- Baseline: version 3 (official), run `20261201-032900-a25a579d` (clean, commit `55d93eb`)
- Candidates: two, each branching independently from version 3, evaluated separately, never combined with each
  other or with any earlier candidate (user, 2026-12-01: gamma and walls are not removed together):

| Candidate | Config version | Change (the only one) | Rules that stop scoring |
|---|---|---|---|
| 3a | 7 | `points.positive-gamma` 1 → 0 | `positive-gamma` (both sides) |
| 3b | 8 | `points.call-short-above-wall` 2 → 0 and `points.put-short-below-wall` 2 → 0 | `call-short-above-wall`, `put-short-below-wall` |

Everything else is version 3: `scoreThreshold` 5 (kept, user), every other weight, the rules themselves, side
selection and ties, delta, width and strike selection, entry window, exits, pricing, VIX validation, the data
requirements for entry, `maxEntriesPerDay`. Version numbers 7 and 8 are the next free ones; the "v7"/"v8" in the
index rows of E007/E008 were placeholders and those experiments will take the next free numbers when designed.

**Ablation by weight 0, not by deleting the rule.** A rule with weight 0 is still evaluated, so the trace and
`ruleStats` keep showing when it would have been TRUE, and the scores change by exactly its points. No engine change
is needed: weight 0 is already a valid integer weight. (Checked: the scorer adds `points` per matched rule; a
`points` entry is required for every SCORE rule, so the rule cannot simply be left out of `points`.)

## Hypotheses

From A001 (C003) and the subgroup readings since (A004, A006): positive gamma may carry no useful information or
add riskier entries (gamma TRUE looked worse in both periods, SENSITIVE to pricing), while the wall rules looked
useful in development and reversed in the reference period (D004). Both are hypotheses to test, not expectations:

- **3a:** the trades that version 3 opens only because of the positive-gamma point are riskier than the rest, so
  removing the point improves entry quality.
- **3b:** the trades that version 3 opens only because of a wall point are riskier than the rest (if the wall rules
  carry no useful information), or safer (if they do).

The question is the rule's information, judged on underlying price paths. P&L is not a criterion (A006, D011).

## How a weight of 0 changes entries

Version 3 opens at its first eligible step (score ≥ 5 on one side, no tie, data valid, valid price) and then never
again that day. Strikes are chosen by delta at the step, independent of the score, so at a given step the candidate
has the same strikes as version 3; only *which step* opens, and on which side, can change.

- **3a (both sides lose 1 point when gamma is TRUE).** The difference between the two scores never changes, so no
  step changes side and no tie appears or disappears; a step can only fall below the threshold. The candidate's
  eligible steps are a subset of version 3's: each day keeps the same trade, opens later (possibly on the other side,
  because a later step may favour it), or has no trade. No trade can be added and none can be earlier.
- **3b (each side loses 2 points when its own wall rule is TRUE).** The two wall rules are subtracted
  independently: both can be TRUE at the same step (the reviewer found 190 such valid steps at or before 3b's first
  entry of a day), and then both scores drop by 2. When only one is TRUE the scores change asymmetrically: a step can
  fall below the threshold, change side (call 6 vs put 5 becomes call 4 vs put 5), or stop being tied (7 vs 7
  becomes 5 vs 7). So 3b can also open earlier than version 3, change side at the same step, or trade on a version 3
  no-trade day.

**Data requirement unchanged.** Version 3 requires valid walls for any entry (`DATA_INSUFFICIENT: walls=MISSING`;
walls are missing all day on 11 days). 3b keeps this requirement, so it tests the wall rules' *scoring* only, on
the same tradable days. Dropping the requirement would add trades on days without GEX data (and without gamma),
mixing data availability into the test; it would be a separate experiment if ever wanted. **Review point.**

### Pre-run binding count (signals only, no outcomes)

Lesson from E009: count how often a change binds before reading its outcome. Replaying the version 3 official trace
with the candidate weights (the replay reproduces all 111 version 3 trades exactly with the version 3 weights) gives
the expected entries. Only entry dates, times and sides were counted; no price-path or P&L outcome was looked at.

| | Development: v3 69 trades | Reference: v3 42 trades |
|---|---|---|
| 3a | 39 trades: 28 identical, 11 later (4 on the other side), 30 removed, 0 added, 0 earlier | 37: 34 identical, 3 later (1 other side), 5 removed |
| 3b | 55 trades: 35 identical, 20 later (9 on the other side), 14 removed, 0 added, 0 earlier | 21: 7 identical, 14 later (10 other side), 21 removed |

So, unlike E009, both changes bind strongly. With the threshold fixed at 5, each candidate mainly **removes**
trades: 3a removes 43 % of development trades, 3b 20 % (and half of the reference trades). The core of the test is
therefore whether the removed trades were riskier than the kept ones, and whether the candidate's remaining trades
are safer per trade, not whether it trades less. These counts are an estimate; the runs are authoritative, and the
script checks that each run's entries equal this replay exactly (Checks).

## Outcomes

Price-path outcomes are primary; simulated P&L is secondary and never a criterion. The E009 method and day
classification are reused.

| Group | Metric |
|---|---|
| Fixed-horizon risk (primary) | signed distance to the short strike at 30, 60, 120 minutes in EM and points; near-strike exposure at 60 minutes (`distanceAt60mEm` ≤ 0.5 among observed trades); coverage per horizon |
| Close | in the money at the close; close distance |
| Full horizon (secondary) | breach, MAE, MFE, minimum distance, near-short bars |
| Frequency | trades and days with a trade by period; entries by time; near-strike trades per valid day next to the per-trade rate |
| Direction and strikes | call / put counts; side changes on matched days; initial distance (points and entry EM); short delta |
| Rule binding | for every removed or changed trade, the version 3 entry step's scores and whether the ablated rule was TRUE there |
| Simulated P&L (secondary) | net, expectancy per trade and per valid day, profit factor, max drawdown, stops; under a = b ∈ {0.6, 0.8, 1.0, 1.2} |

### Day classification

Every valid day is classified from the runs' day summaries (`details.days`), and all arms must have the same valid
dates: **identical** (same date, time, side, strikes), **changed** (both trade, different time or side), **removed**
(version 3 only), **added** (candidate only; must be 0 for 3a), **no trade**. Matched = identical + changed.

- **Removed vs kept (the mechanism).** The removed trades' version 3 outcomes are compared with those of the version
  3 trades the candidate keeps identically: near-strike rate at 60 minutes, in the money at the close, median
  60-minute distance in EM. If the ablated rule added riskier trades, the removed group is worse than the kept group.
- **Changed trades.** Paired differences candidate − version 3 at 30, 60, 120 minutes and at the close, in EM and
  points, with better / worse / tie counts and medians (complete pairs only), entry delay and side change.
- **Added trades (3b).** Reported with their own outcomes; none are expected from the binding count.
- **Candidate as a whole.** Near-strike and in-the-money rates per trade over all its trades, against version 3.

## Data periods

Decisions use the development period (04-01 to 08-31; version 3: 95 valid days, 69 trades). The reference period
(09-01 to 11-24) is reported and can downgrade but not confirm. A001 (C003) requires the direction to agree in both
periods, so a development pass needs positive agreement in the reference period, not merely the absence of a
reversal (verdict step 6). The best outcome on this data is PENDING_VALIDATION; data after
2026-11-24 stays reserved for validation.

## Acceptance criteria (fixed before the run; each candidate separately; development period)

Rates are compared as exact fractions (cross-multiplication); missing fixed-horizon values are never counted as safe.
Version 3 development references: near-strike 13/69, in the money at the close 5/69, median initial distance
0.693 EM.

1. **Safer per trade:** the candidate's near-strike rate at 60 minutes is strictly lower than version 3's (13/69).
   Equal is neither a pass nor a rejection.
2. **The removed trades were the riskier ones:** among the version 3 trades, the near-strike rate of the removed
   trades is strictly higher than that of the identical (kept) trades, and their median 60-minute EM distance is
   lower. Needs at least 5 removed trades with a 60-minute distance; otherwise INCONCLUSIVE.
3. **Changed trades no worse:** among complete 60-minute pairs of changed trades, worse in EM no more often than
   better (ties excluded). With fewer than 5 such pairs it is reported only and does not block.
4. **No worse at the close:** in-the-money-at-close rate not higher than version 3's (5/69); equal passes.
5. **Trade frequency:** at least 50 % of version 3's development trades (≥ 35 of 69). A weight-0 ablation with the
   threshold fixed is expected to remove trades; below half, the candidate is a different, much sparser strategy
   and the sample is too small to judge. A lower trade count is never itself an improvement. *Disclosure: this
   floor was set after the binding count above (3a about 39, 3b about 55), which used signals only.*
6. **Initial distance:** median initial distance within ±0.05 EM of version 3's (0.693). Strike selection is
   unchanged; this guards against the change working through different strike distance.

**Verdict per candidate, in this order** (the first step that applies decides; each is a script fixture):

1. **Coverage:** INCONCLUSIVE if, in development, fewer than 90 % of either run's trades have a 60-minute distance.
2. **Testability:** INCONCLUSIVE if, in development, fewer than 5 removed trades have a 60-minute distance
   (criterion 2 not testable).
3. **Rejection:** REJECTED if criterion 1 is strictly worse (candidate near-strike rate strictly higher than 13/69),
   or the removed trades are strictly safer than the identical ones (near-strike rate of removed strictly lower).
4. **Acceptance in development:** criteria 1–6 all hold; otherwise INCONCLUSIVE.
5. **Reference safety:** a development pass becomes INCONCLUSIVE if the candidate's reference near-strike rate is
   strictly higher than version 3's (3/42).
6. **Reference agreement (A001):** a development pass becomes INCONCLUSIVE unless criterion 2 holds in the
   reference period as well, strictly: at least 5 removed reference trades with a 60-minute distance, their
   near-strike rate strictly higher than the identical reference trades', and their median 60-minute EM distance
   lower. A tie (for example 0 near-strike trades in both groups), a reversal, or too few removed trades all give
   INCONCLUSIVE. Otherwise PENDING_VALIDATION.

So steps 1–2 take precedence over rejection, and reference results never upgrade. Consequence, accepted before the
run: 3a has about 5 removed reference trades and version 3's reference near-strike rate is 3/42, so 3a can reach
PENDING_VALIDATION only if those few removed trades show the development direction strictly.

**Source of the evidence** (reported for every verdict, not only REJECTED):

- **Removed trades:** criterion 2's direction (removed riskier, safer, or no difference than the identical ones).
- **Replacement trades:** the changed (and, for 3b, added) trades. Their near-strike count against version 3's on
  the same changed days, and the changed 60-minute pairs, better against worse.
- The candidate-wide near-strike difference from version 3 splits into these two parts, since identical trades are
  the same in both arms. Each REJECTED or INCONCLUSIVE verdict says whether the evidence came from the removed trades,
  the replacement trades, or both.

**Reading the verdicts.** PENDING_VALIDATION: the rule's points admitted riskier entries, and removing them improved
the remaining entries in both periods. Removing them is a candidate for validation, at the cost of fewer trades,
which the user weighs. REJECTED establishes only **"keep the version 3 weight at threshold 5"**. It does not
establish that the rule carries useful information: a rejection can come from replacement trades (later or
other-side entries that fare worse) even when the removed trades were riskier. The evidence source above says which,
and that decides what to test next. INCONCLUSIVE: no clear answer on this data; version 3 is unchanged. Neither the
threshold nor any weight is re-tuned within E003 (the threshold stays 5). Compensating for the lost trades, if ever
wanted, is a separate experiment with its own design.

## Checks (the run is invalid if any fails)

- Control (version 3 config) reproduces the archived version 3 run (compare script PASS).
- All runs from one clean commit (`git status --porcelain` empty before and after the build), same data and pricing
  hash; strategy configs differ from version 3 only in `version`, the zeroed weights, `trace` and `priceScenario`;
  each strategy/cell combination exactly once; the full 12-run matrix is required before either verdict.
- The same valid dates in every run.
- **Replay check (frozen procedure).** The script replays the control's trace for each candidate and day:
  1. Take every control trace row on the grid inside the entry window (10:00–15:00), in time order, whatever the
     control's decision there was: NO_TRADE, OPEN, HOLD, CLOSE or `MAX_ENTRIES_REACHED`. The control's own
     position does not matter; the candidate is flat until its own replayed entry.
  2. Expected scores: the control's stored `callScore` and `putScore`, minus the candidate's ablated points for each
     ablated rule whose stored result is TRUE. Each rule is subtracted from its own side(s): `positive-gamma` 1 from
     both, `call-short-above-wall` 2 from call, `put-short-below-wall` 2 from put, independently, so both walls TRUE
     subtracts 2 from each. (First check that the stored scores equal the weights applied to the stored rule
     results.)
  3. The step is eligible if the stored quality of spx, vix, add and walls is all VALID, the day has no data
     error, no gate failed, one side reaches 5 without a tie, the selected side has a stored candidate, and its
     price minus slippage is > 0. The candidate opens at the first eligible step and the replay for that day stops.
  4. The replay with version 3's weights must reproduce every version 3 trade (date, time, side, strikes) first.

  Each candidate's entries must equal its replay on every day. **Score check:** in addition, at every timestamp
  present in both the control's and the candidate's trace, the candidate's stored `callScore` and `putScore` must
  equal the expected scores of step 2. This catches a scoring error that leaves the winning side unchanged.
- 3a: no added trade, no entry earlier than version 3's, and every version 3 trade whose entry step had
  `positive-gamma` not TRUE is identical in 3a.
- 3b: every version 3 trade whose entry step had neither wall rule TRUE is kept, at the same or an earlier time.
- In the candidate identity runs, the ablated rules are still evaluated (present in `ruleResults`) and earn 0.
- Every pricing run matches its own identity run on entry date, time, side and strikes.

## Implementation

- Configs in `experiments/E003/`: `odte-spx-credit-spread-v7-3a.json`, `odte-spx-credit-spread-v8-3b.json`
  (identity pricing, trace on), and `v7-a{0.6,0.8,1.2}.json`, `v8-a{0.6,0.8,1.2}.json` (trace off). The version 3
  pricing cells are reused from `experiments/E005/`.
- A test that the strategy accepts weight 0 and that a weight-0 rule is evaluated but earns nothing (if not already
  covered). No other Java change.
- `scripts/e003-rule-ablation.py` with tests: reuses the E009 day classification and pairing; adds the identical /
  changed split, removed-vs-kept, the frozen replay and score check, the checks, verdict order and evidence source
  above. Fixtures: a removed trade; a later entry on the other side; a 3b earlier entry and added trade (allowed for
  3b, invalid for 3a); a replay mismatch fails; a score mismatch with the same winning side fails; both wall rules
  TRUE at one step (2 from each side); a replay entry on a control HOLD / CLOSE / `MAX_ENTRIES_REACHED` row;
  criterion 2 not testable with 4 removed trades; 4 removed trades together with a worse candidate near-strike rate
  gives INCONCLUSIVE, not REJECTED; reference tie (0 near-strike in removed and identical) gives INCONCLUSIVE;
  reference reversal and too few removed reference trades give INCONCLUSIVE; a rejection driven only by replacement
  trades is labelled so.

## Runs

Twelve runs from one clean commit: control, 3a and 3b at identity pricing (trace on), and each under a = b ∈
{0.6, 0.8, 1.2} (trace off).

## Limitations

- With the threshold fixed, each ablation also lowers trade frequency; per-trade improvement can come from
  removing trades, which is why the removed-vs-kept criterion is required.
- 3b removes two rules (call and put side) together; they are one symmetric rule pair, so they are not split.
- Removed and kept trades differ in more than the rule (time, side, market conditions); removed-vs-kept is
  observational within version 3.
- 69 development trades; exploratory even if every criterion passes. Pricing (D011) and the candle time convention
  (A005) affect both arms the same way.

## Design review (2026-12-01)

Strategy review (external model): ready to implement once the verdict rules are settled. The reviewer
independently replayed the archived signals, reproduced all 111 version 3 entries (date, time, side, strikes) and
both binding counts (3a 39 of 69, 3b 55 of 69 in development, side changes included), using entry signals only.
All four findings accepted:

| Finding | Response |
|---|---|
| P1: the reference rule downgraded only on a strict reversal, so a tie (e.g. 0 near-strike in both groups, likely for 3a's 5 removed reference trades) could pass without the agreement A001 requires | Agreement required: criterion 2 must hold strictly in the reference period; a tie, a reversal or fewer than 5 removed reference trades give INCONCLUSIVE (verdict step 6); tie fixture |
| P2: four observed removed trades plus a worse near-strike rate met both INCONCLUSIVE and REJECTED | Verdict order fixed: coverage, testability, then rejection, then acceptance, then the reference steps; fixture for the double condition |
| P2: the replay must subtract each wall rule independently (both TRUE on 190 valid steps), use control HOLD / CLOSE / daily-limit rows while the candidate is flat, and the stored quality and selected side's price; entry tuples alone can miss scoring errors | Replay procedure frozen in Checks; score check against the candidate trace at every common timestamp; fixtures |
| P2: REJECTED can come from worse replacement trades even when the removed trades were riskier | REJECTED means only "keep the version 3 weight at threshold 5"; every verdict reports whether its evidence came from the removed trades, the replacement trades, or both |

## Result

Twelve runs from clean commit `ab01492` (`git status --porcelain` empty before and after the build); all 26 script
checks PASS, including the replay of every day and the score check; the version 3 run reproduces the official run.
Tables: [E003/result-ab01492.md](E003/result-ab01492.md).

| Criterion (development) | 3a | 3b |
|---|---|---|
| 1 near-strike at 60 minutes | wrong direction: 9/39 vs 13/69 | wrong direction: 15/55 vs 13/69 |
| 2 removed riskier than identical | wrong direction: 4/30 vs 5/28 (median 0.681 vs 0.797 EM) | wrong direction: 2/14 vs 6/35 (median 0.831 vs 0.663 EM) |
| 3 changed trades no worse | fail: 3 better, 8 worse | fail: 7 better, 13 worse |
| 4 in the money at the close | fail: 3/39 vs 5/69 | fail: 5/55 vs 5/69 |
| 5 trade frequency | pass: 39 of 69 | pass: 55 of 69 |
| 6 initial distance | pass: 0.685 vs 0.693 EM | pass: 0.693 vs 0.693 EM |

Verdicts (step 3): **3a REJECTED, 3b REJECTED**; evidence source "both" for each. The reference period agrees for
3b on both steps; for 3a it would downgrade by step 5. REJECTED means only "keep the version 3 weight at threshold
5". Interpretation, including how weak 3a's removed-trade evidence is: A009.
