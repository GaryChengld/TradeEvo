# TradeEvo

**TradeEvo — Trading Strategy Evaluation & Evolution Engine**

## Purpose

TradeEvo is a backend engine designed to **execute and backtest trading strategies, and to produce the data used to research them**.

The initial focus is on trading strategy research, with support for backtesting and strategy versioning.

**Java executes. Observer collects. Writer persists. Python analyzes.** Java is the only implementation of the strategies. Python analyzes saved results afterwards; analysis programs are written when research needs them, and none is maintained today. The authoritative description is [the architecture document](docs/tradeevo-design-architecture.md), which also lists current limitations.

TradeEvo does **not** collect market data, provide a user interface, execute real trades, or require an LLM at runtime. Data and AI-based research are handled by external applications.

## Core Workflow

```text
Strategy
   ↓
Data
   ↓
Execute / Backtest
   ↓
Evaluate
   ↓
Test Results
   ↓
Analyze / Diagnose
   ↓
Improve Strategy
   ↓
New Strategy Version
   ↓
Repeat
```

The core philosophy is:

> **Start Simple → Test → Diagnose → Improve → Repeat**

## Key Principles

- **Strategy-driven** — strategies are configurable and versioned.
- **Data-independent** — data is supplied by external sources.
- **Deterministic** — execution and evaluation do not depend on an LLM.
- **Evidence-based** — decisions are based on reproducible test results.
- **Experiment-oriented** — every meaningful strategy change can be tested and compared.
- **Extensible** — designed to support additional trading strategies and, eventually, other strategy domains.

## Initial Scope

The first version of TradeEvo will focus on **trading strategy research and backtesting**, providing the foundation for an external AI/research agent to iteratively discover and improve trading strategies.

---

## How it works

The core contains no market- or instrument-specific logic. It is a generic harness:

1. A **strategy config** (JSON) names a Java **strategy class** and lists **rules**. Each rule is a reusable core rule type plus parameters.
2. The engine validates the config, builds the rules, and triggers the strategy class with the **raw data**.
3. Each strategy defines **its own data format**. The strategy class reads the data, evaluates its rules against facts it derives, and **computes its own metrics**.
4. Each result names the exact config version used and carries a **manifest** (engine build, strategy hash, data hashes, execution assumptions), so runs can be reproduced.

The code is split into two Maven modules:

| Module | Contents |
|---|---|
| `tradeevo-core` | Plain Java library with no Spring: rules, strategy contract, engine, data loading, the strategy store, the execution observer contract. Use it without Spring via `StrategyEngine.create(List.of(new MyStrategy()))`. |
| `tradeevo-app` | Spring Boot REST API and CLI around the core, plus the strategy implementations (`com.tradeevo.strategies.*`). |

Architecture: [`docs/tradeevo-design-architecture.md`](docs/tradeevo-design-architecture.md). Original core design spec: [`docs/superpowers/specs/2026-10-10-tradeevo-core-design.md`](docs/superpowers/specs/2026-10-10-tradeevo-core-design.md).

### Strategy config

```json
{
  "id": "threshold-signal",
  "strategyClass": "com.tradeevo.strategies.example.ThresholdSignalStrategy",
  "dataset": "example",
  "settings": { "closeAtEnd": true },
  "rules": [
    { "name": "entry", "rule": "Compare",
      "params": { "field": "x", "operator": ">", "value": 0.3 }, "action": "OPEN" },
    { "name": "exit", "rule": "Any",
      "params": { "rules": [
        { "rule": "Compare", "params": { "field": "pnl", "operator": ">=", "value": 2.0 } },
        { "rule": "Compare", "params": { "field": "pnl", "operator": "<=", "value": -1.0 } } ] },
      "action": "CLOSE" }
  ]
}
```

| Field | Meaning |
|---|---|
| `id` | Strategy id (letters, digits, `.`, `_`, `-`) |
| `version` | Assigned by TradeEvo (1, 2, …). Stored versions are immutable |
| `strategyClass` | Fully qualified name of a `Strategy` class in this project |
| `dataset` | Data folder under the data dir (default: `id`) |
| `settings` | Free-form, strategy-specific settings |
| `rules[]` | `name` (unique), `rule` (core rule type), `params`, optional `action` (interpreted by the strategy), optional `onUnknown` |

