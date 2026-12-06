"""Synthetic tests for scripts/e008-add-information-value.py (E008 driver): batch reading, the check gates, seed
configs, create-only writes and the storage manifest. Fabricated records only; no JAR and no real file."""
import copy
import gzip
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("e008_driver", HERE / "e008-add-information-value.py")
drv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(drv)

D1, D2, R1, R2 = "2020-01-02", "2020-01-03", "2020-02-03", "2020-02-04"
DAYS = [D1, D2, R1, R2]
MSHA = "ab" * 32
CALL_ID = ("10:00:00", "CALL", 5050.0, 5060.0)
PUT_ID = ("10:05:00", "PUT", 4950.0, 4940.0)
MANIFEST = {"periods": {"development": [D1, D2], "reference": [R1, R2]}, "callRule": "call-add-weak",
            "putRule": "put-add-strong",
            "arms": {"C": [{"seedId": "C0000", "calls": {d: "C" * 61 for d in DAYS}}],
                     "D": [{"seedId": "D0000", "donors": {D1: D2, D2: D1, R1: R2, R2: R1}}]}}
ENTRIES = {"A": {D1: CALL_ID, D2: None, R1: None, R2: None}, "B": {D1: None, D2: None, R1: None, R2: None},
           "C0000": {D1: CALL_ID, D2: PUT_ID, R1: None, R2: None}, "D0000": {D1: None, D2: None, R1: CALL_ID, R2: None}}
COVERAGE = {"digests": {k: f"digest-{k}" for k in ENTRIES}, "v3": ENTRIES["A"], "armBEntries": ENTRIES["B"],
            "entries": {k: v for k, v in ENTRIES.items() if k[0] in "CD"},
            "binding": {"trades": [{"date": D1, "decisionBinding": True}]}}


def trade(date, ident, net=10.0):
    t, side, short, long_ = ident
    return {"date": date, "entryTime": t, "side": side, "shortStrike": short, "longStrike": long_, "entryFill": 0.75,
            "exitTime": "11:00:00", "exitReason": "TAKE_PROFIT", "exitFill": 0.65, "netPnl": net, "holdMinutes": 55,
            "callScore": 6, "putScore": 4, "ruleResults": {}}


def record(sid, **kw):
    r = {"format": drv.SEED_FORMAT, "seedId": sid, "arm": sid[0], "manifestSha256": MSHA, "configSha256": "cfg",
         "status": "COMPLETED", "dataHash": "data", "addOverride": {"digest": f"digest-{sid}"},
         "trades": [trade(d, e) for d, e in ENTRIES[sid].items() if e]}
    r.update(kw)
    return r


def write_batch(directory, records):
    directory.mkdir(parents=True, exist_ok=True)
    for r in records:
        (directory / f"{r['seedId']}.json.gz").write_bytes(gzip.compress(json.dumps(r).encode("utf-8")))
    return directory


class Batch(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="e008-drv-"))

    def cells(self, mutate=None):
        out = {}
        for cell in ("a1.0-b1.0", "a0.6-b0.6"):
            recs = [record(sid) for sid in ENTRIES]
            if mutate:
                recs = mutate(cell, recs)
            out[cell] = str(write_batch(self.tmp / cell, recs))
        return out

    def test_a_clean_batch_passes(self):
        rec = drv.check_record(COVERAGE, MANIFEST, MSHA, self.cells())
        self.assertEqual(rec["status"], "PASS")
        self.assertEqual(rec["cells"]["a1.0-b1.0"]["seeds"], 4)
        self.assertEqual(rec["cells"]["a1.0-b1.0"]["identities"], 3)

    def test_missing_seed_is_incomplete(self):
        rec = drv.check_record(COVERAGE, MANIFEST, MSHA,
                               self.cells(lambda c, rs: [r for r in rs if r["seedId"] != "D0000"]))
        self.assertEqual(rec["status"], "INCOMPLETE")
        self.assertIn("a1.0-b1.0 D0000", rec["missing"])

    def test_gates_stop(self):
        def digest(c, rs):
            rs[2]["addOverride"] = {"digest": "other"}
            return rs

        def cell_differs(c, rs):
            if c == "a0.6-b0.6":
                rs[2]["trades"] = rs[2]["trades"][:1]
            return rs

        def replay_differs(c, rs):
            rs[3]["trades"] = []
            return rs

        def cache(c, rs):
            rs[2]["trades"][0]["exitFill"] = 0.5
            return rs

        def config(c, rs):
            rs[1]["configSha256"] = "other"
            return rs

        for name, m in (("P7", digest), ("P5", cell_differs), ("replay", replay_differs), ("P6", cache),
                        ("configSha256", config)):
            with self.assertRaises(drv.Stop, msg=name) as e:
                drv.check_record(COVERAGE, MANIFEST, MSHA, self.cells(m))
            if name != "replay":
                self.assertIn(name, str(e.exception))
            for p in self.tmp.iterdir():
                for f in p.iterdir():
                    f.unlink()

    def test_read_batch_refuses_foreign_or_unfinished_files(self):
        d = write_batch(self.tmp / "x", [record("A")])
        self.assertEqual(sorted(drv.read_batch(d, MSHA)), ["A"])
        (d / "_session-A-1.json").write_text("{}", encoding="utf-8")
        self.assertEqual(sorted(drv.read_batch(d, MSHA)), ["A"])
        cases = [(".A.json.gz.tmp-1", b""), ("B.json.gz", gzip.compress(json.dumps(record("B", seedId="X")).encode())),
                 ("B.json.gz", gzip.compress(json.dumps(record("B", manifestSha256="00")).encode())),
                 ("B.json.gz", gzip.compress(json.dumps(record("B", status="FAILED")).encode())),
                 ("notes.txt", b"x")]
        for name, data in cases:
            (d / name).write_bytes(data)
            with self.assertRaises(drv.Stop, msg=name):
                drv.read_batch(d, MSHA)
            (d / name).unlink()


