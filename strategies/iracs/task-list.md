# IRACS task list

The persistent task register. Updated after every material decision. Last update 2026-12-10.

## Rules

1. Only explicitly authorized tasks may be executed. A planned task is not an authorized task.
2. The next task never starts automatically.
3. Dependencies and blockers are recorded; status is updated when work begins and ends.
4. READY_FOR_REVIEW is not ACCEPTED. Human approval is required before acceptance, closure or progression.
5. Rejected, deferred and negative findings are preserved.
6. Objectives and acceptance criteria are not changed silently after results have been seen.
7. Work is committed and pushed to `strategy/iracs` before it is submitted for review (IRD095 supersedes the `main` publication of IRD036 for this phase). `main`, Track A and Track B are not modified.

Statuses: PLANNED, AUTHORIZED, IN_PROGRESS, BLOCKED, READY_FOR_REVIEW, ACCEPTED, REJECTED, DEFERRED, CLOSED.

## Summary

| ID | Task | Phase | Priority | Status | Authorization |
|---|---|---|---|---|---|
| IR001 | Existing Data Readiness Audit | 1 | P0 | CLOSED (accepted) | Authorized 2026-12-08 |
| IR002 | Existing Feature Inventory | 1 | P0 | CLOSED (accepted) | Authorized 2026-12-08 |
| IR003 | Option Pricing and Spread Construction Audit | 1 | P0 | CLOSED (accepted) | Authorized 2026-12-08 |
| IR004 | Directional Risk Label Architecture | 1 | P0 | CLOSED (accepted) | Authorized 2026-12-08 |
| IR005 | Risk Estimation Model Design | 2 | P0 | CLOSED (accepted) | Authorized 2026-12-08 |
| IR006 | ADR and NSLR Specification | 2 | P0 | CLOSED | ACCEPTED; design only |
| IR007 | Walk-Forward Research Architecture | 2 | P1 | CLOSED | ACCEPTED |
| IR008 | Research Isolation and Reproducibility | 2 | P1 | CLOSED | ACCEPTED |
| IR008-A | Support-Only Research Foundation | 2 | P0 | CLOSED | ACCEPTED; readiness accepted subject to run preflight |
| IR009 | Risk Prediction Validation Protocol | 2 | P0 | ACCEPTED / CLOSED | D1–D8 and amendment 001 accepted; B / 0.75 disposition frozen |
| IR009-S01 | Estimator Support and Feasibility Census | 2 | P0 | ACCEPTED / CLOSED | IR009-S01-001 accepted 2026-12-09; feasibility PASS, predictive performance NOT ASSESSED |
| IR009-S02 | DELAY5 Support Census | 2 | P0 | ACCEPTED / CLOSED | IR009-S02-001 immutable support-only evidence |
| IR009-B | Package B underlying risk validation foundation | 2 | P0 | ACCEPTED / CLOSED | Owner accepted final integration and synthetic verification |
| IR010 | Risk Prediction Validation | 3 | P0 | ACCEPTED / CLOSED | IR010-001 accepted 2026-12-09; verdicts and labels preserved |
| IR010-D01 | IR010 Diagnosis | 3 | P1 | ACCEPTED / CLOSED | Existing-evidence diagnosis accepted; REF uses 30 selected neighbors under Profile B / 1.00 |
| IR010-D02 | IR010 Independent Verification | 3 | P1 | ACCEPTED / CLOSED | Independent reproduction from sealed forecast/value artifacts; exploratory same-population R0 vs REF-ALL diagnostic |
| PKC | Package C Research Design (C-S0) | 3 | P0 | ACCEPTED / CLOSED | Design accepted; C-S1 is a separately scoped implementation stage |
| PKC-C-S1 | Package C Synthetic Implementation | 3 | P0 | ACCEPTED / CLOSED | Owner accepted after the Bonferroni correction and geometry protocol parity follow-up |
| PKC-C-S2 | Package C Geometry Census | 3 | P0 | ACCEPTED / CLOSED | Single authorized run completed; seal-only finalization and independent verification passed. Both 7,104-row contracts preserved; original inventory retained. [Finalization](research/PKC-C-S1-C-S2-readiness/seal-finalization.md) |
| PKC-C-S3 | Combined-estimand resampling dependence | 3 | P1 | PARTIAL — SYNTHETIC INTEGRATION VERIFIED | Cross-side shared date-block bootstrap, path provenance, G0-G5 reconciliation and synthetic result/seal implemented. Full evaluator assembly and C-S4 preparation remain outstanding. [Report](research/PKC-C-S3-evaluator-integration/report.md) |
| IR011 | Sequential Entry Decision Design | 4 | P0 | S0 CLOSED; S1 REGISTERED; S2 CLOSED; S3-C READY_FOR_REVIEW | S3-A artifact inventory and structural preparation complete ([README](research/IR011-S3-historical-support-census/preparation/README.md)); no inspection, census or scoring authorized. S2 synthetic implementation formally closed 2026-12-11 (162 CONFORMANT, 6 PARTIALLY_VERIFIED, 0 NONCONFORMANT, 1 UNVERIFIED, 12 DEFERRED); S3 not authorized and needs separate owner authorization. [Closure](research/IR011-S2-sequential-decision-engine/s2-closure-record.md) |
| IR012 | Complete Strategy Specification | 4 | P0 | PLANNED | Not authorized |
| IR013 | Strategy Implementation | 5 | Not set | PLANNED | **Not authorized**; needs explicit approval |
| IR014 | First Exploratory Backtest | 5 | Not set | PLANNED | **Not authorized**; needs explicit approval |
| IR015 | Strategy Diagnosis and Development Review | 5 | Not set | PLANNED | Not authorized |

## Phase 1: data and technical foundation

### IR001 — Existing Data Readiness Audit

| Field | Value |
|---|---|
| Objective | Determine what causal market information is supported by existing data |
| Dependencies | None |
| Priority | P0 |
| Status | CLOSED (IN_PROGRESS, READY_FOR_REVIEW, ACCEPTED and CLOSED on 2026-12-08) |
| Authorization | Authorized by the owner, 2026-12-08; one exploratory raw file allowed |
| Expected deliverables | Data dictionary; feature readiness matrix; causality assessment; lookback assessment; data limitations; technical blockers |
| Actual deliverables | [report](research/IR001-data-readiness/report.md) sections A–L, [evidence register](research/IR001-data-readiness/evidence-register.md), [specification](research/IR001-data-readiness/specification.md). 35 features: 4 READY, 30 CONDITIONAL, 0 UNSUPPORTED, 1 UNKNOWN. Overall CONDITIONAL |
| Review decision | ACCEPTED by the owner. Data readiness stays CONDITIONAL; acceptance does not validate any feature or convention |
| Blockers | None. D1–D8 are dispositioned (below); limitations L1–L5 remain |
| Next action | None |

### IR002 — Existing Feature Inventory

| Field | Value |
|---|---|
| Objective | Identify existing reusable market feature implementations and mathematical definitions |
| Dependencies | IR001 |
| Priority | P0 |
| Status | CLOSED (accepted by the owner, 2026-12-08) |
| Authorization | Authorized by the owner, 2026-12-08 |
| Expected deliverables | Feature inventory; source-code references; definition compatibility assessment; reuse recommendations |
| Actual deliverables | [report](research/IR002-feature-inventory/report.md), [inventory](research/IR002-feature-inventory/feature-inventory.md), [proposed dictionary](research/IR002-feature-inventory/proposed-feature-dictionary.md) (not frozen), [dependency map](research/IR002-feature-inventory/feature-dependency-map.md), [evidence register](research/IR002-feature-inventory/evidence-register.md), [specification](research/IR002-feature-inventory/specification.md) |
| Review decision | ACCEPTED. Dictionary stays PROPOSED — NOT FROZEN; changes since are in [amendment 001](specifications/feature-definitions-amendment-001.md) |
| Blockers | None |
| Next action | None |

### IR003 — Option Pricing and Spread Construction Audit

