# A011 — D012: why replacement entries are worse

Price paths only; no P&L is used. The full tables are in
[diagnostics/D012/result-26f5efc.md](../diagnostics/D012/result-26f5efc.md), produced by
`scripts/d012-replacement-diagnostics.py` and unedited. The plan, the units and the classification rules are in
[diagnostics/D012-replacement-entries.md](../diagnostics/D012-replacement-entries.md) (fixed and reviewed before
execution).

## 1. Metadata

- Analysis ID: A011
- Strategy ID: `odte-spx-credit-spread`
- Strategy Versions: version 3 (control) against the candidate arms of E005 (v4), E009 (v5, v6), E003 (v7, v8)
  and E007 (v9); no new version
- Run IDs: control `20261201-032900-a25a579d`; E005 `20261201-151431-8349f5d7`; E009 9a `20261201-171044-0d40a6d8`,
  9b `20261201-171056-15d55131`; E003a `20261201-200503-8086435a`; E003b `20261201-200516-1c0b8e5b`; E007
  `20261201-210300-a5e1d4ec` (all existing; no backtest was run)
- Diagnosis: D012 (no experiment ID)
- Dataset: `rawdata` (unchanged), 2026-04-01 to 2026-11-24 only; development 04-01..08-31, reference 09-01..11-24
- Script commit: `26f5efc` (clean tree before and after; exit code 0)
- Analysis Date: 2026-12-01
- Analyst / LLM Model: Claude Opus 5.5 (`claude-opus-5-5`)
- Previous Analysis IDs: A007–A010. Plan review: external model, 2026-12-01 (in the D012 plan)

**Blindness.** All inputs had been analysed before (A007–A010); D012 can generate hypotheses but cannot confirm them.
Data after 2026-11-24 was not touched.

## 2. Executive Summary

### Overall assessment

- **The checks pass.** The Python port reproduces the engine exactly for all 667 trades in the seven runs (4,669
  values, nulls included). All 556 candidate strikes match the control trace's candidates. No candidate entry is
  earlier than version 3's. On every same-direction pair the hypothetical cells coincide with the actual ones, and
  the three-arm decomposition adds up.
- **The degradation is general, but mild.** In all six arms and in both periods, replacements finished closer to
  their short strike than version 3's own trade more often than farther away at 60 minutes (12 of 12
  experiment-period cells, in points and in EM).
- **No mechanism contrast is "supported".** By the fixed rules, all seven classified contrasts are
  **inconclusive**: none is supported, none not supported, none insufficient. By rule, then, D012 yields **no
  strategy hypothesis as a finding** (see section 11 for the nearest candidate, offered for decision only).
- **Descriptive observations (none of them a classified finding):**
  - Same-side replacements were more often closer to the strike at 60 minutes in both periods, but short of the
    required margin in points (23 better / 40 worse) and in EM (24/39).
  - The 20–60 minute delay group had a worse median than the 5–15 minute group in both periods. The two groups
    contain different experiments and dates, so this is an observed difference between groups, not a measured
    cost of delay.
  - Switching sides is not shown to be worse: at the original time, the replacement's side (hypothetical) did no
    worse than the original side.
  - The replacement's strike starts nearer in both units (development median −2.9 points, −0.010 EM). The
    decline meets the one-third margin in points (17 better / 51 worse) and narrowly misses it in EM (23/45: 22
    against 22.67), so the strike contrast is inconclusive.

### Classification (pooled unique dates, 60 minutes; rules 1–5)

