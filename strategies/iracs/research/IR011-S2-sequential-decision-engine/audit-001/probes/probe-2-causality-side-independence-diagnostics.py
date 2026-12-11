"""IR011-S2 audit-001 probe 2: causality and side-independence fuzz, diagnostics inventory."""
import json, random, sys
from decimal import Decimal
from pathlib import Path
from dataclasses import replace
ROOT = Path(__file__).resolve().parents[6]
sys.path.insert(0, str(ROOT / "strategies/iracs/src/python"))
sys.path.insert(0, str(ROOT / "strategies/iracs/tests"))
from iracs import seqdecision_policy as pol
from iracs import seqdecision_inputs as inp
import importlib
OUT = {}
P = {15: 90, 30: 80, 60: 90, 120: 90}
CL = pol.CLOCKS
from math import ceil
from fractions import Fraction
QV = [Decimal(x) for x in ("0", "0.5", "1", "1.25", "2")]
rng = random.Random(99)
def rand_state(day, c, s, p, geo_t):
    geo, sess, spot, isd = geo_t
    n = rng.choice([30, 31, 60])
    if rng.random() < 0.5:
        m = {h: n for h in P}
    else:
        m = {h: max(0, min(n, ceil(Fraction(P[h] * (n + 1), 100)) + rng.choice([-1, 0]))) for h in P}
    J = rng.choice([n, ceil(Fraction(9, 10) * n), 0])
    status = "ESTIMATED" if rng.random() > 0.05 else "NO_SUPPORT_POOL"
    q = {(P[h], h): rng.choice(QV) for h in P}
    return inp.ClockState(day, c, s, p, sess, geo, spot, isd, status, None, True, n, J, m, q, (), True)
def rand_day():
    day = "2026-04-01"; st = {}
    for c in CL:
        for s in ("PCS", "CCS"):
            geo_t = ("VALID" if rng.random() > 0.05 else "INVALID", True, rng.choice([Decimal("5000"), Decimal("5010.5")]), rng.choice([Decimal("20"), Decimal("21")]))
            for p in ("R0", "REF", "RALL"):
                st[(c, s, p)] = rand_state(day, c, s, p, geo_t)
    return day, st
# --- causality: poison every record strictly after the entry clock (or after 11:55 never) -> decision unchanged
caus_bad = 0; caus_n = 0
for _ in range(300):
    day, st = rand_day()
    di = pol.DayInput(day, (day,), st)
    for v in pol.VARIANTS:
        if v.family in ("P0", "P1"):
            continue
        base = pol.evaluate_variant(v, di)
        if base.action != "ENTER":
            continue
        poisoned = {}
        for k, s in st.items():
            if k[0] > base.clock:
                poisoned[k] = replace(s, n=None, joint_pass_count=None, marginal_pass_counts={}, estimate_status="MISSING",
                                      geometry_state="POISON", quantiles_bp={}, quantiles_complete=False)
            else:
                poisoned[k] = s
        again = pol.evaluate_variant(v, replace(di, states=poisoned))
        caus_n += 1
        caus_bad += (again.action, again.clock, again.side) != (base.action, base.clock, base.side)
OUT["C1_future_poison"] = {"checked_entries": caus_n, "decision_changes": caus_bad}
# --- side independence: replace the other side's records at all clocks; compare this side's per-clock admissibility up to first possible divergence
side_bad = 0; side_n = 0
for _ in range(200):
    day, st = rand_day()
    di = pol.DayInput(day, (day,), st)
    for v in pol.VARIANTS:
        if v.family in ("P0", "P1"):
            continue
        for side in ("PCS", "CCS"):
            other = "CCS" if side == "PCS" else "PCS"
            a = pol.evaluate_variant(v, di, forced_side=side)
            st2 = dict(st)
            for k, s in st.items():
                if k[1] == other:
                    st2[k] = rand_state(day, k[0], other, k[2], ("VALID", True, Decimal("5000"), Decimal("20")))
            b = pol.evaluate_variant(v, replace(di, states=st2), forced_side=side)
            side_n += 1
            side_bad += (a.action, a.clock, a.side) != (b.action, b.clock, b.side)
OUT["C2_side_independence_forced_side"] = {"checked": side_n, "decision_changes": side_bad}
# --- diagnostics inventory from committed SYNTHETIC evidence
ev = json.loads((ROOT / "strategies/iracs/research/IR011-S2-sequential-decision-engine/evidence/repair-001/synthetic-result.json").read_bytes())
inv = {}
for vid, d in ev["evolution_diagnostics"].items():
    inv[vid] = {"horizon_attr_horizons": sorted(d["horizon_sign_attribution_counts"]),
                "path_class_counts": d["nslr_path_change_class_counts"],
                "continuity_records": len(d["nslr_continuity"]), "recovery_events": len(d["recovery_events"])}
OUT["D1_diagnostics_in_committed_evidence"] = inv
# standalone estimand rows for variants with NOT_EVALUABLE decisions in committed evidence
OUT["D2_committed_run_not_evaluable_dates"] = {k: len(v) for k, v in ev["structurally_not_evaluable"].items() if v}
print(json.dumps(OUT, indent=1, sort_keys=True))
