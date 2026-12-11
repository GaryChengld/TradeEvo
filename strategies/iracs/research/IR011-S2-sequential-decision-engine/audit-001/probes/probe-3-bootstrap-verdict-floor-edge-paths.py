"""IR011-S2 audit-001 probe 3: independent bootstrap/verdict/floor recomputation and edge-path counterexamples.
Synthetic only. Reads committed S2 code and registered core documents; writes nothing."""
import json, random, subprocess, sys, itertools
from decimal import Decimal
from fractions import Fraction
from math import ceil
from pathlib import Path
from dataclasses import replace
ROOT = Path(__file__).resolve().parents[6]
sys.path.insert(0, str(ROOT / "strategies/iracs/src/python"))
sys.path.insert(0, str(ROOT / "strategies/iracs/tests"))
from iracs import seqdecision_policy as pol, seqdecision_inputs as inp, seqdecision_evaluation as ev, seqdecision_resampler as rs
from iracs import seqdecision_engine as eng
import reference_jdmb as ref
from ir011_synthetic_helpers import CALENDAR, ready_day
OUT = {}

# ------------------------------------------------ independent per-draw statistic
def ind_val(row, metric, treatment, role):
    if row.action != "ENTER":
        return Fraction(0)
    if row.outcome == "SAFE":
        return Fraction(int(metric == "sey"))
    if row.outcome == "UNSAFE":
        return Fraction(int(metric == "uey"))
    assert row.outcome == "UNKNOWN"
    safe = (treatment == "ADVERSE" and role == "B") or (treatment == "FAVOURABLE" and role == "A")
    return Fraction(int((metric == "sey") == safe))
def ind_draw(rows_a, rows_b, idx, mask):
    sel = [i for i in idx if mask[i]]
    if not sel:
        return None
    out = {}
    for t, suf in (("ADVERSE", "adverse"), ("FAVOURABLE", "favourable")):
        for m in ("sey", "uey"):
            out[f"{m}_{suf}"] = sum(ind_val(rows_a[i], m, t, "A") - ind_val(rows_b[i], m, t, "B") for i in sel) / len(sel)
    return out

# ------------------------------------------------ P13 restricted-denominator draw-level differential
dates2 = tuple(["2026-04-%02d" % i for i in range(20, 31)] + ["2026-05-%02d" % i for i in range(1, 13)])
labs = ["SAFE", "UNSAFE", "UNKNOWN", "NOT_ENTERED"]
def mk(v, shift, dts):
    rows = []
    for i, d in enumerate(dts):
        lab = labs[(i * 7 + shift) % 4]
        rows.append(ev.DateResult(d, v, "NO_TRADE" if lab == "NOT_ENTERED" else "ENTER", None if lab == "NOT_ENTERED" else "10:00",
                                  None if lab == "NOT_ENTERED" else "PCS", lab, None if lab == "NOT_ENTERED" else "20"))
    return tuple(rows)
rA, rB = mk("V03", 0, dates2), mk("V01", 1, dates2)
sid = "ab" * 32
starts = ref.starts(sid, len(dates2), 5, 300)
seqs = ref.sequences(starts, len(dates2), 5)
mism = 0; none_cnt = 0
rng = random.Random(5)
for mask in (tuple(True for _ in dates2), tuple(d[5:7] == "05" for d in dates2), tuple(i in (3, 4) for i in range(len(dates2))), tuple(False for _ in dates2)):
    for idx in seqs:
        got = ev._paired_draw_values(rA, rB, tuple(idx), mask)
        exp = ind_draw(rA, rB, idx, mask)
        if exp is None:
            none_cnt += 1
            mism += any(v is not None for v in got.values())
        else:
            mism += got != exp
OUT["P13_restricted_draw_differential"] = {"draws_x_masks": 4 * len(seqs), "undefined_draws_seen": none_cnt, "mismatches": mism}

# ------------------------------------------------ P14 verdict truth table (independent)
def ref_verdict(kind, a_sey, a_uey, f_sey, f_uey):
    # intervals given as (lo, hi); registered rules from comparison-registry section 5
    if kind == "I":
        p = a_sey[0] > Fraction(2, 100) and a_uey[1] <= Fraction(1, 100)
        f = f_sey[1] < Fraction(2, 100) or f_uey[0] > Fraction(1, 100)
    else:
        p = a_uey[1] <= Fraction(-2, 100) and a_sey[0] >= Fraction(-3, 100)
        f = f_uey[0] > Fraction(-2, 100) or f_sey[1] < Fraction(-3, 100)
    if p and f:
        return "ERROR"
    return "PASS" if p else ("FAIL" if f else "INCONCLUSIVE")