| Contrast (claimed direction: later / replacement cell worse) | Development pts better/worse, median | EM better/worse | Reference pts better/worse, median | Leave-one-family-out | Result | Failing rule |
|---|---|---|---|---|---|---|
| A. timing RO − OO, same side (= observed RR − OO) | 23/40, −5.8 | 24/39 | 13/26, −6.4 | all keep the direction | inconclusive | 2: difference 17 < 21 (one third of 63) |
| observed RR − OO, opposite side | 14/14, −1.1 | 14/14 | 4/9, −14.5 | mixed | inconclusive | 2 |
| B. direction RR − RO (at the replacement time) | 13/15, −2.0 | 13/15 | 5/8, −17.1 | mixed | inconclusive | 2 |
| B. direction OR − OO (at the original time) | 15/13, **+8.8** | 15/13 | 7/6, +3.1 | mixed | inconclusive | 2 (majority is the other way, without the margin) |
| C. initial distance RR − OO, all pairs | 17/51, −2.9 | 23/45, −0.010 | 10/31, −2.7 | all keep the direction | inconclusive | 3: EM short of the margin (22 < 22.7) |
| C. adverse move RR − OO, all pairs (worse = positive) | 36/32 worse/better, +1.6 | 36/32 | 28/13, +4.5 | all keep the direction | inconclusive | 2 |

The **same-side timing contrast** comes closest to "supported", but it misses the one-third margin in development
in both units: points 23 better / 40 worse (difference 17, 21 needed) and EM 24/39 (difference 15). The reference
(13/26) and every leave-one-family-out point the same way. Under the fixed rules it is inconclusive, and no
general late-entry cost is claimed.

### Unit counts (F. sample independence)

| Period | pair records | distinct replacements | unique dates | same-side dates | opposite-side dates | mixed dates |
|---|---|---|---|---|---|---|
| Development | 217 | 148 | 68 | 63 | 28 | 23 |
| Reference | 119 | 91 | 41 | 39 | 13 | 11 |

The development counts equal the plan reviewer's (217 / 148 / 68 / 23). Overlap is heavy:
- every E005 and every E009 9a replaced date is also a 9b replaced date (48 and 49 of 68);
- E003a and E007 share 9 of their 11 and 21 replaced dates, and 17 removed dates.

Per-experiment tables therefore cannot be read as five independent confirmations. Pooled, the evidence comes from
68 development dates.

## 5. Findings by mechanism

### E. Three arms (exposure against F, quality against B)

