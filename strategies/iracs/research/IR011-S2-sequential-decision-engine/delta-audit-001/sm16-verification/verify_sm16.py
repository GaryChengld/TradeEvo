"""Separate-process independent verification of the SM-16 production result.

Usage: python -I -B -X utf8 verify_sm16.py ARTIFACT_DIR OUT.json

Uses the existing independent verifier (tests/verify_ir011_synthetic_result.py, imports no iracs
module) with its reference resampler. Because the bounded production run delegates only PCMP5 to the
real evaluator, the verifier is asked to recompute PCMP5 only (both block lengths); every other
stage of the verifier (seal, joins, support, estimands, availability, hindsight, reports) runs in
full. The BLOCK_SENSITIVE flag is then derived here from the verifier's own two verdicts, because the
verifier's built-in flag check runs only when every comparison is recomputed.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
sys.path.insert(0, str(ROOT / "strategies/iracs/tests"))

import verify_ir011_synthetic_result as verifier  # noqa: E402


def independent_flag(summary: dict) -> tuple[str, str, str]:
    verdicts = summary["comparisons"]["primary_verdicts"]
    v5, v10 = verdicts["PCMP5:FULL"], verdicts["PCMP5:FULL_BLOCK10_SENSITIVITY"]
    return v5, v10, ("BLOCK_SENSITIVE" if v5 != v10 else "NOT_BLOCK_SENSITIVE")


def check_flag(summary: dict, result: dict) -> dict:
    v5, v10, flag = independent_flag(summary)
    reported = result["primary_comparisons"]["PCMP5"].get("block10_sensitivity")
    if flag != reported:
        raise ValueError(f"block-10 sensitivity flag differs: independent {flag}, reported {reported}")
    return {"independent_block5_verdict": v5, "independent_block10_verdict": v10,
            "independent_block10_sensitivity_flag": flag, "reported_flag": reported, "flag_agrees": True}


def main(argv: list[str]) -> int:
    folder, out = Path(argv[1]), Path(argv[2])
    load = lambda name: json.loads((folder / name).read_bytes().decode("utf-8"))  # noqa: E731
    summary = verifier.verify(
        folder / "sm16-result.json", outcomes=load("verifier-outcomes.json"), inputs=load("verifier-inputs.json"),
        receipt=load("sm16-receipt.json"), only_comparisons={"PCMP5"})
    summary["sm16"] = check_flag(summary, load("sm16-result.json"))
    out.write_bytes((json.dumps(summary, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8"))
    print(json.dumps(summary["sm16"]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
