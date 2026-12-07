"""Freeze MR031 causal condition membership and comparison identities."""
from collections import Counter

from complementarity_source import CAUSAL_CODE, inputs, registration, save
from displacement_source import keyed
from location_admission import causal_support, signal
from multi_horizon_matches import membership as historical, range15, range30
from practical_source import rows
from risk_discovery_market import SIDES, match

CATEGORIES = ("L_ONLY", "D_ONLY", "BOTH", "NEITHER", "UNKNOWN")
SETS = ("L", "D", "U", "I")
MATCHES = (("D_ONLY", "L_ONLY"), ("D_ONLY", "BOTH"), ("BOTH", "L_ONLY"), ("BOTH", "D_ONLY"))
CLOCKS = tuple(range(36010, 43200, 300))
IDENTITY = ("day", "entry", "side")


def any_known(values):
    flags = list(values)
    return True if True in flags else None if None in flags else False


def all_known(values):
    flags = list(values)
    return False if False in flags else None if None in flags else True


def make_membership(f, side):
    location = signal(f["location"], side)
    z = f["dynamics"][side]["displacement_30"]
    displacement = None if z is None else z >= 10
    l_code, d_code = ("C01", "C03") if side == "PUT" else ("C02", "C04")
    for v, condition in ((location, l_code), (displacement, d_code)):
        inherited = historical(f, condition)
        if inherited is not None and v is not inherited:
            raise ValueError("historical condition exposure parity differs")
    category = "UNKNOWN" if None in (location, displacement) else {
        (True, False): "L_ONLY", (False, True): "D_ONLY", (True, True): "BOTH", (False, False): "NEITHER",
    }[location, displacement]
    return {**{name: f[name] for name in ("day", "entry", "nominal", "segment", "core", "ranges", "location", "vix_level")},
            "side": side, "opening_complete": bool(f["opening"]), "displacement_bp": z,
            "history_support": causal_support(f), "category": category,
            "L": location, "D": displacement, "U": any_known((location, displacement)),
            "I": all_known((location, displacement))}


def pairs(membership):
    audit, links = {}, []
    for side in SIDES:
        for exposure, reference in MATCHES:
            name = f"{side}/{exposure}/{reference}"
            primary, comparison = ([r for r in membership if r["side"] == side and r["category"] == c]
                                   for c in (exposure, reference))
            supported_a, supported_b = ([r for r in g if None not in (range15(r), range30(r))]
                                        for g in (primary, comparison))
            chosen = match(supported_a, supported_b, (range15, range30))
            refs = Counter((p["day"], p["reference"]) for p in chosen)
            audit[name] = {"exposed": len(primary), "reference": len(comparison),
                           "exposed_ranges": len(supported_a), "reference_ranges": len(supported_b),
                           "matched": len(chosen), "unmatched": len(primary) - len(chosen),
                           "unique_references": len(refs), "reuses": len(chosen) - len(refs),
                           "max_reference_use": max(refs.values(), default=0)}
            links.extend(p | {"comparison": name, "side": side} for p in chosen)
    return links, audit


def run():
    registration()
    dates, source, manifest, lineage = inputs()
    features = rows(source, manifest, "causal.jsonl.gz")
    index = keyed(features)
    if len(dates) != 148 or set(index) != {(d, t) for d in dates for t in CLOCKS}:
        raise ValueError("frozen scheduled morning keys differ")
    members = [make_membership(index[d, t], s) for d in dates for t in CLOCKS for s in SIDES]
    links, audit = pairs(members)
    opening = len({f["day"] for f in features if f["opening"]})
    if opening != 71:
        raise ValueError("opening-history census differs")
    save("causal", dates, CAUSAL_CODE,
         {"source-reconciliation.json": {"parents": lineage, "dates": 148, "marks": 3552, "side_marks": 7104,
                                         "opening_complete": opening, "opening_incomplete": 148 - opening},
          "matching-audit.json": audit},
         {"membership.jsonl.gz": members, "match-identities.jsonl.gz": links},
         metadata={"future_risk_accessed": False, "option_outcomes_accessed": False})


if __name__ == "__main__":
    run()
