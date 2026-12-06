# A032 — M018: 14:00 Entry Cutoff, one scoring

**Human decision: APPROVED (user, 2026-12-05).** Approval was given in advance in the Phase 2 Coverage Review
decision, on condition that the formal scoring and every check pass; they did. M018 is **CLOSED — MIXED /
INSUFFICIENT REACH**.
- **INSUFFICIENT REACH** is the main limitation. It sits next to the formal label and does not replace it.
- **Accepted (2026-12-05):** design revision 2, the final R1–R7, R7 DESCRIPTIVE ONLY, the R5 combined drawdown, the
  entry EM and credit definition checks, the outcome-free metadata projection, the tests (67 M018, 1254 in
  `scripts/`), the mutation test (41 killed, 1 equivalent), the provenance verification and the one coverage.
- No research phase is rerun. No definition, criterion, period, cutoff or classification rule is changed.

**Formal result (design §7, fixed in advance): MIXED.**
- R2 fails by construction: the reference period has no REMOVED trade.
- R4 fails: without the one large loss, the remaining REMOVED trade was a winner.
- R3, R5 and R6 pass.
- The sample is 2 of 111 trades, both development-period CALLs. Every economic reading below is exploratory and
  descriptive.

**The record:** all files are in `research/M018/`, unedited and set read-only after they were written.

| Step | File | SHA-256 |
|---|---|---|
| Coverage, once | [coverage-b716d56.md](../research/M018/coverage-b716d56.md) / `.json` | json `17706267857822c40455e42947986d0500d05241d235801d3901405ae9f8af73`, md `63dba51b3ce64bcae3662414570624ca981c0689fa1a10b7c082f3d6752a9e53` |
| Scoring, once | [score-b716d56.md](../research/M018/score-b716d56.md) / `.json` | json `922886c9f8ddad069066215db1b1c0be199f5453a0ae5a205c4a6dae59f90186`, md `5e80595971c7ab1e38254c0c3847bb54631ed0b9d7c525ec07a56331ba8d8959` |
| Descriptive report tables | [score-b716d56-report-tables.md](../research/M018/score-b716d56-report-tables.md) / `.py` | md `2339e1e1e7403d0be0f06fc69e76ffa022f66e5342a273ed1a00d3eea3502f11`, py `05114e8062c49ae1a474805e4a6486f00d7f380d07ed7274176cde405084bfc9` |
| Report tables verification | [score-b716d56-report-tables-verification.md](../research/M018/score-b716d56-report-tables-verification.md) / `.py` | md `b8c51ed99cef8875612043091040eb16804cc801b9fcfba18d70d966318946a0`, py `6f0b134543fefb6ec057fdf78df3a043444e2fdbefc28e3abb5911f63c6635c9` |
| Implementation mutation test | [implementation-mutation-test.md](../research/M018/implementation-mutation-test.md) / `.py` | committed in `b716d56` |

- **Coverage and scoring:**
  - Each was produced once by `scripts/m018-entry-cutoff.py`, from a clean clone of `b716d56` with
    `core.autocrlf=false`.
  - The clone was clean, including ignored files, before and after every run. Outputs were written outside the clone.
  - Scoring was bound to the approved coverage by SHA-256.
- **Report tables:**
  - They come from `score-b716d56-report-tables.py`, which reads only the score and coverage records, both pinned by
    SHA-256. It reads no run file and recomputes no signal, price or classification.
  - It checks the pins, structure, identities and grouping, and the entry facts across the four cells, **before** it
    reads any group-specific field. This applies the lesson from the M017 report tables.
- **Report tables verification:**
  - **35 of 35 cases PASS:** the formal output was reproduced byte for byte, and every invalid input stopped through
    a controlled check with no output.
  - A first trial run hung in Python's `platform.system()`, a Windows WMI query, before it wrote its record. That
    call was replaced by `sys.platform` before the formal run. The verification logic was not changed.