| Field | Value |
|---|---|
| Objective | Verify whether the existing option pricing simulator supports the fixed IRACS constraints |
| Dependencies | IR001, IR002 |
| Priority | P0 |
| Status | CLOSED (accepted by the owner, 2026-12-08) |
| Authorization | Authorized by the owner, 2026-12-08 |
| Expected deliverables | Pricer compatibility assessment; target short-leg premium construction rules; strike rounding and tolerance definitions; net credit calculation; valuation limitations |
| Actual deliverables | [report](research/IR003-pricing-construction/report.md), [pricer inventory](research/IR003-pricing-construction/pricer-inventory.md), [construction contract](research/IR003-pricing-construction/proposed-construction-contract.md) and [valuation contract](research/IR003-pricing-construction/proposed-valuation-contract.md) (not frozen), [archive matrix](research/IR003-pricing-construction/archive-reusability-matrix.md), [evidence register](research/IR003-pricing-construction/evidence-register.md), [specification](research/IR003-pricing-construction/specification.md) |
| Review decision | ACCEPTED; readiness CONDITIONAL. Later decisions are in the [construction](specifications/construction-amendment-001.md) and [valuation](specifications/valuation-amendment-001.md) amendments |
| Blockers | None |
| Next action | None |

### IR004 — Directional Risk Label Architecture

| Field | Value |
|---|---|
| Objective | Define the architecture for causal market features and future adverse-risk labels |
| Dependencies | IR001, IR002, IR003 (all closed) |
| Priority | P0 |
| Status | CLOSED (accepted by the owner, 2026-12-08) |
| Authorization | Authorized by the owner, 2026-12-08 (architecture and specification only) |
| Expected deliverables | Research data schema; directional adverse excursion definitions; horizon support requirements; existing artifact reuse assessment; causal/future data separation contract. Python-compatible research datasets with a language-independent data contract (O7) |
| Actual deliverables | None |
| Review decision | ACCEPTED; architecture PROPOSED — NOT IMPLEMENTED. Later decisions in versioned amendments |
| Blockers | None |
| Next action | None |

## Phase 2: risk model design

### IR005 — Risk Estimation Model Design

| Field | Value |
|---|---|
| Objective | Design three comparable risk estimation models. **R0:** time of day, VIX level, 15- and 30-minute range. **R1:** R0 plus session location, 15- and 30-minute displacement. **R2:** R1 plus sequential price movement, range evolution, high and low development. Acceleration is an optional derived diagnostic |
| Dependencies | IR001, IR002, IR004 |
| Priority | P0 |
| Status | CLOSED (accepted by the owner, 2026-12-08) |
| Authorization | Authorized by the owner, 2026-12-08 (design only) |
| Expected deliverables | Mathematical model specifications; historical estimation methods; minimum sample support; missing-data treatment; complexity assessment. Java feasibility of each method; prefer simple, interpretable, reproducible methods, not chosen for Python convenience (O7) |
| Actual deliverables | None |
| Review decision | ACCEPTED; later changes in [estimator amendment 001](specifications/risk-estimator-amendment-001.md) |
| Blockers | None |
| Next action | None |

### IR006 — ADR and NSLR Specification

| Field | Value |
|---|---|
| Objective | Define normalized directional risk and joint sustained-low-risk probability |
| Dependencies | IR003, IR004, IR005 |
| Priority | P0 |
| Status | CLOSED |
| Authorization | Authorized by the owner, 2026-12-08 (design only) |
| Expected deliverables | ADR mathematical definitions; NSLR probability definitions; initial risk threshold hypotheses; strike-distance normalization; risk interpretation limitations. Language-independent mathematical rules (O7) |
| Actual deliverables | [Specification, report, ADR and NSLR contracts, vectors, output schema, gate alternatives, validation requirements and evidence register](research/IR006-adr-nslr-specification/README.md); [versioned review amendment](specifications/risk-estimator-amendment-002.md) |
| Review decision | ACCEPTED; PROPOSED — NOT IMPLEMENTED, NOT EMPIRICALLY VALIDATED |
| Blockers | None |
| Next action | Carry forward reviewed amendments and deferred decisions. |

### IR007 — Walk-Forward Research Architecture

| Field | Value |
|---|---|
| Objective | Design chronological risk estimation and evaluation infrastructure |
| Dependencies | IR004, IR005 |
| Priority | P1 |
| Status | CLOSED |
| Authorization | Owner authorized design only, 2026-12-08 |
| Expected deliverables | Historical training protocol; evaluation calendar; prior-session-only data access; leakage prevention requirements; reproducibility requirements. Python as the primary research environment (O7) |
| Actual deliverables | [Review package](research/IR007-walk-forward-architecture/README.md) |
| Review decision | ACCEPTED |
| Blockers | No design blocker; implementation and historical execution require separate authorization |
| Next action | Implementation tracked under IR008-A |

### IR008 — Research Isolation and Reproducibility

| Field | Value |
|---|---|
| Objective | Define independent IRACS implementation, research artifacts and evidence boundaries |
| Dependencies | IR001, IR002, IR007 |
| Priority | P1 |
| Status | CLOSED |
| Authorization | Owner authorized design only, 2026-12-08 |
| Expected deliverables | Branch and worktree proposal; artifact storage architecture; source and configuration identity rules; reproduction protocol; protected-data boundaries. Detailed Python research and Java production architecture; model artifact transfer contract (version, feature specification version, training calendar and data identity, configuration, parameters, timestamp, validation status, reproducibility); cross-language parity test requirements (O7) |
| Actual deliverables | [Review package](research/IR008-research-isolation-reproducibility/README.md) |
| Review decision | ACCEPTED |
| Blockers | Owner approval, runtime isolation, parity and Package A implementation are required before historical work |
| Next action | Implementation tracked under IR008-A |

### IR009 — Risk Prediction Validation Protocol

| Field | Value |
|---|---|
| Objective | Define the experiment required to compare R0, R1 and R2 |
| Dependencies | IR005, IR006, IR007, IR008 |
| Priority | P0 |
| Status | ACCEPTED / CLOSED |
| Authorization | Owner accepted D1–D8 and amendment 001 at the review of 15d01f3. IR010 execution remains unauthorized |
| Expected deliverables | Frozen experiment specification; primary research questions; evaluation metrics; minimum support; acceptance criteria; stop conditions; negative-result disposition |
| Actual deliverables | [Coordinated review](research/IR009-risk-prediction-validation-protocol/README.md), including the versioned amendment and value-free population checks |
| Review decision | Accepted, with B / 0.75 C1 assessable and C2, C3 and ALL insufficient |
| Blockers | None for IR009. IR010 requires separate owner execution authorization |
| Next action | Review [IR010 readiness](research/IR009-risk-prediction-validation-protocol/ir010-readiness.md). B / 0.75 C1 is assessable; C2, C3 and ALL remain INSUFFICIENT_SUPPORT |

### IR009-S01 — Estimator Support and Feasibility Census

| Field | Value |
|---|---|
| Objective | Find whether the estimator can obtain adequate comparable history, without reading risk magnitudes or outcomes |
| Dependencies | Data builders and research isolation prepared (IR007, IR008 and their implementation); before IR009 is frozen |
| Priority | P0 |
| Status | ACCEPTED / CLOSED |
| Authorization | Owner authorized IR009-S01-001, including source preflight and safe restart |
| Configurations | Pool/k/minimum comparable dates: A 40/40/40, B 60/30/30, C 80/40/40. Distance-limit alternatives are fixed before execution |
| Permitted inputs | Causal market features; availability states; released label support flags; authorized calendar identities |
| Prohibited inputs | MAE values; SLR or NSLR outcomes; ADR outcomes; option values; profit and loss; protected data. The process has no access to risk-value fields |
| Expected deliverables | Pool coverage; comparable-date counts; prediction coverage; UNKNOWN reason frequencies; distance distributions; selected neighbour identities; opening-history cohort coverage; coverage by period; SHARED and OWN results |
| Rules | Current-session future label support never decides current availability |
| Actual deliverables | [Completed support matrix and verification](research/IR009-S01-estimator-support-census/completion.md) |
| Review decision | ACCEPTED / CLOSED (2026-12-09, reviewed commit a60b4e3). Technical estimator feasibility PASS; predictive performance NOT ASSESSED. The census is not repeated; original reports and recovery evidence are preserved |
| Blockers | None. Packages B/C require separate authorization |
| Next action | None. Follow-on protocol work is in IR009 |

