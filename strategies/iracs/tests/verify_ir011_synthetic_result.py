"""Independent verifier for IR011 S2 synthetic result bytes (Repair 002-B, R1).

This module imports nothing from ``iracs``. It derives the registered inventory,
constants and identities from the seven frozen core documents, uses its own
canonical serialization and hashing, and recomputes every statistic from the
sealed decision records with exact integer and ``Fraction`` arithmetic. Index
sequences come from ``reference_jdmb.py``, which imports no production code.

What it does NOT do (reported in every summary under ``checks_not_performed``):
it does not re-implement the P0-P4 admission policies, so it cannot recompute
decisions from predictor states. Audit 001 probes (A-POL) carry that evidence.
It only cross-checks decisions against the optional outcome-free ``inputs``
export (entry geometry, support flags, P0/P1 rules) and the sealed traces.

Result-supplied identities, masks and verdicts are never the source of truth:
they are compared with values derived here.
"""

from __future__ import annotations

import argparse
from fractions import Fraction
import hashlib
import json
from math import ceil, lcm
from pathlib import Path
import re
import struct
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
import reference_jdmb  # noqa: E402  (independent resampler; imports no production code)

CORE_DIR = ROOT / "strategies/iracs/research/IR011-S1-protocol-preparation"
CORE_DOCS = ("protocol.md", "statistical-method.md", "variant-registry.md", "parameter-register.md",
             "comparison-registry.md", "verification-and-traceability.md", "confirmation-plan.md")
RESULT_SCHEMA = "IRACS-SEQDECISION-0.1-SYNTHETIC-RESULT-2"
DRAWS = 10_000
HORIZONS = (15, 30, 60, 120)
SIDES = ("PCS", "CCS")
STATS = ("sey_adverse", "uey_adverse", "sey_favourable", "uey_favourable")
POINT_NAME = {"sey_adverse": "dSEY_adverse", "uey_adverse": "dUEY_adverse",
              "sey_favourable": "dSEY_favourable", "uey_favourable": "dUEY_favourable"}
CLOCKS = tuple(f"{h:02d}:{m:02d}" for h in (10, 11) for m in range(0, 60, 5))
COMBINED_LABEL = "COMBINED_EFFECT_OPERATIONAL_AVAILABILITY_AND_DECISION_QUALITY"
# Registered documented guard state (parameter-register.md, predictor guard sources).
REGISTERED_GUARDS = {"R0": "ADEQUATE", "REF": "UNRESOLVED", "REF-ALL": "NOT_RECORDED"}
# Profiles. SYNTHETIC is the S2 profile. EXPLORATORY is the S4 production result over the historical exploratory calendar: the guard states are
# the owner-accepted sealed projection (R0 and REF 8/8 ADEQUATE, REF-ALL NOT_RECORDED); stream identities use the EXPLORATORY tier.
_CORE_REL = "strategies/iracs/research/IR011-S1-protocol-preparation"  # revision 1 core; the EXPLORATORY profile switches it to Amendment 001
AMENDED_CORE_REL = "strategies/iracs/research/IR011-S1-protocol-preparation/amendment-001"
_ACCEPTED_PROJECTION = {"R0": "ADEQUATE", "REF": "ADEQUATE", "REF-ALL": "NOT_RECORDED"}
_EXPLORATORY_HINDSIGHT = ("Historical exploratory hindsight diagnostic over the registered full candidate grid (SD-HIND-1/2): NON-EXECUTABLE, computed "
                          "after the decision seal, never a decision input, parameter or variant selection, or acceptance criterion.")
PROFILES = {
    "SYNTHETIC": {"core_rel": _CORE_REL, "schema": RESULT_SCHEMA, "data_tier": "SYNTHETIC", "stream_tier": "SYNTHETIC", "historical": False,
                  "guards": REGISTERED_GUARDS, "receipt_class": None, "complete_required": False,
                  "labels": ("SYNTHETIC", "SYNTHETIC - INVENTED DATA - NO SCIENTIFIC CLAIM"),
                  "hindsight": "Synthetic hindsight diagnostic only; never a decision input."},
    # S4 production result over the historical exploratory calendar; guards are the owner-accepted sealed D02 projection.
    "EXPLORATORY": {"core_rel": AMENDED_CORE_REL, "schema": "IRACS-SEQDECISION-0.1-HISTORICAL-RESULT-1", "data_tier": "EXPLORATORY_HISTORICAL", "stream_tier": "EXPLORATORY",
                    "historical": True, "guards": _ACCEPTED_PROJECTION, "receipt_class": "SCIENTIFIC_SCORING_RECEIPT", "complete_required": True,
                    "labels": ("EXPLORATORY", "EXPLORATORY - NOT CONFIRMED"), "hindsight": _EXPLORATORY_HINDSIGHT},
    # The same production launcher path on invented decoy roots (tests only): never historical, same labels and checks.
    "DECOY": {"core_rel": AMENDED_CORE_REL, "schema": "IRACS-SEQDECISION-0.1-HISTORICAL-RESULT-1", "data_tier": "DECOY_INVENTED_NOT_HISTORICAL",
              "stream_tier": "EXPLORATORY", "historical": False, "guards": _ACCEPTED_PROJECTION, "receipt_class": "DECOY_SCORING_RECEIPT_TEST_ONLY",
              "complete_required": True, "labels": ("EXPLORATORY", "EXPLORATORY - NOT CONFIRMED"), "hindsight": _EXPLORATORY_HINDSIGHT},
}
BLOCK10_ROLE = "BLOCK10_SENSITIVITY_ONLY_CANNOT_CHANGE_THE_BLOCK5_VERDICT"
CONDITIONAL_LABEL = "DIAGNOSTIC ONLY - NEVER A VERDICT CRITERION (SD-EST-3, SM-9)"
UNTIL_1545_LABEL = "DIAGNOSTIC ONLY - UNTIL_1545 NEVER ENTERS A GATE, LABEL OR VERDICT"
GUARD_CELLS = tuple(f"{s}_H{h}" for s in SIDES for h in HORIZONS)


class VerificationError(ValueError):
    """Raised with a stage prefix, for example ``seal:`` or ``interval:``."""


def fail(stage: str, message: str):
    raise VerificationError(f"{stage}: {message}")


# ------------------------------------------------------------------ own serialization
def canon(value) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=False) + "\n").encode("utf-8")


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def fx(value: Fraction | None):
    return None if value is None else f"{value.numerator}/{value.denominator}"


def exact(text) -> Fraction:
    """Exact rational from a decimal string; a binary float is never accepted."""
    if isinstance(text, float):
        fail("exactness", "binary float in an exact field")
    return Fraction(str(text))


# ------------------------------------------------------------------ registered tables
def _core_bytes(name: str, root: Path) -> bytes:
    raw = (root / name).read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        fail("identity", f"BOM in {name}")
    text = raw.replace(b"\r\n", b"\n")
    if b"\r" in text:
        fail("identity", f"bare CR in {name}")
    return text.rstrip(b"\n") + b"\n"


def recompute_core_hash(root: Path = ROOT) -> str:
    frame = bytearray(b"IRACS-SEQDECISION-0.1\x00CORE\x00v1\x00")
    frame += struct.pack(">I", len(CORE_DOCS))
    for name in CORE_DOCS:
        content = _core_bytes(name, root / _CORE_REL)
        encoded = name.encode("utf-8")
        frame += struct.pack(">I", len(encoded)) + encoded + struct.pack(">Q", len(content)) + content
    return sha(bytes(frame))


def _doc(name: str, root: Path) -> str:
    return _core_bytes(name, root / _CORE_REL).decode("utf-8")


def parse_variants(root: Path = ROOT) -> dict[str, dict]:
    variants = {}
    for line in _doc("variant-registry.md", root).splitlines():
        m = re.match(r"^\| (V\d\d) \| (P\w+) \| (\w+) \| (\w+) \| ([^|]+?) \|", line)
        if not m:
            continue
        vid, family, predictor, gate, setting = m.groups()
        clock = re.match(r"clock (\d\d:\d\d)$", setting)
        variants[vid] = {
            "id": vid, "family": family,
            "predictor": None if predictor == "none" else predictor,
            "gate": None if gate == "none" else gate,
            "fixed_clock": clock.group(1) if clock else None,
            "conflict": "C2" if setting == "C2" else ("C1" if family not in {"P0", "P1"} else None),
        }
    if len(variants) != 26 or [*variants] != [f"V{i:02d}" for i in range(26)]:
        fail("inventory", "variant registry did not parse to V00..V25")
    return variants


def _parameter_cells(root: Path) -> dict[str, str]:
    cells = {}
    for line in _doc("parameter-register.md", root).splitlines():
        parts = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.startswith("| PRM-") and len(parts) >= 3:
            cells[parts[0]] = parts[2]
    return cells


