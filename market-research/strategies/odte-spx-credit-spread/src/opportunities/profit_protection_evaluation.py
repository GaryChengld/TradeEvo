"""MR038 frozen D04 economics and retrospective original-life diagnostics."""
from collections import defaultdict

from complementarity_causal import IDENTITY
from displacement_source import keyed
from dual_location_market import binning, scope_keys
from early_loss_source import PARENTS
from historical_archive_inputs import outcome_sources
from historical_archive_legacy import SCENARIOS
from historical_archive_parity import candidate_fields, frozen_d01
from historical_archive_run import hashed_rows
from location_metrics import book_row
from pattern_discovery.stats import BlockSummary
from post_entry_source import pinned
from practical_source import rows
from profit_protection_atlas import render
from profit_protection_diagnostics import giveback, giveback_summary, support_summary, verify_frame
from profit_protection_metrics import CATEGORIES, book_metrics, comparison, paired_day
from profit_protection_run import (BASE, CAUSAL_CODE, REL, committed_receipt, publish, verify_source)
from run_mr013_market import digest

CODE = CAUSAL_CODE + ("profit_protection_evaluation.py", "profit_protection_metrics.py",
                     "profit_protection_atlas.py", "profit_protection_diagnostics.py")


def source_context(dates):
    from dual_location_source import frozen
    location, manifest, commit = frozen()
    if manifest["dates"] != dates:
        raise ValueError("original D01 admission calendar differs")
    items = []
    for row in rows(location, manifest, "decision-ledger.jsonl.gz"):
        # MR032 decision ledger is one row per side-clock with entry-only features.
        items.append(row)
    causal = keyed(items, IDENTITY)
    if len(causal) != 7104:
        raise ValueError("MR032 causal feature schedule differs")
    return causal, commit


def bound_and_gates(grouped, pairs, support, date_count):
    base = grouped["D04"]["baseline"]
    b, c = (pairs[s] for s in SCENARIOS)
    est = b["identified_inference"]["delta"]
    gates = {
        "G01":{s:{"assessability_90pct":r["fully_assessable"]/r["admissions"]>=.9,
                   "protection_20":r["protection_dates"]>=20,
                   "resolved_90pct":r["resolved_D04"]/r["admissions"]>=.9} for s,r in support.items()},
        "G02":{"frozen_entries_calendar_directions_slr":True},
        "G03":{"positive_net":base["known_net"]>0, "expectancy_10":base["expectancy"]>=10,
               "positive_contractual_lower":base["low"]/date_count>0},
        "G04":{"paired_mean_15":est["mean"]>=15, "positive_ci":est["ci_low"]>0,
               "directional_p_lt_05":est["directional_p"] is not None and est["directional_p"]<.05,
               "contractual_lower_15":b["per_date_bounds"]["delta"][0]>=15},
        "G05":{"positive_paired":c["paired_net"]>0,"positive_contractual_lower":c["per_date_bounds"]["delta"][0]>0},
        "G06":{s:{"positive":r["downside"]>0, "positive_contractual_lower":r["per_date_bounds"]["downside"][0]>0}
               for s,r in pairs.items()},
        "G07":{"two_positive_periods":sum(v["paired_net"]>0 for k,v in b["stability"].items()
                                         if k.startswith("period/"))>=2},
        "G08":{"disabled_exact_parity":True,"entry_and_clock_integrity":True,"no_future_inputs":True,
               "no_delayed_exit":True,"supported_actual_debit":True,"costs_exact":True,"immutable_archive":True}}
    status = {k: (all(all(t.values()) for t in v.values()) if k in ("G01","G06") else all(v.values()))
              for k,v in gates.items()}
    downside_status = ("SUPPORTED" if status["G06"] else "NOT SUPPORTED"
                       if any(r["per_date_bounds"]["downside"][1] <= 0 for r in pairs.values())
                       else "INSUFFICIENT SUPPORT")
    return {"gates":{k:"PASS" if v else "FAIL" for k,v in status.items()}, "checks":gates,
            "archive_and_causal_integrity":"PASS","module_support":"PASS" if status["G01"] else "INSUFFICIENT SUPPORT",
            "economic_progression":"INSUFFICIENT SUPPORT" if not status["G01"] else "PASS" if all(status.values()) else "FAIL",
            "downside_reduction":downside_status}


