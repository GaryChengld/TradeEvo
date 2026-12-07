"""E023 manual mutation testing of the CREDIT selection / exit-basis / settings branches (design final, section 6 and 8).

For each mutation: verify the original text occurs exactly once, apply it byte-exactly, run the targeted E023 tests with
the Maven Wrapper, expect FAILURE (a killed mutant) and then restore the file and verify its SHA-256 is unchanged.
A mutant that does not fail the tests SURVIVED; it is recorded as a survivor, never hidden.

Run from the repo root (JAVA_HOME must point to JDK 25):  python -B <this file>
Create-only output: experiments/E023/mutation-results-r2.json (final code; mutation-results.json is the earlier round, before
the missing-market-data facts and the IP3 reason code, with 24 mutations).
"""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
SRC = REPO / "tradeevo-app/src/main/java/com/tradeevo/strategies/odtespx"
OUT = Path(__file__).resolve().parent / "mutation-results-r2.json"
TESTS = "StrikeSelectorCreditTest,OdteSettingsCreditTest,CreditStrategyTest,Pcv2OracleVectorsTest,E023EngineTest"

SS, EV, OS = "StrikeSelector.java", "Evaluator.java", "OdteSettings.java"
MUTATIONS = [
    ("M01", SS, "BigDecimal PRICE_TOLERANCE = new BigDecimal(\"1e-12\")", "BigDecimal PRICE_TOLERANCE = new BigDecimal(\"1e-14\")",
     "price tie tolerance shrunk"),
    ("M02", SS, "subtract(min).compareTo(PRICE_TOLERANCE) > 0", "subtract(min).compareTo(BigDecimal.ZERO) > 0",
     "tie tolerance removed"),
    ("M03", SS, "distance.compareTo(bestDistance) > 0", "distance.compareTo(bestDistance) < 0", "tie-break prefers nearer OTM"),
    ("M04", SS, "adjusted >= low && adjusted <= high", "adjusted > low && adjusted <= high", "band low made exclusive"),
    ("M05", SS, "adjusted >= low && adjusted <= high", "adjusted >= low && adjusted < high", "band high made exclusive"),
    ("M06", SS, "Math.min(width, gross) - settings.slippage()", "Math.min(width, gross)", "entry slippage dropped from the selection credit"),
    ("M07", SS, "        if (unresolved > 0) {\n            if (best == null) {", "        if (false) {\n            if (best == null) {",
     "unresolved quotes ignored (IC1/IC2 removed)"),
    ("M08", SS, "outerEndCredit != null && outerEndCredit > high", "outerEndCredit != null && outerEndCredit < high",
     "IC3 condition inverted"),
    ("M09", SS, "LEGACY_OUTER_ANCHOR = 30", "LEGACY_OUTER_ANCHOR = 25", "PCV2 outer anchor changed"),
    ("M10", SS, "OUTER_OFFSET = 500", "OUTER_OFFSET = 495", "outer search offset shortened"),
    ("M11", SS, "if (longStrike.signum() <= 0) {", "if (longStrike.signum() < 0) {", "long leg at 0 treated as valued"),
    ("M12", SS, "catch (RuntimeException e) {\n                gross = Double.NaN;", "catch (IllegalStateException e) {\n                gross = Double.NaN;",
     "pricer exception no longer unresolved"),
    ("M13", SS, "scaled.setScale(0, RoundingMode.FLOOR).add(BigDecimal.ONE)", "scaled.setScale(0, RoundingMode.CEILING).add(BigDecimal.ONE)",
     "CALL start may skip a strike on an aligned spot"),
    ("M14", SS, "scaled.setScale(0, RoundingMode.CEILING).subtract(BigDecimal.ONE)", "scaled.setScale(0, RoundingMode.FLOOR).subtract(BigDecimal.ONE)",
     "PUT start may skip a strike on an aligned spot"),
    ("M15", SS, "if (unresolved == valued) {", "if (unresolved == valued + 1) {", "IP2 (everything unresolved) removed"),
    ("M16", EV, "adjustedDebit(mark) - p.entryCredit() * s.stopLossMultiple() >= -TRIGGER_TOLERANCE",
     "adjustedDebit(mark) - p.entryCredit() * s.stopLossMultiple() > TRIGGER_TOLERANCE", "stop made strict"),
    ("M17", EV, "adjustedDebit(mark) - p.entryCredit() * s.takeProfitFraction() <= TRIGGER_TOLERANCE",
     "adjustedDebit(mark) - p.entryCredit() * s.takeProfitFraction() < -TRIGGER_TOLERANCE", "take profit made strict"),
    ("M18", EV, "return mark + s.slippage();", "return mark;", "exit slippage dropped from the adjusted debit"),
    ("M19", EV, "if (s.exitTriggerBasis() == ExitTriggerBasis.ADJUSTED_DEBIT) { // E023", "if (s.exitTriggerBasis() != ExitTriggerBasis.ADJUSTED_DEBIT) { // E023",
     "stop basis inverted"),
    ("M20", EV, "        if (s.exitTriggerBasis() == ExitTriggerBasis.ADJUSTED_DEBIT) {\n            return adjustedDebit(mark) - p.entryCredit() * s.takeProfitFraction()",
     "        if (s.exitTriggerBasis() != ExitTriggerBasis.ADJUSTED_DEBIT) {\n            return adjustedDebit(mark) - p.entryCredit() * s.takeProfitFraction()",
     "take-profit basis inverted"),
    ("M21", EV, "facts.putAll(callSel.facts(\"call\"));", "// facts.putAll(callSel.facts(\"call\"));", "selection status facts not recorded"),
    ("M22", OS, "if (s.has(\"shortDelta\")) {", "if (false) {", "CREDIT + explicit shortDelta accepted"),
    ("M23", OS, "if (debit && s.hasNonNull(\"stopTrigger\")", "if (false && s.hasNonNull(\"stopTrigger\")", "ADJUSTED_DEBIT + STRIKE_TOUCH accepted"),
    ("M24", OS, "errors.add(\"settings.shortDelta: not allowed with strikeSelection CREDIT", "errors.add(\"settings.shortDeltaX: not allowed with strikeSelection CREDIT",
     "shortDelta rejection reported under the wrong key (message contract)"),
    ("M25", EV, "} else if (s.strikeSelection() == StrikeSelection.CREDIT) {", "} else if (false) {",
     "missing-market-data status not recorded"),
    ("M26", SS, "failed == valued ? \"IP3\" : \"IP2\"", "\"IP2\"", "whole-decision pricer failure not distinguished (IP3)"),
]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def run_tests():
    env = dict(os.environ)
    env.setdefault("JAVA_HOME", r"C:\Program Files\Java\jdk-25.0.4.1")
    mvnw = "mvnw.cmd" if sys.platform == "win32" else "./mvnw"
    p = subprocess.run([str(REPO / mvnw), "-q", "-pl", "tradeevo-app", "-am", f"-Dtest={TESTS}",
                        "-Dsurefire.failIfNoSpecifiedTests=false", "test"], cwd=REPO, env=env, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    out = p.stdout + p.stderr
    compile_error = "COMPILATION ERROR" in out
    return p.returncode, compile_error


def main():
    results = []
    for mid, fname, old, new, desc in MUTATIONS:
        path = SRC / fname
        original = path.read_bytes()
        before = hashlib.sha256(original).hexdigest()
        text = original.decode("utf-8")
        probe = old
        if probe not in text and "\r\n" in text:
            old, new, probe = old.replace("\n", "\r\n"), new.replace("\n", "\r\n"), old.replace("\n", "\r\n")
        count = text.count(probe)
        if count != 1:
            results.append({"id": mid, "file": fname, "description": desc, "outcome": "NOT APPLIED", "occurrences": count})
            print(mid, "NOT APPLIED", count)
            continue
        try:
            path.write_bytes(text.replace(old, new).encode("utf-8"))
            code, compile_error = run_tests()
        finally:
            path.write_bytes(original)
        restored = hashlib.sha256(path.read_bytes()).hexdigest() == before
        outcome = "INVALID (compile error)" if compile_error else ("KILLED" if code != 0 else "SURVIVED")
        results.append({"id": mid, "file": fname, "description": desc, "outcome": outcome, "restoredIdentical": restored,
                        "fileSha256": before})
        print(mid, outcome, "restored" if restored else "RESTORE FAILED", desc, flush=True)
        if not restored:
            sys.exit("restore failed; stop")
    summary = {o: sum(1 for r in results if r["outcome"] == o) for o in {r["outcome"] for r in results}}
    doc = {"format": "e023-mutation-results/1", "tests": TESTS.split(","), "summary": summary, "mutations": results,
           "note": "Manual single-point mutations; survivors are reported, not hidden. Equivalent mutants (no observable "
                   "effect given band < width, or unreachable tie-breaks) were not generated."}
    with open(OUT, "xb") as f:
        f.write((json.dumps(doc, indent=2) + "\n").encode("utf-8"))
    print(summary)


if __name__ == "__main__":
    main()