def parse_constants(root: Path = ROOT) -> dict:
    cells = _parameter_cells(root)
    registry = _doc("comparison-registry.md", root)
    limits = [Fraction(x) for x in re.findall(r"\d\.\d\d", cells["PRM-RLV"])]
    consts = {
        "limits": dict(zip(HORIZONS, limits)),
        "coverage": Fraction(cells["PRM-COV"]), "decision_discordant": int(cells["PRM-DISC"]),
        "outcome_discordant": int(cells["PRM-ODISC"]), "safe_entries": int(cells["PRM-SAFEN"]),
        "unknown_share": Fraction(cells["PRM-UNK"]), "side_entries": int(cells["PRM-SIDEN"]),
        "type_i_gain": Fraction(cells["PRM-DS"].lstrip("+")), "type_i_unsafe": Fraction(cells["PRM-NU"].lstrip("+")),
        "type_f_reduction": Fraction(cells["PRM-DU"]), "type_f_max_loss": Fraction(cells["PRM-ES"]),
    }
    if len(limits) != 4:
        fail("registry", "limit vector did not parse")
    # Registered rank table, section 5.2 of the comparison registry.
    ranks = {}
    for tail, lo, hi in re.findall(r"^\| ([\d/\.]+)[^|]*\| `[^`]*= ([\d,]+)` \| `(?:[^`]*= )?([\d,]+)` \|$",
                                   registry, re.M):
        ranks[tail] = (int(lo.replace(",", "")), int(hi.replace(",", "")))
    consts["registered_ranks"] = ranks
    if set(ranks) != {"1/100", "1/200", "0.025"}:
        fail("registry", "rank table did not parse")
    return consts


def rank_pair(numerator: int, denominator: int, draws: int = DRAWS) -> tuple[int, int]:
    low = ceil(Fraction(numerator * (draws + 1), denominator))
    return low, draws + 1 - low


def parse_comparison_inventory(variants: dict, calendar: list[str], root: Path = ROOT) -> dict:
    """Derive every registered comparison id, pair, type, population and primary flag."""
    text = _doc("comparison-registry.md", root)
    primary, secondary = {}, {}
    for line in text.splitlines():
        m = re.match(r"^\| (PCMP\d) \| V(\d\d)(?: \([^)]*\))? vs V(\d\d)(?: \([^)]*\))? \| ([IF]) \|", line)
        if m:
            pid, a, b, kind = m.groups()
            primary[pid] = {"A": f"V{a}", "B": f"V{b}", "type": kind}
    if list(primary) != [f"PCMP{i}" for i in range(1, 6)]:
        fail("inventory", "primary table did not parse to PCMP1..PCMP5")
    table = {}
    for line in text.splitlines():
        m = re.match(r"^\| (SCMP\d+) \| ([^|]+) \| ([^|]+) \|$", line)
        if m:
            table[m.group(1)] = (m.group(2), m.group(3).strip())
    for sid in (f"SCMP{i}" for i in (2, 3, 4, 5, 6, 7, 8, 9, 10)):
        pairs = re.findall(r"V(\d\d)[^;|]*? vs V(\d\d)", table[sid][0])
        kind = table[sid][1][0]
        if kind not in "IF" or not pairs:
            fail("inventory", f"secondary row {sid} did not parse")
        for index, (a, b) in enumerate(pairs):
            cid = sid if len(pairs) == 1 else f"{sid}{chr(97 + index)}"
            secondary[cid] = {"A": f"V{a}", "B": f"V{b}", "type": kind, "population_id": "FULL"}
    # SCMP11: V03 and V06 side-restricted runs versus the corresponding P1 (V01) run.
    sides_text, kind11 = table["SCMP11"]
    if not re.search(r"V03 and V06 side-restricted runs versus the corresponding P1", sides_text) or kind11[0] != "F":
        fail("inventory", "SCMP11 row changed")
    for a in ("V03", "V06"):
        for side in SIDES:
            secondary[f"SCMP11-{a}-{side}"] = {"A": a, "B": "V01", "type": "F",
                                              "population_id": f"SIDE_{side}"}
    months = sorted({day[5:7] for day in calendar})
    for pid, item in primary.items():
        for pop in ("SUPPORTED_A", "SUPPORTED_B", "COMMON_SUPPORT"):
            secondary[f"SCMP13-{pid}-{pop}"] = {**item, "population_id": pop}
        for month in months:
            secondary[f"SCMP14-{pid}-MONTH-{month}"] = {**item, "population_id": f"MONTH_{month}"}
    return {"primary": primary, "secondary": secondary}


# ------------------------------------------------------------------ outcome labels
def classify(entry_isd, horizons, limits) -> str:
    """SD-OUT from exact rationals: UNSAFE on any breach, SAFE only if all four are complete."""
    if horizons is None:
        return "UNKNOWN"
    isd = exact(entry_isd)
    unsafe, complete = False, True
    for h in HORIZONS:
        row = horizons.get(str(h), horizons.get(h))
        if row is None:
            complete = False
            continue
        mae = row.get("observedMae", row.get("mae"))
        status = str(row.get("status", "MISSING")).upper()
        if status == "COMPLETE" and mae is None:
            complete = False
        if mae is not None and exact(mae) > limits[h] * isd:
            unsafe = True
        if status != "COMPLETE":
            complete = False
    return "UNSAFE" if unsafe else ("SAFE" if complete else "UNKNOWN")


# ------------------------------------------------------------------ rows and statistics
def category(row: dict) -> str:
    """N not entered, S/U/K entered with SAFE/UNSAFE/UNKNOWN."""
    action = row["decision"][0]
    if action != "ENTER":
        if row["outcome"] != "NOT_ENTERED":
            fail("join", "a non-entered row carries an outcome label")
        return "N"
    code = {"SAFE": "S", "UNSAFE": "U", "UNKNOWN": "K"}.get(row["outcome"])
    if code is None:
        fail("join", f"entered row has invalid outcome {row['outcome']}")
    return code


def contribution(cat: str, metric: str, treatment: str, role: str) -> int:
    if cat == "N":
        return 0
    if cat == "S":
        return int(metric == "sey")
    if cat == "U":
        return int(metric == "uey")
    allocated_safe = (treatment == "ADVERSE" and role == "B") or (treatment == "FAVOURABLE" and role == "A")
    return int((metric == "sey") == allocated_safe)


def difference_vectors(rows_a: list[dict], rows_b: list[dict]) -> dict[str, list[int]]:
    a, b = [category(r) for r in rows_a], [category(r) for r in rows_b]
    out = {}
    for metric in ("sey", "uey"):
        for treatment in ("ADVERSE", "FAVOURABLE"):
            out[f"{metric}_{treatment.lower()}"] = [
                contribution(x, metric, treatment, "A") - contribution(y, metric, treatment, "B")
                for x, y in zip(a, b)]
    return out


def point_estimates(vectors, mask) -> dict:
    selected = [i for i, keep in enumerate(mask) if keep]
    if not selected:
        return {POINT_NAME[s]: None for s in STATS}
    return {POINT_NAME[s]: fx(Fraction(sum(vectors[s][i] for i in selected), len(selected))) for s in STATS}


_INDEX_CACHE: dict = {}


def reference_indices(stream_id: str, n: int, block: int):
    key = (stream_id, n, block)
    if key not in _INDEX_CACHE:
        starts = reference_jdmb.starts(stream_id, n, block, DRAWS)
        _INDEX_CACHE[key] = reference_jdmb.sequences(starts, n, block)
    return _INDEX_CACHE[key]


def draw_intervals(vectors, mask, indices, ranks):
    """Sorted exact draw values for the four statistics; ranks maps a statistic to (lo, hi)."""
    n = len(mask)
    scale = lcm(*range(1, n + 1))
    keys = {s: [] for s in STATS}
    undefined = False
    for idx in indices:
        selected = [i for i in idx if mask[i]]
        if not selected:
            undefined = True
            continue
        factor = scale // len(selected)
        for s in STATS:
            vec = vectors[s]
            keys[s].append(sum(vec[i] for i in selected) * factor)
    out = {}
    for s in STATS:
        if undefined:
            out[s] = {"status": "UNDEFINED", "interval": None, "draw_count": DRAWS}
            continue
        ordered = sorted(keys[s])
        if len(ordered) != DRAWS:
            fail("interval", "a registered draw was lost")
        lo, hi = ranks[s]
        out[s] = {"status": "DEFINED", "draw_count": DRAWS,
                  "interval": [fx(Fraction(ordered[lo - 1], scale)), fx(Fraction(ordered[hi - 1], scale))]}
    return out


def conditional_diagnostic(a_rows, b_rows, mask, indices, ranks):
    """Independent conditional risk-breach draws per policy (SD-EST-3/4, SM-9): U/E and (U+K)/E, undefined when sum E = 0."""
    cats = {"A": [category(r) for r in a_rows], "B": [category(r) for r in b_rows]}
    samples = {(role, b): [] for role in ("A", "B") for b in ("lower", "upper")}
    empty_draws = 0
    for idx in indices:
        selected = [i for i in idx if mask[i]]
        empty_draws += not selected
        for role in ("A", "B"):
            c = [cats[role][i] for i in selected]
            e = sum(x != "N" for x in c)
            if not e:
                samples[(role, "lower")].append(None)
                samples[(role, "upper")].append(None)
                continue
            u, k = c.count("U"), c.count("K")
            samples[(role, "lower")].append(Fraction(u, e))
            samples[(role, "upper")].append(Fraction(u + k, e))
    lo, hi = ranks

    def interval(values):
        if len(values) != DRAWS:
            fail("interval", "a registered draw was lost")
        if any(v is None for v in values):
            return {"status": "UNDEFINED", "interval": None, "draw_count": DRAWS}
        ordered = sorted(values)
        return {"status": "DEFINED", "interval": [fx(ordered[lo - 1]), fx(ordered[hi - 1])], "draw_count": DRAWS}

    out = {"label": CONDITIONAL_LABEL, "used_for_verdict": False, "ranks": [lo, hi]}
    for role in ("A", "B"):
        out[role] = {"interval_unknown_not_breach": interval(samples[(role, "lower")]),
                     "interval_unknown_as_breach": interval(samples[(role, "upper")]),
                     "undefined_draws": sum(v is None for v in samples[(role, "lower")])}
    return out, empty_draws


