# E007 — VIX confirmation rule ablation

- Status: run on 2026-12-01 from commit `2f161fe`; the candidate is **REJECTED** by the criteria below (A010); rejection
  accepted by the user (2026-12-01). Design revised after the strategy review of the same day (see "Design review").
  Approved for design by the user's decision on A009 (2026-12-01).
- From: R001; R004-F16; A001, A004 (rule subgroups); user decisions on A008 and A009; D012
- Category: RULE_WEIGHT
- Baseline: version 3 (official), run `20261201-032900-a25a579d` (clean, commit `55d93eb`)
- Candidate: one, branching independently from version 3, never combined with any earlier candidate:

| Candidate | Config version | Change (the only one) |
|---|---|---|
| E007 | 9 | `points.call-vix-rising` 1 → 0 and `points.put-vix-falling` 1 → 0 |

Everything else is version 3: `scoreThreshold` 5 and every other weight, the rules themselves (both VIX rules are
still evaluated and traced), side selection and ties, delta, width and strike selection, entry window, exits, the
data requirements for entry (a valid VIX is still required), VIX validation (E001), and the use of VIX in the
expected move, strike selection and pricing. Version 9 is the next free number.

## What the two rules are

`call-vix-rising` is TRUE when `vixChange` > 0 and `put-vix-falling` when `vixChange` < 0, where `vixChange` is
the current validated VIX minus the opening VIX (`MarketView`), not a short-term change. They are one symmetric
pair, removed together (user decision), and they can never both be TRUE on one step (checked: 0 of 8,191 valid
steps).

## Hypothesis

The VIX confirmation point (VIX above or below its opening level) may carry no useful entry information, or may
admit riskier entries, so that removing it improves entry quality. A hypothesis to test, not an expectation. The
question is the rule pair's information at threshold 5, judged on underlying price paths; P&L is not a criterion
(A006, D011).

## How a weight of 0 changes entries

At most one side loses 1 point on a step (the rules exclude each other). So, at a given step:

- a step that only just reached 5 with the VIX point falls below the threshold;
- a winning side can fall into a tie (call 6 vs put 5 with the call VIX point → 5 vs 5), and a tie can be broken
  (call 5 with the call VIX point vs put 5 → 4 vs 5, put eligible);
- a step cannot change side directly (the score difference moves by 1 only), but the day's entry can move to a
  later or an earlier step and to the other side there.

So, unlike E003a, the candidate can in principle enter **earlier** than version 3 or trade on a version 3
no-trade day. Strikes at a given step are unchanged (chosen by delta).

### Pre-run binding count and descriptive rule statistics (signals only, no outcomes)

