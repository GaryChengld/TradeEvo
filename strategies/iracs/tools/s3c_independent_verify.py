"""IR011-S3-C independent exact verification (stdlib only: json, hashlib, fractions, decimal).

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
sys.path[:0] = [str(REPO / "strategies/iracs/src/python")]
from iracs.s3_reasons import REASON_MAP  # noqa: E402  (registered data table)
from iracs.seqdecision_evaluation import PRIMARY_COMPARISONS  # noqa: E402  (registered comparison identities)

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


class Real:
    def __init__(self, base, manifest, max_dates=None):
        self.base, self.m = Path(base), manifest
        self.cal = manifest["calendar"][:max_dates] if max_dates else manifest["calendar"]
        self.files = {k: {e["day"]: rel for rel, e in v.items()} for k, v in manifest["inventory"].items()}
        self.value_days_read = []
        self._values = {}

    def path(self, kind, day):
        return self.base / (self.m.get("roots") or {}).get(kind, kind) / self.files[kind][day]

    def rows(self, kind, day):
        return jl(self.path(kind, day))

    def values(self, decision_day, earlier):
        if earlier >= decision_day:
            raise SystemExit("VERIFIER STOP: value file of the current or a later date requested")
        if earlier not in self._values:
            self.value_days_read.append((decision_day, earlier))
            self._values[earlier] = {(r["minute"], r["side"]): r for r in self.rows("values", earlier)}
        return self._values[earlier]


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
                            assert d < day and third == side
                            v = real.values(day, d)[(m, side)]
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


def main(real_base, manifest_path, out_dir, report_path, max_dates=None):
    manifest = json.loads(Path(manifest_path).read_bytes())
    real = Real(real_base, manifest, int(max_dates) if max_dates else None)
    out = Path(out_dir)
    records = [json.loads(x) for x in (out / "normalized-records.jsonl").read_text(encoding="utf-8").splitlines() if x]
    seal_bytes = (out / "decision-seal.json").read_bytes()
    seal = json.loads(seal_bytes)
    result = json.loads((out / "census-result.json").read_bytes())
    rec_by = {(r["day"], r["clock"], r["side"], r["predictor"]): r for r in records}
    dec_by = {(d["day"], d["variant_id"]): d for d in seal["records"]}
    mism = defaultdict(list)
    checked = Counter()
    flags, states_by_day = {}, {}
    for day in real.cal:
        st = derive_day(real, day)
        states_by_day[day] = st
        for (clock, side, pred), s in st.items():
            r = rec_by.get((day, clock, side, pred))
            checked["records_compared"] += 1
            if r is None:
                mism["missing_record"].append((day, clock, side, pred))
                continue
            def eq(name, a, b):
                if a != b:
                    mism[name].append((day, clock, side, pred, str(a)[:60], str(b)[:60]))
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
        # PCS/CCS selected-path consistency per clock and predictor
        for clock in CLOCKS:
            for pred in MODEL:
                a, b = st[(clock, "PCS", pred)]["selected"], st[(clock, "CCS", pred)]["selected"]
                checked["pcs_ccs_pairs"] += 1
                if a != b:
                    mism["pcs_ccs_selection"].append((day, clock, pred))
        for v in VARIANTS:
            d = dec_by.get((day, v[0]))
            checked["decisions_compared"] += 1
            if d is None:
                mism["missing_decision"].append((day, v[0]))
                continue
            got = decide(v, day, st)
            want = (d["action"], d["clock"], d["side"], d["reason"], d["conflict_waits"], d["entry_isd"])
            if got != want:
                mism["decision"].append((day, v[0], got, want))
            sup = supported(v, st)
            flags[(day, v[0])] = sup
            if bool(d["supported"]) != sup:
                mism["support_flag"].append((day, v[0], sup, d["supported"]))
    # totals, seal and pairwise populations recomputed independently
    dates = len(real.cal)
    totals = {"normalized_records": len(records), "decisions": len(seal["records"]),
              "expected_records": dates * 24 * 2 * 3, "expected_decisions": dates * 26}
    pairwise = {}
    for c in PRIMARY_COMPARISONS:
        a = {d for d in real.cal if flags[(d, c.a)]}
        b = {d for d in real.cal if flags[(d, c.b)]}
        pairwise[c.id] = {"supported_a": len(a), "supported_b": len(b), "common_support": len(a & b)}
        sealed = result["pairwise_populations"][c.id]
        for k, v in pairwise[c.id].items():
            if sealed[k] != v:
                mism["pairwise_population"].append((c.id, k, v, sealed[k]))
    seal_sha = sha256(seal_bytes).hexdigest()
    if seal_sha != result["decision_seal_sha256"]:
        mism["seal_hash"].append((seal_sha, result["decision_seal_sha256"]))
    gate_counts = Counter()
    for day, st in states_by_day.items():
        for (clock, side, pred), s in st.items():
            if s["available"] and s["n"] is not None and s["J"] is not None:
                for g in GATES:
                    gate_counts[f"{pred}|{g}|{side}|estimated"] += 1
                    gate_counts[f"{pred}|{g}|{side}|admissible"] += admissible(s, g)
    for key, cell in result["gate_admissibility"].items():
        if cell["estimated"] != gate_counts[key + "|estimated"] or cell["admissible"] != gate_counts[key + "|admissible"]:
            mism["gate_counts"].append((key, cell, gate_counts[key + "|estimated"], gate_counts[key + "|admissible"]))
    # access-audit analysis from the complete retained log
    audit = [json.loads(x) for x in (out / "access-audit-log.jsonl").read_text(encoding="utf-8").splitlines() if x]
    kinds = Counter(e["kind"] for e in audit)
    bad_kind = sorted(set(kinds) - {"forecast", "support", "geometry", "values"})
    staging = json.loads((out / "staging-log.json").read_bytes())
    late_staging = [e for e in staging if e["kind"] == "values" and e["day"] >= e["staged_for_decision_date"]]
    value_log_late = [e for e in audit if e["kind"] == "values" and
                      next(x for x in staging if x["relative_path"] == e["file"])["day"] >= e["worker_day"]]
    report = {"schema": "IRACS-IR011-S3-C-INDEPENDENT-VERIFICATION-0.1", "dates_verified": dates, "scope": "FULL_CALENDAR" if not max_dates else f"FIRST_{max_dates}_DATES",
              "checked": dict(checked), "totals": totals, "totals_match_expected": totals["normalized_records"] == totals["expected_records"] and
              totals["decisions"] == totals["expected_decisions"], "pairwise_recomputed": pairwise,
              "verifier_value_reads": {"files": len({e for _d, e in real.value_days_read}), "all_strictly_earlier_than_decision": all(e < d for d, e in real.value_days_read)},
              "census_audit_log": {"entries": len(audit), "by_kind": dict(kinds), "unauthorized_kinds": bad_kind,
                                   "value_reads_not_strictly_earlier": len(value_log_late), "late_staged_value_files": len(late_staging)},
              "mismatch_counts": {k: len(v) for k, v in mism.items()}, "mismatch_examples": {k: v[:5] for k, v in mism.items()},
              "result": "PASS" if not mism and not bad_kind and not value_log_late and not late_staging and totals["normalized_records"] == totals["expected_records"] and
              totals["decisions"] == totals["expected_decisions"] else "FAIL",
              "independence": ["no broker, adapters, derive_record, clock_state, policy engine or census runner code is used",
                               "registered constant tables only: the reason map and the primary comparison ids",
                               "exact rationals throughout; no float"]}
    Path(report_path).write_bytes(json.dumps(report, sort_keys=True, indent=1, default=str).encode() + b"\n")
    return {"result": report["result"], "mismatch_counts": report["mismatch_counts"], "checked": report["checked"]}


if __name__ == "__main__":
    print(json.dumps(main(*sys.argv[1:6]), default=str))