def population_policy(rows, mask):
    subset = [r for r, keep in zip(rows, mask) if keep]
    if not subset:
        return {"status": "EMPTY", "date_count": 0}
    metrics, (s, u, k) = _metrics(subset)
    e = s + u + k
    return {"status": "ASSESSABLE", "date_count": len(subset), "entered_dates": e, "safe_entries": s,
            "unsafe_entries": u, "unknown_entries": k, **metrics,
            "conditional_breach_status": "DEFINED" if e else "UNDEFINED",
            "entry_clock_counts": {c: sum(r["decision"][0] == "ENTER" and r["decision"][1] == c for r in subset) for c in CLOCKS}}


# ------------------------------------------------------------------ verification
class Context:
    def __init__(self, result, variants, consts, inventory, outcomes, inputs):
        self.result, self.variants, self.consts, self.inventory = result, variants, consts, inventory
        self.outcomes, self.inputs = outcomes, inputs
        self.stream_tier, self.profile = "SYNTHETIC", "SYNTHETIC"  # verify_object sets the profile; direct unit use stays synthetic
        self.calendar = result["calendar"]
        self.performed: dict[str, int] = {}
        self.not_performed = [
            "policy decisions are not recomputed from predictor states (no P0-P4 re-implementation); "
            "Audit 001 probe A-POL is the retained evidence",
            "P4 descriptor values and predictor state taxonomy classification are not recomputed",
            "side-restricted V03/V06 decisions are not recomputed (only their identity, side constraint, "
            "outcomes and statistics)",
        ]

    def count(self, name: str, amount: int = 1) -> None:
        self.performed[name] = self.performed.get(name, 0) + amount


def _verify_identity(result, root, ctx_info, profile="SYNTHETIC"):
    prof = PROFILES[profile]
    if result.get("schema") != prof["schema"]:
        fail("identity", "wrong result schema")
    if result.get("data_tier") != prof["data_tier"]:
        fail("identity", f"result tier is not {prof['data_tier']}")
    core = recompute_core_hash(root)
    if result.get("protocol_core_hash") != core:
        fail("identity", "protocol core hash does not match the recomputed hash of the seven core documents")
    record_path = root / _CORE_REL / "registration_record.json"
    record = json.loads(record_path.read_bytes().decode("utf-8"))
    if record_path.read_bytes() != canon(record):
        fail("identity", "registration record is not canonical")
    if record.get("protocol_core_hash") != core:
        fail("identity", "registration record is bound to a different core")
    if result.get("registration_hash") != sha(canon(record)):
        fail("identity", "registration hash mismatch")
    if result.get("historical_access") is not prof["historical"] or result.get("historical_scoring") is not prof["historical"]:
        fail("identity", "historical access or scoring flags differ from the result profile")
    if prof["receipt_class"] and not re.fullmatch(r"[0-9a-f]{64}", str(result.get("scoring_receipt_identity_sha256", ""))):
        fail("identity", "historical result does not carry a scoring receipt identity")
    if result.get("tier_label") != prof["labels"][1]:
        fail("report", "result tier label differs from the registered tier label")
    if result.get("delay5") != "NOT_ASSESSABLE" or result.get("configuration_robustness") != "NOT_ASSESSABLE":
        fail("identity", "registered scope limitations were not preserved")
    pre = result.get("preflight", {})
    if pre.get("scoring_started") is not False or pre.get("outcome_fields_opened") is not False or \
            pre.get("result_artifacts_created") is not False:
        fail("identity", "preflight role boundary mismatch")
    guards = result.get("guard_statuses", {})
    for predictor, status in prof["guards"].items():
        cells = guards.get(predictor, {})
        if set(cells) != {f"{s}:H{h}" for s in SIDES for h in HORIZONS} or set(cells.values()) != {status}:
            fail("guard", f"{predictor} guard status differs from the registered documented status {status}")
    if result.get("guard_evidence", {}).get("synthetic_fixture_upgrade_permitted") is not False:  # holds for every tier
        fail("guard", "guard evidence permits a synthetic upgrade")
    if result.get("primary_result_label") != COMBINED_LABEL:
        fail("report", "primary result is not labelled as the combined effect")
    return core


def _verify_seal(ctx: Context, result):
    calendar = result.get("calendar")
    if (not isinstance(calendar, list) or not calendar or calendar != sorted(set(calendar)) or
            any(not re.fullmatch(r"\d{4}-\d\d-\d\d", d) for d in calendar)):
        fail("calendar", "calendar is not a nonempty ascending unique ISO date list")
    records = result.get("decision_records", [])
    expected = [(d, v) for d in calendar for v in ctx.variants]
    if [(r["day"], r["variant_id"]) for r in records] != expected:
        fail("membership", "sealed records are not exactly one per registered variant and date in order")
    if result.get("decision_record_count") != len(expected):
        fail("membership", "decision_record_count mismatch")
    body = {"schema": "IRACS-SEQDECISION-0.1-DECISION-SEAL-1", "phase": "DECISIONS_ONLY",
            "calendar": calendar, "protocol_core_hash": result["protocol_core_hash"],
            "registration_hash": result["registration_hash"], "records": records}
    if sha(canon(body)) != result.get("decision_seal_sha256"):
        fail("seal", "decision seal recomputation mismatch")
    ctx.count("decision_seal_recomputed")
    ctx.count("sealed_records_checked", len(records))
    seals = result.get("side_restricted_decision_seals", {})
    if set(seals) != {f"{v}:{s}" for v in ("V03", "V06") for s in SIDES} or \
            any(not re.fullmatch(r"[0-9a-f]{64}", str(x)) for x in seals.values()):
        fail("seal", "side-restricted decision seal identities are missing or malformed")
    return records


def independent_tiebreak(day: str, clock: str) -> str:
    """PRM-TIE: SHA-256 of 'IRACS-SEQDECISION-0.1|TIEBREAK|date|clock', last byte parity."""
    digest = hashlib.sha256(f"IRACS-SEQDECISION-0.1|TIEBREAK|{day}|{clock}".encode("utf-8")).digest()
    return "PCS" if digest[-1] % 2 == 0 else "CCS"


def _check_selection(r: dict, v: dict) -> None:
    """First-admissible, conflict and tie-break rules, read from the sealed trace only."""
    eligible = {}
    for t in r["trace"]:
        eligible.setdefault(t["clock"], []).append(t["side"] if t["admissible"] else None)
    clocks = [c for c in CLOCKS if c in eligible]
    waits = 0
    for clock in clocks:
        sides = [x for x in eligible[clock] if x]
        if r["action"] == "ENTER" and clock == r["clock"]:
            if len(sides) == 1 and r["side"] != sides[0]:
                fail("records", "entered a side other than the only admissible side")
            if len(sides) == 2:
                if v["conflict"] != "C2" or r["side"] != independent_tiebreak(r["day"], clock):
                    fail("records", "both sides admissible at entry without the registered C2 tie-break")
            if not sides or r["side"] not in sides:
                fail("records", "entry side is not admissible in the sealed trace")
            break
        if len(sides) == 1:
            fail("records", "a clock with exactly one admissible side was passed over (first-admissible)")
        if len(sides) == 2:
            if v["conflict"] == "C2":
                fail("records", "C2 variant waited on a conflict")
            waits += 1
    if r["conflict_waits"] != waits:
        fail("records", "conflict wait count differs from the sealed trace")
    if r["action"] == "NO_TRADE" and clocks != list(CLOCKS):
        fail("records", "a risk-based NO_TRADE did not evaluate every registered clock")


def _verify_records_structure(ctx: Context, records):
    by_variant = {}
    for r in records:
        v = ctx.variants[r["variant_id"]]
        by_variant.setdefault(v["id"], []).append(r)
        if r["action"] not in {"ENTER", "NO_TRADE", "NOT_EVALUABLE"}:
            fail("records", f"unregistered action {r['action']}")
        if r["action"] == "ENTER":
            if r["clock"] not in CLOCKS or r["side"] not in SIDES or r["entry_isd"] is None:
                fail("records", "entry without a registered clock, side and ISD")
            if v["family"] == "P0":
                fail("records", "P0 entered")
            if v["family"] == "P1" and r["clock"] != v["fixed_clock"]:
                fail("records", "P1 entered away from its fixed clock")
            if v["family"] not in {"P0", "P1"}:
                _check_selection(r, v)
        else:
            if r["clock"] is not None or r["side"] is not None or r["entry_isd"] is not None:
                fail("records", "a non-entry carries clock, side or ISD")
            if r["action"] == "NO_TRADE" and v["family"] not in {"P0", "P1"}:
                _check_selection(r, v)
        if v["conflict"] in {None, "C2"} and r["conflict_waits"] != 0:
            fail("records", "conflict waits recorded for a rule that never waits")
        if r["action"] == "NOT_EVALUABLE" and v["family"] not in {"P4U", "P4A"}:
            fail("records", "structural NOT_EVALUABLE outside the exact-quantile P4 variants")
        if "supported" not in r or type(r["supported"]) is not bool:
            fail("support", "sealed record lacks an outcome-free support flag")
    for vid, rows in by_variant.items():
        ne = sum(r["action"] == "NOT_EVALUABLE" for r in rows)
        if ne not in (0, len(rows)):
            fail("records", f"{vid} is NOT_EVALUABLE on some dates only (capability is bundle-level)")
    ctx.count("record_structure_checked", len(records))
    return by_variant


