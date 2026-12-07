"""MR038 causal-integrity reconciliation and original-life giveback diagnostics."""
from collections import Counter, defaultdict

from valuation_archive_prototype import D, schedule


def verify_frame(candidate, original, trace, phase, close):
    start = candidate["entry"]
    result = candidate["result"]
    old, new = original["result"]["event"], result["event"]
    original_end = old["exit_second"] if old else D.proxy(close, phase["indicator_capture_delay_seconds"])
    candidate_end = new["exit_second"] if new else D.proxy(close, phase["indicator_capture_delay_seconds"])
    changed = bool(new and new["reason"] == "PROFIT_PROTECTION")
    credit = result["credit_points"]
    scenario_fee = 2 if candidate["scenario"] == "baseline" else 4
    keys = ("id","day","entry","side","scenario")
    if (any(candidate[k] != original[k] for k in keys)
            or credit != original["result"]["credit_points"]
            or (not changed and result != original["result"])
            or (changed and candidate_end >= original_end)
            or [r["at"] for r in trace] != [t for t in schedule(
                start,close,phase["indicator_capture_delay_seconds"]) if t <= candidate_end]):
        raise ValueError("candidate departed from original identity or causal lifecycle boundary")
    active = [r for r in trace if r["action"] == "ACTIVATED"]
    blocked = [r for r in trace if r["action"] == "PROTECTION_DISABLED_UNSUPPORTED_HISTORY"]
    interventions = [r for r in trace if r["action"] == "PROFIT_PROTECTION"]
    if len(active) > 1 or len(blocked) > 1 or len(interventions) != int(changed):
        raise ValueError("invalid causal transition count")
    if changed:
        mark = interventions[0]
        if (not active or blocked or active[0]["at"] >= mark["at"] or mark != trace[-1]
                or not all(r["supported"] for r in trace) or mark["debit"] < .75 * credit
                or active[0]["debit"] > .50 * credit or new["debit_points"] != mark["debit"]
                or new["gross_pnl_dollars"] != (credit - mark["debit"]) * phase["contract_multiplier"]
                or new["net_pnl_dollars"] != new["gross_pnl_dollars"] - scenario_fee
                or new["exit_second"] != mark["at"] or new["ambiguous"] or not new["assessable"]):
            raise ValueError("unsupported protection exit or numerical disagreement")
    d01_resolved = original["result"]["status"] != "unassessable"
    resolved = result["status"] != "unassessable"
    fully = resolved and all(r["supported"] for r in trace)
    activation = active[0] if active else None
    disabled = blocked[0] if blocked else None
    gross = [100 * (credit - r["debit"]) for r in trace if r["at"] > start and r["debit"] is not None]
    return {k:candidate[k] for k in keys} | {"changed":changed, "fully_assessable":fully, "resolved":resolved,
           "original_unresolved":not d01_resolved, "activation":activation, "disabled":disabled,
           "original_exit_before_activation":bool(old and not activation and not disabled),
           "active_policy_terminal":new["reason"] if activation and not disabled and new and not changed else None,
           "original_exit_reason":old["reason"] if old else None, "original_exit_at":old["exit_second"] if old else None,
           "candidate_exit_at":new["exit_second"] if new else None, "candidate_exit_reason":new["reason"] if new else None,
           "minutes_to_activation":(activation["at"]-start)/60 if activation else None,
           "minutes_activation_to_exit":(candidate_end-activation["at"])/60 if changed else None,
           "minutes_exit_to_original":(original_end-candidate_end)/60 if changed and old else None,
           "observed_peak_gross":max([0.,*gross]),
           "protection_gross":new["gross_pnl_dollars"] if changed else None,
           "observed_giveback":max([0.,*gross])-new["gross_pnl_dollars"] if changed else None}


def support_summary(group):
    counts = Counter(r["active_policy_terminal"] for r in group if r["active_policy_terminal"])
    n = len(group)
    return {"admissions":n, "fully_assessable":sum(r["fully_assessable"] for r in group),
            "original_exits_before_activation":sum(r["original_exit_before_activation"] for r in group),
            "activation_dates":sum(r["activation"] is not None for r in group),
            "protection_dates":len({r["day"] for r in group if r["changed"]}),
            "active_original_terminal":dict(counts),
            "disabled_before_activation":sum(bool(r["disabled"] and not r["activation"]) for r in group),
            "disabled_after_activation":sum(bool(r["disabled"] and r["activation"]) for r in group),
            "unresolved_original":sum(r["original_unresolved"] for r in group),
            "resolved_D04":sum(r["resolved"] for r in group)}


def giveback(records, scenario, original, entry, credit):
    """Diagnostic original holdings only. Keep prefix-supported transitions and visible quotes separate."""
    end = original["exit_event"]["exit_second"] if original["exit_event"] else None
    first = first_visible = zero = None
    complete = True
    path = []
    for row in records:
        at = row["availableAt"]
        if end is not None and at > end:
            break
        debit = next(s["adjustedLiquidationDebit"] for s in row["scenarioValuations"] if s["scenarioId"] == scenario)
        value = float(debit) if debit is not None else None
        interval = row["intervalValuationSupport"]["status"]
        supported = value is not None and interval in ("SUPPORTED","NOT_REQUIRED")
        complete &= supported
        if at > entry and value is not None and value <= .50 * credit:
            if first_visible is None:
                first_visible = at
            if complete and first is None:
                first = at
        if first is not None and at > first and complete and value >= credit and zero is None:
            zero = at
        path.append({"at":at,"close_debit":value,"interval":interval,"supported":supported,
                     "missing_reasons":row["missingReasonCodes"]})
    after_activation = first is not None and end is not None and end > first
    return {"first_observed_50":first_visible,"first_prefix_supported_50":first,
            "subsequent_target":bool(after_activation and complete and original["exit_reason"] == "profit_target"),
            "subsequent_zero":zero,
            "subsequent_net_loss":bool(after_activation and complete and original["pnl"] is not None and original["pnl"] < 0),
            "observed_50_then_known_terminal_net_loss":bool(first_visible and end and end>first_visible
                                              and original["pnl"] is not None and original["pnl"] < 0),
            "incomplete_transition_support":not (complete and original["resolved"]), "original_path":path}


def giveback_summary(group):
    return {k:sum(bool(r[k]) for r in group) for k in (
        "first_observed_50","first_prefix_supported_50","subsequent_target","subsequent_zero","subsequent_net_loss",
        "observed_50_then_known_terminal_net_loss","incomplete_transition_support")}
