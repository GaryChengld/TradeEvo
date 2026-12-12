"""IR011-S3-C independent exact verification (stdlib only: json, hashlib, fractions, decimal). Streaming: bounded memory.

It does NOT use the broker, the adapters, derive_record, clock_state, the policy engine or the census runner. It reads the
sealed real files directly (forecast, support, geometry, and value files of STRICTLY EARLIER dates only), re-derives every
normalized risk record with exact rationals and re-implements the 26 registered decision policies from the registered rules,
then compares everything with the persisted census outputs. Only registered constant tables (reason map, comparison ids)
are imported as data.

Usage: python s3c_independent_verify.py REAL_BASE CENSUS_MANIFEST CENSUS_OUT_DIR REPORT_JSON [MAX_DATES]
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(REPO / "strategies/iracs/src/python"), str(Path(__file__).resolve().parent)]
from iracs.s3_reasons import REASON_MAP  # noqa: E402  (registered data table)
from iracs.seqdecision_evaluation import PRIMARY_COMPARISONS  # noqa: E402  (registered comparison identities)
from iracs.s3_resources import peak_rss_mb  # noqa: E402  (operational only)
from s3c_streamutil import file_sha256, iter_jsonl, read_seal  # noqa: E402

CLOCKS = [f"{m // 60:02d}:{m % 60:02d}" for m in range(600, 720, 5)]
SIDES = ("PCS", "CCS")
MODEL = {"R0": "R0", "REF": "REF", "RALL": "REF-ALL"}
H_KEY = {15: "H15", 30: "H30", 60: "H60", 120: "H120"}
A = {15: Fraction(40, 100), 30: Fraction(50, 100), 60: Fraction(80, 100), 120: Fraction(100, 100)}
LEVEL = {15: 90, 30: 80, 60: 90, 120: 90}
GATES = ("AD1", "AD2", "NS1", "NS2")

# (id, family, predictor, gate, conflict, setting) from the registered 26-variant table
VARIANTS = ([("V00", "P0", None, None, None, None), ("V01", "P1", None, None, None, "10:00"), ("V02", "P1", None, None, None, "11:00")] +
            [(f"V{3 + 4 * i + j:02d}", "P2", p, g, "C1", None) for i, p in enumerate(("R0", "REF", "RALL")) for j, g in enumerate(GATES)] +
            [("V15", "P2", "R0", "AD1", "C2", None), ("V16", "P2", "R0", "NS2", "C2", None),
             ("V17", "P3", "R0", "AD1", "C1", 2), ("V18", "P3", "R0", "AD1", "C1", 3), ("V19", "P3", "R0", "NS2", "C1", 2),
             ("V20", "P3", "R0", "NS2", "C1", 3), ("V21", "P4U", "R0", "AD1", "C1", 1), ("V22", "P4U", "R0", "NS2", "C1", 1),
             ("V23", "P4A", "R0", "AD1", "C1", 1), ("V24", "P4A", "R0", "NS2", "C1", 1), ("V25", "P4N", "R0", "NS2", "C1", 1)])


def jl(path):
    return [json.loads(x) for x in Path(path).read_text(encoding="utf-8").splitlines() if x]


def frac(text):
    return Fraction(Decimal(text))


def req(level, n):
    return (level * (n + 1) + 99) // 100


VALUE_ROW_FIELDS = frozenset({"schema", "day", "minute", "side", "joint", "contract", "source", "anchor", "anchor_status", "horizons"})
VALUE_CELL_FIELDS = frozenset({"state", "end", "missing", "expected", "valid", "observedMae", "mae", "bp", "timeToMae"})
GATE_HK = ("H15", "H30", "H60", "H120")
# Top-level fields the verifier is permitted to keep from each non-value artifact. Everything else is dropped on load (names only are tallied).
PERMITTED = {
    "forecast": frozenset({"day", "minute", "side", "model", "pool", "profile", "limit", "state", "reason", "inputDigest", "n", "selected", "quantiles"}),
    "support": frozenset({"day", "minute", "inputDigest", "eligible", "source_present", "ready", "anchor"}),
    "geometry": frozenset({"day", "minute", "side", "state", "spot", "ISD"}),
}


def canonical_bytes(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")


def need(condition, message):
    if not condition:
        raise AssertionError(message)


class Real:
    """Authenticated, projected, release-checked access to the sealed artifacts. Hash verification, field projection and the
    chronological release rule are implemented here independently of the production broker."""

    def __init__(self, base, manifest, max_dates=None):
        self.base, self.m = Path(base), manifest
        self.cal = manifest["calendar"][:max_dates] if max_dates else manifest["calendar"]
        self.files = {k: {e["day"]: rel for rel, e in v.items()} for k, v in manifest["inventory"].items()}
        self.value_days_read = []
        self._values = {}  # earlier date -> compact projected rows only (never complete value rows)
        self.dropped = {k: Counter() for k in PERMITTED}  # names of fields discarded on load
        self.authenticated_reads = Counter()
        self.expected_values, self.expected_support = {}, {}

    def path(self, kind, day):
        return self.base / (self.m.get("roots") or {}).get(kind, kind) / self.files[kind][day]

    def _authenticated(self, kind, day):
        meta = self.m["inventory"][kind][self.files[kind][day]]
        data = self.path(kind, day).read_bytes()
        if len(data) != meta["bytes"] or sha256(data).hexdigest() != meta["sha256"]:
            raise SystemExit(f"VERIFIER STOP: the {kind} file for {day} differs from its sealed manifest identity")
        self.authenticated_reads[kind] += 1
        return data

    def rows(self, kind, day):
        if kind not in PERMITTED:
            raise SystemExit("VERIFIER STOP: value files are reachable only through path_value")
        keep = PERMITTED[kind]
        out = []
        for line in self._authenticated(kind, day).decode("utf-8").splitlines():
            if not line:
                continue
            row = json.loads(line)
            self.dropped[kind].update(k for k in row if k not in keep)
            item = {k: row[k] for k in keep if k in row}
            if kind == "support" and "anchor" in item:
                item["anchor"] = True if item["anchor"] is not None else None  # only anchor presence is needed
            out.append(item)
        return out

    def release_ok(self, earlier, decision_day):
        rel = self.m["release_index"].get(earlier)
        return (rel is not None and rel.get("lineage") == self.m["registered_lineage"] and earlier < decision_day
                and rel.get("available_from", "9999-12-31") <= decision_day)

    def _value_day(self, decision_day, earlier):
        if earlier >= decision_day:
            raise SystemExit("VERIFIER STOP: value file of the current or a later date requested")
        if not self.release_ok(earlier, decision_day):
            raise SystemExit("VERIFIER STOP: the historical release has no registered lineage or was not available before this decision")
        if earlier not in self._values:
            self.value_days_read.append((decision_day, earlier))
            table, by_minute = {}, defaultdict(list)
            for line in self._authenticated("values", earlier).decode("utf-8").splitlines():
                if not line:
                    continue
                row = json.loads(line)
                hz = row.get("horizons") if isinstance(row.get("horizons"), dict) else {}
                cells = {}
                for k in GATE_HK:
                    cell = hz.get(k)
                    if isinstance(cell, dict):
                        cells[k] = (cell.get("state"), cell.get("mae"), set(cell) == VALUE_CELL_FIELDS)  # observedMae etc. are never retained
                key = (row.get("minute"), row.get("side"))
                item = {"duplicate": key in table, "shape": set(row) == VALUE_ROW_FIELDS and row.get("schema") == "IRACS-RISK-VALUES-0.1",
                        "day": row.get("day"), "minute": row.get("minute"), "anchor": row.get("anchor"), "source": row.get("source"),
                        "joint": row.get("joint"), "contract": row.get("contract"), "horizon_keys": frozenset(hz), "cells": cells}
                table[key] = item
                by_minute[row.get("minute")].append(key)
            self._values[earlier] = (table, by_minute)
        return self._values[earlier]

    def path_value(self, decision_day, earlier, minute, side):
        """One selected historical path, checked against the registered value-row identity relation; returns anchor and gate MAE only."""
        table, by_minute = self._value_day(decision_day, earlier)
        row = table.get((minute, side))
        need(row is not None and not row["duplicate"], "selected historical path is missing or duplicated in its released file")
        need(row["shape"] and row["day"] == earlier, "historical value row schema or date mismatch")
        need(row["contract"] == self.m["value_contract"], "value row contract differs from the manifest")
        source = row["source"]
        need(isinstance(source, str) and len(source) == 64 and all(c in "0123456789abcdef" for c in source), "value source identity is not a SHA-256 digest")
        need(row["joint"] == sha256(canonical_bytes(["IRACS-RISK-VALUES-0.1", earlier, row["minute"], row["contract"], source])).hexdigest(),
             "value row joint identity differs from its registered derivation")
        twins = [table[k] for k in by_minute[minute]]
        need(len(twins) == 2 and {k[1] for k in by_minute[minute]} == {"PCS", "CCS"} and
             all((t["anchor"], t["source"], t["joint"]) == (row["anchor"], source, row["joint"]) for t in twins),
             "directional value rows of one path disagree on anchor, source or joint identity")
        need(row["horizon_keys"] == frozenset(GATE_HK) | {"UNTIL_1545"}, "value row does not carry the five-horizon schema")
        previous, horizons = None, {}
        for k in GATE_HK:
            state, mae, shaped = row["cells"][k]
            need(shaped and state == "COMPLETE", "selected historical path is incomplete at a gate horizon")
            magnitude = frac(mae)
            need(previous is None or magnitude >= previous, "MAE is not monotone across the gate horizons")
            previous = magnitude
            horizons[k] = {"mae": mae}
        return {"anchor": row["anchor"], "horizons": horizons}


def support_digest(real, day, minute):
    """inputDigest of an earlier date's support record (independent read of the released support file; bounded cache)."""
    cache = real.__dict__.setdefault("_digest_cache", {})  # earlier date -> {minute: inputDigest}; compact
    table = cache.get(day)
    if table is None:
        table = {r["minute"]: r["inputDigest"] for r in real.rows("support", day)}
        cache[day] = table
    return table[minute]


