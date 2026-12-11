"""IR011-S2 audit-001 probes: independent recomputation and small synthetic
counterexamples. Reads only the registered core documents, committed S2 code and
committed SYNTHETIC evidence. No historical artifact or outcome is touched."""
import hashlib, json, random, struct, sys
from decimal import Decimal
from fractions import Fraction
from math import ceil
from pathlib import Path
from dataclasses import replace

ROOT = Path(__file__).resolve().parents[6]
sys.path.insert(0, str(ROOT / "strategies/iracs/src/python"))
sys.path.insert(0, str(ROOT / "strategies/iracs/tests"))
sys.path.insert(0, str(ROOT))

from iracs import seqdecision_policy as pol
from iracs import seqdecision_inputs as inp
from iracs import seqdecision_evaluation as ev
from iracs import seqdecision_resampler as rs
from iracs import seqdecision_config as cfgmod
from iracs.seqdecision_protocol import canonical_json_bytes

OUT = {}

# ---------------------------------------------------------------- P01 core hash
core = ROOT / "strategies/iracs/research/IR011-S1-protocol-preparation"
names = ["protocol.md", "statistical-method.md", "variant-registry.md", "parameter-register.md",
         "comparison-registry.md", "verification-and-traceability.md", "confirmation-plan.md"]
frame = bytes.fromhex("49524143532d5345514445434953494f4e2d302e3100434f524500763100") + struct.pack(">I", 7)
for n in names:
    raw = (core / n).read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf")
    t = raw.replace(b"\r\n", b"\n")
    assert b"\r" not in t
    body = t.rstrip(b"\n") + b"\n"
    frame += struct.pack(">I", len(n.encode())) + n.encode() + struct.pack(">Q", len(body)) + body
OUT["P01_core_hash_independent"] = hashlib.sha256(frame).hexdigest()
OUT["P01_matches_registered"] = OUT["P01_core_hash_independent"] == "0f48fa7a496667fcf26f04c3e6a4328f3d8bb9d137ffea77e10f104f20818967"

# ---------------------------------------------------------------- P02 tie-break
def ref_tie(d, c):
    h = hashlib.sha256(("IRACS-SEQDECISION-0.1|TIEBREAK|%s|%s" % (d, c)).encode()).digest()
    return "PCS" if (h[-1] & 1) == 0 else "CCS"
bad = 0
cnt = 0
for day in ["2026-04-%02d" % i for i in range(1, 29)]:
    for c in pol.CLOCKS:
        cnt += 1
        bad += ref_tie(day, c) != pol.conflict_tiebreak(day, c)
OUT["P02_tiebreak_vectors"] = {"checked": cnt, "mismatches": bad}

# ---------------------------------------------------------------- P03 gate exhaustive differential
P = {15: 90, 30: 80, 60: 90, 120: 90}
def ref_gate(m, J, n, gate):
    for h in P:
        p = 90 if (gate == "AD2" and h == 30) else P[h]
        if m[h] < ceil(Fraction(p * (n + 1), 100)):
            return False
    if gate == "NS1" and J < ceil(Fraction(8, 10) * n):
        return False
    if gate == "NS2" and J < ceil(Fraction(9, 10) * n):
        return False
    return True

def mkstate(day="2026-04-01", clock="10:00", side="PCS", pred="R0", n=30, J=30, m=None,
            q=None, isd=Decimal("20"), spot=Decimal("5000"), geo="VALID", sess=True,
            status="ESTIMATED", complete=True):
    m = m if m is not None else {h: n for h in P}
    q = q if q is not None else {(P[h], h): Decimal(1) for h in P}
    return inp.ClockState(day, clock, side, pred, sess, geo, spot, isd, status, None, True,
                          n, J, m, q, (), complete)

mism = 0
checked = 0
for n in list(range(1, 101)):
    for gate in ("AD1", "AD2", "NS1", "NS2"):
        for h in P:
            for v in range(0, n + 1):
                for J in {0, n, ceil(Fraction(8, 10) * n) - 1, ceil(Fraction(8, 10) * n), ceil(Fraction(9, 10) * n) - 1, ceil(Fraction(9, 10) * n)}:
                    if not 0 <= J <= n:
                        continue
                    m = {x: n for x in P}
                    m[h] = v
                    checked += 1
                    if pol.gate_admissible(mkstate(n=n, J=J, m=m), gate) != ref_gate(m, J, n, gate):
                        mism += 1
