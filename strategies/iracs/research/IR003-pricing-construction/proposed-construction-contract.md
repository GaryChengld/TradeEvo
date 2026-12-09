# IRACS spread construction contract

**PROPOSED — NOT FROZEN**

Decision labels P1–P10 refer to [report](report.md) section O. Nothing is implemented and no strike was evaluated.

## Inputs at decision time T

| Field | Definition | Kind | Missing, stale or invalid |
|---|---|---|---|
| `spot` | close of the bar completing at T, SPX points | observation | UNKNOWN; no earlier bar |
| `vix` | accepted VIX of the row labelled T | observation, availability assumed (D1) | UNKNOWN; no carry-forward (D4) |
| `pricingTime` | T, Eastern (P4) | derived | outside [09:30, expiry) → INVALID |
| `expiry` | 16:00 on the trade date; early-close days must set their own or be refused (P8) | calendar | unknown session end → UNKNOWN |
| `optionType` | PUT for PCS, CALL for CCS | choice | |
| pricer identity | model `black-scholes`, committed config hash `93245827…15ce`, source revision | fixed assumption | any difference is a different contract |
| rate, dividend | 0, 0 | fixed assumption | |

## Strike universe (P3)

Multiples of 5 points, strictly out of the money: PCS `K < spot`, CCS `K > spot`; long leg 10 further out and
positive. Outer limit as in the existing universe: 500 points beyond the first strike at least 30 points out. The
limit is an engineering bound, not a trading rule. Listed strike availability is an assumption.

## Short-leg selection

1. Value the single option at every strike of the universe with `ZeroDteOptionPricer.price`. Do not assume the value
   falls monotonically with distance.
2. **Premium measure (P1):** the unadjusted model value of the short option. No slippage or scenario factor, so the
   geometry is the same in every scenario.
3. **Acceptance (P2):** the target must be bracketed: at least one strike valued ≥ 1.10 and one ≤ 1.10.
   Otherwise INFEASIBLE.
4. **Choose** the strike with the smallest `|premium − 1.10|`. Within 1e-12, the farther out-of-the-money strike.
5. Record the signed deviation `premium − 1.10`. The target is never changed.

## Geometry and credit

| | PCS | CCS |
|---|---|---|
| `shortStrike` | selected put | selected call |
| `longStrike` | short − 10 | short + 10 |
| `initialStrikeDistance` (ISD) | spot − short | short − spot |

`rawNetCredit = shortLegPremium − longLegPremium`. Adjusted credit per scenario:
`rawNetCredit × entryFactor − slippage` ([valuation contract](proposed-valuation-contract.md)).

VALID requires: correct type and same-day expiry; correct strike order; width exactly 10; ISD > 0; finite
non-negative leg values with short > 0; `0 < rawNetCredit < 10`; adjusted credit of the primary scenario
`0 < C < 10`. **No minimum credit** is added; any economic threshold belongs to strategy design.

The existing spread pricer clamps to [0, 10]. The contract computes the legs separately and records the unclamped
difference, so a non-positive or over-width value is reported as INVALID and not hidden.

## States

| State | Meaning | Cases | E023 analogue |
|---|---|---|---|
| VALID | a spread satisfying all requirements | | FEASIBLE |
| INFEASIBLE | all inputs and prices fine, no acceptable spread | target not bracketed; adjusted credit ≤ 0 | NF1 |
| UNKNOWN | cannot be decided from available information | spot or VIX missing or rejected; session end unknown; search incomplete because some strikes failed | MD1–MD3, IC1–IC3 |
| INVALID | a rule of the contract is broken | wrong width or order; ISD ≤ 0; time outside the session or at expiry (the pricer would return intrinsic without complaint); raw credit ≤ 0 or ≥ 10 | |
| PRICING_ERROR | the pricer threw or returned a non-finite or negative value for every strike, or for the selected legs | | IP1–IP3 |

PCS and CCS get separate states at the same T. Nothing is forced and no target or width is altered to create a trade.

## Output record (minimum for IR004 and IR006)

`date, decisionTime, pricingTime, side, state, reasonCode, spot, vix, vixTime, expiry, pricerModel, pricerRevision,
pricingConfigHash, constructionContractVersion, targetPremium, universeSize, failedStrikes, shortStrike,
longStrike, width, initialStrikeDistance, shortLegPremium, longLegPremium, premiumDeviation, rawNetCredit,
adjustedCredit per scenario`

Non-VALID records keep the inputs and reason, with geometry fields empty.

## Cross-language (O7)

Production uses the Java classes directly. Python research should obtain values from the same compiled classes (the
Track B bridge approach) instead of porting the formula (P10). Golden fixtures should cover: each state, a tie, an
unbracketed target, a pricer error, both sides, and a missing VIX.
