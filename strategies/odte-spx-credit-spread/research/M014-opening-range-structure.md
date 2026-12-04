# M014 — Opening Range Structure (Track A); E021 — Opening Range Midpoint Guard

- **Status: Phase 2 APPROVED (Implementation Review, 2026-12-04); scoring script ready; Phase 3 approved in
  principle, formal run waiting for the Pre-run Review** (2026-12-04).
  - §11 records the review decisions, including the approved `DayData.candleTimes` adjustment and its constraints.
  - §12 gives the scoring script and its operational definitions of §6, which are unchanged.
- Phase 2 DONE — implementation and tests (2026-12-04).
  - The user APPROVED Phase 1's result and Phase 2 (2026-12-04).
  - §9 records the implementation, the 30 new tests, the v3 regression (identical in all four cells) and the
    consistency with the coverage definition.
  - §10 registers the Phase 3 run manifest and the fixed group analysis (Group A 9 / Group B 15), before any new P&L
    read.
  - No v21 run exists.
- Phase 1 DONE — coverage ALL PASS (A1–A5) (2026-12-04).
  - The user APPROVED design revision 1 and A1–A5 (2026-12-04) and authorized Phase 1: one outcome-free coverage
    count. No guard implementation, v3 change, backtest or commit.
  - The result is `M014/coverage.md` / `.json` (the record), summarized in `M014/coverage-summary.md`.
    - All 111 v3 entries are covered (FULL 52, SHORT 59).
    - 24 are blocked: development 18, reference 6.
    - 15 of the blocked trades are on the VWAP side, and all 9 counter-VWAP entries are among the blocked.
    - The independent count agrees.
  - Phase 2 (engine implementation) and Phase 3 (runs and scoring) each need separate approval.
- Revision 1 was written as a design for review. At that time nothing had been implemented, read, counted or
  backtested, and every number in §1 came from existing approved records.
  - v3 stays the official baseline. M012 is CLOSED — NO SIGNAL, E020 is REJECTED, and M013 is BACKLOG / DEFERRED.
    The A021/A022 protocol is unchanged. Sealed data stays untouched.
- **Revision 1 (user, 2026-12-04):** when the 09:30 bar is missing, the 09:35 bar is the first bar of the opening
  range.
  - This follows the data policy of 2026-12-02 ("without a 09:30 bar the 09:35 bar is the first bar").
  - The range still ends with the 09:55 bar, so it is always known at 10:00. There is no 09:35–10:05 window.
  - The two range types are labelled and reported separately (§3).
- **Track A** (strategy experiments on v3) keeps its records here.
  - Track B (market opportunity research, run separately) may share conclusions. Its results never change a rule,
    threshold or criterion registered here.
  - Shared historical data is not independent validation.

## 1. Review of the proposal

| # | Finding | Source | Consequence |
|---|---|---|---|
| F1 | **Coverage.** 77 of 148 files start at 09:35, and 59 of v3's 111 entries fall on those days. With the 09:35 fallback these days are usable, so coverage can approach all days and entries. | D013a (`e876782`) | The guard can act on almost every v3 trade. |
| F2 | **Two range types.** A FULL range (09:30–09:55, 30 minutes, 6 bars) and a SHORT range (09:35–09:55, 25 minutes, 5 bars) are mixed. The SHORT range misses the first 5 minutes, often the most active, so it tends to be narrower and its Mid can differ. | definitions | The type is part of every record. Results are reported by type, and width is never compared across types. |
| F3 | **The engine's existing opening range cannot be reused.** `DiagnosticFacts.openingRange` takes six consecutive bars from the first bar, which on 09:35 days is 09:35–10:05 and is known only at 10:05. M002's `openingRangeEm` result uses that definition. | code; A016 | E021 needs a new fact with the end fixed at 09:55. The existing fact stays unchanged, so v3's trace does not move. |
| F4 | **Strong prior of overlap with VWAP.** v3 gives 2 of its 5 threshold points to the same direction (CALL when SPX < VWAP, PUT when SPX > VWAP). v3's side matched the VWAP side on 62 of 69 development entries (M001 A2). In M002, VWAP deviation, change from the open and range position were pairwise redundant, with range position at ρ ≥ 0.95 to VWAP deviation. | config; A015; A016 | E021 will mostly fire where OR Mid and VWAP sit on opposite sides of SPX, plus the few counter-VWAP trades. Few affected trades are expected. |
| F5 | **At 10:00, SPX is always inside the range.** The decision price is the close of the 09:55 bar, which belongs to both range types. "Above" and "below range" can occur only from 10:05. | definitions | At 10:00 the guard reads where the 09:55 close sits in the morning range, close in kind to the change from the open. |
| F6 | **Weak prior evidence.** Price location had no directional value: VWAP deviation NONE and change from the open WEAK (M002), direction NO EDGE (M001), swing structure NO SIGNAL (M012). E021's real question is side-specific adverse risk, which is M010's topic (DEFERRED). | A015, A016, A027 | The hypothesis is clear and falsifiable, but expectations should be low. |
| F7 | **The opened 146 days have been reused many times.** E019 removed 7 trades and was uninformative (A024). M006 showed that differences of a handful of trades cannot be detected. | A020, A024 | The best possible outcome of E021 is a screen pass for forward validation. |

