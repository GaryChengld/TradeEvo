"""Repair 002-B R10 unit tests: hardening beyond the Repair 001/002-A suite.

Every input is invented. Nothing here opens a research artifact.
"""

from __future__ import annotations

import ast
import decimal
from dataclasses import replace
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import random
import shutil
import tempfile
import unittest

from iracs.seqdecision_config import load_engine_config
from iracs.seqdecision_engine import make_synthetic_receipt, structural_preflight
from iracs.seqdecision_evaluation import (
    Comparison, DateResult, classify_outcome, evaluate_comparison, validate_comparison_identity,
)
from iracs.seqdecision_inputs import ClockState, NeighborIdentity
from iracs.seqdecision_policy import (
    CLOCKS, VARIANTS, conflict_tiebreak, evaluate_variant, evolution_descriptor, gate_admissible,
)
from iracs.seqdecision_protocol import (
    CORE_DOCUMENTS, CORE_RELATIVE_DIR, canonical_json_bytes, compute_protocol_core_hash,
    load_and_validate_registration, validate_synthetic_receipt,
)
from iracs.seqdecision_resampler import draw_indices, stream_identity
from ir011_synthetic_helpers import CALENDAR, PATHS
import ir011_repair002b_fixtures as fixtures

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "strategies/iracs/src/python/iracs"
CORE = "0f48fa7a496667fcf26f04c3e6a4328f3d8bb9d137ffea77e10f104f20818967"

# Fixed vectors produced once by an independent SHA-256 implementation written
# from PRM-TIE (seed string 'IRACS-SEQDECISION-0.1|TIEBREAK|date|clock', last
# digest byte parity: even -> PCS, odd -> CCS). They are literals, not recomputed.
TIE_BREAK_VECTORS = (
    ('2026-01-01', '10:00', 'CCS'), ('2026-01-01', '10:05', 'CCS'),
    ('2026-01-01', '10:10', 'CCS'), ('2026-01-01', '11:55', 'PCS'),
    ('2026-04-01', '10:00', 'PCS'), ('2026-04-01', '10:05', 'PCS'),
    ('2026-04-01', '10:10', 'CCS'), ('2026-04-01', '11:55', 'PCS'),
    ('2026-05-15', '10:00', 'PCS'), ('2026-05-15', '10:05', 'CCS'),
    ('2026-05-15', '10:10', 'CCS'), ('2026-05-15', '11:55', 'CCS'),
    ('2026-06-30', '10:00', 'CCS'), ('2026-06-30', '10:05', 'CCS'),
    ('2026-06-30', '10:10', 'CCS'), ('2026-06-30', '11:55', 'PCS'),
    ('2026-12-07', '10:00', 'PCS'), ('2026-12-07', '10:05', 'CCS'),
    ('2026-12-07', '10:10', 'PCS'), ('2026-12-07', '11:55', 'PCS'),
)


def independent_tiebreak(day: str, clock: str) -> str:
    digest = sha256(f"IRACS-SEQDECISION-0.1|TIEBREAK|{day}|{clock}".encode("utf-8")).digest()
    return "PCS" if digest[-1] % 2 == 0 else "CCS"


def _units(value: Decimal) -> int:
    return fixtures.to_units(value)


def _state(**overrides):
    base = dict(day=CALENDAR[0], clock="10:00", side="PCS", predictor="R0", session_valid=True,
                geometry_state="VALID", spot=Decimal("5000"), isd=Decimal("20"),
                estimate_status="ESTIMATED", estimate_reason=None, causal_available=True, n=30,
                joint_pass_count=30, marginal_pass_counts={h: 30 for h in (15, 30, 60, 120)},
                quantiles_bp={(90, 15): Decimal("1"), (80, 30): Decimal("1"),
                              (90, 60): Decimal("1"), (90, 120): Decimal("1")},
                selected_neighbors=tuple(NeighborIdentity(*x) for x in PATHS[:30]),
                quantiles_complete=True)
    base.update(overrides)
    return ClockState(**base)


