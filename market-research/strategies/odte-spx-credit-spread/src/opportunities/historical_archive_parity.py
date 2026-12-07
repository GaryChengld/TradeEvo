"""Compare chronological replay with independently opened exact historical references."""
from collections import Counter, defaultdict
from math import fsum

from archive_readiness_audit import HORIZONS
from historical_archive_legacy import SCENARIOS
from practical_source import rows
from run_mr013_market import digest


def compare_mark(credit, transformed, expected, kind):
    if transformed is None:
        return "UNSUPPORTED", None
    debit = float(transformed)
    observed = 2 * credit - debit if kind == "headroom" else debit
    if observed != expected:
        return "DIFFERENT", observed
    return ("STORED_HEADROOM_EXACT" if kind == "headroom" else "EXACT"), observed


def candidate_fields(actual, fee):
    event, credit = actual["event"], actual["credit_points"]
    resolved = actual["status"] != "unassessable"
    assessment = ("resolved" if resolved else "entry_ineligible" if credit is None else
                  "missing_exit_mark" if not event else "ambiguous_exit" if event["ambiguous"]
                  else "pricing_gap_unassessable")
    return {"credit":credit,"status":actual["status"],"resolved":resolved,"assessment_status":assessment,
            "exit_event":event,"explicit_fee":fee,"exit_reason":event["reason"] if resolved else None,
            "hold":event["hold_minutes"] if resolved else None,"pnl":event["net_pnl_dollars"] if resolved else None,
            "gross":event["gross_pnl_dollars"] if resolved else None}


def compare_life(actual, original, fee):
    candidate = candidate_fields(actual, fee)
    differences = {k:{"original":original[k],"replay":v} for k,v in candidate.items() if v != original[k]}
    if candidate["exit_event"] is not None and original["exit_event"] is not None:
        differences.pop("exit_event",None)
        new, old = candidate["exit_event"], original["exit_event"]
        for name in sorted(new.keys() | old.keys()):
            if name not in old or name not in new or old[name] != new[name]:
                differences["exit_event."+name] = {"original":old.get(name), "replay":new.get(name)}
    return differences, candidate


def frozen_d01(admissions, reference, economic):
    risk = [r for r in rows(*economic,"market-ledger.jsonl.gz") if r["book"] == "D01"]
    if len(risk) != 148 or [r["day"] for r in risk] != list(admissions):
        raise ValueError("D01 market ledger calendar mismatch")
    for row in risk:
        key = admissions[row["day"]]
        if key != ((row["entry"], row["side"], row["id"]) if row["id"] else None):
            raise ValueError("D01 SLR position identity differs")
    if sum(r["capture"] == 1 for r in risk) != 49 or any(r["capture"] is None for r in risk):
        raise ValueError("frozen D01 SLR differs")
    items = [r for r in rows(*economic, "economic-ledger.jsonl.gz") if r["book"] == "D01"]
    totals = {}
    for scenario, resolved, expected in (("baseline",142,1286.15),("conservative",141,-7441.56)):
        group = [r for r in items if r["scenario"] == scenario]
        if [r["day"] for r in group] != list(admissions):
            raise ValueError("frozen D01 economics schedule differs")
        for r in group:
            key = admissions[r["day"]]
            if key:
                if (r["entry"],r["side"],r["id"]) != key or r["outcome"] != reference[r["id"],scenario]["outcome"]:
                    raise ValueError("exact frozen D01 reference differs")
            elif r["id"] or r["pnl"] != 0:
                raise ValueError("known no-trade date differs")
        known = [r["pnl"] for r in group if r["id"] and r["pnl"] is not None]
        if len(known) != resolved or round(fsum(known),2) != expected:
            raise ValueError("rounded published D01 parent census differs")
        totals[scenario] = {"resolved":resolved,"unresolved":143-resolved,"known_net":fsum(known)}
    return {"scheduled_dates":148,"admissions":143,"captures":49,"slr_precision":49/143,"outcomes":totals}


