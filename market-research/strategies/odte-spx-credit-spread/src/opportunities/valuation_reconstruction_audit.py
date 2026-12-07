"""MR027 Stage A. Verify fixed-geometry raw-path capability without adjusting prices."""
from collections import Counter
from datetime import datetime, timezone
import json
from math import isfinite
from uuid import uuid4

from displacement_source import keyed
from location_admission import PC_REL, REPO, run_manifest
from morning.audit import SHARED_RESEARCH
from phase1.data import BAR
from phase1.pricing import git
from phase1.reporting import write_json
from post_entry_source import pinned
from practical_source import rows
from pricing_sensitivity_source import REL as PARENT, ROOT as PARENT_ROOT, archive25, frozen
from pricing_sensitivity_support import phase_parameters, raw_inventory
from run_mr013_market import artifact, digest, tape
from unconstrained_source import prior_payoff, verified
from unconstrained_valuation import same_geometry
from underlying_risk.source import fingerprints

BASE = "8238de9aade174c0dad66eec6ea13e81fb6412de"
PREREG = "f2b07f79d5d82b9c79643bca1ea2135cb8b31631"
STUDY = "MR027-fixed-geometry-valuation-reconstruction"
REL = PARENT.rsplit("/", 1)[0] + "/" + STUDY
ROOT = SHARED_RESEARCH / STUDY / "runs"


def registered():
    if (git(REPO, "symbolic-ref", "--short", "HEAD") != "track-b/initialize-market-research"
            or git(REPO, "merge-base", PREREG, "HEAD") != PREREG):
        raise ValueError("use the committed MR027 preregistration on Track B")
    return json.loads(pinned(PREREG, REL + "/configuration.json"))


def receipt(relative):
    return json.loads(pinned(BASE, relative))


def raw_source(record, previous, fresh, original_geometry):
    position = record["position"]
    identity = position["position_id"]
    inherited = record["value_source_position"]
    if inherited is not None:
        if (identity,) in fresh or not same_geometry(position, original_geometry[inherited]["position"]):
            raise ValueError("inherited raw path geometry or source identity differs")
        return "MR019", inherited, previous[inherited,]["marks"]
    return "MR019-S01", identity, fresh[identity,]["marks"]


def capability(path, position, window, capture):
    entry, nominal, width = (position[k] for k in ("entry", "nominal", "width"))
    deadline = window["deadline"]
    if entry - nominal != capture or deadline <= entry or (deadline - entry) % BAR:
        raise ValueError("entry or deadline differs from inherited availability grid")
    exits = window["original_exits"]
    raw, caps = raw_inventory(path, position, *exits, window["historical_common_end"])
    expected = list(range(entry, deadline + 1, BAR))
    if list(raw) != sorted(raw) or any(t not in expected or t - n != capture for t, n, *_ in path):
        raise ValueError("unexpected archived clock outside inherited valuation grid")
    def valid(value):
        return value is not None and isfinite(value) and 0 <= value <= width

    for close, lo, hi in raw.values():
        if not valid(close) or lo is not None and (not valid(lo) or not valid(hi) or lo > hi):
            raise ValueError("invalid authenticated raw valuation bounds")
    missing_marks = [t for t in expected[1:-1] if t not in raw]
    missing_intervals = [t for t in expected[1:-1] if t in raw and raw[t][1] is None]
    interval_supported = [t for t in expected[1:] if t in raw and raw[t][1] is not None]
    first_gap = min(missing_marks + missing_intervals + ([deadline] if deadline not in raw else []), default=None)
    last_prefix = deadline if first_gap is None else first_gap - BAR
    if missing_marks:
        status = "C" if any(t > missing_marks[0] for t in raw) else "B"
    elif missing_intervals:
        status = "D"
    elif deadline not in raw:
        status = "E"
    else:
        status = "A"
    return caps | {"status": status, "complete": status == "A", "expected_first": entry,
                   "expected_step": BAR, "expected_count": len(expected), "raw_clocks": list(raw),
                   "raw_interval_clocks": interval_supported, "missing_intermediate": missing_marks,
                   "missing_interval": missing_intervals, "deadline_close": deadline in raw,
                   "deadline_interval": deadline in interval_supported,
                   "first_material_gap": first_gap, "last_contiguous": last_prefix,
                   "post_both": sum(t > max(exits) for t in raw) if all(t is not None for t in exits) else None}


def summarize(records):
    return {"total": len(records), "complete": sum(r["complete"] for r in records),
            "classes": dict(Counter(r["status"] for r in records)),
            "missing_close_positions": sum(bool(r["missing_intermediate"]) for r in records),
            "missing_interval_positions": sum(bool(r["missing_interval"]) for r in records),
            "missing_deadline_positions": sum(not r["deadline_close"] for r in records),
            "missing_close_marks": sum(len(r["missing_intermediate"]) for r in records),
            "missing_interval_marks": sum(len(r["missing_interval"]) for r in records),
            "after_baseline_positions": sum((r["raw_after_baseline"] or 0) > 0 for r in records),
            "after_conservative_positions": sum((r["raw_after_conservative"] or 0) > 0 for r in records),
            "after_both_positions": sum((r["post_both"] or 0) > 0 for r in records),
            "known_both_exits": sum(r["post_both"] is not None for r in records)}