def derive_day(real, day):
    """Independent state per (clock, side, predictor): a plain dict. Also returns the independent per-record facts."""
    sup = {r["minute"]: r for r in real.rows("support", day)}
    geo = {(r["minute"], r["side"]): r for r in real.rows("geometry", day)}
    fc = {}
    for r in real.rows("forecast", day):
        if r["pool"] == "SHARED" and r["profile"] == "B" and r["limit"] == "1.0" and r["model"] in ("R0", "REF", "REF-ALL"):
            key = (r["minute"], r["side"], r["model"])
            assert key not in fc, "duplicate forecast key"
            fc[key] = r
    states = {}
    for minute in range(600, 720, 5):
        clock = f"{minute // 60:02d}:{minute % 60:02d}"
        s = sup[minute]
        for side in SIDES:
            g = geo[(minute, side)]
            for pred, model in MODEL.items():
                f = fc[(minute, side, model)]
                supported = f["state"] == "SUPPORTED"
                if supported:
                    status, reason = "ESTIMATED", None
                else:
                    status = REASON_MAP[(f["state"], f["reason"])][0]
                session_valid = bool(s["eligible"] and s["source_present"]) and status != "DATA_MISSING_OR_CLOSED"
                geom_valid = g["state"] == "VALID"
                inputs = bool(s["eligible"] and s["source_present"] and s["anchor"] is not None and s["ready"][model])
                st = {"day": day, "clock": clock, "minute": minute, "side": side, "pred": pred, "status": status,
                      "session_valid": session_valid, "geom_valid": geom_valid and session_valid, "geom_state": g["state"],
                      "causal": bool(supported and inputs and session_valid),
                      "spot": frac(g["spot"]) if geom_valid else None, "isd": frac(g["ISD"]) if geom_valid else None,
                      "isd_text": g["ISD"], "n": None, "J": None, "m": {}, "q": {}, "q_avail": "NOT_APPLICABLE",
                      "selected": [], "available": session_valid and geom_valid and supported}
                if supported:
                    sel = f["selected"]
                    st["n"] = len(sel)
                    st["selected"] = [(d, m) for d, m, _t in sel]
                    if geom_valid:
                        paths = []
                        for d, m, third in sel:
                            assert d < day, "selected path is not strictly earlier than the decision date"
                            if third != side:  # sealed digest form: lowercase SHA-256 equal to the earlier date's authenticated support inputDigest
                                real.expected_support.setdefault(day, set()).add(d)
                                assert isinstance(third, str) and len(third) == 64 and all(c in "0123456789abcdef" for c in third), "selected third element is neither side nor digest"
                                assert third == support_digest(real, d, m), "selected digest differs from the authenticated support inputDigest"
                            real.expected_values.setdefault(day, set()).add(d)
                            v = real.path_value(day, d, m, side)
                            paths.append((d, m, v))
                        spot, isd = st["spot"], st["isd"]
                        m = {h: 0 for h in A}
                        joint = 0
                        for d, mm, v in paths:
                            anchor = frac(v["anchor"])
                            flags = []
                            for h in A:
                                mae = frac(v["horizons"][H_KEY[h]]["mae"])
                                ok = mae * spot <= A[h] * isd * anchor
                                flags.append(ok)
                                m[h] += ok
                            joint += all(flags)
                        st["m"], st["J"] = m, joint
                        # exact quantile witnesses
                        ok_all = True
                        for h in A:
                            q = [Fraction(frac(v["horizons"][H_KEY[h]]["mae"]).numerator * 10000 * frac(v["anchor"]).denominator,
                                          frac(v["horizons"][H_KEY[h]]["mae"]).denominator * frac(v["anchor"]).numerator) for _d, _m, v in paths]
                            k = req(LEVEL[h], st["n"])
                            cell = f["quantiles"][H_KEY[h]][str(LEVEL[h])]
                            if k > st["n"]:
                                ok = cell["state"] == "UNKNOWN" and cell["path"] is None
                                assert ok, "unsupported-rank cell is not UNKNOWN"
                                ok_all = False
                                continue
                            assert cell["rank"] == k, "witness rank differs from the exact rank"
                            target = sorted(q)[k - 1]
                            ident = (cell["path"][0], cell["path"][1])
                            idx = [i for i, (d, mm, _v) in enumerate(paths) if (d, mm) == ident]
                            assert len(idx) == 1 and cell["state"] == "SUPPORTED", "witness not a unique selected path"
                            if q[idx[0]] == target:
                                st["q"][h] = target
                            else:
                                ok_all = False
                        st["q_avail"] = "COMPLETE" if ok_all else "LOCAL_ABSENCE"
                    else:
                        st["q_avail"] = "LOCAL_ABSENCE_GEOMETRY_NOT_VALID"
                states[(clock, side, pred)] = st
    return states


