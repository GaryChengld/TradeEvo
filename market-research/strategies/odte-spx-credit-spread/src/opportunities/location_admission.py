"""MR021 outcome-blind admission and immutable source bindings."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
from math import isfinite
from uuid import uuid4

from displacement_source import keyed
from morning.audit import SHARED_RESEARCH
from phase1.pricing import git
from phase1.reporting import write_json
from post_open.source import RUN_ID, read_bytes
from practical_source import REPO, rows
from risk_discovery_market import REL as MARKET_REL, ROOT as MARKET_ROOT, SIDES
from run_mr013_market import artifact, digest, tape
from unconstrained_source import REL as PC_REL, selection_guard
from underlying_risk.source import file_blob, fingerprints, git_blob

BASE = "9c544f466c2ca0ef8a344ffb875b5eff275bc0bd"
PREREG = "243a9311e2c9066911f6ef99e5f76c9d5431c455"
STUDY = "MR021-session-location-chronological"
REL = MARKET_REL.rsplit("/", 1)[0] + "/" + STUDY
ROOT = SHARED_RESEARCH / STUDY / "runs"
RECEIPT = REL + "/admission-freeze.json"
CANDIDATE = {"PUT": "P-E01", "CALL": "C-E02"}


def pin():
    if git(REPO, "symbolic-ref", "--short", "HEAD") != "track-b/initialize-market-research":
        raise ValueError("MR021 requires the dedicated Track B branch")
    if git(REPO, "merge-base", PREREG, "HEAD") != PREREG:
        raise ValueError("MR021 registration ancestry differs")
    bound = {}
    for name in ("specification.md", "configuration.json"):
        p = REL + "/" + name
        raw = git_blob(PREREG, p)
        if file_blob(p) != raw:
            raise ValueError(f"registered file differs: {p}")
        bound[p] = digest(raw)
    return bound


def run_manifest(root, receipt, stage):
    if not RUN_ID.fullmatch(receipt["run_id"]) or receipt["stage"] != stage:
        raise ValueError("invalid archived run identity")
    run = root / receipt["run_id"]
    raw = read_bytes(run / "manifest.json")
    m = json.loads(raw)
    if (digest(raw), m["outputs_sha256"], m["stage"], m["run_id"], m["status"]) != (
        receipt["manifest_sha256"], receipt["outputs_sha256"], stage, run.name, "completed"
    ):
        raise ValueError("archived run manifest differs")
    return run, m


def committed(relative):
    raw = git_blob(BASE, relative)
    if file_blob(relative) != raw:
        raise ValueError(f"historical receipt differs: {relative}")
    return json.loads(raw)


def location(spot, low, high):
    if any(v is None or not isfinite(v) for v in (spot, low, high)) or high <= low:
        return None
    value = (spot - low) / (high - low)
    if not 0 <= value <= 1:
        raise ValueError("SPX spot lies outside observed session extrema")
    return value


def signal(loc, side):
    if loc is None:
        return None
    return loc <= .25 if side == "PUT" else loc >= .75


def causal_support(row):
    return 36000 <= row["entry"] < 43200 and row["spot"] is not None and row["location"] is not None and all(
        row["ranges"][h] is not None for h in ("15", "30")
    )


def category(value):
    return int(value >= 10) + int(value >= 20) if value is not None else None


def medoid(donors):
    def cost(a):
        total = sum(abs(a["nominal"] - b["nominal"]) // 300 + abs(a["category"] - b["category"]) for b in donors)
        return total, -int(a["day"].replace("-", "")), a["entry"], a["position_id"]
    return min(donors, key=cost)


def diagnostic_episodes(day, side, marks):
    episodes, members = [], {}
    prior, active, seen = None, None, False
    for x in marks:
        qualifies = x["qualifies"]
        if qualifies is True:
            if active is None:
                origin = "fresh" if prior is False else "interrupted" if seen else "left_censored"
                active = {"episode": f'{day}/{side}/{x["entry"]}', "day": day, "side": side, "origin": origin,
                          "left_censored": origin != "fresh", "start": x["entry"], "true_marks": 0,
                          "feasible_marks": 0, "eligible_marks": 0, "first_feasible": None, "first_eligible": None,
                          "admitted": None}
                episodes.append(active)
            active["end"] = x["entry"]
            active["true_marks"] += 1
            active["feasible_marks"] += x["position_id"] is not None
            active["eligible_marks"] += x["eligible"]
            if active["first_feasible"] is None and x["position_id"]:
                active["first_feasible"] = x["entry"]
            if active["first_eligible"] is None and x["eligible"]:
                active["first_eligible"] = x["entry"]
            members[x["entry"]] = active
        else:
            if active is not None:
                active["termination"] = "unknown" if qualifies is None else "known_false"
            active = None
        seen |= qualifies is not None
        prior = qualifies
    if active is not None:
        active["termination"] = "window_end"
    for ep in episodes:
        ep["duration_minutes"] = (ep["end"] - ep["start"]) / 60
    return episodes, members


def ledgers(dates, features, cells):
    by_day = defaultdict(list)
    for row in features:
        by_day[row["day"]].append(row)
    schedule, decisions, episodes, templates = [], [], [], []
    for side in SIDES:
        prefix = side[0]
        past = {}
        for i, day in enumerate(dates):
            day_marks = []
            for f in sorted(by_day[day], key=lambda r: r["entry"]):
                c = cells[day, f["entry"], side]
                position = c["position"]
                base = causal_support(f)
                day_marks.append({**{k: f[k] for k in ("day", "entry", "nominal", "location", "segment")},
                                  "side": side, "category": category(f["ranges"]["30"]), "support": base,
                                  "qualifies": signal(f["location"], side),
                                  "range_only_excluded": f["spot"] is not None and f["location"] is not None and not base,
                                  "pricing_status": c["status"], "position_id": position["position_id"] if position else None,
                                  "eligible": base and bool(position)})
            day_episodes, members = diagnostic_episodes(day, side, day_marks)
            episodes.extend(day_episodes)
            first_support = next((x for x in day_marks if x["support"]), None)
            donors = [past[d] for d in dates[max(0, i - 20):i] if d in past]
            template_status = "warmup" if i < 20 else "insufficient_donors" if len(donors) < 5 else "supported"
            donor = medoid(donors) if template_status == "supported" else None
            template = {"day": day, "side": side, "status": template_status, "donor": donor, "donors": donors}
            templates.append(template)
            for role, book in (("E", CANDIDATE[side]), ("A", prefix + "-A"), ("B", prefix + "-B")):
                admitted = None
                for x in day_marks:
                    ep = members.get(x["entry"])
                    if role == "B" and not donor:
                        reason = template_status
                    elif admitted is not None:
                        reason = "cap_consumed"
                    elif not x["support"]:
                        reason = "missing_common_history"
                    elif role == "E" and x["qualifies"] is not True:
                        reason = "outside_location"
                    elif role == "B" and (x["segment"], x["category"]) != (donor["segment"], donor["category"]):
                        reason = "template_mismatch"
                    elif not x["position_id"]:
                        reason = "pcv2_infeasible"
                    else:
                        reason = "admitted"
                        admitted = x
                        if role == "E":
                            past[day] = x
                            ep["admitted"] = x["entry"]
                            ep["admission_age_minutes"] = (x["entry"] - ep["start"]) / 60
                            ep["earlier_infeasible"] = sum(
                                a["entry"] < x["entry"] and a["entry"] in members and
                                members[a["entry"]] is ep and a["qualifies"] and not a["position_id"] for a in day_marks
                            )
                    decisions.append(x | {"book": book, "role": role, "decision": reason, "cap_used": bool(admitted),
                                          "episode": ep["episode"] if ep else None,
                                          "left_censored": ep["left_censored"] if ep else False})
                schedule.append({"day": day, "side": side, "book": book, "role": role, "admission": admitted,
                                 "status": "admitted" if admitted else template_status if role == "B" and not donor
                                 else "known_no_admission", "first_support": first_support})
    return schedule, decisions, episodes, templates


def validate_census(dates, features, cells):
    ft = keyed(features, ("day", "entry"))
    if (len(dates), dates[0], dates[-1], len(ft), len(cells)) != (148, "2026-04-01", "2026-11-24", 3552, 7104):
        raise ValueError("MR021 source census differs")
    if list(dates) != sorted(set(dates)) or Counter(d for d, _ in ft) != dict.fromkeys(dates, 24):
        raise ValueError("MR021 schedule differs")
    if len({r["day"] for r in features if r["opening"]}) != 71:
        raise ValueError("opening history count differs")
    if set(cells) != {(d, t, s) for d, t in ft for s in SIDES}:
        raise ValueError("construction keys differ from schedule")
    for key, f in ft.items():
        if location(f["spot"], f["session_low"], f["session_high"]) != f["location"]:
            raise ValueError(f"MR020 location differs at {key}")
    counts = Counter()
    for (d, t, side), c in cells.items():
        p = c["position"]
        if p:
            if (p["day"], p["entry"], p["side"], p["width"], p["spot"]) != (d, t, side, 10, ft[d, t]["spot"]):
                raise ValueError("construction identity differs")
            if p["distance"] <= 0 or not 1 <= p["baseline_credit"] <= 1.2 or p["policy"] != "credit70-stop100-deadline1500":
                raise ValueError("PCV2 geometry or method differs")
            payload = {k: v for k, v in p.items() if k != "position_id"}
            if p["position_id"] != "MR019-S01/PCV2/" + digest(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()):
                raise ValueError("PCV2 config and geometry fingerprint differs")
            counts[side] += 1
    if counts != Counter(PUT=2827, CALL=2368):
        raise ValueError("PCV2 selected population differs")
    return ft, dict(counts)


def publish(stage, meta, tables, streams, render=None):
    root = ROOT / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:10])
    if root.resolve() != root:
        raise ValueError("unexpected output location")
    root.mkdir(parents=True, exist_ok=False)
    for name, val in tables.items():
        write_json(root / name, val)
    for name, val in streams.items():
        tape(root / name, val)
    assets = render(root) if render else []
    write_json(root / "manifest.json", meta | {"stage": stage, "status": "completed", "run_id": root.name, "prereg": PREREG,
        "registration": pin(), "outputs_sha256": {n: digest(read_bytes(root / n)) for n in (*tables, *streams, *assets)}})
    print(root.name, flush=True)
    return root


def sources():
    mr = committed(MARKET_REL + "/market-freeze.json")
    a, am = run_manifest(MARKET_ROOT, mr, "market")
    s, sm, selection = selection_guard()
    committed(PC_REL + "/selection-freeze.json")
    if am["dates"] != sm["dates"]:
        raise ValueError("source calendars differ")
    return a, am, s, sm, selection


def run():
    pin()
    a, am, s, sm, selection = sources()
    features = rows(a, am, "causal.jsonl.gz")
    cells = keyed(rows(s, sm, "construction.jsonl.gz"), ("day", "entry", "side"))
    dates = am["dates"]
    _, counts = validate_census(dates, features, cells)
    schedule, decisions, episodes, templates = ledgers(dates, features, cells)
    if len(schedule) != 888 or len(decisions) != 21312 or any(len([r for r in schedule if r["book"] == b]) != 148
                                                             for b in {r["book"] for r in schedule}):
        raise ValueError("logical ledger reconciliation failed")
    overview = {"dates": len(dates), "marks": len(features), "construction": len(cells), "selected": counts,
                "admissions": dict(Counter(r["book"] for r in schedule if r["admission"])),
                "support": {s: dict(Counter(r["status"] for r in templates if r["side"] == s)) for s in SIDES},
                "episodes": dict(Counter(r["side"] for r in episodes))}
    inputs = {name: m["outputs_sha256"][name] for name, m in (("causal.jsonl.gz", am), ("construction.jsonl.gz", sm))}
    return publish("admission", {"dates": dates, "inputs": inputs, "selection_commit": selection,
        "code": fingerprints(("location_admission.py",)), "outcomes_accessed": False}, {"admission-summary.json": overview},
        {"schedule.jsonl.gz": schedule, "decisions.jsonl.gz": decisions, "episodes.jsonl.gz": episodes,
         "templates.jsonl.gz": templates})


def frozen():
    pin()
    revision = git(REPO, "log", "-1", "--format=%H", "--", RECEIPT)
    if not revision or git(REPO, "merge-base", PREREG, revision) != PREREG or revision == PREREG:
        raise ValueError("commit both outcome-blind admission runs before outcome access")
    raw = git_blob(revision, RECEIPT)
    if raw != file_blob(RECEIPT):
        raise ValueError("admission receipt differs from Git")
    receipt = json.loads(raw)
    a, m = run_manifest(ROOT, receipt, "admission")
    b, n = run_manifest(ROOT, receipt["reproduction"], "admission")
    if a == b or m["outputs_sha256"] != n["outputs_sha256"]:
        raise ValueError("independent admission reproduction differs")
    for root, record in ((a,m), (b,n)):
        if record["registration"] != pin() or record["outcomes_accessed"] or record["code"] != fingerprints(("location_admission.py",)):
            raise ValueError("admission provenance differs")
        if any(digest(git_blob(revision,p)) != h for p,h in record["code"].items()):
            raise ValueError("admission code differs from committed freeze")
        for name in record["outputs_sha256"]:
            artifact(root,record,name)
    return a, m, revision


if __name__ == "__main__":
    run()