### IR009-S02 — DELAY5 Support Census

Owner-authorized support-only census. [Frozen scope](research/IR009-risk-prediction-validation-protocol/delay5-scope.md)
and [population results](research/IR009-risk-prediction-validation-protocol/support-review.md).

### IR009-B — Package B synthetic implementation

Independently tracked implementation under owner authorization. See the
[core review](research/IR009-risk-prediction-validation-protocol/package-b-review.md)
and [final integration review](research/IR009-risk-prediction-validation-protocol/ir010-readiness.md).
Historical risk values, predictions and scoring require IR010 authorization.

## Phase 3: risk prediction validation

### IR010 — Risk Prediction Validation

| Field | Value |
|---|---|
| Objective | Determine whether existing market features provide meaningful predictive value for future directional adverse movement. A risk prediction study, not a trading backtest |
| Dependencies | IR009; explicit human authorization |
| Priority | P0 |
| Status | ACCEPTED / CLOSED |
| Authorization | Owner authorized one logical run, IR010-001, at b646078 |
| Expected deliverables | Frozen underlying-risk validation, quantile coverage, directional and temporal diagnostics, sensitivities and reproducibility evidence |
| Actual deliverables | [Frozen results and verification](research/IR010-risk-prediction-validation/report.md) |
| Review decision | ACCEPTED / CLOSED (2026-12-09). Official verdicts and exploratory findings preserved |
| Blockers | None. Independent historical reproduction is provided by IR010-D02 |
| Next action | None for C-S2. C-S3 and IR011 remain separately planned/not authorized |

### IR010-D01 — IR010 Diagnosis

| Field | Value |
|---|---|
| Objective | Diagnose R0's improvement and R1/R2's lack of incremental benefit using existing IR010 evidence only |
| Dependencies | IR010 report; IR005 model definitions |
| Priority | P1 |
| Status | ACCEPTED / CLOSED |
| Authorization | Diagnosis-only review accepted; REF neighbor-count correction and magnitude/direction separation accepted |
| Expected deliverables | Interpretation of model comparisons, weighting and support limitations, same-population REF-ALL assessment, independent reproduction requirements, next research priority |
| Actual deliverables | [Diagnosis report](research/IR010-risk-prediction-validation/diagnosis-d01.md) |
| Review decision | ACCEPTED / CLOSED |
| Blockers | None for D01; its identified reproduction gap proceeded as separately authorized IR010-D02 |
| Next action | None. Feature-weight attribution and model changes remain deferred |

### IR010-D02 — IR010 Independent Verification

| Field | Value |
|---|---|
| Objective | Independently reproduce IR010 scores, bootstrap bounds, calibration and verdicts; provide a separate exploratory R0 versus REF-ALL comparison on identical eligible populations |
| Dependencies | Sealed IR010-001 forecast/value envelopes and report; accepted IR010-D01 |
| Priority | P1 |
| Status | ACCEPTED / CLOSED |
| Authorization | Owner authorized read-only use of sealed forecast/value artifacts through an adapter to the independent synthetic oracle |
| Expected deliverables | Independent historical reproduction record, matched-population REF-ALL diagnostic, immutable evidence identities |
| Actual deliverables | [IR010-D02 report](research/IR010-risk-prediction-validation/ir010-d02-report.md), [independent result artifact](research/IR010-risk-prediction-validation/ir010-d02-independent-results.json), [read-only adapter](tools/verify_ir010_d02.py) |
| Review decision | ACCEPTED / CLOSED (2026-12-09) |
| Blockers | None. No raw-data access, matching rerun, new predictions, parameter changes, pricing, ADR/NSLR, or backtesting occurred |
| Next action | None. Any feature attribution or model change requires separate authorization |

### PKC — Package C Research Design (C-S0)

| Field | Value |
|---|---|
| Objective | Design validation of ADR and NSLR (prediction, calibration, discrimination, support) and candidate spread geometry, with R0 PRIMARY B / 1.00 as the leading research candidate and REF and REF-ALL as references |
| Dependencies | IR003, IR004, IR006, IR010 (all closed) |
| Priority | P0 |
| Status | ACCEPTED / CLOSED |
| Authorization | Owner accepted/closed C-S0 and separately authorized C-S1 synthetic implementation only |
| Expected deliverables | Estimands, populations, support requirements, acceptance criteria, geometry and pricing design, staging, open decisions |
| Actual deliverables | [Package C design and amendment](research/PKC-package-c-research-design/README.md) |
| Review decision | Accepted C-S0; D-C8 deferred |
| Blockers | C-S1 synthetic-only; historical pricing/outcome work and IR011 NOT AUTHORIZED |
| Next action | None for C-S0; C-S1 is separately registered below |

### PKC-C-S1 — Synthetic Package C Implementation

| Field | Value |
|---|---|
| Objective | Implement accepted Java geometry bridge, ADR/NSLR statistics and independent evaluation primitives on synthetic data only |
| Dependencies | C-S0 accepted/closed; IR003/IR006/IR009/IR010 contracts |
| Priority | P0 |
| Status | ACCEPTED / CLOSED |
| Authorization | Owner-authorized implementation and synthetic verification only; no historical prices or outcomes |
| Actual deliverables | [C-S1 implementation record](research/PKC-C-S1-synthetic-implementation/README.md) |
| Blockers | C-S2 geometry execution and later outcome evaluation require separate authorization |

### PKC-C-S2 — Geometry Census Readiness

| Field | Value |
|---|---|
| Objective | Prepare a one-run, outcome-free geometry census for PRIMARY and DELAY5 using the exact pinned 148-date SPX/VIX population and existing Java pricer |
| Dependencies | C-S1 accepted/closed; IR003 construction; IR006 exact arithmetic; Package A source authentication, immutable writer and storage |
| Priority | P0 |
| Status | ACCEPTED / CLOSED after seal-only finalization and independent read-only verification |
| Authorization | One logical geometry census, recovery/DELAY5 continuation, and later seal-only finalization were owner-authorized |
| Configuration | `PKC-C-S2-001`; 148 dates × 24 clocks × 2 sides × PRIMARY/DELAY5; native Windows local NTFS active storage |
| Input boundary | Exact source authentication and typed decision-time SPX/VIX projection; Java receives strict T-only fields. Standard Mode does not enforce process/filesystem isolation and is not equivalent to the Linux backend |
| Expected deliverables | Geometry states/reasons, ISD/premium and credit diagnostics, absolute risk limits only, PRIMARY/DELAY5 comparison, immutable per-day artifacts and final inventory seal |
| Actual deliverables | [C-S2 finalization and verification](research/PKC-C-S1-C-S2-readiness/seal-finalization.md); [publication diagnosis](research/PKC-C-S1-C-S2-readiness/ntfs-publication-diagnosis.md); [recovery record](research/PKC-C-S1-C-S2-readiness/recovery-runner.md) |
| Blockers | None for C-S2 completion. Preserve the original publication failure and quarantine evidence. Native Windows Standard Mode still has no OS-enforced filesystem isolation |
| Next action | None. C-S3 remains planned and unauthorized |

## Phase 4: strategy design

### IR011 — Sequential Entry Decision Design

