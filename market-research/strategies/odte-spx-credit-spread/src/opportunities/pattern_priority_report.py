"""MR040 retrospective reporting for a frozen causal ledger and validated archive."""

from collections import Counter, defaultdict
from dataclasses import asdict
import json

from displacement_market import dist
from multi_horizon_matches import adverse, diff, tails
from multi_horizon_paths import PRIMARY
from pattern_discovery.stats import BlockSummary, holm, share
from pattern_priority_archive import POPULATIONS, SCENARIOS
from pattern_priority_causal import FAMILIES, SIDES, Mark

BAND = 15 * 60


def window_summary(windows, episodes, observations, family):
    by_date = defaultdict(list)
    for episode in episodes:
        first = episode.members[0]
        by_date[first.day, first.side].append(episode)
    output = []
    for window in windows:
        first, last = window.members[0], window.members[-1]
        members = set(window.members)
        states = [(mark, observations[mark].tag(family).value) for mark in window.members]
        covered = tuple(mark for mark, value in states if value is True)
        missing = tuple(mark for mark, value in states if value is None)
        links = []
        for episode in by_date[first.day, first.side]:
            start = episode.members[0]
            overlap = tuple(m for m in episode.members if m in members)
            if not overlap and not first.at - BAND <= start.at <= last.at + BAND:
                continue
            timing = ("before" if start.at < first.at else "at" if start == first else
                      "after" if start.at > last.at else "during")
            links.append({"start": start, "timing": timing, "from_onset_seconds": start.at - first.at,
                          "after_expiration_seconds": start.at-last.at if timing == "after" else None,
                          "members_remaining": sum(m.at >= start.at for m in window.members),
                          "exact_overlap": overlap, "left_censored": episode.left_censored,
                          "right_censored": episode.right_censored})
        nearby = [observations.get(Mark(first.day, t, first.side))
                  for t in range(first.at-BAND, last.at+BAND+1, 300)]
        timing_censored = any(r is None or r.tag(family).value is None for r in nearby)
        output.append({"window":window, "covered":covered, "unknown":missing,
                       "onset":first in covered, "first_overlap":covered[0] if covered else None,
                       "first_overlap_seconds":covered[0].at-first.at if covered else None,
                       "timing":links[0]["timing"] if links else "censored" if timing_censored else "none",
                       "timing_censored":timing_censored, "recognitions":links})
    return output


def count_windows(rows):
    dates = {r["window"].members[0].day for r in rows}
    covered = [r for r in rows if r["covered"]]
    assessed = [r for r in rows if len(r["unknown"]) < len(r["window"].members)]
    unknown = [r for r in rows if r["unknown"]]
    covered_dates = {r["window"].members[0].day for r in covered}
    assessed_dates = {r["window"].members[0].day for r in assessed}
    potentially_covered = {r["window"].members[0].day for r in unknown} | covered_dates
    onset = [r for r in covered if r["onset"]]
    later = [r for r in covered if not r["onset"]]
    return {"marks":sum(len(r["covered"]) for r in rows), "windows":len(covered),
            "dates":len(covered_dates), "all_opportunity_dates":len(dates), "all_windows":len(rows),
            "assessable_windows":len(assessed), "assessable_dates":len(assessed_dates),
            "relative_dates":share(len(covered_dates),len(assessed_dates)),
            "relative_windows":share(len(covered),len(assessed)),
            "wholly_unknown_dates":len(dates-assessed_dates),
            "partially_assessed_dates":len({r["window"].members[0].day for r in unknown} & assessed_dates),
            "unassessable_marks":sum(len(r["unknown"]) for r in rows),
            "relative_marks":share(sum(len(r["covered"]) for r in rows),
                                    sum(len(r["window"].members)-len(r["unknown"]) for r in rows)),
            "onset_windows":len(onset), "onset_dates":len({r["window"].members[0].day for r in onset}),
            "later_only_windows":len(later), "later_overlap_dates":len({r["window"].members[0].day for r in later}),
            "upper_dates":len(potentially_covered),
            "upper_windows":sum(bool(r["covered"] or r["unknown"]) for r in rows),
            "recognition":dict(Counter(r["timing"] for r in rows))}


def occurrence(marks, episodes, labels, population):
    values = [labels[m][population] for m in marks]
    states = Counter(values)
    event_states = Counter()
    for episode in episodes:
        outcomes = [labels[m][population] for m in episode.members]
        event_states[True if True in outcomes else None if None in outcomes else False] += 1
    return {"true":states[True], "false":states[False], "unknown":states[None],
            "mark_rate":share(states[True],states[True]+states[False]),
            "assessed_dates":len({m.day for m in marks if labels[m][population] is not None}),
            "positive_episodes":event_states[True], "negative_episodes":event_states[False],
            "unknown_episodes":event_states[None],
            "episode_rate":share(event_states[True], event_states[True]+event_states[False])}