**Assessment**
- Remove-only is the right mechanism, and E019's gate infrastructure already implements it.
- The hypothesis is clear enough to test.
- With the fallback, coverage is no longer the main constraint, and the guard can also act in forward data. The
  binding constraint is now VWAP redundancy (F4). It can be measured cheaply and outcome-free, before any P&L.
- **Recommendation:** do the outcome-free count (Phase 1) with stop rules fixed now. If it stops E021, accept that
  rather than adjusting the definition.

## 2. Hypothesis (E021)

- **Sample:** v3's final OPEN decisions on days with a COMPLETE opening range of either type.
- **Statement:** trades on the side against SPX's location relative to OR Mid have worse price-path risk and worse
  simulated P&L than the other covered trades. "Against" means a CALL with SPX > OR Mid, or a PUT with SPX < OR Mid.
- **Test:** removing them, with no replacement, improves v3 consistently.
- **What it does not claim:** that above Mid means an uptrend, or below Mid a downtrend.
- **How it can fail:** the removed trades are not worse, or too few are removed to tell.

## 3. Definitions (fixed; no alternatives computed)

**The range**
- **First bar:** the bar labelled 09:30 if the file has one. Otherwise, if the file's first bar is labelled 09:35,
  that bar is first.
- **Bars:** every bar from the first bar to the bar labelled 09:55, consecutive, present and valid by the engine's
  existing bar validity rule. That is six bars (type **FULL**) or five bars (type **SHORT**).
- **Values:** OR High is their maximum high, and OR Low their minimum low.
- **Availability:** a bar labelled L is usable from step L + 5, so both types are first known at **10:00**. The 10:00
  bar and later bars are never part of the range.
- **Derived values:**
  - OR Mid = (OR High + OR Low) / 2;
  - OR Width = OR High − OR Low;
  - OR Position = (SPX − OR Low) / OR Width.
- **Fallback scope:** the fallback applies only when the 09:30 bar is absent from the file. A 09:30 bar that is
  present but invalid gives UNKNOWN; it is not replaced by 09:35.

**SPX at the decision step**
- It is the engine's `spx` fact, the close of the valid T − 5 bar. This is the same value v3's rules use.

**Status**
- COMPLETE (FULL or SHORT).
- Otherwise UNKNOWN, with one reason:
  - `NO_OPENING_BAR` (the first bar is neither 09:30 nor 09:35);
  - `MISSING_BAR` (a gap between the first bar and 09:55);
  - `INVALID_BAR`;
  - `ZERO_WIDTH` (OR Width = 0);
  - `NO_SPX`.
- No 09:35–10:05 window, no interpolation and no raw-data change.

**Guard**
- BLOCK a CALL if SPX > OR Mid, and a PUT if SPX < OR Mid. The rule is the same for both types.
- SPX = OR Mid keeps v3's decision.
- UNKNOWN keeps v3's decision, and the reason is recorded.
- Comparisons are exact, like the engine's rules.

**Position categories:** above range, upper half, Mid (exact equality only, with no band, so no parameter is added),
lower half and below range. They are descriptive only. Only Mid enters the guard.

## 4. Mechanism and implementation (after approval of Phase 1's result)

**The guard**
- It is remove-only and acts only on v3's final OPEN, as E019's gate did.
  - A blocked trade is cancelled and the day is closed: no replacement, no side switch.
  - Every retained trade is unchanged: time, side, strikes, fill, TP, SL, time exit, weights, threshold and pricing.