| Field | Value |
|---|---|
| Objective | Develop causal PCS/CCS admission rules under the shared daily trading cap |
| Dependencies | IR010 |
| Priority | P0 |
| Status | IR011-S0 ACCEPTED / CLOSED; IR011-S1 protocol revision 1 READY_FOR_PROTOCOL_REVIEW (protocol PROPOSED, not registered) |
| Authorization | S1 protocol preparation only (documents). Final registration, S2-S6, any artifact or outcome access, implementation, scoring, bootstrap, matching, repricing and backtest NOT AUTHORIZED |
| Expected deliverables | Absolute risk requirements; direction selection logic; opportunity admission rules; no-trade conditions; credit economics requirements; sequential decision rules |
| Actual deliverables | [S0 design](research/IR011-S0-sequential-entry-decision-design/README.md) (closed); [S1 proposed protocol IRACS-SEQDECISION-0.1](research/IR011-S1-protocol-preparation/README.md) |
| Review decision | None |
| Blockers | Owner registration decisions F-01 to F-17; REF-ALL (and REF per-cell) predictor guard sources unresolved; exact decimal underlying quantiles to be confirmed structurally (F-15); no confirmatory sample yet; Package C combined inference uncertified; PCS NSLR event support below floor |
| Next action | Owner protocol review; separate approval needed to register the protocol and authorize S2 |

### IR012 — Complete Strategy Specification

| Field | Value |
|---|---|
| Objective | Integrate supported components into the first complete executable IRACS specification |
| Dependencies | IR011 |
| Priority | P0 |
| Status | PLANNED |
| Authorization | Not authorized |
| Expected deliverables | Complete trading rules; mathematical entry conditions; frozen parameters; spread construction rules; exit rules; missing-data behavior; implementation acceptance criteria |
| Actual deliverables | None |
| Review decision | None |
| Blockers | IR011 |
| Next action | None |

## Phase 5: implementation and evaluation

### IR013 — Strategy Implementation

| Field | Value |
|---|---|
| Objective | Implement the approved independent IRACS strategy in Java inside the existing Spring application (O7) |
| Dependencies | IR012; explicit human authorization |
| Priority | Not set by the owner |
| Status | PLANNED |
| Authorization | **NOT AUTHORIZED** |
| Expected deliverables | Java strategy; consumption of approved model artifacts; Python/Java parity on shared golden fixtures before acceptance (O7) |
| Actual deliverables | None |
| Review decision | None |
| Blockers | IR012; authorization |
| Next action | None |

### IR014 — First Exploratory Backtest

| Field | Value |
|---|---|
| Objective | Evaluate the frozen IRACS strategy using authorized historical data |
| Dependencies | IR013; explicit human authorization |
| Priority | Not set by the owner |
| Status | PLANNED |
| Authorization | **NOT AUTHORIZED** |
| Expected deliverables | Preserved Python research results; validation of the Java strategy under a production-equivalent backtest contract; explanation of any material difference (O7) |
| Actual deliverables | None |
| Review decision | None |
| Blockers | IR013; authorization |
| Next action | None |

### IR015 — Strategy Diagnosis and Development Review

| Field | Value |
|---|---|
| Objective | Diagnose historical performance, risk behavior, pricing sensitivity and potential development directions |
| Dependencies | IR014 |
| Priority | Not set by the owner |
| Status | PLANNED |
| Authorization | Not authorized |
| Expected deliverables | Not specified by the owner |
| Actual deliverables | None |
| Review decision | None |
| Blockers | IR014 |
| Next action | None |

## Design decisions from IR001: owner dispositions (2026-12-08)

| ID | Question | Disposition |
|---|---|---|
| D1 | VIX/ADD/TICK availability | CONDITIONALLY ACCEPTED: available at the recorded time label (an assumed contract, not arrival evidence). Future sensitivity: 5-minute delay |
| D2 | Lookback form | ACCEPTED as initial canonical candidate: Track B exact completed-bar convention; no shortening or substitution; a missing required feature is UNKNOWN |
| D3 | Days without a 09:30 candle | ACCEPTED: keep them; report both groups; observed location is not complete location |
| D4 | Missing VIX | DEFERRED to risk model design (IR005): keep missing states, no automatic carry-forward |
| D5 | Entry window | ACCEPTED: [10:00, 12:00) ET, 24 decision clocks |
| D6 | Calendar | 146-day recommendation NOT ACCEPTED: keep the 148-session exploratory calendar; investigate the difference in IR002 |
| D7 | Premarket and previous-session data | ACCEPTED: not used for intraday feature lookbacks |
| D8 | Gamma | ACCEPTED: excluded from initial R0, R1, R2 |

## IR002 decisions: owner dispositions (2026-12-08)

| ID | Question | Disposition |
|---|---|---|
| O1 | Anchor bar for ranges | MODIFIED: no extra starting bar; displacement keeps exact anchors |
| O2 | Early-window readiness | ACCEPTED: no entry while unavailable; no common warm-up; three populations reported |
| O3 | Acceleration | ACCEPTED as optional diagnostic; redundancy handled in IR005 |
| O4 | High/low development | ACCEPTED in principle: latest touch; 15-minute extensions |
| O5 | Premarket VIX | Data quality only (see IRD032 for the open reading) |
| O6 | Duplicate and invalid rows | ACCEPTED with stricter local isolation |
| O7 | Language | DECIDED: Python research, Java production (IRD031) |
| O8 | Relative price unit | **Open** (IR005) |

## IR003 decisions: owner dispositions (2026-12-08)

| ID | Question | Disposition |
|---|---|---|
| P1 | Premium measure | ACCEPTED: unadjusted short option value |
| P2 | Premium acceptance | PROVISIONAL: bracketed nearest; maximum deviation **open before IR012** |
| P3 | Grid, geometry, tie-break | ACCEPTED |
| P4 | Pricing time | ACCEPTED: T |
| P5 | Scenarios | ACCEPTED: Baseline primary, Conservative stress, unchanged |
| P6 | Deadline mark | ACCEPTED for research: bar completing 15:45 |
| P7 | Unpriceable deadline | ACCEPTED: UNRESOLVED with bounds; production at IR011/IR012 |
| P8 | Early close | ACCEPTED: no trade, date kept |
| P9 | Later-dated calibration | CONDITIONALLY ACCEPTED with disclosure |
| P10 | Cross-language pricing | ACCEPTED: Java classes, no port |
| A1 | Displacement continuity | MODIFIED: endpoints only |
| IRD032 | Premarket VIX seeding | CONFIRMED: no seeding |
| D4, O8 | Missing VIX; relative unit | **Open** (IR005) |

**Open reminder:** Track B records in the temporary worktree are not preserved yet (IRD017, IRD054).

## IR005 decisions: owner dispositions (2026-12-08)

| ID | Question | Disposition |
|---|---|---|
| N1 | Pool and neighbours | PROVISIONAL: pool ≥ 60, 30 neighbours, ≥ 30 comparable |
| N2 | Quantile rank | ACCEPTED: `ceil(p·(n+1))` |
| N3 | Distance limit | PROVISIONAL: 1.0 |
| N4 | Group weights | ACCEPTED with limitation: equal |
| N5 | REF-ALL | ACCEPTED |
| N6 | Scaling and cap | ACCEPTED with amendment |
| N7 | Support census | Owner authorized IR009-S01-001 only |
| N8 | Pool policy | ACCEPTED |
| N9 | Production history | DEFERRED to IR007/IR008 |

**Open reminder:** Track B's 62 files in `C:\Workspaces\TradeEvo-track-b` are still uncommitted (IRD089).

## Open items from IR006

| ID | Question | When |
|---|---|---|
| T1–T6 | Accepted, with T4 clarification. See [review amendment](specifications/risk-estimator-amendment-002.md) | Closed in IR006 |
| T7–T9 | Gate choice; directional preference; time after 120 minutes | IR011 |
| T10, T11 | Minimum credit; maximum premium deviation | IR011/IR012 |
| T12 | Construction VIX under the delay sensitivity | IR009 |
| T13 | Pool 60, 30 neighbours, limit 1.0 | Adopted as the experimental primary configuration for IR010 (IRD110); not a production parameter |

## Planned implementation work packages

Every package needs separate owner authorization. Package A received synthetic-only authorization under IRD096. [Roadmap](research/IR008-research-isolation-reproducibility/implementation-roadmap.md)