def evaluate():
    run, manifest, freeze = committed_receipt("decisions")
    prior, prior_manifest, parity = committed_receipt("parity")
    source_root, source_manifest, dates, admissions, index, archive, phase, source = verify_source()
    if (dates != manifest["dates"] or dates != prior_manifest["dates"] or
            manifest["source"] != source | {"parity_commit":parity}):
        raise ValueError("frozen causal artifacts do not authenticate against source")
    source["parity_commit"], source["decisions_commit"] = parity, freeze
    key_fields = ("id","scenario")
    decisions = keyed(list(hashed_rows(run,manifest,"frozen-decisions.jsonl.gz")),key_fields)
    traces = keyed(list(hashed_rows(run,manifest,"causal-observations.jsonl.gz")),key_fields)
    originals = keyed(list(hashed_rows(prior,prior_manifest,"parity-ledger.jsonl.gz")),key_fields)
    expected_keys = {(entry[2],s) for entry in admissions.values() if entry for s in SCENARIOS}
    if set(decisions) != expected_keys or traces.keys() != decisions.keys() or originals.keys() != decisions.keys():
        raise ValueError("original or candidate causal identities incomplete")
    checks = {}
    for d, entry in admissions.items():
        if entry is None:
            continue
        for s in SCENARIOS:
            k = entry[2],s
            row = decisions[k]
            if (row["entry"],row["side"],row["id"]) != tuple(entry) or row["day"] != d or not originals[k]["exact"]:
                raise ValueError("entry or original parity changed")
            checks[k] = verify_frame(row, originals[k], traces[k]["observations"], phase,index[d]["index"]["sessionClose"])
    # Opening the retired economic references is deliberately downstream of all causal integrity checks.
    historical, economic = outcome_sources(dates)
    refs = {(r["id"],r["scenario"]):r for r in rows(*historical,"lifecycles.jsonl.gz")
            if (r["id"],r["scenario"]) in expected_keys}
    entries = {d:tuple(a) if a else None for d,a in admissions.items()}
    scope = frozen_d01(entries,refs,economic)
    causal, admission_commit = source_context(dates)
    source["MR032_admission_commit"] = admission_commit
    source["MR025_lifecycles"] = historical[1]["outputs_sha256"]["lifecycles.jsonl.gz"]
    source["MR032_evaluation_manifest"] = digest((economic[0]/"manifest.json").read_bytes())
    parent_names = (*PARENTS, "MR034-early-loss-control", "MR035-valuation-archive-readiness",
                    "MR036-valuation-archive-writer", "MR037-historical-valuation-archive")
    source["parent_report_hashes"] = {s:digest(pinned(BASE, REL.rsplit("/",1)[0]+f"/{s}/report.md")) for s in parent_names}
    source["frozen_entry_risk"] = scope
    risk = {r["day"]:r for r in rows(*economic,"market-ledger.jsonl.gz") if r["book"] == "D01"}
    archived_books = {(r["day"],r["scenario"]):r for r in rows(*economic,"economic-ledger.jsonl.gz") if r["book"]=="D01"}
    books, by_scenario, giveback_rows = defaultdict(list), defaultdict(list), defaultdict(list)
    audit_rows, paired_rows, atlas_diagnostics = [], [], {}
    for d, entry in admissions.items():
        for s in SCENARIOS:
            a = archived_books[d,s]
            row = {"day":d,"book":"D01","side":a["side"],"entry":a["entry"],"id":a["id"],"status":a["status"],
                   "admission":{"entry":a["entry"]} if entry else None}
            strata = list(scope_keys(row,causal))
            feature = causal[d,row["entry"],row["side"]] if entry else None
            if entry:
                key = entry[2],s
                original = refs[key]["outcome"]
                check = checks[key]
                credit = original["credit"]
                position = a["position"]
                span = feature["ranges"]["30"]
                strata.append("admission/relative_buffer/" + binning(position["distance"]/span if span else None,(1,2)))
                old = book_row(row,s,position,original,feature,label={"favorable":bool(risk[d]["capture"])})
                changed = check["changed"]
                if changed:
                    result = decisions[key]["result"]
                    frame = candidate_fields(result,original["explicit_fee"])
                    evt = frame["exit_event"]
                    outcome = original | frame | {"net_credit_ratio":evt["return_on_credit"],
                               "net_risk_ratio":evt["return_on_risk"],"stop_overshoot":None,"stop_overshoot_ratio":None}
                    new = book_row(row | {"book":"D04"},s,position,outcome,feature,
                                   label={"favorable":bool(risk[d]["capture"])})
                else:
                    new = old
                path_data = giveback(archive[key[0]][1],s,original,entry[0],credit)
                trajectory = path_data.pop("original_path")
                giveback_rows[s].append({"day":d, "id":key[0],"scenario":s} | path_data)
                audit_rows.append(check)
                atlas_diagnostics[key] = check, trajectory
            else:
                old = new = book_row(row,s)
                credit, changed = None, False
            if (old["pnl"],old["low"],old["high"]) != (a["pnl"],a["low"],a["high"]):
                raise ValueError("D01 archived contractual accounting changed")
            books["D01",s].append(old)
            books["D04",s].append(new)
            item = paired_day(new,old,changed) | {"day":d, "scenario":s, "id":row["id"], "side":row["side"],
                   "credit":credit,"strata":strata,
                   "D01_exit_reason":old["outcome"]["exit_reason"] if entry else None,
                   "D04_exit_reason":new["outcome"]["exit_reason"] if entry else None}
            by_scenario[s].append(item)
            paired_rows.append(item)
    support = {s:support_summary([r for r in audit_rows if r["scenario"] == s]) for s in SCENARIOS}
    blocks = BlockSummary(dates)
    pairs = {s:comparison(by_scenario[s],blocks) for s in SCENARIOS}
    summaries = {b:{s:book_metrics(books[b,s]) for s in SCENARIOS} for b in ("D01","D04")}
    for s in SCENARIOS:
        if summaries["D01"][s]["known_net"] != scope["outcomes"][s]["known_net"]:
            raise ValueError("frozen D01 original total differs")
        pairs[s]["displaced_original_targets"] = sum(r["changed"] and r["D01_exit_reason"]=="profit_target"
                                                     for r in by_scenario[s])
        pairs[s]["displaced_original_stops"] = sum(r["changed"] and r["D01_exit_reason"]=="stop_loss"
                                                   for r in by_scenario[s])
    progression = bound_and_gates(summaries,pairs,support,len(dates))
    cases = {f"{s}/{c}":next((r["day"] for r in by_scenario[s] if r["id"] and r["category"] == c),None)
             for s in SCENARIOS for c in CATEGORIES}
    for s in SCENARIOS:
        for name, test in (("activated",lambda r:r["activation"]),("disabled",lambda r:r["disabled"]),
                           ("unresolved",lambda r:r["original_unresolved"])):
            cases[f"{s}/{name}"] = next((r["day"] for r in audit_rows if r["scenario"]==s and test(r)),None)
    cases["no-admission"] = next((d for d, a in admissions.items() if not a),None)
    pair_index = {(r["day"],r["scenario"]):r for r in paired_rows}
    publish("evaluation",dates,{"summary.json":{"scope":scope,"support":support,"books":summaries,"paired":pairs,
            "giveback":{s:giveback_summary(giveback_rows[s]) for s in SCENARIOS},"progression":progression},
            "cases.json":cases, "source-reconciliation.json":source},
            {"support-ledger.jsonl.gz":audit_rows,"paired-economic-ledger.jsonl.gz":paired_rows,
             "giveback-ledger.jsonl.gz":[r for s in SCENARIOS for r in giveback_rows[s]],
             "activation-and-intervention.jsonl.gz":[r for r in audit_rows if r["activation"]],
             "unsupported-history.jsonl.gz":[r for r in audit_rows if r["disabled"] or not r["fully_assessable"]]},
            source,CODE,lambda root:render(root,dates,admissions,atlas_diagnostics,traces,pair_index,cases))