Quality at 60 minutes = replacement against its own version 3 trade, better/worse counts in EM (as in the result
file's three-arm tables) and in points (sum of the per-experiment same- and opposite-side rows), with the median in
points.

| Arm | Dev: near-strike B / F / C | Dev: C − F (replacement exposure) | Dev quality: EM better/worse | Dev quality: pts better/worse (median pts) | Ref quality: EM | Ref quality: pts (median pts) |
|---|---|---|---|---|---|---|
| E005 | 13 / 5 / 15 | +10 | 21/27 | 20/28 (−5.0) | 10/23 | 9/24 (−9.8) |
| E009 9a | 13 / 5 / 18 | +13 | 21/28 | 20/29 (−2.2) | 9/14 | 8/15 (−1.5) |
| E009 9b | 13 / 0 / 19 | +19 | 28/40 | 27/41 (−2.6) | 19/22 | 18/23 (−1.3) |
| E003a | 13 / 5 / 9 | +4 | 3/8 | 3/8 (−7.0) | 0/3 | 0/3 (−47.9) |
| E003b | 13 / 6 / 15 | +9 | 7/13 | 5/15 (−9.6) | 6/8 | 4/10 (−14.0) |
| E007 | 13 / 6 / 13 | +7 | 7/14 | 7/14 (−9.0) | 0/5 | 0/5 (−30.1) |

- Every arm's F − B is negative: skipping the blocked days removes events, simply by trading less.
- Every arm's replacements put events back.
- Replacements finished closer to the strike than version 3's trade more often than farther away in all 12 cells,
  in both units. The median size varies: small for E009's 5–10 minute confirmation delays (−1 to −3 points),
  larger for the rule ablations and E005 (−5 to −10 points in development).
- This reproduces the E007 tables exactly and extends them to the other arms.

### A. Timing (same side, later)

- On same-side pairs the timing contrast is the observed difference (RO = RR):
  - development 23 better / 40 worse in points (24/39 in EM), median −5.8 points, −0.048 EM;
  - reference 13/26, −6.4 points.
  - The development split misses the one-third margin in both units.
- At 120 minutes (a fixed horizon from each entry): development 17/44, reference 9/30.
- **The close measures strike placement, not SPX movement.** Both spreads of a same-side pair are measured against
  the same closing SPX price, so the difference in closing distance in points is exactly the difference between the
  two short strikes (calls; the sign reverses for puts). The close counts (development 16/36, reference 4/28) say
  that the replacement's short strike lay nearer to where SPX closed. What SPX did after entry is read from the
  fixed-horizon measures and the adverse-move decomposition in C.
- By delay (descriptive, not classified):

| Delay after version 3's entry | Development dates better/worse, median pts (EM) | Reference |
|---|---|---|
| 5–15 minutes | 19/30, −2.2 (−0.025) | 14/22, −2.4 (−0.022) |
| 20–60 minutes | 10/26, −10.6 (−0.108) | 7/22, −12.2 (−0.129) |
| > 60 minutes | 1/2 (3 dates) | none |

- Observed difference: the 20–60 minute group had a worse median at 60 minutes than the 5–15 minute group in both
  periods (about −10 to −12 points against about −2).
- The groups are not comparable samples:
  - Most 5–15 minute replacements are E009 confirmations.
  - Most 20–60 minute replacements are E005 (10:30 start) and the rule ablations.
  - They fall on different dates.
  - So the difference may come from the experiments, the dates or the delay; it does not measure a cost of
    delay, and no general late-entry cost is claimed.

### B. Direction (the side switch is measured, not assumed wrong)

- Opposite-side replacements are 28 development dates and 13 reference dates.
- Observed RR − OO:
  - development is even (14/14, median −1.1 points, +0.009 EM);
  - reference is worse (4/9, −14.5 points; 13 dates).
- The counterfactual cells, RO and OR, are hypothetical. They give these medians:

| Opposite-side pairs, 60 minutes, median pts (EM) | OO actual | RO hypothetical | RR actual | OR hypothetical |
|---|---|---|---|---|
| Development (28 dates) | 46.5 (0.616) | 45.7 (0.680) | 43.0 (0.636) | 53.1 (0.731) |
| Reference (13 dates) | 46.0 (0.652) | 44.8 (0.770) | 32.3 (0.509) | 52.1 (0.703) |

- **At the original time**, the replacement's side (OR) would have been at least as far from its strike as the
  original side (OR − OO: development 15/13, +8.8 points; reference 7/6). Nothing here says the new side was the
  wrong side.
- **The same new side, at the replacement time against the original time** (RR − OR, descriptive; OR
  hypothetical): the actual replacement finished closer to its strike more often:
  - development 7/21, −8.0 points;
  - reference 4/9, −14.6.
  - This is an observed difference between two entry times on the same dates, not a classified timing effect.
- **What changed when the strategy switched sides** (descriptive):
  - The VWAP rules flipped in 31 of 41 development and 16 of 17 reference distinct opposite-side replacements.
  - The SPX move between the two times was toward the original short strike (up before a call→put switch, down
    before a put→call switch) in 31 of 41 development and 13 of 17 reference replacements. Most of the
    exceptions are E007 and E003a switches where an exhaustion or wall rule turned TRUE after SPX had moved the
    other way.
  - The switch mostly follows SPX crossing VWAP against the original trade.
- **SPX after the switch, relative to the original trade** (the result file labels these counts "continued" and
  "reversed"; they are favourable and adverse moves for the original spread, to the replacement's 60-minute candle):
  - development 14 dates favourable to the original trade, 14 adverse;
  - reference 7 favourable, 6 adverse.
  - These counts say nothing about trend continuation. A continued rise after a call→put switch is adverse to the
    original call spread although the trend continued. A continuation claim would need the move before the switch
    compared with the move after it, which D012 did not compute.

### C. Strikes: initial distance against adverse move

- **Same delta, closer strike.** The short delta is the same (median |delta| 0.090 for both OO and RR). The
  replacement's strike is nearer in both units: points median −2.9 (17 better / 51 worse dates, meets the
  margin), EM median −0.010 (23/45, narrowly misses it: 22 against 22.67). Delta selection later in the day, with
  less time left, plausibly contributes; the contrast is inconclusive.
- **Adverse move.** The adverse SPX move to the 60-minute candle is mixed in development (+1.6 points; 36 worse / 32
  better) and worse in the reference period (+4.5 points; 28/13).
- **By side:**
  - Same-side pairs: the replacement starts about 2 points closer (−2.1) and SPX moves about 3.6 points more
    against it (development; reference −1.9 and +5.7). Both terms contribute, and neither dominates.
  - Opposite-side pairs, development: the replacement starts 6.7 points closer but meets 8.5 points less adverse
    movement, so it ends about even.
  - Opposite-side pairs, reference: it starts 10.5 points closer and meets 3.5 points more adverse movement.

## 6. Data Quality & Reliability

- **Data and reproducibility:** exact parity, all structural checks PASS, no incomplete 60-minute pair.
- **Missing values:** only a few 120-minute values are incomplete (2 same-side and 1 opposite-side development
  dates; 1 opposite-side reference date).
- **Reliability:**
  - data: HIGH;
  - statistical confidence: LOW (68 development dates; heavily overlapping arms);
  - reproducibility: HIGH.
- **Counterfactual cells** describe price paths of spreads the strategy did not open. They support no causal claim.

### Script rulings and deferred minors (from the implementation review)

- **Earlier entries fail closed.** The plan said to report and exclude an earlier candidate entry. Instead, the
  script fails its units check and prints no tables. No earlier entry exists in these inputs.
- **"Median 0" reading.** "Not supported" uses the median of the non-zero values. A contrast whose development
  majority runs against the claim without the one-third margin is inconclusive, not "not supported".
  - This affects how OR − OO is labelled (15/13 the other way: inconclusive).
  - It changes no other result.
- **Deferred minors** (none affects these results):
  - The script does not itself check that its inputs are identity-pricing runs ending on 2026-11-24. This was
    checked by hand: the seven named runs, 04-01..11-24.
  - C reports medians, not per-pair initial distance and delta.
  - Rule 1 counts dates in points only.
  - Candle times are compared at minute resolution.

## 9. Diagnosis

- **D012 (replacement entry degradation):** confirmed as an observation in all six arms and both periods, in points
  and in EM. It is mild.
- **Mechanism:**
  - Timing (A): the same-side contrast leans the same way in both periods but misses the margin in points and in
    EM; inconclusive. The difference between delay groups is confounded with experiment and date.
  - The side switch (B) is not shown to be harmful. At the original time the new side (hypothetical) was no worse.
    The switch usually came after SPX had moved toward the original short strike.
  - Strike distance (C): the replacement starts nearer in both units; the decline meets the margin in points and
    narrowly misses it in EM (22 against 22.67). Delta selection later in the day is a plausible contributor (same
    median delta, less time left), but the contrast is inconclusive.
- **Status:** SUPPORTED (observational) stays. The mechanism remains INCONCLUSIVE.
- **Implication for the method:** in an experiment that blocks version 3 entries, the replacements are on average
  somewhat worse than the trades they replace, so the verdict can be decided by them rather than by the information
  in the removed rule. E003a is the documented example where the replacements decided the result (and in E005
  every changed day was a later entry on the same day). In E007 both effects contributed: the blocked trades were
  not riskier than the passing ones (7/41 against 6/28 near-strike), which met E007's rejection rule on its own,
  and the replacements added adverse evidence (A010). Future designs should report the filter
  view and the replacement effect separately, as E007 did.

## 11. Recommended Next Step

1. **No strategy hypothesis qualifies.** By the D012 rules, a hypothesis needs a supported pattern, and none is.
   Version 3 is unchanged.
2. **Nearest candidate, for the user's decision only (not a finding):**
   - "For a given side, an entry delayed 20–60 minutes beyond version 3's first eligible step finishes closer to
     its short strike at 60 minutes than the original entry would." (The close is excluded: on same-side pairs it
     measures strike placement only.)
   - If wanted, this could be written down now as a pre-registered hypothesis and tested only on data after
     2026-11-24.
   - Possible tests are a direct comparison on new data, or a design question such as a limit on how late an entry
     may be taken after the first candidate step.
   - Any such design would be a separate experiment, reviewed first.