def _entry_geometry(inputs):
    """(day, clock, side) -> set of ISD strings over predictors with valid geometry."""
    table = {}
    for day, clock, side, model, causal, geometry, isd, *_ in inputs["rows"]:
        if geometry:
            table.setdefault((day, clock, side), set()).add(isd)
    return table


def _verify_inputs_crosschecks(ctx: Context, records):
    inputs = ctx.inputs
    if not inputs:
        ctx.not_performed.append("outcome-free inputs export not supplied: sealed support flags, entry ISD and "
                                 "P1 geometry rules were not cross-checked against inputs")
        return
    if inputs["calendar"] != ctx.calendar:
        fail("inputs", "inputs calendar differs from the result calendar")
    geometry = _entry_geometry(inputs)
    flags = {}
    for day, clock, side, model, causal, geo, _isd, *_ in inputs["rows"]:
        flags[(day, clock, side, model)] = (bool(causal), bool(geo))
    for r in records:
        v = ctx.variants[r["variant_id"]]
        day = r["day"]
        if v["family"] == "P0":
            expected = False
        elif v["family"] == "P1":
            expected = any(flags[(day, v["fixed_clock"], s, m)][1] for s in SIDES for m in ("R0", "REF", "RALL"))
        else:
            expected = any(flags[(day, c, s, v["predictor"])][0] and flags[(day, c, s, v["predictor"])][1]
                           for c in CLOCKS for s in SIDES)
        if r["supported"] is not expected:
            fail("support", f"sealed support flag differs from the inputs for {r['variant_id']} {day}")
        if r["action"] == "ENTER":
            isds = geometry.get((day, r["clock"], r["side"]), set())
            if len(isds) != 1 or exact(r["entry_isd"]) != exact(next(iter(isds))):
                fail("records", f"entry ISD does not match the input geometry: {r['variant_id']} {day}")
            if v["family"] == "P1":
                if not any(flags[(day, r["clock"], r["side"], m)][1] for m in ("R0", "REF", "RALL")):
                    fail("records", "P1 entered on an invalid geometry")
            elif not flags[(day, r["clock"], r["side"], v["predictor"])][1]:
                fail("records", "entry on a state with invalid geometry")
    ctx.count("support_flags_checked_against_inputs", len(records))


def _outcome_map(ctx: Context):
    if ctx.outcomes is None:
        return None
    return {(r["day"], r["clock"], r["side"]): r["horizons"] for r in ctx.outcomes["records"]}


def _verify_join(ctx: Context, records, by_variant):
    result = ctx.result
    outcome_map = _outcome_map(ctx)
    if outcome_map is None:
        ctx.not_performed.append("outcomes export not supplied: outcome labels were checked for internal "
                                 "consistency only, not recomputed")
    dr = result["date_results"]
    if set(dr) != set(ctx.variants):
        fail("join", "date_results variant set differs from the registered variants")
    rows = {}
    for vid, recs in by_variant.items():
        got = dr[vid]
        if [x["date"] for x in got] != ctx.calendar:
            fail("join", f"{vid} date results do not follow the registered calendar")
        for rec, row in zip(recs, got):
            if row["date"] != rec["day"] or row["decision"] != [rec["action"], rec["clock"], rec["side"]] or \
                    row["entry_isd"] != rec["entry_isd"] or row["reason"] != rec["reason"]:
                fail("join", f"date result differs from the sealed decision: {vid} {rec['day']}")
            category(row)
            if outcome_map is not None:
                expected = ("NOT_ENTERED" if rec["action"] != "ENTER" else
                            classify(rec["entry_isd"], outcome_map.get((rec["day"], rec["clock"], rec["side"])),
                                     ctx.consts["limits"]))
                if row["outcome"] != expected:
                    fail("join", f"outcome label differs from independent classification: {vid} {rec['day']}")
        rows[vid] = got
        ctx.count("date_results_joined", len(got))
    return rows


def _verify_support(ctx: Context, by_variant, rows):
    result = ctx.result
    flags_by_variant = {vid: [r["supported"] for r in recs] for vid, recs in by_variant.items()}
    masks = {}
    for pid, item in ctx.inventory["primary"].items():
        a, b = flags_by_variant[item["A"]], flags_by_variant[item["B"]]
        masks[pid] = {"SUPPORTED_A": a, "SUPPORTED_B": b, "COMMON_SUPPORT": [x and y for x, y in zip(a, b)]}
        flags = result["support_population_flags"][pid]
        if flags["dates"] != ctx.calendar or flags["supported_A"] != a or flags["supported_B"] != b or \
                flags["common_support"] != masks[pid]["COMMON_SUPPORT"]:
            fail("support", f"result support masks differ from masks derived from sealed flags: {pid}")
        counts = result["support_population_counts"][pid]
        if counts != {"supported_A": sum(a), "supported_B": sum(b),
                      "common_support": sum(masks[pid]["COMMON_SUPPORT"]), "full_calendar": len(ctx.calendar)}:
            fail("support", f"support population counts differ: {pid}")
        ctx.count("support_populations_recomputed", 3)
    if set(result["support_population_flags"]) != set(ctx.inventory["primary"]):
        fail("support", "support population inventory differs")
    return masks


def _metrics(rows):
    n = len(rows)
    cats = [category(r) for r in rows]
    e, s, u, k = (sum(c in codes for c in cats) for codes in ("SUK", "S", "U", "K"))
    out = {"coverage": fx(Fraction(e, n)), "sey": fx(Fraction(s, n)), "uey": fx(Fraction(u, n)),
           "unknown_yield": fx(Fraction(k, n)),
           "conditional_breach": fx(Fraction(u, e)) if e else None,
           "sey_bounds": [fx(Fraction(s, n)), fx(Fraction(s + k, n))],
           "uey_bounds": [fx(Fraction(u, n)), fx(Fraction(u + k, n))],
           "conditional_bounds": [fx(Fraction(u, e)), fx(Fraction(u + k, e))] if e else None}
    return out, (s, u, k)


def _verify_estimands(ctx: Context, by_variant, rows):
    result = ctx.result
    reported, clocks, taxonomy = result["date_level_estimands"], result["entry_clock_distribution"], \
        result["taxonomy_reason_counts"]
    ne_dates = {}
    for vid, recs in by_variant.items():
        ne = any(r["action"] == "NOT_EVALUABLE" for r in recs)
        ne_dates[vid] = [r["day"] for r in recs if r["action"] == "NOT_EVALUABLE"]
        if ne:
            blank = {"status": "NOT_EVALUABLE", "reason": "STRUCTURAL_NOT_EVALUABLE", "date_count": len(recs),
                     "coverage": None, "sey": None, "uey": None, "unknown_yield": None,
                     "conditional_breach": None, "sey_bounds": None, "uey_bounds": None,
                     "conditional_bounds": None}
            expected = {"status": "NOT_EVALUABLE", "reason": "STRUCTURAL_NOT_EVALUABLE", "adverse": blank,
                        "favourable": blank, "safe_entries": None, "unsafe_entries": None,
                        "unknown_entries": None, "date_count": len(recs)}
            expected_clock = {"status": "NOT_EVALUABLE", "reason": "STRUCTURAL_NOT_EVALUABLE", "counts": None}
        else:
            metrics, (s, u, k) = _metrics(rows[vid])
            expected = {"status": "ASSESSABLE", "adverse": metrics, "favourable": metrics,
                        "safe_entries": s, "unsafe_entries": u, "unknown_entries": k, "date_count": len(recs)}
            expected_clock = {"status": "ASSESSABLE", "counts": {
                c: sum(r["action"] == "ENTER" and r["clock"] == c for r in recs) for c in CLOCKS}}
        if reported[vid] != expected:
            fail("estimand", f"date-level estimand or bound differs for {vid}")
        if clocks[vid] != expected_clock:
            fail("estimand", f"entry-clock distribution differs for {vid}")
        counts = {}
        for r in recs:
            reason = r["reason"] or ("ENTER" if r["action"] == "ENTER" else r["action"])
            counts[reason] = counts.get(reason, 0) + 1
        if taxonomy[vid] != dict(sorted(counts.items())):
            fail("report", f"taxonomy reason counts differ for {vid}")
        ctx.count("estimand_groups_recomputed")
    if result["structurally_not_evaluable"] != ne_dates:
        fail("estimand", "structurally_not_evaluable differs from the sealed records")
    reporting = result["structural_not_evaluable_reporting"]
    expected_variants = {v: {"dates": d, "date_count": len(d), "reasons": {"EXACT_QUANTILE_UNAVAILABLE": len(d)}}
                         for v, d in ne_dates.items() if d}
    for vid, entry in expected_variants.items():
        recs = by_variant[vid]
        entry["reasons"] = {}
        for r in recs:
            entry["reasons"][r["reason"]] = entry["reasons"].get(r["reason"], 0) + 1
        entry["reasons"] = dict(sorted(entry["reasons"].items()))
    if reporting["variants"] != dict(sorted(expected_variants.items())) or reporting["treated_as_NO_TRADE"] is not False:
        fail("report", "structural NOT_EVALUABLE reporting differs from the sealed records")
    ne_variants = {v for v, d in ne_dates.items() if d}
    affected = sorted([pid for pid, spec in ctx.inventory["primary"].items() for _ in (0, 1)
                       if {spec["A"], spec["B"]} & ne_variants] +
                      [cid for cid, spec in ctx.inventory["secondary"].items()
                       if {spec["A"], spec["B"]} & ne_variants])
    if reporting["affected_comparison_ids"] != affected or set(reporting) != {
            "variants", "affected_comparison_ids", "treated_as_NO_TRADE"}:
        fail("report", "structural NOT_EVALUABLE affected-comparison list differs from the registered inventory")
    return ne_dates


