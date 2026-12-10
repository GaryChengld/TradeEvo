"""Deterministic, invented-data C-S1 reproduction receipt."""
from datetime import date, timedelta
from fractions import Fraction
import json

from iracs.artifacts import canonical, sha
from iracs.package_c import auc_interval, paired_relative_pinball, support_disposition
from iracs.package_c_reference import paired_reduction

start = date(2026, 4, 1)
losses = {}
auc = {}
for index in range(23):
    day = (start + timedelta(days=index)).isoformat()
    losses[day] = [(Fraction(index % 4 + 1, 10), Fraction(index % 4 + 2, 10))]
    auc[day] = [(Fraction(9, 10), True), (Fraction(1, 10), False)]
identity = "PKC|SYNTHETIC|PC1|PCS|ADR|H15-P80|5"
evaluated = paired_relative_pinball(losses, identity=identity, block=5, draws=250)
reproduced = paired_reduction(losses, identity, 5, 250)
auc_result = auc_interval(auc, identity="PKC|SYNTHETIC|PC3|PCS|AUC|5", block=5, draws=250)
support = support_disposition([(day, 600, "PCS") for day in losses])
document = {
    "schema": "IRACS-PKC-SYNTHETIC-REPRODUCTION-0.1",
    "fixture": "invented-rational-losses-and-binary-labels",
    "identity": identity,
    "estimate": str(evaluated["estimate"]),
    "interval": [str(x) for x in evaluated["interval"]],
    "independentEstimate": str(reproduced["estimate"]),
    "independentInterval": [str(x) for x in reproduced["interval"]],
    "degenerateDraws": evaluated["degenerateDraws"],
    "aucEstimate": str(auc_result["estimate"]),
    "aucInterval": [str(x) for x in auc_result["interval"]],
    "supportDisposition": support["status"],
    "supportReasons": support["reasons"],
}
print(json.dumps({"sha256": sha(canonical(document)), "result": document}, sort_keys=True))