- **Design:** [research/M018-entry-cutoff-1400.md](../research/M018-entry-cutoff-1400.md), revision 2, frozen. Bound
  SHA-256 `27880906c94475db30f10f87d99193b41063b8deacd7e6c1dbfa9bd78f1efda9`, unchanged since the runs.

## 1. Metadata

- **Analysis ID:** A032.
- **Strategy:** `odte-spx-credit-spread`. v3 stays the official baseline.
- **Category:** RESEARCH (entry timing constraint). Exploratory, on opened data (2026-04-06 … 2026-11-24). It is not a
  backtest, and it proposes no candidate.
- **Method:** a Remove-only counterfactual. Entries at or after 14:00 are removed and the day becomes NO_TRADE, with
  no replacement trade. Earlier positions keep v3's TP / SL / 15:45 exit. The design (§4.2) shows the removal is exact
  for v3, which runs each day independently with at most one trade per day.
- **Implementation:** `b716d5612ae696358728ef853ceab5d4db32d2b9`.
- **Provenance (one chain):**
  - **Code:** commit `b716d56`; design `27880906…`; 14 project scripts bound, including `m018-entry-cutoff.py`
    `990de3e4…`, `m017-late-session-risk.py` `ad05d7a1…` and `m016-conditional-early-exit.py` `1581a903…`. Before
    each run, each bound script was checked equal to its committed blob.
  - **Inputs:** they matched the pinned values:
    - runs: 1-1 `55c1a97a…`, 0.6-0.6 `e8da665d…`, 0.6-1.0 `6c394e38…`, 1.0-0.6 `a06591ed…`;
    - configs: `7051c913…`, `3acfa61f…`, `18827cdb…`, `e3696ee9…`;
    - pricing configuration `93245827…`; expiration 16:00.
  - **Valid days:** 146 (2026-04-06 … 2026-11-24), list SHA-256 `c979126c…`, taken from each pinned run's
    `dataDates` minus its `dataErrors`. They are identical in the coverage and score records.
  - **Chain:** scoring checked the coverage record's SHA-256 (`17706267…`), that its code binding was identical, that
    its inputs and valid days were identical, and that its status was COMPLETE.
  - **Not run:** no backtest, no probe, no JAR build, no new raw data, no sealed data.
- **Environment:** Python 3.12.10, numpy 1.26.4.

## 2. Coverage, as accepted (2026-12-05)

- **Identities:** the trade identities are identical in all four pricing cells.
- **Counts:** 111 original trades on 146 valid days; RETAINED 109, REMOVED 2 (1.8 %).
  - Development: 2 REMOVED of 69 trades.
  - Reference: 0 REMOVED of 42 trades.
  - By side: 2 CALL, 0 PUT. C6 PASS.
- **REMOVED trades:**
  - 2026-06-17, CALL, 14:05, short 7485, long 7495;
  - 2026-08-04, CALL, 14:10, short 7765, long 7775.
- **Entry-time concentration:**
  - 59 of 111 entries are at 10:00.
  - The latest RETAINED entry is at 13:05.
  - There are no entries at 13:10–13:55 and none at 14:15–15:00. Only 2 entries are at or after 14:00.

## 3. Trade-record verification at scoring (design §6.0)

These checks run inside the scoring. Each would have stopped it with no classification on failure, and all passed:
- **Entry ≤ exit ≤ 16:00** for all 444 records (111 × 4 cells), each with a finite net P&L.
- **Same trading day:** the records carry one date (the replayed day) and a time-of-day exit, with no separate exit
  date field. "Same day" is therefore the check above plus the engine's per-day replay (source-level evidence, design
  §4.2). An `exitDate` field, had one existed, would have been required to equal the date.
- **At most one trade per valid day** in each cell, and every trade on a valid day.
- **RETAINED trades unchanged:** a deep comparison after every measure against a copy taken before scoring. The
  candidate is exactly v3's RETAINED records.
