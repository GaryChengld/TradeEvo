"""Mutation check after the E1-E5 corrections: each deliberate change to a frozen rule must make at least one test fail."""
import sys, unittest, io
from decimal import Decimal as D
sys.path.insert(0, "C:/Workspaces/TradeEvo/strategies/iracs")
sys.path.insert(0, "C:/Workspaces/TradeEvo/strategies/iracs/src/python"); sys.path.insert(0, "C:/Workspaces/TradeEvo/strategies/iracs/tools")
from iracs import economic as E
from iracs import economic_run as R
import tests.test_ir014a_economic as T


def old_max_drawdown(series):             # the pre-E1 rule: equality with the peak does NOT end the drawdown
    peak = cumulative = worst = D(0)
    run = longest = 0
    for value in series:
        cumulative += value
        if cumulative > peak:
            peak = cumulative
            run = 0
        else:
            run += 1
            longest = max(longest, run)
        worst = max(worst, peak - cumulative)
    return worst, longest


def run(name, patch, restore):
    patch()
    r = unittest.TextTestRunner(stream=io.StringIO(), buffer=True).run(unittest.defaultTestLoader.loadTestsFromModule(T))
    print(name, "->", "KILLED" if (r.failures or r.errors) else "SURVIVED", len(r.failures) + len(r.errors))
    restore()


orig = {k: getattr(E, k) for k in ("STOP_MULTIPLE", "TARGET_FRACTION", "DEADLINE", "TOL", "max_drawdown")}
for k, v in {"STOP_MULTIPLE": D("2.01"), "TARGET_FRACTION": D("0.31"), "DEADLINE": 940, "TOL": D("1e-3"), "max_drawdown": old_max_drawdown}.items():
    run(k, lambda: setattr(E, k, v), lambda: setattr(E, k, orig[k]))


# Two more rules added by E4 and E3: the calendar check and the common-support rule.
orig_verify, orig_common = R.verify_calendar, E.common_dates
run("verify_calendar(no check)", lambda: setattr(R, "verify_calendar", lambda calendar, authorized: None), lambda: setattr(R, "verify_calendar", orig_verify))
run("common_dates(either policy supported)", lambda: setattr(E, "common_dates", lambda cal, a, b: [d for d in cal if a.get(d) or b.get(d)]), lambda: setattr(E, "common_dates", orig_common))
