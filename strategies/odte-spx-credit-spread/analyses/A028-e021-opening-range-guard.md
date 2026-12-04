# A028 — E021 / M014: Opening Range midpoint guard, one scoring

**The record:**
- The raw scoring output is [experiments/E021/result-d9b78cf.md](../experiments/E021/result-d9b78cf.md) and its
  `.json`. It was produced once by `scripts/e021-score.py` from a clean clone of `d9b78cf` and is unedited.
- The identity gate output is [experiments/E021/identity-d9b78cf.md](../experiments/E021/identity-d9b78cf.md) and its
  `.json`.
- The design is [research/M014-opening-range-structure.md](../research/M014-opening-range-structure.md): §6 for the
  criteria, §10 for the groups, §12 for the operational definitions.

**Human decision: PENDING** (draft for review, 2026-12-04). Nothing is committed. No strategy is changed, and no next
experiment is started.

## 1. Metadata

- **Analysis ID:** A028.
- **Strategy:** `odte-spx-credit-spread`. Version 21 (E021) is compared with v3, the official baseline.
- **Experiment:** E021, the M014 Track A Opening Range midpoint guard. It is remove-only on v3's final OPEN.
- **Implementation commit:** `d9b78cfeb9ef4d17b400532e465e90bfa496b92f`.
  - Clean clone with `core.autocrlf=false`; the porcelain status was empty before and after the build.
  - `./mvnw -q package` passed: core 63 tests and app 452 tests, 0 failures.
  - The E021 Python tests passed (67).
  - JAR SHA-256 `6bb0e093fa0df67912da7b214f5256c66f7bad63470075e67ba4c25ba8e988ea`.
- **Inputs checked before the runs.** All matched the Pre-run Review:
  - raw files: 148, overall `90076494fa782c314d26a226cb68443f344929e21af3e08f13fa78422fefdbb2`;
  - `coverage.json` `3fca262bf4883a9164064262a820056712cdbf91d654a6d7ca2b6434b447340d`;
  - `config/pricing-models.json` `932458277ec0ab178bdc57680235cbc46d5dcce2e34372d643bf443cfe3815ce`;
  - v3 config `7051c913…`; E004 cells `3acfa61f…`, `18827cdb…`, `e3696ee9…`;
  - v21 configs `7aeead54…`, `986bd29b…`, `619b2cc6…`, `4b8d5cb2…`;
  - `e021-identity.py` `667dbf81…`; `e021-score.py` `7da1f6ef…`.
- **Runs.** Each run was made once; exit code 0; status COMPLETED; `engineCommit` `d9b78cf`; `engineDirty` false;
  `dataHash` `cd4d8831…`; `pricingHash` `c702a020…`.

  | Run | Run id | SHA-256 |
  |---|---|---|
  | v3 1-1 | `20261204-193007-4a172231` | `7c1575fbda6855b9…` |
  | v3 0.6-0.6 | `20261204-193022-bc5d45fd` | `5a8b1ac402dfe995…` |
  | v3 0.6-1.0 | `20261204-193031-5431adfd` | `f1c746aab46e863c…` |
  | v3 1.0-0.6 | `20261204-193041-7548d863` | `eeacdaee072a4e93…` |
  | v21 1-1 | `20261204-193050-8d3bcbcd` | `ecd32e551a1fc36b…` |
  | v21 0.6-0.6 | `20261204-193105-8685a923` | `6dd5c927cfd70cb3…` |
  | v21 0.6-1.0 | `20261204-193116-d0e056c9` | `00a71d10d84ef9d0…` |
  | v21 1.0-0.6 | `20261204-193127-8c7bce08` | `802a1d4bef84f043…` |

  - The full hashes are in the identity and result files.
  - The CLI logs were not read.
- **Output SHA-256:**
  - identity `.json` `6a2f33f0…5061d`, `.md` `83c79b3a…984742`;
  - result `.json` `c508f5da…c46d3`, `.md` `ac796d60…4def5f`.
- **Dataset:** `rawdata`, 2026-04-01..11-24, 146 valid days (opened data, exploration only).
  - Development is 04-01..08-31 (95 valid days); the reference period is 09-01..11-24 (51).
  - 2026-04-01 and 04-02 are excluded as data-error days.
  - Nothing after 2026-11-24 was read.
