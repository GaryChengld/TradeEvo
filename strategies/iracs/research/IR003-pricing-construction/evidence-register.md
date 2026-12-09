# IR003 evidence register

Audit date 2026-12-08. File references and identities are in the [pricer inventory](pricer-inventory.md).
Status: VSF verified source fact, RHE reported historical evidence, DA design assumption or proposal, INF inference
from source, UNK unknown.

| ID | Finding | Source | Status | Limitations | Relevance |
|---|---|---|---|---|---|
| H01 | The simulator is `com.tradeevo.pricing`, default model `black-scholes`; unchanged since `e3d817e` | `PricingModels.java`, config, `git diff` | VSF | | Question 1 |
| H02 | A single option can be valued publicly; the empirical model cannot value a single leg | `ZeroDteOptionPricer.java:30`; `EmpiricalSpreadPricer.java:37` | VSF | | Target premium |
| H03 | No existing selector targets short-leg premium: V3 uses delta; E023, PCV1, PCV2 use net credit | `StrikeSelector.java`; `pcv2.json`; `practical_selection.py` | VSF | Searched Java strategies, Track A and Track B selection code | New selector needed |
| H04 | Time basis `minutesLeft / (252 × 390)` to 16:00; rate and dividend 0; before the open as at the open; at expiry intrinsic | `ZeroDteTime.java`, config | VSF | No per-date early-close override was found in the V3 strategy, although the design note describes one | Inputs, P8 |
| H05 | Volatility: `VIX/100 × clamp(0.42 × VIX/20, 0.35, 1.0) × time term × skew`; put skew 0.23, call skew 0 | `ZeroDteOptionPricer.java:51-77`, config | VSF | | ADR asymmetry |
| H06 | Calibration used 14 days of delayed quotes, 2026-11-02 to 11-19, VIX 17.7–28.5; the multiplier sits at its floor below VIX 16.7 and is extrapolated above 30 | Simulator design note 2026-10-18 | RHE | Not re-verified | Accuracy; calibration lies inside the 148 days |
| H07 | Out of sample, 32% of option prices and 48% of spread prices were within ±20%; large down days underpriced | Same | RHE | Small quote sample | Premium and credit uncertainty |
| H08 | On the owner's real April–July trades the model price was about 1.7× the fill (D003, SUSPECTED) | Strategy README, research index | RHE | No longer computed | Premium meaning |
| H09 | D011 CONFIRMED: with identical entries, modeled net P&L changes sign across the E004 pricing grid | Track A A006 | RHE | V3 entries | Economics not identifiable |
| H10 | E023 closed, NOT ADOPTED | E023 closing report | RHE | Concerns V3-scored entries with net-credit selection | No inheritance |
| H11 | PCV2 targets adjusted net credit 1.10; policy 70% target, strict >100% stop, 15:00 deadline | `pcv2.json`, `practical_valuation.py`, `policy.py` | VSF | | Archive reuse |
| H12 | PCV2 construction found 3,280 pricing-supported marks per side of 3,552; 272 unavailable | MR019-S01 report | RHE | Track B inputs | ADR-supported population |
| H13 | A ±0.10 band on **net** credit left supported marks without a strike (Put 86.19%, Call 72.20% feasible) | MR019-S01 report | RHE | Net credit, not short premium | P2 |
| H14 | Complete close paths to the 15:00 cutoff: 1,588 of 5,195 positions; main causes include absent VIX and unknown gaps | MR027, MR035, MR037 | RHE | | Valuation completeness |
| H15 | Between 96.4% and 99.7% of modeled stops had no observed short-strike touch | MR025 | RHE | PCV2 geometry | ADR is not stop risk |
| H16 | Gross stop overshoot per stop: median about $16–$24, p95 about $82–$107 | MR025 | RHE | PCV2 geometry | Stop is not a cap |
| H17 | Lower Conservative credit explained about two thirds of the extra stop margin on common marks; both components mattered | MR025, MR026 | RHE | Truncated support | Scenario choice |
| H18 | Track B marks are at T + 10 s, so its 15:45 deadline would use the 15:40 observation | `phase1/data.py`, `morning/replay.py:18-20` | INF | The 15:45 case was never run | P6 |
| H19 | Java exit holds when SPX or VIX is unusable and may settle at 16:00 | `Evaluator.java` `exit`; `BacktestReplay.java` | VSF | | Mandatory exit |
| H20 | Track B obtains leg values from the unmodified Java classes through a batch bridge | `phase1/pricing.py` | VSF | Not on `main` | O7, P10 |
| H21 | The strike-grid archive records spread values only | `practical_selection.py` `grid_audit` | VSF | Data file not opened | Archive reuse |
| H22 | Conservative adjustment can trigger the stop with no market move at small credits | Formulas in `phase-01.json`, `policy.py` | INF | Algebra only | P5 |
| H23 | Neither monotonicity of single-leg value in strike nor listed 5-point strike availability was established | Tests read by name only | UNK | | Universe search |
| H24 | No test was run | — | VSF | | Verification |
