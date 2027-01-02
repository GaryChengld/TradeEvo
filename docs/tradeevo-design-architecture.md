# TradeEvo — Design, Architecture & Tech Stack

This is the authoritative technical architecture. Practical usage is in [README.md](../README.md).

**Java executes. Observer collects. Writer persists. Python analyzes.**

## Purpose and boundary

TradeEvo is a backend engine that executes and backtests trading strategies and produces the data used to research them. It is strategy-driven, data-independent, deterministic, evidence-based and extensible, and must work for any strategy and instrument.

- Market data is supplied as files or in API requests. TradeEvo acquires none from outside.
- No UI, no broker integration, no live trading, no runtime LLM.
- External applications may call its interfaces; those integrations are out of scope.

**Research loop:** Strategy → Data → Backtest → Analyze / Diagnose → Improve → New version. Analysis, diagnosis and proposals happen outside the engine and are decided by the user. They are kept per strategy in `strategies/<id>/`; workflow and template are in `docs/research/`.

## Execution paths

```text
POST /api/backtests ──┐                          ┌─► result returned; nothing saved   (Standard)
                      ├─► shared StrategyEngine ─┤
CLI `backtest` ───────┘   + strategy class       └─► {runId}.json in --out            (Research)
                                 │
                                 ▼ ExecutionObserver (Research only)
                      ResearchDataCollector ─► ResearchDataWriter ─► {runId}.events.jsonl
                                                                           │
                                             independent Python analysis ◄─┘
```

- **Java** is the only authoritative implementation of formal strategies: decisions, required calculations, pricing, valuation, simulated execution, positions and accounting. It produces results and per-run metrics, but no research statistics, comparisons or reports.
- **Standard Backtest** (API) runs with `ExecutionObserver.NONE`, returns the result and writes no output.
- **Research Backtest** (CLI) runs the same code with a collector, saves the result and events, and starts no analysis or Python process.
- `POST /api/evaluations` runs a strategy once on data in the request body, also unobserved and unsaved.

## Observation

- `core.observe.ExecutionObserver` is the whole contract: `observe(type, Supplier<?> data)`. The caller of the engine injects it; core and strategies never depend on a concrete collector or writer.
- `ResearchDataCollector` serializes each event to one JSON line `{"seq","type","data"}` and hands it to the writer at once. It keeps no events.
- `ResearchDataWriter` appends lines through a fixed 64 K-character buffer and closes with the run.
- Observation must not change decisions or execution state. A supplier returns a value the observer cannot use to change the execution, and is evaluated on the calling thread during `observe`.
- Research-only data is built lazily: in the supplier, or, where it must be gathered during a calculation, only when the observer is not `NONE`.
- An observer failure fails the run; the collector remembers it, so the output cannot be reported as complete.
- Collector, writer and execution state belong to one run. Strategy beans hold no per-run fields.

## Data and storage

| Location | Property | Default | Use |
|---|---|---|---|
| Market data | `tradeevo.data-dir` | `./data` | read only |
| Strategy versions | `tradeevo.store-dir` | `./store` | configuration, not backtest output |
| Research output | `--out` or `tradeevo.results-dir` | none | CLI `backtest` only |

- Research output goes only to the directory named: there is no default, fallback, temporary folder or agent scratchpad. The command creates that directory if absent.
- Raw data files are not copied to output. Events carry what a strategy reports, which may include individual source rows.
- Existing files are never overwritten. Events are written as `research-*.events.jsonl.part` and renamed when complete; the result is renamed last, so a `{runId}.json` with status `COMPLETED` has its complete events beside it.
- A failed run publishes `{runId}.json` with status `FAILED` and leaves the events as `.part`. If output cannot be completed, unfinished files keep `.part`. A run rejected before it starts leaves no file.
- Strategy versions are written atomically and create-only (temp file + fsync + hard link), with no fallback, so the store needs a filesystem with hard links. Research output is not fsynced.

## Strategy model