- **Where it goes:**
  - a new opening-range fact class (with the type and UNKNOWN reason) and a gate policy that reuse the
    `ExpansionGatePolicy` / `ExpansionGate` pattern;
  - configuration version 21, experimental and not official;
  - `DiagnosticFacts` is not changed, and there is no core change.

**Required synthetic tests**
- A 09:30 day gives FULL (6 bars), and a 09:35 day gives SHORT (5 bars). Both are known at 10:00.
- The 10:00 bar is never part of either range.
- A present but invalid 09:30 bar gives UNKNOWN, with no fallback.
- A day starting at 09:40 gives `NO_OPENING_BAR`.
- Each UNKNOWN reason is produced.
- A tie keeps the trade, and zero width gives UNKNOWN.
- The real-time endpoint gives the same result as the replay.

**Identity checks (Phase 3)**
- In all four cells, the retained trades equal v3's field for field.
- The blocked set equals Phase 1's count exactly. Otherwise E021 stops.

## 5. Phase 1 — outcome-free coverage count (no engine change)

- **Inputs:**
  - an extraction from A024's base run: per entry, the date, entry time, side, `spx` and `spxVsVwapPct` at the entry
    step;
  - the bars labelled up to 09:55 of the 146 valid days (guarded reader, files bound by SHA-256).
- **Never read:** P&L, exits, strikes, M/L labels, or any bar after 09:55.
- **Report**, by development, reference and combined, and **by range type** (FULL, SHORT):
  1. days with a COMPLETE range, and UNKNOWN by reason, out of 148 files and out of the 146 valid days;
  2. v3 entries covered, out of 111;
  3. blocked trades by side (CALL / PUT) and by entry time (10:00, 10:05–10:55, 11:00 and later);
  4. the position category of every covered entry;
  5. OR-side against VWAP-side agreement at covered entries (2 × 2), and the blocked trades split into those where
     v3's side agreed with the VWAP side and those where it did not;
  6. OR Width / `emDay` by type, descriptive and never pooled across types.
- **Independent check:** a second, independently written count must agree.

**Coverage acceptance criteria.** These are fixed now, before any count. All must pass; otherwise E021 STOPS.

| # | Criterion | Reason |
|---|---|---|
| A1 | Integrity: FULL days equal D013a's 71 files with a 09:30 bar (less any UNKNOWN, each with its reason); the SHORT days are among D013a's 77; no range uses a bar after 09:55; the second count agrees | a correct definition |
| A2 | At least 80 % of v3's entries covered in each period | the fallback should make almost every day usable |
| A3 | At least 10 blocked trades combined, and at least 4 in each period | E019's 7 removed trades were uninformative |
| A4 | At least 5 blocked trades on which v3's side agreed with the VWAP side | otherwise E021 is mostly a counter-VWAP veto, which is a different hypothesis that duplicates v3's VWAP rule |
| A5 | At most 50 % of covered entries blocked | a guard removing most covered trades is "trade less", not a risk guard |

**Notes and stop rule**
- The split of blocked trades by type is reported, not judged. The sample is too small for a per-type criterion.
- On a STOP, E021 is recorded as STOPPED AT COVERAGE.
- Nothing is changed after a stop: no Mid band, no thirds, no other window, no width condition, no type-specific
  rule.

## 6. Phases 2–3 — implementation, runs and one scoring (each approved separately)

- **Runs:** v3 and v21 in the four pricing cells (1.0-1.0, 0.6-0.6, 0.6-1.0, 1.0-0.6), from one clean commit, scored
  once, followed by an analysis (A028).
- **Remove-only arithmetic:** the change in P&L is minus the net P&L of the blocked trades.

**Evaluation (pre-specified)**
1. **Identity gate** (§4). If it fails, E021 stops.
2. **Simulated P&L:**
   - the blocked trades' net is below 0 in the base cell in both periods;
   - their combined net is below 0 in at least 3 of the 4 cells;
   - leave-one-out: the sign holds after dropping the blocked trade with the largest loss.
3. **Price-path risk** (descriptive, Fisher):
   - the blocked trades compared with the retained covered trades;
   - short-strike touch rate, MAE toward the strike / `emDay`, and stop rate;
   - also reported by range type.