3. **E008 (ADD ablation): recommend DEFERRED (lower priority).** This is a priority judgement, not a predicted
   result.
   - E008 could block version 3 entries and produce replacements, which D012 found to be somewhat worse on
     average in every arm studied. Its result would have to separate the filter view from the replacement effect,
     as E007 did.
   - D012 says nothing about how many entries E008 would block or how its replacements would behave. The ADD rule
     changes seen in D012 (10 of 41 development opposite-side and 7 of 107 same-side replacements) are counts on
     replacements selected by other experiments. An ADD rule can stay TRUE at both times and still supply the
     deciding point. Any prediction of E008's verdict would need an E008-specific binding count first.
   - If ADD's information value is still wanted, use the E007 design: a binding count before the run, the
     blocked-versus-passing filter view, and the replacements reported separately.
4. **Then:** D010 as the next candidate. E002 and E006 stay deferred, and quote collection continues.

## 12. Review (external model, 2026-12-01; draft revised before the decision)

The reviewer agreed with KEEP_CURRENT and asked that four claims be narrowed. All were accepted:

| Finding | Response |
|---|---|
| P2: timing conclusion too strong; the delay groups differ in experiment and date; the margin is missed in points (23/40) and EM (24/39) | The delay-group difference is reported as an observed difference only; the claim of a general late-entry cost is removed; both units' splits are stated |
| P2: on same-side pairs the close distance difference is the strike difference (same closing SPX) | The close counts are described as strike placement; post-entry movement is read from the fixed horizons and the adverse-move decomposition; the close is dropped from the candidate hypothesis |
| P2: "continued / reversed" are favourable / adverse moves for the original trade, not trend continuation | Relabelled; a continuation claim is stated to need the move before the switch, which D012 did not compute |
| P2: E008's priority mixed with a predicted result; the ADD change counts come from other experiments' replacements | Deferral kept as a priority judgement; no prediction of E008's verdict without an E008-specific binding count |
| Three-arm table: the better/worse counts are EM counts next to point medians (E003b development 7/13 EM, 5/15 points) | Both EM and points counts shown |

