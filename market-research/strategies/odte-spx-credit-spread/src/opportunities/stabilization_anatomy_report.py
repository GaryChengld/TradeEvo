"""Deterministic case selection and charts for MR042 descriptive research."""

from collections import Counter, defaultdict
from hashlib import sha256
from html import escape
from itertools import groupby, product

from displacement_market import dist
from pattern_discovery.stats import PERIODS, chronology
from phase1.data import label
from stabilization_anatomy_causal import COUNTEREXAMPLES, GROUPS, MISSING_CASES, POLARITIES, VIEWS


def rank(mark):
    hh, rest = divmod(mark.at, 3600)
    mm, ss = divmod(rest, 60)
    ascii_key = f"MR042-R0|{mark.day}|{hh:02}:{mm:02}:{ss:02}|CALL"
    return sha256(ascii_key.encode("ascii")).hexdigest(), mark


def pick(cells, candidates):
    log, display = [], defaultdict(list)
    for cell in cells:
        pool = sorted(set(candidates.get(cell, ())), key=rank)
        chosen = pool[0] if pool else None
        log.append({"cell": cell, "eligible": len(pool), "selected": chosen,
                    "digest": rank(chosen)[0] if chosen else None})
        if chosen:
            display[chosen].append(cell)
    return {"selection": log, "display": [{"mark": m, "reasons": display[m]} for m in sorted(display)]}


def representative_cases(joined):
    pools = defaultdict(list)
    fixed = tuple(product(POLARITIES, GROUPS, (p[0] for p in PERIODS))) + tuple(product(POLARITIES, MISSING_CASES))
    for row in joined:
        p = row.anchor.onset.polarity
        if row.joint_group:
            pools[p, row.joint_group, chronology(row.mark.day)].append(row.mark)
        if row.position_id is None:
            pools[p, "no_position"].append(row.mark)
        if row.position_id is not None and row.populations["favorable"] is None:
            pools[p, "pcv2_unknown"].append(row.mark)
        if row.populations["slr"] is None:
            pools[p, "slr_unknown"].append(row.mark)
        if not row.anchor.views[0].complete:
            pools[p, "partial_primary"].append(row.mark)
    return pick(fixed, pools)


def mechanism_review(joined, *, sequence, recognition_rule, invalidation, annotations):
    """Summarize analyst annotations for one description; create no pattern or signal."""
    if not all(s.strip() for s in (sequence, recognition_rule, invalidation)):
        raise ValueError("provide the sequence, causal recognition rule and invalidation")
    index = {r.mark: r for r in joined}
    allowed = {"present", "absent", "unassessable", "disputed"}
    if index.keys() != annotations.keys() or any(v not in allowed for v in annotations.values()):
        raise ValueError("annotations must account for the complete onset cohort")
    pool, supporting, contradictions = defaultdict(list), defaultdict(list), []
    for mark, row in sorted(index.items()):
        status = annotations[mark]
        p = row.anchor.onset.polarity
        favorable, slr = row.populations["favorable"], row.populations["slr"]
        kinds = [kind for kind, flag in zip(COUNTEREXAMPLES, (
            status == "present" and favorable is False, status == "present" and slr is False,
            status == "absent" and favorable is True, status == "absent" and slr is True,
        ), strict=True) if flag]
        for k in kinds:
            pool[p, k].append(mark)
        if kinds:
            contradictions.append({"mark": mark, "kinds": kinds, "joint": row.joint_group})
        if status == "present":
            supporting[chronology(mark.day)].append(mark)
    counts = {p: {"present_marks": len(supporting[p]), "present_dates": len({m.day for m in supporting[p]})}
              for p, _, _ in PERIODS}
    return {"sequence": sequence, "recognition_rule": recognition_rule, "invalidation": invalidation,
            "annotations": [{"mark": m, "status": s} for m, s in sorted(annotations.items())],
            "support_by_period": counts, "distinct_present_dates": len({m.day for g in supporting.values() for m in g}),
            "recurrence_screen": sum(bool(v["present_dates"]) for v in counts.values()) >= 2,
            "contradictions": contradictions, "counterexample_cases": pick(product(POLARITIES, COUNTEREXAMPLES), pool),
            "joint_outcomes_when_present": dict(sorted(Counter(
                index[m].joint_group or "unknown" for m in index if annotations[m] == "present").items())),
            "disposition": "requires separate human review"}


def path_row(anchor):
    series = {}
    for view in anchor.views:
        series[view.name] = {"expected": len(view.slots), "observed": view.observed, "complete": view.complete,
                             "missing": view.missing, "first_available": view.first_available}
        if view.complete:
            high = max(view.slots, key=lambda s: s.ohlc[1])
            low = min(view.slots, key=lambda s: s.ohlc[2])
            series[view.name].update({"first_high_elapsed": high.elapsed, "first_low_elapsed": low.elapsed,
                                      "high_relative": high.ohlc[1]-anchor.anchor_close,
                                      "low_relative": low.ohlc[2]-anchor.anchor_close})
    return {"mark": anchor.mark, "polarity": anchor.onset.polarity, "prior_bp": anchor.onset.prior_bp,
            "opening_complete": anchor.onset.opening_complete, "views": series}


