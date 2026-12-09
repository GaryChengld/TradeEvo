"""MR043 authorized causal-only historical audit. This runner has no outcome loader."""

from argparse import ArgumentParser
from collections import Counter, defaultdict
from dataclasses import asdict
from datetime import datetime, timezone
import json
from uuid import uuid4

from call_location_readiness import scope
from context_signals.source import market_inputs, profile
from displacement_market import dist
from feature_analysis.features import OR_SLOTS, bp, early_bars
from morning.audit import SHARED_RESEARCH, SOURCE
from opening_range import valid_candle
from pattern_discovery.stats import chronology
from pattern_priority_attribution import frozen_causal
from pattern_priority_causal import CLOCKS, DELAY, Mark, Tag
from pattern_priority_historical import BASE, MR015, PREFIX, REPO, causal_parent, checked_rows
from pattern_priority_report import canonical_bytes
from phase1.data import BAR, clock, label
from practical_selection import label_segment
from pullback_development_causal import (
    MIN_DATES, MIN_MARKS, NOON, REPRESENTATIVE_RULE, SPEC_SHA256, Event, follow, project_frozen, summarize,
)
from run_mr013_market import digest, tape

STUDY = "MR043-ccs-pullback-development"
STRATEGY = REPO / PREFIX
ROOT = SHARED_RESEARCH / STUDY / "runs"
APPROVED = {
    "src/opportunities/pullback_development_causal.py":
        "b065cebf0c7d0dda2992646d617d903b051b0629a31fda72f6aa05d34f8b14dc",
    "src/opportunities/pullback_development_outcomes.py":
        "4a4f5a7881b3c97a0ba4450a06c4f2527d743dedecb0feb3b8a146bfa428664c",
    "tests/test_mr043_pullback_development.py":
        "d84710d2c0be00ea2b10de356378b76cd9331cdc5cbd07d2627bb643c83afb1c",
}


def implementation():
    observed = {p: digest((STRATEGY/p).read_bytes()) for p in APPROVED}
    if observed != APPROVED:
        raise ValueError("synthetically verified MR043 implementation differs")
    name = "src/opportunities/pullback_development_historical.py"
    return observed | {name: digest((STRATEGY/name).read_bytes())}


def inputs():
    spec = (STRATEGY/"studies"/STUDY/"specification.md").read_bytes()
    if digest(spec) != SPEC_SHA256:
        raise ValueError("MR043 specification differs")
    dates, attestations = market_inputs()
    scope(dates)
    ledger, receipt = frozen_causal(dates)
    profiles = {d: attestations[d]["daily_sha256"] for d in dates}
    mr015 = causal_parent(MR015, dates, profiles)
    paths = checked_rows(MR015, mr015, "pre-entry-paths.jsonl.gz", dates)
    grids, closes = {}, {}
    for d in dates:
        raw, metadata = profile(d, attestations[d])
        closes[d] = clock(metadata["session_close_et"])
        grids[d] = {t: {"at": row["at"], "candle": row["candle"]}
                    for t, row in raw.items() if t <= CLOCKS[-1]}
    source = {"MR001": {"run_id": SOURCE.name, "daily_profile_sha256": profiles,
                        "authenticated_session_closes": closes},
              "MR015": mr015[2],
              "MR040": {"receipt_sha256": receipt["freeze_sha256"], "runs": receipt["receipt"]["runs"],
                        "outputs_sha256": receipt["receipt"]["outputs_sha256"]}}
    return spec, dates, ledger, grids, {d:min(NOON,close) for d,close in closes.items()}, paths, source


def inspect_slot(grid, nominal, decision):
    """Independent projection of information observed by a specific decision clock."""
    row = grid.get(nominal)
    if row is None:
        return None, "slot_absent"
    available = row.get("at")
    if type(available) is not int or available < nominal:
        return None, "invalid_availability"
    if available > decision:
        return None, "not_available"
    if not row.get("candle"):
        return None, "missing_candle"
    try:
        valid_candle(row, nominal)
    except (KeyError, TypeError, ValueError):
        return None, "invalid_candle"
    return row, None


