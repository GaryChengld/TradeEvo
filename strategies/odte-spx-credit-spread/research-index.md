# Research index — odte-spx-credit-spread

How this research is done: [docs/research/README.md](../../docs/research/README.md). Run files are in
`C:\Workspaces\sharedData\ODTE-SPX\backtest-results` (their index is its `README.md`).

Every run and every analysis is a new file; old ones are not edited. A new view of an old run is a new analysis
that names the one it supersedes. This index only gains rows.

**Official baseline: version 3 (diagnostic), run `20261201-032900-a25a579d` (commit `55d93eb`, clean), A005.
Approved by the user on 2026-11-30. All future experiments branch independently from version 3.** Earlier:
version 2, run `20261130-041421-81f7c529` (commit `61354af`), A004; version 1, run `20261130-033108-8ec0c9cf`
(commit `e3d817e`), A003.

**v3 diagnostic baseline (from 2026-12-02): run `20261202-184054-98cce0f1` (engine commit `1335c26`, clean), D015.**
It is version 3 unchanged, with the corrected horizon window: decisions, trades and P&L are identical to
`20261201-032900-a25a579d`, and only the horizon fields differ. Approved by the user on 2026-12-02. Later research
uses it. The run `20261201-032900-a25a579d` stays the reference for reproducing A005 and the existing analyses.

**Real trades ignored (2026-12-02, user decision; commit `e9216e3`).** The backtest no longer reads `positions`.
Real time uses only the open position (HOLD/CLOSE when open, entry evaluation otherwise) and has no daily entry
count. Regression run `20261202-210902-c99677c4` (clean engine commit `eee1d80`) against the D015 baseline:
`compare-diagnostic-runs.py --mode real-trades` PASS.
- Unchanged: every decision, trade, fact, rule result and metric.
- `details.realTrades` is gone, and its 20 extra rule evaluations are gone from `ruleStats` (now equal to the trace
  counts, 11 rules). The 9 UNKNOWN warnings are regenerated, and the other warnings are unchanged.

The D015 baseline stays the v3 diagnostic baseline unless the user decides otherwise.

## Analyses

