# A026 — E020 strike-touch stop (M011 X1) against v3

The full tables are in [experiments/E020/result-8d8d083.md](../experiments/E020/result-8d8d083.md) and its `.json`
(every trade of every cell).
- They were produced by `scripts/m011-exploration.py` at the registration commit `8d8d083`. They are unedited and
  were scored once.
- The design is [research/M011-v3-improvement-priorities.md](../research/M011-v3-improvement-priorities.md) (revision
  2, §6.1, §6.3 and §6.4). The registration is [experiments/E020/README.md](../experiments/E020/README.md).

**Human decision: APPROVED — E020 REJECTED (NO-GO), v3 retained** (user, 2026-12-04).
- The overall diagnosis and the NO ADVANTAGE classification are approved. A025 stays APPROVED.
- E020 is not adopted and not frozen. Its implementation (`stopTrigger`) and the original result files stay as the
  research record. The result files are unchanged.
- M011 is complete and closed.
- X1's touch distance, a stop buffer and the stop multiple are not tuned on the opened 146 days.

**Revision 1 (2026-12-04), after the user's review.** Three clarifications; the results, the classification and the
decision are unchanged:
1. **Drawdown did not worsen everywhere.** In cell 0.6-1.0, E020's max drawdown is lower than v3's in the reference
   period (601.49 against 890.16) and over the whole period (3481.76 against 3632.35). It is higher only in that
   cell's development period (3394.14 against 2807.69). Drawdown is higher in every period of the other three cells.
   §2, §9 and §11 are worded accordingly. The worst trade, the worst-5 sum, the mean loss and the exposure are worse
   in every cell and period.
2. **M is an after-the-fact label.** A stop is M when the short strike was not touched later that day, which is
   known only after the close. The M result does not show that v3's stop was unreasonable when it was taken. With
   the information available at the time, an M stop and an L stop looked alike to the mark rule.
3. **"v3's winners were not affected" is an observation of this run, not a general property.** On these data, no
   winner had a strike touch before its exit. With other data, prices or exits, a strike-touch stop could hit a
   trade that v3 closes at a profit.

## 1. Metadata

- Analysis ID: A026
- Strategy ID: `odte-spx-credit-spread`
- **Strategy versions:**
  - E020 = version 20, v3's class with `stopTrigger` STRIKE_TOUCH, strategy hash `d37e1601fc20…` (cell 1-1);
  - baseline v3, strategy hash `2401322c41b2…`, equal to D015's and A024's.
- **Runs:** 8, each made once over 2026-04-01..11-24 from a clean clone of `8d8d083` (`core.autocrlf=false`). That is
  2 labels (v3, E020) × 4 pricing cells (1-1, 0.6-0.6, 0.6-1.0, 1.0-0.6).

  | Run | Run id | SHA-256 |
  |---|---|---|
  | v3 1-1 | `20261204-060013-d34d085a` | `a4d7436e197b8b44…` |
  | v3 0.6-0.6 | `20261204-060023-f05b9151` | `6d3f56a46f6f8d41…` |
  | v3 0.6-1.0 | `20261204-060028-1334b214` | `4c9cd794a228b93a…` |
  | v3 1.0-0.6 | `20261204-060035-4d84a5fd` | `9b2fd3957e30529f…` |
  | E020 1-1 | `20261204-060041-d5e71879` | `8945b1e15d6458d7…` |
  | E020 0.6-0.6 | `20261204-060049-7a8dcb0a` | `04b0579cc86a667e…` |
  | E020 0.6-1.0 | `20261204-060056-be657814` | `0329e22dcb9d4177…` |
  | E020 1.0-0.6 | `20261204-060102-c1e00eb3` | `aae7b0555c67ae1b…` |

  - The full hashes are in the result JSON (`inputs`).
  - Every run: exit code 0, status COMPLETED, `engineCommit` `8d8d083`, `engineDirty` false, `dataHash` `cd4d8831…`
    and `pricingHash` `c702a020…`, both D015's.
  - Only the `Run` line of each CLI log was read.
