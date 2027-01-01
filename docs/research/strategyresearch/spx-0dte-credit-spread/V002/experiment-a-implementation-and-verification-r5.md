# EXP-V002-A: implementation and controlled verification (V002 r5)

Status: implementation ready for review. **No historical arm (A0 to A3) has been run.** Historical fidelity, scientific
validity and economic validity are not established.

## 1. Source and repository identities

| Item | Identity |
|---|---|
| Repository and branch | `GaryChengld/TradeEvo`, `strategy/strategyresearch-spx-v002` |
| Starting HEAD | `eef1ad4afa651d3f86bfaa68f8b31f2e3b5570c9` (clean tree) |
| Frozen protocol | StrategyResearch `9c05b49823023e0ec0640f9c210be396ae63f147`, Draft 2 |
| Specification / E1 / S1 / E2 | `ceabb539e313e7a03694e6b6f98583b9df845628` / `8ccd72c291f933b224c36234b95944e2bbe30843` / `ec7187825dc77f9589b3acddac7dadff3e807a33` / `dd890e67b34562e8376b6dd2b2f98fd67a376ff6` |
| Accepted scientific report (Rev 4) | `cea96bc357c3ced7ba8e7855c113fc654e37582c` |
| Original run | `v002-r5-exploratory-001`; execution source `ecbdd58f55d1d30b62913edba080d41fbf03f9a2`; publication `c2245e9bf2406c8dadba3872db427fd9395cd467` |
| Population SHA-256 | `090b7d57c6587fe969e43d3a6ffbffb1605ec00d7144f1124976c9aed497047e` |

Private documents were read from a separate bare clone; the Research Agent's working tree was not touched. The frozen
protocol's header still reads "Protocol frozen: NO"; it was not edited, and the commit above is the frozen identity.
No source under `tradeevo-app/src`, `tradeevo-core/src` or any `pom.xml` differed between the original execution source
and the starting HEAD.

## 2. Authorization and freeze

The Owner authorized initialization, preflight, implementation, controlled verification and engineering documentation,
and later instructed commit and push to this branch (no merge). A0 replay, A1 to A3 execution, any further backtest and
adoption are **not** authorized.

## 3. Inherited implementation

V002 r5 runs on the shared V001 session lifecycle and `HistoricalAtomicSimulator`; exit rules are in
`TradingDecisions.exit`; the original population is run by `V002HistoricalPopulation`. The baseline suite passed
before any change.

## 4. Architecture decisions

1. An experiment is an optional `(arm, recorded entry)` pair. Without it every path is the frozen one.
2. Suppression happens inside the frozen rule evaluation: the suppressed rule is still evaluated, removed from the
   fired list, and recorded as `SUPPRESSED_CONDITION_TRUE` or `_FALSE`.
3. Entry is replayed, not recomputed: the recorded decision-time selection is applied, and each recorded entry order
   receives its recorded report. A replayed order that differs from the record fails the run.
4. Only entry inputs are read from the original run. Exits, closing orders and settlement are produced fresh per arm.
5. The A0 gate and all treatment analysis are a separate Python tool over recorded JSONL, using exact decimals.
6. Treatments are refused unless a gate file says `PASS` for the same source commit and the same A0 output bytes.

## 5. Files changed

| File | Change |
|---|---|
| `spxv002/ExitArm.java` (new) | Arms A0 to A3 and what each suppresses |
| `spxv002/FixedEntry.java` (new) | Loads recorded entry inputs; execution port that replays entry reports |
| `spxv002/LifecycleCoverage.java` (new) | Per-check availability of bar, VIX and MODEL marks after entry |
| `spxv001/ExpAReplay.java` (new) | Launcher: `PREFLIGHT`, `CONTROL`, `TREATMENTS` |
| `spxv002/TradingDecisions.java` | Arm-aware overload of `exit`; the public method is unchanged |
| `spxv002/V002Session.java`, `ControlledRun.java`, `HistoricalRun.java` | Pass the optional experiment through |
| `spxv001/V001Session.java` | `GridPolicy.heldSettlementOutcome()`, default unchanged |
| `spxv001/EntryEvaluation.java` | New reason `SETTLED_HOLD_COMPARATOR`, used only by A3 |
| `spxv001/V002HistoricalPopulation.java` | Some members changed from private to package visibility |
| `scripts/v002-exp-a-evidence.py`, `scripts/test_v002_exp_a_evidence.py` (new) | Partitions, gate, evidence package |
| `V002ExpAExitArmTest.java`, `ExpAReplayTest.java` (new) | Controlled verification |

