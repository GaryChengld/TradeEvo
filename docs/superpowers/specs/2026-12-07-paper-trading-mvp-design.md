# Paper Trading MVP — design revision 0

**Status: DRAFT — DEFERRED (user, 2026-12-07).** Not approved, not refined further, nothing implemented; no
feasibility work, runner, adapter, ledger or tests are authorized. Kept as a historical draft of a possible future
separate engineering project. Original status: DESIGN revision 0 (2026-12-07). Part of Framework revision 1. Design only: no
implementation, no run, no engine change. Phase 1 is **Development Paper Trading (DPT)** for v3 and v25 using model
prices only. No real trading account, no orders, no sealed-data access.

## 1. Goal and non-goals
- **Goal:** run several strategy versions in parallel on live data, each with its own virtual position and ledger, so
  that behaviour, operational reliability and live/replay parity can be observed.
- **Non-goals:** automatic order placement, broker integration, a dashboard, automatic quote collection, a new data
  source, a rewrite of the engine, any change to a production strategy, strict sealed validation.

## 2. Findings from the read-only architecture review
Verified in source (`EvaluationController`, `EvaluationService`, `OdteSpxCreditSpreadStrategy.evaluation(...)`,
`DayData`, `Decision`):

| Fact | Consequence for the MVP |
|---|---|
| `POST /api/evaluations` takes `{strategy, data}`; one day of data; nothing stored. | An external runner can call it unchanged. |
| `settings.asOf` sets the evaluation time; without it the latest data time is used, with a warning. | The runner always sets `asOf`. |
| The position state is built from the data file's `positions` array (`stateAt` / `openPositionAt`); the daily entry count is **0** at each call ("no daily entry count"). | **The runner owns state and the daily trade limit.** It writes the virtual position into `positions` and enforces `maxEntriesPerDay` itself. |
| Entry confirmation and the per-day open filter re-evaluate earlier grid steps from the same day data. | The call is a function of (day-data prefix, config, supplied position, asOf): the property parity needs. The runner must supply the **whole day-to-date**, not only the latest bar. |
| Decisions are `OPEN`, `NO_TRADE`, `HOLD`, `CLOSE`, with scores, rule results, candidates and a mark price. | The runner turns these into ledger events; it does not reinterpret rules. |
| A real position's closing is a `CLOSE` decision (the engine's exits, e.g. take profit, stop loss, `exitBy`, are evaluated at `asOf`). | Exits are produced by the engine; the runner records them. |
| `maxEntriesPerDay` (v3: 1), `entryStart` 10:00, `entryEnd` 15:00, `exitBy` 15:45, `stepMinutes` 5. | The runner schedules calls on the 5-minute grid and handles an off-grid call as the engine does (entries never open). |

**Conclusion:** the existing stateless endpoint is sufficient for a first MVP. An **external Runner** manages state;
the production engine is **not modified**.

Not verified (the first MVP work package resolves it): whether the prefix evaluation and the finished-day
backtest give identical decisions for every rule on every opened day (§7).

## 3. Minimal architecture (new code outside `tradeevo-core`; location decided at implementation)

```
collector (existing, outside) ──► Market Data Adapter ──► Day Prefix Store (append-only)
                                                     │
Scheduler (5-min grid) ──► Runner ──► POST /api/evaluations (unchanged) ──► Decision
                              │                                              │
                              ▼                                              ▼
                     Strategy State (per strategy)        Signal Log + Trade Ledger (append-only, hash-chained)
                              │
                              ▼
        End-of-day: Replay (as-observed, final-data) ─► Parity Report ─► Daily Summary
```

### 3.1 Shared core (one instance)
Market-data adapter; timestamp normalization; availability and freshness flags; event de-duplication; scheduling
interface. Strategies never collect data themselves.

### 3.2 Per strategy (isolated)
Strategy version binding; virtual position state; daily trade counter; signal generation (via the engine); exit
conditions (via the engine); ledger stream.

## 4. Required functions (the ten requested)