| Package | Status | Dependency |
|---|---|---|
| A — Support-only foundation (IR008-A) | ACCEPTED / CLOSED | Historical readiness accepted subject to run preflight |
| B — Underlying risk validation | ACCEPTED / CLOSED | IR009-B; Package A and accepted IR009-S01. [Review](research/IR009-risk-prediction-validation-protocol/package-b-review.md) |
| C — Normalized risk and economics | C-S0/C-S1/C-S2 ACCEPTED / CLOSED | Geometry census complete and independently sealed; original failure evidence and inventory remain preserved. No ADR/NSLR or outcome evaluation was performed. C-S3/C-S4 and IR011 remain unauthorized. [Finalization](research/PKC-C-S1-C-S2-readiness/seal-finalization.md) |

### Package C — C-S2-001 bounded recovery runner

Implemented and synthetically verified on the accepted marker-publisher commit lineage. The dedicated recovery runner authenticates the original receipt and baseline inventory, compares the 35 existing PRIMARY date artifacts against the pinned 7,104-row Java output, publishes missing PRIMARY partitions without repricing, and gates DELAY5 source/pricing work on an explicit supplemental receipt field. The implementation was initially verified synthetically; the separately authorized recovery and DELAY5 continuation later completed. See [runner record](research/PKC-C-S1-C-S2-readiness/recovery-runner.md) and [finalization report](research/PKC-C-S1-C-S2-readiness/seal-finalization.md) for the full lineage.

### Package C — C-S1 Synthetic Implementation

Accepted / closed after synthetic-only implementation and the follow-up family-tail correction and Java/Python selector protocol verification. See [C-S1/C-S2 readiness](research/PKC-C-S1-C-S2-readiness/README.md). D-C8 remains deferred.

### Package C — C-S2 Geometry Census

The original NTFS publication failure and all quarantine evidence remain preserved. The authorized recovery reused the preserved PRIMARY output and completed DELAY5 once. A seal-only finalizer then verified both contracts, summaries, comparison, recovery audit, baseline evidence and receipts; the superseding inventory and final seal were independently verified read-only. The original inventory was not overwritten. Native Windows Standard Mode has no OS-enforced filesystem isolation and is not equivalent to the Linux backend. No outcome access or C-S3 work occurred. [Finalization report](research/PKC-C-S1-C-S2-readiness/seal-finalization.md).

### IR008-A — Support-Only Research Foundation

P0. Dependencies IR007 and IR008 CLOSED. [Specification](research/IR008-A-support-foundation/specification.md), [implementation report](research/IR008-A-support-foundation/report.md), [test report](research/IR008-A-support-foundation/test-report.md). Core and reported synthetic verification accepted at fe2f513. [Historical readiness follow-up](research/IR008-A-support-foundation/readiness-report.md) is accepted and CLOSED at 661ec64. [IR009-S01-001](research/IR009-S01-estimator-support-census/specification.md) is separately authorized subject to the run preflight.

## IR011 sequential decision engine

| Task | Status | Scope |
|---|---|---|
| IR011-S1 protocol registration | ACCEPTED / REGISTERED at protocol-core hash `0f48fa7a496667fcf26f04c3e6a4328f3d8bb9d137ffea77e10f104f20818967` | Owner approved F-01 through F-17. Seven core documents, exact framing, registration record, and identity hierarchy frozen before S2. |
| IR011-S2 engine | READY_FOR_REVIEW | Repair-001 bounded corrections passed 29 S2 tests and relevant foundation regressions (16 run, 2 existing platform skips); independent resampler parity and separate-process verification passed. Traceability: 8/122 clauses verified, 114 unverified; 1/57 inference clauses independently mapped. Corrected synthetic result separately supersedes the prior result identity; original evidence preserved. No real artifacts, historical outcomes, S3 census, S4 evaluation, or IR012. [S2 report](research/IR011-S2-sequential-decision-engine/README.md) |
| IR011-S2 audit-001 | AUDIT_READY_FOR_REVIEW | Independent clause-level conformance audit at commit `3271de8b8e585b9092b0ff95fde287a9307a5585`: 181 units, 126 CONFORMANT, 7 NONCONFORMANT, 35 PARTIALLY_VERIFIED, 1 UNVERIFIED, 12 DEFERRED; 2 high and 5 medium findings. Recommended disposition REPAIR_REQUIRED_BEFORE_CLOSURE. No repair, amendment, historical access or S3. [Audit](research/IR011-S2-sequential-decision-engine/audit-001/README.md) |

## 2026-12-11 IR011-S2 repair-001 task update

Status remains READY_FOR_REVIEW. Completed the authorized bounded implementation repair and synthetic verification. Corrected publication is at `research/IR011-S2-sequential-decision-engine/evidence/repair-001/`; the original S2 publication remains preserved. The traceability matrix explicitly records 8 verified mappings and 114 unverified clauses; no later stage is authorized or started.

## 2026-12-11 IR011-S2 audit-001 task update

Status: AUDIT_READY_FOR_REVIEW. S2 remains READY_FOR_REVIEW and is not closed. The audit recommends a bounded Repair 002 (independent verifier reach, traceability matrix accuracy, structural NOT_EVALUABLE reporting, exact descriptor arithmetic, P4 diagnostics, guard configuration validation, stream-identity recomputation) followed by a re-audit of the changed clauses. No repair, protocol amendment or later stage was started. [Audit report](research/IR011-S2-sequential-decision-engine/audit-001/README.md)

## 2026-12-11 IR011-S2 Repair 002-A

Authorized bounded repairs R3-R9 complete; targeted synthetic verification passed. Owner clarification directions were compatible with registered text and did not require amendment. Full synthetic experiment and full regression verification remain assigned to Repair 002-B. S2 remains open.

## 2026-12-11 IR011-S2 Repair 002-B

Independent verification, traceability and final evidence complete; status REPAIR_002_B_READY_FOR_REVIEW. R1 (new independent verifier and corruption tests), R2 (181-unit AST-verified matrix: 160 CONFORMANT, 8 PARTIALLY_VERIFIED, 0 NONCONFORMANT, 1 UNVERIFIED, 12 deferred), R10 (test hardening) and R11 (reporting) are done. Final synthetic evidence is two invented fixtures with all 10,000 draws per estimable comparison, verified in a separate process. S2 remains open; the delta conformance audit and S3 are not authorized by this record. [Report](research/IR011-S2-sequential-decision-engine/repair-002-B/report.md)

## 2026-12-11 IR011-S2 delta audit 001 and final SM-16 verification

Delta audit deliverables published unchanged; SM-16 supplement added (invented 60-date PCMP5 fixture, production sensitivity path, independent recomputation, 8 tests). Recommended SM-16 disposition: CONFORMANT for the S2 synthetic implementation, subject to the stated limits. Status FINAL_S2_VERIFICATION_READY_FOR_REVIEW. Open non-blockers (SD-SCO-2, SM-19, VT-2, VT-5a, AF-12, 12 deferrals) are unchanged. S2 closure and S3 remain owner decisions and are not authorized by this record. [Report](research/IR011-S2-sequential-decision-engine/delta-audit-001/sm16-verification/report.md)

## 2026-12-11 IR011-S2 formal closure

IR011-S2 CLOSED by owner decision. Final dispositions 162 / 6 / 0 / 1 / 12 (181). SD-SCO-2, SM-19, VT-2, VT-5a, the 12 deferrals and the S4 completeness requirements remain open and binding. S3 prerequisites are recorded; S3 and any historical scoring are not authorized. [Closure record](research/IR011-S2-sequential-decision-engine/s2-closure-record.md)

## 2026-12-11 IR011-S3-A artifact inventory and structural preparation

Status S3_A_READY_FOR_REVIEW. Inventory of 12 artifacts, outcome-free access plan, compatibility assessment, integration plan, two unauthorized draft receipts, and owner decisions D1-D11 with blockers B1-B6. No artifact file or outcome record was opened. Main blocker B1: `J` and `m_h` are not stored and need earlier-date path values from an artifact that also holds protected outcomes. Real structural inspection, S3-B and census need separate owner authorization. [Preparation](research/IR011-S3-historical-support-census/preparation/README.md)