- **REMOVED identities** (date, side, entry, short and long strike) equal the coverage record in every cell.
- **Credit definition (base cell):** entry fill + slippage equals the model price within 10⁻⁹ for all 111 trades.
  In every cell the credit verified for all 111 trades (`creditVerified` true for 2 of 2 REMOVED and 109 of 109
  RETAINED trades).
- **Code and design** unchanged during the run.

## 4. Formal result (design §7)

| Criterion | Result | Detail (base cell 1-1 unless stated) |
|---|---|---|
| R1 Identity and Integrity Gate | PASS | §3 |
| R2 Base Cell Improvement | **FAIL** | REMOVED net: development −151.48 (< 0), **reference 0.00 (no REMOVED trade: fails by construction)**, combined −151.48 (< 0) |
| R3 Pricing Scenario Agreement | PASS | combined REMOVED net < 0 in 4 of 4 cells: 1-1 −151.48, 0.6-0.6 −98.89, 0.6-1.0 −260.76, 1.0-0.6 −65.11 |
| R4 Single-loss Robustness | **FAIL** | without the largest loss (2026-06-17, −189.82) the REMOVED net is **+38.34** (not < 0) |
| R5 Drawdown Non-deterioration | PASS | max DD candidate / v3: development 868.64 / 1058.46, reference 199.13 / 199.13, combined 868.64 / 1058.46 |
| R6 Trade Frequency | PASS | 109 of 111 retained (≥ 89) |
| R7 Descriptive Path Risk | descriptive, not classified | §6 |

**Classification: MIXED.** Following the design's order:
1. There was no STOP.
2. ADVANTAGE was not reached, because R2 and R4 fail.
3. The base combined REMOVED net, −151.48, is < 0, so the label is MIXED.

The flags were NO_REMOVED_TRADE_IN_REFERENCE (base cell). The largest REMOVED loss is 2026-06-17 in all four cells.

## 5. The two REMOVED trades (report tables)

### 5.1 Entry facts (identical in all four cells, checked)

| | 2026-06-17 | 2026-08-04 |
|---|---|---|
| Period, side, entry | development, CALL, 14:05 | development, CALL, 14:10 |
| Short / long strike (width 10) | 7485 / 7495 | 7765 / 7775 |
| Time left to 16:00 / to the 15:45 exit | 115 / 100 min | 110 / 95 min |
| Actual short-strike distance at entry (SPX points) | 22.18 | 22.19 |
| entryEmPts = remaining EM to 16:00 (points) | 42.86 | 42.82 |
| Distance / entry EM | 0.517 | 0.518 |
| M017 EMrem / distance ÷ EMrem | 42.86 / 0.517 | 42.82 / 0.518 |

- **entryEmPts:** it is the **remaining** expected move from the entry to the 16:00 close (engine formula, entry SPX
  and VIX). It is not a full-day EM.
- **Relation to M017's EMrem:** it agrees with EMrem within 10⁻⁶ for both trades. They are one measure, not two
  independent risk indicators.

### 5.2 Credit and cost

- **Definitions:**
  - Gross credit = the cell's entry fill + entry slippage.
  - Net entry credit = the cell's entry fill.
  - Round-trip cost = the uniform assumed burden from the configuration: 2 × slippage 0.05 × 100 + 4 × commission
    0 = **10 USD per spread**. It is not the fee actually charged on a settled close, and it is never deducted from
    the recorded net P&L again.
- All credits verified against min(width, a × model price).