- Analysis date: 2026-12-04. Analyst / LLM model: Claude Opus 5.5 (`claude-opus-5-5`). Previous analyses: A001–A027.

## 2. Executive summary

**Classification (§6, operational definitions §12, unchanged): NO ADVANTAGE.**
- Every formal criterion fails (§4).
- It is not NO-GO. The base cell's blocked trades are net positive, but only 2 of 4 cells are, so the NO-GO
  condition (at least 3 of 4, including the base cell) is not met.
- NO ADVANTAGE means the current evidence does not support the guard. It does not say that the Opening Range itself
  has no research value.

**In one line:** on this sample, the guard removed trades that, as a group, performed like v3's average trade, not
like its worst ones.
- In the base cell, the 24 blocked trades average +2.62 per trade; v3 averages +2.58.
- The cell-by-cell signs follow each pricing cell's own average trade (§5.4).

Answers to the ten required questions:

1. **Does E021 pass all formal criteria? No.**
   - 2a, 2b, 2c, 3 and the FULL/SHORT check all fail.
2. **Does the Opening Range improve v3's risk/return? Not in net terms. Drawdown is lower, with 22 % fewer trades.**
   - Base cell, whole period:
     - net 286.18 → 223.25 (−62.93);
     - PF 1.096 → 1.096; expectancy 2.578 → 2.566;
     - max drawdown 1058.46 → 711.84 (−346.6);
     - worst-5 sum −742.13 → −694.99;
     - worst trade unchanged (−189.82);
     - trades 111 → 87.
   - The paired daily difference averages −0.43 per day; its 95 % interval is −4.81..3.60.
   - Most of the drawdown reduction comes from removing the 9 counter-VWAP trades (B−A −269.4, §5.2), mostly in
     development, and from one trade (2026-06-09).
3. **Did the blocked trades have higher price-path risk? No. The strict criterion fails on 2 of its 3 measures.**

   | | Blocked | Retained |
   |---|---|---|
   | Touch | 1/24 = 4.2 % | 0/87 = 0 % |
   | Stop | 7/24 = 29.2 % | 27/87 = 31.0 % |
   | Median MAE (emDay) | 0.16 (n = 24) | 0.20 (n = 87) |

   - Touch is not lower (the only touch is 06-09); stop is lower; median MAE is lower.
   - Fisher tests (descriptive): touch p = 0.22, stop p = 1.0.
4. **Does the improvement depend on one large loss? Yes, where there is any.**
   - The largest blocked loss is 2026-06-09 PUT (−150.33): Group A, FULL, a touch, stopped.
   - Without it, Group A's base-cell net goes from −41.73 to +108.60.
   - Development's blocked net goes from +70.14 to +220.44 (criterion 2c fails).
5. **Are development and reference consistent? No.**
   - All 24 blocked: development +70.14 (the guard lost money); reference −7.21 (a small saving).
   - Group A: −135.53 in development, +93.80 in reference.
   - Group B: +205.67 in development, −101.01 in reference.
   - Both groups change sign between the periods.
6. **Are the four pricing cells consistent? No.**
   - Blocked net by cell: 1-1 +62.93; 0.6-0.6 −107.43; 0.6-1.0 −935.19; 1.0-0.6 +623.60.
   - Only 2 of 4 are below 0, so criterion 2b fails.
7. **Are FULL and SHORT consistent? No.**
   - In the base cell, FULL's blocked net is −6.28 (n 11), and SHORT's is +69.21 (n 13).
   - SHORT fails the check.
8. **Does any improvement come from removing counter-VWAP trades, or from the OR's extra filtering? The counter-VWAP
   removal, as far as there is one.**
   - In the base cell over the whole period:
     - B−A (removing the 9 counter-VWAP trades): net +41.73, max drawdown −269.4, worst-5 +47.1;
     - C−B (the OR removing 15 more trades on the VWAP side): net −104.66, max drawdown −77.2, PF −0.027.
   - The extra OR filtering removed mostly winners: 11 of 15 were winners, with a median MAE of 0.09.