## 2026-12-11 IR011-S3-B1 outcome-free integration

Status S3_B1_READY_FOR_REVIEW. Broker, adapters, runner and receipt validation implemented and verified on invented fixtures only (49 tests, WSL isolation probe passed). SD-STA-1 amendment proposed for rational Q; P4U/P4A stay NOT_EVALUABLE. No real artifact, census or scoring. [S3-B1 report](research/IR011-S3-historical-support-census/s3-b1-implementation/README.md)

## 2026-12-11 IR011 Amendment 001 and S3-B1 bounded integration completion

Status S3_B1_AMENDED_READY_FOR_REVIEW. Amendment 001 registered first (core hash aa0a236a..., [amendment record](research/IR011-S1-protocol-preparation/amendment-001/amendment-record.md)): exact rational quantiles, derived normalized records, exact arithmetic. Bounded corrections F01 to F05 implemented and verified on invented fixtures (75 targeted tests, 48 S2 regression tests, WSL isolation probe). Historical execution stays disabled; no real artifact opened. [Amendment 001 and S3-B1 completion](research/IR011-S3-historical-support-census/s3-b1-amended/README.md)

## 2026-12-11 IR011-S3-B2 authorized structural inspection

Status S3_B2_READY_FOR_REVIEW. Final manifest 0d4634f5..., formal structural receipt 1d3a3e1d..., 148 dates, 24 clocks, all joins and lineage checks clean, 23 of 23 real-manifest isolation expectations met. Census and scoring remain unauthorized. [S3-B2 structural inspection](research/IR011-S3-historical-support-census/s3-b2-structural-inspection/README.md)

## 2026-12-11 IR011-S3-C outcome-free historical census

Status S3_C_READY_FOR_REVIEW. RUN-006 sealed 21,312 normalized records and 3,848 decisions over 148 dates; full-scope independent verification PASS; reports A to E produced; no scoring. Remaining S4 prerequisites: 100 percent registered traceability and independent inference-test completeness. [S3-C evidence](research/IR011-S3-historical-support-census/s3-c-historical-census/README.md)

## 2026-12-11 IR011-S3 closure and S4 readiness

Status S3_CLOSURE_READY_FOR_REVIEW. RUN-006 acceptance recommended; S3 remains open pending owner decisions on deviations and the authorization-time clarification. S4 is not authorized: traceability (80.84% code/test mapped) and independent inference (88.31%) are incomplete. See `research/IR011-S3-historical-support-census/s3-closure/` and `research/IR011-S4-readiness/`.

## 2026-12-11 IR011-S3 closed; S4 readiness completion

Status S3 CLOSED (owner decision; RUN-006, corrected coverage summary, confined verification and deviation dispositions accepted; authorization sequence S3-B2, S3-C, Supplements 2 and 3 confirmed; the recorded approval-time inversion is an administrative-record error; no time invented). S4 NOT authorized. S4 readiness: amended-core traceability matrix revision 2 over 191 units (181 S2 + 4 new + 6 amendment-record texts): 173 of 173 applicable units mapped to code and tests, 77 of 77 inference units independently verified, 12 legitimate deferrals preserved and not counted; the S4 completeness rule is still not satisfied because of one blocker, `SD-SCO-2` (outcome label-contract schema, needs owner grant G1: structural-only inspection of the outcome artifacts). Scoring manifest draft, stage A preflight, unauthorized receipt draft prepared; stage B not run. [Closure record](research/IR011-S3-historical-support-census/s3-closure/s3-closure-record.md), [S4 readiness](research/IR011-S4-readiness/README.md)

## 2026-12-11 IR011-S4 readiness for independent audit

Status S4_PRE_SCORING_READY_FOR_AUDIT. G1 granted by the owner and used for structural-only inspection of the 148 value records (registered and pushed before access; RUN-002 no findings, 782/782 entered keys joined); SD-SCO-2 resolved with the `s4_outcome_adapter` (real cells use `state`, the classifier reads `status`); matrix revision 3 has 0 completeness blockers; inventoried scoring manifest and unauthorized scoring receipt draft v5 prepared; receipt-gated S4 runner, S4 config, verifier EXPLORATORY profile and Stage B preflight (11/11 on the real sealed artifacts) complete. Scoring is not authorized and cannot run. Owner decisions pending: authorize scoring, REF guard basis. [Handoff](research/IR011-S4-readiness/final/README.md)

## 2026-12-12 IR011-S4 Repair 001 (Audit 001 A01-A08)

Status REPAIR_READY_FOR_INDEPENDENT_DELTA_AUDIT. One bounded repair package at implementation commit 9617625: single receipt-gated production launcher (caller-made authority removed), authenticated trusted expectations, manifest containment and producer-contract validation, atomic private-staging publication with a separate-process pinned verifier and completion seal, conditional breach diagnostics and population report, corrected labels, UNTIL_1545 diagnostic-only, pinned guard projection. Official Windows record 329 PASS / 0 FAIL / 1 SKIP over 15 modules plus Linux 31/31; matrix revision 4: 179/179 mapped with recorded passes, 77/77 independent rows, 0 blockers; production dry launch with 0 value reads; unauthorized receipt v6 refused. Owner D1-D3 recorded. Scoring remains disabled and unauthorized. [Handoff](research/IR011-S4-readiness/repair-001/README.md)

## 2026-12-12 IR011-S4 Final Execution Controls (delta audit 001)

Status FINAL_EXECUTION_CONTROLS_READY_FOR_AUDIT. Implementation commit `38cd2fd` on `strategy/iracs`: locked evaluator and read-only verifier under Landlock and seccomp on WSL2 ext4; `openat2` path resolution under pinned roots; trusted validation of matrix, preflight, G1 lineage and owner record before the run id is reserved; exact mandatory file set with independently cross-checked, re-authenticated seal; protected exports private; interruption and recovery proved on ext4; integrity-only UNTIL_1545 scope and full-grid hindsight scope prepared (nothing granted). Windows 363 PASS, Linux ext4 136 PASS, 0 failures. Matrix revision 5: 179/179 mapped, 77/77 inference rows, 0 blockers. Locked preflight PASS with 0 value reads; unauthorized receipt v7 refused. Scoring authorization withheld; switch off. [Handoff](research/IR011-S4-readiness/final-controls/README.md)


## 2026-12-12 IR011-S4 closure of FC-A1 to FC-A5

Status FC_A1_TO_A5_CODE_AND_EVIDENCE_CLOSED_DEPLOYMENT_OWNER_STEPS_PENDING. Implementation commit `fc768a5` on `strategy/iracs`: reviewed evidence inventory pinned in the launcher, deployment admission under a dedicated account, strict completion verification, supervised recovery, and the access boundary with explicit retention classes. Windows 393 PASS / 0 FAIL / 49 SKIP, Linux ext4 clean clone 191 PASS / 0 FAIL. Matrix revision 6: 179/179 mapped, 77/77 inference rows, 0 blockers. The audit probes now refuse every reproduced counterexample. Receipt v8 is unauthorized and refused. Owner steps pending: provision the account and fixed roots, stage authorized values, FIXED_ROOTS preflight, scoring authorization and activation. [Handoff](research/IR011-S4-readiness/final-controls/closure-001/README.md)

## 2026-12-12 IR011-S4 deployment provisioning and verification

Status DEPLOYMENT_PROVISIONED_AND_VERIFIED_EMPTY_INPUTS. The owner executed the approved `sudo APPLY=1` provisioning of the dedicated account `iracs-s4` (uid and gid 62411, `/usr/sbin/nologin`, locked password) and the fixed layout under `/srv/iracs-s4` on ext4 at baseline `4cf0847`; the deployed checkout equals the reviewed commit. The service-account self-test passed and the interactive-operator denial probe passed 23 of 23 with no failures; no ACL or extended attribute exists on any registered path; `inputs/run006` and `inputs/values` are empty. Historical outcome values were not provisioned, no scoring was enabled and no scientific implementation changed. Evidence and exact remaining steps are in `research/IR011-S4-readiness/final-controls/closure-001/deployment/deployment-results-20261212.md`. Next owner decision: run the outcome-free RUN-006 staging (`owner-stage-run006.sh`), then decide separately whether to authorize historical value provisioning.