def admissible(s, gate):
    if not s["available"] or s["n"] is None or s["J"] is None or not s["m"]:
        return False
    for h in A:
        p = 90 if gate == "AD2" and h == 30 else LEVEL[h]
        if s["m"][h] < req(p, s["n"]):
            return False
    if gate == "NS1" and s["J"] < (4 * s["n"] + 4) // 5:
        return False
    if gate == "NS2" and s["J"] < (9 * s["n"] + 9) // 10:
        return False
    return True


def tiebreak(day, clock):
    return "PCS" if sha256(f"IRACS-SEQDECISION-0.1|TIEBREAK|{day}|{clock}".encode()).digest()[-1] & 1 == 0 else "CCS"


def evo_ok(kind, cur, prev):
    if prev is None or not cur["available"] or not prev["available"]:
        return False
    if kind in "UA" and (len(cur["q"]) < 4 or len(prev["q"]) < 4):
        return False
    if kind == "N":
        if cur["n"] != prev["n"]:
            return False
        return cur["J"] >= prev["J"]
    for h in A:
        qt, qp = cur["q"][h], prev["q"][h]
        if kind == "U" and not qt <= qp:
            return False
        if kind == "A" and not qt * cur["spot"] * prev["isd"] - qp * prev["spot"] * cur["isd"] <= 0:
            return False
    return True