9. **How much loss was avoided, and how much profit was given up?**

   | Cell | Losses avoided | Wins forgone | Net of the 24 |
   |---|---|---|---|
   | 1-1 (base) | 656.1 (7 trades) | 719.0 (17 trades) | +62.9 |
   | 0.6-0.6 | 445.1 | 337.7 | −107.4 |
   | 0.6-1.0 | 1034.1 | 98.9 | −935.2 |
   | 1.0-0.6 | 247.0 | 870.7 | +623.6 |

   - Base-cell Group A: 313.8 avoided, 272.1 forgone.
   - Base-cell Group B: 342.3 avoided, 446.9 forgone.
10. **What does this mean for future Opening Range and VWAP research?** See §8. In short:
    - As a binary entry filter at the entry moment, OR Mid position did not separate higher-risk entries on this
      sample.
    - The only part with a favourable sign in the base cell is the counter-VWAP part. That part is already defined by
      the VWAP rule, not by the OR.

## 3. Data quality and identity

**The identity gate passed C1–C4 before any P&L was read.**
- C1: the coverage hash is correct; all eight runs come from `d9b78cf` with a clean engine; they share the data hash,
  the data dates and the pricing hash.
- C2: each cell has exactly 87 retained trades.
  - Each one equals v3's trade in every original field once the whitelisted fields are removed.
  - Each one's own-side guard rule is not TRUE.
  - There is no added trade, no replacement and no side switch.
- C3: in every cell, the removed set (date, entry time, side) equals the 24 of the coverage count.
- C4: in the base cell, exactly the 24 trace steps are NO_TRADE with `OR_MID_GUARD`.
  - The FULL/SHORT type matches the coverage.
  - The own-side rule is TRUE.
  - No OPEN follows on those days.

**The field whitelist (as approved).**
- The comparison removes only these eleven named keys:
  - nine facts: `or1000Type`, `or1000Status`, `or1000Reason`, `or1000High`, `or1000Low`, `or1000Mid`, `or1000Width`,
    `spxVsOr1000Mid`, `or1000Position`;
  - two rule results: `or-mid-block-call`, `or-mid-block-put`.
- A check after the run, which reads no P&L, shows the whitelist hides nothing:
  - none of the eleven keys occurs anywhere in the v3 trades of any cell;
  - in v21 they occur only under `entryFacts` and `ruleResults`, ten per trade (870 per cell; `or1000Reason` is absent
    when the status is COMPLETE).
- Every other field of the 87 retained trades is identical to v3's in all four cells, including entry, exit,
  strikes, fills and net P&L.

**Other checks.**
- The four v3 runs' trades are identical to A024's.
- **MAE is a non-negative magnitude.**
  - The engine keeps `maxMoveTowardShortEm` as a running maximum that starts at 0 of the adverse move toward the short
    strike. Its minimum over the trades is 0.0.
  - Larger means more risk.
  - It is converted to emDay with `entryEmPts / emDay`.
  - None of the 111 trades is missing MAE, `entryEmPts` or `emDay`. The valid samples are 24 of 24 and 87 of 87, so
    no missing value was treated as zero risk.

## 4. Formal criteria (§6 and §12, unchanged)

| Criterion | Definition | Result | Pass |
|---|---|---|---|
| 2a | Base cell: the blocked net is below 0 in both periods | development +70.14 (18 trades); reference −7.21 (6) | **FAIL** |
| 2b | The blocked whole-period net is below 0 in at least 3 of 4 cells | 1-1 +62.93; 0.6-0.6 −107.43; 0.6-1.0 −935.19; 1.0-0.6 +623.60; 2 of 4 below 0 | **FAIL** |
| 2c | 2a still holds without the largest blocked loss (06-09 PUT −150.33) | development +220.44; reference −7.21 | **FAIL** |
| 3 | Blocked touch rate, stop rate and median MAE each at least the retained trades' | touch 1/24 ≥ 0/87 ✓; stop 7/24 (29.2 %) < 27/87 (31.0 %) ✗; median MAE 0.16 < 0.20 ✗ | **FAIL** |
| Type | In the base cell, the blocked whole-period net of FULL and of SHORT is each below 0 | FULL −6.28 (11); SHORT +69.21 (13) | **FAIL** |
| Classification | GO needs every criterion; NO-GO needs base > 0 and at least 3 of 4 cells > 0 | base > 0; 2 of 4 > 0 | **NO ADVANTAGE** |

**Criterion 3's measures by group and type** (descriptive; base cell; counts with denominators):