| Trade | Cell | Gross credit (USD) | Net entry credit (USD) | Gross / width | Net / width | Cost / gross | Cost / net |
|---|---|---|---|---|---|---|---|
| 2026-06-17 | 1-1 | 54.29 | 49.29 | 5.4 % | 4.9 % | 18.4 % | 20.3 % |
| 2026-06-17 | 0.6-0.6, 0.6-1.0 | 32.57 | 27.57 | 3.3 % | 2.8 % | 30.7 % | 36.3 % |
| 2026-06-17 | 1.0-0.6 | 54.29 | 49.29 | 5.4 % | 4.9 % | 18.4 % | 20.3 % |
| 2026-08-04 | 1-1 | 52.10 | 47.10 | 5.2 % | 4.7 % | 19.2 % | 21.2 % |
| 2026-08-04 | 0.6-0.6, 0.6-1.0 | 31.26 | 26.26 | 3.1 % | 2.6 % | 32.0 % | 38.1 % |
| 2026-08-04 | 1.0-0.6 | 52.10 | 47.10 | 5.2 % | 4.7 % | 19.2 % | 21.2 % |

**For comparison: the 109 RETAINED trades** (base cell, median and range, all valid, none UNKNOWN):
- gross credit 64.26 USD (49.68 … 83.35);
- cost / gross 15.6 % (12.0 … 20.1 %);
- cost / net 16.9 % (12.8 … 22.4 %);
- time to 16:00: 360 min (175 … 360);
- raw distance 51.94 pts (31.91 … 149.63);
- entry EM 74.20 pts (54.81 … 116.05);
- distance / entry EM 0.698 (0.558 … 1.289).

The record flag `belowMinCredit` (model price < `minCredit` 0.75, not enforced in v3) is true for both REMOVED trades
and for 103 of 109 RETAINED trades. It does not separate them.

### 5.3 Actual holding period (A: entry to the trade's own exit)

| Trade | Cell | Exit reason | Hold (min) | Net P&L (USD) | MAE (USD) | Max move toward short (pts / × entry EM) | Proxy min. distance (pts) | Touched short strike (`breached`) |
|---|---|---|---|---|---|---|---|---|
| 2026-06-17 | 1-1 | STOP_LOSS | 5 | −189.82 | 184.82 | 19.07 / 0.445 | 3.11 | no |
| 2026-06-17 | 0.6-0.6 | STOP_LOSS | 5 | −117.89 | 112.89 | 19.07 / 0.445 | 3.11 | no |
| 2026-06-17 | 0.6-1.0 | STOP_LOSS | 5 | −211.54 | 206.54 | 19.07 / 0.445 | 3.11 | no |
| 2026-06-17 | 1.0-0.6 | STOP_LOSS | 5 | −96.18 | 91.18 | 19.07 / 0.445 | 3.11 | no |
| 2026-08-04 | 1-1 | TAKE_PROFIT | 80 | +38.34 | 31.07 | 12.75 / 0.298 | 9.44 | no |
| 2026-08-04 | 0.6-0.6 | TAKE_PROFIT | 80 | +19.01 | 20.64 | 12.75 / 0.298 | 9.44 | no |
| 2026-08-04 | 0.6-1.0 | STOP_LOSS | 5 | −49.22 | 44.22 | 4.87 / 0.114 | 17.32 | no |
| 2026-08-04 | 1.0-0.6 | TAKE_PROFIT | 35 | +31.07 | 0.00 | 6.01 / 0.140 | 16.18 | no |

- **Exit reason and net P&L** are the original v3 exit reason and net P&L of each cell.
- **Proxy minimum distance:** a record-derived proxy (raw distance − max move toward the short strike). It agrees
  with `breached` in every row and does not replace it.
- **2026-06-17:** stopped 5 minutes after entry in every cell, after SPX moved 19.07 points toward the short strike.
- **2026-08-04:** the outcome depends on the pricing cell. In 0.6-1.0 it stopped after 5 minutes, on a smaller move
  than the take-profit cells saw later. The same market path gives different exits under different pricing
  assumptions (as on 2026-04-15 in A031).

### 5.4 Fixed horizon market path (B: 60 minutes after entry, may lie after the exit)