def matched(pairs, index, archive, blocks):
    links = [(archive.labels[p.exposed] | {"day":p.exposed.day},
              archive.labels[p.reference] | {"day":p.reference.day}) for p in pairs]
    opportunity = {}
    for population in POPULATIONS:
        report = diff(links, lambda row: row[population], blocks)
        outcomes = [(a[population], b[population]) for a,b in links if None not in (a[population],b[population])]
        report.update(exposed_rate=share(sum(a for a,_ in outcomes),len(outcomes)),
                      reference_rate=share(sum(b for _,b in outcomes),len(outcomes)))
        opportunity[population] = report
    market = [(archive.risk[p.exposed], archive.risk[p.reference]) for p in pairs]
    common = [(a,b) for a,b in market if a["label"]["complete"] and b["label"]["complete"]]
    risk = {"delayed":diff(common, lambda r:r["label"]["delayed_unconditional"], blocks),
            "slr":diff(common, lambda r:r["label"]["slr"], blocks),
            "excursion":{h:{"effect":diff(market, lambda r:adverse(r,h), blocks),
                            "exposed":dist([adverse(a,h) for a,b in market if None not in (adverse(a,h),adverse(b,h))]),
                            "reference":dist([adverse(b,h) for a,b in market if None not in (adverse(a,h),adverse(b,h))])}
                         for h in PRIMARY},
            "tail":{h:tails(common,h,blocks) for h in ("60","120")}}
    economic = {}
    for scenario in SCENARIOS:
        def outcome(mark):
            return archive.prices.get(mark, {}).get(scenario, {})
        compared = [(outcome(p.exposed) | {"day":p.exposed.day},
                     outcome(p.reference) | {"day":p.reference.day}) for p in pairs]
        resolved = [(a,b) for a,b in compared if a.get("resolved") and b.get("resolved")]
        economic[scenario] = {"payoff":diff(resolved,lambda r:r["pnl"],blocks),
                              "stop":diff(resolved,lambda r:r["exit_reason"]=="stop_loss",blocks),
                              "downside":diff(resolved,lambda r:max(0,-r["pnl"]),blocks),
                              "loss_severity":[dist([pair[i]["pnl"] for pair in resolved if pair[i]["pnl"] < 0])
                                               for i in (0,1)],
                              "unresolved_exposed":sum(bool(a.get("assessment_status")) and not a["resolved"] for a,_ in compared),
                              "unresolved_reference":sum(bool(b.get("assessment_status")) and not b["resolved"] for _,b in compared)}
    return {"opportunity":opportunity,"risk":risk,"economics":economic,
            "matched_pairs":len(pairs),"unique_references":len({p.reference for p in pairs}),
            "balance":{name:dist([p.gaps[i] for p in pairs]) for i,name in enumerate(("location","range15","range30"))},
            "clock_gap_seconds":dist([p.clock_gap for p in pairs]),
            "signed_balance":{name:dist([getattr(index[p.exposed], name)-getattr(index[p.reference], name) for p in pairs])
                              for name in ("location","range15","range30")}}


def supported(result):
    return result["pairs"] >= 30 and result["sessions"] >= 20


def screen(favorable, stable, occurrences, economic, risk):
    enough = {"occurrences":occurrences["true"]+occurrences["false"] >= 50 and occurrences["assessed_dates"] >= 30,
              "quality_pairs":supported(favorable), "risk_pairs":supported(risk["slr"])}
    enough.update({s+"_pairs":supported(economic[s]["payoff"]) for s in SCENARIOS})
    failures = []
    if enough["quality_pairs"] and favorable["mean"] < 0:
        failures.append("matched favorable rate lower")
    for scenario in SCENARIOS:
        if enough[scenario+"_pairs"] and economic[scenario]["payoff"]["mean"] <= -10:
            failures.append(scenario+" material payoff deterioration")
    if enough["risk_pairs"]:
        tail = risk["tail"]
        if any(tail[h]["p95"] >= 5 for h in ("60","120")) or tail["120"]["over"]["30"]["mean"] >= .05:
            failures.append("material adverse tail deterioration")
    concerns = []
    if stable["mean"] is None:
        concerns.append("stable robust correspondence unsupported")
    elif stable["mean"] < 0:
        concerns.append("matched stable robust correspondence weaker")
    if stable["ci_low"] is not None and stable["ci_low"] < -.05:
        concerns.append("stable robust interval includes material deterioration")
    return {"status":"INSUFFICIENT SUPPORT" if not all(enough.values()) else "FAIL" if failures else "PASS",
            "support":enough,"failures":failures,"quality_concerns":concerns}


def coverage_key(row, upper=False):
    favor, robust = (row["coverage"][p] for p in ("favorable","stable_robust"))
    d, w = ("upper_dates","upper_windows") if upper else ("dates","windows")
    return favor[d], robust[d], favor[w], robust[w]


