# A025 — Where v3 most needs improvement (M011 Phase 1 diagnosis)

The full tables are in [research/M011/phase1-result-ad481a6.md](../research/M011/phase1-result-ad481a6.md) and its
`.json`.
- They were produced by `scripts/m011-v3-diagnosis.py` from a clean clone of `ad481a6`. They are unedited and were
  scored once.
- The design is [research/M011-v3-improvement-priorities.md](../research/M011-v3-improvement-priorities.md)
  (revision 2), Phase 1.
- The plan is
  [docs/superpowers/plans/2026-12-03-m011-v3-diagnosis.md](../../../docs/superpowers/plans/2026-12-03-m011-v3-diagnosis.md),
  Tasks 1–7.
- The user approved the run list before scoring (2026-12-03), including the line-ending correction (option 1).

**Human decision: APPROVED** (user, 2026-12-04), after approval in principle with clarifications (user, 2026-12-03).
- The user agrees with the overall conclusion: the study points to a clearer direction for improving the strategy than
  further changes to the entry rules.
- The clarifications are recorded in §1a and §5a.
- The original result files are kept as they are: no rescoring, no rerun, no edit of the original output.
- The next steps (§6), Phase 2 and the M010 registration order are decided separately.

## 1. Metadata and provenance

- Analysis ID: A025
- Strategy ID: `odte-spx-credit-spread`
- **Baseline:** v3, the official baseline. No strategy is changed by this analysis.
- **Code:**
  - Commit `ad481a679ccc353b7ba7b4a6a010ee5a1bfd6cfc`. It contains the Phase 1 code and tests, the M011 revision 2
    design and plan, and the M011 index row.
  - Cloned with `git clone -c core.autocrlf=false`. The working tree was clean.
  - Built from the clone's root: `./mvnw -q verify` (exit 0), then `package`.
  - The JAR used has SHA-256 `3f6ba5f4db0376e1c0d3eea8be521cb1b2dbff5198ff3fbe4813fb7a367344a3`.
  - The scoring and the probe ran from the clone's root, so the probe loaded the clone's `config/pricing-models.json`.
- **Inputs (full SHA-256, checked before scoring):**

  | Input | SHA-256 |
  |---|---|
  | v3 cell 1-1 `20261204-011356-60461730.json` | `55c1a97a4464a612076a897fdfd58d132f2cf7ca4fadd2115aaa4da7515a3b60` |
  | v3 cell 0.6-0.6 `20261204-011406-c748fa3a.json` | `e8da665d9fd8610f838971e25f3a4f974123783d10d4eb1b6d97ce3f0ce4b131` |
  | v3 cell 0.6-1.0 `20261204-011415-c2146c24.json` | `6c394e385560a21c078b3e2f6f3c300d2709c0b0e9e36c5b5a430e1c7600965a` |
  | v3 cell 1.0-0.6 `20261204-011423-543ac7b8.json` | `a06591edb34b7e68c2cfe8e9a461ade189de9603c944df33639ec5f1a5970916` |
  | D015 `20261202-184054-98cce0f1.json` | `b46a2e17aa32b272ee6440ff00d0bf0fd972bd591c509a5c8c2b7cd73d9f3237` |
  | v3 config, raw = LF-normalized = commit blob | `7051c9138fa8a87f53f978f3d652955119a27beb86c06ea6c5792362a40e6913` |
  | `config/pricing-models.json`, raw = LF-normalized = commit blob | `932458277ec0ab178bdc57680235cbc46d5dcce2e34372d643bf443cfe3815ce` |

  - The pricing file's hash replaces `bcc3033b…59b2` from the first run list. That value was the CRLF working copy in
    the main tree. The content is the same, and the engine's `pricingHash` is computed over canonical JSON.
  - The result JSON's `inputs` block records the runs and the v3 config. The pricing file and JAR hashes are recorded
    here.
- **Probe:**

  | Call | Requests | Requests SHA-256 | Results SHA-256 |
  |---|---|---|---|
  | v3 reproduction | 111 | `6dadc51a…2968` | `5dd3ac20…7d87` |
  | Positions, only after reproduction passed | 42 | `6c8ab258…8939` | `9b4f3606…861f` |

- **Result:** the `.json` SHA-256 is `1264e8fee24fe09db514582803c485a467222bfeb857dde5af700376552e86b1`.
- **Data read:**
  - candles and `positions` of 2026-04-01..2026-11-24 only;
  - the probe ran with `--to 2026-11-24`;
  - nothing after 2026-11-24 was opened.

## 1a. Traceability and reading the result file (user clarifications, 2026-12-03)

- **The two hashes the result JSON does not hold, recorded here in full:**
  - pricing configuration `config/pricing-models.json` (committed LF bytes):
    `932458277ec0ab178bdc57680235cbc46d5dcce2e34372d643bf443cfe3815ce`;
  - the JAR actually used, built in the clean clone of `ad481a6`:
    `3f6ba5f4db0376e1c0d3eea8be521cb1b2dbff5198ff3fbe4813fb7a367344a3`.
