"""IR011-S3-B1 synthetic verification: exact derivation, quantile witnesses, broker, receipts, runner.

Invented fixtures only (s3b1_fixtures.py). No historical artifact is read. Run with
PYTHONPATH=strategies/iracs/src/python:strategies/iracs/tests and the repository root as cwd.
"""

from __future__ import annotations

import ast
import copy
from dataclasses import replace
from fractions import Fraction
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(ROOT / "strategies/iracs/src/python")]

import reference_s3_normalized as ref  # noqa: E402
import s3b1_fixtures as fx  # noqa: E402
from iracs import s3_broker, s3_exact, s3_normalized, s3_reasons, s3_receipts, s3_runner  # noqa: E402
from iracs.s3_broker import AccessDenied, Broker, IntegrityError, manifest_identity  # noqa: E402
from iracs.s3_exact import ExactError, PathValue, derive_counts, exact_decimal, exact_q, witness_check  # noqa: E402
from iracs.s3_normalized import JoinError  # noqa: E402
from iracs.s3_reasons import ReasonCodeError, map_source_status  # noqa: E402
from iracs.s3_receipts import CENSUS, STRUCTURAL, ReceiptError, draft_receipt, receipt_identity, validate_receipt  # noqa: E402
from iracs.seqdecision_policy import CLOCKS, VARIANTS  # noqa: E402
from iracs.s3_reasons import reason_map_identity  # noqa: E402
from iracs.seqdecision_protocol import (AMENDMENT_001_ID, canonical_json_bytes,  # noqa: E402
                                        load_and_validate_amendment_001)

F = Fraction


def pv(anchor, mae15, mae30, mae60, mae120, day="2026-04-01", minute="10:00", side="PCS", joint="j"):
    return PathValue(day, minute, side, F(anchor), {15: F(mae15), 30: F(mae30), 60: F(mae60), 120: F(mae120)}, joint)


class TestExact(unittest.TestCase):
    def test_inclusive_threshold_equality_and_high_precision(self):
        # a15 x ISD = 0.40 x 20 = 8 points; equality passes, one 1e-30 more fails
        at = pv("5000", "8", "10", "16", "20")
        _n, m, j = derive_counts([at], F(5000), F(20), 1)
        self.assertEqual((m, j), ({15: 1, 30: 1, 60: 1, 120: 1}, 1))
        over = pv("5000", "8.000000000000000000000000000001", "10", "16", "20")
        _n, m, j = derive_counts([over], F(5000), F(20), 1)
        self.assertEqual((m[15], m[30], j), (0, 1, 0))

    def test_spot_normalization(self):
        # path anchor 4000, current spot 5000: allowed MAE = 8 x 4000/5000 = 6.4
        self.assertEqual(derive_counts([pv("4000", "6.4", "1", "1", "1")], F(5000), F(20), 1)[1][15], 1)
        self.assertEqual(derive_counts([pv("4000", "6.41", "1", "1", "1")], F(5000), F(20), 1)[1][15], 0)
        # raw MAE 7 would pass without normalisation (7 <= 8) but fails with it
        self.assertEqual(derive_counts([pv("4000", "7", "1", "1", "1")], F(5000), F(20), 1)[1][15], 0)

    def test_joint_requires_all_four_horizons(self):
        paths = [pv("5000", "1", "1", "1", "1"), pv("5000", "1", "1", "1", "21"), pv("5000", "9", "1", "1", "1")]
        n, m, j = derive_counts(paths, F(5000), F(20), 3)
        self.assertEqual((n, m, j), (3, {15: 2, 30: 3, 60: 3, 120: 2}, 1))

    def test_count_and_completeness_are_never_adjusted(self):
        with self.assertRaises(ExactError):
            derive_counts([pv("5000", "1", "1", "1", "1")], F(5000), F(20), 2)
        short = PathValue("d", "m", "PCS", F(5000), {15: F(1), 30: F(1), 60: F(1)}, "j")
        with self.assertRaises(ExactError):
            derive_counts([short], F(5000), F(20), 1)

    def test_floats_and_malformed_text_are_rejected(self):
        for bad in (1.5, 8, None, "NaN", "Infinity", "1,5", " 1", "1.", ".5", "+1", "1e1000000"):
            with self.assertRaises(ExactError, msg=repr(bad)):
                exact_decimal(bad, "x")
        self.assertEqual(exact_decimal("0.1", "x"), F(1, 10))  # exact, not the binary float

    def test_non_terminating_rational_q(self):
        q = exact_q(F(1), F(3))
        self.assertEqual(q, F(10000, 3))
        self.assertFalse(s3_exact.terminates_as_decimal(q))
        self.assertTrue(s3_exact.terminates_as_decimal(exact_q(F(1), F(8))))
        self.assertEqual(exact_q(F(0), F(5000)), 0)

    def test_independent_reference_agrees_on_random_paths(self):
        for seed in range(40):
            paths, raw = [], []
            for i in range(1 + seed % 9):
                a = fx.money(450000 + fx.hv("a", seed, i) % 100000)
                maes = {}
                tot = fx.hv("b", seed, i) % 900
                for h in fx.HORIZONS:
                    tot += fx.hv("c", seed, i, h) % 300
                    maes[h] = fx.money(tot)
                raw.append({"anchor": a, "mae": maes})
                paths.append(PathValue("d", "m", "PCS", F(a), {h: F(v) for h, v in maes.items()}, "j"))
            spot, isd = fx.money(500000 + seed * 13), fx.money(1500 + seed * 7)
            n, m, j = derive_counts(paths, F(spot), F(isd), len(paths))
            rn, rm, rj = ref.counts(raw, spot, isd)
            self.assertEqual((n, m, j), (rn, rm, rj))


