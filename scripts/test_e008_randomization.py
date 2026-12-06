"""Synthetic tests for scripts/e008-randomization.py (E008 design revision 1). Synthetic dates only; no real file."""
import collections
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("e008_randomization", HERE / "e008-randomization.py")
r = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(r)

DEV = [f"2020-01-{d:02d}" for d in range(1, 8)]
REF = [f"2020-02-{d:02d}" for d in range(1, 6)]
PERIODS = {"development": DEV, "reference": REF}


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class Primitives(unittest.TestCase):
    def test_seed_follows_the_documented_byte_format(self):
        self.assertEqual(r.seed_hex("C", 0), sha("E008-RNG-1|seed|C|20261206|0"))
        self.assertEqual(r.seed_hex("D", 999), sha("E008-RNG-1|seed|D|20261206|999"))
        self.assertNotEqual(r.seed_hex("C", 1), r.seed_hex("D", 1))
        self.assertNotEqual(r.seed_hex("C", 1, master=20261207), r.seed_hex("C", 1))

    def test_arm_c_draw_is_the_low_bit_of_the_first_byte(self):
        s = r.seed_hex("C", 3)
        for date, time in (("2020-01-01", "10:00"), ("2020-01-02", "14:55")):
            b = hashlib.sha256(f"E008-RNG-1|C-draw|{s}|{date}|{time}".encode()).digest()[0]
            self.assertEqual(r.c_draw(s, date, time), "C" if b & 1 == 0 else "P")

    def test_u64_stream_counter_encoding(self):
        st = r.Stream("k")
        want = int.from_bytes(hashlib.sha256(b"k|0").digest()[:8], "big")
        self.assertEqual(st.next_u64(), want)
        self.assertEqual(st.counter, 1)
        self.assertEqual(st.next_u64(), int.from_bytes(hashlib.sha256(b"k|1").digest()[:8], "big"))

    def test_uniform_int_rejects_values_above_the_largest_multiple(self):
        class Fake:
            def __init__(self, xs):
                self.xs = list(xs)

            def next_u64(self):
                return self.xs.pop(0)
        n = 3
        limit = (2 ** 64 // n) * n
        f = Fake([limit, limit + 1, 2 ** 64 - 1, 7])
        self.assertEqual(r.uniform_int(f, n), 7 % 3)
        self.assertEqual(f.xs, [])
        with self.assertRaises(ValueError):
            r.uniform_int(Fake([1]), 0)

    def test_fisher_yates_and_derangement(self):
        st = r.Stream("x")
        for n in (2, 3, 5, 51, 95):
            p, redraws = r.derangement(r.Stream(f"d{n}"), n)
            self.assertEqual(sorted(p), list(range(n)))
            self.assertTrue(all(p[i] != i for i in range(n)))
            self.assertGreaterEqual(redraws, 0)
        self.assertEqual(sorted(r.fisher_yates(st, 6)), list(range(6)))
        with self.assertRaises(ValueError):
            r.derangement(r.Stream("one"), 1)

    def test_derangements_are_uniform(self):
        counts = collections.Counter(tuple(r.derangement(r.Stream(f"u{i}"), 4)[0]) for i in range(9000))
        self.assertEqual(len(counts), 9)  # D(4) = 9
        for c in counts.values():
            self.assertLess(abs(c - 1000), 150)

    def test_applied_codes(self):
        self.assertEqual([r.applied_c(x, "P") for x in "CP0-"], ["P", "P", "0", "-"])
        self.assertEqual([r.applied_d("0", x) for x in "CP0-"], ["C", "P", "0", "0"])
        self.assertEqual(r.applied_d("-", "C"), "-")

    def test_log_digest_matches_the_engine_format(self):
        lines = {"2020-01-02": ("C" + "." * 60, "P" + "." * 60), "2020-01-01": ("-" * 61, "-" * 61)}
        text = "".join(f"{d}|{a}|{b}\n" for d, (a, b) in sorted(lines.items()))
        self.assertEqual(r.log_digest(lines), sha(text))


class Manifest(unittest.TestCase):
    def setUp(self):
        self.m = r.build_manifest(PERIODS, n_seeds=20)

    def test_structure_and_counts(self):
        m = self.m
        self.assertEqual(m["format"], "e008-manifest/1")
        self.assertEqual(m["algorithm"], "E008-RNG-1")
        self.assertEqual(m["masterSeed"], 20261206)
        self.assertEqual(len(m["steps"]), 61)
        self.assertEqual(m["steps"][0], "10:00")
        self.assertEqual(m["steps"][-1], "15:00")
        self.assertEqual([s["seedId"] for s in m["arms"]["C"]], [f"C{i:04d}" for i in range(20)])
        self.assertEqual([s["seedId"] for s in m["arms"]["D"]], [f"D{i:04d}" for i in range(20)])
        for s in m["arms"]["C"]:
            self.assertEqual(sorted(s["calls"]), DEV + REF)
            for v in s["calls"].values():
                self.assertEqual(len(v), 61)
                self.assertTrue(set(v) <= {"C", "P"})

    def test_arm_d_is_a_derangement_within_each_period(self):
        for s in self.m["arms"]["D"]:
            donors = s["donors"]
            self.assertEqual(sorted(donors), DEV + REF)
            for period in (DEV, REF):
                self.assertEqual(sorted(donors[d] for d in period), period)  # no crossing
            self.assertTrue(all(k != v for k, v in donors.items()))

    def test_the_default_is_1000_seeds_per_arm(self):
        self.assertEqual(r.N_SEEDS, 1000)
        self.assertEqual(r.MASTER_SEED, 20261206)

    def test_bytes_are_reproducible_and_independent_of_input_order(self):
        a = r.manifest_bytes(self.m)
        b = r.manifest_bytes(r.build_manifest({"reference": list(reversed(REF)), "development": DEV[::-1]},
                                              n_seeds=20))
        self.assertEqual(a, b)
        self.assertTrue(a.endswith(b"\n"))
        self.assertNotIn(b"\r", a)
        r.verify_manifest(a, PERIODS, n_seeds=20)

    def test_bytes_do_not_depend_on_hash_randomization(self):
        code = ("import importlib.util,sys,hashlib;"
                f"s=importlib.util.spec_from_file_location('x', r'{HERE / 'e008-randomization.py'}');"
                "m=importlib.util.module_from_spec(s);s.loader.exec_module(m);"
                f"print(hashlib.sha256(m.manifest_bytes(m.build_manifest({PERIODS!r}, n_seeds=5))).hexdigest())")
        outs = set()
        for seed in ("0", "1", "12345"):
            env = dict(os.environ, PYTHONHASHSEED=seed)
            outs.add(subprocess.run([sys.executable, "-B", "-c", code], env=env, capture_output=True, text=True,
                                    check=True).stdout.strip())
        self.assertEqual(len(outs), 1)

    def test_manifest_seeds_are_the_documented_seed_values(self):
        for arm in ("C", "D"):
            for i, e in enumerate(self.m["arms"][arm]):
                self.assertEqual(e["seed"], r.seed_hex(arm, i))
        self.assertFalse({e["seed"] for e in self.m["arms"]["C"]} & {e["seed"] for e in self.m["arms"]["D"]})

    def test_seed_tables_carry_their_own_sha256(self):
        m = self.m
        for arm in ("C", "D"):
            for s in m["arms"][arm]:
                self.assertEqual(m["seedTableSha256"][s["seedId"]], r.seed_table_sha256(s))

    def test_verify_refuses_any_change(self):
        good = json.loads(r.manifest_bytes(self.m))
        cases = []
        dup = json.loads(json.dumps(good))
        dup["arms"]["C"][1]["seedId"] = "C0000"
        cases.append(dup)
        missing = json.loads(json.dumps(good))
        del missing["arms"]["D"][3]
        cases.append(missing)
        flipped = json.loads(json.dumps(good))
        v = flipped["arms"]["C"][0]["calls"]["2020-01-01"]
        flipped["arms"]["C"][0]["calls"]["2020-01-01"] = ("P" if v[0] == "C" else "C") + v[1:]
        cases.append(flipped)
        swapped = json.loads(json.dumps(good))
        d = swapped["arms"]["D"][0]["donors"]
        d["2020-01-01"], d["2020-02-01"] = d["2020-02-01"], d["2020-01-01"]
        cases.append(swapped)
        for c in cases:
            with self.assertRaises(r.ManifestError):
                r.verify_manifest(r.manifest_bytes(c), PERIODS, n_seeds=20)
        with self.assertRaises(r.ManifestError):
            r.verify_manifest(r.manifest_bytes(self.m), PERIODS, n_seeds=21)

    def test_periods_must_be_disjoint_sorted_dates(self):
        with self.assertRaises(r.ManifestError):
            r.build_manifest({"development": DEV, "reference": DEV[:2]}, n_seeds=2)
        with self.assertRaises(r.ManifestError):
            r.build_manifest({"development": DEV + DEV[:1], "reference": REF}, n_seeds=2)
        with self.assertRaises(r.ManifestError):
            r.build_manifest({"development": ["2026-11-25"], "reference": REF}, n_seeds=2)

    def test_arm_c_draws_do_not_depend_on_which_other_days_exist(self):
        small = r.build_manifest({"development": DEV[:3], "reference": REF[:2]}, n_seeds=3)
        for a, b in zip(small["arms"]["C"], self.m["arms"]["C"]):
            for d, v in a["calls"].items():
                self.assertEqual(v, b["calls"][d])


if __name__ == "__main__":
    unittest.main()
