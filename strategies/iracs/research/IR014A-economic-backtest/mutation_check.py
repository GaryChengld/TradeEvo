import sys, unittest, io
from decimal import Decimal as D
sys.path.insert(0, "C:/Workspaces/TradeEvo/strategies/iracs")
sys.path.insert(0, "C:/Workspaces/TradeEvo/strategies/iracs/src/python"); sys.path.insert(0, "C:/Workspaces/TradeEvo/strategies/iracs/tools")
from iracs import economic as E
import tests.test_ir014a_economic as T
orig = {k: getattr(E, k) for k in ("STOP_MULTIPLE", "TARGET_FRACTION", "DEADLINE", "TOL")}
mut = {"STOP_MULTIPLE": D("2.01"), "TARGET_FRACTION": D("0.31"), "DEADLINE": 940, "TOL": D("1e-3")}
for k, v in mut.items():
    setattr(E, k, v)
    r = unittest.TextTestRunner(stream=io.StringIO(), buffer=True).run(unittest.defaultTestLoader.loadTestsFromModule(T))
    print(k, "->", "KILLED" if (r.failures or r.errors) else "SURVIVED", len(r.failures) + len(r.errors))
    setattr(E, k, orig[k])
