# IR011-S0 evidence register

Aggregate sealed figures are quoted from the accepted reports and were not recomputed. No raw data, outcome tape or sealed artifact was opened for this design.

## A. Inherited limitations

| ID | Limitation | Source | Design consequence |
|---|---|---|---|
| L1 | Package C combined inference is NONCONFORMANT to Amendment 002 (shared union-date bootstrap executed; independent side streams frozen). Verdicts are preserved but combined inference is uncertified. | C-S4 conformance review; owner closure | IR011 does not cite PC1 PASS as confirmed. New protocol must register its own resampling (validation design section 4, 10). |
| L2 | DELAY5 and Package C configuration robustness are NOT_ASSESSABLE. Within-PRIMARY labels are not cross-configuration robustness. | Amendment 003; closure | No robustness claim in IR011 unless a new robustness assessment is separately registered. |
| L3 | PRIMARY support: 76 dates in the common G4/G5 population (52 July-September, 24 October-November); April-June has zero support (pool under 60 dates). | C-S4 report; IR009-S01 | Full-calendar and supported populations must both be reported; policy has no trade capability in unsupported periods. |
| L4 | PCS NSLR false-event support is 13 dates, below the floor of 15; CCS has 28. PC3 and PC4 INCONCLUSIVE. | C-S4 report | NSLR increment (Q7) is likely underpowered for PCS. |
| L5 | PCS R0 NSLR AUC 0.375 (INCONCLUSIVE, event-support floor); CCS R0 AUC 0.582 (DISCRIMINATION_SUPPORTED). PCS REF-ALL AUC 0.599 supported. Paired AUC differences are descriptive with no interval. | Conformance review | PCS/CCS differences are exploratory; no side-specific trading rule. |
| L6 | NSLR forecasts are concentrated at or above 0.85 for every side/model, with substantial mass at or above 0.95. | Conformance review | Limited dynamic range for NSLR thresholds; high chance that NSLR predicates are either nearly always or rarely satisfied. Examine only in outcome-free S3. |
| L7 | PC1 (ADR vs REF) PASS and PC2 (ADR vs REF-ALL) INCONCLUSIVE, both with the NONCONFORMANT combined inference; R0 gains over REF-ALL are not established. | C-S4 report | R0 may be the leading candidate but REF-ALL is a live comparator and plug-in. |
| L8 | Outcomes for the 148-date calendar have been seen (IR010, IR010-D02, C-S4). | Task records | The existing calendar cannot be confirmatory for policies informed by those results (tier rules below). |
| L9 | Horizons: ADR/NSLR cover 15, 30, 60, 120 minutes; UNTIL_1545 is diagnostic only, 15:45 not covered. | IR004, IR006; C-S4 | Risk statements refer to 120-minute exposure; later holding behaviour is IR012+. |
| L10 | Put skew in the pricer, no call skew: ADR and NSLR are not comparable across sides. | Package C specification | Direction rules cannot rank sides by ADR/NSLR level. |
| L11 | Geometry (1.10 short-leg target, width 10) PROPOSED; credit economics, minimum credit and premium deviation belong to IR011/IR012 and are not evidenced. | IR003; Package C | IR011-S0 evaluates risk-first policies only; economic viability is not tested. |
| L12 | Package C was executed in native Windows Standard Research Mode, without OS-enforced filesystem isolation. | IRD136 | Later stages state their isolation mode and carry the same acceptance. |
| L13 | R1 and R2 are not redesigned and have only limited support in earlier evidence. | IR010 | Out of scope by default. |

## B. Evidence requirements per stage

| Stage | Required evidence before authorization | Evidence produced |
|---|---|---|
| S1 | Owner decisions D-S1 to D-S16 recorded. | Frozen protocol, variant registry, traceability matrix design. |
| S2 | Frozen protocol hash. | Synthetic tests: causal truncation, one-trade invariant, side independence, state-taxonomy completeness, reference resampler parity. |
| S3 | S2 closed; owner receipt naming forecast/geometry artifact identities and forbidding outcome artifacts. | Outcome-free census: admissibility and availability, transition feasibility, support per population. Decision on whether P4/P5 are feasible. |
| S4 | S3 closed; frozen exploratory variant list; receipt binding protocol hash and stream identities. | Exploratory report with all variants, including failures. |
| S5 | S4 closed; confirmatory dates defined (D-S1); frozen single policy per primary comparison; pre-execution conformance review accepted. | Sealed confirmatory report, independent separate-process verification. |
| S6 | S5 closed or declared not feasible. | Closure and IR012 hand-off. |

## C. Evidence tiers

| Tier | Meaning | Allowed claims |
|---|---|---|
| DESCRIPTIVE | Outcome-free census (S3). | Availability, support, admissibility rates, transition feasibility. No claim about risk reduction. |
| EXPLORATORY | Outcomes on already-exposed dates (S4), any tuning. | Hypothesis generation and ranking of ideas; intervals descriptive; no PASS/FAIL claim. |
| CONFIRMATORY | Frozen policy on dates not used for any IR011 design choice (S5). | PASS/FAIL/INCONCLUSIVE on registered primary comparisons only, with multiplicity control. |

Candidate confirmatory sources (D-S1): (a) post-2026-11-24 sessions through 2026-12-07, recorded earlier as sealed; the session count was not determined here and is expected to be small; (b) future sessions accumulated after policy freeze; (c) none, in which case IR011 stays exploratory and the conclusion says so. The existing 148-date calendar is not confirmatory.

## D. Blockers and open risks

| ID | Item | Type |
|---|---|---|
| B1 | No agreed confirmatory sample; the sealed post-2026-11-24 data may be too small for any primary comparison floor. | Owner decision, possible hard limit |
| B2 | PCS support (13 false-event dates) may prevent PCS inference at any practical sample size in the current window. | Scientific limitation |
| B3 | Economic viability is untested: the risk-first policies cannot show a profitable trade. | Scope boundary (IR012) |
| B4 | Multiplicity: the policy variant space is large relative to 76 supported dates. | Statistical risk; controlled by variant cap |
| B5 | Prior-session transition estimation for P4/P5 may lack data in early dates (expanding history). | Feasibility, tested in S3 |
| B6 | Track B preservation (62 uncommitted files) is separate and unresolved. | Outside IR011 |
