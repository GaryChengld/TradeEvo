# IR003 report: Option Pricing and Spread Construction Audit

Date 2026-12-08. Evidence `[Hnn]` is in the [register](evidence-register.md). All contracts are **PROPOSED — NOT
FROZEN**. No price was calculated or requested.

## A. Executive summary

| Area | Assessment |
|---|---|
| Existing pricer compatibility | **CONDITIONAL**: the pricer needs no change; selection, input rules and exit conventions must be decided and written |
| 1.10 short-leg premium | **CONDITIONAL**: single-leg valuation exists [H02]; no selector exists [H03] |
| Width 10 | supported |
| Independent PCS/CCS | supported |
| Net entry credit | supported |
| ADR integration | **CONDITIONAL**: geometry is easy; ADR exists only where construction succeeds and depends on the pricer |
| Fixed exit rules | **CONDITIONAL**: thresholds exist; the 15:45 guarantee does not when data is missing |
| Archive reuse | infrastructure only; no exact reuse |

Findings that matter most:

1. **PCV2 is not IRACS.** It targets 1.10 net credit, IRACS a 1.10 short option. IRACS net credit will be below 1.10
   and its positions differ [H11].
2. **ADR inherits the pricing model.** The strike, and so the denominator, comes from model volatility with put skew
   but no call skew, calibrated on November quotes that lie inside the research period [H05, H06].
3. **Conservative pricing may dominate stops at small credits** [H22].
4. **Model accuracy is limited and P&L is not identifiable without real marks** [H07–H09].

## B. Source inventory

See the [pricer inventory](pricer-inventory.md), which separates pricing infrastructure, strike selection,
construction and exit policy.

## C. Existing pricer architecture

`config/pricing-models.json` → `PricingModels` → `ZeroDteOptionPricer` (one option) → `BlackScholesSpreadPricer`
(difference, clamped to [0, width]). It is deterministic, public and independent of any strategy [H01, H02]. The
alternative empirical model prices spreads only and cannot support a short-leg target. **IRACS should use the
Black-Scholes model with the committed parameters, unchanged.**

## D. Pricing input requirements

| Input | Unit | Kind | Historical availability | Missing or invalid |
|---|---|---|---|---|
| SPX spot | index points | observation | bar close; capture time not recorded | UNKNOWN |
| VIX | index points | observation used as volatility proxy | arrival time **not demonstrable** (D1 assumption); absent at 272 of 3,552 morning marks [H12] | UNKNOWN; no substitution |
| Strike | points, 5 grid | choice | listed availability not verified [H23] | |
| Option type | PUT / CALL | choice | | |
| Time | exchange local time | derived | | before open priced as open; after expiry intrinsic [H04] |
| Expiry | 16:00 | calendar assumption | | early close must be set per date |
| Time basis | 252 days × 390 minutes | fixed assumption | | |
| Rate, dividend | 0 | fixed assumption | | |
| Volatility parameters | config | calibrated assumption [H06] | calibrated on later dates than most of the period | |
| Scenario factors, slippage, fees | config | scenario assumption | no real fills behind them | |

The pricer checks only positivity and finiteness. VIX range and step checks, staleness and missingness belong to the
reader. Staleness is not allowed by the proposal: exact observations only.

## E. Short-leg premium target compatibility

The short-leg premium is the value of one option. The net credit is that value minus the long option's value. They
are different numbers and the code already computes them in that order. Supported without modifying the pricer by
valuing single options across strikes [H02, H20]. What does not exist: the selector, a convention for "premium"
(unadjusted or adjusted) and a tolerance.

## F. Strike selection and rounding

| Convention | V3 | E023 / PCV2 | Proposed for IRACS |
|---|---|---|---|
| Target | delta ≤ 0.10 | net credit 1.10 | short-leg value 1.10 |
| Grid | 5 | 5 | 5 |
| Eligibility | out of the money | strictly OTM, to 500 points past the anchor | same as E023/PCV2 |
| Tolerance | none | band [1.00, 1.20] | target bracketed, no numeric band (P2) |
| Choice | first meeting delta | closest, then farther OTM | closest, then farther OTM |
| Rounding | grid walk | grid enumeration | enumeration; the premium is not rounded to ticks |

**Why no numeric band is proposed.** A short option near 1.10 changes by a large fraction from one 5-point strike to
the next, so a narrow band can easily hold no strike; on net credit a ±0.10 band already left many marks empty
[H13]. How often is not known for short premiums and was not evaluated. "Nearest, provided the grid brackets the
target" has no tunable number and keeps the deviation visible. Its cost: the accepted premium can be some way from
1.10. A fixed band is the alternative; choosing it needs no P&L either.

## G. PCS / CCS construction

See the [construction contract](proposed-construction-contract.md). Both sides are independent: each uses the same
spot, VIX and time with its own option type, and the existing code already evaluates both at each clock.

## H. Construction failure behavior

Five states, VALID, INFEASIBLE, UNKNOWN, INVALID, PRICING_ERROR, defined in the contract with the E023 reason codes
as analogues. Two traps in the existing code: the spread pricer **clamps** impossible values, and a time at or after
expiry silently returns intrinsic. The contract checks both itself. One side may fail while the other is valid.

## I. Net credit calculation

`rawNetCredit = shortLegPremium − longLegPremium`; scenario credit = `raw × entryFactor − slippage`. No minimum
credit is introduced. Because the long option 10 points further out can be worth a sizeable part of 1.10, credits may
be well below 1.10 and vary by side, time and VIX. The values were not calculated. Fixed slippage and fees weigh more
on small credits, and both thresholds scale with the credit.

## J. ADR integration