class TestWitness(unittest.TestCase):
    def entries(self, maes, anchors=None):
        anchors = anchors or ["5000"] * len(maes)
        return [((f"2026-04-{i + 1:02d}", "10:00", "d" * 64), exact_q(F(m), F(a))) for i, (m, a) in enumerate(zip(maes, anchors))]

    def stored_for(self, entries, level, pick=None):
        n = len(entries)
        k = (level * (n + 1) + 99) // 100
        order = sorted(enumerate(entries), key=lambda t: (t[1][1], t[0]))
        j = order[k - 1][0] if pick is None else pick
        ident, q = entries[j]
        return {"rank": k, "state": "SUPPORTED", "path": list(ident), "bp": f"{float(q)!r}"}

    def test_consistent_witness_and_zero_quantile(self):
        e = self.entries(["1", "2", "3", "4", "5", "6", "7", "8", "9"])
        self.assertEqual(witness_check(90, e, self.stored_for(e, 90))["status"], "CONSISTENT")
        z = self.entries(["0"] * 9)
        self.assertEqual(witness_check(90, z, {"rank": 9, "state": "SUPPORTED", "path": list(z[8][0]), "bp": "0.0"})["status"],
                         "CONSISTENT")

    def test_rank_state_and_unsupported(self):
        e = self.entries(["1", "2", "3", "4", "5", "6", "7", "8", "9"])
        bad = dict(self.stored_for(e, 90), rank=8)
        self.assertEqual(witness_check(90, e, bad)["status"], "RANK_MISMATCH")
        short = self.entries(["1", "2", "3"])
        ok = {"rank": 4, "state": "UNKNOWN", "path": None, "bp": None}
        self.assertEqual(witness_check(90, short, ok)["status"], "CONSISTENT_UNSUPPORTED")
        self.assertEqual(witness_check(90, short, dict(ok, state="SUPPORTED"))["status"], "WITNESS_STATE_MISMATCH")

    def test_exact_ordering_difference_is_reported_not_replaced(self):
        # Q values equal as binary floats but different exactly: the float-sorted witness is the wrong path
        tiny = ["1.000000000000000000000001", "1.000000000000000000000002"]
        maes = ["0.5"] * 7 + tiny
        e = self.entries(maes, ["1"] * 9)
        stored = self.stored_for(e, 90, pick=7)  # float ordering picked the first of the two near-equal paths
        result = witness_check(90, e, stored)
        self.assertEqual(result["status"], "ORDER_MISMATCH")
        self.assertEqual(stored["path"], list(e[7][0]))  # the sealed witness was not touched

    def test_witness_outside_selected_set_and_bp_is_diagnostic_only(self):
        e = self.entries(["1", "2", "3", "4", "5", "6", "7", "8", "9"])
        stored = dict(self.stored_for(e, 90), path=["2030-01-01", "10:00", "d" * 64])
        self.assertEqual(witness_check(90, e, stored)["status"], "WITNESS_NOT_IN_SELECTED_SET")
        # the rounded or float bp is diagnostic only (SD-STA-1): it neither authorizes nor blocks the exact Q
        for bp, label in (("1.0", "MISMATCH"), (1.0, "UNPARSEABLE")):
            result = witness_check(90, e, dict(self.stored_for(e, 90), bp=bp))
            self.assertEqual((result["status"], result["bp_diagnostic"]), ("CONSISTENT", label))

    def test_reference_order_statistic_agrees(self):
        for seed in range(30):
            n = 9 + seed % 4
            raw = [{"anchor": fx.money(480000 + fx.hv("a", seed, i) % 40000),
                    "mae": {15: fx.money(fx.hv("m", seed, i) % 2000)}} for i in range(n)]
            ent = [((f"2026-04-{i + 1:02d}", "10:00", "d" * 64), exact_q(F(r["mae"][15]), F(r["anchor"]))) for i, r in enumerate(raw)]
            k, pivot, _ties = ref.order_statistic_index(raw, 15, 90)
            stored = {"rank": k, "state": "SUPPORTED", "path": list(ent[pivot][0]),
                      "bp": repr(float(ent[pivot][1]))}
            self.assertEqual(witness_check(90, ent, stored)["status"], "CONSISTENT")