OUT["P03_gate_differential"] = {"checked": checked, "mismatches": mism}

# ---------------------------------------------------------------- P04 policy differential fuzz
CL = pol.CLOCKS
def ref_tax(s):
    if s is None or not s.session_valid or s.geometry_state != "VALID" or s.estimate_status != "ESTIMATED":
        return True
    return False
def adm(s, gate):
    return (not ref_tax(s)) and ref_gate(s.marginal_pass_counts, s.joint_pass_count, s.n, gate)
def adr(s, h):
    return Fraction(s.quantiles_bp[(P[h], h)]) / (Fraction(s.isd) * 10000 / Fraction(s.spot))
def evo(cur, prev, kind):
    if prev is None or ref_tax(prev) or ref_tax(cur):
        return False
    if kind == "U":
        return all(cur.quantiles_bp[(P[h], h)] <= prev.quantiles_bp[(P[h], h)] for h in P)
    if kind == "A":
        return all(adr(cur, h) <= adr(prev, h) for h in P)
    if kind == "N":
        return cur.n == prev.n and cur.joint_pass_count >= prev.joint_pass_count
def ref_decide(variant, day, st):
    fam, pred, gate, conf, k = variant
    if fam == "P0":
        return ("NO_TRADE", None, None)
    if fam == "P1":
        c = k
        V = [s for s in ("PCS", "CCS") if any((st.get((c, s, m)) is not None and st[(c, s, m)].session_valid and st[(c, s, m)].geometry_state == "VALID") for m in ("R0", "REF", "RALL"))]
        if not V:
            return ("NO_TRADE", None, None)
        return ("ENTER", c, V[0] if len(V) == 1 else ref_tie(day, c))
    for i, c in enumerate(CL):
        ok = []
        for s in ("PCS", "CCS"):
            cur = st.get((c, s, pred))
            if fam == "P2":
                a = adm(cur, gate)
            elif fam == "P3":
                a = i - k + 1 >= 0 and all(adm(st.get((CL[j], s, pred)), gate) for j in range(i - k + 1, i + 1))
            else:
                prev = st.get((CL[i - 1], s, pred)) if i else None
                a = adm(cur, gate) and evo(cur, prev, fam[-1])
            if a:
                ok.append(s)
        if len(ok) == 1:
            return ("ENTER", c, ok[0])
        if len(ok) == 2 and conf == "C2":
            return ("ENTER", c, ref_tie(day, c))
    return ("NO_TRADE", None, None)

RV = {v.id: (v.family, v.predictor, v.gate, v.conflict, (v.setting if v.family == "P1" else (v.setting if v.family == "P3" else None))) for v in pol.VARIANTS}
rng = random.Random(20261211)
QV = [Decimal(x) for x in ("0", "0.5", "1", "1.25", "2")]
def rand_day(admit_p):
    day = "2026-04-01"
    st = {}
    for c in CL:
        for s in ("PCS", "CCS"):
            roll = rng.random()
            geo = "VALID" if roll > 0.05 else "INVALID"
            sess = rng.random() > 0.02
            spot = rng.choice([Decimal("5000"), Decimal("5010.5")])
            isd = rng.choice([Decimal("20"), Decimal("21"), Decimal("20.5")])
            for p in ("R0", "REF", "RALL"):
                n = rng.choice([30, 31, 60])
                if rng.random() < admit_p:
                    m = {h: n for h in P}
                else:
                    m = {h: max(0, min(n, ceil(Fraction(P[h] * (n + 1), 100)) + rng.choice([-2, -1, 0, 1]))) for h in P}
                J = rng.choice([n, ceil(Fraction(9, 10) * n), ceil(Fraction(9, 10) * n) - 1, ceil(Fraction(8, 10) * n), 0])
                status = "ESTIMATED" if rng.random() > 0.05 else "NO_SUPPORT_POOL"
                q = {(P[h], h): rng.choice(QV) for h in P}
                st[(c, s, p)] = inp.ClockState(day, c, s, p, sess, geo, spot, isd, status, None, True, n, J, m, q, (), True)
    return day, st