Unknown fields are rejected, so typos can't slip through.

### Core rules

| Rule | Params | Matches when |
|---|---|---|
| `Compare` | `field`, `operator` (`> >= < <= == !=`), `value` *or* `otherField` | the comparison holds |
| `Between` | `field`, `min`, `max`, `inclusive` (default `true`) | the number is in range |
| `In` | `field`, `values[]` | the value is one of `values` |
| `TimeWindow` | `field`, `start`, `end` (`HH:mm`) | the time of day is in `[start, end)`; wraps past midnight |
| `All` / `Any` | `rules[]` of `{rule, params}` | all / any nested rules match |
| `Not` | `rule` | the nested rule does not match |

`GET /api/rules` returns every rule's parameter schema.

#### Missing data: three-valued rules

Rules evaluate to `TRUE`, `FALSE` or `UNKNOWN`. A fact that is missing, null, NaN or infinite, of an incompatible type, or unparseable gives `UNKNOWN`. Numbers compare by exact decimal value, so large longs and `BigDecimal`s keep their precision. JSON decimals are read as doubles, so precision beyond a double is already gone after parsing. It is never silently `FALSE`, so `Not(rsi > 55)` with no RSI is still `UNKNOWN`, not a match.

| | `All` | `Any` | `Not` |
|---|---|---|---|
| result | FALSE if any is FALSE, else UNKNOWN if any is UNKNOWN, else TRUE | TRUE if any is TRUE, else UNKNOWN if any is UNKNOWN, else FALSE | UNKNOWN stays UNKNOWN |

Each top-level rule's `onUnknown` decides what an `UNKNOWN` outcome means for the strategy:
- `NO_MATCH` (default): treated as not matching.
- `MATCH`: treated as matching.
- `FAIL`: fails the run, naming the rule and its missing facts.

Every run records `ruleStats` (`matched` / `notMatched` / `unknown` per rule), with a warning for each rule that was ever UNKNOWN.

### Data

A backtest reads `{data-dir}/{dataset}/{yyyy-MM-dd}.json` for each date in the range. An evaluation takes the same JSON in the request body instead. TradeEvo never interprets the contents; only the strategy class does.

**Coverage.** Ideally the data provider writes a file for every calendar day:

| File for the day | Effect |
|---|---|
| Session data (any JSON the strategy understands) | Passed to the strategy |
| `{"session": "closed", "reason": "..."}` | Non-trading day: skipped, recorded in the manifest's `closedDates` |
| No file | Skipped, but recorded in `missingDates` with a run warning, since it may be an accidentally missing trading day |

Closed and missing dates are part of `dataHash`. A range with no session data at all returns 404.

Strategies should run record timestamps through `core.data.TimeOrder`, as the example does. Times must strictly increase across the whole run, including across file boundaries. Out-of-order, duplicate, missing or unparseable times fail the run with the record's location. Data is never reordered silently.

### Reproducibility

Each run record contains a `manifest`:

| Field | Meaning |
|---|---|
| `engineVersion`, `engineCommit`, `engineDirty` | Build that ran it (Maven version, git commit, whether there were uncommitted changes) |
| `strategyHash` | SHA-256 of the behavior-relevant config (`strategyClass`, `dataset`, `settings`, `rules`; not id, version or description) |
| `dataFiles[]`, `dataHash` | SHA-256 of each input file's canonical JSON, and of the whole list. Editing a data file changes the hash |
| `assumptions` | Execution assumptions declared by the strategy |

### Adding a strategy

1. Create a `@Component` that implements `com.tradeevo.core.strategy.Strategy` under `com.tradeevo.strategies.<name>` in `tradeevo-app`.
2. Define its data format, read `context.data()`, build `Facts` per record, and use `context.rules()` (`matches`, `matching`, `anyMatches`).
3. Return a `StrategyResult` with numeric `metrics`, any `details` you want returned, and `assumptions` describing how the metrics were produced. A strategy that reports trading results must model execution, sizing, costs and slippage and declare them there. The example strategy is signal-only (`valueChange*` metrics are raw changes in a value, not P&L).
4. Optionally override `validate(config)` for required rules, actions or settings.
5. Report intermediate data with `context.observer().observe(type, () -> payload)`. The payload is built only when someone is collecting it. Do not compute statistics or keep data only for research.

