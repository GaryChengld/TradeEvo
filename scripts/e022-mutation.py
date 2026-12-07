"""E022 mutation testing (design revision 1): each mutant is one deliberate defect in a copy of
e022-add-threshold.py; the unit tests (test_e022_add_threshold) must fail on it (kill it). The repository files are
never changed: every mutant runs in a fresh copy of scripts/.

  python -B scripts/e022-mutation.py [--ids ID,ID,...] [--out FILE]

Exit 0 when every mutant is killed, 1 when one survives, 2 when a mutant's old text is not found exactly once.
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
# repository files the tests read (the v3 config and the E004 cell configs), copied next to the scripts copy
STRAT = Path("strategies") / "odte-spx-credit-spread"
NEEDED = [STRAT / "odte-spx-credit-spread.json"] + [STRAT / "experiments" / "E004" / f"{c}.json"
                                                     for c in ("a0.6-b0.6", "a0.6-b1.0", "a1.0-b0.6")] \
    + [STRAT / "experiments" / "E008" / n for n in ("odte-spx-credit-spread-v22.json", "v22-a0.6-b0.6.json",
                                                    "v22-a0.6-b1.0.json", "v22-a1.0-b0.6.json")] \
    + [STRAT / "experiments" / "E022" / f"v{v}-{c}.json" for v in (23, 24, 25)
       for c in ("a1.0-b1.0", "a0.6-b0.6", "a0.6-b1.0", "a1.0-b0.6")] \
    + [STRAT / "experiments" / "E022-add-confirmation-threshold.md",
       STRAT / "experiments" / "E022" / "fixtures" / "e008-storage-phase2-entries.json",
       STRAT / "experiments" / "E022" / "fixtures" / "engine-manifest-commit-r2.json"]
TARGET = "e022-add-threshold.py"
TESTS = "test_e022_add_threshold"

# (id, area, [(old, new), ...]); every old text must occur exactly once in the target
MUTANTS = [
    ("T1", "threshold boundary", [('return "C" if x < -t else "P" if x > t else "0"',
                                   'return "C" if x <= -t else "P" if x >= t else "0"')]),
    ("T2", "threshold boundary", [('return "C" if x < -t else "P" if x > t else "0"',
                                   'return "C" if x < -t else "P" if x >= t else "0"')]),
    ("T3", "validity", [('    if status != "VALID":\n        return "-"', '    if status == "MISSING":\n        return "-"')]),
    ("T4", "neutral zone is not a gate",
     [('"".join(threshold_code(s["status"], s["add"], t) for s in steps)',
       '"".join(threshold_code(s["status"], s["add"], t) for s in steps).replace("0", "-" if t else "0")')]),
    ("T5", "projection", [("    if codes(proj, 0) != real:", "    if False:")]),
    ("T6", "projection", [("not 0 <= age <= max_age", "not 0 <= age")]),
    ("M1", "mechanism", [("            if at is not None and at != a:", "            if False:")]),
    ("M2", "mechanism", [('            if lost and not (binding.get(d) is True and removed and applied[d][i] == "0"):',
                          "            if False:")]),
    ("M3", "mechanism", [('    return row["q"] and code != "-" and c >= thr and p >= thr and c == p', "    return True")]),
    ("M4", "transitions", [('"lostReplacedEarlier" if lost else "keptDisplacedByEarlier"',
                            '"keptDisplacedByEarlier" if lost else "lostReplacedEarlier"')]),
    ("M5", "transitions", [('                rec["transition"] = "pointRemovedEntryKept" if removed else "unchanged"',
                            '                rec["transition"] = "unchanged"')]),
    ("R1", "reach", [('REACH_MIN = {"combined": 10,', 'REACH_MIN = {"combined": 9,')]),
    ("R2", "reach", [('"development": 3, "reference": 3}', '"development": 2, "reference": 3}')]),
    ("R3", "reach", [('"changedDays": sum(1 for r in sel if r["changed"]),',
                      '"changedDays": sum(1 for r in sel if r["changed"] or r.get("pointRemovedAtEntryStep")),')]),
    ("G1", "strength groups", [("if (lo is None or s > lo) and (hi is None or s <= hi):",
                                "if (lo is None or s >= lo) and (hi is None or s < hi):")]),
    ("G2", "strength sign", [('return -exact(add) if side == "CALL" else exact(add)',
                              'return exact(add) if side == "CALL" else -exact(add)')]),
    ("D1", "monthly", [('decisive = o[applied["A"][d][i]] != o["0"]', 'decisive = o[applied["A"][d][i]] == o["0"]')]),
    ("D2", "monthly", [("                if any(o[k] is not None for k in rp.CODES):", "                if True:")]),
    ("D3", "monthly", [('            if row["q"]:\n', "            if True:\n")]),
    ("C1", "contamination label", [('p["vix"] is not None and p["vix"] == p["add"] else',
                                     'p["vix"] is not None and p["vix"] != p["add"] else')]),
    ("C2", "as-of source", [('        if p["t"] <= step_t and p["add"] is not None:',
                             '        if p["t"] < step_t and p["add"] is not None:')]),
    ("C3", "contamination detection", [('    if p["add"] is None or p["add"] == int(p["add"]):', '    if p["add"] is None:')]),
    ("C4", "age truncation", [('age = None if src is None else math.floor(step_t - src["t"])',
                               'age = None if src is None else math.ceil(step_t - src["t"])')]),
    ("C5", "contamination level 2", [('            (level2 if s["status"] == "VALID" else level2_stale).add(d)',
                                      "            level2.add(d)")]),
    ("C6", "contamination level 3", [('                if s["status"] == "VALID" and changed and entries[arm][d] != v3[d]:',
                                      "                if changed:")]),
    ("C7", "source time seconds", [("            sec = F(int(whole)) + (F(int(frac), 10 ** len(frac)) if frac else 0)",
                                    "            sec = F(0)")]),
    ("C8", "mitigation caveat", [('        flag = tot > EPS and level_sum["L3"] * 2 > tot', '        flag = level_sum["L3"] > 0')]),
    ("C9", "inferred source match", [("                src = cands[0] if len(cands) == 1 else None", "                src = None")]),
    ("C10", "as-of consistency", [('            ok = s["status"] == want and (src is None or s["age"] == age) and \\',
                                   '            ok = True or \\')]),
    ("D4", "actual entry binding", [('"actualEntry": decisive and i == entry_i', '"actualEntry": decisive')]),
    ("R4", "R8a reachability", [('if ch["combined"] >= 2 else', 'if ch["combined"] >= 1 else')]),
    ("R5", "R6 reachability", [("if lo <= n <= hi", "if n <= hi")]),
    ("B1", "code binding", [('    if "code" in bindings and bindings["code"] != code_binding():', "    if False:")]),
    ("B2", "real bindings", [("        if miss:\n            raise Invalid", "        if False:\n            raise Invalid")]),
    ("B3", "valid days", [("    if diff:\n        raise Stop(f\"valid days", "    if False:\n        raise Stop(f\"valid days")]),
    ("B5", "code closure", [("            stack += [v for v in vars(m).values() if isinstance(v, types.ModuleType)]",
                              "            stack += []")]),
    ("B6", "bindings clean checkout", [('    if not prov["clean"] or prov["autocrlf"] != "false" or not prov["commit"]:',
                                         '    if not prov["commit"]:')]),
    ("B7", "bindings v22 storage check", [('    if drv.sha256_file(phys) != entries[rel]:', '    if False:')]),
    ("B9", "storage path: the phase2/ prefix (first defect)",
     [('    base = Path(root).resolve()\n    phys = (base / rel).resolve()',
       '    base = Path(root).resolve()\n    phys = (base / "phase2" / rel).resolve()'),
      ('    if rel not in entries:', '    if "phase2/" + rel not in entries:')]),
    ("B10", "storage path: root escape (both defences: '..' and the resolved root)",
     [('    if base not in phys.parents:', '    if False:'), ('or ".." in parts or', 'or False or')]),
    ("B11", "storage path: duplicate entry", [('        if rel in out:\n            raise Stop', '        if False:\n            raise Stop')]),
    ("B12", "storage path: missing entry", [('    if rel not in entries:', '    if False:')]),
    ("B13", "storage path: file must exist", [('    if not phys.is_file():', '    if False:')]),
    ("B14", "storage manifest SHA-256", [("    if drv.sha256_bytes(b) != expected_sha:\n        raise Stop(\"E008 storage manifest",
                                          "    if False:\n        raise Stop(\"E008 storage manifest")]),
    ("B15", "storage manifest format", [('    if m.get("format") != STORAGE_FORMAT:', '    if False:')]),
    ("B16", "storage path: absolute path (both defences)",
     [('    if rel.startswith("/") or "\\\\" in rel or ".." in parts or ":" in rel or "" in parts:', '    if False:'),
      ('    if base not in phys.parents:', '    if False:')]),
    ("K1", "commit identity: strict string equality restored (the defect)",
     [('        p += commit_identity_problems(m.get("engineCommit"), commit, resolver)',
       '        if m.get("engineCommit") != commit:\n            p.append("engineCommit differs")')]),
    ("K2", "commit identity: an empty prefix is accepted",
     [('    if not isinstance(manifest_commit, str) or not manifest_commit:', '    if not isinstance(manifest_commit, str):'),
      ('SHORT_COMMIT = re.compile(r"[0-9a-f]{7,40}")', 'SHORT_COMMIT = re.compile(r"[0-9a-f]{0,40}")')]),
    ("K3", "commit identity: minimum length removed",
     [('SHORT_COMMIT = re.compile(r"[0-9a-f]{7,40}")', 'SHORT_COMMIT = re.compile(r"[0-9a-f]{1,40}")')]),
    ("K4", "commit identity: hex format and exact prefix both removed",
     [('    if not SHORT_COMMIT.fullmatch(manifest_commit):', '    if False:'),
      ('    if not bound_full.startswith(manifest_commit):', '    if False:')]),
    ("K5", "commit identity: exact prefix check removed",
     [('    if not bound_full.startswith(manifest_commit):', '    if False:')]),
    ("K6", "commit identity: substring instead of prefix",
     [('    if not bound_full.startswith(manifest_commit):', '    if manifest_commit not in bound_full:')]),
    ("K7", "commit identity: unique resolution removed",
     [('    if resolver is not None:\n        got = resolver(manifest_commit)', '    if False:\n        got = resolver(manifest_commit)')]),
    ("K8", "commit identity: the bound commit may be short",
     [('    if not isinstance(bound_full, str) or not FULL_COMMIT.fullmatch(bound_full):', '    if not isinstance(bound_full, str):')]),
    ("K9", "commit identity: engineDirty check removed",
     [('    if require_clean and m.get("engineDirty") is not False:', '    if False:')]),
    ("K10", "execution identity: Git HEAD check removed",
     [('    elif prov.get("commit") != bound:', '    elif False:')]),
    ("K11", "execution identity: JAR check removed",
     [('        if drv.sha256_file(Path(jar["path"])) != jar["sha256"]:', '        if False:')]),
    ("K12", "execution identity: clean checkout check removed",
     [('    if not prov.get("clean") or prov.get("autocrlf") != "false":\n        p.append("the checkout is not clean',
       '    if False:\n        p.append("the checkout is not clean')]),
    ("K13", "git resolver: unknown commit accepted",
     [('        return out if cp.returncode == 0 and FULL_COMMIT.fullmatch(out) else None', '        return out or short')]),
    ("B17", "storage path: fixture prefix convention (bound manifest SHA)",
     [('E008_STORAGE_SHA = "e178cb2c', 'E008_STORAGE_SHA = "e178cb2d')]),
    ("B8", "bindings frozen days", [("    if {k: spec[k] for k in FROZEN_DAYS} != FROZEN_DAYS or spec", "    if False or spec")]),
    ("B4", "E008 projection", [('isinstance(t.get("decisionBinding"), bool):', 'isinstance(t.get("decisionBinding"), (bool, type(None))):')]),
    ("T7", "arm B transitions", [('             for arm in ("B",) + tuple(THRESHOLDS)}', "             for arm in tuple(THRESHOLDS)}")]),
    ("F1", "scenario fill", [("            stop = stop or bool(bad)", "            stop = stop")]),
    ("I1", "projection isolation", [("            if any(f in str(k).lower() for f in FORBIDDEN_KEYS):", "            if False:")]),
    ("P1", "provenance", [("    if overall != expected_overall:", "    if False:")]),
    ("P2", "provenance", [("    if last > SEAL:", "    if False:")]),
    ("P3", "provenance", [("    if got != entry[\"sha256\"]:", "    if False:")]),
    ("P4", "provenance", [('    if run.get("strategy") != ref_configs[BASE]:', "    if False:")]),
    ("Q1", "P7 whitelist", [("        elif a.get(k) != b.get(k):", "        elif False:")]),
    ("Q2", "P7 exact values", [("            elif want is not None and b[k] != want:", "            elif False:")]),
    ("Q3", "P5 market facts", [('P5_COMPARED = ("facts", "quality", "candidates")', 'P5_COMPARED = ("quality", "candidates")')]),
    ("Q4", "P5 scores", [("        want = sa if None in sa else (sa[0] - removed[0], sa[1] - removed[1])", "        want = sb")]),
    ("Q5", "P4 rule results", [("        if (rr.get(CALL_RULE), rr.get(PUT_RULE)) != rp.RULE_RESULTS[k]:", "        if False:")]),
    ("Q6", "run identity", [("    if run.get(\"strategy\") != expected_strategy:", "    if False:")]),
    ("Q7", "run identity", [('    if require_clean and m.get("engineDirty") is not False:', "    if False:")]),
    ("S1", "R5 tolerance", [('dd[p]["X"] <= dd[p]["A"] + EPS', 'dd[p]["X"] <= dd[p]["A"]')]),
    ("S2", "R7a", [("F(105, 100) * oa + EPS", "F(110, 100) * oa + EPS")]),
    ("S3", "R7b sign", [("wa - F(5, 100) * abs(wa) - EPS", "wa - F(5, 100) * wa - EPS")]),
    ("S4", "R8a", [('"R8a": tot["combined"] - mx > EPS', '"R8a": tot["combined"] > EPS')]),
    ("S5", "R6", [("lo, hi = math.ceil(F(4, 5) * na)", "lo, hi = math.ceil(F(3, 4) * na)")]),
    ("S6", "R4", [("len(positive_cells) >= 3 and BASE in positive_cells", "len(positive_cells) >= 3")]),
    ("S7", "R3", [('tot["development"] > EPS and tot["reference"] > EPS', 'tot["development"] > EPS or tot["reference"] > EPS')]),
    ("S8", "classification", [('    if not r["R2"]:\n        return "NO ADVANTAGE"', '    if False:\n        return "NO ADVANTAGE"')]),
    ("S9", "classification", [('    if not r1_ok:\n        return "INVALID"', '    if False:\n        return "INVALID"')]),
    ("S10", "W10 availability", [("    if len(pnls) < 10:", "    if len(pnls) < 1:")]),
    ("S11", "R8a ties", [("key=lambda i: (-d_t[i], days[i]))\n    tot", "key=lambda i: (-d_t[i], [-ord(c) for c in days[i]]))\n    tot")]),
    ("S12", "P8", [('                if dec["filterEffect"] != -lost_net:', '                if dec["filterEffect"] != lost_net:')]),
    ("S13", "R1", [("            if got != _entries_of(cov, arm):", "            if False:")]),
    ("S14", "R1", [('    if parity.get("status") != "PASS":', "    if False:")]),
]


def run_mutant(mid, edits, src_dir):
    """KILLED only when the test run completes and reports failures or errors (not when it cannot start)."""
    with tempfile.TemporaryDirectory(prefix=f"e022-mut-{mid}-") as t:
        work = Path(t) / "scripts"
        shutil.copytree(src_dir, work, ignore=shutil.ignore_patterns("__pycache__"))
        for rel in NEEDED:
            (Path(t) / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO / rel, Path(t) / rel)
        path = work / TARGET
        text = path.read_text(encoding="utf-8")
        for old, new in edits:
            if text.count(old) != 1:
                return {"id": mid, "status": "BAD MUTANT", "detail": f"old text found {text.count(old)} times"}
            text = text.replace(old, new)
        path.write_text(text, encoding="utf-8", newline="\n")
        r = subprocess.run([sys.executable, "-B", "-m", "unittest", TESTS], cwd=work, capture_output=True, text=True)
        out = (r.stdout + r.stderr).strip().splitlines()
        ran = [x for x in out if x.startswith("Ran ")]
        tail = out[-1] if out else ""
        if r.returncode == 0:
            status = "SURVIVED"
        elif ran and tail.startswith("FAILED ("):
            status = "KILLED"
        else:
            status = "NOT RUN"
        res = {"id": mid, "status": status, "detail": f"{ran[-1] if ran else ''} {tail}".strip()}
        if status == "KILLED" and ran and ran[-1].startswith("Ran 0 "):
            # killed before any test method: record the exception so it can be checked to come from the mutation
            exc = [x for x in out if re.match(r"^[\w.]*(Error|Exception|Stop|Invalid)(?=\W|$)", x)]
            res["cause"] = exc[-1] if exc else None
        return res


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids")
    ap.add_argument("--out")
    args = ap.parse_args(argv)
    want = set(args.ids.split(",")) if args.ids else None
    t0 = time.time()
    results = []
    base = run_mutant("BASE", [], HERE)
    print(f"baseline (no mutation): {base['status']} {base['detail']}", flush=True)
    if base["status"] != "SURVIVED":
        print("the unmutated copy does not pass its tests: no mutant is meaningful", file=sys.stderr)
        return 2
    for mid, area, edits in MUTANTS:
        if want and mid not in want:
            continue
        res = run_mutant(mid, edits, HERE)
        res["area"] = area
        results.append(res)
        print(f"{mid:5} {area:28} {res['status']:10} {res['detail']}", flush=True)
    summary = {"mutants": len(results), "killed": sum(r["status"] == "KILLED" for r in results),
               "survived": [r["id"] for r in results if r["status"] == "SURVIVED"],
               "bad": [r["id"] for r in results if r["status"] in ("BAD MUTANT", "NOT RUN")],
               "seconds": round(time.time() - t0, 1)}
    print(json.dumps(summary))
    if args.out:
        with open(args.out, "x", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps({"results": results, "summary": summary}, indent=1) + "\n")
    return 2 if summary["bad"] else 1 if summary["survived"] else 0


if __name__ == "__main__":
    sys.exit(main())