diff = 0; entered = 0; total = 0; fam_enter = {}
for trial in range(400):
    day, st = rand_day(rng.choice([0.05, 0.2, 0.5, 0.85]))
    di = pol.DayInput(day, (day,), st)
    for v in pol.VARIANTS:
        d = pol.evaluate_variant(v, di)
        r = ref_decide(RV[v.id], day, st)
        total += 1
        got = (d.action, d.clock, d.side)
        if got[0] == "ENTER":
            entered += 1; fam_enter[v.family] = fam_enter.get(v.family, 0) + 1
        if got != r:
            diff += 1
            if diff <= 3:
                OUT.setdefault("P04_first_mismatches", []).append({"variant": v.id, "impl": got, "ref": r})
OUT["P04_policy_differential"] = {"decisions": total, "mismatches": diff, "entered": entered, "entered_by_family": fam_enter}

# ---------------------------------------------------------------- P05 ADR exactness under default Decimal context
base = mkstate()
cur = mkstate(clock="10:05", q={(P[h], h): Decimal("1.00000000000000000000000000001") for h in P})
prv = mkstate(clock="10:00", q={(P[h], h): Decimal(1) for h in P})
dA = pol.evolution_descriptor(cur, prv, "A")
dU = pol.evolution_descriptor(cur, prv, "U")
exact = Fraction(cur.quantiles_bp[(90, 15)]) / (Fraction(cur.isd) * 10000 / Fraction(cur.spot)) > Fraction(1) / (Fraction(prv.isd) * 10000 / Fraction(prv.spot))
OUT["P05_adr_exactness"] = {"exact_ADR_t_gt_ADR_tprev": exact, "A_descriptor_admissible": dA["admissible"],
                            "U_descriptor_admissible": dU["admissible"], "sA_reported_h15": dA["horizons"][15]["sA"],
                            "cross_product_reported": dA["horizons"][15]["ADR_cross_product"]}

# ---------------------------------------------------------------- P06 sG sign via rounded division
tiny = Decimal("1.0000000000000000000000000000001")
a = mkstate(clock="10:00", isd=Decimal("1"), spot=Decimal("3"))
b = mkstate(clock="10:05", isd=tiny, spot=Decimal("3"))
d = pol.evolution_descriptor(b, a, "U")
exact_sg = (Fraction(b.isd) / Fraction(b.spot) > Fraction(a.isd) / Fraction(a.spot)) - (Fraction(b.isd) / Fraction(b.spot) < Fraction(a.isd) / Fraction(a.spot))
OUT["P06_geometry_sign"] = {"exact_sG": exact_sg, "reported_sG_h15": d["horizons"][15]["sG"],
                            "reported_attribution_h15": d["horizons"][15]["attribution"]}

# ---------------------------------------------------------------- P07 NOT_EVALUABLE in standalone estimands
dates = tuple("2026-04-%02d" % i for i in range(1, 6))
ne = tuple(ev.DateResult(x, "V21", "NOT_EVALUABLE", None, None, "NOT_ENTERED", None, "EXACT_QUANTILE_UNAVAILABLE") for x in dates)
nt = tuple(ev.DateResult(x, "V21", "NO_TRADE", None, None, "NOT_ENTERED", None, "NO_ADMISSIBLE_ENTRY") for x in dates)
m1 = ev.date_level_metrics(ne); m2 = ev.date_level_metrics(nt)
OUT["P07_not_evaluable_standalone"] = {"metrics_identical_to_NO_TRADE": all(str(m1[k]) == str(m2[k]) for k in m1),
                                       "coverage": str(m1["coverage"]), "sey": str(m1["sey"]), "uey": str(m1["uey"])}

# ---------------------------------------------------------------- P08 guard threshold configurable / unvalidated
conf = json.loads((ROOT / "strategies/iracs/config/ir011-seqdecision-s2-synthetic.json").read_text(encoding="utf-8"))
weak = dict(conf, guard_status_required="UNRESOLVED")
try:
    cfgmod.validate_engine_config(weak)
    accepted = True
except Exception as exc:
    accepted = repr(exc)
cmp = ev.Comparison("x", "V03", "V07", "F", True)
unres = {"R0": {f"{s}:H{h}": "UNRESOLVED" for s in ("PCS", "CCS") for h in (15, 30, 60, 120)},
         "REF": {f"{s}:H{h}": "UNRESOLVED" for s in ("PCS", "CCS") for h in (15, 30, 60, 120)}}
OUT["P08_guard_config"] = {"weakened_config_accepted": accepted, "guard_ok_with_UNRESOLVED_when_required_UNRESOLVED": ev._guard_ok(cmp, unres, "UNRESOLVED")}