| Trade | Distance to short strike at +60 min (× entry EM) | Near (≤ 0.5 EM) |
|---|---|---|
| 2026-06-17 | 0.304 | yes |
| 2026-08-04 | 0.242 | yes |

This is a market-path observation, not the trade's holding risk: 2026-06-17 had already exited after 5 minutes.

## 6. R7 path risk (descriptive; base cell, combined)

| Block | Measure | REMOVED | RETAINED | Fisher p |
|---|---|---|---|---|
| A holding period | stop rate | 1 / 2 (0 unknown) | 33 / 109 (30.3 %, 0 unknown) | 0.521 |
| A holding period | short-strike touch rate | 0 / 2 | 1 / 109 | 1.000 |
| B fixed horizon | near strike at +60 min | 2 / 2 | 14 / 109 (12.8 %) | 0.020 |

- With 2 REMOVED trades, Fisher's exact test has almost no power, and the four cells are not independent tests. The
  p-values describe the counts and are not evidence of a late-entry effect.
- The 2 of 2 near-strike rate at +60 min matches the smaller entry distance in EM (§5.1). It is a single
  observation pair, confounded with the day.

## 7. Economic effect

| Cell | Period | v3 net | Candidate net | Difference | Mean daily diff. (interval) | v3 max DD | Cand. max DD | Trades v3 → cand. |
|---|---|---|---|---|---|---|---|---|
| 1-1 (base) | development | −475.14 | −323.66 | +151.48 | +1.59 (−2.81 … 4.40) | 1058.46 | 868.64 | 69 → 67 |
| 1-1 (base) | reference | 761.32 | 761.32 | 0.00 | 0.00 | 199.13 | 199.13 | 42 → 42 |
| 1-1 (base) | combined | 286.18 | 437.66 | +151.48 | +1.04 (−1.83 … 2.86) | 1058.46 | 868.64 | 111 → 109 |
| 0.6-0.6 | combined | −437.13 | −338.25 | +98.89 | +0.68 (−1.07 … 1.75) | 774.74 | 656.85 | 111 → 109 |
| 0.6-1.0 | combined | −3611.86 | −3351.10 | +260.76 | +1.79 (−1.45 … 3.57) | 3632.35 | 3371.59 | 111 → 109 |
| 1.0-0.6 | combined | 2201.83 | 2266.94 | +65.11 | +0.45 (−1.08 … 1.53) | 482.22 | 402.53 | 111 → 109 |

- **Reading the table:**
  - Difference = candidate − v3 = −REMOVED net.
  - The interval is the scoring's descriptive bootstrap over all 146 valid days. It includes 0 in every cell.
  - Development and reference rows of the other cells are in the report tables. In every cell the reference period
    is unchanged.
- **Base profit factor:** 1.10 → 1.16.
- **Drawdown:** the drawdown reduction in each cell equals the 2026-06-17 loss of that cell, or both losses in
  0.6-1.0 (−260.76).
- **Single-trade contribution:**
  - **2026-06-17** is the largest REMOVED loss in all four cells and accounts for 75.6–86.1 % of the absolute REMOVED
    contribution.
  - **Without it**, the REMOVED net is +38.34 (1-1), +19.01 (0.6-0.6), −49.22 (0.6-1.0) and +31.07 (1.0-0.6). In
    three of four cells, removing the remaining trade would have cost money. R4 (base) fails.
- **Four pricing scenarios:** all four agree in sign on the combined result (R3), and the agreement rests on the same
  stop loss on 2026-06-17. The cells re-price the same two market trades and are not four independent confirmations.

## 8. Credit and risk interpretation (descriptive; no general claim)

- **Credit:**
  - Both late entries received a lower gross credit (54.29 and 52.10 USD in 1-1) than the RETAINED median (64.26).
    Their uniform cost burden was a larger share of the credit (18.4 % and 19.2 % against a median of 15.6 %).
  - Both lie inside the RETAINED range: the lowest RETAINED credit is 49.68, and the highest cost share 20.1 %.