Paths under `tradeevo-app/src/{main,test}/java/com/tradeevo/strategies/`.

## 6. Fixed-entry contract

For each session: the `SEEK` decisions from 10:30 to 13:30 (reason and selected entry) and every `SELL_LIMIT` order with
its fills, cancellation and costs, including unfilled attempts. All 148 sessions stay in the population (143 entries,
5 no-trade: 2026-04-02, 04-07, 04-14, 05-05, 05-18). There is no E-P and no re-entry. No original post-entry value is
read.

## 7. Treatment isolation

| Arm | Suppressed | Kept |
|---|---|---|
| A0 | none | frozen stack |
| A1 | ordinary R2 through 15:45 | 15:50 deep break (`LATE_1550`), all other rules |
| A2 | harvest through 15:45 | all other rules |
| A3 | every strategy closing order, including 15:50 and `EXIT_LATE_DATA` | entry, observation, settlement |

A3 settles as `SETTLED_HOLD_COMPARATOR`, pays entry fees only, and its settlement charges are unknown. Each arm builds
its own session, journal and simulator. When an arm removes the only 15:45 trigger, the frozen 15:45 hold rule then
applies to that arm.

## 8. Full-lifecycle preflight

**Result: PASS.** Traded 143, no-trade 5, blocking (Category B) gaps 0, every traded session has an official settlement
value and matching series. Input preflight is byte-identical to the original run's `preflight.json`.

Category A (expected; the frozen rules apply): 116 checks in 19 sessions; execution mark unavailable 116, VIX
undetermined 115, decision mark unavailable 93, bar pending 1. Largest: 2026-04-01 (55), 11-06 (19), 04-20 (13),
04-24 (8). VIX is undetermined at 15:45 for held positions on 04-01, 04-20, 04-24 and 11-06 (and on the no-trade
session 04-02), matching the protocol's five.

Output: `C:\Workspaces\sharedData\ODTE-SPX\V002\verification\exp-a-preflight-002`. Run `exp-a-preflight-001` predates
a launcher change and is retained.

| File | SHA-256 |
|---|---|
| `lifecycle-preflight.json` | `5c1ddad6073618bdb460471fce908a75abdfb5fc983526f387c2dd6f53155344` |
| `input-preflight.json` | `4ce9c205aa36fc4c47336d48c2bb8d8b2d5301d4421c80380d7a2a2a82811197` |

Limit: availability is checked at each five-minute check through 15:50, not continuously to 16:00. Behavior after a
late unfilled close is covered by controlled case 14.

### Independent reproduction of predeclared expectations

Computed from the original records and the official settlement mapping, without running strategy code. All checks pass
(`verification\exp-a-partitions-003`):

- Baseline: 148 sessions, 143 trades, 5 no-trade; harvest 60, deep break 65, deterioration 16, survival cap 1, time
  settled 1; 142 closed by fill, 1 settled; gross -183.688067940800035; fees 855; adjusted -1038.688067940800035;
  maximum drawdown 1774.210116872578728.
- A1: 78 non-R2, 18 R2 with R3 co-trigger (dates as listed in the protocol), 47 R2 alone; R2 fired on no other trade.
- A2: 83 non-harvest, 60 harvest.
- A3: 143 settled, gross 4507.4033714133760800, fees 429, difference 4691.0914393541761150, 8 full-width.
- VIX 15:45: the five dates, out of 144 sessions with side observations.

An earlier run (`-001`) failed the VIX check because the tool also counted no-trade sessions with no observations; the
definition was corrected. `-002` passed before later edits to other parts of the tool.

## 9. Controlled verification traceability

`E` = `V002ExpAExitArmTest`, `R` = `ExpAReplayTest`, `P` = `test_v002_exp_a_evidence.py`. All cases use synthetic data.

