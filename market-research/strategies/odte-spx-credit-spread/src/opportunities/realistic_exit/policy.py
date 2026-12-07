"""Compare frozen gross-trigger policies using observed marks and inherited accounting."""

from dataclasses import dataclass
from math import isclose

from morning.replay import liquidation_time
from phase1.data import clock, label
from phase1.pricing import bounded
from phase1.scan import evaluate_path, candidate_status


@dataclass(frozen=True)
class Policy:
    key: str
    identity: str
    target: float
    stop: float
    max_hold: int | None
    deadline_et: str
    strict: bool

    def proxy(self, close, capture):
        return liquidation_time(min(clock(self.deadline_et), close), capture)

    def cutoff(self, close):
        return min(clock(self.deadline_et), close)


def adjust_debit(raw, scenario, width):
    return bounded(raw * scenario["exit_factor"] + scenario["slippage_points"], width)


def prepare(path, scenario, width, max_gap, multiplier):
    if not path:
        return None, []
    credit = bounded(path[0][2] * scenario["entry_factor"] - scenario["slippage_points"], width)
    if not 0 < credit < width:
        return None, []
    latest = path[0][0]
    gap = 0
    marks = []
    for at, nominal, debit, lo, hi in path[1:]:
        gap = max(gap, at - latest)
        latest = at
        values = (at, nominal, adjust_debit(debit, scenario, width),
                  adjust_debit(lo, scenario, width) if lo is not None else None,
                  adjust_debit(hi, scenario, width) if hi is not None else None, gap, gap <= max_gap)
        marks.append(values)
    return credit, marks


def stop_hit(debit, limit, strict):
    return debit > limit if strict else debit >= limit


def path_result(path, credit, marks, policy, width, scenario, cfg, close, *, additional_exit=None):
    if credit is None:
        return {"credit_points": None, "status": "unassessable", "event": None}
    multiplier = cfg["contract_multiplier"]
    start = path[0][0]
    deadline = policy.proxy(close, cfg["indicator_capture_delay_seconds"])
    hold = start + 60 * policy.max_hold if policy.max_hold is not None else None
    # 0.3 is an exact intended ratio independent of the rounding of 1-0.7.
    target_debit = credit * (0.30 if policy.target == 0.70 else 1 - policy.target)
    stop_debit = credit * (1 + policy.stop)
    adverse = favorable = (0.0, 0)
    event = None
    for at, nominal, debit, lo, hi, gap, within in marks:
        if at > deadline:
            break
        gross = (credit - debit) * multiplier
        elapsed = (at - start) / 60
        if gross < adverse[0]:
            adverse = (gross, elapsed)
        if gross > favorable[0]:
            favorable = (gross, elapsed)
        ambiguous = False
        if at == deadline:
            reason = "deadline_liquidation"
        elif hold is not None and at >= hold:
            reason = "maximum_hold"
        elif lo is not None and min(lo, debit) <= target_debit and stop_hit(max(hi, debit), stop_debit, policy.strict):
            reason = "ambiguous_target_and_stop"
            ambiguous = True
            debit = max(hi, debit)
            gross = (credit - debit) * multiplier
            if gross < adverse[0]:
                adverse = (gross, elapsed)
        elif stop_hit(debit, stop_debit, policy.strict):
            reason = "stop_loss"
        elif debit <= target_debit:
            reason = "profit_target"
        elif additional_exit is not None and at == additional_exit[0]:
            reason = additional_exit[1]
        else:
            continue
        net = gross - scenario["round_trip_cost"]
        event = {"mode": "fixed", "exit_et": label(at), "exit_nominal_et": label(nominal), "exit_second": at,
                 "reason": reason, "hold_minutes": elapsed, "debit_points": debit, "gross_pnl_dollars": gross,
                 "net_pnl_dollars": net, "return_on_credit": net / (credit * multiplier),
                 "return_on_risk": net / ((width - credit) * multiplier), "mae_dollars": -adverse[0],
                 "mfe_dollars": favorable[0], "minutes_to_mae": adverse[1], "minutes_to_mfe": favorable[1],
                 "assessable": within, "ambiguous": ambiguous, "largest_pricing_gap_minutes": gap / 60,
                 "multiplier": multiplier}
        break
    return {"credit_points": credit, "status": candidate_status(credit, event, cfg["quality"]), "event": event}


def inherited(path, width, price, cfg, forced, close, policy, prior):
    if path:
        result = evaluate_path(path[0][2], width, path, price, cfg, forced, close,
                               liquidation_mark=policy.proxy(close, cfg["indicator_capture_delay_seconds"]))
        credit = result.get("entry_credit_points")
        event = result.get("fixed", {}).get(policy.identity)
    else:
        credit, event = None, None
    status = candidate_status(credit, event, cfg["quality"])
    if ((credit is None) != (prior["credit_points"] is None)
            or credit is not None and not isclose(credit, prior["credit_points"], rel_tol=0, abs_tol=1e-10)
            or status != prior["status"] or (event is None) != (prior["event"] is None)):
        raise ValueError(f"archived candidate assessment differs for {policy.key}")
    if event:
        for field, old in prior["event"].items():
            got = event[field]
            if not (isclose(got, old, rel_tol=0, abs_tol=1e-10) if isinstance(old, float) else got == old):
                raise ValueError(f"archived exit differs for {policy.key}/{field}")
    return {"credit_points": credit, "status": status, "event": event}
