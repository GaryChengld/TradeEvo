# Synthetic verification

## Python

Focused command:

```powershell
$env:PYTHONPATH='strategies/iracs/src/python'
python -m unittest strategies/iracs/fixtures/synthetic/test_package_c.py strategies/iracs/fixtures/synthetic/test_package_c_s2.py -v
```

Result: **25 tests passed**. Coverage includes exact 1/80 and 79/80 tails, independent statistical oracle parity, shared Java/Python geometry fixture, canonical decimal publication, complete synthetic geometry grid, outcome-free absolute-limit summaries, receipt/config binding, projection allowlists and fail-closed lineage/population checks.

## Java

Focused existing-pricer bridge/CLI test uses the shared geometry protocol fixture, checks canonical field equality for both spread sides, verifies output schema excludes outcome values, and rejects an injected future-risk field. Run with the repository Maven wrapper and Java 25. Result: **passed**.

```powershell
$env:JAVA_HOME='C:\Program Files\Java\jdk-25.0.4.1'
$env:Path="$env:JAVA_HOME\bin;$env:Path"
.\mvnw.cmd -q -pl tradeevo-app -am -Dtest=PackageCGeometryBridgeTest '-Dsurefire.failIfNoSpecifiedTests=false' test
```

## Scope

Only synthetic inputs were used. No raw historical files, option valuations, outcome archives or protected data were accessed. No historical pricing, ADR/NSLR evaluation, parameter tuning or backtest was executed. See the final task response for the exact pass/blocker status.
