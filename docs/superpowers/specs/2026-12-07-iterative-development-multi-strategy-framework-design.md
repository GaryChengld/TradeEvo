# TradeEVO Iterative Development & Multi-Strategy Research Framework

**Status: DESIGN revision 0, DRAFT (2026-12-07). SUPERSEDED by revision 1 (`2026-12-07-framework-revision-1-design.md`) after the user's decisions on Q1-Q6; kept for history.** No implementation, no run, no commit, no change to
v3, A021/A022, any formal result or any data. Requested by the user after the E022 closing (A034).

## 1. Purpose and non-goals

- **Purpose.** Let TradeEVO improve several strategies in parallel, keep the evidence honest while doing so, and move
  from backtests toward paper trading and forward validation, without weakening the frozen formal protocol.
- **Non-goals.** No change to v3 or A021/A022; no promotion of v25 in this document; no M021/M022/M023 start; no
  paper-trading code; no real trading or order routing; no sealed-data access; no new ADD threshold or parameter
  search; no kernel change (`tradeevo-core` stays free of instrument logic).
- **Anti-goal.** A framework that makes a result look validated because the same days were looked at many times.

## 2. What exists today (read-only review, facts only)

| Area | Fact (source) |
|---|---|
| Engine | Deterministic backtest engine; each run carries a manifest with engine commit, `strategyHash`, per-file and overall `dataHash`, assumptions (`docs/tradeevo-design-architecture.md`). |
| Strategy model | A strategy is a JSON config plus a Java class in `tradeevo-app/.../strategies/`; several strategies can share the engine. Only `odtespx` and an example exist. |
| Real-time evaluation | `POST /api/evaluations` (`EvaluationController`, `EvaluationService`): **one day** of data in the request body, `settings.asOf` (the time of the request; default the latest data time with a warning), strategy named in the request, **nothing stored**. `OdteSpxCreditSpreadStrategy.evaluation(...)` rejects more than one day and a `priceScenario`. |
| What is missing for paper trading | State across steps and days, a position and trade ledger, a scheduler or feed adapter, an end-of-day close-out and an immutable signal log. None exist in the app. |
| Data collection | Outside TradeEvo by design (real option quotes: started on the collector side, A006/D011; collector changes frozen, D013). |
| Research records | Per strategy in `strategies/<id>/` (`research-index.md`, `lessons-learned.md`, `analyses/`, `experiments/`, `research/`), create-only formal outputs in `sharedData`, storage manifests, mutation-tested harnesses. |
| Track B | Market research under `market-research/` (branch `track-b/initialize-market-research`, not merged to `main`). Its `AGENTS.md`: writes only inside `market-research/`, Track A read-only, per-stage authorization, sealed-data restrictions respected, publications versioned and evidence-linked for Track A to read, integration into Track A needs separate approval. |
| Validation | A021/A022: 250 consecutive valid days after 2026-11-24, one-sided 5-day circular block bootstrap (20,000 resamples, seed 20261203), p ≤ 0.05, observed mean ≥ +8 USD per valid day, all eight criteria. Data after 2026-11-24 are sealed. |
| Opened history | 2026-04-01..2026-11-24, 146 valid days (95 development, 51 reference). Every E003..E022 result used this one history. |

Not verified here (to confirm in a later read-only step, not assumed): whether every strategy rule can run on a partial
trading day exactly as it does on the finished day file, which decides how strict a daily replay parity can be.

## 3. Principles

1. **One history, many looks.** Strategy independence is a process property, not a statistical one; all strategies and
   all experiments read the same 146 days. Every adoption decision carries a look ledger (§5.5).
2. **Official stays frozen; development moves.** Two baselines, two kinds of decision.
3. **Protocols are fixed before they are applied.** No criterion is written or tuned with a known candidate in view.
4. **Evidence kinds stay separate.** Market evidence is not profit evidence; development results are not validation.
5. **Anything used to improve a strategy cannot validate it.**

## 4. A. Dual baseline

| | Official Baseline | Development Baseline |
|---|---|---|
| Version | v3, permanent | proposed: v25 (ADD ±500); **not decided here** |
| Meaning | the reference all formal claims are made against | the working starting point for the next experiments |
| Changes only by | the formal validation protocol (A021/A022 and §8) | a Development Adoption decision (§5) |
| Evidence needed | 250 forward days etc. | opened-data evidence under §5, labelled unvalidated |
| Classification | unaffected | E022's formal result stays MIXED; arm E stays PROMISING EXPLORATORY FINDING |

