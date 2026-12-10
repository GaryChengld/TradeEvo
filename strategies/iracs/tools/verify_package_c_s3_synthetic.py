"""Independent read-only verifier for C-S3 invented-data publication."""
import argparse
from pathlib import Path

from iracs.artifacts import canonical, read_verified, sha

SEAL_SCHEMA = "IRACS-PKC-C-S3-SYNTHETIC-SEAL-0.1"
RESULT_SCHEMA = "IRACS-PKC-C-S3-SYNTHETIC-RESULT-0.1"


def verify(root: Path, seal_identity: str):
    _manifest, seals = read_verified(root / "seal", seal_identity, SEAL_SCHEMA,
                                     key_fields=("run_id",))
    if len(seals) != 1:
        raise ValueError("expected exactly one synthetic seal record")
    seal = seals[0]
    _result_manifest, results = read_verified(root / "result", seal["result_artifact_identity"],
                                              RESULT_SCHEMA, key_fields=("run_id",))
    if len(results) != 1 or sha(canonical(results[0])) != seal["result_sha256"]:
        raise ValueError("synthetic result does not match its final seal")
    result = results[0]
    if (not seal["syntheticOnly"] or result["inputs"]["kind"] != "INVENTED_ONLY" or
            result["prohibitedAccess"] != "NONE" or seal["prohibitedAccess"] != "NONE" or
            result["inputs"]["c_s2_seal"] != seal["c_s2_seal"] or
            result["inputs"]["ir010_prediction_seal"] != seal["ir010_prediction_seal"]):
        raise ValueError("synthetic scope or sealed lineage mismatch")
    return {"verified": True, "seal": seal_identity,
            "result": seal["result_artifact_identity"], "run_id": seal["run_id"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--seal", required=True)
    args = parser.parse_args()
    print(verify(args.root.resolve(), args.seal))


if __name__ == "__main__":
    main()
