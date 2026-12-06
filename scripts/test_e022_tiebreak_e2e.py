"""E022 tie-break mechanism through the real Java engine (design revision 2, section 22.1). Pure synthetic 2020 data;
no real market path, trade or economic result is read. Skipped when the JAR or the JDK is missing.

How the cases are built, without touching the engine, its trace or its decisions:
1. A synthetic dataset (e008-synthetic) is rewritten with ADD = 0 at every minute (no ADD point anywhere) and run
   through the real engine with trace on. That probe gives, per window step, the scores without ADD and each side's
   real strike selection and fill check.
2. On chosen days the minute ADD values are then set so that, by the engine's own scoring, v3 is TIED at an early
   step because of a weak ADD point (|ADD| = 100) and opens normally later (Case A), or is TIED and never opens all
   day (Case B); mirror cases use a weak negative ADD. Only ADD changes; every other market fact is the probe's.
3. v3, v22 and v23-v25 then run through the real engine on the final dataset, and E022's CLI covers, checks parity
   (G0, P1-P7) and scores (P8) them like the formal study.

Run from scripts/: python -B -m unittest test_e022_tiebreak_e2e
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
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
drv, rp, sc = e22.drv, e22.rp, e22.sc
CELLS = e22.CELLS
# option -> (ADD value, v3 code, code at T = 150)
OPTIONS = {"Z": (0, "0", "0"), "sC": (-600, "C", "C"), "sP": (600, "P", "P"), "wP": (100, "P", "0"),
           "wC": (-100, "C", "0")}


def java(*args):
    r = subprocess.run([str(JAVA), "-jar", str(JAR), *map(str, args)], cwd=REPO, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def set_add(raw_dir, day, values=None):
    """Minute ADD values: values[i] for every minute in (step i-1, step i]; before 10:00 the first step's value;
    after 15:00 the last one's. values=None: ADD 0 everywhere. Every point gets a finite ADD (none missing)."""
    p = raw_dir / f"{day}.json"
    j = json.loads(p.read_bytes())
    steps = [int(s[:2]) * 60 + int(s[3:]) for s in rp.STEPS]
    for pt in j["market_data"]["other_indexes_history"]:
        m = int(pt["time"][:2]) * 60 + int(pt["time"][3:])
        if values is None:
            pt["add"] = 0
        else:
            i = next((k for k, s in enumerate(steps) if m <= s), len(steps) - 1)
            pt["add"] = values[i]
    p.write_text(json.dumps(j), encoding="utf-8", newline="\n")


def plan_day(view, d, case):
    """Per-step options for one day, or None. case: ('earlier' | 'added', 'wP' | 'wC')."""
    kind, weak = case
    rows = view["rows"][d]

    def out(i, code):
        return rp.decide(rows[i], *rp.scores_with(rows[i], view, code), view)

    def both_none(i):
        return next((o for o in ("Z", "sC", "sP") if out(i, OPTIONS[o][1]) is None and out(i, OPTIONS[o][2]) is None),
                    None)

    want_side = "CALL" if weak == "wP" else "PUT"
    for j in range(len(rows) - 1):
        pre = [both_none(i) for i in range(j)]
        if None in pre:
            break                                    # an earlier step opens whatever ADD is: no later j works
        _, v3c, tc = OPTIONS[weak]
        e_t = out(j, tc)
        if out(j, v3c) is not None or e_t is None or e_t[1] != want_side or not e22._tied(rows[j], view, v3c):
            continue
        rest = []
        if kind == "added":
            for i in range(j + 1, len(rows)):
                o = next((o for o in ("Z", "sC", "sP") if out(i, OPTIONS[o][1]) is None), None)
                if o is None:
                    break
                rest.append(o)
            if len(rest) == len(rows) - j - 1:
                return pre + [weak] + rest, j, None
            continue
        for k in range(j + 1, len(rows)):
            opener = next((o for o in ("Z", "sC", "sP") if out(k, OPTIONS[o][1]) is not None), None)
            if opener is not None:
                return pre + [weak] + rest + [opener] + ["Z"] * (len(rows) - k - 1), j, k
            o = next((o for o in ("Z", "sC", "sP") if out(k, OPTIONS[o][1]) is None), None)
            if o is None:
                break
            rest.append(o)
    return None


def entry(path):
    return {"path": str(path), "sha256": drv.sha256_file(path)}