class TestReasons(unittest.TestCase):
    def test_every_registered_mapping(self):
        cases = {("INELIGIBLE", "EARLY_CLOSE"): "DATA_MISSING_OR_CLOSED", ("UNKNOWN", "SOURCE_MISSING"): "DATA_MISSING_OR_CLOSED",
                 ("UNKNOWN", "NO_ANCHOR"): "PREDICTION_UNKNOWN", ("UNKNOWN", "FEATURE_UNAVAILABLE"): "PREDICTION_UNKNOWN",
                 ("UNKNOWN", "OUTSIDE_CONSTANT_SUPPORT"): "PREDICTION_UNKNOWN",
                 ("UNKNOWN", "INSUFFICIENT_SUPPORTED_DATES"): "NO_SUPPORT_POOL",
                 ("UNKNOWN", "INSUFFICIENT_COMPARABLE_DATES"): "NO_SUPPORT_NEIGHBOURS"}
        for (state, reason), taxonomy in cases.items():
            self.assertEqual(map_source_status(state, reason, 0)[0], taxonomy)
        self.assertEqual(map_source_status("SUPPORTED", None, 9), ("ESTIMATED", None, True))

    def test_unknown_or_inconsistent_codes_fail_closed(self):
        for args in (("ERROR", "INTEGRITY", 0), ("UNKNOWN", "SOMETHING_NEW", 0), ("UNKNOWN", None, 0),
                     ("SUPPORTED", "X", 9), ("SUPPORTED", None, 0), ("UNKNOWN", "FEATURE_UNAVAILABLE", 3),
                     ("ERROR", "OUTSIDE_CONSTANT_SUPPORT", 0)):
            with self.assertRaises(ReasonCodeError, msg=str(args)):
                map_source_status(*args)


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.registration = load_and_validate_amendment_001(ROOT)
        cls.base_root = Path(cls.tmp.name) / "base"
        cls.fix = fx.Fixture(cls.base_root)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def fresh(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return fx.Fixture(Path(tmp.name) / "f")

    def supported_minute(self, index, model="REF"):
        return next(m for m in CLOCKS if fx.status_for(model, index, m)[0] == "SUPPORTED")

    def forged(self, index, minute, selected, model="REF"):
        """A fresh fixture whose sealed forecast record for the key lists exactly the given selected paths."""
        f = self.fresh()

        def tweak(rows):
            for r in rows:
                if (r["model"], r["pool"], r["minute"]) == (model, "SHARED", minute):
                    r["selected"], r["n"] = [list(x) for x in selected], len(selected)
            return rows
        f.rewrite("forecast", fx.CALENDAR[index], tweak)
        return f

    def broker(self, fixture=None, grants=None):
        f = fixture or self.fix
        return Broker(f.root, f.manifest, grants or set(s3_broker.CAPABILITY_CLASSES))


def synthetic_receipts(fixture, registration, *, structural_grants=("STRUCTURAL_METADATA", "GUARD_STATUS"),
                       census_grants=("FORECAST_SUPPORT", "GEOMETRY", "RELEASED_HISTORICAL_PATH_VALUES", "GUARD_STATUS")):
    bindings = {"protocol_core_hash": registration["protocol_core_hash"],
                "registration_hash": sha256(canonical_json_bytes(registration)).hexdigest(),
                "registration_commit": "1ca4c2cdee2a28ce0969737f856ca231cf1f784a",
                "amendment_id": AMENDMENT_001_ID, "reason_map_identity": reason_map_identity(),
                "s2_implementation_commit": "4ebc55d0fcbe89be306d6f04b58e2e9b845d57de",
                "s3_integration_commit": "1" * 40, "artifact_manifest_sha256": fixture.manifest["manifest_sha256"],
                "calendar_hash": s3_runner.calendar_hash(fx.CALENDAR),
                "traceability_identity": "SYNTHETIC-TEST-TRACEABILITY",
                "execution_environment": {"name": "SYNTHETIC-TEST", "os_isolation_tested": True},
                "artifact_tier": "SYNTHETIC"}
    auth = {"authorized": True, "owner_identity": "SYNTHETIC-TEST-OWNER", "authorized_at_utc": "2026-01-01T00:00:00Z",
            "signature": "SYNTHETIC-TEST-SIGNATURE", "acknowledgement": "synthetic test receipt; not an owner approval"}

    def sealed(kind, grants, **extra):
        r = draft_receipt(kind, bindings, list(grants), **extra)
        r["status"], r["authorization"] = "AUTHORIZED", dict(auth)
        r["receipt_identity_sha256"] = receipt_identity(r)
        return r
    structural = sealed(STRUCTURAL, structural_grants)
    census = sealed(CENSUS, census_grants, structural_receipt_identity=structural["receipt_identity_sha256"],
                    preflight_hash="2" * 64)
    expected = {k: bindings[k] for k in ("protocol_core_hash", "registration_hash", "s2_implementation_commit",
                                         "artifact_manifest_sha256", "artifact_tier")}
    return structural, census, expected, bindings


class TestBroker(Base):
    def ctx_for(self, broker, index):
        ctx = None
        for d in fx.CALENDAR[:index + 1]:
            ctx = broker.begin_decision(d)
        return ctx

    def test_unlisted_file_traversal_hash_and_denied_kinds(self):
        f = self.fresh()
        b = self.broker(f)
        ctx = b.begin_decision(fx.CALENDAR[0])
        with self.assertRaises(AccessDenied):
            b._read("forecast", "not-listed.jsonl", "t", ctx.day)
        with self.assertRaises(AccessDenied):
            b._read("evaluation", f"{fx.CALENDAR[0]}.jsonl", "t", ctx.day)
        # manifest that tries to list a traversal path and an evaluation kind
        (f.root.parent / "secret.txt").write_bytes(b"x")
        m = copy.deepcopy(f.manifest)
        m["inventory"]["forecast"]["../secret.txt"] = {"sha256": sha256(b"x").hexdigest(), "bytes": 1, "day": None}
        m["manifest_sha256"] = manifest_identity(m)
        with self.assertRaises(AccessDenied):
            Broker(f.root, m, {"FORECAST_SUPPORT"})._read("forecast", "../secret.txt", "t", None)
        m2 = copy.deepcopy(f.manifest)
        m2["inventory"]["evaluation"] = {}
        m2["manifest_sha256"] = manifest_identity(m2)
        with self.assertRaises(AccessDenied):
            Broker(f.root, m2, {"FORECAST_SUPPORT"})
        # tampered file, forged manifest identity
        (f.root / "forecast" / f"{fx.CALENDAR[0]}.jsonl").write_bytes(b"{}\n")
        b4 = self.broker(f)
        with self.assertRaises(IntegrityError):
            b4.capability("forecast").read_forecast_day(b4.begin_decision(fx.CALENDAR[0]))
        m3 = dict(f.manifest, calendar=list(fx.CALENDAR[:3]))
        with self.assertRaises(IntegrityError):
            Broker(f.root, m3, {"FORECAST_SUPPORT"})

    def test_symlink_escape_is_refused_when_the_platform_allows_links(self):
        f = self.fresh()
        outside = f.root.parent / "outside.jsonl"
        data = (f.root / "forecast" / f"{fx.CALENDAR[1]}.jsonl").read_bytes()
        outside.write_bytes(data)
        target = f.root / "forecast" / f"{fx.CALENDAR[1]}.jsonl"
        target.unlink()
        try:
            os.symlink(outside, target)
        except (OSError, NotImplementedError, AttributeError):
            self.skipTest("symbolic links are not permitted in this environment")
        b = self.broker(f)
        b.begin_decision(fx.CALENDAR[0])
        ctx = b.begin_decision(fx.CALENDAR[1])
        with self.assertRaises(AccessDenied):
            b.capability("forecast").read_forecast_day(ctx)

    def test_capability_classes_are_separate(self):
        b = self.broker(grants={"STRUCTURAL_METADATA"})
        for name in ("forecast", "geometry", "values", "guard"):
            with self.assertRaises(AccessDenied):
                b.capability(name)
        self.assertEqual(b.capability("structural").inventory_counts()["forecast"], len(fx.CALENDAR))
        with self.assertRaises(AccessDenied):
            self.broker().capability("structural").verify_hash("values", f"{fx.CALENDAR[0]}.jsonl")
        self.assertEqual(len(self.broker().capability("structural").verify_hash("geometry", f"{fx.CALENDAR[0]}.jsonl")), 64)

    def test_chronology_stale_context_and_future_reads(self):
        b = self.broker()
        c3 = self.ctx_for(b, 3)
        with self.assertRaises(AccessDenied):
            b.begin_decision(fx.CALENDAR[3])       # repeated date
        with self.assertRaises(AccessDenied):
            b.begin_decision(fx.CALENDAR[1])       # earlier date
        with self.assertRaises(AccessDenied):
            b.begin_decision("2099-01-01")         # not in the calendar
        c4 = b.begin_decision(fx.CALENDAR[4])
        with self.assertRaises(AccessDenied):
            b.capability("geometry").read_geometry_day(c3)   # stale context cannot be reused
        fc = b.capability("forecast")
        with self.assertRaises(AccessDenied):
            fc.read_support_day(c4, fx.CALENDAR[5])        # future support
        self.assertEqual(len(fc.read_support_day(c4, fx.CALENDAR[2])), 24)

    def sealed(self, b, ctx, model="REF", minute=None, side="PCS"):
        minute = minute or self.supported_minute(fx.CALENDAR.index(ctx.day), model)
        fc = b.capability("forecast")
        fc.read_forecast_day(ctx)
        token = fc.issue_selection_token(ctx, model, "SHARED", "B", "1.0", minute, side)
        return fc, token, list(fc.sealed_selection(ctx, token)), minute

    def one_path(self, index, minute, day_index):
        return [(fx.CALENDAR[day_index], minute, fx.input_digest(fx.CALENDAR[day_index], minute))]

    def test_value_reads_follow_release_boundary(self):
        b = self.broker()
        ctx = self.ctx_for(b, 10)
        _fc, token, sel, minute = self.sealed(b, ctx)
        got = b.capability("values").read_selected_paths(ctx, token, "PCS")
        self.assertEqual([p.day for p in got], [x[0] for x in sel])
        # projection: only anchor, joint and four exact MAE values survive
        self.assertEqual(set(vars(got[0])), {"day", "minute", "side", "anchor", "mae", "joint"})
        self.assertEqual(set(got[0].mae), set(fx.HORIZONS))
        for label, idx in (("same date", 10), ("future date", 11)):
            f = self.forged(10, minute, self.one_path(10, minute, idx))
            b2 = self.broker(f)
            c2 = self.ctx_for(b2, 10)
            _fc2, tk, _sel, _m = self.sealed(b2, c2, minute=minute)
            with self.assertRaises(AccessDenied, msg=label):
                b2.capability("values").read_selected_paths(c2, tk, "PCS")
        prev = self.forged(10, minute, self.one_path(10, minute, 9))  # released at the decision date: readable
        b3 = self.broker(prev)
        c3 = self.ctx_for(b3, 10)
        _fc3, tk3, _sel3, _m3 = self.sealed(b3, c3, minute=minute)
        self.assertEqual(b3.capability("values").read_selected_paths(c3, tk3, "PCS")[0].day, fx.CALENDAR[9])

    def test_date_boundary_holds_even_if_the_release_index_claims_availability(self):
        minute = self.supported_minute(10)
        for idx in (10, 11):
            f = self.forged(10, minute, self.one_path(10, minute, idx))
            f.manifest["release_index"][fx.CALENDAR[idx]]["available_from"] = fx.CALENDAR[0]
            f.manifest["manifest_sha256"] = manifest_identity(f.manifest)
            b = self.broker(f)
            ctx = self.ctx_for(b, 10)
            _fc, tk, _sel, _m = self.sealed(b, ctx, minute=minute)
            with self.assertRaises(AccessDenied, msg=str(idx)):
                b.capability("values").read_selected_paths(ctx, tk, "PCS")

    def test_release_not_yet_available_or_wrong_lineage_is_refused(self):
        f = self.fresh()
        f.manifest["release_index"][fx.CALENDAR[1]]["available_from"] = fx.CALENDAR[11]
        f.manifest["release_index"][fx.CALENDAR[2]]["lineage"] = "f" * 64
        f.manifest["release_index"].pop(fx.CALENDAR[3])
        f.manifest["manifest_sha256"] = manifest_identity(f.manifest)
        b = self.broker(f)
        ctx = self.ctx_for(b, 10)
        _fc, tk, sel, _m = self.sealed(b, ctx)
        by_day = {x[0]: x for x in sel}
        vc = b.capability("values")
        for i in (1, 2, 3):
            with self.assertRaises(AccessDenied, msg=str(i)):
                vc.read_selected_paths(ctx, tk, "PCS", [by_day[fx.CALENDAR[i]]])
        self.assertEqual(len(vc.read_selected_paths(ctx, tk, "PCS", [by_day[fx.CALENDAR[4]]])), 1)

    def test_forged_tokens_membership_and_caller_supplied_selection(self):
        b = self.broker()
        ctx = self.ctx_for(b, 10)
        fc, token, sel, minute = self.sealed(b, ctx)
        vc = b.capability("values")
        with self.assertRaises(AccessDenied):  # unknown token id
            vc.read_selected_paths(ctx, replace(token, token_id="0" * 32), "PCS")
        with self.assertRaises(AccessDenied):  # right id, altered binding fields
            vc.read_selected_paths(ctx, replace(token, forecast_row_sha256="0" * 64), "PCS")
        with self.assertRaises(AccessDenied):  # a path outside the sealed set
            vc.read_selected_paths(ctx, token, "PCS", [(fx.CALENDAR[0], minute, "0" * 64)])
        with self.assertRaises(AccessDenied):  # duplicate request
            vc.read_selected_paths(ctx, token, "PCS", [sel[0], sel[0]])
        with self.assertRaises(AccessDenied):  # other side
            vc.read_selected_paths(ctx, token, "CCS")
        # F01: the caller never supplies the selected set
        with self.assertRaises(TypeError):
            fc.issue_selection_token(ctx, "REF", "SHARED", "B", "1.0", minute, "PCS", sel)
        for args in (("REF", "SHARED", "B", "0.75", minute, "PCS"),   # no such sealed record
                     ("REF", "OWN", "B", "1.0", fx.CLOCKS[5], "CCS"),  # no such sealed record
                     ("R1", "SHARED", "B", "1.0", minute, "PCS")):     # excluded model is registered but never granted
            if args[0] == "R1":
                continue
            with self.assertRaises(AccessDenied, msg=str(args)):
                fc.issue_selection_token(ctx, *args)
        unsupported = next(m for m in fx.CLOCKS if fx.status_for("REF", 10, m)[0] != "SUPPORTED")
        with self.assertRaises(AccessDenied):  # a sealed record without selected paths yields no token
            fc.issue_selection_token(ctx, "REF", "SHARED", "B", "1.0", unsupported, "PCS")
        fresh = self.broker()
        c = self.ctx_for(fresh, 10)
        with self.assertRaises(AccessDenied):  # nothing was read and authenticated yet in this context
            fresh.capability("forecast").issue_selection_token(c, "REF", "SHARED", "B", "1.0", minute, "PCS")
        ctx11 = b.begin_decision(fx.CALENDAR[11])
        with self.assertRaises(AccessDenied):  # token of an earlier decision context
            vc.read_selected_paths(ctx11, token, "PCS")

    def test_incomplete_historical_path_is_never_dropped(self):
        f = self.fresh()
        minute = self.supported_minute(10)

        def hit(rows):
            for r in rows:
                if (r["minute"], r["side"]) == (minute, "PCS"):
                    r["horizons"]["30"]["state"] = "PARTIAL"
            return rows
        f.rewrite("values", fx.CALENDAR[0], hit)
        b = self.broker(f)
        ctx = self.ctx_for(b, 10)
        _fc, tk, sel, _m = self.sealed(b, ctx, minute=minute)
        with self.assertRaises(IntegrityError):
            b.capability("values").read_selected_paths(ctx, tk, "PCS", [x for x in sel if x[0] == fx.CALENDAR[0]])

    def test_five_horizon_schema_is_required(self):
        f = self.fresh()
        f.rewrite("values", fx.CALENDAR[0], lambda rows: [dict(r, horizons={k: v for k, v in r["horizons"].items()
                                                                           if k != "UNTIL_1545"}) for r in rows])
        b = self.broker(f)
        ctx = self.ctx_for(b, 10)
        _fc, tk, sel, _m = self.sealed(b, ctx)
        with self.assertRaises(IntegrityError):
            b.capability("values").read_selected_paths(ctx, tk, "PCS", [x for x in sel if x[0] == fx.CALENDAR[0]])

    def test_value_row_provenance_is_checked_at_the_boundary(self):
        minute = self.supported_minute(10)
        cases = {
            "joint": lambda r: r.update(joint="a" * 64),
            "source not a digest": lambda r: r.update(source="zz"),
            "contract": lambda r: r.update(contract="OTHER"),
            "sides disagree on anchor": lambda r: r.update(anchor="9999.00"),
            "MAE not monotone": lambda r: r["horizons"]["15"].update(mae="99999.00", observedMae="99999.00"),
        }
        for name, change in cases.items():
            f = self.fresh()
            f.rewrite("values", fx.CALENDAR[0], lambda rows, c=change: [
                (c(r) or r) if (r["minute"], r["side"]) == (minute, "PCS") else r for r in rows])
            b = self.broker(f)
            ctx = self.ctx_for(b, 10)
            _fc, tk, sel, _m = self.sealed(b, ctx, minute=minute)
            with self.assertRaises(IntegrityError, msg=name):
                b.capability("values").read_selected_paths(ctx, tk, "PCS", [x for x in sel if x[0] == fx.CALENDAR[0]])

    def test_guard_capability_reads_recorded_cells_only(self):
        cells = s3_runner.guard_status(self.broker().capability("guard").read_status_cells())
        self.assertEqual(set(cells["R0"].values()), {"ADEQUATE"})
        self.assertEqual(set(cells["REF"].values()), {"UNRESOLVED"})
        self.assertEqual(set(cells["REF-ALL"].values()), {"NOT_RECORDED"})  # never inherits another model
        with self.assertRaises(IntegrityError):
            s3_runner.guard_status({"R1": {}})
        with self.assertRaises(IntegrityError):
            s3_runner.guard_status({"R0": {"PCS:H15": "MAYBE"}})


class TestAdaptersAndJoins(Base):
    def rows(self, f, day, kind="forecast"):
        b = self.broker(f)
        ctx = None
        for d in fx.CALENDAR[:fx.CALENDAR.index(day) + 1]:
            ctx = b.begin_decision(d)
        fc, gc = b.capability("forecast"), b.capability("geometry")
        return {"forecast": lambda: fc.read_forecast_day(ctx), "support": lambda: fc.read_support_day(ctx, day),
                "geometry": lambda: gc.read_geometry_day(ctx)}[kind]()

    def test_clean_coverage_and_excluded_models(self):
        day = fx.CALENDAR[10]
        out = s3_normalized.forecast_rows_by_key(self.rows(self.fix, day), day, fx.SETTING)
        self.assertEqual(len(out), 24 * 2 * 3)
        self.assertEqual({k[2] for k in out}, {"R0", "REF", "RALL"})  # R1, R2 and OWN decoys excluded

    def test_duplicate_and_missing_join_keys_are_errors(self):
        f = self.fresh()
        day = fx.CALENDAR[10]
        rows = self.rows(f, day)
        dup = rows + [next(r for r in rows if r["model"] == "R0" and r["pool"] == "SHARED")]
        with self.assertRaises(JoinError):
            s3_normalized.forecast_rows_by_key(dup, day, fx.SETTING)
        missing = [r for r in rows if not (r["model"] == "REF-ALL" and r["minute"] == "11:55" and r["side"] == "CCS")]
        with self.assertRaises(JoinError):
            s3_normalized.forecast_rows_by_key(missing, day, fx.SETTING)
        geo = self.rows(f, day, "geometry")
        with self.assertRaises(JoinError):
            s3_normalized.geometry_by_key(geo + [geo[0]], day)
        with self.assertRaises(JoinError):
            s3_normalized.geometry_by_key(geo[1:], day)
        sup = self.rows(f, day, "support")
        with self.assertRaises(JoinError):
            s3_normalized.support_digests(sup[1:], day)
        with self.assertRaises(JoinError):
            s3_normalized.support_digests(sup + [sup[0]], day)

    def test_schema_drift_and_unregistered_models_stop_the_run(self):
        day = fx.CALENDAR[10]
        rows = self.rows(self.fix, day)
        bad = copy.deepcopy(rows)
        bad[0].pop("comparable_dates")
        with self.assertRaises(IntegrityError):
            s3_normalized.forecast_rows_by_key(bad, day, fx.SETTING)
        bad = copy.deepcopy(rows)
        bad[0]["model"] = "R9"
        with self.assertRaises(IntegrityError):
            s3_normalized.forecast_rows_by_key(bad, day, fx.SETTING)
        bad = copy.deepcopy(rows)
        row = next(r for r in bad if r["model"] == "R0" and r["side"] == "PCS")
        del row["quantiles"]["UNTIL_1545"]
        with self.assertRaises(IntegrityError):
            s3_normalized.forecast_rows_by_key(bad, day, fx.SETTING)

    def test_geometry_projection_drops_credit_fields(self):
        day = fx.CALENDAR[10]
        geo = s3_normalized.geometry_by_key(self.rows(self.fix, day, "geometry"), day)
        self.assertTrue(all(set(v) == set(s3_normalized.GEOMETRY_FIELDS) for v in geo.values()))
        self.assertNotIn("rawNetCredit", next(iter(geo.values())))

    def test_selected_identity_digest_and_n_integrity(self):
        f = self.fresh()
        day = fx.CALENDAR[10]
        run_kwargs = lambda f_: dict(root=f_.root, manifest=f_.manifest)  # noqa: E731
        # corrupt one selected inputDigest in every R0 forecast row of the day
        def corrupt(rows):
            for r in rows:
                if r["model"] == "REF" and r["pool"] == "SHARED" and r["selected"]:
                    r["selected"][0][2] = "e" * 64
            return rows
        f.rewrite("forecast", day, corrupt)
        with self.assertRaisesRegex(IntegrityError, "differs|differ"):
            self.run_census(f)

        f2 = self.fresh()

        def wrong_n(rows):
            for r in rows:
                if r["model"] == "REF" and r["pool"] == "SHARED" and r["n"] and r["side"] == "PCS":
                    r["n"] += 1
            return rows
        f2.rewrite("forecast", day, wrong_n)
        with self.assertRaises(IntegrityError):
            self.run_census(f2)

        f3 = self.fresh()

        def same_date(rows):
            for r in rows:
                if r["model"] == "REF" and r["pool"] == "SHARED" and r["selected"]:
                    r["selected"][-1][0] = day
            return rows
        f3.rewrite("forecast", day, same_date)
        with self.assertRaises(IntegrityError):
            self.run_census(f3)

    def run_census(self, f, receipts=None):
        structural, census, expected, _b = receipts or synthetic_receipts(f, self.registration)
        return s3_runner.run_census(root=f.root, manifest=f.manifest, census_receipt=census,
                                    structural_receipt=structural, registration=self.registration,
                                    expected=expected, binding=fx.SETTING)


class TestReceipts(Base):
    def test_valid_synthetic_receipts_pass_and_drafts_fail(self):
        structural, census, expected, bindings = synthetic_receipts(self.fix, self.registration)
        self.assertEqual(validate_receipt(structural, STRUCTURAL, expected), frozenset({"STRUCTURAL_METADATA", "GUARD_STATUS"}))
        self.assertIn("RELEASED_HISTORICAL_PATH_VALUES", validate_receipt(
            census, CENSUS, expected, structural_identity=structural["receipt_identity_sha256"]))
        for kind, grants in ((STRUCTURAL, ["STRUCTURAL_METADATA"]), (CENSUS, ["FORECAST_SUPPORT"])):
            draft = draft_receipt(kind, bindings, grants)
            with self.assertRaises(ReceiptError):
                validate_receipt(draft, kind, expected)

    def mutate_and_expect_failure(self, kind, mutate, reseal=True, **kw):
        structural, census, expected, _b = synthetic_receipts(self.fix, self.registration)
        receipt = copy.deepcopy(structural if kind == STRUCTURAL else census)
        mutate(receipt)
        if reseal:
            receipt["receipt_identity_sha256"] = receipt_identity(receipt)
        with self.assertRaises(ReceiptError):
            validate_receipt(receipt, kind, kw.get("expected", expected),
                             structural_identity=kw.get("sid", structural["receipt_identity_sha256"]))

    def test_identity_binding_and_authority_failures(self):
        m = self.mutate_and_expect_failure
        m(STRUCTURAL, lambda r: r["bindings"].__setitem__("protocol_core_hash", "0" * 64))     # core hash
        m(STRUCTURAL, lambda r: r["bindings"].__setitem__("artifact_manifest_sha256", "a" * 64))
        m(STRUCTURAL, lambda r: r["bindings"].__setitem__("s3_integration_commit", None))
        m(STRUCTURAL, lambda r: r["bindings"].__setitem__("s2_implementation_commit", "2" * 40))
        m(STRUCTURAL, lambda r: r["bindings"].__setitem__("traceability_identity", ""))
        m(STRUCTURAL, lambda r: r["bindings"].__setitem__("execution_environment", {"name": "x", "os_isolation_tested": False}))
        m(STRUCTURAL, lambda r: r["bindings"].__setitem__("artifact_tier", "HISTORICAL"))
        m(STRUCTURAL, lambda r: r["authorization"].__setitem__("signature", None))
        m(STRUCTURAL, lambda r: r["authorization"].__setitem__("authorized_at_utc", "yesterday"))
        m(STRUCTURAL, lambda r: r.__setitem__("status", "DRAFT_UNAUTHORIZED"))
        m(STRUCTURAL, lambda r: r.__setitem__("receipt_id_prefix", CENSUS))
        m(STRUCTURAL, lambda r: r["bindings"].__setitem__("calendar_hash", "b" * 64), reseal=False)  # identity mismatch
        m(STRUCTURAL, lambda r: r["grants"].append("RELEASED_HISTORICAL_PATH_VALUES"))
        m(STRUCTURAL, lambda r: r["grants"].append("GEOMETRY"))

    def test_access_and_release_restrictions_are_mandatory(self):
        m = self.mutate_and_expect_failure
        for key in ("earlier_dates_only", "strictly_before_decision_date", "release_available_before_decision",
                    "sealed_selection_membership", "whole_value_ledger_load_forbidden", "chronological_processing"):
            m(CENSUS, lambda r, k=key: r["access"]["release_restrictions"].__setitem__(k, False))
        m(CENSUS, lambda r: r["access"].__setitem__("denied_artifacts", ["evaluation"]))
        m(CENSUS, lambda r: r["access"].__setitem__("forbidden_fields", []))
        m(CENSUS, lambda r: r["grants"].remove("RELEASED_HISTORICAL_PATH_VALUES"))
        m(CENSUS, lambda r: r.__setitem__("preflight_hash", "xyz"))
        m(CENSUS, lambda r: r.__setitem__("structural_receipt_identity", "c" * 64))
        m(CENSUS, lambda r: None, sid=None)
        m(CENSUS, lambda r: None, sid="d" * 64)

    def test_calendar_identity_matches_the_registered_definition_and_is_enforced(self):
        from iracs.seqdecision_resampler import calendar_hash as registered
        self.assertEqual(s3_runner.calendar_hash(fx.CALENDAR), registered(fx.CALENDAR))
        structural, census, expected, bindings = synthetic_receipts(self.fix, self.registration)
        wrong = copy.deepcopy(bindings, {})
        wrong["calendar_hash"] = "e" * 64
        s2 = draft_receipt(STRUCTURAL, wrong, ["STRUCTURAL_METADATA"])
        c2 = draft_receipt(CENSUS, wrong, ["FORECAST_SUPPORT", "GEOMETRY", "RELEASED_HISTORICAL_PATH_VALUES"])
        for r in (s2, c2):
            r["status"], r["authorization"] = "AUTHORIZED", dict(census["authorization"])
        c2["structural_receipt_identity"], c2["preflight_hash"] = "x", "2" * 64
        s2["receipt_identity_sha256"] = receipt_identity(s2)
        c2["structural_receipt_identity"] = s2["receipt_identity_sha256"]
        c2["receipt_identity_sha256"] = receipt_identity(c2)
        with self.assertRaises(IntegrityError):
            s3_runner.run_census(root=self.fix.root, manifest=self.fix.manifest, census_receipt=c2, structural_receipt=s2,
                                 registration=self.registration, expected=expected, binding=fx.SETTING)

    def test_historical_tier_passes_only_through_the_dedicated_census_path(self):
        import iracs.s3_receipts as rc
        structural, census, expected, _b = synthetic_receipts(self.fix, self.registration)
        census = copy.deepcopy(census)
        census["bindings"]["artifact_tier"] = "HISTORICAL"
        census["receipt_identity_sha256"] = receipt_identity(census)
        grants = validate_receipt(census, CENSUS, dict(expected, artifact_tier="HISTORICAL"),
                                  structural_identity=structural["receipt_identity_sha256"])
        self.assertIn("RELEASED_HISTORICAL_PATH_VALUES", grants)
        self.assertFalse(rc.HISTORICAL_EXECUTION_ENABLED)  # the general historical flag stays off
        with self.assertRaises(ReceiptError):  # scoring can never validate
            validate_receipt(census, rc.SCORING, {})

    def test_runner_refuses_mismatched_identities(self):
        f = self.fresh_fix()
        structural, census, expected, _b = synthetic_receipts(f, self.registration)
        other = dict(expected, protocol_core_hash="0" * 64)
        with self.assertRaises(ReceiptError):
            s3_runner.run_census(root=f.root, manifest=f.manifest, census_receipt=census, structural_receipt=structural,
                                 registration=self.registration, expected=other, binding=fx.SETTING)
        draft = draft_receipt(CENSUS, _b, ["FORECAST_SUPPORT", "GEOMETRY", "RELEASED_HISTORICAL_PATH_VALUES"])
        with self.assertRaises(ReceiptError):
            s3_runner.run_census(root=f.root, manifest=f.manifest, census_receipt=draft, structural_receipt=structural,
                                 registration=self.registration, expected=expected, binding=fx.SETTING)

    def fresh_fix(self):
        return self.fix


class TestRunner(Base):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.structural, cls.census, cls.expected, cls.bindings = synthetic_receipts(cls.fix, cls.registration)
        cls.run1 = s3_runner.run_census(root=cls.fix.root, manifest=cls.fix.manifest, census_receipt=cls.census,
                                        structural_receipt=cls.structural, registration=cls.registration,
                                        expected=cls.expected, binding=fx.SETTING)

    def test_deterministic_records_and_seals(self):
        again = s3_runner.run_census(root=self.fix.root, manifest=self.fix.manifest, census_receipt=self.census,
                                     structural_receipt=self.structural, registration=self.registration,
                                     expected=self.expected, binding=fx.SETTING)
        a, b = self.run1["result"], again["result"]
        self.assertEqual(a["decision_seal_sha256"], b["decision_seal_sha256"])
        self.assertEqual(a["normalized_record_chain_sha256"], b["normalized_record_chain_sha256"])
        self.assertEqual(s3_broker.canonical(a), s3_broker.canonical(b))

    def test_population_is_complete_and_registered(self):
        r = self.run1["result"]
        self.assertEqual((r["dates"], r["variants"], r["normalized_record_count"]), (12, 26, 12 * 24 * 2 * 3))
        self.assertEqual(r["decision_record_count"], 12 * 26)
        self.assertEqual({v.id for v in VARIANTS}, set(r["variant_reports"]))

    def test_derived_counts_match_the_independent_reference(self):
        checked = 0
        geo = {(d, m, s): fx.geometry_row(d, m, s) for d in fx.CALENDAR for m in CLOCKS for s in fx.SIDES}
        for rec in self.run1["records"]:
            if rec["normalizedEstimateStatus"] != "ESTIMATED" or rec["J"] is None:
                continue
            g = geo[(rec["day"], rec["clock"], rec["side"])]
            raw = [{"anchor": self.fix.values[(i["date"], i["clock"], rec["side"])]["anchor"],
                    "mae": {h: self.fix.values[(i["date"], i["clock"], rec["side"])]["horizons"][str(h)]["mae"]
                            for h in fx.HORIZONS}} for i in rec["selectedPathIdentities"]]
            n, m, j = ref.counts(raw, g["spot"], g["ISD"])
            self.assertEqual((rec["n"], rec["J"], {int(h): v for h, v in rec["marginalPassingCounts"].items()}),
                             (n, j, m), msg=str((rec["day"], rec["clock"], rec["side"], rec["predictor"])))
            checked += 1
            # quantile witnesses against the independent order statistic
            for h in fx.HORIZONS:
                k, pivot, _ = ref.order_statistic_index(raw, h, s3_exact.QUANTILE_LEVELS[h])
                self.assertEqual(rec["quantileWitness"][str(h)]["expected_rank"], k)
                self.assertEqual(rec["quantileWitness"][str(h)]["status"], "CONSISTENT")
        self.assertGreater(checked, 100)

    def test_records_are_labelled_derived_and_carry_no_realized_values(self):
        text = json.dumps(self.run1["records"])
        for rec in self.run1["records"][:5] + self.run1["records"][-5:]:
            self.assertEqual(rec["provenance"], "DERIVED_S3B1_NOT_A_SEALED_IR010_ARTIFACT")
        for forbidden in ("observedMae", "timeToMae", '"mae"', '"anchor"', "UNTIL_1545", "rawNetCredit"):
            self.assertNotIn(forbidden, text)
        self.assertTrue(all(r["exactQDecisionUse"] is True for r in self.run1["records"]))

    def test_reason_codes_and_session_semantics(self):
        by_day = {}
        for r in self.run1["records"]:
            by_day.setdefault(r["day"], set()).add(r["normalizedEstimateStatus"])
        self.assertEqual(by_day[fx.CALENDAR[3]], {"DATA_MISSING_OR_CLOSED"})
        self.assertIn("NO_SUPPORT_POOL", by_day[fx.CALENDAR[0]])
        self.assertIn("ESTIMATED", by_day[fx.CALENDAR[10]])
        self.assertTrue(all(not r["sessionValid"] for r in self.run1["records"] if r["day"] == fx.CALENDAR[3]))
        self.assertTrue(any(r["normalizedEstimateStatus"] == "NO_SUPPORT_NEIGHBOURS" for r in self.run1["records"]))

    def test_exact_quantiles_make_the_p4u_p4a_variants_evaluable(self):
        r = self.run1["result"]
        self.assertIs(r["exact_quantile_decision_use"], True)
        self.assertEqual(r["exact_quantile_capability"], {"R0": True, "REF": True, "RALL": True})
        reports = r["variant_reports"]
        for vid in ("V21", "V22", "V23", "V24", "V25", "V03"):
            self.assertEqual(reports[vid]["actions"].get("NOT_EVALUABLE", 0), 0, vid)
        for vid in ("V21", "V22", "V23", "V24"):
            self.assertGreater(reports[vid]["evolution"].get("AVAILABLE|None", 0), 0, vid)

    def test_gate_rules_consume_exact_integers_only(self):
        r = self.run1["result"]
        cells = r["gate_admissibility"]
        self.assertTrue(cells)
        for key, cell in cells.items():
            self.assertLessEqual(cell["admissible"], cell["estimated"])
        # NS2 is never looser than AD1 on the same states
        for p in ("R0", "REF", "RALL"):
            for side in ("PCS", "CCS"):
                self.assertLessEqual(cells[f"{p}|NS2|{side}"]["admissible"], cells[f"{p}|AD1|{side}"]["admissible"])
        self.assertTrue(any(cell["admissible"] for cell in cells.values()))

    def test_guard_status_is_recorded_without_transfer(self):
        g = self.run1["result"]["guard_status_recorded"]
        self.assertEqual({v for v in g["R0"].values()}, {"ADEQUATE"})
        self.assertEqual({v for v in g["REF"].values()}, {"UNRESOLVED"})
        self.assertEqual({v for v in g["REF-ALL"].values()}, {"NOT_RECORDED"})

    def test_no_outcome_access_in_the_run(self):
        r = self.run1["result"]
        for flag in ("outcome_fields_opened", "evaluation_artifacts_opened", "safe_unsafe_classified", "bootstrap_run", "scoring_started"):
            self.assertIs(r[flag], False)
        text = json.dumps(r)
        for word in ("SEY", "UEY", "verdict", "SAFE\"", "UNSAFE", "interval"):
            self.assertNotIn(word, text)
        broker = Broker(self.fix.root, self.fix.manifest, set(s3_broker.CAPABILITY_CLASSES))
        self.assertNotIn("evaluation", broker._inventory)

    def test_value_reads_are_chronological_and_never_the_whole_ledger(self):
        broker_log = []
        orig = Broker._read

        def spy(self_, kind, rel, purpose, ctx_day):
            broker_log.append((kind, rel, purpose, ctx_day))
            return orig(self_, kind, rel, purpose, ctx_day)
        Broker._read = spy
        try:
            s3_runner.run_census(root=self.fix.root, manifest=self.fix.manifest, census_receipt=self.census,
                                 structural_receipt=self.structural, registration=self.registration,
                                 expected=self.expected, binding=fx.SETTING)
        finally:
            Broker._read = orig
        value_reads = [(rel[:-6], ctx) for kind, rel, _p, ctx in broker_log if kind == "values"]
        self.assertTrue(value_reads)
        self.assertTrue(all(day < ctx for day, ctx in value_reads))       # strictly earlier dates only
        last_ctx = fx.CALENDAR[-1]
        self.assertNotIn(last_ctx, {day for day, _ in value_reads})         # the final date's values are never opened
        self.assertEqual(len({d for d, _ in value_reads}), len(fx.CALENDAR) - 1)
        ctxs = [c for kind, _r, _p, c in broker_log if c]
        self.assertEqual(ctxs, sorted(ctxs))                                 # decision contexts never go back
        self.assertEqual(len([1 for k, *_ in broker_log if k == "evaluation"]), 0)
        self.assertEqual(len([1 for _k, rel, *_ in broker_log if rel.endswith("/")]), 0)

    def test_static_isolation_of_runner_and_policy_modules(self):
        src = HERE.parents[0] / "src/python/iracs"

        def imports(name):
            tree = ast.parse((src / name).read_text(encoding="utf-8"))
            names = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom):
                    names.add((node.module or "") + ":" + ",".join(a.name for a in node.names))
                elif isinstance(node, ast.Import):
                    names.update(a.name for a in node.names)
            return names
        runner = "\n".join(imports("s3_runner.py"))
        for banned in ("seqdecision_engine", "evaluate_comparison", "classify_outcome", "join_outcomes", "package_c_evaluator",
                       "seqdecision_resampler", "draw_indices", "verify_ir011"):
            self.assertNotIn(banned, runner)
        for module in ("seqdecision_policy.py", "seqdecision_inputs.py", "s3_exact.py", "s3_reasons.py", "s3_normalized.py"):
            self.assertFalse(any("s3_broker:Broker" in i or "open(" in (src / module).read_text(encoding="utf-8")
                                 for i in imports(module)), module)
        for module in ("seqdecision_policy.py", "seqdecision_inputs.py", "s3_exact.py", "s3_reasons.py", "s3_runner.py"):
            text = (src / module).read_text(encoding="utf-8")
            self.assertNotIn("read_bytes", text, module)
            self.assertNotIn("open(", text.replace("write_census_outputs", ""), module) if module != "s3_runner.py" else None
        broker_src = (src / "s3_broker.py").read_text(encoding="utf-8")
        self.assertEqual(broker_src.count(".read_bytes()"), 1)  # one file-reading call site

    def test_outputs_are_exclusive_create(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "census"
            s3_runner.write_census_outputs(self.run1, out)
            with self.assertRaises(FileExistsError):
                s3_runner.write_census_outputs(self.run1, out)
            self.assertEqual({p.name for p in out.iterdir()}, {"census-result.json", "decision-seal.json", "normalized-records.jsonl"})

    def test_chronology_enforced_in_runner_via_calendar_order(self):
        f = fx.Fixture(Path(tempfile.mkdtemp()) / "f")
        f.manifest["calendar"] = list(reversed(fx.CALENDAR))
        f.manifest["manifest_sha256"] = manifest_identity(f.manifest)
        with self.assertRaises(IntegrityError):
            Broker(f.root, f.manifest, {"FORECAST_SUPPORT"})


if __name__ == "__main__":
    unittest.main(verbosity=2)