- **Distance and time:**
  - At entry both were much closer to the short strike: 22 points against a median of 52, and 0.52 EM against 0.70.
    Both were below the lowest RETAINED values.
  - Both had a third of the RETAINED median time to expiry.
- **Which trade drove the result:** the lower credit did not decide the outcome. The result rests on one fast stop
  (2026-06-17), which the low credit would not have prevented. The other late trade was a winner in three cells.
- **What cannot be concluded:**
  - With 2 trades, nothing can be concluded about the distribution of late-session credit, distance or risk.
  - The data does not show that the credit of a fixed-delta spread necessarily falls with time of day.
  - Time of entry is confounded with the kind of day that produces a late setup (design §8).

## 9. Entry-time concentration (with M017)

- **Observed (coverage):**
  - 59 of 111 v3 entries are at 10:00.
  - The latest RETAINED entry is at 13:05.
  - There are no entries at 13:10–13:55, and only 2 entries at or after 14:00 (none after 14:10).
- **M017 (A031):** only 4 of 111 base-cell positions were still open at 15:00.
- **What follows:** for the current v3, both new late-session entries and late-session positions are rare. Rules
  that act on late-session time can therefore change the current v3 only a little.
- **What does not follow:** another strategy version may distribute its trades differently. No other cutoff (13:00,
  13:30, 14:30 or any other) was tested or is proposed.

## 10. Limitations (to keep with the result)

- **INSUFFICIENT REACH:**
  - Only 2 of 111 trades were affected, both CALLs and both in development.
  - Reference has no affected trade, so there is no cross-period evidence. Its unchanged result is not an
    improvement.
- **Prior exposure:** the outcome of one of the two trades (2026-08-04, take-profit in 1-1 and 0.6-0.6) was partly
  known from A031 before scoring. It was neither excluded nor targeted.
- **Not independent samples:** the four pricing cells use the same market trades.
- **Confounding:** time of entry and day type are confounded, as are remaining time and the fixed 15:45 exit.
- **Record format (accepted, not changed):** `git diff --check` reports "new blank line at EOF" for
  `coverage-b716d56.md` and `score-b716d56-report-tables.md`, because their renderers end with an empty line. The
  bytes are bound by SHA-256 and kept as written, as for the M015 and M016 records.
- **Model data:** model prices, not quotes. Path fields come from five-minute candles. The round-trip cost is a
  uniform assumption.
- **Exploratory data:** opened, much-studied historical data. Nothing here is prospective validation.
- **What M018 cannot claim:**
  - that entries after 14:00 are necessarily unfavourable;
  - that a 14:00 cutoff is validated;
  - that late trades generally have lower credit or higher risk.
- **What M018 can evaluate:** only the actual economic effect of a fixed 14:00 entry cutoff on the current v3 and the
  current historical sample.

## 11. What this does not change

- v3 stays the official baseline.
- The entry time window (10:00–15:00) and the 15:45 Mandatory Exit are unchanged.
- No new candidate and no E-series experiment are created. M016 and M017 are not combined.
- The A021/A022 protocol and the seal are unchanged; no sealed data was read. Track B is unaffected.
- M019, M020 and M021 stay BACKLOG.

## 12. Decision (user, 2026-12-05)

- **A032:** APPROVED, given in advance on condition that the scoring and every check pass.
- **M018:** CLOSED — **MIXED / INSUFFICIENT REACH**. ADVANTAGE was unreachable, because the reference period has no
  REMOVED trade. R2 was not changed and the acceptance standard was not lowered. Scoring was run once to keep a
  complete record.
- **What stays:** the 14:00 Entry Cutoff is kept as a studied, independent design direction with its full results.
  The code stays as a diagnostic tool.
- **No follow-up:** no strategy candidate, no change to v3, no other cutoff, no parameter search.