Then reference the class in a config. The engine needs no changes. See `tradeevo-app/.../strategies/example/ThresholdSignalStrategy` for a complete example.

### SPX 0DTE option pricing

Strategies whose data has SPX and VIX but no option quotes can price same-day (0DTE) options and credit spreads with `com.tradeevo.pricing` in `tradeevo-app`. See `docs/superpowers/specs/2026-10-18-spx-0dte-option-price-simulator-design.md` for the full design.

- **Models:**
  - `black-scholes` (the default) uses σ = VIX/100 × `ivMultiplier`.
  - `empirical` is a calibrated credit-spread formula.
- **Time:** annual variance is spread over trading minutes only: years = minutes to expiration / (252 × 390). Calendar minutes would underprice 0DTE options by about 2.3×.
- **Parameters:** every model parameter is in `config/pricing-models.json`. There are no defaults in Java, and unknown or missing keys are errors.
  - Set the file's location with `tradeevo.pricing-file`.
  - The file is read on first use and kept until restart.
- **In a strategy:** inject `SpreadPricers` and call `create(settings.get("pricing"))`. Add `validate(pricing, "settings.pricing")` to the strategy's `validate`.
  - The `pricing` block chooses a model and overrides parameters, e.g. `{"model": "empirical", "overrides": {"expiration": "13:00"}}`.
  - Copy `ResolvedPricer.parameters()` into the result's `assumptions` under `pricing`. The run then records the parameters it used.
- **Accuracy:** prices are estimates. Within ±20% of a market-based reference is acceptable; mathematical bounds such as 0 ≤ spread ≤ width hold exactly.

## Build & run

Requires JDK 25. Maven is provided by the wrapper.

```bash
sh ./mvnw verify                             # build + tests of both modules  (Windows: mvnw.cmd verify)
java -jar tradeevo-app/target/tradeevo.jar   # REST server on :8080
```

Configuration (`application.yml`, or `--tradeevo.data-dir=...` on the command line):

| Property | Default | |
|---|---|---|
| `tradeevo.data-dir` | `./data` | raw data files |
| `tradeevo.store-dir` | `./store` | `strategies/{id}/v{n}.json` |
| `tradeevo.pricing-file` | `./config/pricing-models.json` | option pricing parameters |
| `tradeevo.results-dir` | none | output of the `backtest` command when `--out` is not given |

For the `backtest` command, every argument after `backtest` goes to the command, so set these properties with
`java -Dtradeevo.results-dir=... -jar ...` or an environment variable such as `TRADEEVO_RESULTSDIR`.

Store files are written atomically and never overwritten. They are written to a temp file, then published with a hard link, which is atomic and create-only. The store directory must therefore be on a filesystem with hard links (NTFS, ext4, XFS, APFS…). There is no weaker fallback: on a filesystem without them (e.g. FAT32, some network shares), writes fail with an explicit error.

## REST API

| Method & path | Purpose |
|---|---|
| `GET /api/rules`, `GET /api/rules/{name}` | Core rule types and their parameter schemas |
| `GET /api/strategy-classes` | Available strategy classes |
| `POST /api/strategies` | Create a strategy (version 1) |
| `POST /api/strategies/{id}/versions` | Save a changed config as the next version |
| `GET /api/strategies`, `GET /api/strategies/{id}` | List strategies / latest version |
| `GET /api/strategies/{id}/versions[/{v}]` | Version numbers / one version |
| `POST /api/backtests` | Standard Backtest of `{strategyId, version?, startDate, endDate}` over data files; returns the result and saves nothing |
| `POST /api/evaluations` | Real-time: `{strategy, data}` → result, not stored |

`strategy` in an evaluation is either `{"strategyId": "...", "version": 2, "profile": "..."}` (version and profile optional) or an inline config with `strategyClass`. A backtest request takes the same optional `profile`, and the `backtest` command `--profile`.

Status codes: 400 invalid config or request (`errors` lists each problem with its JSON path), 404 not found, 409 duplicate strategy, 422 the strategy failed while running (the response body is the FAILED run record).

```bash
curl -X POST localhost:8080/api/strategies -H 'Content-Type: application/json' --data @examples/threshold-signal.json
curl -X POST localhost:8080/api/backtests  -H 'Content-Type: application/json' \
     -d '{"strategyId":"threshold-signal","startDate":"2024-01-01","endDate":"2024-01-31"}'
```