def source_parity(ledger, grids, snapshots):
    counts = Counter()
    by_mark = {r.mark:r for r in ledger.observations}
    for row in sorted((r for r in ledger.observations if r.mark.side == "CALL"), key=lambda r:r.mark):
        d, at, n = row.mark.day, row.mark.at, row.nominal
        grid = grids[d]
        history = [inspect_slot(grid,t,at)[0] for t in range(n-6*BAR,n+BAR,BAR)]
        reconstructed = Tag(None)
        if all(history):
            closes = [r["candle"]["spx"] for r in history]
            prior, last = bp(closes[-2], closes[0]), bp(closes[-1], closes[-2])
            reconstructed = Tag(abs(prior)>=10 and abs(last)>=5 and prior*last<0,
                                (prior>0)-(prior<0), (last>0)-(last<0), at)
        if (row.tag("pullback") != reconstructed
                or by_mark[Mark(d,at,"PUT")].tag("pullback") != reconstructed
                or row.opening_complete != (sum(x["at"] <= at for x in early_bars(grid)) == OR_SLOTS)):
            raise ValueError(f"independent Pullback, polarity or opening parity differs at {d}/{at}")
        counts["shared_marks"] += 1
        tape = snapshots[d,at]["observations"]
        if [b["nominal"] for b in tape] != list(range(n-9*BAR,n+BAR,BAR)):
            raise ValueError("MR015 pre-entry inventory differs")
        for old in tape:
            r = grid.get(old["nominal"])
            visible = r is not None and r["at"] <= at
            if (old["available_at"],old["candle"]) != (r["at"],r["candle"]) if visible else (
                    old["available_at"] is not None or old["candle"] is not None):
                raise ValueError(f"MR015 causal OHLC or availability differs at {d}/{at}/{old['nominal']}")
            counts["MR015_slot_checks"] += 1
            counts["MR015_supported_OHLC_checks"] += old["candle"] is not None
    return dict(counts)