- **Naming.** Records say "Development Baseline vN (unvalidated)" every time; v25 is never called validated or adopted
  as a strategy.
- **Pair rule.** Every experiment on the Development Baseline (call it DB) is also reported against v3, in the same
  tables, so improvements that only repair what the DB's change already changed are visible.
- **Rollback.** A DB is demoted to the previous DB (or v3) by a rule fixed in §5.6, not by a fresh judgment.
- **Cost of the pair rule.** Every experiment runs about twice as many arms. This is accepted: it is what separates
  "v3 defect" from "defect that remains after the ADD threshold change" (§10).

## 5. B. Development Adoption Protocol (DAP)

A DAP decision moves the Development Baseline. It is **not** formal adoption and does not alter any E-experiment
classification.

### 5.1 Stages
1. **Registration** (before scoring): candidate, comparison baseline(s), criteria, look count so far.
2. **Scoring** once, exploratory data only, under the frozen scoring rules.
3. **Decision** by the user, recorded as a DAP record with the full criteria table.

### 5.2 Criteria (a fixed set; each item has a threshold written before any candidate is scored)
| Group | Items | Notes |
|---|---|---|
| Integrity | identity gates, parity, artifact audit, P8-type decomposition | any failure blocks |
| Economics | combined improvement vs the DB **and** vs v3, 4 pricing cells | same sign in a defined majority, base cell included |
| Period consistency | development and reference both non-negative | a reference with fewer than 3 changed days is flagged INSUFFICIENT REACH and cannot count as consistency evidence |
| Drawdown and tail | max drawdown, worst-10 trades, gross stop overshoot | no worsening beyond a stated tolerance |
| Trade frequency | retention against the baseline | a lower bound written before use |
| Concentration | leave-one-day-out, top-3 days | the result must survive removal of the largest day |
| Decision reach | changed days per period | below the frozen minimum is flagged, not hidden |
| Rule interaction | the change is re-scored together with every previous DB change | detects an improvement that only holds in the old configuration |
| Cumulative overfitting | look ledger (§5.5) | informational input to the user's decision, plus the adjusted threshold below |

**Thresholds are copied from the frozen R1–R8a set where they exist** (not rewritten for any candidate); new items
(rule interaction, look ledger, DB-versus-v3 pairing) get their values at design approval, in a separate review that
does not include candidate results. v25's E022 numbers are not used to set any value.

### 5.3 Evidence strength levels
- **DA-1 (opened-data evidence):** all items pass on opened data. Allows Development Adoption only, labelled
  unvalidated.
- **DA-2 (forward evidence):** a frozen candidate passes the forward protocol (§8). Allows formal adoption proposals.
No level is reached by repeating a score on the same 146 days.

### 5.4 Special conditions for a candidate that was chosen after seeing sensitivity results
A candidate that first appeared as one of several sensitivity arms (as ±500 did) counts every sibling arm in the look
ledger, and its DAP record must state that it was not the pre-registered primary. Whether such a candidate can reach
DA-1 on the same data at all is **Open Question Q1**.

### 5.5 Look ledger
A create-only record per strategy lineage: each scoring on the opened history (experiment, arms, thresholds tried,
primary or sensitivity, outcome). Used for (a) the count shown beside each DAP decision and (b) the shared-sample
statement "n looks on one 146-day history".

### 5.6 Rollback triggers (fixed in advance)
- a later DAP, forward, paper or integrity finding shows the DB's reference-period contribution is negative in the
  majority of pricing cells, or
- the DB is worse than v3 on both max drawdown and worst-10 tail when re-scored with a later DB change, or
- the DB depends on a data defect later corrected.
Rollback is a DAP record naming the previous baseline; no result is deleted.

## 6. C. Shared Market Research (Track B)

- Track B remains a **public** market-research service: findings, quantitative definitions, causal features, market
  risk evidence, positive and negative results, known limitations, as versioned evidence-linked publications.
- **Evidence tags** on every publication: `MARKET_ONLY` (describes the market), `FEATURE_DEFINITION`, `RISK_EVIDENCE`.
  None of these is `STRATEGY_PROFIT_EVIDENCE`; that tag exists only in strategy research records.
- **Use by a strategy:** each strategy writes an *Evidence Use Record*: which publication, which version, how it enters
  a hypothesis, and that its own backtest, not the publication, is the profit evidence.
- **Boundaries unchanged:** Track B writes only to `market-research/`, uses no sealed data, and integration into Track A
  needs separate approval. This design changes none of that; proposed new items for Track B are in §12.