def audit(caps, stored, replay, historical, economics, admissions):
    refs = {(r["id"],r["scenario"]):r for r in rows(*historical,"lifecycles.jsonl.gz") if r["id"] in caps}
    if len(refs) != 2 * len(caps):
        raise ValueError("archived scenario identities differ")
    frozen = frozen_d01(admissions, refs, economics)
    marks, life, capability = [], [], defaultdict(Counter)
    recovered, unique = Counter(), defaultdict(set)
    for ident, p in sorted(caps.items()):
        definition, records, _ = stored[ident]
        by_clock = {r["availableAt"]:r for r in records}
        for scenario in SCENARIOS:
            archived = refs[ident,scenario]
            f = archived["outcome"]
            position = p["geometry"]
            if (archived["day"], archived["side"], archived["entry"], f["candidate_id"]) != (
                    p["day"],p["side"],p["entry"],ident+"/"+scenario):
                raise ValueError("retrospective identity differs")
            entry = next(s for s in definition["entryScenarioRecords"] if s["scenarioId"] == scenario)
            fee, credit = float(entry["transactionCostConfiguration"]["roundTripCost"]), float(entry["adjustedEntryCredit"])
            vals = {r["availableAt"]: next(s["adjustedLiquidationDebit"] for s in r["scenarioValuations"]
                                          if s["scenarioId"] == scenario) for r in records}
            start, end = p["entry"], archived["end"]
            comparable = [(start, "entry_credit", entry["adjustedEntryCredit"], f["credit"])]
            head = dict(archived["headroom"])
            if len(head) != len(archived["headroom"]):
                raise ValueError("duplicate retained headroom mark")
            comparable += [(t,"headroom",vals.get(t),h) for t,h in sorted(head.items())]
            if end is not None:
                comparable += [(end,"exit_debit",vals.get(end),f["exit_event"]["debit_points"])]
            for at, kind, transformed, expected in comparable:
                status, actual = compare_mark(credit,transformed,expected,kind)
                marks.append({"id":ident,"day":p["day"],"scenario":scenario,"at":at,"kind":kind,"status":status,
                              "stored":expected,"transformedComparable":actual})
            differences, actual = compare_life(replay[ident,scenario], f, fee)
            life.append({"id":ident,"day":p["day"],"scenario":scenario,"expected":{k:f[k] for k in actual},
                         "replayed":actual,"differences":differences})
            prefix_close = prefix_interval = True
            horizon = {start+seconds:name for name,seconds in HORIZONS.items()}
            for t,row in by_clock.items():
                raw = row["rawSpreadDebit"] is not None
                interval = row["intervalValuationSupport"]["status"] == "SUPPORTED"
                past = end is not None and t>end
                old = t in head or t == start and f["credit"] is not None
                cause = ("after_original_exit" if past else
                         "active_deadline_omission" if end is not None and t<end and f["exit_reason"]=="deadline_liquidation"
                         else "other_retention_or_unknown")
                if raw and not old:
                    recovered[scenario,cause] += 1
                    unique[cause].add((ident,t))
                prefix_close &= raw
                prefix_interval &= raw and (interval or t in (start,p["deadline"]))
                hs = ([horizon[t]] if t in horizon else []) + (["deadline"] if t == p["deadline"] else [])
                for cohort in ("ALL",p["side"]):
                    for h in hs:
                        counts = capability[cohort,scenario,h]
                        counts.update({"expected":1,"physical":1,"original_adjusted_entry_or_close":int(old),
                                       "raw_close":int(raw),"adjusted_close":int(vals[t] is not None),
                                       "raw_interval":int(interval),"adjusted_interval":int(interval),
                                       "close_prefix":int(prefix_close),"required_interval_prefix":int(prefix_interval)})
    summary = {"frozenD01":frozen, "markStatus":dict(Counter(r["status"] for r in marks)),
               "lifecycleComparisons":len(life), "lifecycleDifferences":sum(bool(r["differences"]) for r in life),
               "recoveredScenarioSlots":{"/".join(k):v for k,v in sorted(recovered.items())},
               "recoveredDistinctPositionClocks":{k:len(v) for k,v in sorted(unique.items())},
               "capability":{"/".join(k):dict(v) for k,v in sorted(capability.items())}}
    return marks, life, summary