4. **Portfolio** (reported, as in A020's C1–C8):
   - Net P&L, profit factor, expectancy, win rate, average win and loss, max drawdown, worst trade and worst five,
     and trade frequency;
   - the paired daily difference (block bootstrap, descriptive);
   - each period and each cell.

**Classification**
- **GO for forward validation** only if 1 and 2 hold and 3 is not worse for the blocked trades. Otherwise NO
  ADVANTAGE or NO-GO.
- These do not count as improvement: a higher win rate alone, one avoided large loss, a better result in one cell or
  period, or a result carried by one range type.
- Path risk, simulated P&L and stability are judged separately.
- **GO is a screen pass, not adoption.** Adoption needs A021/A022 on prospective data.

## 7. Out of scope for E021

- Breakout, failed breakout, retest, rotation and width guards.
- VIX/ADD around opening range events.
- Any combination of these.
- Any change to v3's scores, rules, entry time, strikes, exits, pricing, raw data or collector.
- These may become later, separate designs: one hypothesis each, registered before its own count.

## 8. Phases

1. **Design review** (this document).
2. **Phase 1:** the count script and its second check (synthetic tests first), then one outcome-free count. User
   decision: STOP or continue.
3. **Phase 2:** the engine implementation and its tests (no data).
4. **Phase 3:** runs, one scoring and A028.

Any strategy change needs separate approval.

## 9. Phase 2 record: implementation and tests (2026-12-04; uncommitted, for the Implementation Review)

**Approval.** The user approved Phase 1's result and Phase 2 (2026-12-04), as follows.
- The guard definition, the remove-only mechanism, FULL / SHORT with the same rule, and UNKNOWN keeping v3's decision
  are all unchanged.
- No Phase 3 run, no new P&L read, no commit.

**Files**
- New in `tradeevo-app/.../strategies/odtespx/`:
  - `OpeningRange1000` (the facts, §3);
  - `OpeningRangeGuardPolicy` (adds the facts and the two guard rule results to v3's step);
  - `OpeningRangeGuard` (the per-day `OpenFilter`);
  - `OpeningRangeGuardOdteStrategy` (the v21 class).
- Changed: `DayData`, one record component added. `candleTimes` lists the time of every candle record with a readable
  `t`, including records dropped from `candles` because a field is missing or non-numeric.
  - **This deviates from §4**, which said only that `DiagnosticFacts` is unchanged. Without the new component, a
    present but incomplete 09:30 bar would look absent, and the engine would fall back to SHORT. That contradicts the
    approved rule that a present but invalid 09:30 bar is UNKNOWN.
  - No existing behaviour reads the new component.
- Unchanged: `DiagnosticFacts` and its `openingRange*` facts, `ScoreEntryPolicy`, v3's class, the core, the E019
  classes, pricing and exits.
- Configs: `experiments/E021/` holds v21 and its three cells, and a README.
- Script: `scripts/e021-identity.py`, the Phase 3 identity gate, with synthetic tests.

**Tests**
- New Java tests: 30, all passing.
  - `OpeningRange1000Test`, 15 tests:
    - FULL and SHORT, both known at 10:00;
    - fixed for the rest of the day;
    - NOT_YET before 10:00;
    - the 10:00 bar and pre-open bars excluded;
    - a present but incomplete or invalid 09:30 bar is UNKNOWN with no fallback;
    - a first bar after 09:35, a gap, a duplicate label and zero width;
    - the exact Mid comparison (a case where `double` arithmetic would misclassify);
    - a missing SPX;
    - only usable bars count.
  - `OpeningRangeGuardTest`, 5 tests:
    - CALL and PUT blocked symmetrically;
    - the other side's rule never blocks;
    - tie, UNKNOWN or absent keeps the decision, and a kept step does not close the day;
    - after a block every later OPEN is refused (no replacement);
    - only OPEN decisions are touched.
  - `E021ConfigTest`, 10 tests:
    - v21 is v3 plus exactly the two rules, and the cells differ only in trace and pricing;
    - validation requires one rule of each action;
    - on fixture days with a FULL or SHORT range, a blocked CALL or PUT cancels the day with no replacement;
    - kept trades, including at Mid, equal v3's field for field (trace, trades, summary), and so does an UNKNOWN
      range;
    - the engine applies a new guard per day;
    - real time at 10:00 and 10:02 agrees with the replay;
    - the added facts leave v3's scores and rule results unchanged.
- Full suite: core 63 and app 452 tests pass. Python script tests: 44 pass (identity 7, coverage 11, check 26).

**v3 regression (real data)**
- v3 was run once in each of the four pricing cells with the modified code, uncommitted on HEAD `431a1b8`.
  Output went to a scratch directory, not the shared results.
- Each run was compared field by field with A024's v3 run of the same cell:

  | cell | A024 run |
  |---|---|
  | 1-1 | `20261204-011356-60461730` |
  | 0.6-0.6 | `…011406-c748fa3a` |
  | 0.6-1.0 | `…011415-c2146c24` |
  | 1.0-0.6 | `…011423-543ac7b8` |

- Result: everything is identical, including the `details` (111 trades and 10,220 trace steps in cell 1-1),
  `metrics`, `ruleStats`, `strategyHash` and `dataHash`. Only `engineCommit` and `engineDirty` differ.
- The comparison output only equal or different; no P&L value was printed.

**Consistency with the coverage definition (§3, `scripts/e021-coverage.py`)**

| Point | Coverage script | Engine | Effect on the 148 files |
|---|---|---|---|
| FULL / SHORT choice | by the presence of a 09:30 / 09:35 label | by `candleTimes` | same |
| Bar validity | o, h, l, c, vwap numbers; h, l, c finite, > 0, h ≥ l, l ≤ c ≤ h | `DayData` keeps a record only when all five are finite numbers, then `validBar` | same, except an infinite o or vwap, which standard JSON cannot carry |
| Duplicate label | INVALID_BAR | INVALID_BAR, but the engine also marks the whole day as a data error and does not evaluate it | a label check found no duplicates |
| Label format | strict `HH:MM` | also accepts `9:30` or `09:30:00` | a label check found every candle `t` strict `HH:MM` |
| Mid comparison | exact Decimal of the file's text | exact `BigDecimal` of the parsed value (shortest representation) | same for the file's 2-decimal prices |
| SPX | the trace `spx` fact at the entry step | the same fact | same |

- On the real data, the engine's equivalence is checked by the Phase 3 identity gate before any P&L is read.
- The engine must block exactly the 24 coverage entries in every cell: same date, entry time and side, and in cell
  1-1 the same FULL / SHORT type.

**Known limits**
- The engine's real-data blocked set is not yet observed. That is Phase 3's gate.
- `DayData` gained a record component (see above).
- The scoring script for Phase 3 is not written yet. It must be written and tested on synthetic data before the runs,
  and is approved with Phase 3.

## 10. Phase 3: run manifest and the fixed group analysis (registered 2026-12-04, before any new P&L read)

**Runs** (see `experiments/E021/README.md`)
- 8 runs from one clean clone (`core.autocrlf=false`) of the implementation commit: v3 and v21 in the four cells,
  2026-04-01..2026-11-24, each once.
- Then the identity gate, `scripts/e021-identity.py` (C1–C4). If it fails, stop before any P&L evaluation.

**Evaluation**
- §6 is unchanged and applies to the whole E021 blocked set (24).

**Group analysis.** Fixed after the coverage count and before any new P&L read. It is descriptive only: it is not
independent validation and adds no criterion.

The groups come from `coverage.json` (sha256 `3fca262b…`), by v3's side relative to VWAP at entry.

- **Group A — Against VWAP (9):**

  | date | time | side | type | period |
  |---|---|---|---|---|
  | 2026-04-15 | 10:00 | CALL | SHORT | dev |
  | 2026-05-11 | 10:00 | CALL | SHORT | dev |
  | 2026-05-13 | 10:05 | CALL | SHORT | dev |
  | 2026-05-18 | 12:25 | PUT | FULL | dev |
  | 2026-06-09 | 11:15 | PUT | FULL | dev |
  | 2026-08-04 | 14:10 | CALL | FULL | dev |
  | 2026-08-13 | 10:45 | CALL | SHORT | dev |
  | 2026-11-23 | 11:05 | CALL | SHORT | ref |
  | 2026-11-24 | 10:45 | PUT | FULL | ref |

- **Group B — With VWAP (15):**

  | date | time | side | type | period |
  |---|---|---|---|---|
  | 2026-04-20 | 10:20 | CALL | SHORT | dev |
  | 2026-05-06 | 12:55 | CALL | SHORT | dev |
  | 2026-05-26 | 11:05 | CALL | FULL | dev |
  | 2026-05-27 | 12:40 | PUT | FULL | dev |
  | 2026-06-16 | 10:05 | CALL | FULL | dev |
  | 2026-07-15 | 10:00 | CALL | FULL | dev |
  | 2026-07-16 | 10:00 | PUT | FULL | dev |
  | 2026-07-23 | 12:30 | PUT | SHORT | dev |
  | 2026-07-29 | 13:05 | PUT | FULL | dev |
  | 2026-08-05 | 10:05 | CALL | FULL | dev |
  | 2026-08-31 | 10:00 | CALL | SHORT | dev |
  | 2026-09-03 | 10:00 | CALL | SHORT | ref |
  | 2026-10-01 | 12:30 | PUT | SHORT | ref |
  | 2026-10-06 | 10:25 | CALL | SHORT | ref |
  | 2026-10-09 | 10:00 | PUT | SHORT | ref |

**Reported for each group, by period and by type, in all four cells.** The trades are v3's own trades in the Phase 3
v3 runs.
- Net P&L of the trades, and the number of winning and losing trades.
- Average win and average loss.
- Contribution to v3's total: removing the group changes v3's net by minus the group's net.
- Adverse excursion: `maxMoveTowardShortEm`, the largest move toward the short strike in entry EMs.
- Short-strike touch rate (`breached`) and stop rate (`exitReason` STOP_LOSS).
- Consistency across the four cells (signs).

**Descriptive comparison**
- **A. v3:** all 111 trades.
- **B. v3 minus Group A:** 102 trades, a counterfactual computed from v3's trades. Removal is exact under remove-only.
  No new strategy version and no run.
- **C. E021:** v3 minus all 24, which must equal the v21 run (checked by the identity gate).
- Portfolio metrics for each, as in §6.4: Net P&L, profit factor, expectancy, win rate, average win and loss, max
  drawdown, worst trade and worst five, and trade frequency. By period and cell.

**Questions to answer, descriptively:**
1. Does E021's change come mainly from Group A or from Group B?
2. Do the 15 Group B trades, the opening range's only addition beyond the VWAP side, show value (negative net or worse
   path risk) in both periods?
3. Is E021's effect only the removal of counter-VWAP trades (C ≈ B)?

**Interpretation aids, with no new criteria**
- Whether a change is concentrated in one period or in a few large losses (leave-one-out as in §6).
- FULL against SHORT.
- Group B's consistency across periods. In reference, FULL contributes no Group B trade.

**What stays fixed**
- Nothing is changed because of these results: Mid threshold, FULL / SHORT rules, criteria, filters, range type,
  entry time and side all stay as registered.
- Everything stays exploratory, on opened historical data.
- E021 does not replace or change v3's VWAP rule or its weights. If E021 is supported, adding the opening range as an
  independent entry risk guard is a separate later decision.

## 11. Implementation Review decisions (user, 2026-12-04)

**Approved.** The implementation and its tests (§9) are accepted. No other trading rule is added.

**`DayData.candleTimes` — an approved implementation adjustment**
- **Why:** the approved definition separates two cases.
  - A missing 09:30 bar allows SHORT.
  - A present but invalid 09:30 bar is UNKNOWN.
  - The existing parser drops an incomplete record, so the two cases could not be told apart.
  - The new component records the time of every candle record with a readable `t`.
- **Constraints**, which hold and must keep holding:
  - the existing candle parsing and filtering are unchanged: `candles` holds exactly what it held before;
  - `DiagnosticFacts` and its `openingRange*` facts are unchanged;
  - v3's decisions are unchanged;
  - the component is used only by the new opening range (`OpeningRange1000`) and its diagnostics.
- **Acceptance evidence:** the v3 regression in all four pricing cells is identical field for field to A024's runs
  (§9).

**Phase 3 is approved in principle, with two conditions before the formal run.**
1. The scoring script and its synthetic tests are complete (§12).
2. The Pre-run Review is approved.

**The identity gate also requires** (`scripts/e021-identity.py`, C2 extended):
- exactly len(v3) − 24 = 87 retained trades per cell;
- every retained trade equal to v3's in every field: entry, exit, strikes, fills, net P&L;
  - before comparing, only the fields E021 adds are removed: the `or1000*` / `spxVsOr1000Mid` facts in `entryFacts`
    and the two guard rule results in `ruleResults`;
  - the retained trade's own-side guard rule must be FALSE or UNKNOWN;
- no added trade, no replacement and no side switch;
- the same `pricingHash` in all eight runs (C1).

The output is PASS / FAIL only. Any failure stops the work before scoring.

## 12. Scoring script: `scripts/e021-score.py` (written and tested before any run; §6 unchanged)

The script refuses to score unless the identity gate passed on the same eight run files (matching SHA-256). It reads
P&L only after that check. It also refuses if the coverage file is not the approved one, or if the coverage groups
differ from the §10 lists.

**Operational definitions of §6.** They name the quantity §6 refers to and add no criterion. They are listed for the
user's confirmation in the Pre-run Review.

| §6 item | Operational definition |
|---|---|
| 2a | Base cell 1-1: the blocked trades' net is < 0 in development and in reference. A net of exactly 0 fails. |
| 2b | The blocked net over both periods is < 0 in at least 3 of the 4 cells. |
| 2c | Leave-one-out, base cell: 2a still holds after dropping the single blocked trade with the largest loss. |
| 3 | Base cell, the 24 blocked trades against the 87 retained covered trades. Measures: touch rate (`breached`), stop rate (`exitReason` STOP_LOSS) and median MAE toward the short strike in `emDay` (`maxMoveTowardShortEm` × `entryEmPts` / `entryFacts.emDay`). Fisher p for the two rates is descriptive. "Not worse for the blocked trades" means the blocked value is at least the retained value on each of the three measures. Also reported by range type, descriptively. |
| "carried by one range type" | Base cell: the blocked net over both periods must be < 0 for each range type that has blocked trades. Otherwise the result is not counted as an improvement. |
| Classification | **GO** (a screen pass for forward validation only) if 2a, 2b, 2c and 3 hold and the result is not carried by one range type. **NO-GO** if the blocked net is > 0 in the base cell and in at least 3 of the 4 cells. Otherwise **NO ADVANTAGE**. |

**Portfolio (§6.4), as A020**
- Measures: net P&L, profit factor, expectancy, win rate, average win and average loss, worst trade, worst five
  (their sum), and trade frequency (trades per valid day).
- Max drawdown is recomputed for each series from the trades in time order, starting from 0. It is never derived by
  subtracting the blocked trades from v3's drawdown.
- Paired daily difference:
  - computed over the valid days (the run's `dataDates` minus data-error days); a day without a trade counts as 0;
  - 95 % basic interval from the 5-day circular block bootstrap, as M007 / M011 (B 20000, seed 20261203);
  - descriptive only.
- Everything is computed by period and by cell.

**Group analysis (§10)**
- Groups A, B and all 24, each by period, by type and by cell: n, net, contribution (−net), wins and losses, average
  win and loss, touch rate, stop rate, and MAE (median and mean). Signs by cell are given for each group.
- Comparisons A (v3), B (v3 without Group A) and C (E021) by period and cell, with the metric differences and paired
  daily differences:
  - B − A: the effect of removing the counter-VWAP trades;
  - C − B: the opening range's increment beyond the VWAP side;
  - C − A: E021's total effect.
- All descriptive. C − B is the incremental performance on this sample only; it does not establish independent
  predictive power.

**Synthetic tests** (`scripts/test_e021_score.py`, 19 tests), covering:
- the 24 blocked trades and the exact 9 / 15 split, which refuses if any entry moves or a 25th appears;
- development and reference counted separately, and FULL and SHORT separately (in reference, FULL has no Group B
  trade);
- the four cells and their signs; the contribution;
- profit factor (including no losses), expectancy, win rate, averages, worst trade and worst five, and trade
  frequency;
- max drawdown recomputed in time order, with a case where subtraction would give the wrong answer;
- the paired daily difference with no-trade days as 0, and a reproducible interval;
- B − A, C − B and C − A; data-error days excluded from the valid days;
- the criteria's boundaries:
  - a net of exactly 0 fails;
  - 3 of 4 cells passes and 2 of 4 fails;
  - leave-one-out drops the largest loss;
  - path risk equal passes and lower fails;
  - a result carried by one range type is not GO;
  - NO-GO when profitable trades are removed;
- v21 differing from v3 without the 24 stops the scoring; a missing or failed identity gate, or other files, stops
  it; output is create-only.