## 7. D. Multi-strategy development

- **Shared (read-only for strategies):** raw data, backtest engine, option pricing simulator, pricing scenarios,
  trading calendar.
- **Per strategy:** `strategies/<id>/` with its own design, configs, experiments, analyses, diagnoses, version
  history, development decisions and look ledger. Existing layout already supports this; no restructure proposed.
- **Isolation rules during independent development:**
  1. a strategy's experiments may not read another strategy's detailed economic results (trade P&L, per-day results);
  2. shared inputs (data, pricing, calendar) and Track B publications are allowed;
  3. a rule or finding is transferred between strategies only through a published `transfer note` (what, evidence, which
     data) with its own look-ledger entry.
- **Periodic comparison:** at an agreed cadence the user (not a strategy's own experiments) compares strategies on
  common tables. Results of a comparison are not inputs to a strategy's tuning until the next DAP registration, where
  they are declared.
- **Statistical statement:** separate processes do not give independent samples. All strategies see one price history
  and one economic regime; comparisons carry that caveat and the pooled look count.

## 8. E. Paper trading (minimum viable design)

### 8.1 Scope
No real account, no orders, no automation of trading. Uses the existing engine and existing data feeds; adds no new
quote source. Optional manual entry of real option quotes for later model-versus-market comparison.

### 8.2 Three kinds (never mixed)
| Kind | Strategy versions | Who sees results | Use |
|---|---|---|---|
| **Development Paper Trading (DPT)** | any, may change | developers | operations and behaviour checks; its economic results are exploratory |
| **Frozen Paper Trading (FPT)** | frozen, version-bound | recorded, not tuned against | a pre-registered observation of frozen versions |
| **Sealed Forward Validation (SFV)** | frozen candidates | per the A021/A022 protocol | formal validation |

**Rule:** data that informed a strategy change cannot validate the changed strategy. Any day on which DPT results were
seen by a strategy developer is marked `DEVELOPMENT_USED` and excluded from later validation of any strategy derived
after that look.

### 8.3 Minimal components (new, outside `tradeevo-core`)
1. **Runner:** for each registered (strategy, version, config hash) and each step, calls the existing real-time
   evaluation with the day's data to date and `asOf` set.
2. **Virtual position state:** per strategy and version, independent.
3. **Trade ledger:** append-only, create-only, hash-chained.
4. **Signal log:** each Entry/Exit signal with inputs digest, engine commit, config hash, and the model price used.
5. **Model-price log:** every price the engine used.
6. **Optional manual quote record:** timestamped, labelled `MANUAL`, never an engine input.
7. **Daily replay parity:** after the day file exists, run the normal backtest on that day and compare decisions and
   trades with the live log. A mismatch is an incident, not a result.
8. **Daily and weekly summaries:** counts and P&L, per strategy, with the `DEVELOPMENT_USED` markers.

### 8.4 Gaps to resolve before implementation (Open Questions Q3–Q4)
Partial-day execution parity (§2), the feed adapter owner (collector side), and where the ledger lives
(`sharedData`, create-only, with a storage manifest like E008/E022).

## 9. F. Forward validation for several frozen candidates

A021/A022 stay unchanged. This section designs an extension only.

- **Candidate registry:** create-only; a candidate is frozen by (strategy id, version, config hash, code commit,
  registered date, hypothesis, primary arm definition). Nothing after registration changes it.
- **Common forward calendar:** all frozen candidates are evaluated on the same valid days after 2026-11-24, with one
  start date and the unchanged 250-valid-day requirement.
- **Multiple comparisons:** with K registered candidates, a family-wise rule is fixed before registration (candidate:
  Holm over the K primary tests at the unchanged 5 % level, effect bar and eight criteria applied per candidate).
  The statistical cost is shown beforehand using M006/M007's machinery; the 250 days are not reduced.
- **Selection bias:** the candidate set is closed on the registration date; adding a candidate later starts its own
  250-day window, or is explicitly a later window on a shared calendar with its start date recorded.
- **Data-access isolation:** sealed data is read only through a single audited accessor that logs every read, enforces
  the registered date range, and refuses requests from a development workflow. Developers never read sealed economics.
- **Preliminary vs formal look:** an optional, non-binding look at pre-registered day counts (for example 125), which
  cannot stop for success and cannot change any candidate; a formal decision happens only at the full 250 days.
- **Validation failure:** recorded as a result; the failed version cannot be re-submitted unchanged; a changed version is
  a new version that must register again and cannot reuse the days already seen.
- **Overlap with paper trading:** a day used by DPT with developer visibility is `DEVELOPMENT_USED` (§8.2). Whether
  forward days can be partitioned between DPT and SFV is **Open Question Q2**.

## 10. G. Research backlog under the new framework

| Item | Role | Proposed order and handling |
|---|---|---|
| **M021** Rapid Loss Development & Stop Overshoot | diagnostic | **First.** Run on **v3 and the Development Baseline together**: identical pre-registered groups (E022's ADD-strength groups; ADD-binding vs non-binding; original vs reselected entry) on both. A defect that appears on both is a v3 defect; one that appears only on v3 is partly repaired by the ADD change; one that appears only on the DB is introduced or exposed by it. Needs its own design, no candidate, no ADD strength gate. |
| **M022** Positive Gamma Randomized Control | rule information | **Second.** Reuse the E008 harness. Start on v3, so the formal baseline is not tied to the unvalidated DB; a DB run is a pre-registered follow-up. |
| **M023** ADD ±500 independent validation | validation | **Not an experiment on opened data.** Becomes a frozen candidate in the forward registry (§9) with ±500 as the registered primary and ±150/±300 recorded as non-primary context. It needs the forward calendar; nothing else counts as independent. |
| M019, M020 | backlog | unchanged |

If the user declines Development Adoption for v25 (Q1), M021 runs on v3 only, with the ±150/±300/±500 variants as
pre-registered comparison arms.

## 11. Approaches considered (for the key choices)

| Choice | Option | Trade-off | Recommendation |
|---|---|---|---|
| Development Baseline | (a) none, always v3 | simplest, repeats known weak ADD trades in every experiment | no |
| | (b) DB at v25 now | faster progress, risks building on an unvalidated sensitivity result | **only through DAP with Q1 answered** |
| | (c) DB only after forward evidence | cleanest, blocks progress for 250 days | too slow alone; keep as the formal route |
| Strategy isolation | process isolation (§7) | cheap, honest about shared data | **yes** |
| | separate historical data per strategy | impossible (one history) | no |
| Paper trading ledger | inside `tradeevo-app` | reuses wiring | **a separate module/package outside core** |
| | inside `tradeevo-core` | violates the no-instrument/no-Spring rules | no |

## 12. Proposed deliverables after approval (each its own authorization)
1. Evidence tags and Evidence Use Record template (Track A docs); suggested but not imposed tags for Track B.
2. Look ledger and DAP record templates, plus DAP threshold review (no candidate data).
3. Paper-trading design revision (components in §8.3), after Q2–Q4.
4. Forward-registry and accessor design (§9), with the multiple-comparison rule and its power cost.
5. M021 design on two baselines.

## 13. Risks
- Development-baseline drift: successive small adoptions accumulate fit to one history (mitigated by the pair rule,
  rule-interaction re-score, look ledger, rollback triggers).
- Process independence mistaken for statistical independence (§7 statement is mandatory in every comparison).
- Paper-trading results leaking into development (§8.2 rule).
- Overhead: two arms per experiment, ledger upkeep; accepted deliberately.
- Track B and Track A integration timing (Track B is a separate branch; this design does not require a merge).

## 14. Open questions for the user
- **Q1.** May a candidate that surfaced as a sensitivity arm (v25) reach Development Adoption on the same opened data
  if DAP criteria pass, with the look-ledger count and "not pre-registered primary" label, or must DA-1 for it wait
  for forward evidence? *Recommendation:* allow DA-1 with the labels, because a DB is a working choice, never a claim.
- **Q2.** Can the forward calendar be shared between DPT and SFV, or should the sealed validation window exclude
  developer-visible days? *Recommendation:* SFV days are never DPT-visible economically; DPT shows only
  operational/parity output until a candidate is frozen and registered.
- **Q3.** Which parity strictness is required in paper trading: byte-identical decisions with the finished-day backtest,
  or a tolerated list of documented partial-day differences? *Recommendation:* identical decisions, with exceptions
  listed per rule after the §2 check.
- **Q4.** Who owns the intraday feed adapter (collector side or TradeEVO), and is a manual quote record wanted in phase 1?
- **Q5.** Multiple-comparison rule for the forward registry: Holm as proposed, or a single pre-registered primary per
  validation window? *Recommendation:* a single primary candidate per window, others observed, to keep the 250-day power.
- **Q6.** Cadence of the periodic cross-strategy comparison (for example after each closed experiment or monthly).