def iv(lo, hi):
    return {"status": "DEFINED", "interval": (lo, hi), "draw_count": 10000}
bad_v = 0; tot_v = 0; seen = {}
for kind, (m1, m2) in (("I", (Fraction(2, 100), Fraction(1, 100))), ("F", (Fraction(-2, 100), Fraction(-3, 100)))):
    d = Fraction(1, 10000); big = Fraction(1, 100)
    vals = lambda m: [m - big, m - d, m, m + d, m + big]
    for x1, x2, x3, x4 in itertools.product(vals(m1), vals(m2), vals(m1), vals(m2)):
        if kind == "I":
            a_sey = (x1, x1 + 1); a_uey = (x2 - 1, x2); f_sey = (x3 - 1, x3); f_uey = (x4, x4 + 1)
        else:
            a_uey = (x1 - 1, x1); a_sey = (x2, x2 + 1); f_uey = (x3, x3 + 1); f_sey = (x4 - 1, x4)
        exp = ref_verdict(kind, a_sey, a_uey, f_sey, f_uey)
        try:
            got = ev.verdict_from_intervals(kind, {"sey_adverse": iv(*a_sey), "uey_adverse": iv(*a_uey), "sey_favourable": iv(*f_sey), "uey_favourable": iv(*f_uey)})["verdict"]
        except RuntimeError:
            got = "ERROR"
        tot_v += 1; seen[exp] = seen.get(exp, 0) + 1
        bad_v += got != exp
OUT["P14_verdict_truth_table"] = {"cases": tot_v, "mismatches": bad_v, "expected_verdict_mix": seen}

# ------------------------------------------------ P22 INCONCLUSIVE reason uses 1/200 favourable ranks, registry says PASS conditions (1/100) under favourable
n = 10000
adv0 = [Fraction(0)] * n
fav_sey = [Fraction(15, 1000)] * 100 + [Fraction(3, 100)] * (n - 100)     # rank51=0.015, rank101=0.03
fav_uey = [Fraction(0)] * n
ivs = {"sey_adverse": rs.interval_from_all_draws(adv0, 101, 9900), "uey_adverse": rs.interval_from_all_draws(adv0, 101, 9900),
       "sey_favourable": rs.interval_from_all_draws(fav_sey, 51, 9950), "uey_favourable": rs.interval_from_all_draws(fav_uey, 51, 9950)}
impl = ev.verdict_from_intervals("I", ivs)
reg_fav_pass = rs.interval_from_all_draws(fav_sey, 101, 9900)["interval"][0] > Fraction(2, 100) and rs.interval_from_all_draws(fav_uey, 101, 9900)["interval"][1] <= Fraction(1, 100)
OUT["P22_inconclusive_reason"] = {"implementation": impl, "registered_PASS_conditions_hold_under_favourable_at_1_100": reg_fav_pass,
                                  "registered_reason": "UNKNOWN_OUTCOME_SENSITIVITY" if reg_fav_pass else "PRECISION"}

# ------------------------------------------------ P15 floor differential
guards_ok = {"R0": {f"{s}:H{h}": "ADEQUATE" for s in ("PCS", "CCS") for h in (15, 30, 60, 120)}}
def ref_floors(a, b, b_family, guard_ok, fl=None):
    f = []
    N = len(a)
    cov = lambda rows: Fraction(sum(r.action == "ENTER" for r in rows), N)
    if cov(a) < Fraction(15, 100): f.append("INSUFFICIENT_SUPPORT")
    if b_family not in ("P0", "P1") and cov(b) < Fraction(15, 100): f.append("INSUFFICIENT_SUPPORT")
    if sum((x.action, x.clock, x.side) != (y.action, y.clock, y.side) for x, y in zip(a, b)) < 15: f.append("INSUFFICIENT_SUPPORT")
    cv = lambda r: (r.action == "ENTER" and r.outcome == "SAFE", r.action == "ENTER" and r.outcome == "UNSAFE", r.action == "ENTER" and r.outcome == "UNKNOWN")
    if sum(cv(x) != cv(y) for x, y in zip(a, b)) < 10: f.append("INSUFFICIENT_SUPPORT")
    if sum(cv(x)[0] for x in a) < 10: f.append("INSUFFICIENT_SUPPORT")
    for rows in (a, b):
        e = sum(r.action == "ENTER" for r in rows); u = sum(cv(r)[2] for r in rows)
        if e == 0 or Fraction(u, e) > Fraction(10, 100):
            f.append("UNKNOWN_OUTCOME_SENSITIVITY"); break
    if not guard_ok: f.append("GUARD")
    return f
