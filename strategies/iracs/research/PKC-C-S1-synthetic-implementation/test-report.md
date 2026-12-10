# C-S1 synthetic test report

All inputs below were invented fixtures. No repository market, value, pricing, or outcome artifact was read.

## Python

Command:

```text
PYTHONPATH=strategies/iracs/src/python python -m unittest strategies.iracs.fixtures.synthetic.test_package_c -v
```

Result: **19 tests passed**. Coverage includes nearest-premium/tie behavior, IR003 credit-boundary normalization, side-specific and exact six-clock filtering, distinct-date event floors, local INCONCLUSIVE support, exact ADR/NSLR cross-products (including values beyond the ambient Decimal precision), partial-proven failures, equal-date AUC/Brier/calibration, unknown-outcome bounds, reliability bands, P90 guard, deterministic bootstrap identities, preserved degenerate draws, PASS/FAIL/INCONCLUSIVE boundaries, immutable geometry output and unknown-field rejection. Independent oracle assertions cover paired loss and block bounds, AUC block bounds, calibration bounds/counts, path counts, local verdicts and sensitivity labels.

## Java

Command:

```text
JAVA_HOME=<Java 25> .\mvnw.cmd -pl tradeevo-app -am -Dtest=PackageCGeometryBridgeTest -Dsurefire.failIfNoSpecifiedTests=false test
```

Result: **5 focused tests passed** against the existing pricer. Tests cover synthetic PCS/CCS geometry, side validation, missing input, early close, IR003 credit normalization, and the same exact-decimal tied-leg selector fixture as Python.

## Independent reproduction

Two independent Python processes ran `strategies/iracs/tools/reproduce_package_c_synthetic.py` and produced identical canonical result SHA-256:

`5d09f1eee40daa155d80a489215a5b1d76f8384cdb285eb177455a4382377359`

The independent oracle reproduced the synthetic paired point estimate, block-5 interval, degenerate count and resampling stream. Paired loss aggregation follows IR010's binary64 summation order, including grouped block totals and truncated final-block prefixes. Hand-computed synthetic assertions separately reproduce the equal-date AUC, event count and exact path classification.

## Build environment note

System Maven 3.6.0 is below the repository plugin minimum and cannot run the build. The repository wrapper Maven 3.9.11 with installed Java 25 completed the focused test successfully. No production-wide or Package A/B suite was rerun.
