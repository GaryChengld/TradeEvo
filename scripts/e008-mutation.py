"""E008 mutation testing (design revision 1): each mutant is one deliberate defect in a copy of the code; the tests
must fail (kill it). The repository files are never changed: Python mutants run in a copy of scripts/, Java mutants
in a copy of the repository without .git and build outputs.

  python -B scripts/e008-mutation.py [--only py|java] [--ids ID,ID,...] [--out FILE]

The mutants follow the priorities of the approval: ADD weight, threshold, gate, mapping, seed reproducibility,
derangement, cache identity, state isolation, ranking and classification.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
PY_TESTS = ["test_e008_randomization", "test_e008_replay", "test_e008_score", "test_e008_driver"]
JAVA_TESTS = "AddOverridePolicyTest,AddOverrideStrategyTest,E008BatchCommandTest,E008ConfigTest"
JAVA_HOME = os.environ.get("E008_JAVA_HOME", "C:/Program Files/Java/jdk-25.0.4.1")
POLICY = "tradeevo-app/src/main/java/com/tradeevo/strategies/odtespx/AddOverridePolicy.java"
LOG = "tradeevo-app/src/main/java/com/tradeevo/strategies/odtespx/AddOverrideLog.java"
STRAT = "tradeevo-app/src/main/java/com/tradeevo/strategies/odtespx/AddOverrideOdteStrategy.java"
BATCH = "tradeevo-app/src/main/java/com/tradeevo/cli/E008BatchCommand.java"

# (id, area, file, [(old, new), ...]); every old text must occur exactly once
PY = [
    ("R1", "seed reproducibility", "e008-randomization.py",
     [('f"{ALGORITHM}|seed|{arm}|{master}|{i}"', 'f"{ALGORITHM}|seeds|{arm}|{master}|{i}"')]),
    ("R2", "mapping", "e008-randomization.py", [("digest()[0] & 1 == 0 else", "digest()[0] & 1 == 1 else")]),
    ("R3", "seed reproducibility", "e008-randomization.py", [("    limit = (2 ** 64 // n) * n", "    limit = 2 ** 64")]),
    ("R4", "derangement", "e008-randomization.py",
     [("        j = uniform_int(stream, i + 1)", "        j = uniform_int(stream, i)")]),
    ("R5", "derangement", "e008-randomization.py", [("        if all(p[i] != i for i in range(n)):", "        if True:")]),
    ("R6", "mapping", "e008-randomization.py",
     [('    return real if real in "0-" else draw', '    return real if real == "-" else draw')]),
    ("R7", "mapping", "e008-randomization.py",
     [('    return donor if donor in ("C", "P") else "0"', '    return donor if donor in ("C", "P") else real')]),
    ("R8", "derangement", "e008-randomization.py", [("            ds = periods[p]\n", "            ds = days\n")]),
    ("R9", "seed reproducibility", "e008-randomization.py",
     [('    return (canonical(manifest) + "\\n").encode("ascii")', '    return json.dumps(manifest).encode("ascii")')]),
    ("R10", "seed reproducibility", "e008-randomization.py",
     [('        s = seed_hex("D", i, master)', '        s = seed_hex("C", i, master)')]),
    ("X1", "ADD weight", "e008-replay.py",
     [('row["c"] - (p["callPoints"] if row["rr"]["call"] == "TRUE" else 0),', 'row["c"],')]),
    ("X2", "threshold", "e008-replay.py",
     [("    if not call_ok and not put_ok or call_ok and put_ok and c == p:", "    if not call_ok and not put_ok:")]),
    ("X3", "threshold", "e008-replay.py",
     [("    call_ok, put_ok = c >= thr, p >= thr", "    call_ok, put_ok = c > thr, p > thr")]),
    ("X4", "gate", "e008-replay.py", [('    if not row["q"] or gate and row["add"] == "-":', '    if not row["q"]:')]),
    ("X5", "gate", "e008-replay.py",
     [('    return (row["time"], side, short, long_) if ok else None', '    return (row["time"], side, short, long_)')]),
    ("X6", "ADD weight", "e008-replay.py", [('            a = "".join("-" if x == "-" else "0" for x in r)',
                                             "            a = r")]),
    ("X7", "replay", "e008-replay.py",
     [("        out[d] = next((e for e in (outcomes[d][i][k] for i, k in enumerate(applied[d])) if e is not None), None)",
       "        out[d] = ([e for e in (outcomes[d][i][k] for i, k in enumerate(applied[d])) if e is not None]"
       " or [None])[-1]")]),
    ("X8", "mapping", "e008-replay.py",
     [('for k in ((r,) if r in "0-" else ("C", "P"))]', 'for k in ((r,) if r == "-" else ("C", "P"))]')]),
    ("X9", "derangement", "e008-replay.py",
     [("                if donor == target:\n                    continue", "                if False:\n"
                                                                         "                    continue")]),
    ("X10", "threshold", "e008-replay.py",
     [('cat = "SELF_BELOW" if (bc if call else bp) < thr else "TIE"',
       'cat = "SELF_BELOW" if (bc if call else bp) <= thr else "TIE"')]),
    ("X11", "gate", "e008-replay.py", [("            if pair != RULE_RESULTS[code]:", "            if False:")]),
    ("X12", "replay", "e008-replay.py",
     [('        if tuple(hms(r["time"]) for r in trace) != HMS:', "        if not trace:")]),
    ("X13", "properties", "e008-replay.py",
     [('            if i and ch != "-" and a[i - 1] != "-":', "            if i:")]),
    ("X14", "replay", "e008-replay.py",
     [('    if bad:\n        raise Stop(f"replay of v3', '    if False:\n        raise Stop(f"replay of v3')]),
    ("X15", "properties", "e008-replay.py",
     [('                            align[name][0] += (ch == "C") == x',
       '                            align[name][0] += (ch == "P") == x')]),
    ("X16", "reach", "e008-replay.py",
     [("            grid.update((d,) + e for e in res if e is not None)",
       "            grid.update(e for e in res if e is not None)")]),
    ("S1", "ranking", "e008-score.py", [("    r = (lo + F(ties, 2)) / n", "    r = (lo + ties) / n")]),
    ("S2", "ranking", "e008-score.py", [("def below(x, y, tol=TOL):\n    return y - x > tol",
                                         "def below(x, y, tol=TOL):\n    return y - x > 0")]),
    ("S3", "ranking", "e008-score.py",
     [("    ties = sum(1 for v in values if abs(v - a) <= tol)", "    ties = sum(1 for v in values if v == a)")]),
    ("S4", "classification", "e008-score.py",
     [('        "P1": r_d["combined"] >= hi,', '        "P1": r_d["combined"] > hi,')]),
    ("S5", "classification", "e008-score.py",
     [('        "P4": not gt(dd["combined"], dd_p95),', '        "P4": lt(dd["combined"], dd_p95),')]),
    ("S6", "classification", "e008-score.py",
     [('        "P5": r_c["combined"] > half,', '        "P5": r_c["combined"] >= half,')]),
    ("S7", "classification", "e008-score.py",
     [('        "N4": not lt(dd["combined"], dd_p5),', '        "N4": gt(dd["combined"], dd_p5),')]),
    ("S8", "classification", "e008-score.py",
     [('        "P3": len(cells_above) >= 3 and base in cells_above,', '        "P3": len(cells_above) >= 2,')]),
    ("S9", "classification", "e008-score.py",
     [('    if checks["R1"] and (lt(dd["combined"], dd_p5)', '    if (lt(dd["combined"], dd_p5)')]),
    ("S10", "classification", "e008-score.py",
     [('        "R3": gt(dd["development"], dd_med["development"]) and gt(dd["reference"], dd_med["reference"]),',
       '        "R3": gt(dd["development"], dd_med["development"]),')]),
    ("S11", "classification", "e008-score.py",
     [('    if {tail(r_d["development"]), tail(r_d["reference"])} == {"high", "low"}:', "    if False:")]),
    ("S12", "classification", "e008-score.py",
     [('    if not complete:\n        return {"class": "STOP"', '    if False:\n        return {"class": "STOP"')]),
    ("S13", "cache identity", "e008-score.py",
     [("            if key in records and records[key] != econ:", "            if False:")]),
    ("S14", "cache identity", "e008-score.py",
     [('SEED_FIELDS = ("callScore", "putScore", "ruleResults")', "SEED_FIELDS = ()")]),
    ("S15", "cache identity", "e008-score.py",
     [("            if ids_by_cell[c][sid] != first[sid]:", "            if False:")]),
    ("S16", "decomposition", "e008-score.py", [("            if binding[d]:", "            if not binding[d]:")]),
    ("S17", "risk", "e008-score.py",
     [('max(0.0, (t["exitFill"] - slip) - sl * t["entryFill"])', 'max(0.0, t["exitFill"] - sl * t["entryFill"])')]),
    ("S18", "risk", "e008-score.py", [("        peak = max(peak, cum)", "        peak = cum")]),
    ("S19", "ranking", "e008-replay.py",
     [("    h = (len(x) - 1) * Fraction(q)", "    h = (len(x) + 1) * Fraction(q) - 1")]),
    ("S20", "completeness", "e008-score.py",
     [('        out += [f"{arm}:unexpected {sid}" for sid in sorted(got - set(ids))]', "        out += []")]),
    ("K1", "directions (P7)", "e008-add-information-value.py", [("        if bad_digest:", "        if False:")]),
    ("K2", "completeness", "e008-add-information-value.py",
     [("        missing += [f\"{cell} {sid}\" for sid in sorted(want - set(recs))]", "        missing += []")]),
    ("K3", "provenance", "e008-add-information-value.py",
     [("        if rec.get(\"manifestSha256\") != manifest_sha:", "        if False:")]),
    # design revision 2 (section 17)
    ("V1", "scenario fill", "e008-replay.py",
     [("    return min(width, multiplier * price) - slippage > 0", "    return min(width, multiplier * price) - slippage >= 0")]),
    ("V2", "scenario fill", "e008-replay.py", [("        stop = stop or bool(hit)", "        stop = stop")]),
    ("V3", "scenario fill", "e008-replay.py",
     [("        bad_sel = set(_invalid(by_key, [(d,) + tuple(e) for s in selected.values() for d, e in s.items() if e],",
       "        bad_sel = set(_invalid(by_key, [(d,) + tuple(e) for s in [] for d, e in s.items() if e],")]),
    ("V4", "scenario fill", "e008-replay.py",
     [("                                  \"byArm\": by_arm, \"paritySeedsAffected\": [s for s in PARITY_SEEDS if s in hit]}}",
       "                                  \"byArm\": by_arm, \"paritySeedsAffected\": []}}")]),
    ("V5", "decomposition", "e008-score.py",
     [("                if ib is None or ib[0] >= ia[0] and ia != ib:", "                if ib is None:")]),
    ("V6", "decomposition", "e008-score.py",
     [("                f_day = F(0)                    # filter-only F", "                f_day = na  # filter-only F")]),
    ("V7", "required metrics", "e008-score.py",
     [("        return _score_complete(inputs, periods, n_days)\n    except Stop as e:",
       "        return _score_complete(inputs, periods, n_days)\n    except ZeroDivisionError as e:")]),
    ("V8", "parity", "e008-add-information-value.py",
     [('VOLATILE_RUN_FIELDS = ("runId", "startedAt", "finishedAt")',
       'VOLATILE_RUN_FIELDS = ("runId", "startedAt", "finishedAt", "details")')]),
    ("V9", "storage", "e008-add-information-value.py",
     [("                same = sha256_bytes(gzip.decompress(p.read_bytes())) == f[\"contentSha256\"]",
       "                same = False")]),
    ("V10", "frequency band", "e008-replay.py",
     [("        np3 = sum(v3.get(d) is not None for d in periods.get(p, []))", "        np3 = n3")]),
]

JAVA = [
    ("J1", "mapping", POLICY, [("            call += applied == 'C' ? callPoints : 0;",
                                "            call += applied == 'P' ? callPoints : 0;")]),
    ("J2", "ADD weight", POLICY,
     [('        int call = real.callScore() - ("TRUE".equals(results.get(override.callRule())) ? callPoints : 0);',
       "        int call = real.callScore();")]),
    ("J3", "gate", POLICY, [("        if (realCode == '-' || (index < 0 && !none)) {",
                             "        if (index < 0 && !none) {")]),
    ("J4", "mapping", POLICY, [("            return realCode == '0' ? '0' : draws.charAt(index);",
                                "            return draws.charAt(index);")]),
    ("J5", "mapping", POLICY, [("        return c == 'C' || c == 'P' ? c : '0';",
                                "        return c == 'C' || c == 'P' ? c : realCode;")]),
    ("J6", "ADD weight", POLICY, [("        boolean none = override.mode() == AddOverride.Mode.NONE;",
                                   "        boolean none = false;")]),
    ("J7", ":real not scored", POLICY,
     [("            call += applied == 'C' ? callPoints : 0;",
       "            call += (applied == 'C' ? callPoints : 0)"
       " + (\"TRUE\".equals(results.get(override.callRule() + REAL_SUFFIX)) ? callPoints : 0);")]),
    ("J8", "step index", LOG, [("        int i = seconds / 60 / stepMinutes;",
                                "        int i = seconds / 60 / stepMinutes + 1;")]),
    ("J9", "state isolation", STRAT,
     [('    static final String SETTING = "addOverride";',
       '    static final String SETTING = "addOverride";\n    private static AddOverrideLog shared;'),
      ("        return new AddOverridePolicy(context.rules(), s, o, donorCodes, new AddOverrideLog(s));",
       "        if (shared == null) {\n            shared = new AddOverrideLog(s);\n        }\n"
       "        return new AddOverridePolicy(context.rules(), s, o, donorCodes, shared);")]),
    ("J10", "resume", BATCH, [("variants, done::contains,", "variants, id -> false,")]),
    ("J11", "rule results", POLICY, [("""            results.put(override.callRule(), applied == 'C' ? "TRUE" : "FALSE");""",
                                      """            results.put(override.callRule(), "TRUE");""")]),
    # design revision 2 (section 17.7)
    ("J12", "resume", BATCH, [("            if (!temps.isEmpty()) {", "            if (false) {")]),
    ("J13", "resume", BATCH,
     [("        if (!from.toString().equals(rec.path(\"from\").asText()) || !to.toString().equals(rec.path(\"to\").asText())) {",
       "        if (false) {")]),
    ("J14", "content digest", BATCH,
     [('.put("contentSha256", content);', '.put("contentSha256", CreateOnlyFiles.sha256(seedFile(v.id())));')]),
]


def apply(path, edits):
    text = path.read_text(encoding="utf-8")
    for old, new in edits:
        if text.count(old) != 1:
            raise SystemExit(f"{path.name}: the mutation text occurs {text.count(old)} times: {old[:70]!r}")
        text = text.replace(old, new)
    path.write_bytes(text.encode("utf-8"))


def run_py(work):
    r = subprocess.run([sys.executable, "-B", "-m", "unittest", *PY_TESTS], cwd=work, capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr).strip().splitlines()[-1:]


def run_java(work):
    env = dict(os.environ, JAVA_HOME=JAVA_HOME)
    cmd = [str(work / "mvnw.cmd"), "-q", "-o", "-pl", "tradeevo-app", "-am", "test", f"-Dtest={JAVA_TESTS}",
           "-Dsurefire.failIfNoSpecifiedTests=false"]
    r = subprocess.run(cmd, cwd=work, capture_output=True, text=True, env=env)
    lines = [x for x in (r.stdout + r.stderr).splitlines() if "Tests run:" in x or "ERROR" in x]
    return r.returncode, lines[:2]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", choices=("py", "java"))
    ap.add_argument("--out")
    ap.add_argument("--ids", help="run only these mutants (comma separated)")
    args = ap.parse_args(argv)
    only = set(args.ids.split(",")) if args.ids else None
    results = []
    tmp = Path(tempfile.mkdtemp(prefix="e008-mut-"))
    try:
        if args.only != "java":
            work = tmp / "scripts"
            shutil.copytree(HERE, work, ignore=shutil.ignore_patterns("__pycache__"))
            code, tail = run_py(work)
            if code != 0:
                raise SystemExit(f"python baseline fails: {tail}")
            for mid, area, f, edits in [m for m in PY if only is None or m[0] in only]:
                shutil.copy2(HERE / f, work / f)
                apply(work / f, edits)
                t0 = time.time()
                code, tail = run_py(work)
                results.append({"id": mid, "area": area, "file": f, "killed": code != 0, "seconds": round(time.time() - t0, 1),
                                "detail": tail})
                shutil.copy2(HERE / f, work / f)
                print(mid, "killed" if code != 0 else "SURVIVED", flush=True)
        if args.only != "py":
            work = tmp / "repo"
            shutil.copytree(REPO, work, ignore=shutil.ignore_patterns(".git", "target", "__pycache__", ".superpowers",
                                                                     ".idea", "node_modules"))
            code, tail = run_java(work)
            if code != 0:
                raise SystemExit(f"java baseline fails: {tail}")
            for mid, area, f, edits in [m for m in JAVA if only is None or m[0] in only]:
                shutil.copy2(REPO / f, work / f)
                apply(work / f, edits)
                t0 = time.time()
                code, tail = run_java(work)
                results.append({"id": mid, "area": area, "file": f, "killed": code != 0, "seconds": round(time.time() - t0, 1),
                                "detail": tail})
                shutil.copy2(REPO / f, work / f)
                print(mid, "killed" if code != 0 else "SURVIVED", flush=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    report = {"format": "e008-mutation/1", "mutants": len(results), "killed": sum(r["killed"] for r in results),
              "survived": [r["id"] for r in results if not r["killed"]], "results": results}
    text = json.dumps(report, indent=2) + "\n"
    if args.out:
        with open(args.out, "x", encoding="utf-8", newline="\n") as f:
            f.write(text)
    print(json.dumps({k: report[k] for k in ("mutants", "killed", "survived")}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