def _verify_aggregates(ctx: Context, records, by_variant, ne_dates):
    result = ctx.result
    waits = {}
    for vid, recs in by_variant.items():
        v = ctx.variants[vid]
        hist = {}
        for r in recs:
            hist[str(r["conflict_waits"])] = hist.get(str(r["conflict_waits"]), 0) + 1
        w = [r["conflict_waits"] for r in recs]
        waits[vid] = {"conflict_rule": v["conflict"], "dates": len(recs), "total_waits": sum(w),
                      "dates_with_wait": sum(x > 0 for x in w),
                      "entered_after_wait": sum(r["conflict_waits"] > 0 and r["action"] == "ENTER" for r in recs),
                      "no_entry_after_wait": sum(r["conflict_waits"] > 0 and r["action"] != "ENTER" for r in recs),
                      "wait_count_histogram": dict(sorted(hist.items()))}
    if result["c1_conflict_wait_aggregates"] != waits:
        fail("report", "C1 conflict-wait aggregates differ from the sealed records")
    diagnostics = {}
    for vid, recs in by_variant.items():
        v = ctx.variants[vid]
        if v["family"] not in {"P4U", "P4A", "P4N"}:
            continue
        by_kind = {}
        for kind in ("U", "A", "N"):
            rows_seen = admissible = 0
            status, reason = {}, {}
            attribution, pairs, adr = {}, {}, {}
            classes, continuity = {}, []
            for r in recs:
                for item in r["evolution"]:
                    if item.get("diagnostic_kind") != kind:
                        continue
                    rows_seen += 1
                    status[str(item.get("status"))] = status.get(str(item.get("status")), 0) + 1
                    if item.get("reason"):
                        reason[item["reason"]] = reason.get(item["reason"], 0) + 1
                    admissible += bool(item.get("admissible"))
                    if kind == "N" and item.get("pathChangeClass"):
                        classes[item["pathChangeClass"]] = classes.get(item["pathChangeClass"], 0) + 1
                        continuity.append({"date": r["day"], "clock": item["clock"], "side": item["side"],
                                           "fraction": item.get("continuity"), "overlap": item.get("overlap")})
                    for h, vals in item.get("horizons", {}).items():
                        for table, key in ((attribution, vals["attribution"]),
                                           (pairs, f"sQ={vals['sQ']},sG={vals['sG']}"),
                                           (adr, f"sA={vals['sA']}")):
                            bucket = table.setdefault(str(h), {})
                            bucket[key] = bucket.get(key, 0) + 1
            summary = {"rows": rows_seen, "status_counts": dict(sorted(status.items())),
                       "reason_counts": dict(sorted(reason.items())), "admissible_rows": admissible}
            if kind == "N":
                summary.update({"nslr_path_change_class_counts": dict(sorted(classes.items())),
                                "nslr_continuity": continuity})
            else:
                summary.update({
                    "horizon_sign_attribution_counts": {h: dict(sorted(b.items())) for h, b in sorted(attribution.items())},
                    "forecast_geometry_sign_pair_counts": {h: dict(sorted(b.items())) for h, b in sorted(pairs.items())},
                    "adr_sign_counts": {h: dict(sorted(b.items())) for h, b in sorted(adr.items())}})
            by_kind[kind] = summary
        recoveries = [{"date": r["day"], "clock": t["clock"], "side": t["side"]}
                      for r in recs for t in r["trace"] if t.get("recovery")]
        ne = len(ne_dates[vid])
        diagnostics[vid] = {"family": v["family"], "status": "NOT_EVALUABLE" if recs and ne == len(recs) else "EVALUATED",
                            "dates": len(recs), "not_evaluable_dates": ne, "by_kind": by_kind,
                            "recovery_events": recoveries, "recovery_event_count": len(recoveries),
                            "full_path_identities_in_decision_records": True}
    if result["evolution_diagnostics"] != diagnostics:
        fail("report", "P4 diagnostic summaries differ from the sealed evolution rows")
    ctx.count("p4_diagnostic_summaries_recomputed", len(diagnostics))
    ctx.count("c1_wait_aggregates_recomputed", len(waits))


def _verify_availability(ctx: Context, masks, by_variant, rows):
    result = ctx.result
    n = len(ctx.calendar)
    for pid, item in ctx.inventory["primary"].items():
        a_mask, b_mask = masks[pid]["SUPPORTED_A"], masks[pid]["SUPPORTED_B"]
        groups = {"A_UNSUPPORTED": [not x for x in a_mask], "B_UNSUPPORTED": [not x for x in b_mask],
                  "COMMON_SUPPORT": masks[pid]["COMMON_SUPPORT"]}
        expected = {}
        for name, mask in groups.items():
            metrics_by_variant = {}
            for vid in (item["A"], item["B"]):
                subset = [r for r, keep in zip(rows[vid], mask) if keep]
                recs = [r for r, keep in zip(by_variant[vid], mask) if keep]
                if not subset:
                    metrics_by_variant[vid] = {"status": "EMPTY", "reason": None, "date_count": 0, "coverage": None,
                                               "sey": None, "uey": None, "unknown_yield": None,
                                               "conditional_breach": None}
                elif any(r["action"] == "NOT_EVALUABLE" for r in recs):
                    metrics_by_variant[vid] = {"status": "NOT_EVALUABLE", "reason": "STRUCTURAL_NOT_EVALUABLE",
                                               "date_count": len(subset), "coverage": None, "sey": None,
                                               "uey": None, "unknown_yield": None, "conditional_breach": None}
                else:
                    m, _ = _metrics(subset)
                    metrics_by_variant[vid] = {"status": "ASSESSABLE", "reason": None, "date_count": len(subset),
                                               **{k: m[k] for k in ("coverage", "sey", "uey", "unknown_yield",
                                                                   "conditional_breach")}}
            expected[name] = {"count": sum(mask), "share": fx(Fraction(sum(mask), n)),
                              "outcome_free_mask": True, "policy_metrics": metrics_by_variant}
        if result["availability_decomposition"][pid] != expected:
            fail("availability", f"availability decomposition differs: {pid}")
        ctx.count("availability_decompositions_recomputed")


# ---- comparison recomputation -------------------------------------------------------
def stream_payload(core: str, comparison_id: str, population_id: str, calendar, block: int, tier: str = "SYNTHETIC"):
    return {"family": "IRACS-SEQDECISION-0.1", "protocol_core_hash": core, "tier": tier,
            "comparison_id": comparison_id, "population_id": population_id,
            "calendar_hash": sha(("\n".join(calendar) + "\n").encode("utf-8")),
            "block_length": block, "n_draws": DRAWS, "method_id": "IRACS-JDMB-1"}


def floor_failures(a_rows, b_rows, a_var, b_var, ctx, guard_ok):
    c = ctx.consts
    n = len(a_rows)
    cats_a, cats_b = [category(r) for r in a_rows], [category(r) for r in b_rows]
    failures = []
    if Fraction(sum(x != "N" for x in cats_a), n) < c["coverage"]:
        failures.append("INSUFFICIENT_SUPPORT")
    if b_var["family"] not in {"P0", "P1"} and Fraction(sum(x != "N" for x in cats_b), n) < c["coverage"]:
        failures.append("INSUFFICIENT_SUPPORT")
    if sum(x["decision"] != y["decision"] for x, y in zip(a_rows, b_rows)) < c["decision_discordant"]:
        failures.append("INSUFFICIENT_SUPPORT")
    if sum(x != y for x, y in zip(cats_a, cats_b)) < c["outcome_discordant"]:
        failures.append("INSUFFICIENT_SUPPORT")
    if sum(x == "S" for x in cats_a) < c["safe_entries"]:
        failures.append("INSUFFICIENT_SUPPORT")
    for cats in (cats_a, cats_b):
        entered = sum(x != "N" for x in cats)
        if not entered or Fraction(sum(x == "K" for x in cats), entered) > c["unknown_share"]:
            failures.append("UNKNOWN_OUTCOME_SENSITIVITY")
            break
    if not guard_ok:
        failures.append("GUARD")
    return failures