def decide(variant, day, st):
    vid, fam, pred, gate, conflict, setting = variant
    if fam == "P0":
        return ("NO_TRADE", None, None, "P0_NEVER_ENTER", 0, None)
    if fam == "P1":
        valid = [s for s in SIDES if any(st[(setting, s, p)]["geom_valid"] for p in ("R0", "REF", "RALL"))]
        if not valid:
            return ("NO_TRADE", None, None, "NO_VALID_GEOMETRY", 0, None)
        side = valid[0] if len(valid) == 1 else tiebreak(day, setting)
        first = next(st[(setting, side, p)] for p in ("R0", "REF", "RALL") if st[(setting, side, p)]["geom_valid"])
        return ("ENTER", setting, side, None, 0, str(Decimal(first["isd_text"])))
    waits = 0
    for i, clock in enumerate(CLOCKS):
        eligible = []
        for side in SIDES:
            s = st[(clock, side, pred)]
            raw = admissible(s, gate)
            ok = raw
            if fam == "P3":
                k = setting
                ok = i - k + 1 >= 0 and all(admissible(st[(CLOCKS[j], side, pred)], gate) for j in range(i - k + 1, i + 1))
            elif fam in ("P4U", "P4A", "P4N"):
                prev = st[(CLOCKS[i - 1], side, pred)] if i > 0 else None
                ok = raw and evo_ok(fam[-1], s, prev)
            if ok:
                eligible.append(side)
        if len(eligible) == 1:
            return ("ENTER", clock, eligible[0], None, waits, str(Decimal(st[(clock, eligible[0], pred)]["isd_text"])))
        if len(eligible) == 2:
            if conflict == "C2":
                side = tiebreak(day, clock)
                return ("ENTER", clock, side, None, waits, str(Decimal(st[(clock, side, pred)]["isd_text"])))
            waits += 1
    return ("NO_TRADE", None, None, "NO_ADMISSIBLE_ENTRY", waits, None)