`ISD = spot − shortStrike` (PCS) or `shortStrike − spot` (CCS), positive by the strictly-OTM rule.
`ADR_h = adverseMovement_h / ISD`.

- Before entry, each clock has its own candidate and its own ISD. After entry, the entry ISD is kept. Remaining
  distance never replaces it.
- ADR is not loss percentage, stop probability, delta or win probability. Most modeled stops happened without a
  strike touch, so ADR below 1 does not mean no stop [H15].
- **Support:** point excursions exist on the 148 sessions; ADR exists only where construction is VALID, which needs
  VIX at T. Keep point labels and ADR labels as separate layers (at most 3,280 of 3,552 marks per side priced in the
  reported PCV2 work [H12]).
- **Model dependence:** a different pricer or parameter set changes ISD, ADR, NSLR and any threshold. Pricer identity
  must be part of every ADR label's identity.
- **Asymmetry:** put skew without call skew puts the two sides at different distances for the same premium by
  construction [H05]. PCS and CCS ADR are not symmetric measures of market risk.
- **Hindsight:** November calibration quotes are later than April–October decisions [H06]. Walk-forward work (IR007)
  must disclose that the denominator is not point-in-time.
- **Existing outputs:** the Java `Trade` record and decisions hold strikes, spot, VIX and spread price, not leg
  premiums or ISD. The minimum record is in the contract; MR035's position schema is a close starting point.

## K. Fixed exit rule compatibility

See the [valuation contract](proposed-valuation-contract.md).

| Topic | Existing behavior |
|---|---|
| Frequency | every 5 minutes |
| Basis | close marks; Track B also flags same-interval target and stop |
| Entry bar | first exit test at T + 5 |
| Priority | Java: past deadline, stop, target, close rules, time. Track B: deadline, ambiguity, stop, target |
| Ambiguity | unrecoverable ordering; Track B leaves such cases unresolved at the worse debit |
| Missing mark | Java holds; Track B unresolved |
| Exit price | the observed mark plus scenario adjustment |
| Overshoot | real and material [H16]; loss is not capped at 100% of credit |
| Deadline | Java: 15:45 mark; Track B convention would give 15:40 [H18]; missing data breaks the Java guarantee [H19] |
| Costs | see scenarios; gross and net both available |

## L. Historical archive reusability

See the [matrix](archive-reusability-matrix.md). Raw spread values: CONDITIONAL REUSE in a narrow identical-geometry
case, to 15:00. Constructions, grid quotes, adjusted values, lifecycles: NOT COMPATIBLE. Schemas, writer and bridge:
INFRASTRUCTURE ONLY.

## M. Pricing scenario limitations

Baseline and Conservative differ in factors (1.0/1.0 against 0.8/1.2), slippage (0.025 against 0.05 per spread
execution) and round-trip fee ($2 against $4). Neither is a market price.

| Uncertainty affects | How |
|---|---|
| Strike selection and ISD | a wrong premium level moves the strike |
| ADR | through ISD |
| Net credit | both legs |
| Target and stop levels | proportional to credit |
| Stop trigger | depends on mark error relative to entry error [H09, H17] |
| Expectancy | sign can flip across plausible pricing [H09] |

Prior verdicts are unchanged: E004 accepted (D011 confirmed), E023 not adopted, MR027 stopped at its support gate,
MR038 did not advance.

## N. Implementation blockers

None for IR004. Before IR013: a short-premium selector, an IRACS reader with exact observations, leg-level access in
the Java wiring, scenario support able to express the chosen convention, and a defined behavior for an unpriceable
deadline. Before economic claims: real quotes, which are not available (D016 on hold in Track A).

## O. Design decisions required

| ID | Question | Recommendation | Needed by |
|---|---|---|---|
| P1 | Is the 1.10 target the unadjusted model value of the short option? | Yes | IR004 |
| P2 | Acceptance: bracketed nearest, or a fixed band such as ±0.10, or nearest with no condition? | Bracketed nearest | IR004 |
| P3 | Universe and tie-break: 5-point strictly OTM grid to the existing outer bound; farther OTM wins ties | Adopt | IR004 |
| P4 | Pricing time T, or T + 10 s as in Track B? | T, consistent with D1 | IR004 |
| P5 | Which scenarios does IRACS report? Is the Conservative property acceptable? | Track B Baseline and Conservative, Baseline primary, and report the property | IR006, IR012 |
| P6 | Deadline mark: bar completing 15:45, or 15:40 | 15:45, with the 5-minute delay sensitivity | IR012 |
| P7 | Outcome and production action when the deadline cannot be priced | research UNRESOLVED with bounds; production decided at IR011/IR012 | IR011 |
| P8 | Early-close days | set expiry per date or refuse the day (none in the 148) | IR012 |
| P9 | Accept the non-point-in-time pricer calibration for research labels? | Accept and disclose; never recalibrate silently | IR007 |
| P10 | Python research prices through the Java classes rather than a port | Yes | IR008 |

Also still open: D4, O8, A1 (intermediate bars for displacement) and confirmation of IRD032.

## P. Recommendations for IR004

1. Separate three label layers: underlying point excursion (all supported marks), ADR (needs a VALID construction),
   and option-valuation outcomes (needs valuation paths). Never drop dates from the first for gaps in the others.
2. Carry construction state and reason on every mark and side.
3. Key ADR labels by pricer revision, config hash and construction contract version.
4. Keep causal construction fields apart from future excursion fields.
5. Use signed point excursions through 15, 30, 60 and 120 minutes, with 15:45 as a diagnostic; MR028 stops at 15:00.
6. Define fixtures that Python and Java can both read (O7).