def guard_ok_for(a_var, b_var, guards):
    for v in (a_var, b_var):
        if v["predictor"] is None:
            continue
        key = "REF-ALL" if v["predictor"] == "RALL" else v["predictor"]
        cells = guards.get(key, {})
        if len(cells) < 8 or any(cells.get(f"{s}:H{h}") != "ADEQUATE" for s in SIDES for h in HORIZONS):
            return False
    return True


def decide_verdict(kind, iv, fav_pass, failures, c):
    if failures:
        return "INCONCLUSIVE", failures[0]
    if any(iv[s]["status"] != "DEFINED" for s in STATS):
        return "INCONCLUSIVE", "DEGENERATE"
    lo = lambda s: exact(iv[s]["interval"][0])  # noqa: E731
    hi = lambda s: exact(iv[s]["interval"][1])  # noqa: E731
    if kind == "I":
        passed = lo("sey_adverse") > c["type_i_gain"] and hi("uey_adverse") <= c["type_i_unsafe"]
        failed = hi("sey_favourable") < c["type_i_gain"] or lo("uey_favourable") > c["type_i_unsafe"]
        fav_ok = fav_pass["sey"][0] > c["type_i_gain"] and fav_pass["uey"][1] <= c["type_i_unsafe"]
    else:
        passed = hi("uey_adverse") <= c["type_f_reduction"] and lo("sey_adverse") >= -c["type_f_max_loss"]
        failed = lo("uey_favourable") > c["type_f_reduction"] or hi("sey_favourable") < -c["type_f_max_loss"]
        fav_ok = fav_pass["uey"][1] <= c["type_f_reduction"] and fav_pass["sey"][0] >= -c["type_f_max_loss"]
    if passed and failed:
        fail("verdict", "PASS and FAIL hold together")
    if passed:
        return "PASS", None
    if failed:
        return "FAIL", None
    return "INCONCLUSIVE", "UNKNOWN_OUTCOME_SENSITIVITY" if fav_ok else "PRECISION"


def recompute_comparison(ctx: Context, comparison_id: str, spec: dict, population_id: str, block: int,
                         a_rows, b_rows, mask, side_rows=None, stream_override=None):
    """Return the expected result block for one comparison, or a NOT_EVALUABLE block."""
    core = ctx.result["protocol_core_hash"]
    calendar = ctx.calendar
    payload = stream_payload(core, comparison_id, population_id, calendar, block, ctx.stream_tier)
    sid = sha(canon(payload))
    primary = comparison_id.startswith("PCMP")
    out = {"comparison_id": comparison_id, "A": spec["A"], "B": spec["B"], "type": spec["type"],
           "population_id": population_id, "stream_id": sid, "stream_payload": payload,
           "label": "PRIMARY" if primary else "SECONDARY"}
    prefix, line = PROFILES[ctx.profile]["labels"]
    sensitivity = population_id == "FULL_BLOCK10_SENSITIVITY"
    out["tier_label"] = line
    if sensitivity:
        out["role"] = BLOCK10_ROLE

    def verdict_label(verdict):
        return f"{prefix} SENSITIVITY ONLY {verdict}" if sensitivity else f"{prefix} {verdict}"
    source_id = sid
    if comparison_id.startswith("SCMP11-"):
        src_comparison = "PCMP5" if spec["A"] == "V03" else "SCMP2"
        source_id = sha(canon(stream_payload(core, src_comparison, "FULL", calendar, block, ctx.stream_tier)))
    out["index_sequence_source_stream_id"] = source_id
    a_var, b_var = ctx.variants[spec["A"]], ctx.variants[spec["B"]]
    if any(r["decision"][0] == "NOT_EVALUABLE" for r in (*a_rows, *b_rows)):
        out.update({"status": "NOT_EVALUABLE", "reason": "STRUCTURAL_NOT_EVALUABLE",
                    "draw_count": 0, "index_sequence_sha256": None})
        if primary:
            out.update({"verdict": "NOT_EVALUABLE", "verdict_label": verdict_label("NOT_EVALUABLE"), "result_label": COMBINED_LABEL})
        return out, False
    vectors = difference_vectors(a_rows, b_rows)
    indices = reference_indices(source_id, len(calendar), block)
    out["index_sequence_sha256"] = sha(canon([list(map(int, row)) for row in indices]))
    c = ctx.consts
    pass_ranks = rank_pair(1, 100)
    fail_ranks = rank_pair(1, 200)
    sec_ranks = rank_pair(1, 40)
    if (pass_ranks != c["registered_ranks"]["1/100"] or fail_ranks != c["registered_ranks"]["1/200"] or
            sec_ranks != c["registered_ranks"]["0.025"]):
        fail("ranks", "computed order-statistic ranks differ from the registered rank table")
    if primary:
        ranks = {"sey_adverse": pass_ranks, "uey_adverse": pass_ranks,
                 "sey_favourable": fail_ranks, "uey_favourable": fail_ranks}
    else:
        ranks = {s: sec_ranks for s in STATS}
    intervals = draw_intervals(vectors, mask, indices, ranks)
    points = point_estimates(vectors, mask)
    diagnostic, empty_draws = conditional_diagnostic(a_rows, b_rows, mask, indices, sec_ranks)
    out.update({"population_report": {"date_count": sum(mask), "A": population_policy(a_rows, mask), "B": population_policy(b_rows, mask)},
                "conditional_breach_diagnostic": diagnostic, "undefined_population_draws": empty_draws})
    ctx.count("conditional_diagnostics_recomputed")
    out.update({"point_estimates": points, "intervals": intervals, "draw_count": DRAWS,
                "decision_discordant_dates": sum(k and x["decision"] != y["decision"]
                                                  for k, x, y in zip(mask, a_rows, b_rows)),
                "outcome_discordant_dates": sum(k and category(x) != category(y)
                                                 for k, x, y in zip(mask, a_rows, b_rows))})
    guard_ok = guard_ok_for(a_var, b_var, ctx.result["guard_statuses"])
    degenerate = any(v["status"] == "UNDEFINED" for v in intervals.values())
    if not primary:
        side_floor = (population_id.startswith("SIDE_") and
                      (sum(category(r) != "N" for r in a_rows) < c["side_entries"] or
                       sum(category(r) != "N" for r in b_rows) < c["side_entries"]))
        failures = [name for bad, name in ((not guard_ok, "GUARD"), (degenerate, "DEGENERATE"),
                                           (side_floor, "INSUFFICIENT_SUPPORT")) if bad]
        out.update({"status": "INCONCLUSIVE" if failures else "ASSESSABLE",
                    "reason": failures[0] if failures else None, "all_failures": failures})
        return out, True
    failures = floor_failures(a_rows, b_rows, a_var, b_var, ctx, guard_ok)
    if degenerate:
        failures.append("DEGENERATE")
    fav_pass = None
    if not degenerate:
        fav_pass = {}
        for s in ("sey_favourable", "uey_favourable"):
            fav_pass[s[:3]] = None
        # PASS-tail (1/100) favourable intervals decide the INCONCLUSIVE reason label.
        pass_iv = draw_intervals(vectors, mask, indices, {s: pass_ranks for s in STATS})
        fav_pass = {"sey": [exact(x) for x in pass_iv["sey_favourable"]["interval"]],
                    "uey": [exact(x) for x in pass_iv["uey_favourable"]["interval"]]}
    verdict, reason = decide_verdict(spec["type"], intervals, fav_pass, failures, c)
    out.update({"verdict": verdict, "reason": reason, "all_failures": failures, "verdict_label": verdict_label(verdict),
                "result_label": COMBINED_LABEL})
    return out, True


def _compare(expected: dict, actual: dict, comparison_id: str):
    for key, value in expected.items():
        if key not in actual:
            fail("comparison", f"{comparison_id}: result lacks field {key}")
        if actual[key] != value:
            stage = {"stream_id": "stream", "stream_payload": "stream", "index_sequence_source_stream_id": "stream",
                     "index_sequence_sha256": "indices", "intervals": "interval", "point_estimates": "point",
                     "verdict": "verdict", "reason": "verdict", "all_failures": "floors", "status": "verdict",
                     "type": "inventory", "A": "inventory", "B": "inventory", "population_id": "inventory",
                     "label": "inventory", "result_label": "report",
                     "decision_discordant_dates": "floors", "outcome_discordant_dates": "floors"}.get(key, "comparison")
            fail(stage, f"{comparison_id}: {key} differs from independent recomputation")
    extra = set(actual) - set(expected) - {"block10_sensitivity"}
    if extra:
        fail("comparison", f"{comparison_id}: unexpected result fields {sorted(extra)}")


