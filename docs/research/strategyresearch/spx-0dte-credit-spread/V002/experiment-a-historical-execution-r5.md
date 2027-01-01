# EXP-V002-A: historical execution (V002 r5)

Status: execution complete, ready for Coordinator review. Retrospective controlled historical MODEL experiment, **not
independent validation**. This report gives no hypothesis disposition, interpretation or recommendation.

| Result | Value |
|---|---|
| A0 to A3 | All executed over 148 sessions (143 entries, 5 no-trade) |
| `CONTROL_REPLAY_FIDELITY` | **PASS**, 0 differences |
| `JOURNAL_LEVEL_REPRODUCIBILITY` | **NOT_ASSESSABLE** |
| Treatment invariance, A1 / A2 / A3 | PASS / PASS / PASS, 0 violations |
| Accounting reconciliation | 572 of 572 arm-trades PASS |
| Fixed-entry reconciliation | 592 of 592 arm-sessions PASS |
| Missing or unassessable register | Empty |

## 1. Identities

| Item | Identity |
|---|---|
| Frozen protocol (Owner-authorized identity, CR-A06) | StrategyResearch `9c05b49823023e0ec0640f9c210be396ae63f147`, Draft 2 |
| Specification / E1 / S1 / E2 | `ceabb539e313e7a03694e6b6f98583b9df845628` / `8ccd72c291f933b224c36234b95944e2bbe30843` / `ec7187825dc77f9589b3acddac7dadff3e807a33` / `dd890e67b34562e8376b6dd2b2f98fd67a376ff6` |
| Previous reviewed checkpoint | `d5c9027a78917697ab5a16b1c3071c9b02610aef` |
| Execution source | `c409e8a30bff57ce95137f6af53722394e29f946`, clean build (`dirty=false`) |
| Original run | `v002-r5-exploratory-001`, execution source `ecbdd58f55d1d30b62913edba080d41fbf03f9a2` |
| Population SHA-256 | `090b7d57c6587fe969e43d3a6ffbffb1605ec00d7144f1124976c9aed497047e` |
| Original `sessions.jsonl` | `c8b349166dcb2307257555fd7967a595f543506c36e8af148023336e8bb85826` |
| Original `decisions.jsonl` | `cede4d29c3d81dad7b173353172fc29b5ef6737db199277dc6bed7e94880f8c0` |
| Settlement mapping | `535a00e94a38e39a65c553315e820517bfa89898d738a443e74ce9d20d60765b` |
| Gate file | `661f63a93ee37f3bee80329a7c51aada5b275eee3be2aa7e69e93f690ddd5cbd` |

The protocol header still reads "Protocol frozen: NO". Its commit is the frozen identity, recorded in every run
manifest. StrategyResearch was not modified.

The original checksums still matched after execution. The protocol, specification and arm definitions were not changed
after execution began, and no source or tool changed between A0 and the treatments.

## 2. Coordinator conditions

| Condition | Disposition |
|---|---|
| CR-A01 original evidence | Met with a stated limit. 58 required fields in the retained records, 0 missing. The original `runs/` journals are unavailable, so journal-level comparison is `NOT_ASSESSABLE` (section 5) |
| CR-A02 durable inputs | Met. Copied without changing bytes to `V002\verification\exp-a-inputs-001`; source and destination checksum lists are identical (`f9f43de7024458baecab6fe0a3e9c960b9ae54ab70f1fe45ef55f359b471c2f6`). Originals retained |
| CR-A03 comparator settlement | Met. `ExpAReplayTest.holdComparatorSettlesCallSpreads` covers bear-call OTM, partial and full width: no closing order, entry fees only, unknown settlement charges, complete net unavailable, `SETTLED_HOLD_COMPARATOR` |
| CR-A04 lifecycle reconciliation | Met (section 4) |
| CR-A05 resources | Met (section 9). Arms ran one after another; no failure or resume |
| CR-A06 protocol identity | Met (section 1) |

Changes after the reviewed checkpoint are in `c409e8a`: a stricter gate, the added settlement and mark-age tests, and
evidence-tool additions. No trading rule changed.

