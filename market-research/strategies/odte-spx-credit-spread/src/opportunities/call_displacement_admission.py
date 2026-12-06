"""MR024 outcome-blind chronological Call displacement admission."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
from math import isfinite
from uuid import uuid4

from chronological_source import entry_guard as mr017_guard, market_features
from context_signals.source import market_inputs
from displacement_features import exact
from displacement_source import keyed
from location_admission import (MARKET_REL, PC_REL, REPO, category, diagnostic_episodes,
                                frozen as mr021_guard, medoid, run_manifest, sources, validate_census)
from momentum_market import REL as MR022_REL, ROOT as MR022_ROOT, running
from morning.audit import SHARED_RESEARCH
from movement_market import REL as MR023_REL, ROOT as MR023_ROOT
from phase1.pricing import git
from phase1.reporting import write_json
from post_open.source import read_bytes
from practical_source import market_profile, rows
from risk_discovery_market import completed_range
from run_mr013_market import artifact, digest, tape
from underlying_risk.source import file_blob, fingerprints, git_blob

BASE = "e223943d2e2147def39c9d1da64990a11caa51ea"
PREREG = "2c6a635c69f51939c4b98b220fe0c86e464689fa"
STUDY = "MR024-call-displacement-chronological"
REL = MARKET_REL.rsplit("/", 1)[0] + "/" + STUDY
ROOT = SHARED_RESEARCH / STUDY / "runs"
FREEZE = REL + "/admission-freeze.json"
BOOKS = {"E": "E01", "A": "A", "B": "B"}
CODE = ("call_displacement_admission.py",)


def checked_commit(revision, path):
    raw = git_blob(revision, path)
    if file_blob(path) != raw:
        raise ValueError(f"committed artifact differs for {path}")
    return raw


def registration():
    if (git(REPO, "symbolic-ref", "--short", "HEAD") != "track-b/initialize-market-research"
            or git(REPO, "merge-base", PREREG, "HEAD") != PREREG):
        raise ValueError("MR024 requires its registered Track B branch")
    return {path: digest(checked_commit(PREREG, path))
            for path in (REL+"/specification.md", REL+"/configuration.json")}


def historical(path):
    return json.loads(checked_commit(BASE, path))


def save(stage, meta, tables, streams, render=None):
    pin = registration()
    out = ROOT / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid4().hex[:10])
    if out.resolve() != out:
        raise ValueError("unexpected output root")
    out.mkdir(parents=True, exist_ok=False)
    for name, value in tables.items():
        write_json(out/name, value)
    for name, records in streams.items():
        tape(out/name, records)
    assets = render(out) if render else []
    write_json(out/"manifest.json", meta | {"stage": stage, "status": "completed", "run_id": out.name,
               "prereg": PREREG, "registration": pin,
               "outputs_sha256": {p: digest(read_bytes(out/p)) for p in (*tables, *streams, *assets)}})
    print(out.name, flush=True)


def frozen():
    pin = registration()
    commit = git(REPO, "log", "-1", "--format=%H", "--", FREEZE)
    if not commit or git(REPO, "merge-base", PREREG, commit) != PREREG:
        raise ValueError("commit the MR024 outcome-blind freeze before accessing future results")
    receipt = json.loads(checked_commit(commit, FREEZE))
    a, am = run_manifest(ROOT, receipt, "admission")
    b, bm = run_manifest(ROOT, receipt["reproduction"], "admission")
    code = fingerprints(CODE)
    if a == b or am["outputs_sha256"] != bm["outputs_sha256"]:
        raise ValueError("MR024 admissions did not independently reproduce")
    for root, m in ((a, am), (b, bm)):
        if m["future_fields_accessed"] or m["code"] != code or m["registration"] != pin:
            raise ValueError("MR024 outcome-blind freeze lineage differs")
        for name in m["outputs_sha256"]:
            artifact(root, m, name)
    if any(digest(git_blob(commit, path)) != value for path, value in code.items()):
        raise ValueError("MR024 frozen admission code differs")
    return a, am, commit


def displacement(grid, nominal, available):
    path = exact(grid, nominal, 30, available)
    if not path:
        return None
    close = path[-1]["candle"]["spx"]
    return (close - path[0]["candle"]["spx"])/close*10000


def signal(value):
    return None if value is None else value >= 10


def not_known(f):
    spot = f["spot"]
    return [name for name, ok in (
        ("window", 36000 <= f["entry"] < 43200),
        ("spot", spot is not None and isfinite(spot) and spot > 0),
        ("displacement", f["displacement"] is not None),
        ("range15", f["ranges"]["15"] is not None),
        ("range30", f["ranges"]["30"] is not None),
    ) if not ok]


def ledger(dates, causal, cells):
    daily = defaultdict(list)
    for f in causal:
        c = cells[f["day"], f["entry"], "CALL"]
        p = c["position"]
        missing = not_known(f)
        daily[f["day"]].append({k:f[k] for k in ("day", "entry", "nominal", "segment", "opening", "location", "displacement", "ranges", "new_high")} | {
            "side":"CALL", "category":category(f["ranges"]["30"]), "support":not missing, "missing":missing,
            "qualifies":signal(f["displacement"]), "pricing_status":c["status"],
            "position_id":p["position_id"] if p else None, "eligible":not missing and bool(p)})
    schedule, decisions, episodes, templates = [], [], [], []
    past = {}
    for i, day in enumerate(dates):
        marks = sorted(daily[day], key=lambda r:r["entry"])
        eps, members = diagnostic_episodes(day, "CALL", marks)
        episodes.extend(eps)
        first = next((x for x in marks if x["support"]), None)
        counts = defaultdict(lambda: [0, 0])
        for x in marks:
            at = x["entry"]
            ep = members.get(at)
            if ep:
                ident = ep["episode"]
                if at == ep["start"]:
                    ep["origin_displacement"] = x["displacement"]
                n, feasible = counts[ident]
                x.update(episode=ident, episode_origin=ep["origin"], episode_age=(at-ep["start"])/60,
                         origin_at=ep["start"], origin_displacement=ep["origin_displacement"],
                         prior_qualifying=n, prior_feasible_qualifying=feasible, left_censored=ep["left_censored"])
                counts[ident] = [n+1, feasible+int(bool(x["position_id"]))]
            else:
                x.update(episode=None, episode_origin=None, episode_age=None, origin_at=None, origin_displacement=None,
                         prior_qualifying=None, prior_feasible_qualifying=None, left_censored=False)
        donors = [past[d] for d in dates[max(0, i-20):i] if d in past]
        status = "warmup" if i < 20 else "insufficient_donors" if len(donors) < 5 else "supported"
        donor = medoid(donors) if status == "supported" else None
        templates.append({"day":day, "side":"CALL", "status":status, "donor":donor, "donors":donors})
        for role, book in BOOKS.items():
            admitted = None
            for x in marks:
                if role == "B" and donor is None:
                    reason = status
                elif admitted:
                    reason = "cap_consumed"
                elif not x["support"]:
                    reason = "missing_common_history"
                elif role == "E" and x["qualifies"] is not True:
                    reason = "below_displacement_threshold"
                elif role == "B" and (x["segment"], x["category"]) != (donor["segment"], donor["category"]):
                    reason = "template_mismatch"
                elif not x["position_id"]:
                    reason = "pcv2_infeasible"
                else:
                    reason = "admitted"
                    admitted = x
                    if role == "E":
                        past[day] = x
                        ep = members[x["entry"]]
                        ep.update(admitted=x["entry"], admission_age_minutes=x["episode_age"], admission_displacement=x["displacement"],
                                  earlier_infeasible=x["prior_qualifying"]-x["prior_feasible_qualifying"],
                                  first_supported_morning=first is not None and first["entry"]==x["entry"],
                                  later_episode=ep is not eps[0],
                                  first_feasible_delay=(x["entry"]-ep["start"])/60)
                decisions.append(x | {"book":book, "role":role, "decision":reason, "cap_used":bool(admitted)})
            schedule.append({"day":day, "side":"CALL", "book":book, "role":role, "admission":admitted,
                             "status":"admitted" if admitted else status if role=="B" and not donor else "known_no_admission",
                             "first_support":first})
    return schedule, decisions, episodes, templates


def source_lineage(dates, mm, sm, selected):
    f16, m16, c16 = market_features()
    _, m17, c17 = mr017_guard()
    _, m21, c21 = mr021_guard()
    parents = {"MR016":c16, "MR017":c17, "MR019-S01":selected, "MR021":c21}
    for study, rel, root in (("MR022", MR022_REL, MR022_ROOT), ("MR023", MR023_REL, MR023_ROOT)):
        path = rel+"/market-freeze.json"
        bound = historical(path)
        _, manifest = run_manifest(root, bound, "market")
        if manifest["dates"] != dates:
            raise ValueError(f"{study} calendar differs")
        parents[study] = bound["manifest_sha256"]
    if any(q["dates"] != dates for q in (mm, sm, m16, m17, m21)):
        raise ValueError("parent admission calendars differ")
    return f16, m16, parents


def run():
    registration()
    m, mm, s, sm, selected = sources()
    dates, audit = market_inputs()
    f16, m16, parents = source_lineage(dates, mm, sm, selected)
    cells = keyed(rows(s, sm, "construction.jsonl.gz"), ("day","entry","side"))
    market, counts = validate_census(dates, rows(m, mm, "causal.jsonl.gz"), cells)
    old = keyed(rows(f16, m16, "causal-features.jsonl.gz"), ("day","entry"))
    if set(old) != set(market):
        raise ValueError("MR016 and MR020 causal clocks differ")
    causal = []
    daily = defaultdict(list)
    for (d,t), f in market.items():
        daily[d].append(f)
    for d in dates:
        grid, _ = market_profile(d, audit)
        extreme = running(grid, "CALL")
        for f in sorted(daily[d], key=lambda r:r["entry"]):
            at,nominal = f["entry"],f["nominal"]
            prior = old[d,at]
            value = displacement(grid, nominal, at)
            if value != prior["directions"]["CALL"]["displacement_30"] or value != f["dynamics"]["CALL"]["displacement_30"]:
                raise ValueError(f"exact MR016/MR020 displacement differs at {d}/{at}")
            if any(f["ranges"][str(h)] != completed_range(grid,nominal,h,at) for h in (15,30)):
                raise ValueError("causal range parity failed")
            w = exact(grid,nominal,30,at)
            causal.append(f | {"displacement":value, "exact_close_available_at":[x["at"] for x in w] if w else None,
                               "new_high":(extreme.get(nominal) or {}).get("new"), "mr016_momentum":prior["momentum"],
                               "relative_volume":prior["participation"]["relative"]})
    schedule, decisions, eps, templates = ledger(dates, causal, cells)
    if len(schedule) != 444 or len(decisions) != 10656:
        raise ValueError("MR024 schedule size differs")
    marks = [x for x in decisions if x["role"] == "E"]
    summary = {"sessions":len(dates), "marks":len(causal), "construction":len(cells), "selected":counts,
               "opening_complete":sum(bool(daily[d][0]["opening"]) for d in dates), "logical_days":len(schedule),
               "parity":{"scheduled":len(causal), "supported":sum(r["displacement"] is not None for r in causal),
                         "unknown":sum(r["displacement"] is None for r in causal), "mismatches":0},
               "books":{b:dict(Counter(r["status"] for r in schedule if r["book"]==b)) for b in BOOKS.values()},
               "template":dict(Counter(r["status"] for r in templates)),
               "episodes":dict(Counter(r["origin"] for r in eps)),
               "eligible":sum(r["eligible"] for r in marks), "qualifying":sum(r["qualifies"] is True for r in marks),
               "qualifying_eligible":sum(r["eligible"] and r["qualifies"] is True for r in marks),
               "by_clock":{str(t):dict(Counter(k for r in marks if r["nominal"]==t for k in
                            [*r["missing"], *([] if r["position_id"] else ["PCV2"]), *(["eligible"] if r["eligible"] else [])]))
                            for t in sorted({r["nominal"] for r in marks})}}
    inputs = {"causal.jsonl.gz":mm["outputs_sha256"]["causal.jsonl.gz"],
              "construction.jsonl.gz":sm["outputs_sha256"]["construction.jsonl.gz"],
              "MR016":m16["outputs_sha256"]["causal-features.jsonl.gz"],
              "profiles":{d:audit[d]["daily_sha256"] for d in dates}}
    save("admission", {"dates":dates, "parents":parents, "inputs":inputs, "code":fingerprints(CODE),
                      "future_fields_accessed":False}, {"source-and-admissions.json":summary},
         {"causal.jsonl.gz":causal, "schedule.jsonl.gz":schedule, "decisions.jsonl.gz":decisions,
          "episodes.jsonl.gz":eps, "templates.jsonl.gz":templates})


if __name__ == "__main__":
    run()
