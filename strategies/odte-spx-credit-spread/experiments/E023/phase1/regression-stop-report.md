# E023 Phase 1 — Historical Baseline Regression: STOP (awaiting user decision)

Date 2026-12-07. Authorization: "E023 Historical Regression & Outcome-free Coverage Authorization".
**Outcome-free Coverage has not started.** No candidate configuration (v26–v28) was run on historical data; no candidate
result of any kind was read. Nothing committed or pushed.

## 1. Result

| Item | Result |
|---|---|
| Execution provenance | PASS |
| Raw byte identity (8 runs) | NOT IDENTICAL (run id, clock, engine commit, input range) |
| Canonical historical field identity under the differences declared before the runs | **FAIL, 8 of 8** |
| Fields that differ beyond the declared list | exactly one: `metrics.daysWithDataErrors`, stored 2, new 0 |
| Step decisions (base cells, 10,220 steps), day summaries, trades (all fields: entries, strikes, credits, exits, P&L), the other 30 metrics, groups, rule statistics, assumptions | identical, 8 of 8 |
| Trades | v3 111 and v25 105 in every cell; 146 days |
| Per-file input hashes (146, canonical JSON) and `strategyHash` | identical |

**Cause.** The runs read 2026-04-06..2026-11-24 only. The stored records were made over 148 files and report 2026-04-01
and 2026-04-02 as data errors; `daysWithDataErrors` counts those errors. Both dates are registered EXCLUDED / INELIGIBLE
and the authorization forbids access to excluded dates, so they were not read. The list of non-semantic differences
written before the runs named `details.dataErrors` and the warnings but **omitted this metric**. That omission is mine.
The list was not changed after the results were seen.

It is not a difference in trading, scoring, price, entry or exit semantics. It is still an undeclared difference, so the
stop rule is applied.

## 2. Execution provenance

| Item | Value |
|---|---|
| Frozen design SHA-256 | `6489a458ca808fc30889e4723120b4e3a732831b97523f410568ef075272d657` |
| Implementation commit (clean clone; autocrlf false in the clone only) | `4255d8bb6f699188714311dca1c232cd66f3cf54` |
| Executable JAR SHA-256 | `aeec37ff52bc53b9f2e2e51ed5182aabe78da792893700ecf454a2a3b2941f0e` |
| Build | `mvnw clean verify`: core 63, app 547; no failure, error or skip |
| Runtime | Java 25.0.4.1, win32 |
| 12 candidate configurations | full SHA-256 equal to the configuration manifest |
| `config/pricing-models.json`, pricing code, `tradeevo-core`, v3 and v25 files | no git difference from the stored runs' commits |
| Stored control records | v3: E022 bindings `v3Runs`; v25: E022 `phase2-r3` arm E; all re-hashed |

Full values: `execution-provenance.json` in the output directory.

**Track B.** The local branch `track-b/initialize-market-research` moved from `df5fb9b` to `c13923d` (three MR034
commits, 2026-12-07 11:39–11:44, made outside this task: new MR034 files and index documents). `df5fb9b` is still an
ancestor and no PCV2 source file changed. This task wrote nothing to Track B.

## 3. Attempts that stopped before producing results (both my errors)

1. The provenance check compared raw-byte hashes with the manifest's per-file hashes, which are over canonical JSON. It
   stopped before writing anything or starting a run.
2. The first run used the wrong working directory, so `config/pricing-models.json` was not found and the configuration was
   rejected before data was loaded. Its files stay in `E023/phase1/`. The pricing file was then added to the identity checks.

## 4. Runtime (baselines only)

11.5 to 42.4 s per run. Another session was working on this machine, so the spread is not a performance measurement.
The run time of `CREDIT` selection is still unmeasured.

## 5. Storage

Outputs: `C:/Workspaces/sharedData/ODTE-SPX/backtest-results/E023/` (`phase1/`, `phase1-r2/`). Full SHA-256 of every file:
[output-manifest.json](output-manifest.json). BACKUP NOT AVAILABLE.

## 6. Decision needed

- **A (recommended).** Accept `metrics.daysWithDataErrors` 2 → 0 as a non-semantic consequence of not reading the two
  excluded dates. The regression is recorded as passed with one difference accepted after the fact, then Coverage starts.
- **B.** Authorize reading 2026-04-01 / 04-02 for the regression only and rerun the eight baselines over the 148-file
  range into a new directory. The range differences disappear (declared differences: run id, clock, engine commit).

## 7. Coverage plan after the gate (not started)

A separate entry-only program (a new source file outside the production tree, run against the classes of the JAR above).
It calls the unchanged `Evaluator` with a flat state on each entry-window step and never calls `BacktestReplay` or the
exit path, so no exit fill, mark, P&L or post-entry path is produced. Before any candidate run it must reproduce the
stored v3 and v25 entries and step facts exactly on the same days. Step-level output carries no spot level.