| Set | n | Touch | Stop | Median MAE | Mean MAE |
|---|---|---|---|---|---|
| Blocked, all | 24 | 1 (4.2 %) | 7 (29.2 %) | 0.16 | 0.20 |
| Group A (counter-VWAP) | 9 | 1 | 3 (33 %) | 0.22 | — |
| Group B (VWAP side) | 15 | 0 | 4 (27 %) | 0.09 | — |
| Blocked FULL | 11 | 1 | 3 (27 %) | 0.09 | 0.18 |
| Blocked SHORT | 13 | 0 | 4 (31 %) | 0.22 | 0.22 |
| Retained, all | 87 | 0 (0 %) | 27 (31.0 %) | 0.20 | 0.19 |
| Retained FULL | 41 | 0 | 13 (32 %) | 0.23 | 0.21 |
| Retained SHORT | 46 | 0 | 14 (30 %) | 0.18 | 0.18 |

If anything, Group A is slightly riskier on path than the retained trades. Group B is clearly less risky.

## 5. Descriptive analysis (no new acceptance criteria)

### 5.1 The 24 blocked trades (base cell)

| Date | Entry | Side | Group | Type | Net | Exit | Touch | MAE | Period |
|---|---|---|---|---|---|---|---|---|---|
| 04-15 | 10:00 | CALL | A | SHORT | +58.6 | TAKE_PROFIT | | 0.57 | development |
| 04-20 | 10:20 | CALL | B | SHORT | +47.9 | TAKE_PROFIT | | 0.07 | development |
| 05-06 | 12:55 | CALL | B | SHORT | −89.1 | STOP_LOSS | | 0.29 | development |
| 05-11 | 10:00 | CALL | A | SHORT | +44.3 | TAKE_PROFIT | | 0.22 | development |
| 05-13 | 10:05 | CALL | A | SHORT | −72.9 | STOP_LOSS | | 0.36 | development |
| 05-18 | 12:25 | PUT | A | FULL | −90.6 | STOP_LOSS | | 0.29 | development |
| 05-26 | 11:05 | CALL | B | FULL | +33.6 | TAKE_PROFIT | | 0.03 | development |
| 05-27 | 12:40 | PUT | B | FULL | −84.5 | STOP_LOSS | | 0.23 | development |
| 06-09 | 11:15 | PUT | A | FULL | −150.3 | STOP_LOSS | yes | 0.80 | development |
| 06-16 | 10:05 | CALL | B | FULL | +40.4 | TAKE_PROFIT | | 0.07 | development |
| 07-15 | 10:00 | CALL | B | FULL | +48.3 | TAKE_PROFIT | | 0.15 | development |
| 07-16 | 10:00 | PUT | B | FULL | +36.5 | TAKE_PROFIT | | 0.00 | development |
| 07-23 | 12:30 | PUT | B | SHORT | +44.1 | TAKE_PROFIT | | 0.33 | development |
| 07-29 | 13:05 | PUT | B | FULL | +43.5 | TAKE_PROFIT | | 0.06 | development |
| 08-04 | 14:10 | CALL | A | FULL | +38.3 | TAKE_PROFIT | | 0.17 | development |
| 08-05 | 10:05 | CALL | B | FULL | +39.5 | TAKE_PROFIT | | 0.09 | development |
| 08-13 | 10:45 | CALL | A | SHORT | +37.0 | TAKE_PROFIT | | 0.00 | development |
| 08-31 | 10:00 | CALL | B | SHORT | +45.5 | TAKE_PROFIT | | 0.03 | development |
| 09-03 | 10:00 | CALL | B | SHORT | −87.0 | STOP_LOSS | | 0.34 | reference |
| 10-01 | 12:30 | PUT | B | SHORT | +30.2 | TAKE_PROFIT | | 0.12 | reference |
| 10-06 | 10:25 | CALL | B | SHORT | −81.7 | STOP_LOSS | | 0.26 | reference |
| 10-09 | 10:00 | PUT | B | SHORT | +37.5 | TAKE_PROFIT | | 0.06 | reference |
| 11-23 | 11:05 | CALL | A | SHORT | +54.9 | TAKE_PROFIT | | 0.21 | reference |
| 11-24 | 10:45 | PUT | A | FULL | +38.9 | TAKE_PROFIT | | 0.07 | reference |

