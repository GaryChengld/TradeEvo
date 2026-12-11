from __future__ import annotations
import ast, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[6]
IRACS = ROOT / "strategies" / "iracs"
sys.path.insert(0, str(IRACS / "src" / "python"))
sys.path.insert(0, str(IRACS / "tests"))
from iracs.seqdecision_policy import evaluate_variant
from iracs.seqdecision_evaluation import Comparison, validate_comparison_identity

results = {"scope": "invented inputs and source inspection only", "probes": []}
for predictor in ("R1", "R2"):
    # The registered API takes a Variant registry identity; trying the forbidden
    # string directly must fail before examining day input.
    try:
        evaluate_variant(predictor, object())
    except ValueError as exc:
        results["probes"].append({"id": f"SD-SCO-3-{predictor}", "result": "PASS",
                                  "rejection": str(exc)})
    else:
        raise AssertionError(f"unregistered predictor {predictor} accepted")

for bad in (Comparison("PCMP1", "V03", "V11", "F", True),
            Comparison("PCMP1", "V03", "V11", "I", False)):
    try:
        validate_comparison_identity(bad)
    except ValueError as exc:
        results["probes"].append({"id": "SD-SCO-3-comparison-variant", "result": "PASS",
                                  "rejection": str(exc)})
    else:
        raise AssertionError("unregistered comparison type/designation accepted")

# Confirm the orchestration expression used to derive the flag from the two
# actual comparison verdicts. This is source-coupled; it does not claim an
# end-to-end fixture that generates differing statistical verdicts.
source = (IRACS / "src" / "python" / "iracs" / "seqdecision_engine.py").read_text(encoding="utf-8")
tree = ast.parse(source)
assignment = None
for node in ast.walk(tree):
    if isinstance(node, ast.Assign) and any(isinstance(t, ast.Subscript) and
        isinstance(t.value, ast.Subscript) and isinstance(t.value.value, ast.Name) and
        t.value.value.id == "primary" and isinstance(t.slice, ast.Constant) and t.slice.value == "block10_sensitivity"
        for t in node.targets):
        assignment = node.value
        break
if assignment is None:
    raise AssertionError("block-10 sensitivity assignment not found")
expr = ast.unparse(assignment)
if expr.replace("'", '"') != '"BLOCK_SENSITIVE" if verdict5 != verdict10 else "NOT_BLOCK_SENSITIVE"':
    raise AssertionError(f"unexpected block sensitivity rule: {expr}")
for v5, v10, expected in (("PASS", "FAIL", "BLOCK_SENSITIVE"),
                          ("INCONCLUSIVE", "PASS", "BLOCK_SENSITIVE"),
                          ("FAIL", "FAIL", "NOT_BLOCK_SENSITIVE"),
                          ("NOT_EVALUABLE", "NOT_EVALUABLE", "NOT_BLOCK_SENSITIVE")):
    got = "BLOCK_SENSITIVE" if v5 != v10 else "NOT_BLOCK_SENSITIVE"
    assert got == expected
results["probes"].append({"id": "SM-16-different-verdict-rule", "result": "PASS",
                          "source_expression": expr,
                          "cases": [{"block5": a, "block10": b, "flag": c} for a,b,c in
                                    (("PASS","FAIL","BLOCK_SENSITIVE"),
                                     ("INCONCLUSIVE","PASS","BLOCK_SENSITIVE"),
                                     ("FAIL","FAIL","NOT_BLOCK_SENSITIVE"),
                                     ("NOT_EVALUABLE","NOT_EVALUABLE","NOT_BLOCK_SENSITIVE"))],
                          "limit": "Expression and flag semantics checked; no end-to-end statistical fixture produced unequal verdicts."})

out = Path(__file__).with_name("targeted-probes-output.json")
out.write_text(json.dumps(results, indent=2, sort_keys=True) + "\n", encoding="utf-8")
print(json.dumps(results, indent=2, sort_keys=True))
