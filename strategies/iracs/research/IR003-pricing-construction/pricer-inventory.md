# IR003 pricer inventory

Source facts, read on 2026-12-08. Nothing was run.

## Identities

| Item | Identity |
|---|---|
| Java sources | `main` `d5fd5f1`; `tradeevo-app/src/main/java/com/tradeevo/pricing/` |
| Pricer revision used by Track B | `e3d817e652adf6fd55bff1ca8b357188e6ae7c1c`. `git diff` from it to `HEAD` over the pricing package and config is empty |
| `config/pricing-models.json` | committed bytes SHA-256 `932458277ec0ab178bdc57680235cbc46d5dcce2e34372d643bf443cfe3815ce` (the value in Track A records). The Windows checkout with CRLF hashes to `bcc3033b…`; use the committed hash |
| Python | branch `track-b/initialize-market-research` `ce3e642`; paths below `market-research/strategies/odte-spx-credit-spread/` |

## A. Pricing infrastructure

| Component | Reference | Inputs → output | Assumptions | Missing / invalid input | Tests | Strategy dependency |
|---|---|---|---|---|---|---|
| `ZeroDteOptionPricer.price` / `delta` | `ZeroDteOptionPricer.java:30-49` | spot, strike, VIX, time, CALL/PUT → **one option's** value or delta | Black-Scholes "plan B": VIX × clamped VIX-scaled multiplier × time term × put skew | throws `IllegalArgumentException` for non-positive or non-finite spot, strike, VIX | `ZeroDteOptionPricerTest` | none |
| `BlackScholes` | `BlackScholes.java:16-72` | European formula | rate, dividend; intrinsic at expiry; clamped to no-arbitrage bounds | throws | `BlackScholesTest` | none |
| `ZeroDteTime` | `ZeroDteTime.java:29-39` | time → years | `minutesLeft / (252 × 390)`; before 09:30 prices like the open; at or after expiry 0 | null throws | `ZeroDteTimeTest`, `ExpiryTest` | none |
| `BlackScholesSpreadPricer` | `BlackScholesSpreadPricer.java:15-21` | spread value = short leg − long leg, **clamped to [0, width]** | each leg has its own volatility | `Inputs.requireSpread` also checks strike order | `BlackScholesSpreadPricerTest`, `SpreadBoundsTest`, `MoneynessTest` | none |
| `EmpiricalSpreadPricer` | `EmpiricalSpreadPricer.java:37-60` | **spread-level formula only** | linear in width | throws | `EmpiricalSpreadPricerTest` | none. Has no single-leg value |
| `PricingModels`, `SpreadPricers` | `PricingModels.java:224`, `SpreadPricers.java:54` | config → pricer; `defaultModel` black-scholes | every parameter must be in the file | invalid file is an error | `PricingModelsTest`, `SpreadPricersTest` | none |
| `SpreadPriceProbe` / `price-spreads` CLI | `odtespx/SpreadPriceProbe.java` | given strikes → spread price; refuses dates after `--to` | uses V3 market view, up to 10 minutes back | reason codes | `SpreadPriceProbeTest` | V3 reader; spread value only |
| Track B `Calculator` + `PricingBridge` | `src/opportunities/phase1/pricing.py`, `PricingBridge.java` | batch of (time, spot, VIX, strike, side, IV factor) → **leg** values | compiles the committed, unmodified Java classes and verifies their hashes | rejects non-finite or negative output | `test_phase1.py` | Python research harness, not on `main` |

The public single-leg method is what makes a short-leg premium target possible without changing the pricer.
`SpreadPricers.create` hands a strategy only `SpreadPricer` and `OptionDeltas`; a leg value needs a
`ZeroDteOptionPricer` built from `PricingModels.timeParams()` and `blackScholesParams()`.

## B. Strike-selection policy (not infrastructure)

| Policy | Reference | Target | Search and ties | Note |
|---|---|---|---|---|
| V3 DELTA | `odtespx/StrikeSelector.java` `selectDelta` | short delta ≤ 0.10 | first strike outward, ≤ 200 steps | V3 rule; not inherited |
| E023 CREDIT | same file, `selectCredit`, `universe` | **net** adjusted credit 1.10, band [1.00, 1.20] | strictly OTM to 500 points past a 30-point anchor; ties 1e-12, farther OTM, lower strikes | package-private; researched, not adopted |
| Track B fixed distance | `phase1/pricing.py:92-97` | 10 or 20 points from spot | rounded away from spot | |
| PCV1 / PCV2 | `practical_selection.py`, `unconstrained_selection.py`, `MR019-S01/pcv2.json` | **net** Baseline credit 1.10, band [1.00, 1.20] | as E023; PCV2 has no 30-point minimum | |

**No existing selector targets a short-leg premium.**

## C. Spread construction policy

Long leg `width` further out in all of them (`strikeStep` 5, `width` must be a multiple). Spot: Java V3 uses the
last visible candle close (may be older than T, up to 10 minutes) and the latest accepted VIX (up to 10 minutes);
Track B uses the close of the bar completing at T and the VIX row labelled T, and prices at **T + 10 s**.

## D. Position exit policy

| | Java V3 default | Java E023 option | Track B Policy D (PCV2 archives) |
|---|---|---|---|
| Reference | `Evaluator.java` `exit`; `BacktestReplay.java` | `exitTriggerBasis: ADJUSTED_DEBIT` | `realistic_exit/policy.py`, `practical_valuation.POLICY` |
| Take profit | mark ≤ fraction × credit | `D ≤ fraction × C` | `D ≤ 0.30 × C` |
| Stop | mark ≥ multiple × credit | `D ≥ multiple × C` | `D > 2 × C` (**strict**) |
| Deadline | `exitBy`, default 15:45 | same | **15:00** (mark at 14:55:10) |
| Same-interval ambiguity | not checked | not checked | priced at bar high and low; both thresholds → ambiguous |
| Missing mark | HOLD; later `TIME_LATE` or settle at 16:00 | same | unresolved |

## E. Strategy-specific research

| Study | What it holds | Reusable as |
|---|---|---|
| Track A E004, A006 (`PriceScenario`) | entry and mark multipliers; D011 CONFIRMED | a stress method |
| Track A E023 | net-credit selection; CLOSED, NOT ADOPTED | status taxonomy and tie rule as examples |
| MR019-S01 | PCV2 constructions and lifecycles | see [archive matrix](archive-reusability-matrix.md) |
| MR025–MR027 | stop mechanism, sensitivity decomposition, support audit | limitations evidence |
| MR035–MR037 | archive schemas, writer, transformed PCV2 archive | software and schema infrastructure |
| MR038 | profit-protection exit; did not advance | nothing (IRACS adds no exit rules) |