**Summary.**
- 17 winners and 7 losers; the win rate of 70.8 % is the same as v3's 69.4 %.
- All 7 FULL blocks in Group B are in development, so the extra FULL filtering is all in development.

### 5.2 A / B / C, base cell (1-1)

**A = v3 (111 trades); B = v3 without the 9 counter-VWAP trades (102); C = E021 (87).**

| Metric, whole period | A | B | C | B−A | C−B | C−A |
|---|---|---|---|---|---|---|
| Net P&L | 286.18 | 327.91 | 223.25 | +41.73 | −104.66 | −62.93 |
| Profit factor | 1.096 | 1.123 | 1.096 | +0.027 | −0.027 | 0.000 |
| Expectancy | 2.578 | 3.215 | 2.566 | +0.637 | −0.649 | −0.012 |
| Average loss | −87.7 | −86.1 | −86.2 | +1.63 | −0.08 | +1.55 |
| Worst trade | −189.8 | −189.8 | −189.8 | 0 | 0 | 0 |
| Worst-5 sum | −742.1 | −695.0 | −695.0 | +47.1 | 0 | +47.1 |
| Max drawdown | 1058.5 | 789.0 | 711.8 | −269.4 | −77.2 | −346.6 |
| Trades per valid day | 0.760 | 0.699 | 0.596 | | | |
| Paired daily mean (95 % interval) | | | | +0.29 (−2.98..3.05) | −0.72 (−3.46..1.95) | −0.43 (−4.81..3.60) |

**By period, base cell (net; max drawdown).**
- Development:
  - A −475.1 (1058.5); B −339.6 (789.0); C −545.3 (711.8).
  - B−A +135.5; C−B −205.7; C−A −70.1.
- Reference:
  - A 761.3 (199.1); B 667.5 (199.1); C 768.5 (194.7).
  - B−A −93.8; C−B +101.0; C−A +7.2.
- **The parts change sign between the periods.**
  - The counter-VWAP removal helps only in development.
  - The OR's extra filtering helps only in the reference period.

**Max drawdown.**
- It is recomputed chronologically over each set's own trades; it is not A's drawdown minus the removed losses.
- Its fall comes almost entirely from development. In the reference period it moves by only 4.5.

### 5.3 A / B / C by pricing cell (whole period)

| Cell | Net A / B / C | B−A | C−B | C−A | C−A daily mean (95 % interval) | Max drawdown A → C |
|---|---|---|---|---|---|---|
| 1-1 | 286.2 / 327.9 / 223.2 | +41.7 | −104.7 | −62.9 | −0.43 (−4.81..3.60) | 1058.5 → 711.8 |
| 0.6-0.6 | −437.1 / −302.1 / −329.7 | +135.1 | −27.7 | +107.4 | +0.74 (−1.76..3.06) | 774.7 → 567.6 |
| 0.6-1.0 | −3611.9 / −3167.1 / −2676.7 | +444.8 | +490.4 | +935.2 | +6.41 (2.89..9.50) | 3632.4 → 2676.7 |
| 1.0-0.6 | 2201.8 / 2069.6 / 1578.2 | −132.3 | −491.3 | −623.6 | −4.27 (−7.60..−1.13) | 482.2 → 416.7 |

**Profit factor, A → C:**
- 1-1: 1.096 → 1.096
- 0.6-0.6: 0.786 → 0.793
- 0.6-1.0: 0.152 → 0.170
- 1.0-0.6: 2.342 → 2.133

**Period detail:** the result `.md` and `.json`, `comparison`.

### 5.4 Why the cells disagree (descriptive observation)

Removing 24 trades from a cell changes its net by about 24 × the cell's average trade, unless the trades removed
differ from the average.

| Cell | v3 average per trade | Blocked average per trade |
|---|---|---|
| 1-1 | +2.58 | +2.62 |
| 0.6-0.6 | −3.94 | −4.48 |
| 0.6-1.0 | −32.54 | −38.97 |
| 1.0-0.6 | +19.84 | +25.98 |

- The blocked set tracks each cell's average.
- So the guard "helps" in the cells where v3 loses money on average (0.6-0.6 and 0.6-1.0), where removing any trades
  helps. It hurts where v3 makes money (1.0-0.6).
- The single interval that excludes zero in favour of E021, 0.6-1.0 C−A, belongs to the cell whose v3 win rate is
  27 %. It shows the cost of trading in that cell, not a selection skill.