- **The "hold" column in the fixed list** (`holdToExpiry` in the JSON) is the hold-to-expiry P&L in USD per one-lot,
  gross and before costs: (entry credit − settlement-proxy intrinsic) × 100.
  - The column header's "hold" does not mean holding time.
  - A negative value means the proxy finished in the money (2026-06-10 and 2026-07-02 in the base cell).
- **The exit ratio real / mid is distorted** wherever the model's mid is close to zero at exit.
  - The printed upper bound (about 3.5e132) is an artifact of that denominator, and the exit-ratio range is not
    interpretable.
  - No verdict uses the exit ratio. The pricing line uses the entry ratio only.
- Both are rendering and labelling issues. They are not corrected by a rerun; the result files stay unedited.

## 2. Checks

All four checks passed before any result was written:
- **runs:** status, span, commit `6974ee9`, a clean engine, the scenarios, and data and pricing hashes equal to D015's;
- **entry identity:** the four cells' entries are the same;
- **the pricing tool reproduces all 111 base-cell entry prices exactly;**
- **candle files read:** no file after 2026-11-24.

All 21 positions were matched at entry and at every exit, within 10 minutes. No position was held to expiry. All 21
are "0DTE unverified", because no expiry field exists.

## 3. Verdicts

The three lines are independent verdicts (design §5), not a ranking. **All three are PRIORITY.**

### 3.1 Pricing: PRIORITY

Two separate triggers each qualify on their own.

**(a) The sign of v3's base net P&L depends on the pricing scenario, in every period.** Net P&L in USD per one-lot:

| Period | 1-1 | 0.6-0.6 | 0.6-1.0 | 1.0-0.6 |
|---|---|---|---|---|
| development | −475.14 | −600.12 | −2785.36 | 820.46 |
| reference | 761.32 | 162.99 | −826.50 | 1381.38 |
| combined | 286.18 | −437.13 | −3611.86 | 2201.83 |

The dominant groups (TAKE_PROFIT, 10:05–10:55, PUT, score 6+) flip sign as well.

**(b) Real entry credits sit far below the model's mid.**
- Over the 21 entries, the median real / mid is **0.578** (range 0.407..4.920), outside the band [0.80, 1.25].
- The median real − mid is −0.670 points (range −1.236..0.876).
- The 8 entries filled on the grid give 0.574.

The gap is not uniform over time:

| Month | Entries | real / mid (median) |
|---|---|---|
| 2026-04 | 11 | 0.567 |
| 2026-05 | 6 | 0.607 |
| 2026-07 | 4 | 1.019 |

### 3.2 Execution and cost: PRIORITY

- **Break-even extra round-trip cost:** the base cell's x\* is −0.069 (development), 0.181 (reference) and **0.026
  (combined)**. All of these are below 0.10 except the reference period.
  - Only cell 1.0-0.6 stays above 0.10 in both periods (0.119 and 0.329).
- **Entry differences:** the median adverse difference is **+0.620** points on 21 entries (16 of 21 adverse). This
  is above x\*/2.
- **Exit differences:** at the median, the real cost to close was below the simulated one: real − simulated is −0.263,
  or −0.232 weighted by quantity.
  - These favourable differences are not counted as cost (design §4.2).
  - The exit ratio's printed upper bound (3.5e132) comes from dividing by a mid of almost zero. No verdict uses the
    exit ratio.

**Limit.** No bid/ask quotes are available, so this entry evidence is shared with §3.1(b). Model error and execution
slippage cannot be separated.

### 3.3 Strategy: PRIORITY, through X1. X2 has no qualifying group.

**X1 gate (each cell's own stops and stop times).** M is the share of stop-loss dollars that were complete
observations with no touch of the short strike and the proxy out of the money.

| Cell | M share, development | M share, reference | Status |
|---|---|---|---|
| 1-1 | 0.554 (16 of 26 stops) | 0.720 (6 of 8) | PASS |
| 0.6-0.6 | 0.526 (17 of 28) | 0.652 (7 of 10) | PASS |
| 0.6-1.0 | 0.751 (45 of 57) | 0.853 (20 of 24) | PASS |
| 1.0-0.6 | 0.332 (6 of 16) | 0.421 (2 of 3) | FAIL |

- The same three cells pass in both periods, so X1 qualifies.
- No cell has any T (touched before the stop), N or U stop. No day is truncated.

**The base cell's 34 stops (fixed list), descriptive only:**
- 22 are M and 12 are L (touched after the stop).
- Only 2026-06-10 (intrinsic 10.00) and 2026-07-02 (7.37) end in the money at the settlement proxy.
- Realized net P&L on these stops is −2983.20. Holding to expiry, gross and before costs, would have given +233.16
  (development −250.39, reference +483.55).
- This is not a forecast of X1. X1 still stops at the first strike touch, so the 12 L stops would exit later and could
  exit at a worse price. TP and TIME interact as well.

**X2:** no time, side or score group has a negative net in all four cells and both periods. Cell 1.0-0.6 is positive
almost throughout. X2 therefore does not run (design §6.2).

## 4. Diagnosis

1. **Pricing comes first, because it conditions the other two lines.** v3's result is profitable or not depending on
   the assumed fill. On the 17 April–May real entries, the credit received was well below the model's mid (median ratio
   0.567 and 0.607), while the 4 July entries agreed with it. This is a sample observation, not a correction factor
   (§5a). Any backtest P&L level, including a Phase 2 X1 result, is measured under this same model.