| # | Function | Design |
|---|---|---|
| 1 | Multi-strategy real-time evaluation | the Runner iterates registered (strategy, version, config) at each grid time; strategies are independent |
| 2 | Independent virtual positions | one state record per strategy; positions never shared |
| 3 | Daily trade limit | the Runner counts entries per strategy per date and refuses a further `OPEN` beyond `maxEntriesPerDay`; the refusal is logged as `SUPPRESSED_BY_RUNNER` (never silently) |
| 4 | Entry / Exit Signal Log | per evaluation: strategy, version, config hash, engine commit, `asOf`, input digest, decision, scores, rule results |
| 5 | Append-only Trade Ledger | create-only entries with the previous entry's hash; opens, closes, suppressions, incidents |
| 6 | Strategy Version Binding | the registry holds (strategy id, version, config SHA-256, engine commit, JAR hash); any mismatch at start is an incident and the strategy does not run |
| 7 | Model Entry / Exit Price | from the engine's pricing (the existing simulator); the model price used is stored with each event |
| 8 | Daily Replay Parity | after the day's final file exists, run as-observed and final-data replay and compare per §7 |
| 9 | Daily Summary | per strategy: evaluations, signals, trades, model P&L, suppressions, incidents, parity result, exposure markers |
| 10 | Restart / Resume | state is rebuilt only from the ledger and the Day Prefix Store; the next decision after restart equals the one without restart |

## 5. P&L records
- **Model P&L:** engine/simulator prices. **Market Paper P&L:** from manually recorded real quotes (optional). They
  are stored in separate fields and files and are **never summed or substituted for each other**.
- Manual quote record: quote timestamp; short and long strike; bid; ask; model price; manual observation note;
  the person who recorded it. A missing manual quote does not stop model trading for any strategy.

## 6. Data exposure and the three modes
- Phase 1 is **DPT**: every date the developers look at becomes `DEVELOPMENT_EXPOSED` in the Data Exposure Registry
  (framework §4), for every version derived after that look.
- **FPT:** the same machinery with a frozen strategy version and a fixed report schedule; the observation is not
  validation.
- **SFV** is outside this MVP. DPT and SFV share a date only if isolation can be shown; otherwise the date is
  `FORWARD_OBSERVATION_ONLY`. Nothing in the MVP opens an existing sealed date, and no Runner output is visible to any
  sealed-window process.

## 7. Parity work package (first, before the MVP depends on it)
1. **Design check on opened data only:** for a registered sample of opened days, compare the prefix evaluation at each
   grid time with the finished-day backtest decision (the opened days are already development-exposed; no sealed data).
2. Measures: rule results, scores, entry decision, entry identity, exit decision, position state.
3. Synthetic scenarios: incomplete day, late data, correction, stale, missing, day boundary, duplicate evaluation,
   restart/resume.
4. **STOP** if any decision depends on data after `asOf`.
5. A difference is classified (`LATE_DATA`, `REVISION`, `BACKFILL`, `STALE_AT_OBSERVATION`, `ENGINE`, `UNEXPLAINED`);
   only `ENGINE` and `UNEXPLAINED` are defects.
This package needs its own authorization to run; this document does not authorize it.

## 8. Phase plan
| Phase | Content | Authorization |
|---|---|---|
| 0 | this design review | now |
| 1 | parity study on opened days (§7) + synthetic scenarios | separate |
| 2 | Runner with ledger, v3 and v25, DPT | separate |
| 3 | optional manual quote record; weekly summary | separate |
| Later | dashboard, quote collection, broker (none planned) | not authorized |

## 9. Risks and limitations
- Real-time collector reliability, revisions and ordering are not known to this design.
- The ledger and registries are on drive C: with no backup (BACKUP NOT AVAILABLE).
- Two versions on the same live data are statistically dependent.
- v25 is UNVALIDATED; DPT results for it are exploratory and are exposure, not evidence of edge.
- The prefix-vs-finished-day parity is untested.

## 10. Questions for review
- **P1.** Where does the Runner live (new Maven module or separate project)? *Recommendation:* a separate package
  outside `tradeevo-core`, same repository, no Spring dependency in its state/ledger code.
- **P2.** Who owns the Day Prefix Store feed from the collector? *Recommendation:* the collector writes files; the
  adapter reads them, so the collector is unchanged.
- **P3.** Hash-chained ledger format: JSON lines with SHA-256 chaining. *Recommendation:* yes, create-only.