## 6. Attribution (as the review requires)

| Possible source | Finding (base cell unless stated) |
|---|---|
| Removing counter-VWAP trades (Group A) | The only part with a favourable whole-period sign (+41.7 net, −269.4 drawdown). It comes from development; in the reference period it is −93.8. |
| The OR's extra filtering (Group B) | Unfavourable: −104.7 net, PF −0.027. It removed 11 winners out of 15. Its median MAE (0.09) is below the retained trades' (0.20). |
| A few large losses | Group A's benefit rests on 06-09 (−150.3). Without that trade Group A is +108.6, so it cost money. |
| A specific period | Development and reference have opposite signs, for both groups. |
| A specific pricing cell | The cell signs follow each cell's average trade (§5.4). The positive interval is only in the loss-making cell 0.6-1.0. |

## 7. Trade frequency: a potential adoption limitation (not an E021 gate)

- E021 keeps 87 of v3's 111 trades, which is **78.4 %**.
  - By period: development 51/69 = 73.9 %; reference 36/42 = 85.7 %.
- A021/A022 adoption criterion C6 asks for 80–120 % of v3's trades over the same period.
- The whole period and development are below the floor.
- This is recorded only as a potential limitation for any later formal adoption.
  - It is not added as an E021 exploration criterion.
  - It does not change the classification.
  - The A021/A022 protocol is unchanged.

## 8. Facts, observations, explanations, hypotheses

**Verified experimental facts.** These come from the pre-specified scoring of the identity-checked runs:
- The guard blocked exactly the 24 registered trades in all four cells and left the 87 others unchanged.
- E021 fails 2a, 2b, 2c, 3 and the FULL/SHORT check. The classification is NO ADVANTAGE.
- Base-cell figures for the blocked trades:
  - net +62.93 (development +70.14, reference −7.21);
  - stop 7/24 against 27/87;
  - median MAE 0.16 against 0.20;
  - touch 1/24 against 0/87.

**Descriptive observations.** These were not pre-registered as criteria and are not inferential:
- B−A / C−B / C−A, losses avoided and wins forgone, max drawdown and the bootstrap intervals (§5).
- The blocked trades' average per trade matches each cell's average trade (§5.4).
- Group A is slightly riskier on path, and Group B clearly less risky, than the retained trades.
- In the base cell, the drawdown reduction comes from development and mostly from Group A.
- Trade frequency 78.4 %.

**Explanations not yet verified:**
- OR Mid position at entry may carry little information beyond VWAP side for this strategy's 0DTE credit spreads,
  because the two levels overlap strongly in the morning. All 9 counter-VWAP entries were also on the wrong side of
  OR Mid.
- The drawdown benefit of removing counter-VWAP entries may reflect a few large losses in one period, rather than a
  persistent property.

**Hypotheses for later research.** These are not approved, not started and not part of E021:
- Counter-VWAP entries may have larger loss magnitudes (Group A median MAE 0.22, 1 touch in 9). This could only be
  examined on unseen data. It belongs to future VWAP research, which is out of scope now.
- The Opening Range may be more useful as context for position risk management than as an entry filter. This fits
  with the planned Dynamic Position Risk Management research (Conditional Early Exit, Late-session Risk Exit, 14:00
  Entry Cutoff), which stays in the backlog.

## 9. Limitations

- **Small samples.** There are 24 blocked trades: 18 in development and 6 in the reference period. The extra FULL
  filtering is all in development. One trade decides 2c.
- **Opened data.** The data has been reused across many studies (opened data, exploration only), so none of these
  numbers is out-of-sample.
- **Overlap.** OR Mid and VWAP overlap strongly; Group A is defined by VWAP, not by the OR.
- **Pricing model.** It is simulated, not real fills, and the four cells span a large range of outcomes.
- **Bootstrap intervals.** They are descriptive and are not A021/A022 forward validation.

## 10. Recommendation

- **Accept the classification NO ADVANTAGE for E021.**
- Keep v3 as the official baseline. Do not adopt or freeze v21.
- Keep the implementation, configs, runs, identity and scoring outputs as the record.
- Make no rule, parameter or definition change based on this result.
- Do not rerun.
- Do not start Dynamic Position Risk Management or any VWAP work without a separate decision. Both stay in the backlog.