class TestRepair002BUnit(unittest.TestCase):
    # ---------------------------------------------------------------- R10: tie-break
    def test_r10_fixed_independent_tie_break_vectors(self):
        for day, clock, expected in TIE_BREAK_VECTORS:
            self.assertEqual(independent_tiebreak(day, clock), expected, (day, clock))
            self.assertEqual(conflict_tiebreak(day, clock), expected, (day, clock))
        sides = set()
        for day in fixtures.MAIN_CALENDAR:
            for clock in CLOCKS:
                got = conflict_tiebreak(day, clock)
                self.assertEqual(got, independent_tiebreak(day, clock))
                sides.add(got)
        self.assertEqual(sides, {"PCS", "CCS"})

    # ---------------------------------------------------------------- R10: path-set counts
    def test_r10_gate_decisions_from_independently_counted_path_sets(self):
        rng = random.Random(20261211)
        p_level = {15: 90, 30: 80, 60: 90, 120: 90}
        checked = 0
        for n in (30, 31, 60, 61, 90):
            for _ in range(60):
                # Each synthetic path carries its own per-horizon pass flag; m_h and J are
                # recounted here from the path set, then handed to the gate as exact integers.
                bias = rng.choice((0.80, 0.90, 0.95, 1.0))
                paths = [tuple(rng.random() < bias for _ in p_level) for _ in range(n)]
                m = {h: sum(path[i] for path in paths) for i, h in enumerate(p_level)}
                j = sum(all(path) for path in paths)
                state = _state(n=n, joint_pass_count=j, marginal_pass_counts=m)
                for gate in ("AD1", "AD2", "NS1", "NS2"):
                    thresholds = {}
                    for h, p in p_level.items():
                        level = 90 if gate == "AD2" and h == 30 else p
                        # exact-decimal ceiling of p (n + 1) / 100
                        thresholds[h] = int((Decimal(level) * Decimal(n + 1) / Decimal(100))
                                            .to_integral_value(rounding=decimal.ROUND_CEILING))
                    expected = all(m[h] >= thresholds[h] for h in p_level)
                    if gate == "NS1":
                        expected = expected and j >= int((Decimal("0.80") * n).to_integral_value(rounding=decimal.ROUND_CEILING))
                    if gate == "NS2":
                        expected = expected and j >= int((Decimal("0.90") * n).to_integral_value(rounding=decimal.ROUND_CEILING))
                    self.assertIs(gate_admissible(state, gate), expected, (n, gate, m, j))
                    checked += 1
        self.assertEqual(checked, 1200)

    # ---------------------------------------------------------------- R10: exact arithmetic
    def test_r10_descriptor_signs_equal_independent_integer_cross_products(self):
        rng = random.Random(7)

        def number(scale_digits: int):
            units = rng.choice((0, 1, 2, 10 ** 30, 10 ** 31, rng.randrange(10 ** scale_digits)))
            return fixtures.dec(units)

        agreements = 0
        for _ in range(400):
            qp, qt = number(40), number(40)
            if rng.random() < 0.4:
                qt = qp
            spot_p, spot_t = Decimal("5000"), Decimal("5000") if rng.random() < 0.5 else Decimal("5000.5")
            isd_p = fixtures.dec(20 * 10 ** 32 + rng.choice((0, 0, 1000, -1000)))
            isd_t = fixtures.dec(20 * 10 ** 32 + rng.choice((0, 0, 1000, -1000)))
            previous = _state(clock="10:00", spot=spot_p, isd=isd_p,
                              quantiles_bp={(90, 15): qp, (80, 30): qp, (90, 60): qp, (90, 120): qp})
            current = _state(clock="10:05", spot=spot_t, isd=isd_t,
                             quantiles_bp={(90, 15): qt, (80, 30): qt, (90, 60): qt, (90, 120): qt})
            # Independent common-scale integer cross products (no Fraction, no Decimal arithmetic).
            q_t, q_p = _units(qt), _units(qp)
            s_t, s_p = _units(spot_t), _units(spot_p)
            i_t, i_p = _units(isd_t), _units(isd_p)
            adr_cross = q_t * s_t * i_p - q_p * s_p * i_t
            geometry_cross = i_t * s_p - i_p * s_t
            sign = lambda x: (x > 0) - (x < 0)  # noqa: E731
            for kind, expected_admissible in (("U", q_t <= q_p), ("A", adr_cross <= 0)):
                got = evolution_descriptor(current, previous, kind)
                self.assertEqual(got["admissible"], expected_admissible, (kind, qt, qp))
                for horizon in (15, 30, 60, 120):
                    values = got["horizons"][horizon]
                    self.assertEqual(values["sQ"], sign(q_t - q_p))
                    self.assertEqual(values["sG"], sign(geometry_cross))
                    self.assertEqual(values["sA"], sign(adr_cross))
                agreements += 1
        self.assertEqual(agreements, 800)

    def test_r10_exact_boundary_counterexamples_under_a_tiny_decimal_context(self):
        """Decisions must not depend on the Decimal context: run them at 5 digits with Inexact trapped."""
        previous_context = decimal.getcontext().copy()
        try:
            decimal.getcontext().prec = 5
            decimal.getcontext().traps[decimal.Inexact] = True
            decimal.getcontext().traps[decimal.Rounded] = True
            q_p = fixtures.dec(10 ** 32)
            q_t = fixtures.dec(10 ** 32 + 1)  # one 1e-32 unit above, invisible to 28 digits
            previous = _state(clock="10:00", quantiles_bp={(90, 15): q_p, (80, 30): q_p, (90, 60): q_p, (90, 120): q_p})
            current = _state(clock="10:05", quantiles_bp={(90, 15): q_t, (80, 30): q_t, (90, 60): q_t, (90, 120): q_t})
            self.assertFalse(evolution_descriptor(current, previous, "U")["admissible"])
            self.assertFalse(evolution_descriptor(current, previous, "A")["admissible"])
            self.assertEqual(evolution_descriptor(current, previous, "A")["horizons"][15]["sA"], 1)
            isd_t = fixtures.dec(20 * 10 ** 32 + 1000)
            geometry_current = replace(current, quantiles_bp=previous.quantiles_bp, isd=isd_t)
            self.assertEqual(evolution_descriptor(geometry_current, previous, "U")["horizons"][15]["sG"], 1)
            limit_equal = "8.000000000000000000000000000000"  # exactly 0.40 x 20
            self.assertEqual(classify_outcome("20", {h: {"status": "COMPLETE", "observedMae": v}
                                                     for h, v in ((15, limit_equal), (30, "10"), (60, "16"), (120, "20"))}),
                             "SAFE")
            self.assertEqual(classify_outcome("20", {15: {"status": "COMPLETE",
                                                          "observedMae": "8.000000000000000000000000000001"}}),
                             "UNSAFE")
        finally:
            decimal.setcontext(previous_context)

    def test_r10_no_rounded_division_in_the_decision_path(self):
        """SV-08 static check: no true division, logarithm, float, rounding or quantize in decision code."""
        forbidden_calls = {"log", "log10", "log2", "ln", "exp", "sqrt", "float", "round", "quantize", "pow"}
        targets = {
            "seqdecision_policy.py": {"evolution_descriptor", "gate_admissible", "required_passes",
                                       "evolution_attribution", "_sign", "evaluate_variant"},
            "seqdecision_evaluation.py": {"classify_outcome", "verdict_from_intervals", "_floor_failures",
                                          "_guard_ok"},
        }
        inspected = 0
        for filename, names in targets.items():
            tree = ast.parse((SRC / filename).read_text(encoding="utf-8"))
            parents = {child: parent for parent in ast.walk(tree) for child in ast.iter_child_nodes(parent)}
            for node in ast.walk(tree):
                if not (isinstance(node, ast.FunctionDef) and node.name in names):
                    continue
                inspected += 1
                for sub in ast.walk(node):
                    if isinstance(sub, ast.BinOp) and isinstance(sub.op, ast.Div):
                        self.fail(f"true division in decision function {filename}:{node.name}:{sub.lineno}")
                    if isinstance(sub, ast.Call):
                        called = sub.func.attr if isinstance(sub.func, ast.Attribute) else getattr(sub.func, "id", "")
                        self.assertNotIn(called, forbidden_calls, f"{filename}:{node.name}:{sub.lineno}")
                    if isinstance(sub, ast.Attribute) and sub.attr == "isdbp":
                        # ISDbp is the protocol-defined exact rational; it may only be STORED as a
                        # diagnostic string, never feed a hold, sign or comparison.
                        carrier = parents[sub]
                        while not isinstance(carrier, (ast.Dict, ast.Compare, ast.FunctionDef)):
                            carrier = parents[carrier]
                        self.assertIsInstance(carrier, ast.Dict, f"isdbp used outside a stored diagnostic: {sub.lineno}")
        # floor division appears only in the integer rank rules, never in descriptors
        descriptor = next(n for n in ast.walk(ast.parse((SRC / "seqdecision_policy.py").read_text(encoding="utf-8")))
                          if isinstance(n, ast.FunctionDef) and n.name == "evolution_descriptor")
        self.assertFalse([s for s in ast.walk(descriptor) if isinstance(s, ast.BinOp) and isinstance(s.op, ast.FloorDiv)])
        self.assertEqual(inspected, 10)

    # ---------------------------------------------------------------- R10: import graph
    def test_r10_policy_import_graph_is_outcome_free(self):
        stdlib = {"__future__", "dataclasses", "decimal", "fractions", "hashlib", "typing", "datetime", "re"}

        def imports(module: str):
            tree = ast.parse((SRC / f"{module}.py").read_text(encoding="utf-8"))
            internal, external = set(), set()
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom):
                    if node.level == 1 and node.module:
                        internal.add(node.module)
                    elif node.level == 0 and node.module:
                        external.add(node.module.split(".")[0])
                elif isinstance(node, ast.Import):
                    external.update(a.name.split(".")[0] for a in node.names)
            return internal, external

        seen, queue, external_all = set(), ["seqdecision_policy"], set()
        while queue:
            module = queue.pop()
            if module in seen:
                continue
            seen.add(module)
            internal, external = imports(module)
            external_all |= external
            queue.extend(sorted(internal))
        self.assertEqual(seen, {"seqdecision_policy", "seqdecision_inputs"})
        self.assertLessEqual(external_all, stdlib)
        for forbidden in ("seqdecision_evaluation", "seqdecision_engine", "seqdecision_resampler",
                          "seqdecision_protocol", "seqdecision_config"):
            self.assertNotIn(forbidden, seen)
        # The evaluator, not the policy, joins outcomes: only the evaluation and engine modules touch labels.
        for name in ("seqdecision_policy.py", "seqdecision_inputs.py"):
            text = (SRC / name).read_text(encoding="utf-8")
            self.assertNotIn("classify_outcome", text)
            self.assertNotIn("observedMae", text)

    # ---------------------------------------------------------------- R10: stream registry
    def test_r10_stream_registry_mismatch_missing_and_extra_entries_are_rejected(self):
        registration = load_and_validate_registration(ROOT)
        config = load_engine_config(ROOT)
        calendar = fixtures.SMALL_CALENDAR
        days = fixtures.build_days("small", calendar)
        good = make_synthetic_receipt(registration, calendar)
        self.assertEqual(structural_preflight(days, config, registration, good)["status"], "PASS")
        key = next(iter(good["stream_registry"]))
        for mutate in (lambda r: r["stream_registry"].__setitem__(key, "0" * 64),
                       lambda r: r["stream_registry"].pop(key),
                       lambda r: r["stream_registry"].__setitem__("EXTRA|FULL|5|10000", "1" * 64),
                       lambda r: r.pop("stream_registry")):
            bad = json.loads(json.dumps(good))
            mutate(bad)
            with self.assertRaisesRegex(ValueError, "stream registry"):
                structural_preflight(days, config, registration, bad)

    # ---------------------------------------------------------------- R10: source-index substitution
    def test_r10_source_index_substitution_is_rejected(self):
        calendar = fixtures.SMALL_CALENDAR
        a = tuple(DateResult(d, "V03", "ENTER", "10:00", "PCS", "SAFE", "20") for d in calendar)
        b = tuple(DateResult(d, "V01", "NO_TRADE", None, None, "NOT_ENTERED", None) for d in calendar)
        rows = {"V03": a, "V01": b}
        own, _ = stream_identity(CORE, "SYNTHETIC", "SCMP11-V03-PCS", "SIDE_PCS", calendar, 5, 10_000)
        source, _ = stream_identity(CORE, "SYNTHETIC", "PCMP5", "FULL", calendar, 5, 10_000)
        wrong_source, _ = stream_identity(CORE, "SYNTHETIC", "SCMP2", "FULL", calendar, 5, 10_000)
        registered = draw_indices(len(calendar), 5, source, 10_000)
        comparison = Comparison("SCMP11-V03-PCS", "V03", "V01", "F", False)
        guards = {"R0": {}}

        def run(indexes, source_id):
            return evaluate_comparison(comparison, rows, calendar, CORE, guards, population_id="SIDE_PCS",
                                       expected_stream_id=own, precomputed_indexes=indexes,
                                       source_stream_id=source_id)

        self.assertEqual(run(registered, source)["index_sequence_source_stream_id"], source)
        with self.assertRaisesRegex(ValueError, "do not match the registered source stream"):
            run(draw_indices(len(calendar), 5, wrong_source, 10_000), source)  # indices of another stream
        with self.assertRaisesRegex(ValueError, "do not match the registered source stream"):
            run(draw_indices(len(calendar), 5, own, 10_000), source)  # side run's own stream substituted
        with self.assertRaisesRegex(ValueError, "do not match the registered source stream"):
            run((registered[1], registered[0], *registered[2:]), source)  # two draws swapped
        with self.assertRaisesRegex(ValueError, "do not match the registered source stream"):
            run(tuple(tuple((i + 1) % len(calendar) for i in row) for row in registered), source)
        with self.assertRaisesRegex(ValueError, "registered combined index stream"):
            run(registered, wrong_source)  # claiming the wrong source stream
        with self.assertRaisesRegex(ValueError, "registered combined index stream"):
            run(None, source)

    # ---------------------------------------------------------------- R10: comparison override
    def test_r10_registered_comparison_override_is_rejected_for_every_registered_identity(self):
        from iracs.seqdecision_evaluation import PRIMARY_COMPARISONS, SECONDARY_COMPARISONS
        for item in (*PRIMARY_COMPARISONS, *SECONDARY_COMPARISONS):
            validate_comparison_identity(item)
            flipped = replace(item, kind="I" if item.kind == "F" else "F")
            with self.assertRaisesRegex(ValueError, "differs from registry"):
                validate_comparison_identity(flipped)
            with self.assertRaisesRegex(ValueError, "differs from registry"):
                validate_comparison_identity(replace(item, primary=not item.primary))
            with self.assertRaisesRegex(ValueError, "differs from registry"):
                validate_comparison_identity(replace(item, a="V00" if item.a != "V00" else "V01"))
        with self.assertRaisesRegex(ValueError, "not in the registered comparison registry"):
            validate_comparison_identity(Comparison("PCMP9", "V03", "V01", "F", True))
        calendar = tuple(f"2026-04-{d:02d}" for d in range(1, 11))
        rows = tuple(DateResult(d, "V03", "NO_TRADE", None, None, "NOT_ENTERED", None) for d in calendar)
        other = tuple(DateResult(d, "V11", "NO_TRADE", None, None, "NOT_ENTERED", None) for d in calendar)
        sid, _ = stream_identity(CORE, "SYNTHETIC", "PCMP1", "FULL", calendar, 5, 10_000)
        with self.assertRaisesRegex(ValueError, "differs from registry"):
            evaluate_comparison(Comparison("PCMP1", "V03", "V11", "F", True), {"V03": rows, "V11": other},
                                calendar, CORE, {}, expected_stream_id=sid)

    # ---------------------------------------------------------------- R10: identities
    def test_r10_hash_layers_are_acyclic_by_perturbation_and_amendment_invalidates_identities(self):
        edges = {  # SM-19 layers: node -> the nodes it depends on
            "core": set(), "registration": {"core"}, "stream_registry": {"core"},
            "matrix": {"core"}, "receipt": {"registration", "core", "stream_registry", "matrix"},
        }
        order, remaining = [], dict(edges)
        while remaining:
            ready = sorted(n for n, deps in remaining.items() if deps <= set(order))
            self.assertTrue(ready, "dependency cycle")
            order.append(ready[0])
            remaining.pop(ready[0])
        self.assertEqual(order[0], "core")
        self.assertEqual(order[-1], "receipt")

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "base"
            core_dir = base / CORE_RELATIVE_DIR
            shutil.copytree(ROOT / CORE_RELATIVE_DIR, core_dir)
            h0, _ = compute_protocol_core_hash(base)
            self.assertEqual(h0, CORE)
            registration = load_and_validate_registration(base)
            # Downstream artifacts and non-normative files never move the core hash.
            (core_dir / "stream-registry.json").write_text('{"x":1}\n', encoding="utf-8")
            (core_dir / "traceability-matrix.json").write_text('{"y":2}\n', encoding="utf-8")
            (core_dir / "README.md").write_text("changed\n", encoding="utf-8")
            (core_dir / "owner-decisions.md").write_text("changed\n", encoding="utf-8")
            self.assertEqual(compute_protocol_core_hash(base)[0], h0)
            stream0, _ = stream_identity(h0, "SYNTHETIC", "PCMP1", "FULL", CALENDAR, 5)
            receipt0 = make_synthetic_receipt(registration, CALENDAR)
            validate_synthetic_receipt(receipt0, registration)
            # An amendment of any one core document changes every dependent identity.
            amended = base / "amended" / CORE_RELATIVE_DIR
            shutil.copytree(core_dir, amended)
            target = amended / CORE_DOCUMENTS[3]
            target.write_bytes(target.read_bytes() + b"\nAmendment text.\n")
            h1, _ = compute_protocol_core_hash(base / "amended")
            self.assertNotEqual(h1, h0)
            stream1, _ = stream_identity(h1, "SYNTHETIC", "PCMP1", "FULL", CALENDAR, 5)
            self.assertNotEqual(stream1, stream0)
            with self.assertRaises(ValueError):
                load_and_validate_registration(base / "amended")  # manifest and registration bind the old core
            with self.assertRaises(PermissionError):
                validate_synthetic_receipt(receipt0, dict(registration, protocol_core_hash=h1))
            calendar = fixtures.SMALL_CALENDAR
            a = tuple(DateResult(d, "V03", "NO_TRADE", None, None, "NOT_ENTERED", None) for d in calendar)
            b = tuple(DateResult(d, "V01", "NO_TRADE", None, None, "NOT_ENTERED", None) for d in calendar)
            old_stream, _ = stream_identity(h0, "SYNTHETIC", "PCMP5", "FULL", calendar, 5)
            with self.assertRaisesRegex(ValueError, "does not match registered"):
                evaluate_comparison(Comparison("PCMP5", "V03", "V01", "F", True), {"V03": a, "V01": b},
                                    calendar, h1, {}, expected_stream_id=old_stream)
            # A mutated stream registry or matrix cannot be fed back into the core.
            (core_dir / "traceability-matrix.json").write_text('{"y":3}\n', encoding="utf-8")
            self.assertEqual(compute_protocol_core_hash(base)[0], h0)

    # ---------------------------------------------------------------- R10: tier separation (SM-21)
    def test_r10_exploratory_confirmatory_and_synthetic_identities_never_coincide(self):
        calendar_a, calendar_b = fixtures.SMALL_CALENDAR, fixtures.MAIN_CALENDAR[:12]
        seen = {}
        for tier in ("EXPLORATORY", "CONFIRMATORY", "SYNTHETIC"):
            for name, calendar in (("a", calendar_a), ("b", calendar_b)):
                identity, payload = stream_identity(CORE, tier, "PCMP1", "FULL", calendar, 5, 10_000)
                self.assertEqual(payload["tier"], tier)
                self.assertNotIn(identity, seen.values())
                seen[(tier, name)] = identity
        self.assertEqual(len(set(seen.values())), 6)
        with self.assertRaisesRegex(ValueError, "unknown stream tier"):
            stream_identity(CORE, "RESEARCH", "PCMP1", "FULL", calendar_a, 5, 10_000)

    # ---------------------------------------------------------------- R10: fixture sanity
    def test_r10_fixture_contains_sub_28_digit_exactness_cases_that_rounding_would_change(self):
        """The invented multi-month inputs include steps a 28-digit Decimal context would erase."""
        days = fixtures.build_days("main", fixtures.MAIN_CALENDAR)
        tiny_q = tiny_isd = flips = 0
        context = decimal.Context(prec=28)
        for item in days:
            for side in ("PCS", "CCS"):
                for model in ("R0", "REF", "RALL"):
                    series = [item.states[(c, side, model)] for c in CLOCKS]
                    for prev, cur in zip(series, series[1:]):
                        if not (prev.quantiles_complete and cur.quantiles_complete and prev.geometry_valid
                                and cur.geometry_valid and prev.taxonomy_state is None and cur.taxonomy_state is None):
                            continue
                        key = (90, 15)
                        if abs(_units(cur.quantiles_bp[key]) - _units(prev.quantiles_bp[key])) == 1:
                            tiny_q += 1
                        if abs(_units(cur.isd) - _units(prev.isd)) == fixtures.ISD_TINY:
                            tiny_isd += 1
                        exact = (Fraction(cur.quantiles_bp[key]) * Fraction(cur.spot) * Fraction(prev.isd) -
                                 Fraction(prev.quantiles_bp[key]) * Fraction(prev.spot) * Fraction(cur.isd))
                        rounded = (context.multiply(context.multiply(cur.quantiles_bp[key], cur.spot), prev.isd) -
                                   context.multiply(context.multiply(prev.quantiles_bp[key], prev.spot), cur.isd))
                        flips += (exact > 0) != (rounded > 0) or (exact == 0) != (rounded == 0)
        self.assertGreater(tiny_q, 0)
        self.assertGreater(tiny_isd, 0)
        self.assertGreater(flips, 0, "no fixture pair distinguishes exact from 28-digit arithmetic")

    def test_r10_fixture_is_deterministic_and_uses_no_float(self):
        first = fixtures.build_days("small", fixtures.SMALL_CALENDAR, r0_exact_quantiles=False)
        second = fixtures.build_days("small", fixtures.SMALL_CALENDAR, r0_exact_quantiles=False)
        self.assertEqual(first, second)
        for item in first:
            for state in item.states.values():
                for value in (state.spot, state.isd, *state.quantiles_bp.values()):
                    self.assertNotIsInstance(value, float)
        self.assertTrue(all(item.exact_quantile_capability == {"R0": False, "REF": True, "RALL": True}
                            for item in first))
        outcomes = fixtures.build_outcomes("small", first)
        self.assertEqual(outcomes, fixtures.build_outcomes("small", second))
        first_day = first[3]
        labels = set()
        for (day, clock, side), rows in outcomes.items():
            if day != first_day.day:
                continue
            geometry = next(s for (c, sd, _m), s in first_day.states.items()
                            if c == clock and sd == side and s.geometry_valid)
            labels.add(classify_outcome(geometry.isd, rows))
        self.assertTrue(labels and labels <= {"SAFE", "UNSAFE", "UNKNOWN"})


if __name__ == "__main__":
    unittest.main()