def rand_rows(v, N, rng, p_enter, p_unk):
    rows = []
    for i in range(N):
        d = "2026-%02d-%02d" % (4 + i // 28, 1 + i % 28)
        if rng.random() < p_enter:
            o = rng.choices(["SAFE", "UNSAFE", "UNKNOWN"], [0.5, 0.5 - p_unk, p_unk])[0]
            rows.append(ev.DateResult(d, v, "ENTER", rng.choice(pol.CLOCKS[:3]), rng.choice(["PCS", "CCS"]), o, "20"))
        else:
            rows.append(ev.DateResult(d, v, "NO_TRADE", None, None, "NOT_ENTERED", None))
    return tuple(rows)
rng = random.Random(11); badf = 0; totf = 0; mix = {}
for trial in range(1500):
    N = rng.choice([40, 60, 100])
    a = rand_rows("V03", N, rng, rng.choice([0.1, 0.2, 0.5, 0.9]), rng.choice([0.0, 0.05, 0.12]))
    bv = rng.choice(["V01", "V04", "V11"])
    b = rand_rows(bv, N, rng, rng.choice([0.1, 0.3, 0.9]), rng.choice([0.0, 0.05, 0.12]))
    g = guards_ok if bv != "V11" else {"R0": guards_ok["R0"], "REF-ALL": {f"{s}:H{h}": "NOT_RECORDED" for s in ("PCS", "CCS") for h in (15, 30, 60, 120)}}
    cmp_ = ev.Comparison("X", "V03", bv, "F", True)
    exp = ref_floors(a, b, pol.VARIANT_BY_ID[bv].family, bv != "V11")
    got = ev._floor_failures(cmp_, a, b, g)
    totf += 1; badf += got != exp
    for r in set(exp): mix[r] = mix.get(r, 0) + 1
OUT["P15_floor_differential"] = {"cases": totf, "mismatches": badf, "reason_mix": mix}

# ------------------------------------------------ P14b full independent bootstrap + verdict recompute
def ref_compare(a, b, kind, b_family, guards_ok_flag, stream_id, block):
    N = len(a)
    st = ref.starts(stream_id, N, block, 10000)
    seq = ref.sequences(st, N, block)
    mask = tuple(True for _ in range(N))
    cols = {k: [] for k in ("sey_adverse", "uey_adverse", "sey_favourable", "uey_favourable")}
    for idx in seq:
        v = ind_draw(a, b, idx, mask)
        for k in cols: cols[k].append(v[k])
    srt = {k: sorted(v) for k, v in cols.items()}
    adv_lo = lambda k: srt[k][100]; adv_hi = lambda k: srt[k][9899]     # ranks 101, 9900
    fav_lo = lambda k: srt[k][50]; fav_hi = lambda k: srt[k][9949]      # ranks 51, 9950
    ivs_ = {"sey_adverse": (adv_lo("sey_adverse"), adv_hi("sey_adverse")), "uey_adverse": (adv_lo("uey_adverse"), adv_hi("uey_adverse")),
            "sey_favourable": (fav_lo("sey_favourable"), fav_hi("sey_favourable")), "uey_favourable": (fav_lo("uey_favourable"), fav_hi("uey_favourable"))}
    fl = ref_floors(a, b, b_family, guards_ok_flag)
    if fl:
        return ivs_, "INCONCLUSIVE", fl[0]
    v = ref_verdict(kind, ivs_["sey_adverse"], ivs_["uey_adverse"], ivs_["sey_favourable"], ivs_["uey_favourable"])
    return ivs_, v, None
rng = random.Random(2026); results = []
for trial in range(6):
    N = 40
    a = rand_rows("V03", N, rng, 0.7, 0.05); b = rand_rows("V01", N, rng, 0.95, 0.05)
    for kind in ("I", "F"):
        c = ev.Comparison("AUD-%d%s" % (trial, kind), "V03", "V01", kind, True)
        dts = tuple(r.day for r in a)
        out = ev.evaluate_comparison(c, {"V03": a, "V01": b}, dts, "0" * 64, guards_ok)
        ivs_, v, why = ref_compare(a, b, kind, "P1", True, out["stream_id"], 5)
        same_iv = all(tuple(out["intervals"][k]["interval"]) == ivs_[k] for k in ivs_)
        results.append({"case": c.id, "intervals_equal": same_iv, "impl_verdict": out["verdict"], "ref_verdict": v,
                        "impl_reason": out["reason"], "ref_reason": why})
OUT["P14b_independent_bootstrap_recompute"] = results

# ------------------------------------------------ P16 SD-GATE-6 'for every n'
P = {15: 90, 30: 80, 60: 90, 120: 90}
rows_g = []
for n in range(1, 101):
    r = {h: ceil(Fraction(P[h] * (n + 1), 100)) for h in P}
    if any(r[h] > n for h in P):
        continue
    jmin = max(0, n - sum(n - r[h] for h in P))
    t1, t2 = ceil(Fraction(8, 10) * n), ceil(Fraction(9, 10) * n)
    if jmin >= t1:
        rows_g.append({"n": n, "AD1_attainable": True, "min_feasible_J": jmin, "NS1_threshold": t1, "AD1_implies_NS1": True})
OUT["P16_gate6_counterexamples_AD1_implies_NS1"] = rows_g[:10]

# ------------------------------------------------ P17 capability flag vs per-clock absence
days = []
for i in range(len(CALENDAR)):
    d = ready_day(day_index=i)
    st = {}
    for k, s in d.states.items():
        st[k] = replace(s, quantiles_bp={}, quantiles_complete=False) if k[2] == "R0" else s
    days.append(pol.DayInput(d.day, d.calendar, st))
dec = pol.evaluate_variant("V21", days[0])
from iracs.seqdecision_config import load_engine_config
from iracs.seqdecision_protocol import load_and_validate_registration
reg = load_and_validate_registration(ROOT); cfg = load_engine_config(ROOT); rec = eng.make_synthetic_receipt(reg)
try:
    pre = eng.structural_preflight(days, cfg, reg, rec)["status"]
except Exception as exc:
    pre = "REJECTED %r" % (exc,)
OUT["P17_capability_true_but_no_quantiles"] = {"V21_action": dec.action, "V21_reason": dec.reason, "preflight": pre}

# ------------------------------------------------ P18 SD-SCO-4 static scan
words = ["credit", "premium", "pnl", "profit", "stop_loss", "slippage", "commission", "target"]
hits = {}
for f in (ROOT / "strategies/iracs/src/python/iracs").glob("seqdecision_*.py"):
    t = f.read_text(encoding="utf-8").lower()
    for w in words:
        if w in t: hits.setdefault(f.name, []).append(w)
OUT["P18_scope_exclusion_scan"] = hits

# ------------------------------------------------ P19 git: core docs unchanged since registration commit
def git(*a):
    return subprocess.run(["git", "--no-optional-locks", "-C", str(ROOT)] + list(a), capture_output=True, text=True).stdout.strip()
core_dir = "strategies/iracs/research/IR011-S1-protocol-preparation"
OUT["P19_core_docs_diff_since_registration"] = git("diff", "--stat", "75bf96dd2ed1afecad98c55992ed4686c6cefa3a", "HEAD", "--", *(f"{core_dir}/{x}" for x in ("protocol.md", "statistical-method.md", "variant-registry.md", "parameter-register.md", "comparison-registry.md", "verification-and-traceability.md", "confirmation-plan.md", "core-manifest.json", "registration_record.json", "registration_record.sha256"))) or "NO_DIFFERENCE"
OUT["P19_registration_precedes_implementation"] = subprocess.run(["git", "--no-optional-locks", "-C", str(ROOT), "merge-base", "--is-ancestor", "75bf96dd2ed1afecad98c55992ed4686c6cefa3a", "6dd685c"], capture_output=True).returncode == 0

# ------------------------------------------------ P20 resampler / interval error paths
errs = {}
def expect(name, fn):
    try:
        fn(); errs[name] = "NO_ERROR"
    except Exception as e:
        errs[name] = type(e).__name__
expect("N_less_than_block", lambda: rs.draw_indices(4, 5, "ab" * 32))
expect("block_length_7", lambda: rs.draw_indices(20, 7, "ab" * 32))
expect("draw_count_9999", lambda: rs.draw_indices(20, 5, "ab" * 32, 9999))
expect("calendar_unsorted", lambda: rs.calendar_hash(("2026-04-02", "2026-04-01")))
expect("short_draw_vector", lambda: rs.interval_from_all_draws([Fraction(1)] * 9999, 101, 9900))
expect("uppercase_stream_id", lambda: rs.draw_indices(20, 5, "AB" * 32))
OUT["P20_error_paths"] = errs

print(json.dumps(OUT, indent=1, default=str, sort_keys=True))
