#!/usr/bin/env bash
# Compiles the E023 coverage harness against the classes of the frozen executable JAR (no production code is rebuilt).
# Usage: build.sh <clean clone of 4255d8b with the built jar> <new work directory>
set -euo pipefail
CLONE="$1"
WORK="$2"
HERE="$(cd "$(dirname "$0")" && pwd -W)"
JDK="C:/Program Files/Java/jdk-25.0.4.1/bin"
JAR="$CLONE/tradeevo-app/target/tradeevo.jar"
echo "aeec37ff52bc53b9f2e2e51ed5182aabe78da792893700ecf454a2a3b2941f0e *$JAR" | sha256sum --check --quiet
test ! -e "$WORK"
mkdir -p "$WORK/jar" "$WORK/classes"
(cd "$WORK/jar" && "$JDK/jar" xf "$JAR" BOOT-INF)
CP="$WORK/jar/BOOT-INF/classes;$WORK/jar/BOOT-INF/lib/*;$CLONE/tradeevo-app/target/test-classes"
SOURCES=("$HERE/E023CoverageTest.java")
if [ -f "$HERE/E023Coverage.java" ]; then SOURCES+=("$HERE/E023Coverage.java"); fi
"$JDK/javac" -encoding UTF-8 -d "$WORK/classes" -cp "$CP" "${SOURCES[@]}"
"$JDK/java" -cp "$WORK/classes;$CP" com.tradeevo.strategies.odtespx.E023CoverageTest