## 2026-12-12 IR011-S4 outcome-free RUN-006 staging

Status RUN006_STAGED_AND_VERIFIED_VALUES_EMPTY. The owner staged exactly the 151 outcome-free RUN-006 files (379,006,034 bytes) into `/srv/iracs-s4/inputs/run006` and ran the independent root-side verification: every digest equals the plan, the pinned inventory and seal and the launcher pins; all files `root:iracs-s4` 0440, directories 0550, no link, ACL or extra file; the service self-test passed with run006 151 and values 0; `inputs/values` stayed empty. Deployment identity is now `bd886fdb…9b40`. Historical value provisioning is NOT authorized: the provisioning tool now needs an owner record bound to the plan, listing, source, destination, tool and exact operations; an unsigned draft is prepared and refused. No value was read or scored, no scoring enabled, no scientific change. Evidence: `research/IR011-S4-readiness/final-controls/closure-001/deployment/run006-staging-results-20261212.md`. Next owner decision: authorize or withhold historical value provisioning (`research/IR011-S4-readiness/final-controls/closure-001/deployment/value-provisioning-authorization-instructions.md`).

## 2026-12-12 IR011-S4 protected value provisioning preparation

Status VALUE_PROVISIONING_APPROVED_SUBJECT_TO_OWNER_EXECUTION_NOT_YET_EXECUTED. The owner accepted the RUN-006 staging evidence at `ba02441` and approved protected historical value provisioning only, subject to the owner's execution of the bound authorization record: exactly the 148 inventoried files (7,614,421 bytes), the registered source and destination, byte copying with length and sha256 verification and the registered ownership and permissions. The owner-side package is prepared and tested on invented data: a helper that makes the owner's record from the unchanged unsigned draft (owner identity and approval time supplied by the owner, 24-hour window), a staging script whose dry run exits 0 only with `authorized=true` and whose apply requires the report of a passed dry run for the same record, an independent verification script that binds the staged tree to the launcher's pinned value inventory and checks `SCORING_EXECUTION_ENABLED` is False, and the runbook. Nothing was run against `/srv/iracs-s4/inputs/values`, no value file was read, scoring stays disabled. Runbook: `research/IR011-S4-readiness/final-controls/closure-001/deployment/value-provisioning-owner-runbook.md`. Next: the owner executes the runbook; then the FIXED_ROOTS preflight instructions.

## 2026-12-12 IR011-S4 protected historical value provisioning

Status VALUES_PROVISIONED_AND_VERIFIED. The owner executed the bound authorization record (owner-supplied identity and approval time, 24-hour window, four fields changed from the unchanged draft) and provisioned exactly the 148 inventoried value files (7,614,421 bytes) into `/srv/iracs-s4/inputs/values`: dry run authorized=true, apply, then the independent verification: every length and sha256 equals the plan, the pinned value inventory equals the recomputed census inventory and the deployed scoring manifest, 448 of 448 directories, root:iracs-s4 0440/0550/0750, no link, ACL or extra file, service self-test passed, `SCORING_EXECUTION_ENABLED` False. Deployment identity is now `04e79d99…57df`. No value was parsed, classified or scored by the agent or the tooling; no scientific change. The FIXED_ROOTS preflight, receipt v9, matrix acceptance, scoring authorization and activation are not authorized. Evidence: `research/IR011-S4-readiness/final-controls/closure-001/deployment/values-provisioning-results-20261212.md`.

## 2026-12-12 IR011-S4 activation change 001 (implementation only)

Status IMPLEMENTATION_ACTIVATED_SCORING_NOT_AUTHORIZED. Owner approved Option A: the consolidated activation implementation and the matrix test-record refresh, as an implementation authorization only. Implementation commit `17e8e777a8d52746cd597f5a455d31f00573154a` (seven files, none scientific): `SCORING_EXECUTION_ENABLED` True; a real scoring-class validator in `s4_receipts` beside the unchanged launcher checks; `validate_preflight` accepts the activated build and keeps and strengthens the zero-outcome-read rule; the FIXED_ROOTS preflight is written create-only to the service home; the receipt builder writes only UNAUTHORIZED drafts (v9). Matrix r7 (`c95b21f3…c849`): 23 test records retaken on clean checkouts (win32 402 PASS, linux 200 PASS, 0 failures), 197 rows, 0 blockers, accepted by `validate_matrix` against the pinned inventory. 47 receipt defects and 10 owner-record defects refuse before any value read or run reservation (invented data), five mutation checks caught. The omission of a matrix real-artifact reference is consistent with the registered requirement (3 structural units carry evidence; the FIXED_ROOTS preflight is VT-4's later-stage obligation; citing it would be circular). No owner record, no authorized receipt, nothing run on the deployment, no value read. Results: `research/IR011-S4-readiness/activation-001/activation-results.md`; audit handoff: `research/IR011-S4-readiness/activation-001/audit-handoff.md`; owner commands (not executed): `research/IR011-S4-readiness/activation-001/owner-deployment-commands.md`. Next: the owner refreshes the deployed checkout and runs the final FIXED_ROOTS preflight (dry runs first); then the receipt and owner-authorization decisions.

## 2026-12-12 IR011-S4 activation final repair and execution closeout 001

Status CLOSEOUT_IMPLEMENTED_READY_FOR_FOCUSED_CLOSURE_AUDIT; scoring not authorized. Owner accepted the independent BLOCKED audit of activation change 001 (baseline `1f0a240`) and asked for AC-A1 to AC-A5 as one integrated closeout. Implementation commit `5770ceb`. AC-A1: matrix, preflight and owner record read once and the authenticated bytes are the bytes parsed and staged; owner record bound to one reviewed approval commit; shared operations lock across refresh, preflight, launch and recovery. AC-A2: registered run, zero-activity boundary, operator denial and deployment identity enforced on the preflight and by the producer; the S4-and-S5 wording of the production-path preflight corrected. AC-A3/AC-A4: fail-closed r2 refresh and preflight scripts with service-authority report transfer. AC-A5: authorized-receipt assembler and restricted service entry (bindings, assemble, launch) with an owner launch wrapper. Both audit probes reproduced before and refused after. Matrix r8 with 23 records retaken at the clean implementation commit (win32 and linux), 0 blockers. No owner record, authorized receipt, sudo, production launch or value read. Results and handoff: `research/IR011-S4-readiness/activation-001/closeout-001/README.md`; owner runbook: `research/IR011-S4-readiness/activation-001/closeout-001/owner-runbook.md`.

## 2026-12-12 IR011-S4 AC-A5 minimal execution binding repair

Status AC5_BINDING_REPAIRED_READY_FOR_TARGETED_VERIFICATION; scoring not authorized. The focused final acceptance audit (baseline `e982225`) accepted AC-A1 to AC-A4 and blocked AC-A5 on one finding: with the owner record naming the preflight publication commit F and added in its own approval commit A, assembly bound A into the receipt, the parent admitted it and the confined evaluator refused the record after the run id was reserved. Implementation commit `cc8d40c`: assembly takes the owner-approved commit from the authenticated record, both gates require the receipt to carry it, and the child gate and work order are named functions. Reproduced before and shown consistent after on an invented I/F/A Git history; regression `AC5ImplementationBinding` (4 tests); 23 records retaken (win32 430 PASS, linux 258 PASS); matrix r9, 0 blockers. No owner record, authorized receipt, sudo, launch or value read. Results and handoff: `research/IR011-S4-readiness/activation-001/closeout-001/ac-a5-repair-001/README.md`.

## 2026-12-13 IR011-S4 owner deployment: refresh to 620609c and FIXED_ROOTS preflight

Status DEPLOYED_AND_PREFLIGHT_PUBLISHED; scoring not authorized. Owner executed the r2 scripts: the deployed checkout was refreshed from `4cf0847` to `620609c` (implementation `cc8d40c`, same 92-file package; 16 invariants before, staged tree verified before the swap, live tree re-verified, service self-test PASS, previous tree kept) and the outcome-free FIXED_ROOTS preflight passed and was published (sha256 `e8f42c50...b13f9`: 0 values read or opened, run S4-RUN-001, operator denied for 4 roots, commit 620609c). Provisioning confirmed: 148 value files, 7,614,421 bytes. No owner record, receipt, launch or value read. Results: `research/IR011-S4-readiness/final-controls/closure-001/deployment/execution-20261212/README.md`.

## 2026-12-13 IR011-S4 final scoring authorization preparation

Status AWAITING_OWNER_SCORING_DECISION; scoring authorization WITHHELD. Owner refreshed the deployed checkout to the preflight publication commit F (`f9c92e8`, documents only, self-test PASS) and ran the restricted-entry `bindings` command: status OK, matrix r9 VALID, preflight VALID, G1 lineage VALID, owner record ABSENT. The saved report was verified against the published preflight (exactly the two expected differences) and re-derived from repository bytes at F (all recomputable bindings and pins equal; Linux package identity `a16f254d...` equal). An unsigned DRAFT owner record naming F and the other 27 bindings, the registered grant and field scope was prepared and validated offline with the launcher's own validator; it is not at the registered path. Owner instructions for approval commit A, refresh to A, receipt assembly and S4-RUN-001 are in `research/IR011-S4-readiness/activation-001/closeout-001/scoring-decision-001/README.md`. No owner record, receipt, launch or value read.

## 2026-12-13 IR011-S4 S4-RUN-001 result verification and scientific evaluation

Status RESULTS_READY_FOR_OWNER_SCIENTIFIC_REVIEW. The owner approved (commit A `f34f334`), refreshed, assembled and launched S4-RUN-001: completion seal `0f7c2010...4cb3`, status OK. The sealed run was verified from the owner's release of the five review-publishable files (22 of 22 independent checks PASS; the launcher's own post-run authentication did not run because the release script started it as root, which the launcher refuses, and is not part of the evidence). Registered verdicts, all EXPLORATORY - NOT CONFIRMED: PCMP1 INCONCLUSIVE (GUARD), PCMP2 INCONCLUSIVE (INSUFFICIENT_SUPPORT), PCMP3 INCONCLUSIVE (INSUFFICIENT_SUPPORT), PCMP4 INCONCLUSIVE (PRECISION), PCMP5 FAIL; block-10 sensitivity gives the same five verdicts; configuration robustness and DELAY5 NOT_ASSESSABLE. The evidence does not support the premise that risk-based sequential entry improves decision quality over fixed-clock entry; the protocol permits exploratory continuation, so whether to proceed is the owner's decision. No thresholds, estimators or verdict rules changed; no scoring, bootstrap or census rerun; no economic backtesting; no historical value record exported. Report: `research/IR011-S4-readiness/s4-run-001-evaluation/scientific-evaluation-report.md`.

