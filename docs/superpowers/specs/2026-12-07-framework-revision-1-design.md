# TradeEVO Iterative Development & Multi-Strategy Research Framework — revision 1

**Status: APPROVED (user, 2026-12-07, finalization round) except where marked DRAFT or DEFERRED below.** Approved: the dual baseline, the adoption ledger structure, the Shared Market Research Specification (§3), the Multi-Strategy Development Specification (§7), the cross-strategy review (§10), the forward-validation stance (§9), the Data Exposure Registry specification (§4 pointer), the Standard Research Execution Protocol (§11 pointer) and the research index. **DRAFT:** every numeric DA-1 criterion and the rule-interaction, cumulative-overfitting and paired-comparison criteria. **DRAFT - DEFERRED:** everything about paper trading, live/replay parity and the real-time adapter (§5, §6, parts of §1/§8/§12). Revision 0 is kept unchanged as history. Supersedes revision 0
(`2026-12-07-iterative-development-multi-strategy-framework-design.md`, kept unchanged apart from a status line).
Records the user's decisions on Q1–Q6 and adds the specifications requested with them. Companion documents:
- [DA-1 / DA-2 protocol](2026-12-07-da-protocol-design.md)
- [Paper Trading MVP design](2026-12-07-paper-trading-mvp-design.md)
- [M021 dual-baseline research design](../../../strategies/odte-spx-credit-spread/research/M021-rapid-loss-development-stop-overshoot.md)
- [Dual Baseline Registry](../../../strategies/odte-spx-credit-spread/development/dual-baseline-registry.md) and
  [Development Adoption Ledger](../../../strategies/odte-spx-credit-spread/development/adoption-ledger.md)

No code, run, commit, data access or change to v3, v25, A021/A022 or any formal result accompanies this document.

## 1. Decisions taken (user, 2026-12-07)

| Q | Decision |
|---|---|
| Q1 | v25 is registered as **DEVELOPMENT BASELINE — UNVALIDATED**; v3 stays **OFFICIAL BASELINE** (ledger D-001, pre-protocol, not a DA-1 pass). v22/v23/v24 stay NOT ADOPTED. E022 stays CLOSED — MIXED, INSUFFICIENT REACH. |
| Q2 | Three modes DPT / FPT / SFV; SFV strictly per A021/A022; DPT and SFV share a date only if information isolation truly holds; Data Exposure Registry designed (§4). DPT design first. |
| Q3 | Live and replay decisions must be identical under the same information set, config, state and asOf; two replay kinds; eight synthetic scenarios; any use of future data is an immediate STOP (§5). |
| Q4 | Reuse the existing real-time collector; shared core owns data intake, strategies own rules and state; no new source; no broker; optional manual quotes; model and market P&L stored separately (§6, MVP design). |
| Q5 | One primary candidate per formal validation batch; A021/A022 and 250 days unchanged; no interim look; M023 is a FUTURE FORWARD VALIDATION CANDIDATE that does not start (§9). |
| Q6 | Cross-strategy review every 20 valid days, common dates, opened data only, new exposure and transfer recorded (§10). |
| New | Standard Research Execution Protocol to cut waiting, not verification (§11). |

## 2. Dual baseline and Development Adoption

- Registry and ledger: see the two files above. Every experiment on the Development Baseline (DB) is also reported
  against v3 and distinguishes **incremental** (against the previous DB) from **cumulative** (against v3) improvement.
- Old versions are never deleted. The DB may be rolled back by a ledger entry; the rollback conditions are recorded
  with the adoption, before use.
- **DA-1 / DA-2** (details in the protocol document): DA-1 upgrades the DB only; DA-2 requires independent forward
  evidence and only allows a **review** of formal adoption; neither bypasses A021/A022. DA-1 criteria are fixed
  **before** any candidate's economic results are read, and no numeric criterion is designed so that a known candidate
  passes. v25's D-001 is a pre-protocol management decision and carries all limitations of the registry (§3 there).

## 3. Shared Market Research (Track B) specification

Track B is the shared market-research service. This section specifies how Track A strategies use it; **it changes
neither the Track B branch nor `market-research/AGENTS.md`**, and any code integration or directory change needs
separate coordination.

### 3.1 Market Findings Registry
A strategy-neutral index of completed, published Track B findings, held in Track A as read-only references (a file per
finding id, or one table; chosen at implementation). Each row:

