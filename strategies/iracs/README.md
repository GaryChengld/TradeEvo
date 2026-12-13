# IRACS: Intraday Risk-Adaptive Credit Spread

**Conceptual version:** 2.4
**Phase:** research and design. There is no strategy config and no code.
**Status (2026-12-13):** Phase 1 exploratory research closed; research standby. See the [Phase 1 research handoff](research/PHASE1-handoff/research-handoff.md). Python research and exploratory backtest code now exists under `src/python/iracs/` and `tools/`; there is no production implementation and no strategy config.
**Philosophy:** Risk First, Direction Second.

IRACS is an independent SPX 0DTE credit spread strategy. It estimates the future directional adverse movement of
the underlying from current market conditions and recent market behaviour. It may learn from Track A and Track B,
including negative and insufficient-support results, but it inherits no V3 rule, optimizes no existing strategy and
assumes no earlier market association is a tradable edge.

## Fixed constraints (set by the project owner; not to be optimized)

| Item | Value |
|---|---|
| Instrument | SPX 0DTE put credit spread (PCS) or call credit spread (CCS) |
| Market data | Existing TradeEVO market data only |
| Option pricing | Existing option pricing simulator |
| Trades per day | At most one, shared by PCS and CCS |
| Entry window | [10:00, 12:00) ET: first decision 10:00, last 11:55 |
| Target short-leg premium | 1.10 |
| Spread width | 10 SPX points |
| Profit target | 70% of actual entry net credit |
| Stop loss | 100% of actual entry net credit |
| Mandatory exit | No later than 15:45 ET |
| Evaluation interval | Every 5 minutes (24 decision clocks per full session) |

No other exit rule may be added. Strike selection, premium tolerance and strike rounding are proposed in IR003
([construction contract](research/IR003-pricing-construction/proposed-construction-contract.md), not frozen) and
await decision.

## Design principles

- **Directional risk.** PCS risk (future downside excursion) and CCS risk (future upside excursion) are estimated
  separately.
- **Horizons.** 15, 30, 60 and 120 minutes. Risk through 15:45 is kept as a diagnostic. There is no 5-minute
  adverse-risk entry limit.
- **Normalized risk.** ADR = adverse movement / initial short strike distance. NSLR (Normalized Sustained Low Risk
  probability) is studied on joint multi-horizon paths. Underlying market risk, normalized spread risk and option
  premium stop-loss risk are different quantities. NSLR is not a trading win probability. All ADR and NSLR entry
  thresholds are unvalidated.
- **Market behaviour.** Session location, displacement, sequential movement, acceleration, range, high/low
  development, volatility and participation are analysed continuously. No predefined patterns, no fixed waiting
  periods, no mandatory bullish/bearish score. Location, displacement, episode age and strike buffer do not become
  entry rules automatically.
- **Entry selection.** PCS and CCS are evaluated independently until a position is open. NO TRADE is a valid day.

## Languages and architecture (owner decision O7, 2026-12-08)

- **Research: Python.** Analysis, labels, model development, walk-forward and exploratory backtests. Each experiment
  still needs its own approval.
- **Production: Java**, inside the existing TradeEVO Spring application, using the existing option pricing
  simulator. A Python strategy is never the official implementation.
- **One canonical specification** governs both. Existing V3 or Track B definitions are not inherited just because
  code exists.
- **Parity:** deterministic Python/Java tests on shared golden fixtures; discrete decisions and validity states must
  match; numeric tolerances are explicit.
- **Model transfer:** versioned artifacts produced by Python and consumed by Java, without a running Python service.
  No future-derived information in a production artifact.

## Documents

| Document | Contents |
|---|---|
| [task-list.md](task-list.md) | The persistent task register, IR001 to IR015, and the task rules |
| [decision-log.md](decision-log.md) | Decisions and who made them |
| [lessons-learned.md](lessons-learned.md) | Reusable lessons, each tied to evidence |
| [research-index.md](research-index.md) | Index of research tasks and documents |
| [specifications/](specifications/) | Strategy specifications; none frozen yet |
| [research/](research/) | One folder per research task |
| [research/IR011-S3-historical-support-census/s3-c-historical-census/](research/IR011-S3-historical-support-census/s3-c-historical-census/) | IR011-S3-C outcome-free historical census evidence (READY_FOR_REVIEW) |

## Location

`strategies/iracs/` follows the repository convention `strategies/<strategy-id>/`
(`docs/research/README.md`). IRACS has no config JSON or run results yet, so the convention's `analyses/` and
`experiments/` folders are not created; the owner's suggested `research/IRnnn-*` layout is used.

## Boundaries

Track A (`strategies/odte-spx-credit-spread/`) and Track B (`market-research/` on branch
`track-b/initialize-market-research`) are read-only references. Raw data after 2026-11-24 is sealed. MR039
confirmation data is protected. Previously used dates are exploratory development data, and reproducing a
historical result is not independent validation.
