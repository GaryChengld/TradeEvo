# Synthetic verification

## Python

Focused command:

```powershell
$env:PYTHONPATH='strategies/iracs/src/python'
python -m unittest strategies/iracs/fixtures/synthetic/test_package_c.py strategies/iracs/fixtures/synthetic/test_package_c_s2.py -v
```

Result after final preflight changes: **28 tests passed**. Coverage includes exact 1/80 and 79/80 tails, independent statistical oracle parity, shared Java/Python geometry fixture, canonical decimal publication, complete synthetic geometry grid, exact IR003 credit-flag thresholds, persisted immutable inventory, receipt/config binding, projection allowlists and fail-closed lineage/population checks.

## Java

Focused existing-pricer bridge/CLI test uses the shared geometry protocol fixture, checks canonical field equality for both spread sides, verifies output schema excludes outcome values, and rejects an injected future-risk field. Run with the repository Maven wrapper and Java 25. Result: **passed on Windows**. This does not verify bwrap isolation.

```powershell
$env:JAVA_HOME='C:\Program Files\Java\jdk-25.0.4.1'
$env:Path="$env:JAVA_HOME\bin;$env:Path"
.\mvnw.cmd -q -pl tradeevo-app -am -Dtest=PackageCGeometryBridgeTest '-Dsurefire.failIfNoSpecifiedTests=false' test
```

The actual sandbox probe (run only in the reviewed non-root WSL2 Ubuntu environment after JDK 25 and bubblewrap are present) exercises the real Java CLI with an invented one-row geometry input, confirms a fresh PID namespace, then points the CLI at an existing host-only temporary decoy that is not mounted into the namespace and requires access to fail:

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=strategies/iracs/src/python \
python3 strategies/iracs/tools/package_c_s2_synthetic_probe.py
```

At this review, that probe is **BLOCKED / NOT RUN** because the available Ubuntu WSL image has neither `bwrap` nor Java installed. The Windows Java test is not counted as sandbox verification.

The owner subsequently directed that WSL installation stop and requested a native Windows runtime review. The above Linux probe remains an accurate record of what was not run; native Windows process/file isolation and NTFS publication have not been implemented or tested. See [native Windows runtime design](native-windows-runtime-design.md).

## Scope

Only synthetic inputs were used. No raw historical files, option valuations, outcome archives or protected data were accessed. No historical pricing, ADR/NSLR evaluation, parameter tuning or backtest was executed. See the final task response for the exact pass/blocker status.
