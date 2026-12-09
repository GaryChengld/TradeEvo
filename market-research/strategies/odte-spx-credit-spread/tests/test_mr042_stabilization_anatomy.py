import gzip
from dataclasses import asdict
from hashlib import sha256
import unittest
from pathlib import Path

from multi_horizon_paths import LIMITS, PRIMARY, describe, windows
from pattern_priority_archive import archive
from pattern_priority_causal import CLOCKS, DELAY, CausalLedger, Mark, Observation as MR040, Tag, episodes
from pattern_priority_report import canonical_bytes
from stabilization_anatomy_causal import CASE_RULES, SPEC_SHA256, prepare, price_views
from stabilization_anatomy_outcomes import estimate
from stabilization_anatomy_report import mechanism_review, representative_cases
from stabilization_anatomy_sources import causal_artifacts, decode_causal_artifacts, retrospective
from stabilization_anatomy_timing import episode_status
from stabilization_development_causal import Observation, onset_history

DATES = ("2026-04-02", "2026-07-02", "2026-10-02")


def candle(t, v):
    return {"at": t + DELAY, "candle": {"open": v, "high": v+1, "low": v-1, "spx": v}}


def paths(numbers):
    return {h: {"adverse": v, "terminal": v, "steps": [(0, v, v)],
                "first": {str(n): 0 for n in LIMITS.values()}} if v is not None else None
            for h, v in zip(PRIMARY, numbers, strict=True)}