def audit_lifecycles(causal, parent, grids, cutoffs):
    rows = {r.mark:r for r in parent.observations}
    checks = Counter()
    for s in causal.setups:
        d, at = s.origin.day, s.origin.at
        n = at-DELAY
        grid, cutoff = grids[d], cutoffs[d]
        prev = rows.get(Mark(d,at-BAR,"CALL"))
        tag, predecessor = rows[s.origin].tag("pullback"), prev.tag("pullback") if prev else None
        if s.episode.left_censored:
            if s.events != (Event("censored",at,n,reason="left_censored_origin"),) or s.confirmation:
                raise ValueError(f"censored origin gained a lifecycle at {s.origin}")
            checks["left_censored_origins"] += 1
            continue
        observed = [inspect_slot(grid,t,at) for t in range(n-6*BAR,n+BAR,BAR)]
        missing = next(((n-6*BAR+i*BAR, reason) for i,(_,reason) in enumerate(observed) if reason), None)
        if missing:
            t, reason = missing
            expected = [Event("censored",at,t,reason="setup_history_"+reason)]
        elif observed[-1][0]["at"] != at:
            expected = [Event("censored",at,n,observed[-1][0]["at"],reason="setup_availability_mismatch")]
        else:
            start, setup = observed[0][0], observed[-1][0]
            levels = (setup["candle"]["low" if s.polarity == -1 else "high"], start["candle"]["spx"])
            if (s.rejection_level,s.invalidation_level,s.level_clocks) != (
                    *levels,(n,setup["at"],n-6*BAR,start["at"])):
                raise ValueError(f"frozen reference levels differ at {s.origin}")
            reject, invalidate = levels
            value = setup["candle"]["spx"]
            expected = [Event("setup",at,n,setup["at"],value)]
            def breaks_origin(close):
                return close >= invalidate if s.polarity == -1 else close <= invalidate
            def rejects(close):
                return close < reject if s.polarity == -1 else close > reject
            if breaks_origin(value):
                expected.append(Event("invalidated",at,n,setup["at"],value,"full_retracement"))
            else:
                for tick in CLOCKS:
                    decision = tick+DELAY
                    if not at < decision < cutoff:
                        continue
                    r, reason = inspect_slot(grid,tick,decision)
                    if reason:
                        expected.append(Event("censored",decision,tick,reason=reason))
                        break
                    close = r["candle"]["spx"]
                    state, reason = ("invalidated","full_retracement") if breaks_origin(close) else (
                        ("confirmed",None) if rejects(close) else ("developing",None))
                    expected.append(Event(state,decision,tick,r["at"],close,reason))
                    if state != "developing":
                        break
                else:
                    expected.append(Event("expired",cutoff,reason="observation_boundary"))
        if tuple(expected) != s.events:
            raise ValueError(f"independent completed-close lifecycle differs at {s.origin}")
        # Re-execute every recorded prefix with no rows after its decision clock.
        for i,event in enumerate(expected):
            decision = event.clock
            visible = {t:r for t,r in grid.items()
                       if t <= decision and (type(r.get("at")) is not int or r["at"] <= decision)}
            replay = follow(s.episode,tag,predecessor,visible,min(cutoff,decision+1))
            if event.reason in ("not_available","setup_history_not_available"):
                # The prefix knows no timely record. A source-level late record
                # refines the reason only after the observation opportunity passed.
                a,b = replay.terminal,event
                if (a.state,a.clock,a.nominal) != (b.state,b.clock,b.nominal):
                    raise ValueError("late observation changed the causal decision")
            elif replay.events[i] != event:
                raise ValueError(f"historical prefix parity differs at {s.origin}/{decision}")
            checks["decision_prefixes"] += 1
        checks["eligible_lifecycles"] += 1
    confirmations = defaultdict(list)
    for s in causal.setups:
        if s.confirmation is not None and s.polarity == -1:
            confirmations[s.confirmation].append(s.identity)
    expected_reps = tuple((m,min(keys)) for m,keys in sorted(confirmations.items()))
    if causal.representatives != expected_reps:
        raise ValueError("earliest representative selection differs")
    return dict(checks) | {"independent_representatives": len(expected_reps)}


def stats(causal, ledger, cutoffs, checks):
    index = {r.mark:r for r in ledger.observations}
    result = summarize(causal)
    rows = []
    for s in causal.setups:
        r = index[s.origin]
        b = s.confirmation
        rows.append({"setup_id": s.identity, "origin": s.origin, "polarity": s.polarity,
                     "origin_type": s.origin_type, "opening_complete": r.opening_complete,
                     "period": chronology(s.origin.day), "setup_segment": label(label_segment(r.nominal)),
                     "confirmation_segment": label(label_segment(b.at-DELAY)) if b else None,
                     "elapsed_minutes": (b.at-s.origin.at)/60 if b else None,
                     "spx_close_change": s.terminal.close-s.events[0].close if b else None,
                     "state": s.terminal.state, "terminal_clock": s.terminal.clock,
                     "reason": s.terminal.reason, "confirmation": b})
    for p in (-1,1):
        sub = [r for r in rows if r["polarity"]==p]
        eligible = [r for r in sub if r["origin_type"]!="left_censored"]
        confirmed = [r for r in eligible if r["confirmation"]]
        slot = Counter(r["confirmation"] for r in confirmed)
        groups = {}
        for name in ("period","setup_segment","opening_complete"):
            groups[name] = {str(key): {"eligible": len(g), "dates": len({r["origin"].day for r in g}),
                                      "states": dict(Counter(r["state"] for r in g)),
                                      "confirmation_marks": len({r["confirmation"] for r in g if r["confirmation"]}),
                                      "confirmation_dates": len({r["origin"].day for r in g if r["confirmation"]})}
                            for key in sorted({r[name] for r in eligible})
                            for g in ([r for r in eligible if r[name]==key],)}
        s = result["by_polarity"][str(p)]
        s.update(eligible_dates=len({r["origin"].day for r in eligible}),
                 censored_origin_dates=len({r["origin"].day for r in sub if r["origin_type"]=="left_censored"}),
                 confirmation_rate={"numerator":len(confirmed),"denominator":len(eligible),
                                    "rate":len(confirmed)/len(eligible) if eligible else None},
                 latency_minutes=dist(r["elapsed_minutes"] for r in confirmed),
                 spx_close_change=dist(r["spx_close_change"] for r in confirmed),
                 same_mark_multiplicity=dict(Counter(str(v) for v in slot.values())),
                 origin_types=dict(Counter(r["origin_type"] for r in sub)), strata=groups,
                 confirmation_clock_distinct_marks=dict(Counter(label(label_segment(m.at-DELAY)) for m in slot)))
    lookup = {(r["confirmation"],r["setup_id"]):r for r in rows if r["confirmation"] is not None}
    reps = [lookup[key] for key in causal.representatives]
    result["primary_timing"] = {"latency_minutes":dist(r["elapsed_minutes"] for r in reps),
                                "spx_close_change":dist(r["spx_close_change"] for r in reps)}
    complete = {r.mark.day for r in ledger.observations if r.mark.side == "CALL" and r.opening_complete}
    result.update(opening_history={"complete":len(complete),"incomplete":len(causal.dates)-len(complete)},
                  effective_cutoffs=dict(Counter(label(t) for t in cutoffs.values())), verification=checks,
                  thresholds={"confirmation_marks":MIN_MARKS,"dates":MIN_DATES}, outcome_files_opened=[])
    return result,rows