| Field | Content |
|---|---|
| Finding ID | fully qualified (study id + finding number) |
| Source Report | the published Track B report and its version/hash |
| Quantitative Definition | exact definition of the quantity, units, window, inputs |
| Data Availability | which data feeds it, and the data period |
| Sample Scope | days, instruments, regimes; whether opened or sealed data were used |
| Evidence Strength | Track B's own grade, verbatim; never re-graded by a strategy |
| Applicable Conditions | where the finding is claimed to hold |
| Limitations | including negative and inconclusive results |
| Causal Availability | whether every input is known at the decision time (`CAUSAL`, `CAUSAL_AFTER_LAG n min`, `NOT_CAUSAL`) |

Rule: a finding with `NOT_CAUSAL` cannot become a strategy rule input; it may only be used to explain results.

### 3.2 Evidence Use Record (per strategy, per use)
Finding ID and version; how it enters which hypothesis; the quantity actually computed by the strategy and its
causal timing; the strategy's own backtest as the only profit evidence; known conflicts with the finding. A record
states explicitly: *market regularity supported* is a different claim from *strategy economic advantage*.

### 3.3 Boundaries
No sealed data through Track B (restated: Track B may not be used as an indirect path to sealed market data, §4.4).

## 4. Data Exposure Registry (SUPERSEDED by the approved specification [`development/data-exposure-registry.md`](../../../strategies/odte-spx-credit-spread/development/data-exposure-registry.md); the six states there replace the draft states below)

### 4.1 Purpose
A create-only record of which dates have been exposed to what kind of access, so no date is described as strict
validation data after an observation that broke isolation.

### 4.2 Record schema (one row per date and per strategy version and access event)

| Field | Values |
|---|---|
| Date | trading date (and valid/closed status from the calendar) |
| Data Partition | `DEVELOPMENT` (2026-04-01..2026-08-31), `REFERENCE` (2026-09-01..2026-11-24), `SEALED` (after 2026-11-24) |
| Access Status | `NOT_ACCESSED`, `MARKET_ONLY_ACCESSED`, `SIGNAL_ACCESSED`, `ECONOMICS_ACCESSED`, `EXPOSED_INDIRECT` |
| Strategy Version | the version(s) that observed it (`none` if no strategy) |
| Freeze Status | `NOT_FROZEN`, `FROZEN_AT <timestamp>` for the observing version |
| Outcome Access | who or what saw P&L, trades or the day's price path |
| Eligible Validation Status | `STRICT_SEALED`, `FORWARD_OBSERVATION_ONLY`, `DEVELOPMENT_EXPOSED`, `NOT_ELIGIBLE` |

### 4.3 Rules
1. **No reclassification of existing data:** existing sealed dates stay sealed; the registry does not open any date
   and the initial rows for 2026-04-01..2026-11-24 are all `DEVELOPMENT_EXPOSED` (all E-experiments used them).
2. Entries are appended; a status can only move toward more exposure.
3. A day is `STRICT_SEALED` only if no developer, strategy, Track B study, dashboard or other session saw its market
   path, its signals or its economics before the validating strategy was frozen.
4. **Isolation is about information, not just P&L.** Hiding P&L is not sufficient: seeing prices, charts, signals,
   trade entries or summaries of the day can already inform a later change. Therefore:
   - DPT may show market data, signals and economics for development, and every date it shows becomes
     `DEVELOPMENT_EXPOSED` for every version derived after that look;
   - FPT keeps versions frozen and may report on a schedule, but the observation is not validation;
   - SFV days must have been invisible, in the above sense, to everything that changes a strategy.
5. **Shared dates between DPT and SFV** are allowed only when the registry can show isolation (separate processes,
   separate output stores, no common dashboard, no cross-reading by other strategies, Track B or sessions). If the
   user watches the real market while developing, isolation cannot be shown for those days, and they are
   `FORWARD_OBSERVATION_ONLY`, never claimed as strict sealed data.
6. Indirect channels checked at registration: other strategies' outputs, Track B publications, dashboards, shared
   caches, chat sessions and logs.
7. Initial status for dates after 2026-11-24 is `SEALED / NOT_ACCESSED` as of this design (file names only have
   been seen in directory listings; no content was opened). Any later access creates a row.

### 4.4 Phase
The first phase designs DPT around this registry; the full SFV infrastructure (accessor, audit log) is not required
to start DPT. No existing sealed date is opened by this design.

## 5. Live / replay parity specification — DEFERRED (not approved in the finalization round; no feasibility work)

**Principle:** under the same information set, strategy configuration, state and `asOf`, the live decision equals
the replay decision.

### 5.1 What is compared
The market-data prefix (what was available at `asOf`); causal feature values; each rule result (three-valued) and
its `onUnknown` handling; both scores; the entry decision and candidates; the exit decision; the position state;
the entry identity (side, strikes, entry time, price).