def fixture(reverse=False):
    schedule, p40, grids = [], [], {}
    for i, day in enumerate(DATES):
        grids[day] = {t: candle(t, 6000+(t//300)%12) for t in range(34500, 43200, 300)}
        del grids[day][CLOCKS[4]-600]
        for j, t in enumerate(CLOCKS):
            state = True if j in (4, 5, 6, 8, 12, 23) else None if j in (11, 22) else False
            prior = (12 if j == 4 else -12) if state else None
            mark = Mark(day, t+DELAY, "CALL")
            schedule.append(Observation(mark, t, state, prior, False, .5, 4, 7))
            tags = (Tag(False), Tag(None), Tag(state, schedule[-1].polarity, schedule[-1].polarity), Tag(False))
            p40.append(MR040(mark, t, 0, False, .5, 4, 7, tags))
    onsets, transitions, runs = onset_history(tuple(schedule))
    if reverse:
        schedule.reverse()
        onsets, transitions, runs = (tuple(reversed(s)) for s in (onsets, transitions, runs))
        grids = {d: dict(reversed(tuple(grid.items()))) for d, grid in reversed(tuple(grids.items()))}
    ledger = CausalLedger(tuple(p40), tuple(episodes(tuple(p40), "stabilization")), ())
    return prepare(DATES, ledger, schedule, onsets, runs, transitions, grids, require_historical_census=False)


def payload(causal, reverse=False):
    construction, cells, positions, favorable, zones, risks = [], [], [], [], [], []
    for row in causal.schedule:
        m = row.mark
        j = CLOCKS.index(row.nominal)
        day_ix = DATES.index(m.day)
        base = {"day": m.day, "entry": m.at, "side": m.side}
        p = None if j == 8 and day_ix == 2 else base | {"position_id": f"{m.day}/{m.at}"}
        status = "unfavorable" if p else "infeasible"
        win = None
        if j in ((5, 6) if day_ix == 0 else (4, 5)):
            status, win = "stable_robust", f"window/{m.day}"
        if j == 8 and day_ix == 0:
            status = "unresolved"
        construction.append(base | {"position": p, "status": "feasible" if p else "infeasible"})
        cells.append(base | {"position_id": p["position_id"] if p else None, "classification": status, "window_id": win})
        if p:
            prices = {s: {"candidate_id": p["position_id"]+"/"+s, "scenario": s, "resolved": status != "unresolved",
                          "pnl": None if status == "unresolved" else 24 if win else -12}
                      for s in ("baseline", "conservative")}
            positions.append({"position": p, "pricing": prices})
        numbers = (2, 3, 4, 5)
        if day_ix == 1 and j == 4:
            numbers = (6, None, None, None)
        if j == 8 and day_ix == 0:
            numbers = (1, None, None, None)
        if j not in (3, 4, 5, 8):
            numbers = (6, 11, 18, 31)
        observed = paths(numbers)
        risks.append(base | {"paths": observed, "label": describe(observed)})
    for i, day in enumerate(DATES):
        j = 5 if i == 0 else 4
        a, b = (CLOCKS[k]+DELAY for k in (j, j+1))
        record = {"day": day, "side": "CALL", "start": a, "end": b, "marks": 2}
        favorable.append(record | {"window_id": f"window/{day}", "status": "favorable", "members": [a, b]})
        zones.append(record | {"zone_id": f"zone/{day}", "stable": True, "members": [f"{day}/{a}", f"{day}/{b}"]})
    slr = list(windows(risks))
    data = (construction, cells, positions, favorable, zones, risks, slr)
    return tuple(list(reversed(rows)) for rows in data) if reverse else data


def evaluated(reverse=False):
    causal = fixture(reverse)
    frozen = causal.freeze()
    report = retrospective(causal, frozen, lambda: payload(causal, reverse), require_historical_census=False)
    return causal, report


class AnatomyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.causal, cls.report = evaluated()

    def test_specification_and_rules(self):
        study = next((Path(__file__).resolve().parents[1]/"studies").glob("MR042-*"))
        self.assertEqual(sha256((study/"specification.md").read_bytes()).hexdigest(), SPEC_SHA256)
        self.assertEqual(CASE_RULES["per_cell"], 1)

    def test_census_and_transition(self):
        self.assertEqual(self.causal.reconciliation, (3, 72, 18, 6, 3, 3, 3, 6, 6, 3))
        self.assertEqual(len(self.causal.episodes), 15)
        a = self.causal.anchors[0].mark
        self.assertEqual(sum(o.mark.day == a.day for o in self.causal.anchors), 2)
        self.assertEqual(self.causal.transitions[0].current.at-a.at, 300)

    def test_exact_slots_and_future_invariance(self):
        onset = self.causal.anchors[0].onset
        t = onset.nominal
        base = {s: candle(s, 6000) for s in range(t-1800, t+1, 300)}
        reference = price_views(onset, base)
        self.assertTrue(reference.views[0].complete)
        self.assertFalse(reference.views[1].complete)
        self.assertEqual(reference.views[0].slots[0].elapsed, -1800)
        self.assertEqual(reference.views[0].slots[-1].available_at, onset.mark.at)
        self.assertEqual(price_views(onset, base | {t+300: {"at": -1, "candle": None}}), reference)
        late = base[t-600] | {"at": onset.mark.at+1}
        result = price_views(onset, base | {t-600: late})
        self.assertIn(t-600, result.views[0].missing)
        self.assertIsNone(result.views[0].slots[-3].ohlc)
        self.assertIsNone(result.views[0].slots[-3].available_at)

    def test_causal_freeze_precedes_loader(self):
        def surprise():
            self.fail("Outcome loader ran before verification")
        with self.assertRaisesRegex(ValueError, "not frozen"):
            retrospective(self.causal, "invalid", surprise)
        self.assertNotIn(b'"joint_group":', canonical_bytes(causal_artifacts(self.causal)))
        self.assertEqual(self.report["frozen_causal_sha256"], self.causal.freeze())

    def test_archive_semantics_and_joint_support(self):
        summary = self.report["description"]["all"]
        self.assertEqual(summary["cohort_n"], 6)
        self.assertEqual(summary["joint"]["known"], 4)
        self.assertEqual(summary["joint"]["cells"]["B"]["n"], 1)
        self.assertEqual(summary["joint_four_horizon"]["known"], 3)
        self.assertEqual(summary["risk_support"], {"four_horizon_complete": 4, "partial_known_failure": 1,
                                                    "unknown_risk": 1})
        self.assertEqual(summary["scenarios"]["baseline"]["unresolved"], 1)
        self.assertEqual(summary["scenarios"]["conservative"]["no_position"], 1)

    def test_timing_and_population_separation(self):
        out = self.report["timing"]
        first = next(r for r in out["onset_links"] if r["window"].identity == "window/"+DATES[0])
        self.assertEqual(first["relation"], "later_same_run")
        self.assertFalse(first["onset_member"])
        self.assertTrue(first["polarity_transition_before_overlap"])
        self.assertNotEqual(first["onset_mr040_origin"], first["overlap_mr040_origin"])
        window = next(r for r in out["windows"] if r["window"].identity == "window/"+DATES[0])
        self.assertEqual(window["timing"], "before")
        self.assertEqual(window["recognition"], first["anchor"])
        self.assertEqual(window["first_overlap"], first["overlap"])
        p = out["coverage"]["favorable"]
        self.assertEqual(p["all_true"]["windows"], 3)
        self.assertEqual(p["fresh_anchor"]["windows"], 2)
        self.assertEqual(p["all_true"]["dates"], 3)
        self.assertEqual(out["coverage"]["stable_robust"]["all_true"]["windows"], 3)
        self.assertTrue(all(r["coverage_credit"] == 0 for r in out["proximity_only"]))
        self.assertTrue(any(r["timing"] == "after" for r in out["proximity_only"]))

    def test_unknown_censored_absence(self):
        a = self.causal.anchors[0].mark
        labels = {a: {"slr": False}}
        self.assertEqual(episode_status((a,), True, False, labels, "slr"), "unknown")
        self.assertEqual(episode_status((a,), False, False, labels, "slr"), "false")
        labels[a]["slr"] = True
        self.assertEqual(episode_status((a,), True, True, labels, "slr"), "true")
        censored = [r for r in self.report["timing"]["windows"] if r["left_censored"] and r["covered"]]
        self.assertTrue(censored)
        self.assertTrue(all(r["timing"] == "unknown" for r in censored))

    def test_exact_keys_and_duplicate_rejection(self):
        args = payload(self.causal)
        args[1].append(args[1][0])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            archive(*args)
        args[1].pop()
        args[2][0]["pricing"]["baseline"]["candidate_id"] = "wrong"
        with self.assertRaisesRegex(ValueError, "identity"):
            archive(*args)

    def test_supported_dates_and_undefined_draws(self):
        marks = tuple(a.mark for a in self.causal.anchors)
        import numpy as np
        result = estimate(((marks[0], 0), (marks[1], 0), (marks[-1], 1)), DATES,
                          np.array([[1,0,2], [0,3,0]]))
        self.assertAlmostEqual(result["pooled"], 1/3)
        self.assertEqual(result["equal_date"], .5)
        self.assertEqual(result["undefined_draws"], 1)
        self.assertIsNone(result["nominal_95_interval"])

    def test_cases_gaps_and_mechanism_review(self):
        joined, cases = self.report["joined"], self.report["cases"]
        self.assertEqual(len(cases["selection"]), 32)
        self.assertEqual(representative_cases(reversed(joined)), cases)
        self.assertIn("Retrospective archive", self.report["case_html"])
        self.assertIn("Causal SPX view", self.report["case_html"])
        self.assertIn("6/7 observed", self.report["case_html"])
        annotations = {r.mark: "present" if r.anchor.onset.polarity == 1 else "absent" for r in joined}
        review = mechanism_review(joined, sequence="fixture leg", recognition_rule="anchor close",
                                  invalidation="fixture breach", annotations=annotations)
        self.assertTrue(review["recurrence_screen"])
        self.assertEqual(review["distinct_present_dates"], 3)
        self.assertTrue(review["contradictions"])

    def test_frozen_wire_types(self):
        s = self.causal
        def tape(rows):
            return gzip.compress(b"".join(canonical_bytes(r) for r in rows), mtime=0)
        files = {
            "causal-stabilization.jsonl.gz": tape(asdict(o)|{"prior_polarity": o.polarity} for o in s.schedule),
            "fresh-onsets.jsonl.gz": tape(asdict(a.onset)|{"prior_polarity": a.onset.polarity} for a in s.anchors),
            "episodes-and-censoring.jsonl.gz": tape(s.runs),
            "polarity-transitions.jsonl.gz": tape(s.transitions),
        }
        self.assertEqual(decode_causal_artifacts(files), (s.schedule, tuple(a.onset for a in s.anchors),
                                                         s.runs, s.transitions))

    def test_reversed_input_reproduction(self):
        causal, report = evaluated(True)
        self.assertEqual(causal.freeze(), self.causal.freeze())
        self.assertEqual(canonical_bytes(report), canonical_bytes(self.report))


if __name__ == "__main__":
    unittest.main()
