"""Synthetic end-to-end check of E008 (design revision 1): the real JAR on synthetic 2020 data, four cells, arms A to
D, against the independent Python replay. No real data is read. Skipped when the JAR or the JDK is missing.

Covered: manifest from the run's valid days, coverage, batch runs, P3 (v22 full CLI = batch NONE), P4 (full CLI seed
config = batch seed), P5 (cells), P6 (cache), P7 (directions), engine = replay, scoring, the storage manifest.
"""
import importlib.util
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
JAR = REPO / "tradeevo-app" / "target" / "tradeevo.jar"
JAVA = Path(os.environ.get("E008_JAVA", "C:/Program Files/Java/jdk-25.0.4.1/bin/java.exe"))
E008 = REPO / "strategies" / "odte-spx-credit-spread" / "experiments" / "E008"
V3 = REPO / "strategies" / "odte-spx-credit-spread" / "odte-spx-credit-spread.json"
TAGS = {"a1.0-b1.0": None, "a0.6-b0.6": "a0.6-b0.6", "a0.6-b1.0": "a0.6-b1.0", "a1.0-b0.6": "a1.0-b0.6"}


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


drv = _load("e008_driver", "e008-add-information-value.py")
syn = _load("e008_synthetic", "e008-synthetic.py")
ECON = ("date", "entryTime", "side", "shortStrike", "longStrike", "entryFill", "exitTime", "exitReason", "exitFill",
        "netPnl")


