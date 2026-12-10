"""Synthetic-only C-S3 end-to-end evaluator publication using NTFS commit markers."""
import argparse
from pathlib import Path
import sys

from iracs.artifacts import canonical, sha
from iracs.package_c_evaluator import evaluate_package_c, RESULT_SCHEMA
from iracs.windows_runtime import (ntfs_preflight, ntfs_publication_inventory,
                                   publish_ntfs)
from package_c_s3_inputs import synthetic_bundles
from package_c_s2_seal_windows import _snapshot_without_seal, _state_without_seal

RUN_ID = "PKC-C-S3-SYNTHETIC-002"
SEAL_SCHEMA = "IRACS-PKC-C-S3-FINAL-SEAL-0.1"


def run(root: Path):
    preflight = ntfs_preflight(root, create=True)
    bundles, geometry = synthetic_bundles()
    result = evaluate_package_c(bundles, geometry, draws=10_000, allow_synthetic=True)
    result["runId"] = RUN_ID
    result["syntheticOnly"] = True
    result["prohibitedAccess"] = "NONE"
    result["runtimeMode"] = preflight["runtimeMode"]
    result_id = publish_ntfs(root / "result", [result], schema=RESULT_SCHEMA,
                             key_fields=("runId",), lineage={
                                 "runId": RUN_ID,
                                 "predictionSeal": result["predictionSeal"],
                                 "cS2Seal": result["cS2Seal"],
                                 "fixture": "PRODUCTION_FORMAT_INVENTED_ONLY"})
    result_sha = sha(canonical(result))
    (root / "seal").mkdir(exist_ok=True)
    state = ntfs_publication_inventory(root)
    snapshot = _snapshot_without_seal(state["filesystem"])
    state = _state_without_seal(state)
    seal = {"schema": SEAL_SCHEMA, "runId": RUN_ID, "resultArtifactIdentity": result_id,
            "resultSha256": result_sha, "predictionSeal": result["predictionSeal"],
            "cS2Seal": result["cS2Seal"], "syntheticOnly": True,
            "prohibitedAccess": "NONE", "runtimeMode": preflight["runtimeMode"],
            "inventory": snapshot, "inventorySha256": sha(canonical(snapshot)),
            "publicationState": state, "publicationStateSha256": sha(canonical(state))}
    seal_id = publish_ntfs(root / "seal", [seal], schema=SEAL_SCHEMA,
                           key_fields=("runId",), lineage={"result": result_id,
                           "inventory": seal["inventorySha256"]})
    return {"root": str(root), "result": result_id, "seal": seal_id,
            "draws": 10_000, "runtimeMode": preflight["runtimeMode"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if sys.platform != "win32" or sys.version_info[:2] != (3, 12) or sys.prefix == sys.base_prefix:
        raise RuntimeError("synthetic seal requires the approved native Windows Python 3.12 venv")
    print(run(args.output.resolve()))

if __name__ == "__main__":
    main()