def tally_gates(sides, config):
    gates = {}
    for side, groups in sides.items():
        for name in ("all", "deadline_to_stop"):
            cohort = groups[name]
            n, total = cohort["complete"], cohort["total"]
            gates[f"{side}_{name}"] = {"complete": n, "total": total, "fraction": n / total if total else None,
                "pass": total > 0 and config["gate_denominator"] * n >= config["gate_numerator"] * total}
    return gates, "GO" if all(r["pass"] for r in gates.values()) else "STOP"


def run():
    config = registered()
    _, m25, _, _ = archive25()
    support, sm, parent_freeze = frozen()
    old, om = run_manifest(PARENT_ROOT, receipt(PARENT + "/analysis-receipt.json"), "analysis")
    artifact(old, om, "results.json")
    pc, pm = verified(receipt(PC_REL + "/revaluation-receipt.json"), "revaluation")
    parent, parent_m, _ = prior_payoff()
    if any(m["dates"] != m25["dates"] for m in (sm, om, pm, parent_m)):
        raise ValueError("authorized calendar differs")
    selection = {
        r["position"]["position_id"]: r for r in rows(pc, pm, "positions.jsonl.gz")}
    fresh = keyed(rows(pc, pm, "new-valuation-paths.jsonl.gz"), ("position_id",))
    previous = keyed(rows(parent, parent_m, "model-valuation-paths.jsonl.gz"), ("position_id",))
    geometry = {r["position"]["position_id"]: r
                for r in rows(parent, parent_m, "revalued-positions.jsonl.gz")}
    old_positions = keyed(rows(support, sm, "positions.jsonl.gz"), ("id",))
    windows = keyed(rows(support, sm, "support-windows.jsonl.gz"), ("id",))
    if selection.keys() != {i for i, in old_positions} or windows.keys() != old_positions.keys():
        raise ValueError("selected exact support identities differ")
    links = rows(old, om, "frozen-book-links.jsonl.gz")
    phase, settings, settings_hash = phase_parameters()
    selected = []
    for (identity,), old_position in old_positions.items():
        position = old_position["position"]
        record = selection[identity]
        if position != record["position"] or not 36000 <= position["entry"] < 43200:
            raise ValueError("PCV2 geometry or morning entry differs")
        source, source_id, path = raw_source(record, previous, fresh, geometry)
        window = windows[identity,]
        details = capability(path, position, window, phase["indicator_capture_delay_seconds"])
        original = {k: v["status"] for k, v in old_position["original"].items()}
        selected.append({k: old_position[k] for k in ("id", "day", "entry", "side", "pcv1_common")} |
                        details | {"source": source, "source_id": source_id, "original": original,
                        "deadline": window["deadline"], "original_exits": window["original_exits"],
                        "geometry": position})
    sides = {}
    for side, count in config["expected_positions"].items():
        group = [r for r in selected if r["side"] == side]
        all_support = summarize(group)
        if (len(group), all_support["after_baseline_positions"], all_support["after_conservative_positions"]) != (
                count, config["raw_after_baseline"][side], config["raw_after_conservative"][side]):
            raise ValueError("MR026 raw capability census differs")
        stops = [r for r in group if r["original"]["conservative"] == "stop_loss"
                 and r["original"]["baseline"] != "stop_loss"]
        cohorts = {name: summarize([r for r in stops if r["original"]["baseline"] == reason]) for name, reason in (
            ("target_to_stop", "profit_target"), ("deadline_to_stop", "deadline_liquidation"))}
        if cohorts["deadline_to_stop"]["total"] != config["expected_deadline_stop"][side]:
            raise ValueError("MR026 deadline-to-stop identities differ")
        sides[side] = {"all": all_support, **cohorts, "all_conservative_only": summarize(stops)}
    gates, decision = tally_gates(sides, config)
    root = ROOT / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:10])
    if root.resolve() != root:
        raise ValueError("unexpected MR027 external run root")
    root.mkdir(parents=True, exist_ok=False)
    by_id = keyed(selected, ("id",))
    book_support = book_audit(links, by_id)
    write_json(root / "capability-summary.json", {"gates": gates, "decision": decision,
               "sides": sides, "settings": settings, "frozen_books": book_support})
    tape(root / "capability-ledger.jsonl.gz", selected)
    output = ("capability-summary.json", "capability-ledger.jsonl.gz")
    manifest = {"stage": "support", "status": "completed", "run_id": root.name, "prereg": PREREG,
                "decision": decision, "dates": sm["dates"], "parent_support_commit": parent_freeze,
                "reconstruction_performed": False, "pricer_called": False,
                "code": fingerprints(("valuation_reconstruction_audit.py",)),
                "sources": {"phase": settings_hash, "mr026_support": sm["outputs_sha256"],
                            "mr026_analysis": om["outputs_sha256"], "raw_new": pm["outputs_sha256"]["new-valuation-paths.jsonl.gz"],
                            "raw_reused": parent_m["outputs_sha256"]["model-valuation-paths.jsonl.gz"]},
                "outputs_sha256": {n: digest((root / n).read_bytes()) for n in output}}
    write_json(root / "manifest.json", manifest)
    print(root.name, decision, gates, flush=True)


def book_audit(links, by_id):
    groups = {}
    for link in links:
        identity = link["id"]
        if identity is not None:
            label = (link["population"], link["book"], by_id[identity,]["side"])
            groups.setdefault(label, set()).add(identity)
    return {"/".join(label): summarize([by_id[i,] for i in sorted(ids)])
            for label, ids in sorted(groups.items())}


if __name__ == "__main__":
    run()