def _verify_comparisons(ctx: Context, rows, masks, only):
    result = ctx.result
    inventory = ctx.inventory
    primary_expected = set(inventory["primary"])
    if set(result["primary_comparisons"]) != primary_expected or set(result["primary_block10_sensitivity"]) != primary_expected:
        fail("inventory", "primary comparison inventory differs from the registered table")
    if set(result["secondary_comparisons"]) != set(inventory["secondary"]):
        extra = sorted(set(result["secondary_comparisons"]) ^ set(inventory["secondary"]))
        fail("inventory", f"secondary comparison inventory differs from the registered table: {extra[:6]}")
    ctx.count("comparison_inventory_checked", len(primary_expected) * 2 + len(inventory["secondary"]))
    n = len(ctx.calendar)
    all_true = [True] * n
    verdicts = {}
    recomputed = not_evaluable = 0
    plans = []
    for pid, spec in inventory["primary"].items():
        plans.append((result["primary_comparisons"][pid], pid, spec, "FULL", 5, all_true, rows[spec["A"]], rows[spec["B"]]))
        plans.append((result["primary_block10_sensitivity"][pid], pid, spec, "FULL_BLOCK10_SENSITIVITY", 10,
                      all_true, rows[spec["A"]], rows[spec["B"]]))
    for cid, spec in inventory["secondary"].items():
        pop = spec["population_id"]
        if pop == "FULL":
            mask, a_rows, b_rows = all_true, rows[spec["A"]], rows[spec["B"]]
        elif pop.startswith("SIDE_"):
            side = pop.split("_", 1)[1]
            side_rows = result["side_restricted_date_results"][f"{spec['A']}:{side}"]
            mask, a_rows, b_rows = all_true, side_rows[spec["A"]], side_rows[spec["B"]]
        elif pop.startswith("MONTH_"):
            month = pop.split("_", 1)[1]
            mask, a_rows, b_rows = [d[5:7] == month for d in ctx.calendar], rows[spec["A"]], rows[spec["B"]]
        else:
            source = cid.split("-")[1]
            mask, a_rows, b_rows = masks[source][pop], rows[spec["A"]], rows[spec["B"]]
        plans.append((result["secondary_comparisons"][cid], cid, spec, pop, 5, mask, a_rows, b_rows))
    receipt_registry = getattr(ctx, "registry_streams", None) or (
        (ctx.receipt or {}).get("stream_registry") if getattr(ctx, "receipt", None) else None)
    for actual, cid, spec, pop, block, mask, a_rows, b_rows in plans:
        if only is not None and cid not in only:
            continue
        if cid.startswith("SCMP11-"):
            _verify_side_rows(ctx, spec, pop, a_rows, b_rows)
        expected, estimable = recompute_comparison(ctx, cid, spec, pop, block, a_rows, b_rows, mask)
        _compare(expected, actual, cid)
        if receipt_registry is not None:
            key = f"{cid}|{pop}|{block}|{DRAWS}"
            if receipt_registry.get(key) != expected["stream_id"]:
                fail("stream", f"receipt stream registry differs for {key}")
            ctx.count("receipt_stream_ids_checked")
        ctx.count("stream_ids_recomputed")
        if estimable:
            recomputed += 1
            ctx.count("bootstrap_comparisons_recomputed")
            ctx.count("bootstrap_draws_recomputed", DRAWS)
            if cid.startswith("PCMP"):
                verdicts[(cid, pop)] = expected["verdict"]
        else:
            not_evaluable += 1
            ctx.count("not_evaluable_comparisons_confirmed")
            if cid.startswith("PCMP"):
                verdicts[(cid, pop)] = "NOT_EVALUABLE"
    if only is None:
        for pid in primary_expected:
            flag = "BLOCK_SENSITIVE" if verdicts[(pid, "FULL")] != verdicts[(pid, "FULL_BLOCK10_SENSITIVITY")] \
                else "NOT_BLOCK_SENSITIVE"
            if result["primary_comparisons"][pid].get("block10_sensitivity") != flag:
                fail("verdict", f"block-10 sensitivity flag differs: {pid}")
            ctx.count("block10_flags_recomputed")
    return {"estimable": recomputed, "not_evaluable": not_evaluable,
            "primary_verdicts": {f"{k[0]}:{k[1]}": v for k, v in sorted(verdicts.items())}}


def _verify_side_rows(ctx: Context, spec, population_id, a_rows, b_rows):
    side = population_id.split("_", 1)[1]
    outcome_map = _outcome_map(ctx)
    geometry = ctx.inputs and {(d, c, s, m): bool(g) for d, c, s, m, _ca, g, *_ in ctx.inputs["rows"]}
    for label, rows, variant in (("A", a_rows, spec["A"]), ("B", b_rows, spec["B"])):
        if [r["date"] for r in rows] != ctx.calendar:
            fail("join", f"side-restricted rows do not follow the calendar: {variant}/{side}")
        for r in rows:
            category(r)
            action, clock, row_side = r["decision"]
            if action == "ENTER" and row_side != side:
                fail("join", f"side-restricted row entered on the other side: {variant}/{side} {r['date']}")
            if outcome_map is not None:
                expected = ("NOT_ENTERED" if action != "ENTER" else
                            classify(r["entry_isd"], outcome_map.get((r["date"], clock, row_side)), ctx.consts["limits"]))
                if r["outcome"] != expected:
                    fail("join", f"side-restricted outcome differs from independent classification: {r['date']}")
            if geometry and variant == "V01":
                valid = any(geometry[(r["date"], "10:00", side, m)] for m in ("R0", "REF", "RALL"))
                if (action == "ENTER") != valid or (valid and clock != "10:00"):
                    fail("join", f"side-restricted P1 row differs from the geometry rule: {r['date']}")


def _verify_hindsight(ctx: Context, by_variant, rows):
    hind = ctx.result["non_executable_hindsight_diagnostic"]
    if hind.get("label") != "NON-EXECUTABLE" or hind.get("used_for_policy_or_verdict") is not False:
        fail("hindsight", "hindsight diagnostic boundary mismatch")
    prof = PROFILES[ctx.profile]
    if hind.get("description") != prof["hindsight"] or hind.get("tier_label") != prof["labels"][1]:
        fail("hindsight", "hindsight diagnostic is not labelled for the result tier")
    outcome_map = _outcome_map(ctx)
    if ctx.inputs is None or outcome_map is None:
        ctx.not_performed.append("hindsight content not recomputed (needs the inputs and outcomes exports)")
        return
    geometry = _entry_geometry(ctx.inputs)
    per_variant, summary = {}, {}
    for vid, recs in by_variant.items():
        missed = []
        for rec in recs:
            if rec["action"] != "NO_TRADE":
                continue
            safe = []
            for clock in CLOCKS:
                for side in SIDES:
                    isds = geometry.get((rec["day"], clock, side))
                    if not isds:
                        continue
                    if len(isds) != 1:
                        fail("hindsight", "predictor geometries disagree on ISD")
                    label = classify(next(iter(isds)), outcome_map.get((rec["day"], clock, side)), ctx.consts["limits"])
                    if label == "SAFE":
                        safe.append(clock)
            missed.append({"date": rec["day"], "safe_geometry_candidates": len(safe),
                           "earliest_safe_clock": safe[0] if safe else None})
        per_variant[vid] = missed
        summary[vid] = {"no_trade_dates": len(missed),
                        "dates_with_safe_geometry_candidate": sum(m["safe_geometry_candidates"] > 0 for m in missed),
                        "total_safe_geometry_candidates": sum(m["safe_geometry_candidates"] for m in missed)}
    if hind["by_variant"] != per_variant or hind["summary_by_variant"] != summary:
        fail("hindsight", "hindsight diagnostic content differs from independent recomputation")
    ctx.count("hindsight_variants_recomputed", len(per_variant))


def _verify_until_1545(ctx: Context, by_variant):
    """UNTIL_1545 is diagnostic only: recomputed from the outcomes export's separate ``until_1545`` cells, never from gate cells."""
    d = ctx.result.get("until_1545_diagnostic", {})
    if d.get("label") != UNTIL_1545_LABEL or d.get("used_for_gates_labels_or_verdicts") is not False:
        fail("until_1545", "fifth-horizon diagnostic boundary mismatch")
    supplied = ctx.outcomes is not None and any("until_1545" in r for r in ctx.outcomes["records"])
    if not supplied:
        if PROFILES[ctx.profile]["complete_required"]:
            fail("until_1545", "the production profile requires the fifth-horizon diagnostic cells")
        if d != {"label": UNTIL_1545_LABEL, "used_for_gates_labels_or_verdicts": False, "status": "NOT_SUPPLIED"}:
            fail("until_1545", "fifth-horizon diagnostic reported without supplied cells")
        return
    cells = {(r["day"], r["clock"], r["side"]): r["until_1545"] for r in ctx.outcomes["records"] if "until_1545" in r}
    expected = {}
    for vid, recs in sorted(by_variant.items()):
        counts = {}
        entered = 0
        for rec in recs:
            if rec["action"] != "ENTER":
                continue
            entered += 1
            cell = cells.get((rec["day"], rec["clock"], rec["side"]))
            key = cell["state"] if cell is not None else "ABSENT"
            counts[key] = counts.get(key, 0) + 1
        expected[vid] = {"entered_dates": entered, "state_counts": dict(sorted(counts.items()))}
    if d != {"label": UNTIL_1545_LABEL, "used_for_gates_labels_or_verdicts": False, "status": "REPORTED", "by_variant": expected}:
        fail("until_1545", "fifth-horizon diagnostic differs from independent recomputation")
    ctx.count("until_1545_variants_recomputed", len(expected))