class Pieces(unittest.TestCase):
    def test_seed_override_matches_the_batch_runner_shape(self):
        o = drv.seed_override(MANIFEST, "D0000")
        self.assertEqual(o, {"mode": "SEEDED", "callRule": "call-add-weak", "putRule": "put-add-strong", "arm": "D",
                             "seedId": "D0000", "donors": MANIFEST["arms"]["D"][0]["donors"]})
        self.assertEqual(set(drv.seed_override(MANIFEST, "C0000")) - {"calls"},
                         {"mode", "callRule", "putRule", "arm", "seedId"})
        for bad in ("A", "C9999"):
            with self.assertRaises(drv.Invalid):
                drv.seed_override(MANIFEST, bad)
        with self.assertRaises(drv.Invalid):
            drv.seed_config({"strategyClass": "x", "settings": {}}, MANIFEST, "C0000")

    def test_periods_split_at_the_development_end(self):
        self.assertEqual(drv.periods_from_days(DAYS, D2), {"development": [D1, D2], "reference": [R1, R2]})
        self.assertEqual(drv.DEV_END, "2026-08-31")

    def test_manifest_sha_is_checked(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "m.json"
            p.write_bytes(b"{}\n")
            with self.assertRaises(drv.Stop):
                drv.read_manifest(p, "00" * 32)
            self.assertEqual(drv.read_manifest(p, drv.sha256_bytes(b"{}\n"))[1], {})

    def test_writes_are_create_only_and_lf(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "o.json"
            info = drv.write_json(p, {"b": drv.sc.F(1, 3), "a": [1, 2]})
            self.assertEqual(p.read_bytes(), b'{\n  "a": [\n    1,\n    2\n  ],\n  "b": "1/3"\n}\n')
            self.assertEqual(info["sha256"], drv.sha256_file(p))
            with self.assertRaises(FileExistsError):
                drv.write_json(p, {})

    def test_storage_manifest_lists_and_verifies(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t) / "r"
            (root / "c").mkdir(parents=True)
            content = b'{"format":"e008-seed-run/1","seedId":"C0000","status":"COMPLETED"}'
            raw = gzip.compress(content, mtime=0)
            (root / "c" / "C0000.json.gz").write_bytes(raw)
            m = drv.storage_manifest(root)
            self.assertEqual(m["files"], [{"path": "c/C0000.json.gz", "bytes": len(raw), "sha256": drv.sha256_bytes(raw),
                                           "contentSha256": drv.sha256_bytes(content), "format": "e008-seed-run/1",
                                           "seedId": "C0000", "status": "COMPLETED"}])
            self.assertEqual(drv.verify_storage(m, root), [])
            (root / "c" / "y.gz").write_bytes(raw[:12])
            self.assertEqual(drv.verify_storage(m, root), ["unlisted c/y.gz"])
            with self.assertRaises(drv.Stop):          # a damaged gzip file never enters a storage manifest
                drv.storage_manifest(root)
            (root / "c" / "y.gz").unlink()
            (root / "c" / "C0000.json.gz").write_bytes(raw[:-4])
            self.assertTrue(drv.verify_storage(m, root)[0].startswith("unreadable c/C0000.json.gz"))
            (root / "c" / "C0000.json.gz").write_bytes(gzip.compress(content, mtime=7))   # another physical file
            self.assertEqual(drv.verify_storage(m, root), ["recompressed, content identical c/C0000.json.gz"])
            (root / "c" / "C0000.json.gz").write_bytes(gzip.compress(content + b" ", mtime=0))
            self.assertEqual(drv.verify_storage(m, root), ["changed c/C0000.json.gz"])
            (root / "c" / "C0000.json.gz").unlink()
            self.assertIn("missing c/C0000.json.gz", drv.verify_storage(m, root))

    def test_parity_compares_everything_but_the_volatile_fields(self):
        t = {"date": "2020-01-02", "entryTime": "10:00:00", "side": "CALL", "netPnl": 12.5, "ruleResults": {"x": "TRUE"}}
        run = {"runId": "r1", "status": "COMPLETED", "startedAt": "s", "finishedAt": "f", "dataDates": ["2020-01-02"],
               "manifest": {"engineCommit": "a", "engineVersion": "v", "engineDirty": False, "dataHash": "h"},
               "details": {"trades": [dict(t)], "trace": [{"time": "10:00:00", "ruleResults": {"x": "TRUE"}}],
                           "dataErrors": []}}
        other = json.loads(json.dumps(run))
        other.update(runId="r2", startedAt="s2", finishedAt="f2")
        other["manifest"].update(engineCommit="b", engineDirty=True)
        self.assertEqual(drv.compare_runs(run, other, "full")["status"], "PASS")
        other["details"]["trace"][0]["ruleResults"]["x"] = "FALSE"           # an original rule result changed
        r = drv.compare_runs(run, other, "full")
        self.assertEqual(r["status"], "FAIL")
        self.assertEqual(r["firstMismatches"][0]["path"], "$.details.trace[0].ruleResults.x")
        other = json.loads(json.dumps(run))
        other["details"]["trades"][0]["extra"] = 1                            # an unregistered added field
        self.assertEqual(drv.compare_runs(run, other, "full")["status"], "FAIL")
        rec = {"status": "COMPLETED", "trades": [dict(t)], "dataDates": ["2020-01-02"], "dataErrors": [],
               "dataHash": "h", "addOverride": {"digest": "d"}}
        self.assertEqual(drv.compare_runs(run, rec, "trades")["status"], "PASS")
        rec["trades"][0]["netPnl"] = 12.0
        r = drv.compare_runs(run, rec, "trades")
        self.assertEqual((r["status"], r["mismatches"]), ("FAIL", 1))
        self.assertEqual(r["firstMismatches"][0]["path"], "$.trades[0].netPnl")
        rec2 = json.loads(json.dumps(rec))
        rec2["addOverride"]["digest"] = "e"
        rec["trades"][0]["netPnl"] = 12.0
        self.assertEqual(drv.compare_runs(rec, rec2, "trades")["firstMismatches"][0]["path"], "$.addOverrideDigest")

    def test_an_unexpected_error_is_never_reported_as_a_verdict(self):
        with tempfile.TemporaryDirectory() as t:
            bad = Path(t) / "x.json"
            bad.write_text("{}", encoding="utf-8")
            self.assertEqual(drv.main(["parity", "--gate", "P1", "--expected", str(bad), "--actual", str(bad),
                                       "--kind", "full", "--out", str(Path(t) / "o.json")]), 4)

    def test_score_inputs_refuse_a_config_that_does_not_match(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            cfg = t / "cfg.json"
            cfg.write_bytes(b'{"settings": {}}')
            batches = {c: str(write_batch(t / c, [record(sid) for sid in ENTRIES])) for c in drv.sc.CELLS}
            with self.assertRaises(drv.Stop):
                drv.score_inputs(COVERAGE, {"status": "PASS"}, MANIFEST, MSHA, batches,
                                 {c: str(cfg) for c in drv.sc.CELLS})

    def test_a_check_that_did_not_pass_becomes_a_stop(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            cfg = t / "cfg.json"
            cfg.write_bytes(b'{"settings": {}}')
            sha = drv.sha256_bytes(cfg.read_bytes())
            batches = {c: str(write_batch(t / c, [record(sid, configSha256=sha) for sid in ENTRIES]))
                       for c in drv.sc.CELLS}
            inputs = drv.score_inputs(COVERAGE, {"status": "INCOMPLETE"}, MANIFEST, MSHA, batches,
                                      {c: str(cfg) for c in drv.sc.CELLS})
            self.assertEqual(inputs["stops"], ["check status INCOMPLETE"])
            self.assertEqual(drv.sc.score(inputs)["classification"]["class"], "STOP")
            self.assertEqual(inputs["binding"], {D1: True})


if __name__ == "__main__":
    unittest.main()