def supported(variant, st):
    vid, fam, pred, gate, conflict, setting = variant
    if pred is None:
        return fam == "P1" and any(s["geom_valid"] for (c, _sd, _p), s in st.items() if c == setting)
    return any(s["causal"] and s["geom_valid"] for (_c, _sd, p), s in st.items() if p == pred)


MAX_EXAMPLES = 5


class Mismatches:
    """Bounded diagnostics: exact counts, at most MAX_EXAMPLES retained per category."""

    def __init__(self):
        self.counts, self.examples = Counter(), defaultdict(list)

    def add(self, name, example):
        self.counts[name] += 1
        if len(self.examples[name]) < MAX_EXAMPLES:
            self.examples[name].append(example)

    def __bool__(self):
        return bool(self.counts)


def verify_day(real, day, st, group, dec_by, mism, checked, flags, gate_counts):
    """Compare one date's persisted records and sealed decisions with the independent derivation."""
    seen = set()
    for r in group:
        key = (r["clock"], r["side"], r["predictor"])
        s = st.get(key)
        checked["records_compared"] += 1
        if s is None or key in seen:
            mism.add("unexpected_or_duplicate_record", (day, *key))
            continue
        seen.add(key)
        clock, side, pred = key

        def eq(name, a, b):
            if a != b:
                mism.add(name, (day, clock, side, pred, str(a)[:60], str(b)[:60]))
        eq("n", r["n"], s["n"])
        eq("J", r["J"], s["J"])
        eq("marginal", {int(h): v for h, v in r["marginalPassingCounts"].items()}, s["m"])
        eq("causalAvailable", bool(r["causalAvailable"]), s["causal"])
        eq("sessionValid", bool(r["sessionValid"]), s["session_valid"])
        eq("estimated", r["normalizedEstimateStatus"] == "ESTIMATED", s["status"] == "ESTIMATED")
        eq("quantileAvailability", r["quantileAvailability"], s["q_avail"] if s["status"] == "ESTIMATED" else "NOT_APPLICABLE")
        eq("exactQ", {int(h): Fraction(t) for h, t in r["exactQ"].items()}, s["q"])
        eq("selected_paths", [(i["date"], i["clock"]) for i in r["selectedPathIdentities"]],
           [(d, f"{m // 60:02d}:{m % 60:02d}") for d, m in s["selected"]])
        checked["witness_cells"] += len(s["q"])
    for key in st:
        if key not in seen:
            mism.add("missing_record", (day, *key))
    for clock in CLOCKS:
        for pred in MODEL:
            checked["pcs_ccs_pairs"] += 1
            if st[(clock, "PCS", pred)]["selected"] != st[(clock, "CCS", pred)]["selected"]:
                mism.add("pcs_ccs_selection", (day, clock, pred))
    for v in VARIANTS:
        d = dec_by.get((day, v[0]))
        checked["decisions_compared"] += 1
        if d is None:
            mism.add("missing_decision", (day, v[0]))
            continue
        got = decide(v, day, st)
        want = d[:6]
        if got != want:
            mism.add("decision", (day, v[0], got, want))
        sup = supported(v, st)
        flags[(day, v[0])] = sup
        if bool(d[6]) != sup:
            mism.add("support_flag", (day, v[0], sup, d[6]))
    for (clock, side, pred), s in st.items():
        if s["available"] and s["n"] is not None and s["J"] is not None:
            for g in GATES:
                gate_counts[f"{pred}|{g}|{side}|estimated"] += 1
                gate_counts[f"{pred}|{g}|{side}|admissible"] += admissible(s, g)