# ---------------------------------------------------------------- P09 independent verifier tamper tests (committed SYNTHETIC evidence, in memory only)
import importlib
ver = importlib.import_module("verify_ir011_synthetic_result")
evid = ROOT / "strategies/iracs/research/IR011-S2-sequential-decision-engine/evidence/repair-001/synthetic-result.json"
base = json.loads(evid.read_bytes())
res = {}
res["baseline"] = ver.verify_object(base)["status"]
t = json.loads(json.dumps(base))
for cid in ("PCMP1", "PCMP2", "PCMP3", "PCMP4", "PCMP5"):
    c = t["primary_comparisons"][cid]
    c["verdict"] = "PASS"; c["reason"] = None
    for iv in c["intervals"].values():
        iv["interval"] = ["99/1", "99/1"]
    c["stream_id"] = "0" * 64
try:
    res["verdict_interval_stream_tamper"] = ver.verify_object(t)["status"]
except Exception as exc:
    res["verdict_interval_stream_tamper"] = "REJECTED: %r" % (exc,)
# join integrity: V00 (P0, never trades) rewritten to enter on every date, estimands recomputed with the verifier's own function
t = json.loads(json.dumps(base))
rows = t["date_results"]["V00"]
for r in rows:
    r["decision"] = ["ENTER", "10:00", "PCS"]; r["outcome"] = "SAFE"
est = ver.independent_estimand(rows)
for tr in ("adverse", "favourable"):
    t["date_level_estimands"]["V00"][tr].update(est)
try:
    res["date_results_vs_sealed_decisions"] = ver.verify_object(t)["status"]
except Exception as exc:
    res["date_results_vs_sealed_decisions"] = "REJECTED: %r" % (exc,)
# identity: relabel PCMP2 as V04 vs V03 and recompute its point estimates with the verifier's own function
t = json.loads(json.dumps(base))
c = t["primary_comparisons"]["PCMP2"]
c["A"] = "V04"
c["point_estimates"] = ver.point_values(t["date_results"]["V04"], t["date_results"][c["B"]], tuple(True for _ in t["calendar"]))
try:
    res["comparison_identity_relabel"] = ver.verify_object(t)["status"]
except Exception as exc:
    res["comparison_identity_relabel"] = "REJECTED: %r" % (exc,)
res["registered_PCMP_pairs"] = {k: (v["A"], v["B"]) for k, v in base["primary_comparisons"].items()}
res["months_in_synthetic_calendar"] = sorted({d[5:7] for d in base["calendar"]})
res["not_evaluable_comparisons_in_run"] = sum(1 for tb in (base["primary_comparisons"], base["primary_block10_sensitivity"], base["secondary_comparisons"]) for v in tb.values() if v.get("status") == "NOT_EVALUABLE")
res["structurally_not_evaluable_nonempty"] = {k: len(v) for k, v in base["structurally_not_evaluable"].items() if v}
OUT["P09_verifier"] = res

# ---------------------------------------------------------------- P10 month mask: production vs verifier all-True mask on multi-month calendar
dates2 = tuple(["2026-04-%02d" % i for i in range(20, 31)] + ["2026-05-%02d" % i for i in range(1, 13)])
labs = ["SAFE", "UNSAFE", "UNKNOWN", "NOT_ENTERED"]
def mk(v, shift):
    rows = []
    for i, d in enumerate(dates2):
        lab = labs[(i + shift) % 4]
        rows.append(ev.DateResult(d, v, "NO_TRADE" if lab == "NOT_ENTERED" else "ENTER", None if lab == "NOT_ENTERED" else "10:00",
                                  None if lab == "NOT_ENTERED" else "PCS", lab, None if lab == "NOT_ENTERED" else "20"))
    return tuple(rows)
rA, rB = mk("V03", 0), mk("V01", 1)
mask = tuple(d[5:7] == "05" for d in dates2)
cmpm = ev.Comparison("SCMP14-X-MONTH-05", "V03", "V01", "F", False)
guards = {"R0": {f"{s}:H{h}": "ADEQUATE" for s in ("PCS", "CCS") for h in (15, 30, 60, 120)}}
prod = ev.evaluate_comparison(cmpm, {"V03": rA, "V01": rB}, dates2, "0" * 64, guards, population_id="MONTH_05", population_mask=mask)
def rows_as_result(rows):
    return [{"date": r.day, "decision": [r.action, r.clock, r.side], "outcome": r.outcome} for r in rows]
