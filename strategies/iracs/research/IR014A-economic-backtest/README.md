# IR014-A: Python exploratory economic backtest (implementation and test evidence)

Status: **IMPLEMENTED AND TESTED ON SYNTHETIC DATA. THE REAL HISTORICAL BACKTEST HAS NOT BEEN RUN.** Waiting for one focused calculation-correctness review and the owner's execution approval.
Label for every result it can produce: **EXPLORATORY - NOT CONFIRMED, MODEL-PRICED.** S4 verdicts and limitations are unchanged.
Specification: [IR012-X](../IR012X-economic-specification/specification.md). Plan: [economic backtest plan](../IR012-IR014-economic-path/economic-backtest-plan.md).

## What was built

| Piece | File | Role |
|---|---|---|
| Rules, scenarios, bounds, metrics, bootstrap | `src/python/iracs/economic.py` | Pure decimal arithmetic. No I/O, no pricing |
| Inputs and assembly | `src/python/iracs/economic_run.py` | Sealed decisions, sealed geometry, later bars, report |
| Runner | `tools/ir014a_economic.py` | Checks the decision-seal and pricing-file hashes, prices through Java, writes a new output directory (never overwrites) |
| Pricing adapter | `tradeevo-app/.../strategies/iracs/EconomicMarkCli.java` | Calls the existing `ZeroDteOptionPricer` and `config/pricing-models.json`. No new formula, no new configuration |
| Tests | `tests/test_ir014a_economic.py`, `EconomicMarkCliTest.java` | Hand-calculated and synthetic only |

It uses no new service account, security framework, receipt system or privileged stage. The existing Track A engine is not used (see the plan, section 2). No production Java strategy was started.

## Test evidence

| Check | Result | File |
|---|---|---|
| Python: 42 tests, hand-calculated expected values | **OK** | [python-test-output.txt](python-test-output.txt) |
| Java adapter: 3 tests | **OK** (3 run, 0 failures) | [java-test-output.txt](java-test-output.txt) |
| Java adapter reproduces the four sealed C-S2 premiums for 2026-06-15 10:00 (SPX 7543.45, VIX 16.34) exactly | **OK** (Java test and Python test through the runner's pricing callback) | same |
| Synthetic end to end through the runner with the real Java adapter: deterministic outputs, create-only directory, wrong seal refused, `market + adjustment - fee = net` on every resolved trade | **OK** | same |
| Mutation check: stop multiple 2.00 to 2.01, target fraction 0.30 to 0.31, deadline 15:45 to 15:40, tolerance 1e-12 to 1e-3 | all four **detected** (3, 1, 7 and 2 failing tests) | [mutation-check-output.txt](mutation-check-output.txt), [mutation_check.py](mutation_check.py) |

What the hand-calculated tests cover (each has its arithmetic in a comment): scenario credit and debit, clamp at 0 and 10, spread normalization; target, stop and deadline exits in both scenarios; inclusive trigger boundaries; no test at entry; stop over deadline priority; mechanical stop at an unchanged raw value; the structural boundaries (Baseline `r = 0.075`, `13/120`; Conservative `r = 0.375`, `13/48`); gaps, invalid and error marks with no carry-forward; missing deadline mark with bounds in both scenarios; every resolved trade inside its bounds; delayed fills including a missing fill bar and the 15:50 deadline fill; zero-delay results unaffected by marks after 15:45; hand-computed metrics (total, mean, median, win rate, profit factor, drawdown, streak, standard deviation, capital at risk); the market/adjustment/fee split; both treatments of unresolved trades; paired-difference bounds; the bootstrap on a constant series and its determinism; support intersection; geometry-not-valid kept as a visible no-trade date; leg sharing across variants; dates after 2026-11-24 refused; bar and VIX label alignment.

## Not tested, by design

- Anything on real data: nothing in this folder read an outcome value, a bar after an entry, a date after 2026-11-24 or a real sealed file other than the entry-time geometry aggregates reported in the plan and one entry-time observation (the SPX bar close and VIX at 10:00 on 2026-06-15, already inside the sealed geometry) used as the golden pricing check.
- The model's prices as a statement about the market.

## How the real run would be started (not run; needs the owner's execution approval; the build and classpath command forms are to be confirmed at execution time)

```
export JAVA_HOME="C:/Program Files/Java/jdk-25.0.4.1"
./mvnw -q -DskipTests package                    # builds tradeevo-app and tradeevo-core classes
./mvnw -q -pl tradeevo-app dependency:build-classpath -Dmdep.outputFile=<new file>
python strategies/iracs/tools/ir014a_economic.py \
  --decision-seal <S3-C RUN-006>/decision-seal.json \
  --expected-decision-seal-sha256 da0df322c4c259c5da568eeba74325fefd5a8e5e75869497061b95d8530c5154 \
  --geometry-root <PKC-C-S2-001>/geometry/PRIMARY --raw-dir <rawdata> \
  --pricing-file config/pricing-models.json --java-classpath "<classes of both modules;dependency classpath>" \
  --output-dir <new, non-existent directory>
```

It writes `results.json`, `trades.jsonl`, `report.md` and `manifest.json` (hashes). A rerun needs a new directory. The exact paths and the approval are for the owner to supply at execution time.

## For the reviewer

The focused review in S15 of the specification: C1 (bounds), C2 (delayed fills), C3 (unresolved in statistics), C4 (mechanical versus market), C5 (gap-exposed trades), C6 (scenario credit not positive). The places most worth checking by hand: `economic.simulate` (trigger order, inclusive tolerance, fill selection), `contractual_bounds`, the S12 identity, and `economic_run.marks_for` (bar and VIX alignment, no carry).