def manifest_identity(manifest):
    return sha256(canonical_bytes({k: v for k, v in manifest.items() if k != "manifest_sha256"})).hexdigest()


def confine_process(real_base, out, report_dir, manifest, mism):
    """OS-level read confinement (Landlock): only the staged authenticated artifacts, the census outputs and a write directory remain."""
    from iracs import sandbox  # imported before the restriction; ctypes/libc handles are loaded now
    root = Path(real_base)
    grants = []
    for kind, files in manifest["inventory"].items():
        base = root / (manifest.get("roots") or {}).get(kind, kind)
        grants += [str(base / rel) for rel in files if (base / rel).is_file()]
    grants += [str(f) for f in sorted(Path(out).iterdir()) if f.is_file()]
    sandbox.restrict(grants, str(report_dir))
    probes = []
    for label, target in (("same-run daily worker file (not granted)", Path(out) / "workers" / f"worker-{manifest['calendar'][0]}" / f"day-{manifest['calendar'][0]}.json"),
                          ("system file outside the grants", Path("/etc/passwd")),
                          ("repository file outside the grants", Path(__file__).resolve().parents[1] / "README.md")):
        try:
            with open(target, "rb") as handle:
                handle.read(1)
            probes.append({"probe": label, "result": "READ_ALLOWED"})
            mism.add("confinement_probe", (label,))
        except (PermissionError, OSError) as exc:
            probes.append({"probe": label, "result": "DENIED", "errno": getattr(exc, "errno", None)})
    return {"landlock": True, "read_grants": len(grants), "write_directory": str(report_dir), "probes": probes}