def prioritize(rows):
    eligible = sorted((r for r in rows if r["stage_a"]["status"]=="PASS"), key=coverage_key, reverse=True)
    for row in eligible:
        row["stage_b_rank"] = 1 + sum(coverage_key(a) > coverage_key(row) for a in eligible)
    if not eligible:
        return {"candidate":None,"reason":"no Stage A pass"}
    first, *others = eligible
    if any(coverage_key(row) == coverage_key(first) for row in others):
        return {"candidate":None,"reason":"credible coverage tie"}
    if any(coverage_key(row, upper=True) >= coverage_key(first) for row in others):
        return {"candidate":None,"reason":"unresolved recognition support can erase lead"}
    return {"candidate":(first["family"],first["side"]),"reason":"largest credible exact opportunity coverage"}


def evaluate(ledger, archive, dates):
    """Attach outcomes only to an already prepared causal ledger."""
    index = {r.mark:r for r in ledger.observations}
    if index.keys() != archive.labels.keys() or set(dates) != {m.day for m in index} or list(dates) != sorted(set(dates)):
        raise ValueError("causal, archive and date identities must agree")
    blocks = BlockSummary(dates)
    decisions, timing = [], []
    for family in FAMILIES:
        for side in SIDES:
            sample = [r for r in ledger.observations if r.mark.side == side]
            exposed = [r for r in sample if r.tag(family).value is True]
            runs = [e for e in ledger.episodes if e.family==family and e.members[0].side==side]
            links = [p for p in ledger.pairs if p.family==family and p.exposed.side==side]
            windows = [w for w in archive.opportunities if w.members[0].side==side]
            linked = window_summary(windows,runs,index,family)
            timing.extend(dict(r,family=family,side=side) for r in linked)
            coverage = {p:count_windows([r for r in linked if r["window"].population==p]) for p in POPULATIONS}
            occurrences = {p:occurrence([r.mark for r in exposed],runs,archive.labels,p) for p in POPULATIONS}
            diagnostics = matched(links,index,archive,blocks)
            quality = diagnostics["opportunity"]
            opening = {str(complete):{"scheduled_dates":len({r.mark.day for r in sample if r.opening_complete==complete}),
                       "assessable_dates":len({r.mark.day for r in sample if r.opening_complete==complete and r.tag(family).value is not None}),
                       "occurrence_dates":len({r.mark.day for r in exposed if r.opening_complete==complete})}
                       for complete in (False,True)}
            polarity = defaultdict(list)
            for row in exposed:
                tag = row.tag(family)
                polarity[tag.prior,tag.polarity,tag.boundary].append(row.mark)
            polarity_table = [{"prior":prior,"polarity":event,"boundary":edge,"marks":len(marks),
                               "dates":len({m.day for m in marks}),
                               "opportunity":{p:sum(archive.labels[m][p] is True for m in marks) for p in POPULATIONS}}
                              for (prior,event,edge),marks in sorted(polarity.items(),key=lambda pair:str(pair[0]))]
            gate = screen(quality["favorable"],quality["stable_robust"],occurrences["favorable"],
                          diagnostics["economics"],diagnostics["risk"])
            decisions.append({"family":family,"side":side,"assessable_dates":len({r.mark.day for r in sample
                              if r.tag(family).value is not None}),"occurrence_dates":len({r.mark.day for r in exposed}),
                              "occurrences":occurrences,"coverage":coverage,"opening":opening,"polarity":polarity_table,
                              "unmatched_exposed":len(exposed)-len(links),
                              "construction_status":dict(Counter(archive.construction[r.mark] for r in exposed)),
                              "stage_a":gate,"stage_b_rank":None,"diagnostics":diagnostics})
    stable = [r["diagnostics"]["opportunity"]["stable_robust"] for r in decisions]
    family = [{"p_normal_block":1 if x["p_normal_block"] is None else x["p_normal_block"]} for x in stable]
    holm(family)
    for item, adjusted in zip(stable,family):
        item["holm_p"] = adjusted["holm_p"] if item["p_normal_block"] is not None else None
    overlap = Counter((row.mark.side,tuple(f for f in FAMILIES if row.tag(f).value is True),
                       tuple(f for f in FAMILIES if row.tag(f).value is None)) for row in ledger.observations)
    winner = prioritize(decisions)
    window_tags = defaultdict(set)
    for row in timing:
        if row["covered"]:
            w = row["window"]
            window_tags[w.population, row["side"], w.identity].add(row["family"])
    window_overlap = Counter((pop, side, tuple(f for f in FAMILIES if f in tags))
                             for (pop,side,_),tags in window_tags.items())
    return {"decisions":decisions,"recommendation":winner,"recognition":timing,
            "mark_overlap":[{"side":s,"true":t,"unknown":u,"count":n} for (s,t,u),n in sorted(overlap.items())],
            "window_overlap":[{"population":p,"side":s,"patterns":f,"windows":n}
                              for (p,s,f),n in sorted(window_overlap.items())]}


def canonical_bytes(value):
    """Encode causal or retrospective artifacts separately for reproduction."""
    return (json.dumps(value, default=asdict, sort_keys=True, allow_nan=False) + "\n").encode("utf-8")