### V002 (current strategy)

[`strategies/spx-v002/V002.json`](strategies/spx-v002/V002.json) is the official V002 config. The rules are the V002 r5
rules, fixed in code. The config selects `variant`, the exit profile, `feePerContractLeg` and `pricing`. Holidays and early closes come from the market
calendar, not the config.

**Exit profiles.** The one difference between them is the harvest exit:

| Profile | `harvestEnabled` | Historical name |
|---|---|---|
| `A0` | `true`: `EXIT_HARVEST` can close a position | `A0_CONTROL` |
| `A2` (default of the official config) | `false`: `EXIT_HARVEST` never acts; all other exits are unchanged | `A2_NO_HARVEST` |

The profiles are an authorized post-research configuration extension of V002; the frozen research specification and
records are unchanged. A profile is independent of the Entry Variant: each of `E0_H`, `EP_H1`, `EP_H2` and `EP_H3`
runs with either.

- A requested `profile` wins over `settings.defaultProfile`. A name the config does not define is rejected.
- A config without profiles may set `settings.harvestEnabled`. When nothing states it, it is `true`.
- `variant` is part of the config. To run another one through `/api/backtests`, save a new version with that
  `variant` (`POST /api/strategies/spx-v002/versions`) and name the version.
- The result's `manifest.assumptions` records `strategyVersion`, `variant`, `profile` (when one applies) and
  `harvestEnabled`.

**Market calendar.** V002 uses the NYSE calendar built into the application: regular holidays as observed, 13:00
early closes (the day after Thanksgiving, and July 3 and December 24 when they fall before a weekday holiday) and the
closure of 2025-01-09. It covers dates from 2022-01-01; earlier dates are rejected. The rules are checked against the
published NYSE schedule for 2026-2028. A new rule or a special early close needs a code change; a special full-day
closure can also be marked with a `{"session":"closed"}` data file. Early-close sessions are trading sessions that
V002 does not trade.

**Non-trading days.** The calendar and closed-day files decide, not the presence of data. For a weekend, holiday,
listed closure or closed-day date, an evaluation returns 400, and a backtest does not trade it: a data file there gets
the outcome `NON_TRADING_DAY_NOT_TRADED` and a warning, is not counted in `sessions`, and the run goes on. Such a file
is never used as a previous session either. A closed-day file is any JSON object with `"session": "closed"`, of any
size.

**Previous session in a backtest.** V002 reads it from `{data-dir}/rawdata/`: the latest trading day before the date
that has a file, up to 15 days back. This deliberately does not require the exact previous session, so when a trading
day's file is missing an older one is used; each session records its `previousSession`, and a warning lists every case
where a weekday without a closed-day file was passed over (a holiday or missing data). With no usable previous session the
day is skipped (outcome `SKIPPED_NO_PREVIOUS_SESSION`, metric `daysSkipped` and a warning) and later days go on.

A previous-session file is usable if it parses and has every five-minute SPX bar up to its close (13:00 on an early
close; a missing 09:30 bar is accepted, as in the frozen rules). Bad input is treated by where it is:

| Problem | Backtest | Evaluation |
|---|---|---|
| A file inside the requested range is not valid JSON | request rejected | (the request body is rejected) |
| The previous-session file is missing | older file used, or day skipped | rejected |
| The previous-session file is not valid JSON, or is incomplete | day skipped, with the reason | rejected |

**Previous session in an evaluation.** `POST /api/evaluations` takes exactly the previous trading session by the
calendar, and never an earlier one. The calculated levels are cached in memory (up to 64 sessions) and shared by all
evaluations, profiles and variants. A rewritten file (new size or modification time) is recalculated, a file that
changes while being read is read again, failures are not cached and a restart empties the cache.

Files read from outside a backtest range, and the evaluation's previous session, are listed in
`manifest.priorDataFiles` and are part of `dataHash`.

**Migrating a stored config.** `settings.holidays` and `settings.earlyCloseDates` no longer exist, and a stored version
that has either fails validation. Save the updated file as a new version:

```bash
curl -X POST localhost:8080/api/strategies/spx-v002/versions -H 'Content-Type: application/json' \
     --data @strategies/spx-v002/V002.json
```

