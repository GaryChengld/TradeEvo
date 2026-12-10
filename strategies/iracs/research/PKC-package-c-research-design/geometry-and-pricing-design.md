# Package C — candidate geometry, pricing and staging

**PROPOSED — NOT IMPLEMENTED, NOT EXECUTED.** Applies IR003 (`IRACS-CONSTRUCTION-0.3`, `IRACS-VALUATION-0.3`) and IR004 L3 without change. No price was requested.

## 1. Candidate geometry (per date, clock, side)

PCS and CCS are independent candidates. SPX spot is the close of the bar completing T; VIX is the exact accepted row T (T−5 under DELAY5); exact observations only, no carry-forward. The existing Java pricer, its committed configuration (Black-Scholes, put skew, no call skew) and spread classes are used through a bridge; no Python port. Strike universe: multiples of 5, strictly out of the money, exact enumeration. Choose the strike whose short-leg unadjusted value is nearest 1.10 provided the grid brackets 1.10, ties farther out of the money, long leg 10 points further out. Early-close sessions: no candidate, date kept.

Geometry state (IR003 amendment 002 precedence) is one of VALID, INFEASIBLE (NOT_BRACKETED), UNKNOWN, INVALID, PRICING_ERROR with the stated reason. `ISD` = distance from spot to the short strike. Geometry validity, scenario feasibility, valuation support and outcome support remain four separate fields.

## 2. What the geometry census reports (no outcomes, no MAE)

Descriptive only; none of it selects a parameter.

- State and reason frequencies by side, clock, month, VIX band and period, against the 3,552 × 2 denominator.
- `ISD` distribution by clock, VIX and side; how the strike moves in through the day; the PCS vs CCS asymmetry from the skew assumption (reported, never used to compare sides' risk).
- Premium deviation from 1.10 and grid premium spacing (evidence for the open T11, not a choice).
- Raw net credit `r` distribution and the structural flags from valuation amendment 001, kept as four separate things: target structurally impossible (`r` below 0.1083 Baseline or 0.2708 Conservative), stop already met at an unchanged value (`0.025 < r ≤ 0.075` Baseline; `0.0625 < r ≤ 0.375` Conservative), simulated stop event, market adverse movement. Evidence for T10; no minimum credit is introduced.
- Share of candidates whose limits `a_h·ISD` are small enough that any realistic move breaches, or so large that none does (computed from `ISD` alone, outcome-free). This shows how informative a fixed limit vector can be before outcomes are seen.
- Sensitivity of `ISD` to VIX availability (PRIMARY vs DELAY5).

Package C geometry acceptance is technical (parity, completeness, determinism) and descriptive; it makes no performance claim.

## 3. Pricer dependence and isolation

| Item | Rule |
|---|---|
| Inputs | current SPX and VIX only; pricing role has no value ledger, no outcome, no future bar |
| Output | geometry record sealed with the DECIDE receipt for that date, before OPEN |
| Parity | Python control and the Java bridge agree exactly on strike choice, state, reason and exact-decimal `ISD` over synthetic fixtures (bracketing, ties, empty universe, boundary normalization, early close, missing VIX) |
| Disclosure | pricer calibrated on November quotes inside the research period; Baseline primary, Conservative stress for credit flags only |
| ADR/NSLR arithmetic | exact decimal cross-multiplication, inclusive, as IR006 amendment 002; displayed ratios are diagnostics |
| Reuse | IR010 sealed ledgers read-only, Package A/B role isolation and writers, IR004 L3 schema, IR006 contracts. No redesign of matching or estimator |

## 4. Staged plan (each stage needs separate owner authorization)

| Stage | Content | Historical data touched |
|---|---|---|
| C-S0 | Accept this design | none |
| C-S1 | Java pricing bridge, selector, geometry writer and ADR/NSLR evaluator, synthetic verification, independent reproduction, Python/Java parity | none |
| C-S2 | Geometry census (§2) on the 148 dates with PRIMARY and DELAY5 inputs; outcome-free; owner review of support and informativeness | SPX/VIX at T only, through the pricing role |
| C-S3 | Freeze of [validation design](validation-design.md) hashes and owner authorization of one frozen run | none |
| C-S4 | One historical validation run reading sealed IR010 selections and value ledgers plus sealed geometry; report | sealed ledgers, outcomes under the evaluation role |

Implementation blockers: Java bridge and selector, ADR/NSLR evaluator, geometry writer, fixtures, parity harness, exact-decimal envelope for pricing outputs, owner approval of D-C1 to D-C11.

## 5. Not decided here

Direction selection, admission gate and threshold, minimum credit, premium deviation, hold beyond 120 minutes, lifecycle and economics (IR011–IR014). Package C results, whatever they are, approve no production model and no strategy rule.