ver_pts = ver.point_values(rows_as_result(rA), rows_as_result(rB), tuple(True for _ in dates2))
prod_pts = {k: (f"{v.numerator}/{v.denominator}" if v is not None else None) for k, v in prod["point_estimates"].items()}
OUT["P10_month_mask"] = {"production_month_point_estimates": prod_pts, "verifier_branch_point_estimates_all_true_mask": ver_pts,
                         "equal": prod_pts == ver_pts}

# ---------------------------------------------------------------- P11 resampler / ranks / stream identity
import reference_jdmb as ref
sid = hashlib.sha256(b"audit-stream").hexdigest()
mm = []
for (n, b) in ((148, 5), (148, 10), (13, 5), (5, 5), (10, 10)):
    mine = rs.draw_indices(n, b, sid, 10_000)
    starts = ref.starts(sid, n, b, 10_000)
    seqs = ref.sequences(starts, n, b)
    mm.append({"n": n, "b": b, "equal": tuple(tuple(x) for x in seqs) == mine, "draws": len(mine)})
OUT["P11_resampler_parity_extra_sizes"] = mm
ranks = {"1/100": (rs.order_statistic_rank(1, 100), 10001 - rs.order_statistic_rank(1, 100)),
         "1/200": (rs.order_statistic_rank(1, 200), 10001 - rs.order_statistic_rank(1, 200)),
         "1/40": (rs.order_statistic_rank(1, 40), 10001 - rs.order_statistic_rank(1, 40))}
OUT["P11_ranks"] = ranks
# stream identity: literal SM-18 (no trailing LF) versus implementation (trailing LF)
dts = tuple("2026-04-%02d" % i for i in range(1, 13))
sidimpl, payload = rs.stream_identity("0f48fa7a496667fcf26f04c3e6a4328f3d8bb9d137ffea77e10f104f20818967", "SYNTHETIC", "PCMP1", "FULL", dts, 5, 10000)
literal = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()
OUT["P11_stream_id"] = {"impl_hashes_trailing_LF": sidimpl != literal, "impl": sidimpl, "literal_no_LF": literal,
                        "calendar_hash_independent": hashlib.sha256(("\n".join(dts) + "\n").encode()).hexdigest() == payload["calendar_hash"]}
# SM-5 uniformity sanity on M=5 using the production start function (frequency over 50,000 pseudo-draws)
freq = {}
for r in range(50000):
    s = rs.sampled_block_start(bytes.fromhex(sid), r, 0, 9, 5)
    freq[s] = freq.get(s, 0) + 1
OUT["P11_uniformity_M5_counts"] = dict(sorted(freq.items()))

# ---------------------------------------------------------------- P12 outcome classification differential
LIM = {15: Decimal("0.40"), 30: Decimal("0.50"), 60: Decimal("0.80"), 120: Decimal("1.00")}
def ref_cls(isd, hz):
    if hz is None:
        return "UNKNOWN"
    unsafe = False; complete = True
    for h in LIM:
        row = hz.get(h)
        if row is None:
            complete = False; continue
        if row["status"] != "COMPLETE" or row.get("mae") is None:
            complete = False
        if row.get("mae") is not None and Decimal(row["mae"]) > LIM[h] * Decimal(isd):
            unsafe = True
    return "UNSAFE" if unsafe else ("SAFE" if complete else "UNKNOWN")
rng2 = random.Random(7); bad = 0; tot = 0
for _ in range(20000):
    isd = rng2.choice(["20", "20.5", "21.25"])
    hz = {}
    for h in LIM:
        if rng2.random() < 0.9:
            lim = LIM[h] * Decimal(isd)
            mae = rng2.choice([lim, lim - Decimal("0.01"), lim + Decimal("0.01"), Decimal(0)])
            hz[h] = {"status": rng2.choice(["COMPLETE", "COMPLETE", "COMPLETE", "PARTIAL", "MISSING"]), "mae": str(mae)}
    tot += 1
    bad += ev.classify_outcome(isd, hz) != ref_cls(isd, hz)
OUT["P12_outcome_differential"] = {"checked": tot, "mismatches": bad}

print(json.dumps(OUT, indent=1, default=str, sort_keys=True))