Start the application with `--tradeevo.data-dir` set to the directory that contains `rawdata/`, then run the
Standard Backtest:

```bash
curl -X POST localhost:8080/api/strategies -H 'Content-Type: application/json' --data @strategies/spx-v002/V002.json
curl -X POST localhost:8080/api/backtests  -H 'Content-Type: application/json' \
     -d '{"strategyId":"spx-v002","profile":"A0","startDate":"2026-06-01","endDate":"2026-06-12"}'
curl -X POST localhost:8080/api/backtests  -H 'Content-Type: application/json' \
     -d '{"strategyId":"spx-v002","profile":"A2","startDate":"2026-06-01","endDate":"2026-06-12"}'
```

To evaluate one day sent in the request, set `data` to the directory that contains `rawdata/`.

**`data.timestamp` is the instant the evaluation is as of** (`yyyy-MM-dd HH:mm[:ss] ET`, or ISO-8601 with an offset).
Its New York date is the target session, which must be a trading day. Only observations available by then are used
(a bar 30 s after it ends, a VIX or ADD reading 90 s after its label), and no decision, fill, exit or settlement after
it happens, whatever else the payload holds. So a position can still be open in the result. The archived daily files
are stamped `16:00 ET`, before their closing bar is available (16:00:30): for the settled day, send a later time such
as `16:20 ET`. If a feed in the payload ends well before the timestamp, its later bars count as missing.

```bash
printf '{"strategy":{"strategyId":"spx-v002","profile":"A2"},"data":%s}' "$(cat "$data/rawdata/2026-06-01.json")" \
  | curl -X POST localhost:8080/api/evaluations -H 'Content-Type: application/json' --data-binary @-
```

The same config runs as a Research Backtest; set `results` to your output directory:

```bash
java -jar tradeevo-app/target/tradeevo.jar backtest --config strategies/spx-v002/V002.json --profile A0 \
     --from 2026-06-01 --to 2026-06-12 --data-dir "$data" --out "$results"
```

Omit `--profile` (or give `A2`) for the default.

- Prices and fills are modeled, and a position open at the close is settled against the final SPX close. The result's
  `assumptions` lists every convention, so do not compare it directly with the earlier V002 research figures.
- `EP_H1`, `EP_H2` and `EP_H3` need ADD readings labelled before a bar ends. A reading labelled exactly on the bar end
  is visible 90 s later, after that slot's cutoff. `E0_H` does not use ADD.
- Candle labels are read as interval start times.

### V000 (historical)

V000 is the strategy formerly called version 3 of `odte-spx-credit-spread`. Its config, with the trading values
unchanged, is [`strategies/odte-spx-credit-spread/history/V000.json`](strategies/odte-spx-credit-spread/history/V000.json).

```bash
java -jar tradeevo-app/target/tradeevo.jar backtest --config strategies/odte-spx-credit-spread/history/V000.json \
     --from 2026-06-01 --to 2026-06-12 --data-dir "$data" --out "$results"
```

Earlier records keep the name "version 3". Stored strategy versions in the API are numbered by the store and are not
affected.

## Command line

```bash
java -jar tradeevo-app/target/tradeevo.jar backtest --config examples/threshold-signal.json \
     --from 2024-01-01 --to 2024-01-07 --data-dir examples/data --out results
java -jar tradeevo-app/target/tradeevo.jar backtest --strategy-id threshold-signal [--strategy-version 2] \
     --from 2024-01-01 --to 2024-01-31 --out results
```

This is a **Research Backtest**. It runs the same engine as the API (the Standard Backtest, which saves nothing) and
also keeps the data the strategy reports along the way. It needs an output directory: `--out` or
`tradeevo.results-dir`. There is no default.

| File | Contents |
|---|---|
| `{runId}.json` | the result record |
| `{runId}.events.jsonl` | one `{"seq", "type", "data"}` line per reported event, written as the run goes |

Existing files are never overwritten, and a file still ending in `.part` is unfinished; see
[Data and storage](docs/tradeevo-design-architecture.md#data-and-storage). The command computes no statistics and
starts no analysis. Exit codes: `0` completed, `1` the strategy or the output failed, `2` invalid input.

The strategy setting `trace` is still accepted but has no effect: decisions are always reported as events.