def publish(reverse=False):
    code = implementation()
    spec, dates, ledger, grids, cutoffs, snapshots, source = inputs()
    if reverse:
        ledger = type(ledger)(ledger.observations[::-1],ledger.episodes[::-1],ledger.pairs[::-1])
        grids = {d:dict(reversed(tuple(grid.items()))) for d,grid in reversed(tuple(grids.items()))}
    causal = project_frozen(spec,source["MR040"]["receipt_sha256"],dates,ledger,grids,cutoffs)
    parity = source_parity(ledger,grids,snapshots)
    check = audit_lifecycles(causal,ledger,grids,cutoffs)
    summary, support_rows = stats(causal,ledger,cutoffs,parity|check)
    if implementation() != code:
        raise ValueError("MR043 implementation changed during verification")
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid4().hex[:10]
    root = ROOT/run_id
    if root.resolve() != root:
        raise ValueError("unexpected MR043 artifact root")
    root.mkdir(parents=True,exist_ok=False)
    records = {"causal-summary.json":summary, "source-reconciliation.json":source,
               "representative-rule.json":{"rule":REPRESENTATIVE_RULE,"frozen_before_outcomes":True},
               "causal-calendar.json":{"dates":causal.dates,"cutoffs":cutoffs,"tag_counts":causal.tag_counts}}
    tapes = {"setup-lifecycle.jsonl.gz":causal.setups, "setup-support.jsonl.gz":support_rows,
             "representatives.jsonl.gz":({"confirmation":m,"setup_id":s} for m,s in causal.representatives),
             "supported-marks.jsonl.gz":causal.supported_marks,
             "confirmation-inventory.jsonl.gz":({"mark":m,"setups":n} for m,n in causal.confirmation_inventory)}
    for name, data in records.items():
        (root/name).write_bytes(canonical_bytes(data))
    for name,data in tapes.items():
        tape(root/name,(json.loads(canonical_bytes(r)) for r in data))
    m = {"run_id":run_id,"stage":"historical_causal_only","status":"completed","base":BASE,
         "reverse_input":reverse,"specification_sha256":SPEC_SHA256,"implementation_sha256":code,
         "causal_payload_sha256":causal.freeze(),"outcome_files_opened":[],"support":summary["primary_support"],
         "outputs_sha256":{n:digest((root/n).read_bytes()) for n in sorted((*records,*tapes))}}
    (root/"manifest.json").write_bytes(canonical_bytes(m))
    return root


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--reverse-input",action="store_true")
    print(publish(parser.parse_args().reverse_input))
