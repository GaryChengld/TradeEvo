"""Synthetic end-to-end check of E022 (design revision 1): the real JAR on synthetic 2020 data with injected
contaminated ADD points, four cells, arms A-E, through the CLI: configs, coverage, parity (G0, P1-P7) and scoring (P8,
R1-R8a). No real data is read. Skipped when the JAR or the JDK is missing.

Run from scripts/: python -B -m unittest test_e022_e2e
"""
import importlib.util
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
JAR = REPO / "tradeevo-app" / "target" / "tradeevo.jar"
JAVA = Path(os.environ.get("E008_JAVA", "C:/Program Files/Java/jdk-25.0.4.1/bin/java.exe"))
STRAT = REPO / "strategies" / "odte-spx-credit-spread"
E008 = STRAT / "experiments" / "E008"


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


e22 = _load("e022", "e022-add-threshold.py")
syn = _load("e008_synthetic", "e008-synthetic.py")
drv = e22.drv
CELLS = e22.CELLS


def java(*args):
    r = subprocess.run([str(JAVA), "-jar", str(JAR), *map(str, args)], cwd=REPO, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def contaminate(raw_dir, days):
    """Field-swap pattern: on two days the ADD of a few points holds that point's VIX (CONFIRMED); on one day a
    fractional ADD with a different VIX (SUSPECTED)."""
    out = []
    for d, minutes_, same in ((days[3], ("10:00", "10:01", "10:02"), True), (days[17], ("11:00",), True),
                              (days[20], ("12:30",), False)):
        p = raw_dir / f"{d}.json"
        j = json.loads(p.read_bytes())
        for pt in j["market_data"]["other_indexes_history"]:
            if pt["time"] in minutes_:
                pt["add"] = pt["vix"] if same else round(pt["vix"] + 0.37, 2)
                out.append((d, pt["time"], same))
        p.write_text(json.dumps(j), encoding="utf-8", newline="\n")
    return out


def entry(path):
    return {"path": str(path), "sha256": drv.sha256_file(path)}


@unittest.skipUnless(JAR.is_file() and JAVA.is_file(), "needs the built JAR and JDK 25")
class EndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = t = Path(tempfile.mkdtemp(prefix="e022-e2e-"))
        days = syn.write_dataset(t / "data", 24, seed=11)
        raw = t / "data" / "rawdata"
        cls.injected = contaminate(raw, days)
        cls.first, cls.last, cls.dev_end = days[0], days[-1], days[14]
        refs, v22 = {}, {}
        (t / "ref").mkdir()
        for cell in CELLS:
            src = STRAT / "odte-spx-credit-spread.json" if cell == e22.BASE else STRAT / "experiments" / "E004" / \
                f"{cell}.json"
            refs[cell] = t / "ref" / f"{cell}.json"
            shutil.copyfile(src, refs[cell])
            v22[cell] = E008 / ("odte-spx-credit-spread-v22.json" if cell == e22.BASE else f"v22-{cell}.json")
        assert e22.main(["configs", "--out-dir", str(t / "cand")] +
                        [a for c in CELLS for a in ("--ref", f"{c}={refs[c]}")]) == 0

        def run(cfg, out):
            code, txt = java("backtest", "--config", cfg, "--from", cls.first, "--to", cls.last, "--data-dir",
                             t / "data", "--out", out)
            assert code == 0, txt
            return next(Path(out).glob("*.json"))

        cls.v3 = {c: run(refs[c], t / "v3" / c) for c in CELLS}
        cls.v22 = {c: run(v22[c], t / "v22" / c) for c in CELLS}
        cls.rerun = {c: run(refs[c], t / "rerun" / c) for c in CELLS}
        cls.cand = {(a, c): run(t / "cand" / f"v{e22.VERSIONS[a]}-{c}.json", t / "cand-runs" / f"{a}-{c}")
                    for a in e22.THRESHOLDS for c in CELLS}
        names = sorted(p.name for p in raw.iterdir())
        overall = drv.sha256_bytes("".join(f"{n[:-5]}:{drv.sha256_file(raw / n)}\n" for n in names).encode())
        bindings = {"synthetic": True, "devEnd": cls.dev_end,
                    "rawData": {"dir": str(raw), "first": cls.first, "last": cls.last, "overall": overall},
                    "v3Runs": {c: entry(cls.v3[c]) for c in CELLS}, "v22Runs": {c: entry(cls.v22[c]) for c in CELLS},
                    "refConfigs": {c: entry(refs[c]) for c in CELLS}, "v22Configs": {c: entry(v22[c]) for c in CELLS},
                    "candConfigs": {f"{a}:{c}": entry(t / "cand" / f"v{e22.VERSIONS[a]}-{c}.json")
                                    for a in e22.THRESHOLDS for c in CELLS}}
        cls.bfile = t / "bindings.json"
        drv.write_json(cls.bfile, bindings)
        cls.bsha = drv.sha256_file(cls.bfile)
        cls.short_commit = json.loads(cls.v3[e22.BASE].read_bytes())["manifest"]["engineCommit"]
        # the expected FULL commit comes from the repository's object database, not from the run being verified
        cp = subprocess.run(["git", "-C", str(e22.REPO), "rev-parse", "--verify", cls.short_commit + "^{commit}"],
                            capture_output=True, text=True)
        assert cp.returncode == 0, f"engine commit {cls.short_commit} is not in this repository: {cp.stderr}"
        cls.commit = cp.stdout.strip()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def b(self):
        return ["--bindings", str(self.bfile), "--bindings-sha256", self.bsha]

    def cands(self, swap=None):
        out = []
        for (a, c), p in self.cand.items():
            out += ["--cand", f"{a}:{c}={(swap or {}).get((a, c), p)}"]
        return out

    def test_1_full_pipeline(self):
        t = self.tmp
        self.assertEqual(e22.main(["coverage", *self.b(), "--out", str(t / "coverage.json")]), 0)
        cov = json.loads((t / "coverage.json").read_bytes())
        csha = drv.sha256_file(t / "coverage.json")
        self.assertEqual(e22.forbidden_keys(cov), [])
        self.assertEqual(cov["devEnd"], self.dev_end)
        labels = {(p["date"], p["time"]): p["label"] for p in cov["contamination"]["points"]}
        for d, tm, same in self.injected:
            self.assertEqual(labels[(d, tm)], "CONFIRMED CONTAMINATION" if same else "SUSPECTED CONTAMINATION")
        self.assertGreater(sum(p["stepsUsing"] for p in cov["contamination"]["points"]), 0)
        changed = cov["reach"]["changedDays"]
        self.assertGreater(changed["C"]["combined"], 0)
        self.assertLessEqual(changed["C"]["combined"], changed["E"]["combined"] + 24)
        rerun = [a for c in CELLS for a in ("--rerun", f"{c}={self.rerun[c]}")]
        self.assertEqual(e22.main(["parity", *self.b(), "--coverage", str(t / "coverage.json"), "--coverage-sha256",
                                   csha, *self.cands(), *rerun, "--engine-commit", self.commit,
                                   "--out", str(t / "parity.json")]), 0)
        par = json.loads((t / "parity.json").read_bytes())
        self.assertEqual(par["status"], "PASS", par["failed"])
        self.assertFalse(par["engineCleanRequired"])          # the local JAR is built from a dirty tree
        for g in ("G0", "P1", "P2", "P3", "P4", "P5", "P6", "P7", "candidateRuns"):
            self.assertEqual(par["gates"][g]["status"], "PASS", (g, par["gates"][g]))
        self.assertGreater(par["gates"]["P5"]["detail"]["C"]["rows"], 24 * 61)
        psha = drv.sha256_file(t / "parity.json")
        code = e22.main(["score", *self.b(), "--coverage", str(t / "coverage.json"), "--coverage-sha256", csha,
                         "--parity", str(t / "parity.json"), "--parity-sha256", psha, *self.cands(),
                         "--out", str(t / "score.json")])
        rec = json.loads((t / "score.json").read_bytes())
        self.assertEqual(code, 0, rec.get("reason"))
        self.assertTrue(rec["R1"]["pass"])
        self.assertIn(rec["label"], ("ADVANTAGE", "MIXED", "NO ADVANTAGE"))
        for k, v in rec["P8"].items():
            f = {x: Fraction(str(v[x])) for x in ("filterEffect", "reselectionEffect", "totalDifference")}
            self.assertEqual(f["filterEffect"] + f["reselectionEffect"], f["totalDifference"], k)
        self.assertEqual(set(rec["P8"]), {f"{a}:{c}" for a in "CDE" for c in CELLS})
        # outputs are create-only
        self.assertEqual(e22.main(["coverage", *self.b(), "--out", str(t / "coverage.json")]), 2)

    def test_1b_real_engine_short_commit_against_the_independent_full_commit(self):
        self.assertRegex(self.short_commit, r"^[0-9a-f]{7,40}$")
        self.assertEqual(len(self.commit), 40)
        self.assertTrue(self.commit.startswith(self.short_commit))
        self.assertEqual(e22.commit_identity_problems(self.short_commit, self.commit, e22.git_resolver()), [])
        other = ("0" if self.commit[0] != "0" else "1") + self.commit[1:]
        self.assertNotEqual(e22.commit_identity_problems(self.short_commit, other, e22.git_resolver()), [])
        for cell, p in self.cand.items():
            m = json.loads(Path(p).read_bytes())["manifest"]
            self.assertEqual(e22.commit_identity_problems(m["engineCommit"], self.commit), [])

    def test_2_parity_stops_on_a_swapped_candidate_run(self):
        t = self.tmp
        out = t / "cov2.json"
        self.assertEqual(e22.main(["coverage", *self.b(), "--out", str(out)]), 0)
        rerun = [a for c in CELLS for a in ("--rerun", f"{c}={self.rerun[c]}")]
        swap = {("C", e22.BASE): self.cand[("D", e22.BASE)]}
        code = e22.main(["parity", *self.b(), "--coverage", str(out), "--coverage-sha256", drv.sha256_file(out),
                         *self.cands(swap), *rerun, "--out", str(t / "parity-bad.json")])
        self.assertEqual(code, 3)
        par = json.loads((t / "parity-bad.json").read_bytes())
        self.assertIn("candidateRuns", par["failed"])

    def test_3_bindings_tamper_stops_before_parse(self):
        t = self.tmp
        bad = json.loads(self.bfile.read_bytes())
        bad["v3Runs"][e22.BASE]["sha256"] = "0" * 64
        drv.write_json(t / "bindings-bad.json", bad)
        code = e22.main(["coverage", "--bindings", str(t / "bindings-bad.json"), "--bindings-sha256",
                         drv.sha256_file(t / "bindings-bad.json"), "--out", str(t / "cov-bad.json")])
        self.assertEqual(code, 3)
        self.assertFalse((t / "cov-bad.json").exists())

    def test_4_non_frozen_boundary_needs_synthetic_flag(self):
        t = self.tmp
        b = json.loads(self.bfile.read_bytes())
        b.pop("synthetic")
        drv.write_json(t / "bindings-real.json", b)
        code = e22.main(["coverage", "--bindings", str(t / "bindings-real.json"), "--bindings-sha256",
                         drv.sha256_file(t / "bindings-real.json"), "--out", str(t / "cov-real.json")])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
