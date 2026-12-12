"""Build the closure-001 assertion-evidence input (S4 Final Execution Controls closure, audit FC-A1 to FC-A5). Outcome-free.

The input is the Final Execution Controls assertion evidence plus the closure tests: every test of ``test_ir011_s4_closure.py`` is added as a
direct assertion to the split S4-NOW rows it supports. Nothing else is changed; mappings carried from earlier revisions stay as they were.
The output is create-only (an existing file is never overwritten; an identical rebuild is reported as such).

Usage: python build_ir011_s4_closure_evidence.py          (run from strategies/iracs)
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

IR = Path(__file__).resolve().parents[1]
SOURCE = IR / "research/IR011-S4-readiness/final-controls/assertion-evidence.json"
OUT = IR / "research/IR011-S4-readiness/final-controls/closure-001/assertion-evidence.json"
TESTS = IR / "tests/test_ir011_s4_closure.py"

ASSIGNMENT = {   # closure test class -> the split rows whose S4-NOW obligation it supports
    "CL1ExactEvidenceAdmission": ("VT-4",),
    "CL2DeploymentBinding": ("VT-3", "VT-4"),
    "CL3CompletionVerification": ("VT-3", "VT-5d"),
    "CL4RunPhases": ("CP-2", "VT-4"),
    "CL4SupervisedRecovery": ("CP-2", "VT-4"),
    "CL4SealedStateRecovery": ("CP-2", "VT-4"),
    "CL4KilledLaunch": ("CP-2", "VT-4"),
    "CL5DeploymentBoundary": ("VT-5d",),
    "CL5StaticBoundary": ("VT-5d",),
}
REAL_ARTIFACT = {
    "VT-4": ["research/IR011-S4-readiness/final-controls/closure-001/deployment/diagnostic-preflight-override.json"],
}


def closure_tests() -> dict[str, list[str]]:
    text = TESTS.read_text(encoding="utf-8")
    out: dict[str, list[str]] = {}
    cls = None
    for line in text.splitlines():
        m = re.match(r"class\s+(\w+)\b", line)
        if m:
            cls = m.group(1)
            continue
        m = re.match(r"    def (test_\w+)\(", line)
        if m and cls in ASSIGNMENT:
            out.setdefault(cls, []).append(m.group(1))
    return out


def build() -> bytes:
    doc = json.loads(SOURCE.read_bytes())
    doc["schema"] = "IRACS-IR011-S4-ASSERTION-EVIDENCE-3"
    doc["status"] = "REVIEWED_INPUT_FOR_MATRIX_REVISION_6"
    doc["note"] = ("Final Execution Controls closure (audit FC-A1 to FC-A5). Revision 6 of the matrix keeps every mapping of revision 5 and adds the "
                   "closure tests as direct assertions of the split S4-NOW rows they support. The reviewed clause inventory pinned by the "
                   "launcher is generated from this input. Tests marked LINUX run the real Landlock and seccomp confinement, supervision and the "
                   "stand-in deployment on native ext4 and are recorded by the Linux test record.")
    for cls, names in closure_tests().items():
        for row in ASSIGNMENT[cls]:
            now = doc["split_deferrals"][row]["s4_now"]
            known = {e["test"] for e in now["direct"]}
            for name in names:
                ref = f"test_ir011_s4_closure.py::{cls}::{name}"
                if ref not in known:
                    label = name[len("test_"):].replace("_", " ")
                    now["direct"].append({"asserts": f"closure: {label}", "test": ref})
    for row, paths in REAL_ARTIFACT.items():
        doc["split_deferrals"][row]["s4_now"]["real_artifact_evidence"] = paths
    for row, extra in (("VT-4", ["s4_deploy.py:measure_deployment", "s4_launcher.py:recover_interrupted", "s4_launcher.py:verify_completed_run",
                                 "s4_locked.py:stop_and_prove_children", "s4_trust.py:reviewed_from_matrix"]),
                       ("VT-3", ["s4_deploy.py:load_spec", "s4_launcher.py:cross_check_run"])):
        code = doc["split_deferrals"][row]["s4_now"]["code"]
        code += [c for c in extra if c not in code]
    return (json.dumps(doc, indent=1, sort_keys=True, ensure_ascii=True) + "\n").encode("ascii")


def main() -> int:
    payload = build()
    if OUT.exists():
        if OUT.read_bytes() == payload:
            print("closure assertion evidence already present and identical")
            return 0
        print(f"STOP: {OUT} exists and differs; evidence files are never overwritten (create a new revision)", file=sys.stderr)
        return 1
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "xb") as handle:
        handle.write(payload)
    print(f"wrote {OUT.relative_to(IR)} ({len(payload)} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