| Case | Implemented in | Verification | Observed | Result |
|---|---|---|---|---|
| 1 stack preserved | `TradingDecisions.exit` | E `a0PreservesTheFrozenStack` | A0 snapshots and closing orders equal the frozen session, including R1, D, R2+R3, H, L, 15:50 | PASS |
| 2 R2 suppression isolated | `ExitArm` | E `suppressionIsIsolatedWhenTheConditionNeverHolds` | Same orders, money and market fields; only rule statuses differ | PASS |
| 3a R2+R3 | `exit` | E `r2AndR3CoTriggerSubstitution` | A1 primary is deterioration, same closing order | PASS |
| 3b R1+R2 | `exit` | E `r1AndR2SuppressedConditionIsDiagnosticOnly` | Same exit; R2 logged suppressed | PASS |
| 3c R2 alone, recovery | `exit` | E `r2AloneThenRecoveryExitsLaterByTheFirstActiveRule` | No action, later exit by another rule | PASS |
| 4a harvest suppression isolated | `ExitArm` | E `suppressionIsIsolated...` | A2 equals A0 | PASS |
| 4b harvest true | `exit` | E `harvestSuppression` | No order, suppressed status, later deep break acts | PASS |
| 4c higher rule with harvest | `exit` | E `higherRuleWinsOverASuppressedHarvest` | Same exit and execution | PASS |
| 5 comparator settlement | `V002Session`, `V001Session` | E `holdComparatorSettlement` | Debits 0, 5, 10; no closing order | PASS |
| 6 unfilled and pending closes | frozen lifecycle | E `unfilledClosesSettleWithTheTriggerReason` | Resubmitted, cut off at 16:00, `_SETTLED` in A0, A1, A2 | PASS |
| 7 missing mark | `exit` | E case 3c test | Mark rules not evaluable; A1 deep condition only logged | PASS |
| 8a 15:50 deep break | `exit` | E `lateDeepBreakIsRetained` | A0, A1, A2 exit deep break | PASS |
| 8b 15:50 bar not valid | `exit` | E `lateDataExit` | A0 to A2 `EXIT_LATE_DATA`; A3 none | PASS |
| 9 residual accounting | simulator, tool `measures` | R `everyArmKeeps...`; P complete-net test | Entry fees only (3.00); complete net `UNAVAILABLE` when anything settled | PASS |
| 10 fixed-entry identity | `FixedEntry` | R `everyArmKeeps...`, `controlReplay...`, `aChangedRecordedEntryStopsTheReplay` | Entry orders and side states identical; a changed order stops the run | PASS |
| 11 arm independence | per-arm construction | R `everyArmKeeps...` | Forward and reverse order give identical results | PASS |
| 12 paired reconciliation | tool `paired` | P `test_paired_differences_reconcile_with_arm_totals` | Sum of differences equals difference of totals for gross, fees, adjusted | PASS |
| 13 underlying gap | `exit` | E `underlyingGap` | A0 to A2 `EXIT_DATA_GAP`; A3 records only | PASS |
| 14 late exit, no mark | frozen lifecycle | E `lateExitWithoutAMarkSettles` | Settles as `EXIT_DEEP_BREAK_SETTLED` | PASS |
| 15 missing settlement | `ExpAReplay.requireUsable`, tool | R `missingSettlementStays...`; P `test_missing_settlement_is_registered_and_never_a_zero` | Registered unassessable, totals incomplete; control stops | PASS |

Class G in case 15 is a research classification and is not assigned by engineering.

Additional: a settled control replay reproduces closure, transitions and causes; the gate refuses a failed or altered
gate file; the launcher refuses a wrong authorization string; the gate passes the original against itself and fails on a
1e-15 change or one altered rule status. The `report` command ran end to end on synthetic arm outputs.

## 10. Regression

| Suite | Result |
|---|---|
| `./mvnw -o clean test` | BUILD SUCCESS; core 63, app 1022; 0 failures, 0 errors, 0 skipped |
| New Java tests within that | `V002ExpAExitArmTest` 14, `ExpAReplayTest` 7 |
| `test_v002_exp_a_evidence.py` | 13 passed |
| All `scripts/test_*.py` | 1537 run, 0 failures, 21 skipped |