From the version 3 official trace (the replay with version 3's weights reproduces all 111 trades exactly). Only
signals, entry dates, times and sides were counted; no price-path or P&L outcome was looked at.

| | Development | Reference |
|---|---|---|
| Valid entry-window steps | 5,092 | 3,099 |
| `call-vix-rising` TRUE / `put-vix-falling` TRUE | 1,695 (33 %) / 3,344 (66 %) | 1,207 (39 %) / 1,868 (60 %) |
| Version 3 trades | 69 | 42 |
| own-side VIX rule TRUE at entry | 55 | 27 |
| opposite-side VIX rule TRUE at entry | 14 | 15 |
| entry step no longer eligible on the same side ("blocked") | 41 | 16 |
| Candidate trades (replay) | 49 | 31 |
| identical / changed / removed / added | 28 / 21 / 20 / 0 | 26 / 5 / 11 / 0 |
| changed: later / earlier / other side | 21 / 0 / 15 | 5 / 0 / 2 |

So the change binds strongly: 41 of 69 development entries depend on the VIX point. Most blocked days still trade
(21 of 41), later and mostly on the other side (15 of 21), so **replacement effects (D012) and direction changes
are a large part of this experiment**, not a side issue. No earlier entry or added trade occurs in the replay, but
both remain possible in principle and are checked and reported. These counts are an estimate; the runs are
authoritative and must equal the replay exactly (Checks).

**Outcome-based rule statistics** (version 3 trades with the VIX rule TRUE against not TRUE, as in A001/A004) are
not computed before the run, so the criteria stay blind to outcomes. The script computes them from the control run
and they are reported in the analysis as descriptive. **Review point.**

## Outcomes

Price-path outcomes are primary; simulated P&L is secondary and never a criterion. The E003 method is reused and
extended.

| Group | Metric |
|---|---|
| Fixed-horizon risk (primary) | signed distance to the short strike at 30, 60, 120 minutes in EM and points; near-strike exposure at 60 minutes (`distanceAt60mEm` ≤ 0.5 among observed trades); coverage per horizon |
| Risk per trade and per valid day | near-strike rate per trade; near-strike trades and in-the-money-at-close trades per valid day |
| Close | in the money at the close; close distance |
| Full horizon (secondary) | breach, MAE, MFE, minimum distance, near-short bars |
| Frequency and timing | trades and days with a trade by period; entries by time; earlier and later entries with their shifts |
| Direction and strikes | call / put counts; side changes; initial distance (points and entry EM); short delta |
| Rule binding | for every blocked, changed, removed or added trade: the version 3 entry step's scores and which VIX rule was TRUE |
| Descriptive VIX rule statistics | TRUE rates per period; version 3 trades with the VIX rule TRUE vs not TRUE: near-strike, in the money at the close, median 60-minute distance (after the run, from the control) |
| Simulated P&L (secondary) | net, expectancy per trade and per valid day, profit factor, max drawdown, stops; a = b ∈ {0.6, 0.8, 1.0, 1.2} |

### Day classification, filter and replacement

Every valid day is classified from the day summaries: **identical** (same date, time, side, strikes), **changed**
(both trade, not identical; split into later, earlier, and same or other side), **removed** (version 3 only),
**added** (candidate only), **no trade**.

Two views separate the two effects (user requirement):

- **Filter view.** A version 3 trade is **blocked** when its entry step is no longer eligible on the same side under
  the candidate weights (from the control trace, as in the replay); otherwise it **passes**. Blocked = the
  removed trades plus the trades replaced later. The **filter-only diagnostic** is the hypothetical strategy that
  keeps the passing version 3 trades and opens nothing on blocked days. It is computed from the control run only,
  with no engine change, and compared with version 3 on the same metrics (per trade and per valid day). It answers:
  did the VIX point admit riskier trades?
- **Replacement view.** The candidate trades that differ from version 3: later entries on blocked days, earlier
  entries (a version 3 trade pre-empted by an earlier newly eligible step), and added trades. Paired differences
  candidate − version 3 at 30, 60, 120 minutes and at the close for every changed day (complete pairs), with
  better / worse / tie, medians, entry shift and side change; added trades with their own outcomes. It answers: what
  did the strategy do instead?

**Three arms and the count decomposition.** B = version 3, F = filter-only, C = candidate; for a count of risk
events (near-strike at 60 minutes, in the money at the close) over the period:

- **C − B = (F − B) + (C − F).** The filter contributes F − B, which is minus the blocked trades' events.
  Allowing replacements contributes C − F: F takes nothing on blocked days and keeps every passing version 3
  trade, so C − F is the candidate's events on blocked days and added days, plus, on a day where a passing trade
  was pre-empted by an earlier candidate entry, the candidate trade's events minus the passing trade's.
- **Replacement exposure** is C − F: what replacements add relative to taking no trade on those days. It is
  reported, but it is not by itself evidence of a worse entry: a replacement that is near-strike on a day whose
  blocked version 3 trade was also near-strike adds one event against F and none against B.
- **Replacement quality** compares each changed-day candidate trade with the version 3 trade of the same day
  (complete pairs, better / worse / tie at 30, 60, 120 minutes and the close, EM and points). Added trades have
  no version 3 trade and are shown separately with their own outcomes.

Both comparisons are reported for every period.

## Data periods

Decisions use the development period (04-01 to 08-31; version 3: 95 valid days, 69 trades). The reference period
(09-01 to 11-24) is reported and can downgrade but not confirm; agreement is required as in E003. The best outcome
on this data is PENDING_VALIDATION; data after 2026-11-24 stays reserved for validation.

## Acceptance criteria (fixed before the run; development period)

Rates are compared as exact fractions; missing fixed-horizon values are never counted as safe. Version 3
development references: near-strike 13/69 per trade and 13 per 95 valid days, in the money at the close 5/69,
median initial distance 0.693 EM; reference near-strike 3/42.

1. **Safer per trade:** candidate near-strike rate at 60 minutes strictly lower than 13/69.
2. **The filter removed riskier trades:** among version 3 trades, the near-strike rate of the blocked trades is
   strictly higher than that of the passing trades, and their median 60-minute EM distance is lower. Needs at least
   5 blocked trades with a 60-minute distance.
3. **Replacements no worse:** among complete 60-minute pairs of changed trades, worse in EM no more often than
   better (binds with at least 5 pairs; otherwise reported only).
4. **No worse at the close:** in-the-money-at-close rate not higher than 5/69.
5. **Trade frequency:** at least 50 % of version 3's development trades (≥ 35 of 69), as in E003. A lower count is
   never itself an improvement. *Disclosure: set knowing the binding count (about 49).*
6. **Initial distance:** median within ±0.05 EM of 0.693.
7. **No more risk per valid day:** near-strike trades per valid day not higher than version 3's (13 of 95 valid
   days). Added trades could raise risk per day while the per-trade rate improves; this guards against that.
   Because a trade without a 60-minute reading adds no observed event while its day stays in the denominator,
   each arm's rate per valid day is a **range**: lower bound = observed near-strike trades / valid days, upper
   bound = (observed near-strike trades + trades without a 60-minute reading) / valid days. Criterion 7 passes
   if the candidate's upper bound is not higher than version 3's lower bound, fails if the candidate's lower
   bound is strictly higher than version 3's upper bound, and is otherwise **indeterminate** (not a pass, so the
   verdict cannot pass step 4). Exact fractions throughout. The filter-only comparison per valid day is
   reported with the same bounds.

