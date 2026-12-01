import contextlib
import copy
import importlib.util
import io
import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

SCRIPT = Path(__file__).parent / "compare-entry-candidate.py"
CELL_VALUES = [0.6, 0.8, 1.2]


def load_module():
    spec = importlib.util.spec_from_file_location("compare_entry_candidate", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def trade(day, time="10:00:00", side="CALL", em=100.0, init=0.7, d30=0.7, d60=0.8, d120=0.8,
          otm=True, pnl=10.0, breached=False):
    """One trade. `init` is the initial distance in EM; the strikes follow from it."""
    spx = 6800.0
    short = spx + init * em if side == "CALL" else spx - init * em
    return {
        "date": day, "side": side, "entryTime": time, "shortStrike": short, "spxAtEntry": spx,
        "entryEmPts": em, "distanceAt30mEm": d30, "distanceAt60mEm": d60, "distanceAt120mEm": d120,
        "closeOtm": otm, "closeDistanceEm": 0.5 if otm else -0.1, "horizonBreached": breached,
        "horizonMaeEm": 0.4, "horizonMinDistanceEm": 0.3, "nearShortBarCount": 2,
        "netPnl": pnl, "exitReason": "TAKE_PROFIT", "shortDelta": 0.1,
    }


def make_run(trades, version=3, entry_start="10:00", scenario=None, commit="c1", dirty=False,
             data="d1", pricing="p1"):
    assumptions = {"pricingHash": pricing}
    settings = {"entryStart": entry_start, "entryEnd": "15:00", "scoreThreshold": 5,
                "trace": scenario is None}
    if scenario is not None:
        assumptions["priceScenario"] = {"entryMultiplier": scenario, "markMultiplier": scenario}
        settings["priceScenario"] = {"entryMultiplier": scenario, "markMultiplier": scenario}
    return {"strategy": {"id": "s", "version": version, "settings": settings,
                         "rules": [{"name": "r1", "rule": "Compare", "params": {"value": 0}}]},
            "manifest": {"engineCommit": commit, "engineDirty": dirty, "dataHash": data,
                         "assumptions": assumptions},
            "details": {"trades": copy.deepcopy(trades), "days": [{}] * 10}}


def build(dev_matched, dev_others=(), ref_matched=(), ref_others=()):
    """Control and candidate trades.

    A matched entry is (control kwargs, candidate kwargs or None for no candidate trade): the control
    trade is at 10:00, the candidate trade at 10:30 on the same date. An other entry is one kwargs dict
    for a control trade at 10:30 that the candidate repeats unchanged.
    """
    control, candidate = [], []
    for start, matched, others in [(date(2026, 4, 1), dev_matched, dev_others),
                                   (date(2026, 9, 1), ref_matched, ref_others)]:
        day = start
        for ctrl_kw, cand_kw in matched:
            ds = day.isoformat()
            control.append(trade(ds, "10:00:00", **ctrl_kw))
            if cand_kw is not None:
                candidate.append(trade(ds, "10:30:00", **{**ctrl_kw, **cand_kw}))
            day += timedelta(days=1)
        for kw in others:
            t = trade(day.isoformat(), "10:30:00", **kw)
            control.append(t)
            candidate.append(copy.deepcopy(t))
            day += timedelta(days=1)
    return control, candidate


def runs_for(control_trades, candidate_trades, cells=False):
    control = make_run(control_trades, 3, "10:00")
    candidate = make_run(candidate_trades, 4, "10:30")
    extra = []
    if cells:
        for a in CELL_VALUES:
            extra.append(make_run(control_trades, 3, "10:00", scenario=a))
            extra.append(make_run(candidate_trades, 4, "10:30", scenario=a))
    return control, candidate, extra


def near_flags(n, count):
    """d60 kwargs: the first `count` of n trades are near the strike."""
    return [{"d60": 0.4} if i < count else {"d60": 0.8} for i in range(n)]


def analyse(m, control_trades, candidate_trades, cells=False, start="10:30"):
    control, candidate, extra = runs_for(control_trades, candidate_trades, cells)
    return m.analyse(control, candidate, extra, start)


def failed(report):
    return [name for name, ok, _ in report["checks"] if not ok]


def pending_world(n_matched=50, n_others=19, near=13, lift=0.1):
    """Candidate 60-minute distances are larger by `lift` and no longer near the strike."""
    ctrl = near_flags(n_matched, near)
    matched = [(c, {"d60": c["d60"] + lift if c["d60"] > 0.5 else 0.9}) for c in ctrl]
    return build(matched, [{} for _ in range(n_others)])


class VerdictTest(unittest.TestCase):
    def setUp(self):
        self.m = load_module()

    def test_identical_outcomes_inconclusive(self):
        ctrl = near_flags(50, 13)
        control, _ = build([(c, {}) for c in ctrl], [{} for _ in range(19)])
        for t in control[:5]:
            t["closeOtm"] = False  # 5 of 69 in the money at the close, in both runs
        # the candidate repeats the control outcomes exactly, only later
        candidate = [dict(t, entryTime="10:30:00") for t in control]
        control_trades = control
        report = analyse(self.m, control_trades, candidate)
        self.assertEqual(failed(report), [])
        dev = report["dev"]
        self.assertEqual(dev["criteria"][1], {"pass": False, "wrong": False, "detail": dev["criteria"][1]["detail"]})
        self.assertTrue(dev["criteria"][3]["pass"])
        self.assertFalse(dev["criteria"][2]["pass"])
        self.assertFalse(dev["criteria"][2]["wrong"])
        self.assertEqual(report["verdict"], "INCONCLUSIVE")

    def test_pending_validation_when_all_pass(self):
        control, candidate = pending_world()
        report = analyse(self.m, control, candidate)
        self.assertEqual(failed(report), [])
        for n in range(1, 6):
            self.assertTrue(report["dev"]["criteria"][n]["pass"], n)
        self.assertEqual(report["dev"]["pairs"]["60"]["better"], 50)
        self.assertEqual(report["verdict"], "PENDING_VALIDATION")

    def test_rejected_when_near_strike_rate_higher(self):
        ctrl = near_flags(50, 13)
        cand = [{"d60": 0.4}] * 14 + [{"d60": 0.9}] * 36  # 14 / 69 near against 13 / 69
        control, candidate = build(list(zip(ctrl, cand)), [{} for _ in range(19)])
        report = analyse(self.m, control, candidate)
        crit = report["dev"]["criteria"]
        self.assertTrue(crit[2]["pass"])  # better pairs outnumber worse ones
        self.assertFalse(crit[1]["pass"])
        self.assertTrue(crit[1]["wrong"])
        self.assertEqual(report["verdict"], "REJECTED")

    def test_rejected_when_more_worse_pairs(self):
        ctrl = [{"d60": 0.8}] * 50
        cand = [{"d60": 0.6}] * 10 + [{"d60": 0.9}] * 5 + [{"d60": 0.8}] * 35
        control, candidate = build(list(zip(ctrl, cand)), [{} for _ in range(19)])
        report = analyse(self.m, control, candidate)
        pairs = report["dev"]["pairs"]["60"]
        self.assertEqual((pairs["better"], pairs["worse"], pairs["tie"]), (5, 10, 35))
        self.assertTrue(report["dev"]["criteria"][2]["wrong"])
        self.assertEqual(report["verdict"], "REJECTED")

    def test_exact_fraction_not_rounded(self):
        m = self.m
        self.assertEqual(m.compare_fractions(13, 69, 13, 69), 0)
        self.assertEqual(m.compare_fractions(14, 69, 13, 69), 1)
        # 12 / 64 = 18.75 % and 13 / 69 = 18.84 % both display as 18.8 %, but 12 / 64 is lower
        self.assertEqual(m.compare_fractions(12, 64, 13, 69), -1)
        # the same through the criteria: five candidate trades have no 60-minute value
        ctrl = near_flags(50, 13)
        cand = [{"d60": 0.9}] + [{}] * 12 + [{"d60": None}] * 5 + [{}] * 32
        control, candidate = build(list(zip(ctrl, cand)), [{} for _ in range(19)])
        report = analyse(self.m, control, candidate)
        near = report["dev"]["near"]
        self.assertEqual((near["candidate"], near["control"]), ((12, 64), (13, 69)))
        self.assertTrue(report["dev"]["criteria"][1]["pass"])

    def test_point_median_required(self):
        # distance in EM grows, but the entry EM is halved: fewer points of room
        matched = [({"d60": 0.8, "em": 100.0}, {"d60": 0.9, "em": 50.0}) for _ in range(50)]
        control, candidate = build(matched, [{} for _ in range(19)])
        report = analyse(self.m, control, candidate)
        pairs = report["dev"]["pairs"]["60"]
        self.assertGreater(pairs["median_em"], 0)
        self.assertLess(pairs["median_pts"], 0)
        self.assertFalse(report["dev"]["criteria"][2]["pass"])
        self.assertFalse(report["dev"]["criteria"][2]["wrong"])
        self.assertNotEqual(report["verdict"], "PENDING_VALIDATION")

    def test_missing_observations(self):
        # nulls are excluded from pairs and rates
        ctrl = near_flags(50, 13)
        cand = [{"d60": None}] * 2 + [{"d60": 0.9}] * 48
        control, candidate = build(list(zip(ctrl, cand)), [{} for _ in range(19)])
        report = analyse(self.m, control, candidate)
        self.assertEqual(report["dev"]["pairs"]["60"]["n"], 48)
        self.assertEqual(report["dev"]["coverage"]["60"]["candidate"], (67, 69))
        self.assertEqual(report["verdict"], "PENDING_VALIDATION")
        # 61 of 69 = 88.4 % coverage in the candidate: INCONCLUSIVE although everything else passes
        cand = [{"d60": None}] * 8 + [{"d60": 0.9}] * 42
        control, candidate = build(list(zip(ctrl, cand)), [{} for _ in range(19)])
        report = analyse(self.m, control, candidate)
        self.assertTrue(report["dev"]["insufficient"])
        self.assertEqual(report["verdict"], "INCONCLUSIVE")
        # 62 of 69 = 89.9 % is still below 90 %; 63 of 69 = 91.3 % is enough
        cand = [{"d60": None}] * 7 + [{"d60": 0.9}] * 43
        control, candidate = build(list(zip(ctrl, cand)), [{} for _ in range(19)])
        self.assertTrue(analyse(self.m, control, candidate)["dev"]["insufficient"])
        cand = [{"d60": None}] * 6 + [{"d60": 0.9}] * 44
        control, candidate = build(list(zip(ctrl, cand)), [{} for _ in range(19)])
        self.assertFalse(analyse(self.m, control, candidate)["dev"]["insufficient"])
        # fewer than 25 complete pairs
        matched = [({"d60": 0.4 if i < 5 else 0.8}, {"d60": 0.9}) for i in range(24)]
        control, candidate = build(matched, [{} for _ in range(45)])
        report = analyse(self.m, control, candidate)
        self.assertEqual(report["dev"]["pairs"]["60"]["n"], 24)
        self.assertEqual(report["verdict"], "INCONCLUSIVE")
        matched = [({"d60": 0.4 if i < 5 else 0.8}, {"d60": 0.9}) for i in range(25)]
        control, candidate = build(matched, [{} for _ in range(44)])
        self.assertEqual(analyse(self.m, control, candidate)["verdict"], "PENDING_VALIDATION")

    def test_frequency_and_initial_distance_criteria(self):
        ctrl = near_flags(50, 13)
        better = [{"d60": c["d60"] + 0.1 if c["d60"] > 0.5 else 0.9} for c in ctrl]
        # 48 of 69 candidate trades: 21 matched days without a candidate trade
        cand = [None] * 21 + better[21:]
        control, candidate = build(list(zip(ctrl, cand)), [{} for _ in range(19)])
        report = analyse(self.m, control, candidate)
        self.assertEqual(failed(report), [])
        self.assertFalse(report["dev"]["criteria"][4]["pass"])
        self.assertEqual(report["dev"]["frequency"], {"control": 69, "candidate": 48})
        self.assertNotEqual(report["verdict"], "PENDING_VALIDATION")
        # 49 of 69 passes
        cand = [None] * 20 + better[20:]
        control, candidate = build(list(zip(ctrl, cand)), [{} for _ in range(19)])
        self.assertTrue(analyse(self.m, control, candidate)["dev"]["criteria"][4]["pass"])
        # initial distance: the candidate median is 0.76 EM against 0.693: criterion 5 fails
        matched = [({"init": 0.693}, {"init": 0.76, "d60": 0.9}) for _ in range(50)]
        control, candidate = build(matched, [{"init": 0.76, "d60": 0.9} for _ in range(19)])
        # the post-10:30 days must stay identical, so move them in both runs
        report = analyse(self.m, control, candidate)
        self.assertFalse(report["dev"]["criteria"][5]["pass"])
        matched = [({"init": 0.693}, {"init": 0.74, "d60": 0.9}) for _ in range(50)]
        control, candidate = build(matched, [{"init": 0.74, "d60": 0.9} for _ in range(19)])
        self.assertTrue(analyse(self.m, control, candidate)["dev"]["criteria"][5]["pass"])

    def test_reference_downgrade(self):
        dev_ctrl = near_flags(50, 13)
        dev_matched = [(c, {"d60": 0.9}) for c in dev_ctrl]
        ref_ctrl = near_flags(36, 3)
        # reference near-strike rate strictly higher: 4 / 42 against 3 / 42
        ref_cand = [{"d60": 0.4}] * 4 + [{"d60": 0.9}] * 32
        control, candidate = build(dev_matched, [{} for _ in range(19)],
                                   list(zip(ref_ctrl, ref_cand)), [{} for _ in range(6)])
        report = analyse(self.m, control, candidate)
        self.assertEqual(report["ref"]["near"]["candidate"], (4, 42))
        self.assertEqual(report["verdict"], "INCONCLUSIVE")
        self.assertIn("reference", report["downgrade"])
        # more worse than better reference pairs, equal near-strike counts
        ref_cand = [{"d60": 0.6}] * 20 + [{"d60": 0.9}] * 3 + [{"d60": 0.8}] * 13
        control, candidate = build(dev_matched, [{} for _ in range(19)],
                                   list(zip(ref_ctrl, ref_cand)), [{} for _ in range(6)])
        report = analyse(self.m, control, candidate)
        self.assertEqual(report["verdict"], "INCONCLUSIVE")

    def test_reference_mixed_stays_pending(self):
        dev_matched = [(c, {"d60": 0.9}) for c in near_flags(50, 13)]
        # reference: better in EM (0.8 -> 0.9) but fewer points because the entry EM is halved
        ref_matched = [({"d60": 0.4 if i < 3 else 0.8, "em": 100.0},
                        {"d60": 0.9, "em": 50.0}) for i in range(36)]
        control, candidate = build(dev_matched, [{} for _ in range(19)], ref_matched,
                                   [{} for _ in range(6)])
        report = analyse(self.m, control, candidate)
        self.assertLess(report["ref"]["pairs"]["60"]["median_pts"], 0)
        self.assertEqual(report["verdict"], "PENDING_VALIDATION")


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.m = load_module()
        self.control, self.candidate = pending_world()

    def test_valid_world_passes_all_checks(self):
        self.assertEqual(failed(analyse(self.m, self.control, self.candidate, cells=True)), [])

    def test_entry_time_enforced(self):
        control, candidate, extra = runs_for(self.control, self.candidate)
        candidate["strategy"]["settings"]["entryStart"] = "10:25"
        report = self.m.analyse(control, candidate, extra, "10:30")
        self.assertTrue(any("entryStart" in n for n in failed(report)))
        candidate = copy.deepcopy(self.candidate)
        candidate[0]["entryTime"] = "10:25:00"
        report = analyse(self.m, self.control, candidate)
        self.assertTrue(any("10:30" in n for n in failed(report)))
        # the control must be 10:00
        control, candidate, extra = runs_for(self.control, self.candidate)
        control["strategy"]["settings"]["entryStart"] = "10:05"
        self.assertTrue(any("entryStart" in n for n in failed(self.m.analyse(control, candidate, extra, "10:30"))))

    def test_trade_on_no_trade_date_fails(self):
        candidate = copy.deepcopy(self.candidate)
        candidate.append(trade("2026-08-30", "11:00:00"))
        report = analyse(self.m, self.control, candidate)
        self.assertTrue(any("no trade" in n for n in failed(report)))

    def test_post_1030_trades_must_be_identical(self):
        self.assertEqual(failed(analyse(self.m, self.control, self.candidate)), [])
        candidate = copy.deepcopy(self.candidate)
        candidate[-1]["netPnl"] = 11.0  # the last trade is a post-10:30 control trade
        report = analyse(self.m, self.control, candidate)
        self.assertTrue(any("identical" in n for n in failed(report)))
        # a missing post-10:30 trade fails too
        report = analyse(self.m, self.control, self.candidate[:-1])
        self.assertTrue(any("identical" in n for n in failed(report)))

    def test_config_and_run_matrix_checks(self):
        m = self.m

        def run(mutate, cells=True):
            control, candidate, extra = runs_for(self.control, self.candidate, cells)
            mutate(control, candidate, extra)
            return m.analyse(control, candidate, extra, "10:30")

        def names(report):
            return failed(report)

        # another setting differs in one cell
        report = run(lambda c, k, e: e[1]["strategy"]["settings"].update(scoreThreshold=6))
        self.assertTrue(any("strategy config" in n for n in names(report)))
        # version, entryStart, trace and priceScenario may differ: the valid world passes
        self.assertEqual(names(run(lambda c, k, e: None)), [])
        # a missing cell
        report = run(lambda c, k, e: e.pop())
        self.assertTrue(any("run matrix" in n for n in names(report)))
        # a duplicated cell
        report = run(lambda c, k, e: e.append(copy.deepcopy(e[0])))
        self.assertTrue(any("run matrix" in n for n in names(report)))
        # candidate cell with a wrong version
        report = run(lambda c, k, e: e[1]["strategy"].update(version=3))
        self.assertTrue(any("run matrix" in n for n in names(report)))
        # dirty tree, other commit, other data, missing hashes
        report = run(lambda c, k, e: e[0]["manifest"].update(engineDirty=True))
        self.assertTrue(any("clean" in n for n in names(report)))
        report = run(lambda c, k, e: k["manifest"].update(engineCommit="other"))
        self.assertTrue(any("engine commit" in n for n in names(report)))
        report = run(lambda c, k, e: k["manifest"].update(dataHash="other"))
        self.assertTrue(any("data hash" in n for n in names(report)))
        report = run(lambda c, k, e: [r["manifest"].pop("dataHash") for r in (c, k)])
        self.assertTrue(any("data hash" in n for n in names(report)))
        report = run(lambda c, k, e: [r["manifest"]["assumptions"].pop("pricingHash") for r in (c, k)])
        self.assertTrue(any("pricing hash" in n for n in names(report)))
        # a trade without netPnl
        report = run(lambda c, k, e: k["details"]["trades"][0].pop("netPnl"))
        self.assertTrue(any("netPnl" in n for n in names(report)))
        # identity runs must not carry a priceScenario
        report = run(lambda c, k, e: c["manifest"]["assumptions"].update(
            priceScenario={"entryMultiplier": 1.0, "markMultiplier": 1.0}))
        self.assertTrue(any("run matrix" in n for n in names(report)))


class CliTest(unittest.TestCase):
    def setUp(self):
        self.m = load_module()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def write(self, name, data):
        path = Path(self.tmp.name) / name
        path.write_text(json.dumps(data), encoding="utf-8")
        return str(path)

    def run_main(self, args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = self.m.main(args)
        return code, out.getvalue(), err.getvalue()

    def test_cli_exit_codes(self):
        control_t, candidate_t = pending_world()
        control, candidate, extra = runs_for(control_t, candidate_t, cells=True)
        c, k = self.write("control.json", control), self.write("candidate.json", candidate)
        cells = []
        for i, run in enumerate(extra):
            cells += ["--cell", self.write(f"cell{i}.json", run)]
        code, out, _ = self.run_main(["--control", c, "--candidate", k] + cells)
        self.assertEqual(code, 0)
        self.assertIn("PENDING_VALIDATION", out)
        self.assertIn("Checks: PASS", out)
        # a failed check: exit 1, whatever the verdict
        self.assertEqual(self.run_main(["--control", c, "--candidate", k, "--candidate-entry-start", "10:35"])[0], 1)
        bad = copy.deepcopy(candidate)
        bad["manifest"]["engineDirty"] = True
        code, out, _ = self.run_main(["--control", c, "--candidate", self.write("bad.json", bad)])
        self.assertEqual(code, 1)
        self.assertIn("Checks: FAIL", out)
        # usage and IO errors: exit 2
        self.assertEqual(self.run_main([])[0], 2)
        self.assertEqual(self.run_main(["--control", c])[0], 2)
        self.assertEqual(self.run_main(["--control", c, "--candidate", str(Path(self.tmp.name) / "missing.json")])[0], 2)
        self.assertEqual(self.run_main(["--control", c, "--candidate", k, "--cell", k])[0], 2)  # no priceScenario
        self.assertEqual(self.run_main(["--control", c, "--candidate", k, "--candidate-entry-start", "1030"])[0], 2)


if __name__ == "__main__":
    unittest.main()