### 5.2 Two replay kinds
1. **As-observed replay:** uses the data actually available then (the prefix recorded by the runner). Any difference
   from live is an engine or runner defect and is investigated.
2. **Final-data replay:** uses the day's final file. Late, revised or back-filled data can legitimately change the
   information set, so a difference is **not automatically an engine error**; each difference is recorded with a
   cause class (`LATE_DATA`, `REVISION`, `BACKFILL`, `STALE_AT_OBSERVATION`, `UNEXPLAINED`). `UNEXPLAINED` is an incident.

### 5.3 Synthetic tests required before DPT (design list; implementation later)
Incomplete trading day; late-arriving data; data correction; stale data; missing data; day boundary; duplicate
evaluation; restart / resume (state rebuilt from the ledger gives the same next decision).

### 5.4 Immediate STOP
If any strategy's decision changes when data after `asOf` is added to the input, it uses future data: STOP the run,
record an incident, and do not continue. Historical data is never edited to obtain parity.

### 5.5 Known engine facts (read-only review; not yet tested)
`POST /api/evaluations` evaluates one day of data at `settings.asOf`, rebuilds the earlier grid steps from the same
data for entry confirmation and the per-day open filter, and takes the position state from the file's `positions`.
This suggests the evaluation is a function of the data prefix, the configuration and the supplied position, which is
what parity needs. Whether the **finished-day backtest** and the **prefix evaluation** give identical decisions for
every rule has **not been verified**; the first MVP task is a parity study on opened days (design in the MVP document).

## 6. Real-time data adapter and shared core — DEFERRED (paper trading is a separate future engineering project)

- Reuse the existing collector. **Shared core** (new components, outside `tradeevo-core`): market-data adapter,
  timestamp normalization, availability, freshness, event de-duplication, scheduling interface.
- **Per strategy:** rules, position state, signal generation, exit conditions.
- No duplicate collection of SPX/VIX/ADD/Gamma per strategy; no new source in phase 1; no broker; no orders.
- Pricing uses the existing option pricing simulator.
- Manual real-quote record (optional): quote timestamp, short and long strike, bid, ask, model price, manual
  observation note. A missing manual quote never blocks model paper trading. **Model P&L and Market Paper P&L are
  stored and shown separately and are never summed.**

## 7. Multi-strategy development specification

- **Shared:** raw data, backtest engine, option pricing simulator, trading calendar, pricing scenarios, common
  metrics, Track B findings. **Per strategy:** design, configuration, experiments, analysis, diagnosis, version history,
  development decisions, adoption ledger.
- No restructuring of the existing directory; new strategies add `strategies/<id>/` with the same layout; shared
  registries live beside (`docs/research/` or a shared `research-registry/`, decided at implementation).
- **Research Transfer Record** (create-only), required for moving a finding or rule between strategies:

  | Field | Content |
  |---|---|
  | Source | strategy, version, experiment/analysis id |
  | Transferred Finding | exact statement and definition |
  | Data Exposure | which dates and partitions the finding already saw |
  | Receiving Strategy | strategy and the version it will inform |
  | New Research Hypothesis | the testable hypothesis in the receiving strategy |

- During independent development, a strategy does not read another's detailed economic results to tune itself.
  Statistical dependence through the shared history is stated in every comparison.

## 8. Standing statements (carried everywhere)

BACKUP NOT AVAILABLE. v25 UNVALIDATED. Shared-data statistical dependence. Cumulative overfitting risk.

## 9. Forward validation (unchanged protocol)

- A021/A022 unchanged; 250 valid days unchanged.
- **One primary candidate per formal validation batch.** Within a batch there is no peeking at economics, no
  choosing the best strategy, no change of primary, parameters or thresholds, no change to the pass criteria. Interim
  looks are not approved.
- Other strategies continue on open (DPT) data and are not part of the formal batch.
- A future shared window for several frozen strategies needs a new multi-candidate protocol (Holm or another
  family-wise method may be studied then); this document does not approve it and does not touch the existing one.