**Verdict, in this order** (first applicable step decides; each is a script fixture):

1. **Coverage:** INCONCLUSIVE if fewer than 90 % of either run's development trades have a 60-minute distance.
2. **Testability:** INCONCLUSIVE if fewer than 5 blocked development trades have a 60-minute distance.
3. **Rejection:** REJECTED if criterion 1 is strictly worse, or the blocked trades are strictly safer than the
   passing ones (near-strike rate strictly lower).
4. **Acceptance in development:** criteria 1–7 all hold; otherwise INCONCLUSIVE.
5. **Reference safety:** a development pass becomes INCONCLUSIVE if the candidate's reference near-strike rate is
   strictly higher than version 3's (3/42).
6. **Reference agreement:** a development pass becomes INCONCLUSIVE unless criterion 2 holds strictly in the
   reference period (at least 5 blocked reference trades with a 60-minute distance, rate strictly higher, median
   lower); a tie, a reversal or too few blocked trades give INCONCLUSIVE. Otherwise PENDING_VALIDATION.

**Evidence source** (reported for every verdict): the **filter** is adverse when the blocked trades are strictly
safer than the passing ones (F − B direction). The **replacements** are adverse when, by replacement quality,
changed 60-minute pairs (candidate vs the version 3 trade of the same day) are worse in EM more often than better;
pair counts are shown, and with fewer than 5 pairs the label carries "(fewer than 5 pairs)". Replacement exposure
(C − F) and added trades are reported next to it but do not by themselves make the replacements adverse. (This
differs from E003, whose replacement label also used the near-strike count difference on changed days.) Each
verdict says filter, replacement, both or neither.

**Reading the verdicts.** PENDING_VALIDATION means: the candidate improved entry quality in development
(criteria 1–7), its observed reference near-strike rate is not higher than version 3's, and the filter direction
(blocked riskier than passing) agreed in the reference period. It does not establish a candidate-wide
improvement in both periods; it is a candidate for validation on unseen data. REJECTED establishes only "keep the version 3 VIX
weights at threshold 5"; the evidence source says whether that comes from the filter or from the replacements.
INCONCLUSIVE: no clear answer; version 3 is unchanged. A filter-only result that looks better than version 3 while
the candidate is rejected because of replacements is reported as such (D012) and does not change the verdict; it
would motivate a separate design, not a re-tuning here. No weight or threshold is re-tuned within E007.

## Checks (the run is invalid if any fails)

- Control reproduces the archived version 3 run (`scripts/compare-diagnostic-runs.py` PASS; run step in the
  README).
- All runs from one clean commit; same data and pricing hash; configs differ from version 3 only in `version`, the
  two zeroed weights, `trace` and `priceScenario`; the full 8-run matrix (control and candidate, identity and three
  cells), each once.