- A strategy is a JSON config naming a Java `strategyClass`; the class is a Spring `@Component` in `tradeevo-app` (no plugins).
- Keep instrument and market logic out of `tradeevo-core`.
- Generic rules (Compare, Between, In, TimeWindow, All, Any, Not) live in the JSON; new rule types must be generic and parameterized. They are three-valued (TRUE/FALSE/UNKNOWN, Kleene logic); `onUnknown` defaults to NO_MATCH and UNKNOWNs are reported in `ruleStats`. Numbers compare as exact BigDecimal values; NaN or infinity gives UNKNOWN.
- A strategy may instead fix its rules in code (V002 does) and use `settings` for what can vary.
- `settings.profiles` may name sets of settings; `settings.defaultProfile` or the caller's `profile` selects one. A requested profile the config does not define is rejected. The strategy defines what a profile may contain.
- A strategy that needs sessions before the run asks for them through `Strategy.priorData` (`core.data.SessionSource`). Its `PriorData` is fingerprinted in `priorDataFiles` and `dataHash`, and the strategy may reject the run before it starts.
- Each strategy defines its raw-data format, computes its metrics and declares `assumptions` (execution, costs, sizing, units).
- Data is one file per calendar day, `{data-dir}/{dataset}/{yyyy-MM-dd}.json`. `{"session":"closed"}` marks a non-trading day; a missing file is skipped, recorded in `missingDates` and warned about. Record times that are out of order or duplicated fail the run (`core.data.TimeOrder`).
- Each run carries a `RunManifest`: engine version and commit, `strategyHash`, per-file and overall `dataHash`, closed and missing dates, assumptions.

## Modules and current strategies

- `tradeevo-core`: plain Java without Spring (guard-tested), on Jackson and slf4j. Packages `core.rule`, `core.rule.types`, `core.strategy`, `core.data`, `core.engine`, `core.observe`, `core.json`, `core.error` and `store`. `StrategyEngine.create(...)` works without Spring.
- `tradeevo-app`: Spring Boot REST API, picocli CLI, wiring (`config`), `research` (collector, writer), `pricing`, `market` and `strategies`:
  - `example`: `ThresholdSignalStrategy`.
  - `odtespx`: the SPX 0DTE credit spread strategy and its variants. Its former version 3 is now the historical V000 (`strategies/odte-spx-credit-spread/history/V000.json`).
  - `spxv002`: `V002Strategy` (V002 r5; backtest through API or CLI, one-day evaluation through the API). V002 is the current strategy; its config is `strategies/spx-v002/V002.json`.
  - `spxv001`: session, valuation and simulation components used by V002; not a runnable strategy.

## Python

Python owns post-execution statistics, comparisons, diagnostics and reports. It consumes saved results and research data, treats them and the original inputs as read-only, needs no running Java process, and is never a second implementation of a strategy. There is no maintained general-purpose analysis framework; programs are written when research needs them. The two scripts under `docs/research/strategyresearch/` are historical V001 evidence, not infrastructure.

## Engineering principles

- Keep it simple, reuse existing components and add new ones only for demonstrated needs.
- Preserve execution correctness, determinism and the manifest hashes.
- Keep components independently testable; do not duplicate strategy algorithms.
- Do not recreate removed historical experiments. Their source remains in Git history and the historical branches, which does not by itself guarantee they can be reproduced.

## Current limitations

- V002 profile `A2` (`harvestEnabled: false`) is a post-research configuration extension. Its exit decisions match the historical `A2_NO_HARVEST` rule on a synthetic grid; historical run results have not been reproduced.
- V002 never trades or reads as previous session a date that `market.NyseCalendar` or a closed-day file marks non-trading: a backtest skips it, an evaluation rejects it.
- A V002 backtest takes the latest earlier trading day that has a file as the previous session, so it falls back past missing data; without a usable one the day is skipped. A V002 evaluation requires exactly the previous session by `market.NyseCalendar` and is rejected without it.
- `market.NyseCalendar` (from 2022-01-01) decides holidays and early closes for V002; strategy configs carry no calendar settings.
- A V002 evaluation processes nothing after `data.timestamp`.
- V002 evaluations cache calculated previous-session levels in memory (`PreviousSessionLevels`). A corrected file is noticed by its size and modification time; a correction keeping both is not.
- Equivalence of current V002 results with the historical research runs is not verified.
- Runtime and memory have not been measured.
- V002 still builds some diagnostic objects inside its decision calculations in unobserved runs.
- Observer transparency is tested at component level; deep immutability of every event payload is not established.

## Tech stack

- Java 25 (set `JAVA_HOME` if the default `java` is older); Spring Boot 3.5.15 parent, with `@...@` resource-filtering delimiters.
- Maven Wrapper (`sh ./mvnw`, or `mvnw.cmd`; Maven 3.9.11).
- Jackson, picocli 4.7.7, git-commit-id-maven-plugin 9.0.1, JUnit 5, AssertJ.

The original core design spec, `docs/superpowers/specs/2026-10-10-tradeevo-core-design.md`, records design history; where they differ, this document applies.