- **Inputs checked before the runs (full SHA-256; the clone's file = its committed blob):**
  - v3 config `7051c9138fa8a87f53f978f3d652955119a27beb86c06ea6c5792362a40e6913`, equal to A025's record;
  - `config/pricing-models.json` `932458277ec0ab178bdc57680235cbc46d5dcce2e34372d643bf443cfe3815ce`, equal to the
    approved version (A025);
  - E004 cells: a0.6-b0.6 `3acfa61f…31dc9`, a0.6-b1.0 `18827cdb…379f9`, a1.0-b0.6 `e3696ee9…6e18b`;
  - E020 configs: v20 `df5399c8…bedee7`, a0.6-b0.6 `f2cb86b8…641fd3`, a0.6-b1.0 `b48f5258…e5d1df0c`, a1.0-b0.6
    `77654392…e24733678`;
  - D015 and A024's four v3 runs are equal to A025's record (`b46a2e17…`, `55c1a97a…`, `e8da665d…`, `6c394e38…`,
    `a06591ed…`).
- **Engine and tests:** 0.1.0-SNAPSHOT, `8d8d083`. From the clone, `./mvnw verify` ran 485 Java tests with 0
  failures, and the E020 Python tests passed (34). JAR SHA-256
  `5c068a1d7a2fd3c9939525fc7c87c8ed96e454f219c5cf2a90be8a14590a55ba`.
- **Result SHA-256:** `.md` `96c239b9e37d7e10b11659eddab60c73658101f41378e342e5be43886001ff31`, `.json`
  `35238f3be77c070f414870e1c93c459957d13bbac621dbccec4d97bc8febcdad`.
- Parent / Baseline: D015 run `20261202-184054-98cce0f1`.
- Dataset: `rawdata`, 2026-04-01..11-24 (opened data, exploration only). The data after 2026-11-24 stays sealed. No
  candle file after 2026-11-24 was read.
- Analysis Date: 2026-12-04
- Analyst / LLM Model: Claude Opus 5.5 (`claude-opus-5-5`)
- Previous Analysis IDs: A001–A025

## 2. Executive Summary

**Classification (§6.4, unchanged): NO ADVANTAGE.** There were no UNVERIFIED exits, so the classification was not
withheld.

Answers to the user's three questions:

1. **Is profitability materially better? No.**
   - Base cell: net 286.18 → 154.29 (−131.88). The mean paired daily difference is −0.90; its 95 % interval is
     −13.73..13.15.
   - Three of four cells are worse over the whole period: 0.6-0.6 −1467.41, 1.0-0.6 −1048.79, 1-1 −131.88.
2. **Is the direction consistent across the two periods and four pricing cells? No.**
   - Only cell 0.6-1.0 is positive in both periods (+107.18 and +528.33).
   - The base cell is negative in development (−295.45) and positive in the reference (+163.57).
   - 0.6-0.6 and 1.0-0.6 are negative in both periods.
   - All eight 95 % intervals include zero.
3. **Is it paid for with more tail risk, holding time and drawdown? Tail risk, mean loss and exposure: yes, in every
   cell and period. Drawdown: in most cells, not all.** It is lower in cell 0.6-1.0's reference period and whole
   period (Revision 1, item 1). In the base cell:

   | | v3 | E020 |
   |---|---|---|
   | worst trade | −189.82 | −498.56 |
   | worst-5 sum | −742.13 | −2180.51 |
   | mean loss | −87.74 | −336.50 |
   | max drawdown, development | 1058.46 | 2155.69 |
   | max drawdown, reference | 199.13 | 498.56 |
   | exposure minutes | 9770 | 14110 (+44 %) |
   | win rate (descriptive) | 0.694 | 0.892 |
   | profit factor | 1.096 | 1.038 |

**In one line:** X1 does what A025 expected on M trades, but the L trades now exit at the touch, at a much worse
mark. The two effects roughly cancel in the base cell and go negative where M trades are fewer.

## 3. Data Quality & Reliability

All checks passed before any P&L was read:
- the manifests and configs;
- v3 equal to A024's trades in every cell;
- E020's entries equal to v3's;
- the touch timing recomputed from the raw candles;
- unchanged exits where X1 cannot act;
- X1 stop times agree across the cells;
- no file after 2026-11-24.

**Late exits: none.** Every E020 stop happened at the first step at which its touch was visible. There were 0 late
exits, so 0 verified and 0 UNVERIFIED. The trace and UNVERIFIED rules had nothing to act on.

**One check had no cases.** No E020 stop happened at the same time as a v3 stop (0 "stop same time" in every cell).
The same-fill check therefore tested nothing in this run. The fill rule (mark + slippage, never the strike) rests on
the Java tests and on the engine code reviewed before registration.

## 4. Performance Analysis

| Cell | net v3 | net E020 | diff | dev diff | ref diff | stops v3 / E020 | C6 | C8 |
|---|---|---|---|---|---|---|---|---|
| 1-1 | 286.18 | 154.29 | −131.88 | −295.45 | +163.57 | 34 / 11 | yes | yes |
| 0.6-0.6 | −437.13 | −1904.55 | −1467.41 | −1238.79 | −228.62 | 38 / 13 | yes | yes |
| 0.6-1.0 | −3611.86 | −2976.35 | +635.51 | +107.18 | +528.33 | 81 / 13 | yes | yes |
| 1.0-0.6 | 2201.83 | 1153.05 | −1048.79 | −867.03 | −181.76 | 19 / 10 | yes | yes |

- C6 and C8 pass everywhere, because X1 does not change entries.
- The losing streak shortens from 4 to 2 in the base cell. The cause is that M trades become winners, not that the
  losses are smaller.

## 5. The diagnostics the user asked for (descriptive)

### 5.1 M trades: how much loss X1 removes

The 22 M trades are v3 stops whose short strike was never touched.
- X1 cancelled all 22 stops in the base cell, and all of them ended at take-profit.
- Their net went from −1766.61 to +922.95, a gain of **+2689.55** (development +1936.92, reference +752.63).
- The mean M trade went from −80.30 to +41.95. It was held 146 minutes longer on average.
- Every cell shows the same pattern:

  | Cell | M n | M diff | L n | L diff |
  |---|---|---|---|---|
  | 1-1 | 22 | +2689.55 | 12 | −2821.43 |
  | 0.6-0.6 | 24 | +1668.44 | 14 | −3135.85 |
  | 0.6-1.0 | 65 | +4757.37 | 16 | −4121.86 |
  | 1.0-0.6 | 8 | +913.47 | 11 | −1962.26 |

- No M trade became a loss in any cell. In 0.6-1.0, two M trades exited at TIME and the others at take-profit.

### 5.2 L trades: how much loss the later stop adds

The 12 L trades are v3 stops whose strike was touched after v3's stop.
- **11 stops were delayed.** The mean net went from −102.50 to −365.36 per trade. The stop came on average 95.5
  minutes later, and at most 310 minutes later. The net change is **−2891.48**.
- **1 stop was cancelled** (2026-05-06). Its touch became visible only after 15:45, so the trade left at TIME,
  −19.05, which is +70.05 against v3.
- In total the L trades lost **−2821.43** more than under v3.
- **L outweighs M in every cell except 0.6-1.0.** In the base cell, the 12 L trades cost more than the 22 M trades
  gain. Each delayed L stop loses 262.86 more than v3 on average, more than twice the mean M gain
  (+122.25).

### 5.3 v3's winning trades

**None were affected in any cell.** In the base cell, all 77 winners are unchanged, with the same exit, fill and net.
- There were no new stops and no earlier stops.
- No winner had a touch before its exit. On these data, a touch came with a mark far above 2 × credit, so v3 had
  already stopped. This is an observation of this run, not a general property (Revision 1, item 3).

### 5.4 The worst five trades (base cell, combined)

| Date | Entry | Side | E020 | v3 |
|---|---|---|---|---|
| 2026-09-28 | 10:55 | CALL | −498.56 | −106.88 |
| 2026-06-09 | 11:15 | PUT | −480.24 | −150.27 |
| 2026-06-17 | 14:05 | CALL | −428.18 | −189.82 |
| 2026-07-02 | 10:00 | PUT | −420.69 | −123.87 |
| 2026-06-22 | 10:00 | PUT | −352.84 | −90.20 |

- All five are delayed L stops. Each is 2.3–4.7 times v3's loss on the same entry.
- Four of v3's own worst five are on this list. The fifth (2026-06-01) is an M trade that became +43.30.
- The same four dates (09-28, 06-09, 06-17, 07-02) are among E020's worst five in every cell.

### 5.5 Holding time and risk exposure

**Yes, the longer holds come with a larger exposure.**
- In the base cell, E020 held 34 trades longer: 4340 minutes in total, +44 % of v3's exposure. No trade was held
  shorter.
- Of those 34 trades, 23 improved and 11 worsened, for a net of −131.88. The worst single change was −391.68.
- The extra time adds risk mainly through the L trades. Their extra 95.5 minutes on average ended at the strike.

### 5.6 Does the improvement depend on a few extreme trades?

The pattern is the reverse.
- **The gains are many and small.** In the base cell, 23 trades improved, by +2759.60 in total.
- **The losses are few and large.** 11 trades worsened, by −2891.48 in total.
- The flag "few large losses offset many small gains" is **yes** for the base cell (combined and development), for
  0.6-0.6 in every period, and for the 1.0-0.6 reference period.
- Without its three largest gains the base cell is −643.78. Cell 0.6-1.0 stays positive (+252.13), the only cell that
  does.

### 5.7 All 111 trades (base cell)

| v3 class | exit change | n | diff |
|---|---|---|---|
| not stopped by v3 | unchanged | 77 | 0.00 |
| M | stop cancelled | 22 | +2689.55 |
| L | stop delayed | 11 | −2891.48 |
| L | stop cancelled | 1 | +70.05 |
| **total** | | **111** | **−131.88** |

The per-trade list is in the result `.md` for the base cell and in the `.json` for all cells.

## 9. Diagnosis

1. **X1 removes the M losses, as A025 expected.**
   - It turns the 22 M stops into take-profits in the base cell. M is an after-the-fact label. It does not show that
     these stops were unreasonable when they were taken (Revision 1, item 2).
   - It left v3's winners untouched in this run.
2. **X1 turns small L stops into large tail losses. This is what A025 §3.3 warned about.**
   - When the short strike is reached, the spread is close to at-the-money. The loss at that point averages 3.6
     times v3's loss at its 2 × credit stop (−365.36 against −102.50).
   - On these 11 trades the later exit costs more than the M trades gain.
3. **The result depends on the pricing model.**
   - Only cell 0.6-1.0 gains. There, entries are priced low relative to marks, so v3's mark stop fires often (81
     stops, 65 of them M).
   - Where the M share is lower (1.0-0.6 fails A025's X1 gate), X1 is clearly negative.
   - This connects E020 to A025's open problem, the credibility of the pricing model. It is not evidence for X1.
4. **The tail cost appears in every cell and both periods.**
   - The worst trade, the worst-5 sum, the mean loss and the exposure are worse everywhere.
   - The base cell's drawdown roughly doubles in both periods.
   - Max drawdown is not worse everywhere: it is lower in cell 0.6-1.0's reference period and whole period (Revision
     1, item 1).

## 10. Known limits

- **Opened data and model prices.** E020 is exploratory. The marks at a strike touch are model marks; real fills near
  the strike in a fast market could be worse, which would make the L losses larger.
- **Few L trades.** 12 L trades drive the result. Their losses are concentrated on four dates that are the same in
  every cell.
- **The same-fill check had no cases** (§3).
- **No late exits.** The trace and UNVERIFIED rules were not exercised by this run.

## 11. Next step (options, the user decides)

- **Assessment: E020 shows NO ADVANTAGE.** It does not improve profitability consistently. It adds tail risk and
  exposure in every cell, and drawdown in every cell except 0.6-1.0's reference and whole period. v3 remains the
  official baseline.
- **Options:**
  1. **Close X1 (E020 not adopted).** Record it in `lessons-learned.md`: on these data, a mark stop that is sometimes
     unnecessary is cheaper than waiting for the strike.
  2. **Do not tune X1 on the opened 146 days.** For example, a buffer before the strike, or a touch-plus-mark rule.
     Any such variant would be fitted to these four L dates.
  3. **Return to the open priorities in A025 §7**, in the order the user sets: pricing credibility first, and forward
     data collection under the A021/A022 protocol.
- No other experiment is started without the user's decision.
