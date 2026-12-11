# IR011-S0 evidence register

Aggregate sealed figures are quoted from the accepted reports and were not recomputed. No raw data, outcome tape or sealed artifact was opened for this design.

## A. Inherited limitations

| ID | Limitation | Source | Design consequence |
|---|---|---|---|
| L1 | Package C combined inference is NONCONFORMANT to Amendment 002 (shared union-date bootstrap executed; independent side streams frozen). Verdicts are preserved but combined inference is uncertified. | C-S4 conformance review; owner closure | IR011 does not cite PC1 PASS as confirmed. New protocol must register its own resampling (validation design section 4, 10). |
| L2 | DELAY5 and Package C configuration robustness are NOT_ASSESSABLE. Within-PRIMARY labels are not cross-configuration robustness. | Amendment 003; closure | No robustness claim in IR011 unless a new robustness assessment is separately registered. |
| L3 | The 76-date PRIMARY G4/G5 population (52 July-September, 24 October-November) is an **outcome-conditioned validation population**, not a measure of policy availability. April-June has zero estimator support (pool under 60 dates). | C-S4 report; IR009-S01 | Actual policy support is established in S3 from causal input availability. Full-calendar, supported and common populations are reported separately. |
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
| S1 | Owner decisions in [owner-decisions.md](owner-decisions.md) recorded. | Registered protocol, variant registry, traceability matrix design. Registration precedes any authorized outcome access. |
| S2 | Registered protocol hash. | Synthetic tests: causal truncation, one-trade invariant, side independence, evolution descriptors, state-taxonomy completeness, reference resampler parity. |
| S3 | S2 closed; owner receipt naming forecast/geometry artifact identities and forbidding outcome artifacts. | Outcome-free census of actual policy support from causal input availability; same-clock conflict frequency; transition feasibility; **real-artifact read-only production preflight** that stops before outcome scoring. |
| S4 | S3 closed; registered exploratory variant list; fresh real-artifact preflight for the outcome-reading path; receipt binding protocol hash and stream identities. | Exploratory report with all variants, including failures; EXPLORATORY label. |
| S5 | S4 closed or independent of it; policies frozen; future untouched sessions accrued; preflight passed; pre-execution conformance review accepted. | Sealed confirmation report with separate-process verification. |
| S6 | S4 closed; S5 closed or declared unavailable. | Closure; explicit statement of what is exploratory and what is confirmed; IR012 hand-off. |

## C. Evidence tiers

| Tier | Meaning | Allowed claims |
|---|---|---|
| DESCRIPTIVE | Outcome-free census (S3). | Availability, support, admissibility rates, transition feasibility. No claim about risk reduction. |
| EXPLORATORY | Outcomes on already-exposed dates (S4), any tuning. | Hypothesis generation and ranking of ideas; intervals descriptive; no PASS/FAIL claim. |
| CONFIRMATORY | Frozen policy on future untouched sessions accrued after policy freeze (S5). | PASS/FAIL/INCONCLUSIVE on registered primary comparisons only, with multiplicity control. |

Confirmatory source (owner direction): future untouched sessions after policy freeze are preferred. The existing 148-date calendar remains exploratory. Whether post-2026-11-24 sealed sessions are untouched and eligible is a residual question under D-S1; their count was not determined here. If no confirmatory sample exists, IR012-IR014 exploratory development is not blocked, but its outputs are labelled EXPLORATORY - NOT CONFIRMED and exploratory closure never implies confirmatory success or production readiness.

## D. Blockers and open risks

| ID | Item | Type |
|---|---|---|
| B1 | Confirmatory sample not yet available; future sessions must accrue after policy freeze. Does not block exploratory IR012-IR014 development, but blocks any confirmation claim. | Time-dependent limit |
| B2 | PCS support (13 false-event dates) may prevent PCS inference at any practical sample size in the current window. | Scientific limitation |
| B3 | Economic viability is untested: the risk-first policies cannot show a profitable trade. | Scope boundary (IR012) |
| B4 | Multiplicity: the policy variant space is large relative to 76 supported dates. | Statistical risk; controlled by variant cap |
| B5 | Evolution descriptors (P4) need earlier clocks; early clocks and unsupported stretches may leave them unavailable. P5/P6 transition estimates would face the same issue. | Feasibility, tested in S3 |
| B7 | Package C compatibility failures arose only against real artifacts. | Mitigated by the real-artifact read-only preflight before scoring authorization |
| B6 | Track B preservation (62 uncommitted files) is separate and unresolved. | Outside IR011 |
