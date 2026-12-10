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

The owner subsequently chose native Windows Standard Research Mode and explicitly accepted its weaker isolation assurance. The Linux probe remains an accurate record of what was not run. Native Windows filesystem isolation is not claimed or tested. See [Standard Research Mode limits](native-windows-standard-mode.md).

## Windows write-once marker publication

The authorized follow-up replaces only Windows C-S2 publication; the shared publisher and Linux runner remain unchanged. Run the focused synthetic tests with:

```powershell
$env:PYTHONPATH='strategies/iracs/src/python'
python -m unittest strategies/iracs/fixtures/synthetic/test_package_c_s2_windows.py strategies/iracs/fixtures/synthetic/test_package_c_s2.py -v
```

Result on native Windows Python 3.12 / NTFS: **13 tests passed**. The marker-specific checks cover an interrupted payload attempt (retained and inventoried as uncommitted), payload corruption rejection, concurrent identical writers, idempotent repeat publication, conflict between self-hash-valid markers, recursive committed/uncommitted inventory, and compatibility with legacy directory artifacts. The Windows runner now routes preflight, per-date geometry, summary, comparison, inventory, and seal publications through the marker publisher. No directory rename is part of this Windows route.

Only invented records were used. No original run folder, receipt, raw source, historical geometry, or outcome artifact was opened or modified. No Java pricing was invoked. The tests do not prove sudden-power-loss durability or OS-level isolation and do not explain the original WinError 5 cause.

## Native Windows synthetic checks

Run from the native Python 3.12 venv with the approved JDK 25 in `JAVA_HOME`:

```powershell
$env:PYTHONPATH='strategies/iracs/src/python'
python -m unittest strategies/iracs/fixtures/synthetic/test_package_c_s2_windows.py strategies/iracs/fixtures/synthetic/test_package_c_s2.py -v
$env:JAVA_HOME='C:\Program Files\Java\jdk-25.0.4.1'
$env:Path="$env:JAVA_HOME\bin;$env:Path"
python strategies/iracs/tools/package_c_s2_windows_synthetic_probe.py
```

Executed in a temporary native Python 3.12 venv with Windows JDK 25: **10 focused Python tests passed** across the new Windows adapter and existing C-S2 contracts. The tests cover explicit no-isolation mode identity, receipt binding, frozen configuration identity, shared projection parity, local NTFS detection, write-once publication, inventory verification, idempotent publication retry, and corruption detection using invented values and a temporary synthetic directory.

The focused existing Maven `PackageCGeometryBridgeTest` completed through the wrapper in offline mode while preparing its exact classpath. The separate probe launched the actual Java 25 geometry CLI on one invented row: **passed**. The CLI rejected an injected `future_mae` field: **passed**. The probe does not test filesystem denial because Standard Research Mode offers no OS-enforced denial. An initial classpath method required an uncached dependency plugin; the runner now reuses the focused Maven test report's classpath. No historical sources were opened.

## Scope

Only synthetic inputs were used. No raw historical files, option valuations, outcome archives or protected data were accessed. No historical pricing, ADR/NSLR evaluation, parameter tuning or backtest was executed. See the final task response for the exact pass/blocker status.