def path_anatomy(joined):
    ordered = sorted(joined, key=lambda r: r.mark)
    rows = [path_row(r.anchor) | {"joint_group": r.joint_group, "risk_support": r.risk_support} for r in ordered]
    slices = []
    for p, g in product(POLARITIES, (*GROUPS, None)):
        group = [r for r in rows if r["polarity"] == p and r["joint_group"] == g]
        slices.append({"polarity": p, "joint_group": g, "anchors": len(group),
                       "views": {v: {"complete": sum(r["views"][v]["complete"] for r in group),
                                     **{field: dist(r["views"][v].get(field) for r in group)
                                        for field in ("first_high_elapsed", "first_low_elapsed",
                                                      "high_relative", "low_relative")}} for v in VIEWS}})
    return {"anchors": rows, "path_summaries": slices}


def chart_domain(anchors, view_index):
    view = VIEWS[view_index]
    visible = [(s, a.anchor_close) for a in anchors if a.anchor_close is not None
               for s in a.views[view_index].slots if s.ohlc is not None]
    rel = [v - close for s, close in visible for v in s.ohlc]
    start = (-1800, -3600, min((s.elapsed for s, _ in visible), default=-300))[view_index]
    lo, hi = min(rel, default=-1), max(rel, default=1)
    return view, min(start, -300), min(0, lo), max(0, hi) if lo != hi else hi+1


def svg(anchor, view_index, domain):
    name, start, lo, hi = domain
    view = anchor.views[view_index]
    def x(t):
        return 68 + 590*(t-start)/(-start)
    def y(v):
        return 20 + 150*(hi-v)/(hi-lo)
    out = [f"<svg viewBox='0 0 680 214' role='img' aria-label='{name} minute or session SPX view'>",
           "<rect x='68' y='20' width='590' height='150' fill='#f6f8fa'/>"]
    for a, b, color in ((-1800, -300, "#e1ebf5"), (-300, 0, "#f5ebdb")):
        if b > start:
            left, right = x(max(a, start)), x(b)
            out.append(f"<rect x='{left:.2f}' y='20' width='{right-left:.2f}' height='150' fill='{color}'/>")
    out.append(f"<path d='M68 {y(0):.2f}H658 M658 20V170' stroke='#6e7781'/>")
    if anchor.anchor_close is not None:
        close = anchor.anchor_close
        for supported, slots in groupby(view.slots, lambda s: s.ohlc is not None):
            if not supported:
                continue
            points = []
            for s in slots:
                op, high, low, last = s.ohlc
                xx = x(s.elapsed)
                out.append(f"<path d='M{xx:.2f} {y(high-close):.2f}V{y(low-close):.2f} "
                           f"M{xx-3:.2f} {y(op-close):.2f}H{xx:.2f}' stroke='#7992a8'/>")
                points.append(f"{xx:.2f},{y(last-close):.2f}")
                out.append(f"<circle cx='{xx:.2f}' cy='{y(last-close):.2f}' r='2' fill='#195779'/>")
            out.append(f"<polyline points='{' '.join(points)}' fill='none' stroke='#195779'/>")
    out.append(f"<text x='5' y='24' font-size='12'>{hi:+.2f}</text><text x='5' y='171' font-size='12'>{lo:+.2f}</text>"
               f"<text x='68' y='190' font-size='12'>{start/60:g} min</text><text x='601' y='190' font-size='12'>Anchor</text>"
               f"<text x='68' y='208' font-size='12'>{view.observed}/{len(view.slots)} observed; relative SPX points</text></svg>")
    return "".join(out)


def case_charts(joined, cases, timing=None):
    index = {r.mark: r for r in joined}
    selected = [index[r["mark"]] for r in cases["display"]]
    domains = [chart_domain([r.anchor for r in selected], i) for i in range(len(VIEWS))]
    links = defaultdict(list)
    for item in (timing or {}).get("onset_links", ()):
        links[item["anchor"]].append((item["window"].population, item["window"].identity, item["relation"]))
    charts = ["<!doctype html><meta charset='utf-8'><title>MR042 representative cases</title>",
              "<h1>MR042 representative cases</h1><p>Shading identifies the inherited prior leg and final five minutes. "
              "Charts end at the anchor. Gaps mark unavailable observations.</p>"]
    for row in selected:
        mark = row.mark
        charts.append(f"<section><h2>{escape(mark.day)} {escape(label(mark.at))} ET</h2>")
        for i, name in enumerate(VIEWS):
            charts.append(f"<h3>Causal SPX view: {name}</h3>" + svg(row.anchor, i, domains[i]))
        outcome = [(k, v) for k, v in row.populations.items()]
        payoff = [(k, v["pnl"]) for k, v in sorted(row.pricing.items())]
        charts.append("<h3>Retrospective archive</h3><p>" +
                      escape(f"Group {row.joint_group}; {row.risk_support}; {outcome}; "
                             f"payoffs {payoff}; exact links {links[mark]}") + "</p></section>")
    return "\n".join(charts) + "\n"