@unittest.skipUnless(JAR.is_file() and JAVA.is_file(), "needs the built JAR and JDK 25")
class TieBreakEngine(unittest.TestCase):
    CASES = {"A_earlierCall": ("earlier", "wP"), "A_mirror_earlierPut": ("earlier", "wC"),
             "B_addedCall": ("added", "wP"), "B_mirror_addedPut": ("added", "wC")}

    @classmethod
    def setUpClass(cls):
        cls.tmp = t = Path(tempfile.mkdtemp(prefix="e022-tie-"))
        days = syn.write_dataset(t / "data", 40, seed=23)
        raw = t / "data" / "rawdata"
        for d in days:
            set_add(raw, d)
        cls.first, cls.last, cls.dev_end = days[0], days[-1], days[24]
        v3cfg = STRAT / "odte-spx-credit-spread.json"
        code, txt = java("backtest", "--config", v3cfg, "--from", cls.first, "--to", cls.last, "--data-dir",
                         t / "data", "--out", t / "probe")
        assert code == 0, txt
        probe = json.loads(next((t / "probe").glob("*.json")).read_bytes())
        view = rp.outcome_free_view(probe)
        cls.plans, used = {}, set()
        for name, case in cls.CASES.items():
            for d in view["validDays"]:
                if d in used:
                    continue
                plan = plan_day(view, d, case)
                if plan:
                    cls.plans[name] = {"day": d, "options": plan[0], "j": plan[1], "k": plan[2]}
                    used.add(d)
                    break
        for name, p in cls.plans.items():
            set_add(raw, p["day"], [OPTIONS[o][0] for o in p["options"]])
        refs, v22 = {}, {}
        (t / "ref").mkdir()
        for cell in CELLS:
            src = v3cfg if cell == e22.BASE else STRAT / "experiments" / "E004" / f"{cell}.json"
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
        b = {"synthetic": True, "devEnd": cls.dev_end,
             "rawData": {"dir": str(raw), "first": cls.first, "last": cls.last, "overall": overall,
                         "files": len(names)},
             "v3Runs": {c: entry(cls.v3[c]) for c in CELLS}, "v22Runs": {c: entry(cls.v22[c]) for c in CELLS},
             "refConfigs": {c: entry(refs[c]) for c in CELLS}, "v22Configs": {c: entry(v22[c]) for c in CELLS},
             "candConfigs": {f"{a}:{c}": entry(t / "cand" / f"v{e22.VERSIONS[a]}-{c}.json")
                             for a in e22.THRESHOLDS for c in CELLS},
             "code": e22.code_binding()}
        bfile = t / "bindings.json"
        drv.write_json(bfile, b)
        bargs = ["--bindings", str(bfile), "--bindings-sha256", drv.sha256_file(bfile)]
        cls.cov_code = e22.main(["coverage", *bargs, "--out", str(t / "coverage.json")])
        cls.cov = json.loads((t / "coverage.json").read_bytes())
        csha = drv.sha256_file(t / "coverage.json")
        cands = [a for (arm, c), p in cls.cand.items() for a in ("--cand", f"{arm}:{c}={p}")]
        rerun = [a for c in CELLS for a in ("--rerun", f"{c}={cls.rerun[c]}")]
        cls.par_code = e22.main(["parity", *bargs, "--coverage", str(t / "coverage.json"), "--coverage-sha256", csha,
                                 *cands, *rerun, "--out", str(t / "parity.json")])
        cls.par = json.loads((t / "parity.json").read_bytes())
        cls.score_code = e22.main(["score", *bargs, "--coverage", str(t / "coverage.json"), "--coverage-sha256",
                                   csha, "--parity", str(t / "parity.json"), "--parity-sha256",
                                   drv.sha256_file(t / "parity.json"), *cands, "--out", str(t / "score.json")])
        cls.score = json.loads((t / "score.json").read_bytes())
        cls.runs = {k: json.loads(p.read_bytes()) for k, p in
                    {("A", e22.BASE): cls.v3[e22.BASE], ("C", e22.BASE): cls.cand[("C", e22.BASE)]}.items()}

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def row(self, arm, d, step):
        return next(r for r in self.runs[(arm, e22.BASE)]["details"]["trace"]
                    if r["date"] == d and rp.hms(r["time"]) == rp.HMS[step])

    def test_0_every_case_was_constructed(self):
        self.assertEqual(sorted(self.plans), sorted(self.CASES), "a mechanism could not be constructed")
        for name, p in sorted(self.plans.items()):
            a, c = self.row("A", p["day"], p["j"]), self.row("C", p["day"], p["j"])
            print(f"CASE {name}: day {p['day']} tie step {rp.HMS[p['j']]} v3 call/put {a['callScore']}/{a['putScore']} "
                  f"({a['reason']}), v23 {c['callScore']}/{c['putScore']} {c['decision']} {c['side']}; v3 entry "
                  f"{self.cov['entries']['A'][p['day']]}; v23 entry {self.cov['entries']['C'][p['day']]}",
                  file=sys.stderr)

    def test_1_pipeline_passes(self):
        self.assertEqual(self.cov_code, 0)
        self.assertEqual(self.par_code, 0, self.par.get("failed"))
        for g in ("G0", "P1", "P2", "P3", "P4", "P5", "P6", "P7", "candidateRuns"):
            self.assertEqual(self.par["gates"][g]["status"], "PASS", g)
        self.assertEqual(self.score_code, 0, self.score.get("reason"))
        self.assertTrue(self.score["R1"]["pass"])

    def check_tie_step(self, p, side):
        d, j = p["day"], p["j"]
        a, c = self.row("A", d, j), self.row("C", d, j)
        self.assertEqual(a["decision"], "NO_TRADE")
        self.assertEqual(a["reason"], "TIED_SCORES")
        self.assertEqual(a["callScore"], a["putScore"])
        self.assertEqual(c["decision"], "OPEN")
        self.assertEqual(c["side"], side)
        weak_rule = e22.PUT_RULE if side == "CALL" else e22.CALL_RULE
        self.assertEqual(a["ruleResults"][weak_rule], "TRUE")
        self.assertEqual(c["ruleResults"][weak_rule], "FALSE")
        other = {k: v for k, v in a["ruleResults"].items() if k not in (e22.CALL_RULE, e22.PUT_RULE)}
        self.assertEqual(other, {k: v for k, v in c["ruleResults"].items() if k not in (e22.CALL_RULE, e22.PUT_RULE)})
        weak_score = "putScore" if side == "CALL" else "callScore"
        strong_score = "callScore" if side == "CALL" else "putScore"
        self.assertEqual(a[weak_score] - c[weak_score], 1)
        self.assertEqual(a[strong_score], c[strong_score])
        self.assertEqual(a["facts"], c["facts"])
        self.assertEqual(a["facts"]["add"], 100 if side == "CALL" else -100)

    def check_earlier(self, name, side):
        p = self.plans[name]
        d = p["day"]
        self.check_tie_step(p, side)
        v3 = self.cov["entries"]["A"][d]
        x = self.cov["entries"]["C"][d]
        self.assertEqual(v3[0], rp.HMS[p["k"]])
        self.assertEqual(x[0], rp.HMS[p["j"]])
        self.assertLess(x[0], v3[0])
        self.assertEqual(x[1], side)
        self.assertEqual(self.cov["transitions"]["C"][d], "keptDisplacedByEarlier")
        self.assertFalse(self.cov["lostAtEntryStep"]["C"][d])      # not an illegal disappearance
        for arm in "CDE":                                            # |ADD| 100 is neutral under every threshold
            self.assertEqual(self.cov["entries"][arm][d], x)
        for cell in CELLS:                                           # engine identity in all four pricing cells
            run = json.loads(self.cand[("C", cell)].read_bytes())
            t = sc.by_day(run["details"]["trades"], self.cov["validDays"])[d]
            self.assertEqual(list(sc.identity(t)), x, cell)
            base = json.loads(self.v3[cell].read_bytes())
            self.assertEqual(list(sc.identity(sc.by_day(base["details"]["trades"], self.cov["validDays"])[d])), v3)
        self.assertGreaterEqual(self.score["P8"][f"C:{e22.BASE}"]["v3TradeTransitions"]["notBinding"]
                                ["replacedByEarlierOpen"], 1)

    def check_added(self, name, side):
        p = self.plans[name]
        d = p["day"]
        self.check_tie_step(p, side)
        self.assertIsNone(self.cov["entries"]["A"][d])
        x = self.cov["entries"]["C"][d]
        self.assertEqual((x[0], x[1]), (rp.HMS[p["j"]], side))
        self.assertEqual(self.cov["transitions"]["C"][d], "addedTradeDay")
        for cell in CELLS:
            run = json.loads(self.cand[("C", cell)].read_bytes())
            self.assertEqual(list(sc.identity(sc.by_day(run["details"]["trades"], self.cov["validDays"])[d])), x)
            base = json.loads(self.v3[cell].read_bytes())
            self.assertNotIn(d, sc.by_day(base["details"]["trades"], self.cov["validDays"]))

    def test_2_case_a_earlier_call(self):
        self.check_earlier("A_earlierCall", "CALL")

    def test_3_case_a_mirror_earlier_put(self):
        self.check_earlier("A_mirror_earlierPut", "PUT")

    def test_4_case_b_added_call(self):
        self.check_added("B_addedCall", "CALL")

    def test_5_case_b_mirror_added_put(self):
        self.check_added("B_mirror_addedPut", "PUT")

    def test_6_decomposition_assigns_the_cases_to_reselection(self):
        """X - A = (F - A) + (X - F) per day; the constructed days have no lost v3 trade, so F = A there and their
        whole difference is reselection."""
        days = self.cov["validDays"]
        for cell in CELLS:
            a = json.loads(self.v3[cell].read_bytes())["details"]["trades"]
            x = json.loads(self.cand[("C", cell)].read_bytes())["details"]["trades"]
            lost = self.cov["lostAtEntryStep"]["C"]
            ab, xb = sc.by_day(a, days), sc.by_day(x, days)
            for p in self.plans.values():
                d = p["day"]
                na = sc.money(ab[d]["netPnl"]) if d in ab else 0
                nx = sc.money(xb[d]["netPnl"]) if d in xb else 0
                f = 0 if lost.get(d) else na
                self.assertEqual((f - na) + (nx - f), nx - na)
                self.assertEqual(f - na, 0, (cell, d))
            dec = sc.decomposition(a, x, lost, self.cov["periods"])
            self.assertEqual(dec["filterEffect"] + dec["reselectionEffect"], dec["totalDifference"])


if __name__ == "__main__":
    unittest.main()
