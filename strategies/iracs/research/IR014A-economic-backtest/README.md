# IR014-A: Python exploratory economic backtest (implementation and test evidence)

Status: **CORRECTIONS E1 TO E5 IMPLEMENTED AND TESTED ON SYNTHETIC DATA (68 Python tests, 3 Java tests). Frozen specification IRACS-ECONOMIC-0.2.** The owner's order of 2026-12-13 authorized one exploratory run on the 148 registered dates. It was run once at commit `71a13a7`; the report and aggregate evidence are in [results-001](results-001/economic-report.md). A read-only post-run diagnosis (D1 to D6) followed: [diagnosis-001](diagnosis-001/diagnosis-report.md), produced by `tools/ir014a_diagnosis.py` (36 tests in `tests/test_ir014a_diagnosis.py`, [output](python-test-output-diagnosis.txt); mutation check 15 of 15 detected, [output](mutation-check-output-diagnosis.txt), [script](mutation_check_diagnosis.py)); aggregate copy built by [make_diagnosis_aggregate.py](make_diagnosis_aggregate.py). The sections below describe the pre-run state.

A targeted exploratory study of H2 (the economic cost and opportunity value of C1 conflict waiting) followed: [IR014A-H2-conflict-wait](../IR014A-H2-conflict-wait/report.md). RUN-001 itself was not modified or rerun. H2 was then closed and a limited H5 spot-excursion screening of the RUN-001 trades followed: [IR014A-H5-screening](../IR014A-H5-screening/report.md).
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

## Corrections E1 to E5 (pre-run evidence)

| Check | Result | File |
|---|---|---|
| Python: 68 tests (42 original plus 26 for E1 to E5), hand-calculated expected values, synthetic fixtures only | **OK** | [python-test-output-e1-e5.txt](python-test-output-e1-e5.txt) |
| Mutation check: the four original rule changes, plus the pre-E1 drawdown rule, a calendar check removed and a common-support rule changed to "either policy" | all **detected** (3, 1, 9, 2, 1, 1 and 4 failing tests) | [mutation-check-output-e1-e5.txt](mutation-check-output-e1-e5.txt), [mutation_check_e1_e5.py](mutation_check_e1_e5.py) |
| Java adapter: 3 tests (unchanged source) | **OK** | [java-test-output.txt](java-test-output.txt) |
| The new checks on the **real sealed inputs** (no bar data opened): decision seal sha256 `da0df322...`, authorized calendar hash and 148 dates, ENTER and supported counts per variant, geometry final seal `131c1144...` with 148 days, 7,104 rows (6,560 VALID, 544 UNKNOWN), both published layouts | **OK** | recorded in the run manifest |

E1 drawdown duration ends on equality with the peak; E2 both policies' metrics on identical common-support dates; E3 adverse and favourable tables, monthly and PCS/CCS breakdowns, paired differences, daily and cumulative P&L (`daily.jsonl`), every no-trade and unresolved date preserved, intrabar diagnostic **deferred** (stated in the outputs); E4 output directory created first, registered-identity checks, a pricer check against the sealed geometry's own premiums, and a manifest of input, commit, pricer and output hashes; E5 contractual bounds only for linear metrics (specification S9 and S16).

## Not tested, by design

- Anything on real market data: no test reads a bar, an outcome value or a date after 2026-11-24. The pre-run checks of the new verification code read only the sealed decisions, the authorized calendar and the sealed geometry (entry-time fields), and one entry-time observation (the SPX bar close and VIX at 10:00 on 2026-06-15, already inside the sealed geometry) served as the golden pricing check.
- The model's prices as a statement about the market.

## How the real run is started (the command and its output are recorded with the results)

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

The runner also takes `--authorized-calendar` (default: the repository's `config/authorized-calendar.json`). `--allow-dirty-tree` exists for tests only; a real run needs a clean, pushed commit.

It writes `results.json`, `trades.jsonl`, `daily.jsonl`, `report.md` and `manifest.json` (hashes). A rerun needs a new directory and, after a failed run, the owner's decision.

## For the reviewer

The focused review in S15 of the specification: C1 (bounds), C2 (delayed fills), C3 (unresolved in statistics), C4 (mechanical versus market), C5 (gap-exposed trades), C6 (scenario credit not positive). The places most worth checking by hand: `economic.simulate` (trigger order, inclusive tolerance, fill selection), `contractual_bounds`, the S12 identity, and `economic_run.marks_for` (bar and VIX alignment, no carry).