def main(real_base, manifest_path, out_dir, report_path, max_dates=None, confine=False):
    manifest = json.loads(Path(manifest_path).read_bytes())
    real = Real(real_base, manifest, int(max_dates) if max_dates else None)
    out = Path(out_dir)
    mism, checked, flags, gate_counts = Mismatches(), Counter(), {}, Counter()
    confinement = {"landlock": False}
    if confine:
        confinement = confine_process(real_base, out, Path(report_path).parent, manifest, mism)
    result = json.loads((out / "census-result.json").read_bytes())
    identity = manifest_identity(manifest)
    if identity != manifest.get("manifest_sha256") or result.get("manifest_sha256") not in (None, identity):
        mism.add("manifest_identity", (identity, manifest.get("manifest_sha256"), result.get("manifest_sha256")))
    # sealed decisions: only compact tuples are retained
    header, records_iter, trailer = read_seal(out / "decision-seal.json")
    dec_by, n_decisions = {}, 0
    for d in records_iter:
        dec_by[(d["day"], d["variant_id"])] = (d["action"], d["clock"], d["side"], d["reason"], d["conflict_waits"], d["entry_isd"], d["supported"])
        n_decisions += 1
    if header.get("calendar") != manifest["calendar"] or header.get("phase") != "DECISIONS_ONLY" or trailer.get("registration_hash") is None:
        mism.add("seal_header", (str(header.get("calendar"))[:40],))
    # normalized records: stream, grouped by contiguous date, one date at a time
    n_records, verified_days, group, current = 0, set(), [], None

    def flush():
        nonlocal group, current
        if current is not None:
            if current in verified_days or current not in real.cal:
                mism.add("unexpected_or_repeated_day_group", (current,))
            else:
                verified_days.add(current)
                verify_day(real, current, derive_day(real, current), group, dec_by, mism, checked, flags, gate_counts)
        group, current = [], None

    for r in iter_jsonl(out / "normalized-records.jsonl"):
        n_records += 1
        if r["day"] != current:
            flush()
            current = r["day"]
        group.append(r)
    flush()
    for day in real.cal:
        if day not in verified_days:
            mism.add("missing_day_records", (day,))
    dates = len(real.cal)
    totals = {"normalized_records": n_records, "decisions": n_decisions, "expected_records": dates * 24 * 2 * 3, "expected_decisions": dates * 26}
    pairwise = {}
    for c in PRIMARY_COMPARISONS:
        a = {d for d in real.cal if flags.get((d, c.a))}
        b = {d for d in real.cal if flags.get((d, c.b))}
        pairwise[c.id] = {"supported_a": len(a), "supported_b": len(b), "common_support": len(a & b)}
        sealed = result["pairwise_populations"][c.id]
        for k, v in pairwise[c.id].items():
            if sealed[k] != v:
                mism.add("pairwise_population", (c.id, k, v, sealed[k]))
    seal_sha, _size = file_sha256(out / "decision-seal.json")
    if seal_sha != result["decision_seal_sha256"]:
        mism.add("seal_hash", (seal_sha, result["decision_seal_sha256"]))
    for key, cell in result["gate_admissibility"].items():
        if cell["estimated"] != gate_counts[key + "|estimated"] or cell["admissible"] != gate_counts[key + "|admissible"]:
            mism.add("gate_counts", (key, str(cell), gate_counts[key + "|estimated"], gate_counts[key + "|admissible"]))
    # complete access audit, streamed: identity, boundary and completeness against the verifier's own derivation
    staging = json.loads((out / "staging-log.json").read_bytes())
    inventory = manifest["inventory"]
    kinds, n_audit, per_day = Counter(), 0, defaultdict(lambda: defaultdict(set))
    audit_issues = Counter()
    for e in iter_jsonl(out / "access-audit-log.jsonl"):
        n_audit += 1
        kind, rel, wd = e["kind"], e["file"], e["worker_day"]
        kinds[kind] += 1
        meta = inventory.get(kind, {}).get(rel)
        if meta is None or meta["sha256"] != e.get("sha256"):
            audit_issues["identity"] += 1
            mism.add("audit_file_identity", (wd, kind, rel[-48:]))
            continue
        if e.get("ctx_day") != wd:
            audit_issues["context"] += 1
            mism.add("audit_context_day", (wd, e.get("ctx_day")))
        fd = meta["day"]
        inside = ((kind in ("forecast", "geometry") and fd == wd) or (kind == "support" and fd <= wd) or (kind == "values" and real.release_ok(fd, wd)))
        if not inside:
            audit_issues["boundary"] += 1
            mism.add("audit_boundary", (wd, kind, fd))
        per_day[wd][kind].add(fd)
    support_extra = 0
    for day in sorted(verified_days):
        got = per_day[day]
        if got["forecast"] != {day} or got["geometry"] != {day}:
            audit_issues["own_day_files"] += 1
            mism.add("audit_own_day_files", (day, sorted(got["forecast"]), sorted(got["geometry"])))
        if real.expected_values.get(day, set()) != got["values"]:
            audit_issues["value_files"] += 1
            mism.add("audit_value_files", (day, len(real.expected_values.get(day, set())), len(got["values"])))
        expected_support = {day} | real.expected_support.get(day, set())
        if not expected_support <= got["support"]:
            audit_issues["support_missing"] += 1
            mism.add("audit_support_missing", (day, sorted(expected_support - got["support"])[:3]))
        support_extra += len(got["support"] - expected_support)
    bad_kind = sorted(set(kinds) - {"forecast", "support", "geometry", "values"})
    late_staging = [e for e in staging if e["kind"] == "values" and e["day"] >= e["staged_for_decision_date"]]
    # completion marker
    marker_ok = None
    if (out / "census-complete.json").exists():
        marker = json.loads((out / "census-complete.json").read_bytes())
        marker_ok = all(file_sha256(out / n)[0] == m["sha256"] for n, m in marker["files"].items()) and \
            all(file_sha256(out / n)[0] == m["sha256"] for n, m in marker["extra_files"].items())
        if not marker_ok:
            mism.add("completion_marker", ("hash differs",))
    value_dates = len({e for _d, e in real.value_days_read})
    access = {
        "manifest_identity_recomputed_and_matched": identity == manifest.get("manifest_sha256") and result.get("manifest_sha256") in (None, identity),
        "census_result_binds_manifest": result.get("manifest_sha256") == identity,
        "authenticated_reads_by_kind": dict(real.authenticated_reads),
        "file_identity": "every read file was length- and SHA-256-verified against the sealed manifest before parsing",
        "release_rule": "value files only for strictly earlier dates with the registered lineage and available_from not after the decision date",
        "fields_dropped_on_load_names_and_counts": {k: dict(sorted(v.items())) for k, v in real.dropped.items()},
        "value_rows_retained": f"compact only (anchor, source, joint, gate-horizon state and mae) for {len(real._values)} earlier dates; no complete value rows",
        "audit": {"entries": n_audit, "issues": dict(audit_issues), "support_reads_beyond_own_day_and_digest_lookups": support_extra,
                  "value_file_sets_equal_to_verifier_derivation_per_date": audit_issues["value_files"] == 0},
        "confinement": confinement,
        "limits": ["the OS grants this process all staged artifacts at once, so the chronological rule within them is enforced by this code and the audit cross-check, not by the kernel",
                   "a strictly earlier date alone does not authenticate a file: identity, lineage and availability are checked separately above",
                   "numerical independence (re-derivation) and access control are different properties; both are reported"]}
    report = {"schema": "IRACS-IR011-S3-C-INDEPENDENT-VERIFICATION-0.3", "dates_verified": dates,
              "scope": "FULL_CALENDAR" if not max_dates else f"FIRST_{max_dates}_DATES",
              "checked": dict(checked), "totals": totals, "totals_match_expected": totals["normalized_records"] == totals["expected_records"] and
              totals["decisions"] == totals["expected_decisions"], "pairwise_recomputed": pairwise,
              "verifier_value_reads": {"files": value_dates, "all_strictly_earlier_than_decision": all(e < d for d, e in real.value_days_read)},
              "census_audit_log": {"entries": n_audit, "by_kind": dict(kinds), "unauthorized_kinds": bad_kind, "late_staged_value_files": len(late_staging)},
              "access_control": access, "completion_marker_verified": marker_ok,
              "mismatch_counts": dict(mism.counts), "mismatch_examples": {k: v for k, v in mism.examples.items()},
              "result": "PASS" if not mism and not bad_kind and not late_staging and totals["normalized_records"] == totals["expected_records"] and
              totals["decisions"] == totals["expected_decisions"] and marker_ok is not False else "FAIL",
              "independence": ["no broker, adapters, derive_record, clock_state, policy engine or census runner code is used",
                               "registered constant tables only: the reason map and the primary comparison ids; the OS sandbox helper is used for confinement only",
                               "exact rationals throughout; no float", "streaming: records, decisions and the audit log are processed incrementally"],
              "operational": {"peak_rss_mb": peak_rss_mb(), "retained": "one date of records, compact decision tuples, compact value rows of earlier dates, counters"}}
    Path(report_path).write_bytes(json.dumps(report, sort_keys=True, indent=1, default=str).encode() + b"\n")
    return {"result": report["result"], "mismatch_counts": report["mismatch_counts"], "checked": report["checked"]}


if __name__ == "__main__":
    flags_ = [a for a in sys.argv[1:] if a.startswith("--")]
    args_ = [a for a in sys.argv[1:] if not a.startswith("--")]
    print(json.dumps(main(*args_[:5], confine="--confine" in flags_), default=str))