- Same valid dates in every run.
- Frozen replay and score check exactly as in E003 (control trace rows in the window, any decision; expected scores
  = stored scores minus each zeroed rule's points on its own side when TRUE; same eligibility rules); candidate
  entries equal the replay on every day; candidate stored scores equal the expected scores at every common
  timestamp; stored control scores consistent with the weights.
- Every version 3 trade whose entry step did not have the **winning side's** VIX rule TRUE (the losing side's may
  be) is kept: the same trade (time, side, strikes), or the candidate entered earlier that day. Removing a point
  from the losing side cannot make the winner ineligible at that step. (Every version 3 entry step has exactly one
  VIX rule TRUE, so a "neither TRUE" check would exercise no trade; this one covers 14 development and 15
  reference entries.)
- Both VIX rules still evaluated in every candidate trace row.
- Every pricing run matches its identity run on entry date, time, side and strikes.

## Implementation

- Configs in `experiments/E007/`: `odte-spx-credit-spread-v9.json` (identity, trace on), `v9-a{0.6,0.8,1.2}.json`
  (trace off); version 3 cells reused from `experiments/E005/`; README with the run, archive-comparison and script
  commands. No engine change (weight 0 is already supported and tested in E003).
- `scripts/e007-vix-ablation.py` with tests, reusing the E003 script (imported: replay, score check, shared
  checks, day classes, pair statistics) and adding: one candidate; earlier entries and added trades; the blocked /
  passing filter view and the filter-only diagnostic; criterion 7; the descriptive VIX rule statistics from the
  control; the verdict order and evidence source above. Fixtures: a tie broken by the ablation (earlier entry);
  an added trade; a blocked trade replaced later on the other side; filter-only figures; criterion 7 failing while
  criterion 1 passes; the E003 verdict-order fixtures adapted to blocked / passing.

## Runs

Eight runs from one clean commit: control and candidate at identity pricing (trace on), and each under a = b ∈
{0.6, 0.8, 1.2} (trace off).

## Limitations

- Blocked and passing trades differ in more than the VIX rule; the filter view is observational within version 3.
- Many replacement trades change side; replacement outcomes mix timing and direction (D012).
- 69 development trades; exploratory even if every criterion passes. Pricing (D011) and the candle time convention
  (A005) affect both arms the same way.

## Design review (2026-12-01)

Strategy review (external model): signal mechanics and binding counts confirmed. The reviewer independently
replayed all 111 version 3 entries (date, time, side, strikes) and reproduced 49 development and 31 reference
trades, 41 blocked development entries, 21 later replacements and 15 side changes. All four findings accepted:

| Finding | Response |
|---|---|
| P1: "replacement difference" had no explicit baseline; against version 3 and against filter-only it can give different labels | Three arms B, F, C with C − B = (F − B) + (C − F); replacement exposure (C − F) and replacement quality (paired against version 3, added trades separate) both reported; only paired quality makes the replacements adverse |
| P2: criterion 7 undercounts when a 60-minute reading is missing | Per-valid-day rates as lower/upper bounds; pass, fail or indeterminate by the bounds; same for the filter-only comparison |
| P3: PENDING_VALIDATION wording claimed improvement in both periods | Wording corrected to what the reference steps establish; thresholds unchanged |
| P4: the "neither VIX rule TRUE" invariant covers no trade | Replaced by the winning-side invariant (14 development, 15 reference entries) |

## Result

Eight runs from clean commit `2f161fe` (`git status --porcelain` empty before and after the build); all script
checks PASS, including the replay, the score check and the winning-side invariant; the version 3 run reproduces
the official run. Tables: [E007/result-2f161fe.md](E007/result-2f161fe.md).

| Criterion (development) | Result |
|---|---|
| 1 near-strike at 60 minutes | wrong direction: 13/49 vs 13/69 |
| 2 blocked riskier than passing | wrong direction: 7/41 vs 6/28 (median 0.663 vs 0.736 EM) |
| 3 replacements no worse | fail: 7 better, 14 worse |
| 4 in the money at the close | fail: 4/49 vs 5/69 |
| 5 trade frequency | pass: 49 of 69 |
| 6 initial distance | pass: 0.660 vs 0.693 EM |
| 7 near-strike per valid day | pass: 13/95 vs 13/95 |

Verdict (step 3): **REJECTED**; evidence source "both". Three arms in development: version 3 13 near-strike
events, filter-only 6, candidate 13 (C − B 0 = F − B −7 + C − F +7). The reference period points the same way
(steps 5 and 6 would both downgrade). **Disclosure:** the development blocked/passing near-strike counts were seen
during implementation, before the official run (Task 3 real-data check); the criteria had been fixed and
committed at `35e4e55` and were not changed. Interpretation: A010.