## 3. Environment

Windows 11 Pro, 16,227 MB physical memory, 8 logical processors; Oracle JDK 25.0.4.1 with `-Xmx4g`; Python 3.12.10.
The arms ran from a frozen copy of the compiled classes and 71-entry classpath (`runtime\`, checksums in
`runtime-sha256.json`), driven by `run-experiment.ps1` as a detached process.

## 4. Verification before execution

### 4.1 Protocol section 13.1 reconciliation

`INPUT_COVERAGE_VERIFIED` means the preflight found the historical inputs at each discrete five-minute check.
`CONTROLLED_CAPABILITY_VERIFIED` means synthetic tests show the behavior. Neither is continuous coverage to 16:00.
`HISTORICAL_BEHAVIOR_PENDING` was the state of every lifecycle behavior before execution; section 7 records what
occurred.

| Stage | Before execution | Evidence |
|---|---|---|
| Entry and activation | INPUT_COVERAGE_VERIFIED, CONTROLLED_CAPABILITY_VERIFIED | Preflight 143 of 143; `ExpAReplayTest` fixed-entry cases |
| Ordinary checks to 15:45 | INPUT_COVERAGE_VERIFIED | Preflight bar, VIX and MODEL availability |
| 15:45 late decision | INPUT_COVERAGE_VERIFIED, CONTROLLED_CAPABILITY_VERIFIED | Preflight (VIX gaps listed); `V002CategoryARecordingPreparationTest.lateDecisionExpiryRetryAndResidualSettlementAreCausallyRecorded` |
| 15:50 observation, 15:51 decision | INPUT_COVERAGE_VERIFIED, CONTROLLED_CAPABILITY_VERIFIED | `V002ExpAExitArmTest` cases 8a, 8b |
| Closing-order submission | CONTROLLED_CAPABILITY_VERIFIED | `V002ExpAExitArmTest`; `V002FrozenLifecycleExamplesTest` |
| Mark and execution availability to 16:00 | CONTROLLED_CAPABILITY_VERIFIED | `HistoricalAtomicSimulatorTest`: mark at exact maximum age eligible, older rejected; no new match after cutoff |
| Expiry and cancellation | CONTROLLED_CAPABILITY_VERIFIED | `HistoricalAtomicSimulatorTest`: neither is finality |
| Zero-fill finality and resubmission | CONTROLLED_CAPABILITY_VERIFIED | `V002FrozenLifecycleExamplesTest` J12, J22, K1, K5; `ExpAReplayTest` case 14 |
| Pending-order reconciliation | CONTROLLED_CAPABILITY_VERIFIED | Same: pending orders are not closed |
| Residual position | CONTROLLED_CAPABILITY_VERIFIED | `V002CategoryARecordingPreparationTest.abnormalPartialFillFinalityFlattensActualResidual`; `V001ExecutionTest`; `ExpAReplayTest` contract identity |
| Official settlement | INPUT_COVERAGE_VERIFIED, CONTROLLED_CAPABILITY_VERIFIED | Preflight value and series for all 143; comparator tests |
| Final accounting and closure | CONTROLLED_CAPABILITY_VERIFIED | `ExpAReplayTest`; `test_v002_exp_a_evidence.py` |

### 4.2 Preflight

**PASS**: 143 traded, 5 no-trade (2026-04-02, 04-07, 04-14, 05-05, 05-18), 0 Category B gaps. 116 Category A checks in
19 sessions, listed in `lifecycle-preflight.json`; late-session VIX is undetermined for held positions on 04-01, 04-20,
04-24 and 11-06. The file is identical in the frozen-runtime preflight, A0 and the treatments
(`5c1ddad6073618bdb460471fce908a75abdfb5fc983526f387c2dd6f53155344`).

The 78 / 18 / 47 and 83 / 60 partitions were reproduced from the original records before execution.

### 4.3 Tests

Controlled cases 1 to 15 are traced in `experiment-a-implementation-and-verification-r5.md` section 9. Final runs on the
tree committed as `c409e8a`:

| Suite | Result |
|---|---|
| `./mvnw -o test -Dtest=!ExpAReplayTest` | core 63, app 1016; 0 failures |
| `ExpAReplayTest` | 8 passed |
| All `scripts/test_*.py` | 1542 run, 0 failures, 21 skipped |

The Java suite ran in two parts because Claude Code stopped a single background run for low system memory. Logs:
`V002\verification\exp-a-tests-002`.

## 5. A0 control fidelity

Exact comparison, no tolerance: 148 sessions, 10,508 decisions and 307 entry checks, **0 differences**. All 11
population targets and the 143 per-trade values matched.

| Item | Reproduced value |
|---|---|
| Sessions / trades / no-trade | 148 / 143 / 5 |
| Exit reasons | harvest 60, deep break 65, deterioration 16, survival cap 1, time settled 1 |
| Closed by fill / settled | 142 / 1 |
| Gross | -183.688067940800035 |
| Known fees | 855 |
| Known-fee-adjusted | -1038.688067940800035 |
| Maximum drawdown | 1774.210116872578728 |

**Not compared, because they are specific to a run:** session `runId`, `result.binding.runId`, `result.sessionRun.id`,
`result.binding.identity.implementation`, `result.journalRecords`, `finalAccounting.lifecycleOrdinal`; decision `runId`,
`journalOrdinal` and `entry`. All other fields, including receipt sequences, direct causes and fee sequences, were
compared.

**Limits.**
- Entry selection is replayed, not recomputed (protocol section 5). The recorded entry reason and selected entry were
  checked against the replay's inputs; the original's entry-selection diagnostics were not reproduced.
- The original journals are unavailable, so record-by-record journal equality is not established.

Passing the gate started the treatments automatically.

## 6. Treatment invariance and reconciliation

| Arm | Violations (categories A, B, C) | Listed differences |
|---|---|---|
| A1_NO_R2 | 0 | 18 `EXIT_DEEP_BREAK` to `EXIT_DETERIORATION` substitutions, the predeclared R3 co-trigger dates, with no change in execution or money |
| A2_NO_HARVEST | 0 | None |
| A3_HOLD | 0 | None; gross equals the terminal payoff per trade; no closing order |

Order, fill, fee and settlement records rebuild the recorded gross and fees for all 572 arm-trades. Every arm has 148
sessions and 10,508 decisions; each session file also carries 73 calendar-closed and 17 unattempted missing-source
records, as the original does.

| Partition (protocol section 13.5) | Expected | Observed |
|---|---|---|
| A1 non-R2 / co-trigger / R2 alone | 78 / 18 / 47 | 78 / 18 / 47 |
| A2 non-harvest / harvest | 83 / 60 | 83 / 60 |
| A3 settled, gross, fees | 143, 4507.4033714133760800, 429 | 143, 4507.40337141337608, 429 |
| A3 gross minus A0 | 4691.0914393541761150 | 4691.091439354176115 |
| A3 full-width settlements | 8 | 8 |

## 7. Objective results

Money is USD as computed by the MODEL simulator. Complete net is `UNAVAILABLE` in every arm, because at least one
position settles in each and settlement charges are unknown (not zero).

### 7.1 Per arm

| Measure | A0 | A1 | A2 | A3 |
|---|---|---|---|---|
| Gross | -183.69 | 1418.91 | 1126.61 | 4507.40 |
| Known fees | 855 | 855 | 711 | 429 |
| Known-fee-adjusted | -1038.69 | 563.91 | 415.61 | 4078.40 |
| Win rate | 44.06% | 59.44% | 43.36% | 89.51% |
| Average win | 72.60 | 74.64 | 97.79 | 107.44 |
| Average loss | -70.16 | -99.66 | -69.72 | -644.89 |
| Expectancy | -7.26 | 3.94 | 2.91 | 28.52 |
| Profit factor | 0.815 | 1.098 | 1.074 | 1.422 |
| Closed by fill / settled | 142 / 1 | 142 / 1 | 94 / 49 | 0 / 143 |
| Exit orders / fills / unfilled | 145 / 142 / 3 | 145 / 142 / 3 | 100 / 94 / 6 | 0 / 0 / 0 |
| Mean / median holding minutes | 55.7 / 40 | 79.2 / 60 | 145.9 / 65 | 323.7 / 329.0 |
| Open after 15:45 / at close | 1 / 1 | 1 / 1 | 54 / 49 | 143 / 143 |
| Entry width at risk held to close | 1,000 | 1,000 | 49,000 | 143,000 |

### 7.2 Tail measures (known-fee-adjusted unless marked gross)

| Measure | A0 | A1 | A2 | A3 |
|---|---|---|---|---|
| T1 worst trade and session | -349.08 | -349.08 | -349.08 | -902.06 |
| T1 gross | -343.08 | -343.08 | -343.08 | -899.06 |
| T2 sum of worst 8 | -1371.39 | -1630.93 | -1371.39 | -7140.55 |
| T2 gross | -1323.39 | -1582.93 | -1323.39 | -7116.55 |
| T3 maximum drawdown | 1774.21 | 1075.81 | 1039.10 | 3055.27 |
| T3 gross | 1183.71 | 1003.81 | 961.10 | 3028.27 |
| T4 realized large losses | 1 | 1 | 1 | 12 |
| T5 full-width settlements | 0 | 0 | 0 | 8 |
| Share of losing dollars in worst 8 | 24.4% | 28.2% | 24.3% | 73.8% |

T1 to T5 are `ASSESSABLE` in every arm.

### 7.3 Paired against A0 (treatment minus control)

| Measure | A1 | A2 | A3 |
|---|---|---|---|
| Delta gross | 1602.60 | 1310.30 | 4691.09 |
| Delta known-fee-adjusted | 1602.60 | 1454.30 | 5117.09 |
| Trades with different orders or settlement | 47 | 60 | 143 |
| Improved / worsened / unchanged (adjusted, all 143) | 22 / 25 / 96 | 53 / 7 / 83 | 128 / 14 / 1 |
| Gross and known-fee-adjusted direction (protocol 8.2) | IMPROVED | IMPROVED | IMPROVED |
| Complete-net direction | IMPROVED (settled sets identical) | NOT_ASSESSABLE | NOT_ASSESSABLE |
| Settlement count difference | 0 | 48 | 142 |
| Conditional break-even charge per settlement | none | 30.30 | 36.04 |
| Leave-one-session-out, delta adjusted, min to max | 1390.10 to 1765.59 | 1410.11 to 1561.69 | 4660.75 to 6085.77 |
| Leave-one-session-out sign changes | 0 | 0 | 0 |

The directions are the sign of a total in this sample. The break-even charge is conditional arithmetic, not an estimate
of charges. No closing-fill bound was established or used.

Arm totals under leave-one-session-out also never change sign (section 9.3; full values in
`leave-one-session-out.json`).

### 7.4 Mechanism coverage

Exit transitions from the affected group:

| Arm | Original exit | Treatment outcomes |
|---|---|---|
| A1 | R2 alone, 47 | deterioration 25, harvest 22 |
| A1 | R2 with R3, 18 | deterioration 18 |
| A2 | harvest, 60 | settlement 48, deterioration 6, exit time 5, 15:50 deep break 1 |

Primary exits through the ordinary rules in A0: harvest (H) 60, deep break (R2) 65, deterioration (R3) 16, survival cap
(R1) 1; the remaining trade settled after the 15:45 late decision (L, fired once). L fired once in A0 and A1 and seven
times in A2, where it also held on 47 checks. The data-gap exit (D) was never true in any arm and `EXIT_LATE_DATA` never
fired, so neither path has historical coverage here. Status counts per rule are in `coverage-ledger.csv`;
suppressed-trigger records are in `suppressed-triggers.csv` and `suppressed-trigger-checks.csv`.

## 8. Elapsed time

| Stage | Seconds |
|---|---|
| A0 | 4,968 |
| A1 | 5,211 |
| A2 | 5,978 |
| A3 | 6,872 |
| Four arms | 23,029 (6 h 24 min) |
| Whole script, 01:56:49 to 08:22:24 local | 6 h 26 min |

## 9. Resources

| Item | Observed |
|---|---|
| JVM heap (GC log) | A0 peak 729 MB before collection; treatments peak 943 MB; no full GC |
| Disk, run root | 388 GB logical, 97 GB stored with NTFS compression (mostly `runs\` journals) |
| Free disk on C: | 139 GB at start, 42 GB at completion |

## 10. Evidence

Root: `C:\Workspaces\sharedData\ODTE-SPX\V002\backtest-restuls\exp-v002-a-001`

| Path | Content |
|---|---|
| `control\`, `treatments\` | Run manifests, sessions, decisions, raw journals (`runs\`) |
| `gate.json` | Fidelity gate |
| `evidence\` | Protocol section 14.1 tables and summaries, with `SHA256.json` |
| `exp-v002-a-research-handoff.zip` | Review package (89 files) with `MANIFEST.json`, SHA-256 `229618dcf168e4a6edf54f2854520313942d60ce6e02f7bdd431e9ee51dcb4f3`; raw `runs\` journals stay in place |

Evidence items 1 to 16 are present: 1 manifests; 2 `arm-definitions.json`; 3 preflight and test logs; 4
`fixed-entry-reconciliation.csv`; 5 `control-fidelity.json`, `invariance.json`; 6 `session-results.csv`,
`trade-results.csv`; 7 `paired-*.csv`; 8 `order-fill-reconciliation.csv`; 9 `transition-matrix.csv`; 10
`suppressed-trigger*.csv`; 11 `coverage-ledger.csv`; 12 `late-exposure.csv`; 13 `tail-summary.json`,
`leave-one-session-out.json`; 14 `missing-register.csv` (empty), `assessability.json`; 15 `criterion-mapping.csv`; 16
`data-dictionary.md`, `reproduction.md`.

## 11. Limitations

1. Journal-level reproducibility against the original is not assessable.
2. Entry selection was replayed, not recomputed.
3. MODEL marks are not market quotes and are optimistic near the money late in the day; arms that suppress early exits
   depend on them more than A0.
4. Settlement charges are unknown, so no arm has a complete net result.
5. One retrospective population already known to the research; not independent validation.
6. Determinism is shown by A0 reproducing the original and by synthetic tests, not by repeating A1 to A3.
7. Availability was checked at five-minute steps, not continuously.

## 12. Deviations and incidents

No departure from the protocol and no failed or incomplete arm. Operational points:

- The script was started as a detached process, because Claude Code stops background tasks when memory is low.
- The arms used `-Xmx4g`; the earlier report's example command used `-Xmx8g`.
- Before execution, the first partition check (`exp-a-partitions-001`) failed on a definition error in the tool, which
  was corrected; the failed output is retained.
- During execution, background watchers were stopped (one for low memory, one by the agent after completion). They only
  read the logs and did not touch the run.

No material engineering defect was found.

## 13. Reproduction

Use `run-experiment.ps1` from the run root with a new, empty run root; it refuses to overwrite outputs and stops at the
first failed stage. The stages are:

```bash
java -Xmx4g -cp "$CP" com.tradeevo.strategies.spxv001.ExpAReplay CONTROL <bundle> <archive> <original-run> <new-control-dir> <commit-40-hex> V002_R5_EXPERIMENT_A_HISTORICAL_EXECUTION_AUTHORIZED
python scripts/v002-exp-a-evidence.py gate <original-run> <new-control-dir> <new-gate.json>
java -Xmx4g -cp "$CP" com.tradeevo.strategies.spxv001.ExpAReplay TREATMENTS <bundle> <archive> <original-run> <new-treatment-dir> <commit-40-hex> V002_R5_EXPERIMENT_A_HISTORICAL_EXECUTION_AUTHORIZED <control-dir> <gate.json>
python scripts/v002-exp-a-evidence.py report <original-run> <control-dir> <gate.json> <treatment-dir> <bundle>/official-pm-settlement-mapping-r5.json <new-evidence-dir>
python scripts/v002-exp-a-evidence.py handoff <new-zip> <file-or-directory>...
```