def _verify_production_bindings(ctx: Context, core: str, receipt, registry, projection_bytes, sealed_bytes):
    """Receipt-bearing profiles: identities come from the supplied artifacts, recomputed here, never from the result."""
    prof, result = PROFILES[ctx.profile], ctx.result
    if receipt.get("class") != prof["receipt_class"]:
        fail("receipt", "receipt class does not belong to this profile")
    identity = sha(canon({k: v for k, v in receipt.items() if k != "receipt_identity_sha256"}))
    if receipt.get("receipt_identity_sha256") != identity or result.get("scoring_receipt_identity_sha256") != identity:
        fail("receipt", "receipt identity does not recompute or differs from the result")
    bindings = receipt.get("bindings", {})
    if result.get("run_id") != receipt.get("run_id") or result.get("receipt_bindings") != bindings:
        fail("receipt", "run id or receipt bindings in the result differ from the receipt")
    if bindings.get("protocol_core_hash") != core or bindings.get("calendar_hash") != sha(("\n".join(ctx.calendar) + "\n").encode("utf-8")):
        fail("receipt", "receipt core or calendar binding differs from the recomputed identity")
    if sha(canon(registry)) != bindings.get("stream_registry_hash"):
        fail("stream", "supplied stream registry is not the one the receipt binds")
    ctx.registry_streams = registry["streams"]
    if sha(projection_bytes) != bindings.get("guard_projection_sha256") or \
            result.get("guard_evidence", {}).get("projection", {}).get("sha256") != bindings.get("guard_projection_sha256"):
        fail("guard", "guard projection identity differs from the receipt binding")
    projection = json.loads(projection_bytes.decode("utf-8"))
    if set(projection.get("models", {})) != set(prof["guards"]) or projection.get("required_cells") != list(GUARD_CELLS):
        fail("guard", "guard projection does not have exactly the three registered models and eight cells")
    statuses = {}
    for model, entry in projection["models"].items():
        if set(entry.get("cells", {})) != set(GUARD_CELLS):
            fail("guard", f"guard projection cells for {model} are not exactly the eight side x horizon cells")
        statuses[model] = {cell.replace("_", ":"): status for cell, status in entry["cells"].items()}
    if result.get("guard_statuses") != statuses:
        fail("guard", "result guard statuses differ from the bound projection")
    if sha(sealed_bytes) != bindings.get("census_decision_seal_sha256"):
        fail("seal", "sealed decision file does not have the bound identity")
    sealed = json.loads(sealed_bytes.decode("utf-8"))
    # Translation between schemas: the census sealed record and the scoring decision record are both decision_record_dict
    # outputs (identity mapping on every field); the census file is compared after ordering by (day, variant).
    if sealed.get("calendar") != ctx.calendar or \
            sorted(sealed["records"], key=lambda r: (r["day"], r["variant_id"])) != result["decision_records"]:
        fail("seal", "scoring decision records do not reproduce the authenticated sealed census decisions")
    ctx.count("sealed_census_decisions_compared", len(sealed["records"]))
    ctx.count("production_bindings_recomputed")


def _verify_taxonomy_state_counts(ctx: Context):
    if not ctx.inputs or "taxonomy" not in ctx.inputs["columns"]:
        ctx.not_performed.append("taxonomy state counts not recomputed (inputs export lacks the taxonomy column)")
        return
    column = ctx.inputs["columns"].index("taxonomy")
    by_predictor = {}
    for row in ctx.inputs["rows"]:
        bucket = by_predictor.setdefault(row[3], {})
        bucket[row[column]] = bucket.get(row[column], 0) + 1
    total = {}
    for bucket in by_predictor.values():
        for k, v in bucket.items():
            total[k] = total.get(k, 0) + v
    expected = {"by_predictor": {p: dict(sorted(b.items())) for p, b in sorted(by_predictor.items())},
                "total": dict(sorted(total.items()))}
    if ctx.result["taxonomy_state_counts"] != expected:
        fail("report", "taxonomy state counts differ from the inputs export")
    ctx.count("taxonomy_state_count_groups_recomputed", len(by_predictor))


def verify_object(result: dict, *, outcomes: dict | None = None, inputs: dict | None = None,
                  receipt: dict | None = None, only_comparisons=None, skip_bootstrap: bool = False,
                  root: Path = ROOT, profile: str = "SYNTHETIC", registry: dict | None = None,
                  projection_bytes: bytes | None = None, sealed_decisions_bytes: bytes | None = None) -> dict:
    """Verify one parsed result; raises ``VerificationError`` on the first failed check."""
    global _CORE_REL
    previous, _CORE_REL = _CORE_REL, PROFILES[profile]["core_rel"]
    try:
        return _verify_object(result, outcomes, inputs, receipt, only_comparisons, skip_bootstrap, root, profile,
                              registry, projection_bytes, sealed_decisions_bytes)
    finally:
        _CORE_REL = previous


def _verify_object(result, outcomes, inputs, receipt, only_comparisons, skip_bootstrap, root, profile,
                   registry=None, projection_bytes=None, sealed_decisions_bytes=None) -> dict:
    if PROFILES[profile]["complete_required"]:
        missing = [name for name, value in (("outcomes", outcomes), ("inputs", inputs), ("receipt", receipt), ("registry", registry),
                                            ("projection", projection_bytes), ("sealed decisions", sealed_decisions_bytes))
                   if value is None]
        if missing or only_comparisons is not None or skip_bootstrap:
            fail("profile", f"the {profile} profile requires every check (missing: {missing}; "
                            f"limited: {only_comparisons is not None or skip_bootstrap})")
    core = _verify_identity(result, root, None, profile)
    variants = parse_variants(root)
    consts = parse_constants(root)
    calendar = result.get("calendar")
    if not isinstance(calendar, list) or not calendar:
        fail("calendar", "missing calendar")
    inventory = parse_comparison_inventory(variants, calendar, root)
    ctx = Context(result, variants, consts, inventory, outcomes, inputs)
    ctx.receipt = receipt
    ctx.stream_tier = PROFILES[profile]["stream_tier"]
    ctx.profile = profile
    if receipt is None:
        ctx.not_performed.append("receipt not supplied: stream registry was not compared with a receipt")
    ctx.count("core_hash_recomputed")
    records = _verify_seal(ctx, result)
    if PROFILES[profile]["receipt_class"]:
        _verify_production_bindings(ctx, core, receipt, registry, projection_bytes, sealed_decisions_bytes)
    by_variant = _verify_records_structure(ctx, records)
    _verify_inputs_crosschecks(ctx, records)
    rows = _verify_join(ctx, records, by_variant)
    masks = _verify_support(ctx, by_variant, rows)
    ne_dates = _verify_estimands(ctx, by_variant, rows)
    _verify_aggregates(ctx, records, by_variant, ne_dates)
    _verify_availability(ctx, masks, by_variant, rows)
    _verify_hindsight(ctx, by_variant, rows)
    _verify_until_1545(ctx, by_variant)
    _verify_taxonomy_state_counts(ctx)
    if skip_bootstrap:
        ctx.not_performed.append("bootstrap comparisons skipped by request")
        comparison_summary = {"estimable": 0, "not_evaluable": 0, "primary_verdicts": {}}
        # inventory identity is still checked by the first part of the comparison stage
        if set(result["primary_comparisons"]) != set(inventory["primary"]) or \
                set(result["secondary_comparisons"]) != set(inventory["secondary"]):
            fail("inventory", "comparison inventory differs from the registered table")
    else:
        only = set(only_comparisons) if only_comparisons is not None else None
        comparison_summary = _verify_comparisons(ctx, rows, masks, only)
        if only is not None:
            ctx.not_performed.append(f"only {len(only)} comparison(s) recomputed by request")
    return {
        "status": "PASS", "verifier": "tests/verify_ir011_synthetic_result.py (imports no iracs module)",
        "protocol_core_hash": core, "decision_seal_sha256": result["decision_seal_sha256"],
        "calendar_dates": len(calendar), "months": sorted({d[5:7] for d in calendar}),
        "decision_records": len(records), "checks_performed": dict(sorted(ctx.performed.items())),
        "comparisons": comparison_summary, "checks_not_performed": ctx.not_performed,
    }


def verify(path: Path, **kwargs) -> dict:
    raw = path.read_bytes()
    result = json.loads(raw.decode("utf-8"))
    if raw != canon(result):
        fail("canonical", "result is not canonical JSON")
    summary = verify_object(result, **kwargs)
    summary["result_sha256"] = sha(raw)
    return summary


def _load(path):
    return json.loads(Path(path).read_bytes().decode("utf-8")) if path else None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", choices=sorted(PROFILES), default="SYNTHETIC")
    parser.add_argument("result", type=Path)
    parser.add_argument("--outcomes", type=Path)
    parser.add_argument("--inputs", type=Path)
    parser.add_argument("--receipt", type=Path)
    parser.add_argument("--registry", type=Path)
    parser.add_argument("--projection", type=Path)
    parser.add_argument("--sealed-decisions", type=Path)
    args = parser.parse_args()
    try:
        summary = verify(args.result, outcomes=_load(args.outcomes), inputs=_load(args.inputs),
                         receipt=_load(args.receipt), profile=args.profile, registry=_load(args.registry),
                         projection_bytes=args.projection.read_bytes() if args.projection else None,
                         sealed_decisions_bytes=args.sealed_decisions.read_bytes() if args.sealed_decisions else None)
    except VerificationError as exc:
        print(json.dumps({"status": "FAIL", "error": str(exc)}, sort_keys=True, separators=(",", ":")))
        sys.exit(1)
    print(json.dumps(summary, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main()
