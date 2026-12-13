"""Stage-by-stage outcome of the documented runbook sequence on an invented Git history with distinct commits I (implementation), F (documents-only
preflight publication) and A (the owner's approval commit). The owner's record names F. Nothing is asserted; every stage is printed. The same history
is the regression test's. Invented material only: no deployment, no value file, no run."""
import sys
from pathlib import Path

IR = Path(__file__).resolve().parents[5]
sys.path[:0] = [str(IR / "src/python"), str(IR / "tests"), str(IR.parents[1])]
from test_ir011_s4_final_controls import AC5ImplementationBinding  # noqa: E402


def main() -> int:
    case = AC5ImplementationBinding("test_the_documented_f_to_a_sequence_is_admitted_by_assembly_the_parent_and_the_confined_evaluator")
    case.setUp()
    try:
        seen, _ = case.observe()
    finally:
        case.doCleanups()
    for key, value in seen.items():
        print(f"{key:18} {value}")
    ok = seen.get("confined_gate") == "ADMITTED" and seen.get("parent_gate") == "ADMITTED" and seen.get("receipt_binds") == seen["F"]
    print("RESULT:", "BOTH GATES ADMIT THE OWNER-APPROVED BINDING" if ok else "INCONSISTENT: the owner-approved sequence does not complete")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