2. **The cost margin is very thin.** In the base cell, an extra 0.03 points per round trip removes the combined
   profit. This is the same weakness seen from the cost side.
3. **The stop rule gives back credit on days the short strike is never reached.** In the base cell, 22 of 34 stops
   (65 %) are M, carrying 1766.61 of the 2983.20 USD of stop losses (59 %). That is the pattern X1 targets.
   - X1's effect is model-dependent: it changes when the model's mark triggers an exit, not what the market pays.

## 5. Limits

- **The 21 positions** were chosen by the user and cover 2026-04-02..07-30: 15 CALL, 6 PUT, none from the reference
  period. Their strikes and times are not v3's. 0DTE status is unverified.
- **No executable bid/ask** and no leg quotes while a position is held (D016).
- **All of this is on the opened 146 days.** Phase 2 would be exploration, not confirmation.

## 5a. How these numbers may and may not be used (user clarifications, 2026-12-03)

1. **0.578 is a sample median, not a correction factor.** It describes the 21 real positions only, and it must not
   be applied as a uniform pricing correction to the model or to backtest P&L.
   - The difference between April–May (0.567 and 0.607) and July (1.019) is kept as an open research question.
2. **The entry difference is not execution slippage.** Without real bid/ask quotes, model pricing error and execution
   cost cannot be separated.
   - The +0.620 entry difference must not be read as slippage.
   - It must not be counted twice: not once as a pricing correction and again as an execution cost.
3. **The 34 stops' realized net and the hold-to-expiry figure are not on the same basis.**
   - The realized −2983.20 is net of the engine's costs and exit pricing.
   - The +233.16 is gross, before costs, and settles at the 15:55 proxy.
   - The latter is a descriptive diagnostic only, not the expected gain of X1.

## 6. Options for the user's decision

1. **Phase 2 with X1 only (E020).**
   - X2 is not triggered, so E020 is the only experiment. It takes 8 runs: v3 and E020 once per cell, from a new clean
     commit.
   - It needs Task 8 (`stopTrigger` with the cross-scenario test), then Task 10.
   - The report carries the pricing caveat from §4.1.
2. **Pricing calibration first.** Collect what the pricing line is missing before Phase 2: leg quotes while a
   position is held, quotes at v3's own strikes and times, and bid/ask at fill time.
3. **M010 registration order.** M010's adverse-excursion measure uses the SPX path, not the option model, so its
   forward sample is less exposed to the pricing gap. Its P&L outputs are still exposed.

**Recommendation (Claude):**
- Approve this analysis.
- Run option 1 as the one pre-specified exploration; it is cheap and already designed.
- Treat option 2 as the main open problem: without real quotes, no strategy change can be shown to survive real
  fills.
- Leave the M010 order to the user, after this decision.

## 7. Human decision

- **2026-12-03:** approved in principle, with the clarifications in §1a and §5a. The original result files are kept
  unchanged.
- **2026-12-04: APPROVED.** The analysis and the related research records are approved and committed. The original
  result files stay unchanged: no rerun, no rescoring.
- **Next steps (user, 2026-12-03):**
  1. **M011 Phase 2 goes first, with E020 / X1 only.** X2 does not run.
     - Earlier experiments concentrated on the entry logic; E020 tests whether the existing exit logic causes
       unnecessary losses.
     - The approved X1 definition is used exactly, with no rule or parameter adjusted after Phase 1.
     - v3 and E020 run once in each of the four pricing cells, 8 runs in all.
     - Entry dates, times, sides, strikes, initial credits and every non-X1 rule stay unchanged.
     - The first strike touch must use no future data and assume no unachievable fill.
     - The simulated pricing model stays unchanged.
     - The previously approved evaluation criteria apply unchanged, and the acceptance conditions are not changed
       after E020's result.
     - All results are exploratory and do not enter formal forward validation.
  2. **What E020 must report, beyond the usual P&L metrics:**
     - the P&L change on M and L trades;
     - how many original stops are cancelled or delayed;
     - the mean loss and the largest single loss;
     - the change in holding time and in time at risk;
     - the maximum drawdown and losing streaks;
     - whether the direction of improvement agrees in all four cells;
     - whether a few large losses offset many small improvements.

     Fewer unnecessary stops do not necessarily mean lower overall risk. The report must test whether X1 only turns
     small stops into larger tail losses.
  3. **Pricing credibility is the first open problem.** It does not block E020, and the model is not changed for now.
     The 21 real trades give useful pricing diagnostics but cannot show that the model error is a stable ratio
     across market periods.
  4. **M010 stays DRAFT / DEFERRED** and is not implemented. M011 is finished first, and E020's result decides the
     next strategy research direction.
  5. **Unchanged:** forward data collection continues, and the seal arrangement and the A021/A022 formal validation
     protocol stay as they are.