Second review (same day): the revision was accepted for the points above; two conclusions and one wording were
corrected:

| Finding | Response |
|---|---|
| P2: E007's rejection attributed to the replacements; A010 records both sources, and the blocked trades (7/41 vs 6/28) met the rejection rule on their own | E003a named as the documented replacement-decided case; E007 described as both effects contributing |
| P2: "points-only" strike effect; initial clearance fell in both units (−2.89 points, −0.010 EM; EM 23/45, 22 against 22.67) | Restated: meets the margin in points, narrowly misses it in EM; inconclusive |
| Minor: "E008 would block … and produce replacements" predicts behaviour | Changed to "could" |

Third review (same day): **APPROVED**, recommending KEEP_CURRENT with version 3 kept as the official baseline. The
reviewer regenerated `result-26f5efc.md` from the seven archived runs (report body identical) and ran the 30 script
tests (all pass). No further findings.

## 13. Final Recommendation

**KEEP_CURRENT** (version 3 unchanged; D012 mechanism inconclusive; no strategy hypothesis from D012)

### Human Decision

**APPROVED** (user, 2026-12-01); final recommendation KEEP_CURRENT:

1. Version 3 remains the official baseline.
2. D012 is accepted as an observational finding: across all six candidate arms and both periods, replacement
   entries more often finished closer to the short strike at 60 minutes. All seven mechanism contrasts were
   inconclusive. D012 is closed without advancing a strategy change or a delay-based hypothesis to validation.
3. E008: DEFERRED as a lower research priority; its merits remain open.
4. D010: APPROVED FOR DESIGN as the next research step. A realized-volatility research plan against version 3 is
   prepared and submitted for review before execution. Data after 2026-11-24 is preserved for validation.