| ID | Date | Strategy version | Run | Recommendation | Human decision |
|---|---|---|---|---|---|
| [A001](analyses/A001-baseline-analysis.md) | 2026-11-29 | 1 | `20261130-013644-fd1ec3ed` | FIX_DATA_QUALITY | PENDING |
| [A002](analyses/A002-rerun-reproducibility.md) | 2026-11-29 | 1 | `20261130-031303-eebbeee9` (re-run, identical to A001's run) | FIX_DATA_QUALITY | PENDING |
| [A003](analyses/A003-clean-baseline.md) | 2026-11-29 | 1 | `20261130-033108-8ec0c9cf` (clean commit, identical; official baseline) | FIX_DATA_QUALITY | PENDING |
| [A004](analyses/A004-v2-vix-validation.md) | 2026-11-29 | 2 | `20261130-041421-81f7c529` (E001, clean commit `61354af`) | TEST_CANDIDATE | APPROVED (v2 is the baseline) |
| [A005](analyses/A005-v3-diagnostic-baseline.md) | 2026-11-30 | 3 | `20261201-032900-a25a579d` (clean commit `55d93eb`; regression vs v2 PASS) | INVESTIGATE_PRICING | APPROVED (v3 is the baseline; E004 next, E002 deferred) |
| [A006](analyses/A006-e004-pricing-sensitivity.md) | 2026-12-01 | 3 (+ pricing scenarios) | control `20261201-050911-69d12919` + 16 cells (commit `758b993`) | COLLECT_MORE_DATA | APPROVED (E004 accepted; E005 next; E009 after E005; E002 deferred; quote collection started) |
| [A007](analyses/A007-e005-entry-start-1030.md) | 2026-12-01 | 4 (candidate, E005) vs 3 | v4 `20261201-151431-8349f5d7`, v3 `20261201-151421-2f58074b` + 6 pricing cells (commit `2a038b6`) | KEEP_CURRENT | APPROVED (E005 rejected; v3 unchanged; E009 next) |
| [A008](analyses/A008-e009-entry-persistence.md) | 2026-12-01 | 5 (9a), 6 (9b) vs 3 | 9a `20261201-171044-0d40a6d8`, 9b `20261201-171056-15d55131`, v3 `20261201-171032-f1672c39` + 9 pricing cells (commit `3623d42`) | KEEP_CURRENT | APPROVED (E009 rejected; v3 unchanged; next E003a, E003b, E007, E008, D010) |
| [A009](analyses/A009-e003-rule-ablation.md) | 2026-12-01 | 7 (3a), 8 (3b) vs 3 | 3a `20261201-200503-8086435a`, 3b `20261201-200516-1c0b8e5b`, v3 `20261201-200452-927a4760` + 9 pricing cells (commit `ab01492`) | KEEP_CURRENT | APPROVED (E003 rejected; v3 unchanged, walls and gamma retained; D012 added; E007 next) |
| [A010](analyses/A010-e007-vix-ablation.md) | 2026-12-01 | 9 vs 3 | candidate `20261201-210300-a5e1d4ec`, v3 `20261201-210247-cbc01df1` + 6 pricing cells (commit `2f161fe`) | KEEP_CURRENT | APPROVED (E007 rejected; v3 unchanged, VIX weights kept; D012 investigation next; E008 deferred pending D012) |
| [A011](analyses/A011-d012-replacement-entries.md) | 2026-12-01 | 3 vs E005, E009, E003, E007 arms (diagnosis D012) | existing runs: control `20261201-032900-a25a579d` + 6 candidate arms; no new run (script commit `26f5efc`, [result](diagnostics/D012/result-26f5efc.md)) | KEEP_CURRENT | APPROVED (v3 unchanged; D012 accepted as observational and closed; E008 deferred, lower priority; D010 approved for design) |
| [A012](analyses/A012-d010-realized-volatility.md) | 2026-12-01 | 3 (diagnosis D010) | existing run `20261201-032900-a25a579d`; no new run (script commit `8a9da0c`, [result](diagnostics/D010/result-8a9da0c.md)) | KEEP_CURRENT | APPROVED (v3 unchanged; D010 inconclusive, closed for the current cycle; no RV rule; next D005 market regime research and candidate design) |
| [A013](analyses/A013-d005-market-regime.md) | 2026-12-02 | 3 (diagnosis D005, stage A) | existing run `20261201-032900-a25a579d`; no new run (script commit `e2bba71`, [result](diagnostics/D005/result-e2bba71.md)) | KEEP_CURRENT | APPROVED (v3 unchanged; D005 stage A inconclusive, no candidate, E013 undefined; next strike selection research design and D013 data-quality design in parallel) |
| [A014](analyses/A014-d014-strike-selection.md) | 2026-12-02 | 3 (diagnosis D014, stage A) | existing run `20261202-184054-98cce0f1` (D015 diagnostic baseline); no new run (script commit `b16cf01`, [result](diagnostics/D014/result-b16cf01.md)) | KEEP_CURRENT | APPROVED (v3 unchanged; D014 closed for this cycle as NOT SUPPORTED, E014 not built, reference period sealed, no other shift, side split or spot boundary tried on this data; next: D013 collector fixes and acceptance, with a valid 09:30 candle and pre-open GEX walls first; real quote collection continues; E008, E002 and E006 deferred) |
| [A015](analyses/A015-m001-strategy-edge.md) | 2026-12-02 | 3 (research task M001) | existing run `20261202-184054-98cce0f1`, development dates only (script commit `e15fcdf`, [result](research/M001/result-e15fcdf.md)) | KEEP_CURRENT | APPROVED (v3 unchanged; next M002 design: direction and adverse-move prediction as two questions, incremental information over simple benchmarks at fixed times and horizons; simplified-strategy candidate decided after M002; reference period and post-2026-11-24 data sealed) |
| [A016](analyses/A016-m002-feature-effectiveness.md) | 2026-12-02 | 3 (research task M002) | existing run `20261202-184054-98cce0f1`, development dates only (script commit `e48107a`, [result](research/M002/result-e48107a.md)) | KEEP_CURRENT | APPROVED (v3 unchanged; findings and limitations preserved; confirmation of the six risk candidates deferred, reference period sealed; next M003 with a dynamic-behaviour focus: one candidate rule backtested against v3, evaluable at 10:00) |
| [A017](analyses/A017-e015-cross-divergence.md) | 2026-12-03 | 15 vs 3 (research task M003, E015) | 8 development runs from commit `94f13a8` (v3 `20261203-030819-d036cd28`, E015 `20261203-030953-50237f07`, plus 3 pricing cells each; [result](experiments/E015/result-94f13a8.md)) | KEEP_CURRENT | APPROVED (E015 REJECTED by its fixed criteria; v3 unchanged; M003 closed for this round, deceleration, stall and same-direction acceleration kept as untested hypotheses; reference period and post-2026-11-24 data sealed; original output kept, no re-run) |

## Reviews

| ID | Date | Reviewed | Decision | Response |
|---|---|---|---|---|
| [R001](reviews/R001-review-of-A001-A002.md) | 2026-11-29 | A001, A002, E001 | Approved with minor changes | Accepted; clean baseline (A003), E001 revised, D002 → SUSPECTED, D007 found |
| [R002](reviews/R002-review-of-A003-and-E001.md) | 2026-11-29 | A003, E001 | Approved with minor clarifications | E001 implemented; E009 added with a window change; E004 to start with asymmetric errors |
| [R003](reviews/R003-review-of-v2-and-next-version-priorities.md) | 2026-11-30 | A004, v2 baseline | Priorities P1 (dynamic VIX/ADD), P2 (SPX trend and volatility), P3 (layered entry) | User chose option B: v3 adds diagnostic facts only, then A005, then P1 candidates (E010–E012) |
| [R004](reviews/R004-review-of-v3-design.md) | 2026-11-30 | v3 design | Approved with minor revisions | 17 findings: 14 accepted, 2 partly accepted or kept as approximation, F11 not implemented; spec revised (section 12). E007/E008 DEFERRED (F16) |
| [R005](reviews/R005-review-of-revised-v3-design.md) | 2026-11-30 | Revised v3 design | Approved, no blocking items | Six non-blocking comments, all incorporated (spec section 12); D009 indirect effect on the sample to be checked in A005 |
| [R008](reviews/R008-review-of-A007-and-E005.md) | 2026-12-01 | A007, E005 | Approved with comments; E005 REJECTED; E009 approved for design | All 10 findings accepted: D006 narrowed to the tested change, selection bias not the only explanation, E009 revised (v3 baseline, no P&L criterion, matched days incl. removed trades) |

## Diagnoses

| ID | Title | Category | Severity | Status | Source |
|---|---|---|---|---|---|
| D001 | Impossible VIX values pass as valid | DATA_QUALITY | HIGH | CONFIRMED (E001, A004) | A001 |
| D002 | The 2× stop exits trades that would have recovered | EXIT_LOGIC | HIGH | SUPPORTED (A005: 23 of 34 stops never touched the strike; profitability depends on D003) | A001 |
| D003 | Model prices are about 1.7× real fills | PRICING_MODEL | HIGH | SUSPECTED | A001 |
| D004 | Rule effects reverse between periods | RULE_WEIGHT | MEDIUM | Split (A009, user decision): retaining the wall rules at their current weights and threshold 5 is SUPPORTED (E003b: removed trades safer and replacements worse in both periods); not proof that the weights are optimal or that walls have independent predictive value. Positive gamma INCONCLUSIVE (removal rejected at threshold 5; mixed findings: better development P&L, fewer absolute risk events, weaker replacement trades) | A001 |
| D005 | Results depend on the period | MARKET_REGIME | MEDIUM | SUSPECTED. Next research priority (user, 2026-12-01, A012): focused market-regime research and candidate design against v3 (information at 10:00 first, direction distinct from risk, CALL/PUT asymmetry, one simple testable rule change, criteria before testing), reviewed before implementation; draft design [diagnostics/D005-market-regime.md](diagnostics/D005-market-regime.md) revised after the first strategy review (candidate renumbered E013 / v13) and the second (coverage per fact; both K2 variants INSUFFICIENT on development counts, so only K1 can be selected; K2 replay, missing-outcome and sensitivity rules fixed); **APPROVED FOR STAGE A IMPLEMENTATION** (third review, 2026-12-02). **Stage A: INCONCLUSIVE** (A013, script commit `e2bba71`, [result](diagnostics/D005/result-e2bba71.md)): K2-call and K2-put INSUFFICIENT; K1-gap, K1-range and K1-vix INCONCLUSIVE (A1 ratio below 2×; K1-range 1.70×); no winner, reference period not opened; E013 not built. **INCONCLUSIVE — stage A closed** (user, 2026-12-02, A013): criteria not lowered, no alternative cuts, reference period not reopened; results preserved; does not show that regime is irrelevant nor explain the original period dependence. Re-scored on the D015 baseline `20261202-184054-98cce0f1`, development only (user-approved, 2026-12-02; does not reopen A013): [result](diagnostics/D005/result-1335c26-dev.md), development section identical to the original, all three K1 variants still INCONCLUSIVE, no winner, reference period not opened | A001 |
| D006 | Entries crowd at 10:00 | ENTRY_TIMING | LOW | Split (R008): crowding at 10:00 CONFIRMED; naturally later version 3 entries looked better SUPPORTED (observational); "a fixed 10:30 start improves entry quality" REJECTED (E005, A007); other forms of delay NOT TESTED. A later entry also changes market conditions, side, strikes and time to expiry, so selection is not the only explanation. No search over other fixed start times | A001 |
| D007 | The opening VIX is not validated | IMPLEMENTATION | HIGH | CONFIRMED (E001, A004) | A003 |
| D008 | The collector writes other indexes into the VIX field | DATA_QUALITY | MEDIUM | SUPPORTED | A004 |
| D009 | Abnormal SPX candle volume makes cumulative VWAP jump (2026-11-30: several candles 20–80x normal, up to 22M). The VWAP rule is worth 2 points, so it may indirectly change which trades are selected (R005-F05; a possible mechanism, not confirmed) | DATA_QUALITY | MEDIUM | CONFIRMED as a data issue (A005: 19 days from 2026-08-17; no entry decision changed, approximate check); fix at the source | R005, v3 spec section 7 |
| D010 | Higher realized volatility over the last 30 minutes precedes larger adverse moves (ρ 0.33 with full-horizon MAE, n 46, entries after 10:00 only) | MARKET_REGIME | LOW | SUSPECTED (hypothesis; validate on data after 2026-11-24). APPROVED FOR DESIGN as the next research step (user, 2026-12-01, A011): research plan against v3, reviewed before execution; plan [diagnostics/D010-realized-volatility.md](diagnostics/D010-realized-volatility.md) approved for implementation after two reviews (2026-12-01). **INCONCLUSIVE — CLOSED FOR CURRENT RESEARCH CYCLE** (user, 2026-12-01, A012): no realized-volatility rule, no lower threshold, no RV/IV threshold search, reserved data not used; results preserved; may be reconsidered in future regime or strike-risk research. Executed: INCONCLUSIVE by the fixed decision table; development R-bar(O2) 0.128 < 0.15 (bootstrap 5th percentile 0.087), breach by tercile 5.4 / 10.1 / 14.0 %; reference R-bar(O2) -0.080 (opposite sign), breach 11.1 / 5.1 / 14.4 %; association with swings within the session, not with fixed-horizon drift; no hypothesis advanced. Re-scored on the D015 baseline `20261202-184054-98cce0f1` (user-approved, 2026-12-02; does not reopen A012): [result](diagnostics/D010/result-1335c26.md), still INCONCLUSIVE (development R-bar(O2) 0.130, bootstrap 5th percentile 0.088; S2 breach counts unchanged; reference R-bar -0.083) | A005 |
| D012 | Replacement entry degradation: when the original version 3 entry is blocked, the replacement entry later the same day (sometimes on the other side) often has worse post-entry price paths (E005: fixed 10:30 start; E009: 5-minute confirmation delay; E003: 8 of 11 and 13 of 20 changed trades worse at 60 minutes; E007: 14 of 21 worse, 15 of 21 on the other side) | ENTRY_TIMING | MEDIUM | SUPPORTED (observational, four experiments; A010). Next research priority (user, 2026-12-01): diagnostic investigation, plan [diagnostics/D012-replacement-entries.md](diagnostics/D012-replacement-entries.md) approved for execution after review (2026-12-01). CLOSED (A011, user 2026-12-01): accepted as an observational finding; no strategy change and no delay-based hypothesis advanced. Executed: degradation seen in all six arms and both periods, mild; all seven mechanism contrasts INCONCLUSIVE by the fixed rules (same-side timing closest: development 23/40 in points and 24/39 in EM, one-third margin missed in both; reference 13/26); the side switch is not shown to be harmful; no strategy hypothesis qualifies; draft revised after review. Not proof that earlier entries are universally better; timing, direction changes, strike selection and market conditions are confounded and are to be separated where practical | A009, user decision 2026-12-01 |
| D013 | Raw-data timing and session inputs (found in the D005 design review, 2026-12-01; outcome-free checks of the archive 04-01..11-24): (a) the engine's `spxOpen` is the first candle's open, but 77 of 148 files start at 09:35, so on those days it is not the session open (`daily_stats.o` equals the 09:30 candle open on all 71 files that have one); (b) `market_summary` is not as-of 10:00 on 6 files (04-01 stamped 16:00 the same day; 04-06 stamped 04-03; 08-19/20/21 stamped 08:00 the next day; 04-17 a string); (c) `previous_day.spx.close` differs by more than 1 point from the previous session's 16:00 close on 6 dates where that session is in the archive (04-16, 05-20, 07-28, 08-19, 09-16, 10-02); (d) the archive has no closed-session files, so a missing day cannot be told from a holiday without an exchange calendar | DATA_QUALITY | MEDIUM | CONFIRMED as data issues; effect on past results not assessed (`changeFromOpenPct` and other open-based facts use the first candle). Fix at the source; D005 handles it by verified inputs. **APPROVED FOR DESIGN as a parallel engineering task** (user, 2026-12-02, A013): collector corrections first (a open, b as-of, c previous close, d calendar), historical raw data preserved, impact on v3's facts and rules assessed, no silent baseline change; draft design [diagnostics/D013-data-quality.md](diagnostics/D013-data-quality.md). **Design APPROVED FOR IMPLEMENTATION** (user, 2026-12-02, after three reviews; revision 3): (b) is wider than first listed (12 dates; walls are a required entry input, so 671 steps on 11 dates are blocked, and no v3 trade falls on them); TradeEvo's first step counts affected dates and decision steps only, without reading outcomes; collector corrections happen outside TradeEvo; a correction that changes v3 decisions gets the regression comparison in the design, and replacing the official baseline is a separate approval. **Step 1 done** (script commit `e876782`, [result](diagnostics/D013/result-e876782.md), all checks PASS): D013a 77 days without the 09:30 bar (59 of 111 entries on them; 882 scored entry steps; emDay change median 0.107 %, max 0.462 %; exhaustion rules: originally TRUE stays provably TRUE, 17 call steps provably turn TRUE, the rest undetermined; VWAP rules undetermined on all 882); D013b 12 dates, 671 blocked entry steps (484 walls only, 187 with VIX/ADD); D013c 6 dates; D013d 17 trading days without a raw file (all in the run's missingDates) besides 5 holidays. **Collector changes not pursued for now** (user, 2026-12-02): the current data format is kept, and the issues stay documented with their impact counts. **Data policy** (user, 2026-12-02): accept the current format and ignore unreasonable data. Without a 09:30 bar the 09:35 bar is the first bar. A rejected VIX point is replaced by the previous accepted point (normally 5 minutes earlier; STALE after `maxVixAgeMinutes` 10). This is the engine's existing behaviour; no code change | D005 review |
| D014 | Short-strike selection: version 3 places the short strike by model delta (first grid strike with \|delta\| ≤ 0.10), which ignores the walls and ties distance to the pricing model; limits and possible improvements not studied | STRIKE_SELECTION | MEDIUM | **APPROVED FOR DESIGN** (user, 2026-12-02, A013): one focused, testable candidate against v3, entries fixed first, width kept, mechanical vs genuine improvement separated, criteria before testing; draft design [diagnostics/D014-strike-selection.md](diagnostics/D014-strike-selection.md); candidate ID reserved E014 / version 14. Strategy review 2026-12-02: revise, then implement stage A. **Revision 1** drafted on the D015 baseline: groups are v3's own wall comparison (ties beyond, far-side walls counted); the null claim is limited to equal shift points with a credit floor, with a tie-inclusive tail share p ≤ 0.10; the reference check is one W with sides combined (≥ 6 per group); W tradability is checked in stage B; M and the stage C counting rules are explicit. **Stage A APPROVED FOR IMPLEMENTATION** (user, 2026-12-02, re-review): grouping kept; the reference gate also covers S's reference parity; stages B and C go to E014's own design review. **Stage A result: NOT SUPPORTED** (script `b16cf01`, scored once, [result](diagnostics/D014/result-b16cf01.md), A014): development M(W) 29 vs M(S) 24, null median 28, tail share p = 0.710 > 0.5; calls 13 → 19, puts 11 → 10; W credit ×1.034 but below the null's 10th percentile; reference not opened; nothing advances, E014 not built. **CLOSED for this cycle as NOT SUPPORTED** (user, 2026-12-02, A014 approved: criteria unchanged, reference sealed, no alternative shifts tried on this data) | A013 |
| D015 | Diagnostic horizon leaves out the first bar after entry: candle labels are bar start times (confirmed 2026-12-02 from the collector's code and by the user), but the horizon fields use labels in `(entry, exitBy − 5]`, so the bar labelled `entry` (wholly after entry) is missing from breach, minimum distance, MAE/MFE and near-strike counts (Java `Horizon` and the D010 Python port); the 30/60/120-minute distances and close fields are correct; no trading decision is affected | IMPLEMENTATION | MEDIUM | CONFIRMED (code and data; confirmed in the first design review, 2026-12-02); **APPROVED FOR IMPLEMENTATION** (user, 2026-12-02); correction design [diagnostics/D015-horizon-first-bar.md](diagnostics/D015-horizon-first-bar.md) revision 1 (grid-aligned window, shared acceptance cases, a D015 comparison mode that checks the factCoverage summaries, impact registered per result: E004 C2, D010 (O1, O2) and D005 (A1, A2, the breach part of A3) use it as a criterion input; D012 is not affected); D014 waits for its acceptance, then gets its own review. **Implemented** (commit `1335c26`) and **verified** ([result](diagnostics/D015/result-1335c26.md)): corrected run `20261202-184054-98cce0f1` (version 3 unchanged); count preview (111 of 111 trades gain the first bar, completeness unchanged), D015 comparison PASS (no decision, trade, fact, rule or metric difference; only horizon fields changed), parity 0 problems. **ACCEPTED** (user, 2026-12-02, after an independent re-run of the three checks): `20261202-184054-98cce0f1` is the v3 diagnostic baseline; the old run stays the reference for A005 and the existing analyses. Approved next: re-score D010 and D005 on it with the original criteria as new result files (D005 development-only first; re-scoring does not reopen A012 or A013); D014 goes to its own design review on the new baseline | timestamp investigation 2026-12-02 |
| D016 | Real-quote coverage acceptance for pricing research (D003, D011): defines "enough real quotes" before pricing research starts, separately for entry quotes and quotes while a position is held, with time matching of both legs' bid/ask and coverage and missing reasons per trading day and side | PRICING_MODEL | HIGH | **ON HOLD** (user, 2026-12-02): no API for option quotes, so pricing continues with the model; resumes only when a quote source exists. DRAFT design [diagnostics/D016-quote-coverage.md](diagnostics/D016-quote-coverage.md), for review (user, 2026-12-02); quote collection continues outside TradeEvo; **pending: the quote source, how targets are generated, and the separate pricing-research dates** (the strategy validation reserve stays sealed). Revision 2 (2026-12-02): target timing by source type (a cached chain at T, or a contract lock at T − 5 min), expected slots per date, step and side with slot statuses, the missing-reason order fixed, locked quotes invalid, and de-duplicated holding steps reported. Revision 1 (user review, 2026-12-02; kept as a draft): collection schedule and target registration with linked entry and holding targets; executable matching (visible at T, latest quote, no fall-back); H2/H3 on covered positions with a day floor per bucket; inventory on all dates vs admission thresholds only on approved pricing-research dates. Next: a source sample, then target and matching rules, then freeze E1–E4 and H1–H5 | user decision 2026-12-02 |
| D011 | Simulated P&L is not identifiable without real mark prices: with identical entries, net P&L ranges from −5,066 to +3,270 across the E004 grid and its sign follows the mark error relative to the entry error | PRICING_MODEL | HIGH | CONFIRMED (E004, A006) | A006 |

## Experiments

Phase 1 (E001) makes the baseline reliable. After it, every candidate branches from the same v2 baseline. Only
accepted changes are combined, and the combination is re-run, because changes can interact.

| ID | Hypothesis | Baseline | Candidate | Result |
|---|---|---|---|---|
| [E001](experiments/E001-vix-sanity-check.md) | Central VIX validation removes impossible values and changes only what depended on them | v1 | v2 | ACCEPTED (data fix): all 12 criteria met, A004; approved by the user |
| E002 | `stopLossMultiple` 2.5 / 3.0 with take-profit fixed at 0.25 (C002, needs the user's decision) | v2 | v3a, v3b | DEFERRED until enough real option mark data exist (user, 2026-12-01, A006; D011) |
| [E003](experiments/E003-rule-ablation.md) | Ablation of positive gamma (3a) and of the wall rules (3b), each by weight 0, separately, threshold 5 kept (C003; user decision on A008) | v3 | 3a = version 7, 3b = version 8 | **3a REJECTED, 3b REJECTED** by their criteria (2026-12-01, A009): near-strike 9/39 and 15/55 vs 13/69; replacement trades worse in both; 3b's removed trades clearly safer, 3a's mixed; rejection accepted by the user (2026-12-01): walls and gamma retained, no weight or threshold optimization |
| [E004](experiments/E004-pricing-sensitivity.md) | Pricing sensitivity: do the conclusions hold under entry and mark multipliers in {0.6, 0.8, 1.0, 1.2} (16-cell grid, symmetric and asymmetric; R001, R002) | v3 | 16 pricing scenarios | **ACCEPTED** (user, 2026-12-01): all acceptance criteria met; C3 and C7c ROBUST; C2, C4, C5, C7a/b/d/e/f SENSITIVE; C1 and C6 REVERSED (A006) |
| [E005](experiments/E005-entry-start-1030.md) | `entryStart` 10:30 instead of 10:00, full re-run (D006) | v3 | v4 | **REJECTED** by its criteria (2026-12-01, A007): near-strike 15/67 vs 13/69, matched days 21 better / 27 worse; reference period the same direction; rejection confirmed by the user (2026-12-01) |
| E006 | `takeProfitFraction` alone, separate from E002 (R001) | v2 | v6 | Not started |
| [E007](experiments/E007-vix-confirmation-ablation.md) | Ablation of the VIX confirmation rules: `call-vix-rising` and `put-vix-falling` weights 0 together, threshold 5 kept (R001; user decision on A009) | v3 | version 9 | **REJECTED** by its criteria (2026-12-01, A010): near-strike 13/49 vs 13/69; blocked trades not riskier than passing (7/41 vs 6/28); replacements worse (14 of 21, 15 switched side); v3 13, filter-only 6, candidate 13 near-strike events; rejection accepted by the user (2026-12-01): VIX weights kept at 1, no optimization; VIX information value INCONCLUSIVE. Development blocked/passing counts seen before the run (disclosed) |
| E008 | Ablation of the ADD confirmation rules (R001) | v2 | v8 | DEFERRED, lower research priority (user, 2026-12-01, A011); merits remain open. Previously DEFERRED_PENDING_D012 (A010). Baseline will be v3, version number assigned at design |
| E009 | Entry persistence: `entryConfirmationSteps` 2; the 09:55 step may count as the first confirmation, so timing stays out of the test (R002, changed in its response) | v2 | v9 | Superseded by the revised E009 row below |
| [E009](experiments/E009-entry-persistence.md) (revised) | Both window variants, as separate versions (user, 2026-11-29): 9a lets 09:55 confirm, 9b resets outside the window (R002 original) | v3 | 9a = version 5, 9b = version 6 | **9a REJECTED, 9b REJECTED** by their criteria (2026-12-01, A008): near-strike 18/68 and 19/68 vs 13/69; matched trades worse more often than better; confirmation removed 1 trade per period and mostly delayed entries by 5 minutes; rejection accepted by the user (2026-12-01) |
| E010 | P1 candidate: replace only the VIX confirmation rules with short-term VIX change rules (R003, v3 spec section 10); acceptance criteria written before the run | v3 | v10 | Not started |
| E011 | P1 candidate: replace only the ADD confirmation rules with short-term ADD change rules (R003) | v3 | v11 | Not started |
| E012 | P1 candidate: both replacements together; run after the separate effects are clear (R003) | v3 | v12 | Not started |
| E015 | M003 candidate: a −10 side veto when VIX and ADD both moved against the side over 15 minutes (cross-market non-confirmation), judged at every step from the 10:00 logical step; design [research/M003-dynamic-behaviour.md](research/M003-dynamic-behaviour.md) | v3 | v15 | **REJECTED** by its criteria (2026-12-03, A017; development only, 8 runs from `94f13a8`): only trade frequency passed; base cell net P&L −709.78 vs −475.14 (−234.64 = −85.12 from avoiding the original entries, −149.52 from the replacements); replacements worse than veto-only in all 4 pricing cells; changed days 3 better, 4 worse; near-strike at 60 min 14/69 vs 13/69; rejection accepted by the user (2026-12-03) |

Order after E001 (R001, revised by R002): diagnostic capability (no decision changes) → E004 → E005 and E009
(independently, each against v2) → E007, E008, E003 → regime research (D005) and strike selection → E002, E006.
v2 becomes the official baseline only after E001's official run passes and the user approves it.

Decision after A005 (user, 2026-11-30): v3 is the official baseline and every experiment branches from it
independently. E004 runs next and its analysis is reviewed before any other experiment starts. E002 is deferred;
E002, E005 and E009 are re-prioritized after E004. The main objective remains entry signal quality, not
simulated exit performance. No new diagnostic facts or rule changes during E004.

Decision after A006 (user, 2026-12-01): E004 accepted, no further pricing model optimization now. Next E005,
then E009 after E005 is reviewed; each branches independently from v3 and they are not combined
automatically. E002 deferred until real option marks exist. v3 stays the official baseline; any candidate needs
its own review and human decision. Entry experiments are judged on underlying price-path metrics first, simulated
P&L second.

Decision after A008 (user, 2026-12-01): E009 rejected, versions 5 and 6 not adopted, v3 stays the official
baseline. Order: E003a (positive-gamma ablation), E003b (wall rule ablation), E007 (VIX), E008 (ADD), then D010
(realized volatility); priorities are reassessed after each experiment. E003a and E003b are independent
candidates from v3, never both factors removed together, `scoreThreshold` 5 kept, all unrelated settings
unchanged; criteria fixed before the run on entry quality and price paths, accounting for frequency, timing,
direction, strikes and removed trades; strategy review before implementation. E002 and E006 stay deferred;
quote collection continues.

Decision after A009 (user, 2026-12-01): E003 3a and 3b rejected, v3 stays the official baseline with the wall and
gamma rules at their current weights; no optimization of those weights or the threshold now; predefined criteria
are not modified. D012 (replacement entry degradation) recorded. E007 approved for design. Priorities: E007, E008,
D010, D012 research, then a layered entry architecture; reassessed after each experiment. E002 and E006 stay
deferred; quote collection continues.

Decision after A010 (user, 2026-12-01): E007 rejected; v3 stays the official baseline with both VIX confirmation
weights at 1 and threshold 5; no VIX weight or threshold optimization. Next: a focused D012 diagnostic
investigation on existing E005, E009, E003 and E007 results (timing, direction, strikes, counterfactuals, three
arms, sample independence), with no strategy change; its plan is reviewed before execution. E008 deferred
pending D012 (not rejected). D010 a future candidate; E002 and E006 stay deferred; quote collection continues.

Decision after A011 (user, 2026-12-01): KEEP_CURRENT; v3 stays the official baseline. D012 accepted as an
observational finding (replacement entries more often finished closer to the short strike at 60 minutes in all six
arms and both periods; all seven mechanism contrasts inconclusive) and closed, without a strategy change or a
delay-based hypothesis advanced to validation. E008 deferred as a lower research priority, merits open. Next: D010
approved for design (realized-volatility research plan against v3, reviewed before execution); data after
2026-11-24 preserved for validation.

Decision after A012 (user, 2026-12-01): KEEP_CURRENT_AND_BEGIN_RULE_ENHANCEMENT_RESEARCH. v3 stays the official
baseline. D010 inconclusive and closed for the current research cycle: no realized-volatility rule, no lower
threshold, no RV/IV threshold search, reserved validation data not used to rescue it; results preserved. Research
emphasis shifts gradually from rule ablation and diagnostics to rule enhancement. Next: D005 market regime
research, a focused research and candidate design against v3 (10:00 information first, existing data, price-path
outcomes, direction distinct from risk, CALL/PUT asymmetry, no broad search, no new diagnostic framework, one
simple testable rule change, criteria before testing, unseen validation data preserved), reviewed before
implementation; no full layered architecture yet. E008, E002 and E006 stay deferred; quote collection continues;
D012 preserved as observational.

Decision after A013 (user, 2026-12-02): KEEP_CURRENT_AND_INVESTIGATE_STRIKE_SELECTION. v3 stays the official
baseline. D005 stage A inconclusive (K1 variants INCONCLUSIVE, K2 INSUFFICIENT); no candidate, E013 undefined;
criteria not lowered, no alternative cuts, reference period not reopened; results preserved; the result does not
show that regime is irrelevant or explain D005's period dependence. Next: strike selection (D014) approved for
design, one focused candidate against v3 (entries and directions fixed first, width kept, no broad delta or
distance search, mechanical vs genuine improvement separated, credit and wall-scoring effects accounted for, the
full strategy evaluated separately if eligibility changes, P&L secondary, criteria before testing, unseen data
preserved), reviewed before implementation. D013 approved for design as a parallel engineering task (collector
corrections first). E008, E002 and E006 stay deferred; D010 closed; D012 observational; pricing research waits for
real quotes; quote collection continues.

## Research tasks (M)

User request of 2026-12-02:
- version 3 stays the official baseline;
- the existing raw data and the current simulated pricing model are used;
- data-quality corrections are handled separately;
- neither v3 nor the pricing model is changed, and no new raw-data parameters are needed;
- exploration uses development data only, and data after 2026-11-24 is preserved;
- findings, evidence, limitations and rejected hypotheses are saved for future sessions;
- previously rejected experiments are not repeated without new evidence.

| ID | Question | Status |
|---|---|---|
| [M001](research/M001-strategy-edge-validation.md) | Strategy edge validation: does v3 beat simple benchmarks (random direction, VWAP-only direction, random or first entry time, trading every day) at direction, timing and no-trade, judged on price-path outcomes before simulated P&L | **DONE; A015 APPROVED** (script `e15fcdf`, scored once, [result](research/M001/result-e15fcdf.md)): no incremental advantage of v3's scoring over simple benchmarks was established. Direction A1 NO EDGE (this sample shows no edge, p 0.69; A2 descriptive, 7 discordant entries); timing B1 EDGE by the pre-set rule (10 near events vs a random median of 26), but the comparison mixes timing with strike distance (median EM60 distance 1.62 in the 10:xx bucket to 0.77 in the 14:xx bucket), and the contributions cannot be separated; B2 descriptive; no-trade C1 NO EDGE (p 0.87); D descriptive (v3 has the highest M per trade of the listed benchmarks). Next: M002. Earlier: **APPROVED for an implementation plan** (second review, 2026-12-02; revision 2: data-eligible vs side-tradable, preview reads candle validity only through guarded loaders, the earliest locked step vs the first data-eligible step, d60 ≤ 1.0 EM60 confirmed as a pre-set exploratory threshold); plan `docs/superpowers/plans/2026-12-02-m001-strategy-edge.md`. Revision 1 after the first review (2026-12-02): B uses an exact 60-minute observation on a fixed EM60 scale, with times locked per day; C's primary benchmark is 10:30 on all days; one VWAP tie rule, and the fill check applies to benchmarks; conclusions narrowed, with INSUFFICIENT defined; the development guard is tested at both candle loaders. Entry-time facts: v3's side equals the VWAP side on 62 of 69 development entries; 57 entries in the 10:xx hour; 15 eligible days without a trade |
| [M002](research/M002-feature-effectiveness.md) | Independent feature effectiveness: the predictive value of SPX, VWAP, VIX, ADD, TICK and gamma, current values and recent changes; direction vs adverse-move risk; information and redundancy | **DONE; A016 APPROVED** (script `e48107a`, scored once, [result](research/M002/result-e48107a.md)): direction no CANDIDATE (VWAP benchmark NONE, five WEAK, range position INSUFFICIENT by the VWAP collinearity rule); adverse move six CANDIDATE in both scales and beyond realized volatility (opening range, VIX, \|30-minute move\|, \|30-minute VIX change\|, \|VWAP deviation\|, \|ADD\|); gamma descriptive. Earlier: **APPROVED for an implementation plan** (second review, 2026-12-02; revision 2: the raw-scale check covers the partial too, undefined values after locking give INSUFFICIENT, REVERSED is in the order and needs the raw-scale check, window boundaries are acceptance cases); plan `docs/superpowers/plans/2026-12-02-m002-feature-effectiveness.md`. Revision 1 (2026-12-02): signal at T and outcome from T + 5 (SPX at T = the valid T − 5 candle, equal to `facts.spx`); EM scale plus a raw percent-scale check (EM-only results SCALE-RELATED, not promoted); raw and partial correlations on common dates per feature and cell; fewer than 6 locked cells gives INSUFFICIENT; base sample = valid SPX/VIX at the fixed time; gamma descriptive. Earlier: direction (R_H, signed move in EM_H) and adverse move (X_H, two-sided max excursion in EM_H) as separate questions at 10:30/11:00/12:00/13:00 × 60 min / to 15:45; Spearman ρ per cell, day bootstrap, partial ρ over VWAP (direction) and over realized/implied (risk); CANDIDATE/WEAK/NONE/REVERSED; development only |
| [M003](research/M003-dynamic-behaviour.md) | Dynamic market behaviour (user focus, 2026-12-02, A016): trend continuation and acceleration, deceleration and exhaustion, confirmation and divergence between SPX, VIX and ADD; one candidate rule backtested against v3 | **CLOSED for this round; A017 APPROVED** (user, 2026-12-03: E015 REJECTED, v3 unchanged; deceleration, stall and same-direction acceleration kept as untested hypotheses). E015 (8 development runs from `94f13a8`, scored once, [result](experiments/E015/result-94f13a8.md)): the veto delayed 7 v3 entries (5 same side, 2 other side); 6 of them were take-profits under v3; E015 −234.64 vs v3 in the base cell; not supported on this development sample under simulated pricing; the SPX impulse idea hit none of v3's 69 existing entries, which does not prove it would change no trade (tie breaks). Earlier: **APPROVED for an implementation plan** (user, 2026-12-02: E015 the only candidate; v3 and E015 each in four pricing cells; entry identity checked day by day before P&L is read); plan `docs/superpowers/plans/2026-12-02-m003-e015-cross-divergence.md`. Revision 1 (2026-12-02): three-way decomposition (v3, v3 − vetoed with no replacement, E015; the trace replay expects 69 trades, 7 delayed 5–20 min, 5 same side and 2 other, none added or earlier); judged at the 10:00 logical step (points labelled 10:00 arrive about 10 s later), no veto on missing values; fixed pricing cells (1,1), (0.6,0.6), (0.6,1), (1,0.6); changed days by entry identity, unresolved days and missing 60-minute observations block a pass. Earlier draft: candidate E015 / version 15, a cross-market non-confirmation veto (a side scores −10 when VIX and ADD both moved against it over the last 15 minutes); available at the 10:00 step on 86 of 95 development days, no new fact and no engine change; affects 7 of v3's 69 development entry steps (3 at 10:00); a first idea (an SPX impulse toward the short strike) was dropped because it fires on none of v3's entry steps; development dates only, reference sealed |
| [M004](research/M004-dynamic-exhaustion.md) | Dynamic exhaustion (user, 2026-12-03, after A017): replace v3's static SPX exhaustion rules with rules on consecutive 10-minute momentum windows (acceleration, deceleration, stall, reversal); candidate E016 / version 16 | **APPROVED for an implementation plan** (user, 2026-12-03); plan `docs/superpowers/plans/2026-12-03-m004-e016-dynamic-exhaustion.md` adds: the mechanism comparison is about entry identity only (17 of 18 changed days differ from the removal-only replay; none of the earlier or added entries appear in it); all three facts checked against the candles before P&L; a priority-ordered verdict table with the unresolved-trade rules. Revision 1 (2026-12-03): states separate from the scoring condition (fixed 0.16 ≈ √(10/390); equal speed is not decelerating); exact-label lookup from T with no fallback and v3 step parity; removal-only replay changes 4 days and no earlier or added entry, so 17 of E016's 18 changes need the new rule; expectancy over resolved trades, 56–82 trades, unresolved rules, added trades reported on their own. Earlier draft: the two exhaustion rules are replaced by momentum-exhaustion rules (previous 10 min ≥ 1 EM10 in the trend, then momentum down by ≥ 1 EM10; same sides, 2 points); three new engine facts; momentum facts available at the 10:00 step on 91 of 95 development days; entry-identity replay: 18 changed days (6 earlier, 6 added, 4 later same side, 1 later other side, 1 removed), 74 trades, 0 tie breaks; development only, sealed periods kept |

## Data collection (outside TradeEvo)

- **Real option quotes (approved 2026-12-01, A006, D011).** Collect bid/ask quotes of the spread (both legs)
  during each position's life, aligned with the 5-minute evaluation steps where possible. TradeEvo has no data
  collection by design, so this is a collector task; the quotes will later be compared with the model's marks.
  It is independent of entry research and does not delay E005 or E009. Status: started (collector side).
- **D013 collector corrections (approved for design 2026-12-02, A013).** Session open and the 09:30 bar, an as-of
  market summary, the previous-close discrepancies and a trading calendar with closed-session files. Historical
  files are kept unchanged. Design: [diagnostics/D013-data-quality.md](diagnostics/D013-data-quality.md). Status:
  design approved for implementation (2026-12-02, revision 3). Next: outcome-free impact counts in TradeEvo;
  collector fixes outside TradeEvo. Impact counts done (result `e876782`). **Next research step** (user, 2026-12-02,
  A014): the collector fixes and their acceptance, with a valid 09:30 candle and GEX walls available before the
  open first. Real quote collection continues in parallel. **Superseded the same day** (user, 2026-12-02): collector
  changes are not considered for now, and the current data format is kept. D013's findings and impact counts stay
  recorded; no collector or engine change follows from them for now.

## Diagnostic capability (no change to trading decisions)

- Underlying observation continues after a trade exits, to exitBy: distance to the short strike at 30, 60 and 120
  minutes and at exitBy, minimum distance, and time near the strike (R001).
- Descriptive market facts in the trace, not scored: opening range against EM, 30- and 60-minute SPX trend,
  realized volatility, ADD trend, distance to each wall (D005, R001).
- A pricing model hash in the run manifest.
- Version 3 adds most of these (see the Versions section at the end of this file): the post-exit observation, the
  opening range, the 30-minute SPX trend and realized volatility, the VIX/ADD changes and the pricing hash. It does
  not add a 60-minute window (a v3 non-goal); wall distances already existed in v2 (`distCallWallPts`,
  `distPutWallPts`).

## Data periods

- Development: 2026-04-01 to 08-31.
- 2026-09-01 to 11-24: seen in A001, so it cannot validate hypotheses formed there. It also holds the pricing
  calibration days (11-02 to 11-19).
- Validation for new hypotheses: data after 2026-11-24.
- Data-quality fixes such as E001 use the whole period, because they are judged on correctness, not performance.

## Versions

| Version | Change | Status |
|---|---|---|
| 3 | Diagnostic facts only: new VIX, ADD and SPX facts, opening range, full observation of each trade to `exitBy`, `entryFacts`, fact coverage, pricing hash. No decision changes (spec: `docs/superpowers/specs/2026-11-30-odte-spx-v3-diagnostic-facts-design.md`; R003, R004, R005) | Candidate. Implemented; the official full-period run, the regression comparison against the v2 baseline and A005 are pending. v2 stays the official baseline until then |
| 3 | Official run `20261201-032900-a25a579d` (commit `55d93eb`, clean): regression against the v2 baseline PASS (0 differences; 131,460 expected new fields); A005 | Proposed as the official (diagnostic) baseline; human decision pending |
| 3 | Approved as the official (diagnostic) baseline by the user on 2026-11-30 (A005) | **Official baseline** |
| 15 | E015: v3 plus two −10 side-veto rules (`put-cross-divergence`, `call-cross-divergence`; VIX and ADD both against the side over 15 minutes); configs in `experiments/E015/` | REJECTED (A017, 2026-12-03); not adopted |