Logs: `C:\Workspaces\sharedData\ODTE-SPX\V002\verification\exp-a-tests-001`.

## 11. Accounting and evidence readiness

The `report` command produces: manifest with input hashes, arm definitions, partition reconciliation, control fidelity,
invariance by category A/B/C, per-arm measures, 148-row session and 143-row trade tables, paired tables, order/fill/fee/
settlement reconciliation, transition matrices (A1 co-triggers separate), suppressed-trigger diagnostics and paths,
coverage ledger, late exposure, tail summary, leave-one-session-out, missing register, assessability, criterion mapping,
preflight files, data dictionary and checksums. It issues no hypothesis disposition or recommendation. It stops with an
error on an invariance or reconciliation failure and keeps the files.

Conventions: the gate compares exactly, with no tolerance. The accepted floating-point convention (1e-12 absolute plus
1e-12 relative; cushion residual at most 3.33e-16) is cited and not applied. A closing-fill bound is
`NOT_ESTABLISHED`.

## 12. Future A0 fidelity procedure (needs Owner authorization)

Build from a clean committed tree; untracked files make the build dirty, and the launcher then refuses.

```bash
./mvnw -o clean test
# CP: java.class.path from tradeevo-app/target/surefire-reports/TEST-*ExpAReplayTest.xml
java -Xmx8g -cp "$CP" com.tradeevo.strategies.spxv001.ExpAReplay CONTROL <bundle> <archive> <original-run> <new-control-dir> <commit-40-hex> V002_R5_EXPERIMENT_A_HISTORICAL_EXECUTION_AUTHORIZED
python scripts/v002-exp-a-evidence.py gate <original-run> <new-control-dir> <new-gate.json>
```

The gate compares excluded dates, every session's status, closure, position, orders, fills, fees and accounting, and
every decision's time, reason, rule statuses, exit values and market fields, plus the totals in section 8. Excluded as
run-specific: run IDs, journal ordinals, receipt and lifecycle sequences, direct cause, fee runtime sequences, and the
replayed `entry` field. If it fails, stop; do not add tolerances.

## 13. Future treatment procedure (needs a passed gate)

```bash
java -Xmx8g -cp "$CP" com.tradeevo.strategies.spxv001.ExpAReplay TREATMENTS <bundle> <archive> <original-run> <new-treatment-dir> <commit-40-hex> V002_R5_EXPERIMENT_A_HISTORICAL_EXECUTION_AUTHORIZED <control-dir> <gate.json>
python scripts/v002-exp-a-evidence.py report <original-run> <control-dir> <gate.json> <treatment-dir> <bundle>/official-pm-settlement-mapping-r5.json <new-evidence-dir>
```

All output paths must be new; nothing is overwritten.

## 14. Limitations

1. **The original run's `runs/` directory (raw typed journals) is missing** from the retained run root and was not found
   elsewhere on this machine. Entry replay and the gate use `sessions.jsonl` and `decisions.jsonl`, whose checksums
   match the recorded list. Record-by-record journal comparison with the original is not possible.
2. The controlled-evidence bundle lives under a `.codex\visualizations` folder. It should be copied to durable storage
   without changing its bytes.
3. The gate has not been run on a real A0 output, so A0 fidelity is unknown.
4. The `report` command has run only on synthetic outputs.
5. The new comparator settlement is exercised on the put side; call-side debits rely on the shared frozen formula.
6. Determinism is shown on synthetic data, not by a repeated full-population run.
7. `ExpAReplayTest` takes about six to seven minutes, mostly the engine's journal writing, and lengthens the suite from
   about 2.5 to 9 minutes.
8. Arm execution will take hours: the original run took 6 h 39 min for three variants.

No Category B gap and no departure from the protocol is known.

## 15. Reproduction

```bash
export JAVA_HOME="/c/Program Files/Java/jdk-25.0.4.1"
./mvnw -o clean test
(cd scripts && python -m unittest discover -p "test_*.py")
python scripts/v002-exp-a-evidence.py partitions <original-run> <bundle>/official-pm-settlement-mapping-r5.json <new-dir>
java -Xmx8g -cp "$CP" com.tradeevo.strategies.spxv001.ExpAReplay PREFLIGHT <bundle> <archive> <original-run> <new-dir>
```