- **M023** = *FUTURE FORWARD VALIDATION CANDIDATE* (v25's ADD ±500). It does not start, does not register a sealed batch,
  and is not begun by v25's Development Baseline status.

## 10. Cross-strategy review

Every 20 valid days (about monthly). Opened data only; common dates only. Common definitions: daily net P&L,
expectancy, profit factor, drawdown, tail risk, trade frequency, no-trade frequency, market-path risk. Interaction:
entry-time overlap, direction overlap, loss-day overlap, daily P&L correlation, potential complementarity.
Transferring any result into another strategy's design requires a new Data Exposure entry and a Research Transfer
Record. The most profitable period never selects a formal strategy. A strategy selector is separate future research.

## 11. Standard Research Execution Protocol (SREP) — SUPERSEDED by the approved standalone [`2026-12-07-standard-research-execution-protocol.md`](2026-12-07-standard-research-execution-protocol.md)

Aim: remove routine human waiting; keep every verification.

- **Eligible:** an ordinary strategy experiment with a bounded scope, using existing engine and harness patterns,
  no production-engine change, no new research mechanism.
- **At design approval the user may pre-authorize in one decision:** implementation, synthetic tests, provenance,
  outcome-free coverage, parity, and formal scoring, provided **all definitions are frozen** in the approved design.
- **Always STOP and report** on: any integrity failure; an unexpected implementation defect; any provenance
  mismatch; unauthorized data access; any change to a scientific definition.
- **Never automatic:** parameter changes, scope expansion, rerunning a completed formal run, sealed-data access.
- **After execution:** one **Final Research Review** document. Development Adoption, formal adoption and any sealed
  data access each need their own approval.
- **Not eligible (staged review continues):** experiments that change the production engine or add a new research
  mechanism; first uses of a new harness type; paper trading implementation.
- Does not alter the approval records of E008 or E022.

## 11A. Amendments of the finalization round (user, 2026-12-07)

1. **Paper trading deferred.** Q2's DPT/FPT/SFV vocabulary stays only as data-exposure vocabulary; Q3 (parity) and Q4
   (adapter) and the MVP document are `DRAFT - DEFERRED`. Nothing about them is implemented, verified or authorized.
   They are not a prerequisite for the research framework.
2. **Track B (§3).** Add to the registry: *Required Data* (instead of "Data Availability"), and the research status
   must keep **negative, mixed and unsupported** results, not only successes. A strategy may use one finding for entry
   filters, direction selection, scoring rules, risk assessment, entry timing or regime classification. **Future
   information (for example the 30/60-minute path after the decision, or after-the-fact risk labels) is never a
   real-time entry input.** Evidence Use Record fields: Strategy ID, Strategy Version, Finding ID, Source Research,
   Intended Application, Quantitative Implementation, Data Exposure, Research Hypothesis, Known Limitations.
   Track B's branch, AGENTS.md, records and code are not modified.
3. **Multi-strategy (§7).** Each strategy may have its **own Development Baseline**; v25 is the baseline of the
   existing scored strategy only. Research Transfer Record fields: Source Strategy, Source Research, Transferred
   Finding, Data Exposure, Receiving Strategy, New Research Hypothesis, Transfer Limitations. Research process
   independence is not statistical sample independence. No directory restructuring; no new strategy is created now.
4. **Cross-strategy review (§10).** Every 20 valid days; metrics also include **Maximum Drawdown** and **Stop
   Overshoot**; cumulative net P&L of different sample lengths is never compared or ranked; a review whose result
   feeds a later strategy change creates a new Data Exposure entry and a Research Transfer Record; no Strategy Selector;
   no cross-strategy comparison is started now.
5. **Forward validation (§9).** One primary candidate per formal validation batch; no interim look, no extension or
   early stop; multi-candidate shared calendars need a separate protocol review (Holm, candidate selection bias,
   common calendar, candidate freeze, access isolation). M023 is FUTURE FORWARD VALIDATION CANDIDATE and has not
   started; no sealed batch is registered.
6. **Rollback.** Ledger D-001 rollback conditions were revised (a post-hoc protocol failure is not by itself a ground).
7. **Priorities.** See §12 as amended: M021, then M022, then further Development Baseline improvement; paper
   trading deferred.

## 12. Backlog and order (as amended 2026-12-07)

1. **M021** Rapid Loss Development & Stop Overshoot: diagnostic on v3 and v25; frozen design and continuous
   execution approved under the SREP; closing commit not approved.
2. **M022** Positive Gamma Randomized Control: information value on v3 and incremental value on v25, not assumed
   equal; method and scope reviewed after M021.
3. **Further Development Baseline improvement** on v25, guided by M021 and later evidence.
4. **Parallel:** Track B shared market research; independent strategy development (no new strategy started now).
- **Backlog:** M019, M020. **M023:** FUTURE FORWARD VALIDATION CANDIDATE, not started. **Deferred:** paper trading.
No backlog item is an implementation authorization.

## 13. Known limitations of this design
- One opened history for everything; independence of process is not independence of samples.
- DA-1 thresholds are not set here; v25's registration precedes them.
- Parity between prefix evaluation and finished-day backtest is unverified.
- The shared real-time collector's reliability and data revision behavior are not known to this design.
- Without a backup, the sharedData copies and exposure registry are single points of failure.