def java(*args):
    r = subprocess.run([str(JAVA), "-jar", str(JAR), *map(str, args)], cwd=REPO, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


@unittest.skipUnless(JAR.is_file() and JAVA.is_file(), "needs the built JAR and JDK 25")
class EndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="e008-e2e-"))
        t = cls.tmp
        days = syn.write_dataset(t / "data", 24, seed=11)
        cls.first, cls.last, cls.dev_end = days[0], days[-1], days[14]
        base_cfg = json.loads(V3.read_text(encoding="utf-8"))
        (t / "v3.json").write_text(json.dumps(base_cfg), encoding="utf-8")
        code, out = java("backtest", "--config", t / "v3.json", "--from", cls.first, "--to", cls.last,
                         "--data-dir", t / "data", "--out", t / "v3run")
        assert code == 0, out
        cls.run_path = next((t / "v3run").glob("*.json"))
        assert drv.main(["manifest", "--run", str(cls.run_path), "--out", str(t / "manifest.json"),
                         "--dev-end", cls.dev_end, "--n-seeds", "3"]) == 0
        cls.msha = drv.sha256_file(t / "manifest.json")
        cls.manifest = json.loads((t / "manifest.json").read_bytes())
        assert drv.main(["coverage", "--run", str(cls.run_path), "--manifest", str(t / "manifest.json"),
                         "--manifest-sha256", cls.msha, "--out", str(t / "coverage.json")]) == 0
        cls.coverage = json.loads((t / "coverage.json").read_bytes())
        cls.batch = {}
        for cell in TAGS:
            for arm in "ABCD":
                code, out = java("e008-batch", "--config", E008 / f"research-{cell}.json", "--manifest",
                                 t / "manifest.json", "--manifest-sha256", cls.msha, "--arm", arm, "--seeds", "all",
                                 "--from", cls.first, "--to", cls.last, "--data-dir", t / "data",
                                 "--out", t / "batch" / cell)
                assert code == 0, (cell, arm, out)
            cls.batch[cell] = t / "batch" / cell

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def batch_args(self):
        return [a for cell, d in self.batch.items() for a in ("--batch", f"{cell}={d}")]

    def record(self, cell, sid):
        return drv.load_json(self.batch[cell] / f"{sid}.json.gz")

    def test_check_passes_every_gate(self):
        out = self.tmp / "check.json"
        code = drv.main(["check", "--coverage", str(self.tmp / "coverage.json"), "--manifest",
                         str(self.tmp / "manifest.json"), "--manifest-sha256", self.msha, "--out", str(out),
                         *self.batch_args()])
        rec = json.loads(out.read_bytes())
        self.assertEqual(code, 0, rec)
        self.assertEqual(rec["status"], "PASS")
        # the synthetic data must exercise the mechanism: v3 trades and distinct seed sequences
        self.assertGreaterEqual(sum(1 for v in self.coverage["v3"].values() if v), 3)
        self.assertGreaterEqual(self.coverage["arms"]["C"]["summary"]["uniqueSequences"], 2)
        self.assertGreaterEqual(self.coverage["binding"]["counts"]["combined"]["all"]["triggered"], 1)
        self.assertEqual(rec["cells"]["a1.0-b1.0"]["seeds"], 8)
        self.assertEqual(set(rec["gates"].values()), {"pass"})

    def test_arm_a_reproduces_v3_and_arm_b_reproduces_v22(self):
        v3 = drv.load_json(self.run_path)
        a = self.record("a1.0-b1.0", "A")
        self.assertEqual([{k: t[k] for k in ECON} for t in a["trades"]],
                         [{k: t[k] for k in ECON} for t in v3["details"]["trades"]])
        for cell, tag in TAGS.items():
            v22 = json.loads((E008 / ("odte-spx-credit-spread-v22.json" if tag is None else f"v22-{tag}.json"))
                             .read_text(encoding="utf-8"))
            v22["settings"]["trace"] = False
            p = self.tmp / f"v22-{cell}.json"
            p.write_text(json.dumps(v22), encoding="utf-8")
            code, out = java("backtest", "--config", p, "--from", self.first, "--to", self.last,
                             "--data-dir", self.tmp / "data", "--out", self.tmp / f"v22run-{cell}")
            self.assertEqual(code, 0, out)
            run = drv.load_json(next((self.tmp / f"v22run-{cell}").glob("*.json")))
            b = self.record(cell, "B")
            self.assertEqual([{k: t[k] for k in ECON} for t in b["trades"]],
                             [{k: t[k] for k in ECON} for t in run["details"]["trades"]], cell)

    def test_full_cli_seed_runs_equal_the_batch(self):
        for sid in ("C0001", "D0002"):
            cell = "a0.6-b0.6"
            cfg = self.tmp / f"seed-{sid}.json"
            self.assertEqual(drv.main(["seed-config", "--config", str(E008 / f"research-{cell}.json"), "--manifest",
                                       str(self.tmp / "manifest.json"), "--seed", sid, "--out", str(cfg)]), 0)
            code, out = java("backtest", "--config", cfg, "--from", self.first, "--to", self.last,
                             "--data-dir", self.tmp / "data", "--out", self.tmp / f"cli-{sid}")
            self.assertEqual(code, 0, out)
            run = drv.load_json(next((self.tmp / f"cli-{sid}").glob("*.json")))
            rec = self.record(cell, sid)
            self.assertEqual(run["details"]["trades"], rec["trades"], sid)
            self.assertEqual(run["details"]["addOverride"]["digest"], rec["addOverride"]["digest"])

    def test_replay_digests_and_entries_match_the_engine(self):
        for sid in ("A", "B", "C0000", "C0002", "D0000", "D0001"):
            rec = self.record("a1.0-b1.0", sid)
            self.assertEqual(rec["addOverride"]["digest"], self.coverage["digests"][sid], sid)

    def test_scoring_runs_and_classifies(self):
        check = self.tmp / "check-for-score.json"
        drv.main(["check", "--coverage", str(self.tmp / "coverage.json"), "--manifest",
                  str(self.tmp / "manifest.json"), "--manifest-sha256", self.msha, "--out", str(check),
                  *self.batch_args()])
        out = self.tmp / "score.json"
        cfgs = [a for cell in TAGS for a in ("--config", f"{cell}={E008 / f'research-{cell}.json'}")]
        code = drv.main(["score", "--coverage", str(self.tmp / "coverage.json"), "--check", str(check),
                         "--manifest", str(self.tmp / "manifest.json"), "--manifest-sha256", self.msha,
                         "--out", str(out), "--summary-out", str(self.tmp / "score-summary.json"),
                         *self.batch_args(), *cfgs])
        self.assertEqual(code, 0)
        rec = json.loads(out.read_bytes())
        self.assertEqual(sorted(rec["perSeed"]["a0.6-b1.0"]["D"]), ["D0000", "D0001", "D0002"])
        summ = json.loads((self.tmp / "score-summary.json").read_bytes())
        self.assertNotIn("perSeed", summ)
        self.assertEqual(summ["fullRecord"]["sha256"], drv.sha256_file(out))
        self.assertEqual(summ["classification"], rec["classification"])
        self.assertIn(rec["classification"]["class"], (drv.sc.POSITIVE, drv.sc.NEGATIVE, drv.sc.MIXED,
                                                       drv.sc.NONE_SHOWN))
        d = rec["decomposition"]["a1.0-b1.0"]
        self.assertEqual(drv.sc.F(d["filterEffect"]) + drv.sc.F(d["reselectionEffect"]),
                         drv.sc.F(d["totalDifference"]))
        self.assertEqual(drv.main(["score", "--coverage", str(self.tmp / "coverage.json"), "--check", str(check),
                                   "--manifest", str(self.tmp / "manifest.json"), "--manifest-sha256", self.msha,
                                   "--out", str(out), *self.batch_args(), *cfgs]), 2)   # create-only

    def test_scenario_fill_coverage_and_the_parity_command(self):
        sf = self.coverage["scenarioFill"]
        self.assertEqual(sorted(sf["cells"]), sorted(TAGS))
        self.assertFalse(sf["stop"])
        for cell in ("a0.6-b0.6", "a0.6-b1.0"):
            self.assertEqual(sf["cells"][cell]["entryMultiplier"], 0.6)
            self.assertLessEqual(sf["cells"][cell]["reachable"]["invalid"], sf["cells"][cell]["theoretical"]["invalid"])
        # P1 in miniature: a second full CLI v3 run equals the first except the volatile fields
        code, out = java("backtest", "--config", self.tmp / "v3.json", "--from", self.first, "--to", self.last,
                         "--data-dir", self.tmp / "data", "--out", self.tmp / "v3run-again")
        self.assertEqual(code, 0, out)
        again = next((self.tmp / "v3run-again").glob("*.json"))
        self.assertEqual(drv.main(["parity", "--gate", "P1", "--expected", str(self.run_path), "--actual", str(again),
                                   "--kind", "full", "--out", str(self.tmp / "p1.json")]), 0)
        p1 = json.loads((self.tmp / "p1.json").read_bytes())
        self.assertEqual((p1["status"], p1["mismatches"]), ("PASS", 0))
        self.assertGreater(p1["compared"]["traceRows"][0], 0)
        # P2 in miniature: batch REAL (arm A) against the CLI v3 run, trade view
        self.assertEqual(drv.main(["parity", "--gate", "P2", "--expected", str(self.run_path), "--actual",
                                   str(self.batch["a1.0-b1.0"] / "A.json.gz"), "--kind", "trades",
                                   "--out", str(self.tmp / "p2.json")]), 0)
        # Arm B, where it differs from v3, fails the same comparison
        if self.coverage["armBEntries"] != self.coverage["v3"]:
            self.assertEqual(drv.main(["parity", "--gate", "X", "--expected", str(self.run_path), "--actual",
                                       str(self.batch["a1.0-b1.0"] / "B.json.gz"), "--kind", "trades",
                                       "--out", str(self.tmp / "px.json")]), 3)

    def test_storage_manifest_detects_a_change(self):
        out = self.tmp / "storage.json"
        self.assertEqual(drv.main(["storage", "--root", str(self.tmp / "batch"), "--out", str(out)]), 0)
        self.assertEqual(drv.main(["storage", "--verify", str(out), "--root", str(self.tmp / "batch")]), 0)
        victim = self.tmp / "batch" / "a0.6-b1.0" / "C0000.json.gz"
        data = victim.read_bytes()
        try:
            victim.write_bytes(data + b"x")
            self.assertEqual(drv.main(["storage", "--verify", str(out), "--root", str(self.tmp / "batch")]), 3)
        finally:
            victim.write_bytes(data)


if __name__ == "__main__":
    unittest.main()
