# IRACS Phase 1 research handoff

**Status: PHASE 1 EXPLORATORY RESEARCH CLOSED. IRACS ON RESEARCH STANDBY.** Closed 2026-12-13 by the owner, who accepted the H2 closure and the limited H5 screening at reviewed commit `3be8c42c93ce1bd1bbc7e022eba0e4bfa61e72e3`.

**All evidence in this handoff is EXPLORATORY - NOT CONFIRMED, and the economic results are MODEL-PRICED.** No winning strategy or variant is designated. No threshold or trading rule was changed. Nothing here was recomputed: every number is quoted from a published report or aggregate named beside it. Branch `strategy/iracs`; `main` is unchanged at `ed3083dd566f65650bf16d78f94f5757131e9f6e` and nothing is merged.

**H5 conclusion (owner's): LIMITED SCREENING COMPLETED. INTRABAR EXECUTION RISK REMAINS UNRESOLVED.**

## 1. Original research objectives and hypotheses

IRACS (conceptual version 2.4, "Risk First, Direction Second") is an independent SPX 0DTE credit-spread strategy (put or call credit spread, at most one trade a day, 10-point width, entry window 10:00 to 12:00, mandatory exit by 15:45, five-minute decision clocks). It estimates the future adverse movement of the underlying separately for each side (ADR; NSLR is a sustained-low-risk probability and not a win probability) and treats NO TRADE as a valid day. It inherits no earlier rule and assumes no earlier association is a tradable edge. Source: [README](../../README.md).

The work ran as a gated sequence (task register IR001 to IR015, [task-list.md](../../task-list.md)): data readiness, features, pricing and construction, risk labels, estimator design, validation protocols, a support census, one historical risk validation (IR010), a registered sequential-decision protocol (IR011, S0 to S4), then exploratory economics (IR012-X, IR014-A).

The registered hypothesis (IR011 S0): candidate-relative risk predictions (ADR and NSLR from the R0 estimator, PRIMARY B/1.00) can be turned into causal, chronological, one-trade-per-session entry decisions that deliver more SAFE and fewer UNSAFE entries than non-risk-based entry. Registered primary comparisons: PCMP1 to PCMP5 (below).

Variants carried into the economic work: **V00** never trade; **V01** fixed 10:00 entry (benchmark); **V03** R0, ADR-only gate (AD1), conflict-wait rule C1; **V06** R0 with the stricter NSLR gate NS2; **V11** the RALL comparator predictor; **V17** persistence (k = 2); **V21** the P4U risk-evolution variant.

Economic hypotheses H1 to H6 were stated at the diagnosis (§4): H2 and H5 were tested and are closed (§5, §6); H1, H3, H4, H6 are deferred (§12).

## 2. S4 registered scientific verdicts

Run `S4-RUN-001`, completion seal `0f7c2010062b54f6ea94ecc9b4f67c7f36697c447c1ce0b03faaaa23068b4cb3`, protocol IRACS-SEQDECISION-0.1 with amendment A001, 148 registered dates (2026-04-01 to 2026-11-24). Source: [closure](../IR011-S4-readiness/s4-run-001-closure/s4-closure.md), [evaluation report](../IR011-S4-readiness/s4-run-001-evaluation/scientific-evaluation-report.md).

| ID | Comparison | Verdict | Reason |
|---|---|---|---|
| PCMP1 | V03 vs V11 | INCONCLUSIVE | GUARD (REF-ALL guard NOT_RECORDED) |
| PCMP2 | V06 vs V03 | INCONCLUSIVE | INSUFFICIENT_SUPPORT |
| PCMP3 | V17 vs V03 | INCONCLUSIVE | INSUFFICIENT_SUPPORT |
| PCMP4 | V21 vs V03 | INCONCLUSIVE | PRECISION (upper bound +0.0203 against a required -0.02) |
| PCMP5 | V03 vs V01 | **FAIL** | registered FAIL bound met |

**Zero primary comparisons passed.** Block-10 gives the same verdicts; configuration robustness and DELAY5 are NOT_ASSESSABLE. S4 scored only the unsafe/safe risk outcome (no credit, cost or P&L). **Non-reversal rule:** no economic result, in any study, reverses, softens or re-opens a registered S4 verdict.

Earlier, IR010 (one historical underlying-risk validation, IRACS-VALIDATION-0.2) gave C1 R0 vs REF PASS, C2 R1 vs R0 INCONCLUSIVE, C3 R2 vs R1 FAIL (no practical benefit); independent reproduction (IR010-D02) passed. Production suitability and profitability were outside that study ([report](../IR010-risk-prediction-validation/report.md)).

## 3. RUN-001 economic results and limitations

IR014-A RUN-001: one run (35 s, no retry) of V00, V01, V03, V06, V11, V17, V21 on the 148 registered dates under the frozen specification IRACS-ECONOMIC-0.2, implementation commit `71a13a7`. Two scenarios (Baseline primary, Conservative stress), zero-delay and one-bar-delay fills. Source: [report](../IR014A-economic-backtest/results-001/economic-report.md).

Baseline, zero-delay, full calendar, total net dollars per one-lot spread:

| V01 (benchmark) | V03 | V06 | V11 | V17 | V21 |
|---|---|---|---|---|---|
| -1,410.0 to -412.5 (one unresolved trade) | -86.0 | +482.1 | -129.2 | -209.8 | +311.9 |

The 131 resolved V01 trades total -423.3. **Conservative: every variant loses money**, at $28 to $33 per trade for all policies, so its totals largely follow trade counts.

Limitations that stay attached:
- **Model-priced**: Black-Scholes values from the frozen pricer, not quotes. No option quotes exist in the data.
- **Five-minute marks only**: stops and targets are tested at close marks; 7.9% of marks are unusable (missing bar or VIX) and one date has no VIX channel; trades exposed to missing marks are carried as unresolved or gap-exposed, never imputed.
- **One period, one regime, 148 dates all previously seen**; policies share dates, so intervals are optimistic.
- Total, mean and return are contractual bounds; win rate, profit factor and drawdown are scenario results.
- The scenarios are assumptions; credit and debit adjustments dominate Conservative results.

## 4. D1 to D6 economic diagnosis

Read-only diagnosis of the RUN-001 artifacts (DIAGNOSIS-003). Source: [report](../IR014A-economic-backtest/diagnosis-001/diagnosis-report.md).

- **D1, V06 vs V03:** +568 in Baseline, but five side-change dates carry 97% of it (+18 without them); +27 in Conservative.
- **D2, V21 vs V03:** +398 in Baseline, a conflict-resolution component (+573) and a later-entry component (-175); both components reverse sign in Conservative.
- **D3, credit and cost:** credit within the observed range does not predict stop frequency; the Conservative loss is friction (64% to 70% of credit), not low credit. No credit threshold was proposed.
- **D4, missing marks:** gap exposure mostly reflects holding time, not favourable fill modeling; about 4 to 6 hidden stops would remove the V06 and V21 Baseline totals, against 0.5 to 0.7 expected if gaps behaved like ordinary marks (illustrative arithmetic).
- **D5, concentration:** low at trade level; V06 and V21 each depend on two months.
- **D6, mechanisms and hypotheses:** mechanisms M1 to M3 (speculation) and testable hypotheses H1 to H6, none authorized by the report.

No variant was selected or ranked.

## 5. H2 conflict-wait findings (CLOSED)

Targeted study of the economic cost and opportunity value of C1 conflict waiting: 225 policy-dates on 71 distinct dates, four paired arms (immediate PCS, immediate CCS, C1, no trade) in both scenarios, first conflict clock chosen from sealed traces without outcomes; the C1 arm reproduced RUN-001 on all 450 rows. Source: [report](../IR014A-H2-conflict-wait/report.md), [closure](../IR014A-H2-conflict-wait/closure.md).

**Owner's conclusion: C1 conflict waiting has no consistent economic advantage or disadvantage across policies and execution scenarios. No new conflict-resolution rule is supported.** Baseline C1 was below the better immediate side for four of five policies; Conservative C1 was above both immediate sides for four of five but below no trade for all five, mostly because waiting trades less. The ex-post best side appears only as a NON-EXECUTABLE hindsight figure.

## 6. H5 screening findings (LIMITED SCREENING COMPLETED)

Fixed-VIX spot-excursion screening of the 936 zero-delay RUN-001 trades: each five-minute bar closing while a position was open priced at its high and low with the bar-close VIX. **Not an option-price bound**; no touch order, fill or intrabar volatility inferred; no original exit or P&L replaced. Source: [report](../IR014A-H5-screening/report.md), [closure](../IR014A-H5-screening/closure.md), data note [h5-data-availability.md](../IR014A-H2-conflict-wait/h5-data-availability.md).

Baseline: possible stop-level crossings missed by close marks in 1.4% to 2.3% of assessable pre-exit bars, a possible earlier stop on 3 to 5 target exits per variant (V06 5 of 53, V21 3 of 54, inside the range of the others); no bar flagged for both levels; Conservative flags are frequent because its stop sits close to the entry value. The screening is blind inside the missing marks, where the D4 concern lives.

**What is completed and what is not.** *Completed:* the limited screening, a fixed-VIX spot-excursion check using the existing five-minute OHLC, bar-close VIX, frozen geometry and the Java pricer. It is a screening and flags where close marks could have missed a level; it does not replace any RUN-001 exit or P&L. *Unresolved:* full intrabar validation, meaning whether and when stops and targets were actually reached inside each bar, with intrabar volatility, option prices and fills. That needs finer-grained data and is deferred (§12). The screening result must not be read as either confirming or excluding intrabar execution risk.

**Conclusion: LIMITED SCREENING COMPLETED. INTRABAR EXECUTION RISK REMAINS UNRESOLVED.**

## 7. Negative, inconclusive and exploratory evidence

Negative: PCMP5 FAIL (the risk-based V03 had the same 6 unsafe entries as fixed 10:00 with 11 fewer safe ones on common support); ADR and NSLR gates do not reduce the unsafe share against the fixed-clock baseline; NS1 is decision-identical to ADR-only; persistence has no identifiable effect; call-side gating has a higher unsafe share than fixed clock; R0 is not shown to beat REF at decision level; 69 of 148 dates (all of April to June) have no R0 decision; the benchmark V01 loses money in RUN-001; every variant loses in Conservative; C1 waiting shows no consistent economic effect (H2). Source: S4 report §12.

Inconclusive: PCMP1 to PCMP4; REF-ALL guard NOT_RECORDED; period splits DEGENERATE; configuration robustness and DELAY5 NOT_ASSESSABLE; intrabar execution risk (H5).

Exploratory, favourable but not confirmatory: V21 (P4U) had 2 unsafe and 1 unknown entries against 6 for V03 with 12 to 13 more safe entries; V06 and V21 are the only positive Baseline economic totals (+482, +312). They depend on a few dates or months and on model prices, reverse in Conservative, and carry no confirmatory weight. Nothing here is a recommendation.

**How V06 and V21 came into RUN-001.** They were pre-specified evaluation candidates, not retrospectively selected for inclusion. V03, V06, V17 and V21 are the designated primary variants of the registered variant registry (IR011-S1, "fixed in this registry before any outcome access"), and the economic plan evaluated the registered primary variants and comparators together (V00, V01, V03, V06, V11, V17, V21) with "no other variant, no tuning, no re-selection" ([registry](../IR011-S1-protocol-preparation/variant-registry.md), [plan](../IR012-IR014-economic-path/economic-backtest-plan.md)). What is after the fact is only the observation that V06 and V21 are the two positive Baseline totals among the variants evaluated; that observation, the 26-variant and 83-comparison multiplicity of S4, and the small sample keep the signal exploratory.

## 8. Reusable research and backtesting components

All in `strategies/iracs/` unless stated; every one has synthetic, hand-calculated tests (the pattern is mutation-checked per study; see `research/*/mutation-check-output*.txt`). Process lessons: [lessons-learned.md](../../lessons-learned.md).

| Component | Where | Use |
|---|---|---|
| Prefix-replay data validation and calendar | `src/python/iracs/data.py`, `calendar.py` | Causal five-minute bar and VIX availability rules; no carry-forward |
| Risk estimator, matching, values | `risk_values.py`, `matching*.py`, `value_*.py`, `features.py`, `support.py` | R0 and comparators |
| Sequential decision engine (S2) | `seqdecision_*.py` | Registered policy engine, resampler, evaluation |
| Census and S4 locked runner | `s3_*.py`, `package_c*.py`, `s4_*.py` | Outcome-free census, sealed and confined scoring |
| Economic engine (frozen IRACS-ECONOMIC-0.2) | `economic.py`, `economic_run.py`, `tools/ir014a_economic.py` | Entries, marks, stops/targets, scenarios, contractual bounds, paired bootstrap |
| Diagnosis, H2, H5 tooling | `tools/ir014a_diagnosis.py`, `conflict_wait.py` + `tools/ir014a_h2_conflict_wait.py`, `excursion.py` + `tools/ir014a_h5_screening.py`, `tools/ir014a_h5_data_inspection.py` | Read-only analyses on sealed artifacts |
| Java pricer and adapters (repo root `tradeevo-app`) | `com/tradeevo/pricing/ZeroDteOptionPricer.java`, `strategies/iracs/EconomicMarkCli.java`, `PackageCGeometryBridge.java` | The single pricing implementation, used for sealed geometry and all marks |
| Config and specifications | `config/`, `specifications/`, `contracts/`, `research/IR012X-economic-specification/specification.md` | Frozen inputs and registered text |

Production implementation (IR013) and Python/Java parity (IR014-B) do not exist and were not started.

## 9. External data and artifact locations

Nothing below is in the repository except where stated. Per-trade and per-date files and protected S4 files stay external. All are preserved unchanged.

| Item | Location |
|---|---|
| Raw day files: **dated snapshot**, 159 files named 2026-04-01 to 2026-12-10 in a directory listing on 2026-12-13 (an earlier IR001 audit listing showed 156 files to 2026-12-07; the count grows as data accrue). The registered research population is the 148 dates 2026-04-01 to 2026-11-24 and **everything after 2026-11-24 is sealed**; only the listing, never a file after that date, was read | `C:\Workspaces\sharedData\ODTE-SPX\rawdata` |
| Run outputs | `C:\Workspaces\sharedData\IRACS\runs\` (see list below) |
| Archives, authorizations, inputs, virtual environments | `C:\Workspaces\sharedData\IRACS\archives`, `authorization`, `inputs`, `venvs` |
| S4 run directory (service-owned, closed to the interactive account) | WSL `/srv/iracs-s4` |
| S4 owner release copy; owner tools | WSL `/home/gary/s4-release/S4-RUN-001`, `~/s4-tools` |
| Protected S4 files (not in repository) | `result.json` sha256 `84fe0728...b5ae`, `verifier-inputs.json`, `verifier-outcomes.json` |

Run directories under `...\IRACS\runs\`: `IR011-S3-C-CENSUS-RUN-006` (decision seal `da0df322...5154`); `PKC-C-S2-001` (sealed geometry, final seal `131c1144...2ab9`); `PKC-C-S4-PRIMARY-001` and three `-SYNTHETIC-` runs; `IR014-A-ECON-RUN-001` (manifest `b5a815db...14f7`); `IR014-A-ECON-RUN-001-DIAGNOSIS-001/-002/-003` (001 and 002 are superseded development passes, kept; 003 is the published one); `IR014-A-H2-CONFLICT-WAIT-RUN-001` (results `790ceffe...13bf6`, manifest `857acda4...8b7e`, per-date `observations.jsonl`); `IR014-A-H5-DATA-INSPECTION-001` (empty, aborted attempt) and `-002`; `IR014-A-H5-SCREENING-RUN-001` (results `dd4e29df...d2fe`, manifest `7f070521...031f`, per-trade `observations.jsonl`); earlier aborted census attempts (`IR011-S3-C-ABORTED-ATTEMPT-2`, `...RUN-003`, `-004`, `-005`) and `IR009-S01-001`; `PKC-C-S2-publication-diagnosis-20261210-001`. Authorized calendar: `config/authorized-calendar.json`, sha256 `f3744cef...0e75`. Track A (`strategies/odte-spx-credit-spread/`) and Track B (`market-research/` on `track-b/initialize-market-research`) are read-only references; Track B MR039 confirmation data is protected.

## 10. Requirements for future independent confirmation

Reproducing any historical result is not validation: all 148 dates have been seen, repeatedly. A confirmatory statement needs, per the S4 closure (the proposed S5 prospective confirmation on fresh sessions is the only route to one) and the limits Phase 1 found:

1. **Fresh dates.** Sessions after 2026-11-24 only (the sealed dates, and later sessions as they accrue). Opening them needs the owner's explicit authorization; none was opened in Phase 1.
2. **A frozen policy and rules written before any outcome is opened**: one primary comparison against the fixed-clock benchmark, with thresholds registered in advance and no tuning. Exploratory evidence, including the Phase 1 results, may guide which candidate policy is chosen, provided the selected policy is fully frozen (variant, predictor, gate, conflict rule, parameters) and recorded **before** any independent confirmation data are opened. Nothing may be selected or adjusted from confirmation outcomes. Phase 1 designates no candidate.
3. **Support that can reach a verdict.** Support floors and precision requirements must be registered in advance for the new study. They are set for that study's own population and design and need not automatically duplicate every S4 threshold (S4's floors and precision limits are reference points, not a template). More of the same 148 dates cannot resolve the S4 inconclusives. Two coverage issues are kept apart:
   - **Historical warm-up limitation.** R0 uses an expanding prior-session history (Profile B: minimum 60 supported dates, 30 selected neighbours, minimum 30 comparable dates). R0 has no decision on any of the 57 April to June dates, which is consistent with that warm-up on a sample that starts on 2026-04-01 (the S4 report records the zeros but does not state the cause itself). A future study that starts with an established history, or registers the warm-up exclusion in advance, changes this limitation.
   - **Intrinsic R0 matching coverage limitation.** Beyond the warm-up, R0 support is partial in later months (July 12 of 19 dates, November 3 of 8), and R0 loses 836 of 7,104 records to a neighbour-support or unknown-prediction state that REF does not have (the S4 report gives this total, not a split by month, so how much of it falls inside or outside the warm-up is not recorded). This part reflects the matching method and the candidate-relative neighbour requirement rather than the sample start; added history may reduce it but is not shown to remove it, and it must be reported as availability.
   The REF-ALL guard (NOT_RECORDED) must also be resolved or the comparison excluded by registration.
4. **Independent verification** of any sealed result, and registered multiplicity control (S4 evaluated 26 variants and 83 comparisons; only the five primary verdicts had a multiplicity guarantee).
5. **For any economic claim**: a separately registered economic specification, and the non-reversal rule between safe-yield verdicts and dollars. Two data improvements are different things and neither alone guarantees executable fills:
   - **Finer-grained model pricing** (one-minute or finer SPX, an intrabar VIX series) would reduce the intrabar uncertainty of the five-minute marks, but the option values remain model prices, not tradable prices.
   - **Quote-based economic validation** (option quotes, bid and ask, sizes) would test the prices and costs assumed, but without fine-grained timing it would not show when a stop or target was actually reached, and neither shows that an order would have been filled at the quoted price (queue, size, slippage, latency, market impact).
   Observing fills, stops and the intrabar risk (H5) needs both kinds of data and, to claim actual executable fills, evidence of real or simulated order execution, registered in advance.

## 11. Remaining administrative closure checks (separate from the research record)

**COMPLETED 2026-12-13: both checks PASSED** (owner-run; report archived at `research/IR011-S4-readiness/s4-run-001-evaluation/evidence/owner-reports/s4-closure-checks-001.txt`, sha256 `0072fd95...272e`, `RESULT: both closure checks PASSED`; recorded in section 6 of the [S4 closure record](../IR011-S4-readiness/s4-run-001-closure/s4-closure.md)). No administrative closure work remains. The original wording follows for the record. These were administrative checks, not scientific findings. The two S4 execution checks needed root on the WSL host: (1) authentication of the published run as the service account (`verify_published_run` through `runuser -u iracs-s4`); (2) confirmation that `/srv/iracs-s4/work` is empty. Script `~/s4-tools/owner-s4-closure-checks.sh` (sha256 `ed92becb...d547a`; repository copy `research/IR011-S4-readiness/s4-run-001-closure/owner-s4-closure-checks.sh`), run as `sudo bash ~/s4-tools/owner-s4-closure-checks.sh ~/s4-reports/s4-closure-checks-001.txt`. It is read-only and re-runs nothing. A failure would have been recorded as a verification limitation and would not have changed any scientific verdict. The agent has no sudo.

## 12. Unresolved hypotheses and deferred work

**Deferred, each needs separate owner authorization and none can be run on RUN-001 alone:**
- **H1** (the NS2-kept side vs the side V03 takes after waiting, on new dates), **H3** (the evolution gate's value as conflict resolution, under a third friction model and on new dates), **H4** (Conservative loss as friction on five-minute marks; needs quote-based fills or one-minute marks), **H6** (five-minute entry shift changes P&L through a few flips).
- **Finer-data H5 (full intrabar validation)**: the limited screening is complete; the full intrabar validation stays unresolved until finer-grained data (one-minute or finer SPX, an intrabar VIX series) and, for actual executable fills, option quotes and execution evidence are available (§10, item 5).

**Not authorized, not started:** IR012 (complete strategy specification), IR013 (production Java implementation), IR014-B (Python/Java parity), IR015, S5 prospective confirmation, any new policy or conflict-resolution rule, any rerun, any new historical calculation, any reserved date.

**Open scientific questions (not hypotheses with a plan):** whether the exploratory P4U (V21) signal survives fresh data; why the V06 and V21 positive totals reverse under the Conservative scenario; the credit asymmetry between PCS and CCS (CCS carried the higher credit on every conflict date in H2); how much of R0's missing coverage is historical warm-up and how much is intrinsic to its matching (§10, item 3).

## Acceptance and clarifications (2026-12-13)

The owner accepted this handoff at commit `e0543da46ccd2da92a04868d8b47d15301f19f12`. Section 10 is accepted as **future research guidance, not as a newly registered confirmation protocol**. The clarifications at §6, §7, §9, §10 (items 2, 3 and 5), §12 and the changes above are documentation-only: no scientific verdict, original result, specification or artifact was changed, and nothing was recomputed. The facts used were read from the registry, the S4 report and a directory listing.

## Standby

IRACS is on research standby from 2026-12-13. No work is scheduled. Resuming needs an owner order naming the task. The repository state at this handoff is the commit that adds this file on `strategy/iracs`; every earlier commit, report, specification, implementation and external artifact is preserved unchanged.