## 2026-12-13 IR011-S4 closure and exploratory economic path

Status S4_SCIENTIFICALLY_CLOSED_CHECKS_PENDING; AWAITING_OWNER_APPROVAL_OF_ECONOMIC_BACKTEST_PLAN. Owner Option B. Registered S4 findings preserved unchanged ([closure](research/IR011-S4-readiness/s4-run-001-closure/s4-closure.md)). The service-account authentication and empty work-directory checks await the owner's run of the read-only script. The plan ([plan](research/IR012-IR014-economic-path/economic-backtest-plan.md)) assesses Track A reuse (pricer yes, engine no), data availability (no option quotes; model-priced only), and names blockers B1 to B4. IR012, IR013 and IR014 remain NOT AUTHORIZED.

## 2026-12-13 IR012-X specification and IR014-A implementation

Status IR012_X_READY_FOR_CALCULATION_REVIEW; IR014_A_IMPLEMENTED_AND_TESTED_NOT_EXECUTED. Owner accepted the plan and D1 to D5 and authorized the IR012-X specification, the IR014-A research implementation and its testing only ([specification](research/IR012X-economic-specification/specification.md), [implementation and test evidence](research/IR014A-economic-backtest/README.md)). The real historical backtest, IR013 (production Java) and IR014-B (parity) are not authorized. Next: one focused calculation-correctness review, then the owner's decision on execution. The two S4 closure checks remain pending the owner's run of the corrected script.

## 2026-12-13 IR014-A economic run

Status IR014_A_RUN_001_REPORTED (exploratory, model-priced). Corrections E1 to E5 implemented, tested (68 Python, 3 Java) and pushed before execution; one real run completed; [report](research/IR014A-economic-backtest/results-001/economic-report.md). Stopped. IR013, IR014-B and any further run need the owner's authorization. The two S4 closure checks remain pending the owner's sudo run.

## 2026-12-13 IR014-A RUN-001 diagnosis

Status IR014_A_RUN_001_DIAGNOSED (exploratory, model-priced). One read-only diagnosis of the RUN-001 artifacts; [report](research/IR014A-economic-backtest/diagnosis-001/diagnosis-report.md). Stopped for scientific review. IR013, IR014-B, any rerun, any new date and any follow-up hypothesis (H1 to H6) need the owner's authorization. The two S4 closure checks remain pending the owner's sudo run.

## 2026-12-13 IR014-A H2 conflict-wait study

Status IR014_A_H2_REPORTED (exploratory, model-priced); H5 data availability inspected, not executed. One run, [report](research/IR014A-H2-conflict-wait/report.md), [H5 note](research/IR014A-H2-conflict-wait/h5-data-availability.md). Stopped for scientific review. H5 execution, IR013, IR014-B, any rerun, any new date, any new policy and any merge to main need the owner's authorization. The two S4 closure checks remain pending the owner's sudo run.

## 2026-12-13 H2 closure and H5 limited screening

Status H2_CLOSED; IR014_A_H5_SCREENING_REPORTED (exploratory, model-priced, fixed-VIX screening). [H2 closure](research/IR014A-H2-conflict-wait/closure.md); [screening report](research/IR014A-H5-screening/report.md). Stopped for scientific review. H1, H3, H4, H6, IR013, IR014-B, any rerun, any new date, any new policy and any merge to main need the owner's authorization. The two S4 closure checks remain pending the owner's sudo run.

## 2026-12-13 Phase 1 closure and research standby

Status PHASE_1_EXPLORATORY_RESEARCH_CLOSED; IRACS ON RESEARCH STANDBY. [Phase 1 research handoff](research/PHASE1-handoff/research-handoff.md). H5: LIMITED SCREENING COMPLETED; INTRABAR EXECUTION RISK REMAINS UNRESOLVED ([closure](research/IR014A-H5-screening/closure.md)). IR012, IR013, IR014-B, IR015, S5 confirmation, H1, H3, H4, H6 and a finer-data H5 are not authorized; nothing is scheduled. No merge to main.

### Administrative outstanding work (separate from the research record)

The two S4 closure checks (published-run authentication as the service account, and an empty `/srv/iracs-s4/work`) remain pending the owner's sudo run of `~/s4-tools/owner-s4-closure-checks.sh` ([closure record](research/IR011-S4-readiness/s4-run-001-closure/s4-closure.md), section 4). They affect no scientific verdict.

### 2026-12-13 Administrative outstanding work: COMPLETED

Both S4 closure checks passed (owner-run, report archived at `research/IR011-S4-readiness/s4-run-001-evaluation/evidence/owner-reports/s4-closure-checks-001.txt`; [closure record](research/IR011-S4-readiness/s4-run-001-closure/s4-closure.md) section 6). No administrative item remains. IRACS remains on research standby; nothing else is authorized.
