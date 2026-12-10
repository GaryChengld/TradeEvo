"""Separate-process read-only verifier for the C-S3 synthetic final seal."""
import argparse
from pathlib import Path
import sys

from iracs.artifacts import canonical, sha
from iracs.package_c_evaluator import RESULT_SCHEMA
from iracs.windows_runtime import ntfs_publication_inventory, read_ntfs_verified
from package_c_s2_seal_windows import _snapshot_without_seal, _state_without_seal

SEAL_SCHEMA = "IRACS-PKC-C-S3-FINAL-SEAL-0.1"


def verify(root: Path, seal_identity: str):
    _manifest, seals = read_ntfs_verified(root / "seal", seal_identity, SEAL_SCHEMA,
                                          key_fields=("runId",))
    if len(seals) != 1:
        raise ValueError("expected exactly one sealed C-S3 record")
    seal = seals[0]
    _result_manifest, results = read_ntfs_verified(root / "result", seal["resultArtifactIdentity"],
                                                   RESULT_SCHEMA, key_fields=("runId",))
    if len(results) != 1 or sha(canonical(results[0])) != seal["resultSha256"]:
        raise ValueError("result bytes do not match final seal")
    result = results[0]
    if (not seal["syntheticOnly"] or result["syntheticOnly"] is not True or
            seal["prohibitedAccess"] != "NONE" or result["prohibitedAccess"] != "NONE" or
            result["predictionSeal"] != seal["predictionSeal"] or
            result["cS2Seal"] != seal["cS2Seal"] or result["frozen"]["draws"] != 10_000):
        raise ValueError("synthetic scope, seal lineage, or frozen draw count mismatch")
    current = ntfs_publication_inventory(root)
    snapshot = _snapshot_without_seal(current["filesystem"])
    state = _state_without_seal(current)
    if (snapshot != seal["inventory"] or state != seal["publicationState"] or
            sha(canonical(snapshot)) != seal["inventorySha256"] or
            sha(canonical(state)) != seal["publicationStateSha256"]):
        raise ValueError("publication tree differs from sealed inventory")
    return {"verified": True, "seal": seal_identity,
            "result": seal["resultArtifactIdentity"], "runId": seal["runId"],
            "draws": result["frozen"]["draws"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--seal", required=True)
    args = parser.parse_args()
    if sys.platform != "win32" or sys.version_info[:2] != (3, 12) or sys.prefix == sys.base_prefix:
        raise RuntimeError("verification requires the approved native Windows Python 3.12 venv")
    print(verify(args.root.resolve(), args.seal))

if __name__ == "__main__":
    main()
