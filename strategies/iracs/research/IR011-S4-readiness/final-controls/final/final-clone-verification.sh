#!/bin/bash
# fresh clone at the given commit; (1) evidence statuses; (2) an invented owner record placed in the clone's working tree only (never committed)
# and a receipt built from the launcher's own trusted expectations, authenticated through the PRODUCTION receipt gate with the scoring
# switch and the S3 scoring-class validator patched IN MEMORY. Outcome-free: no value file is opened.
CL=$HOME/s4fc/verify-final
rm -rf $CL
git clone -q /mnt/c/Workspaces/TradeEvo $CL
cd $CL && git -c advice.detachedHead=false checkout -q "$1" && echo "head $(git rev-parse HEAD)"
export PYTHONPATH=$CL/strategies/iracs/src/python:$CL
cd strategies/iracs
python3 - <<'E'
import json, copy
from pathlib import Path
from unittest import mock
from iracs import s4_launcher as L
from iracs.s3_receipts import receipt_identity
fixed = L.production_roots()
roots = L.Roots(run006=Path("/mnt/c/Workspaces/sharedData/IRACS/runs/IR011-S3-C-CENSUS-RUN-006"),
                values=Path("/mnt/c/Workspaces/sharedData/IRACS/inputs/IR010-001"), runs=Path(fixed.runs), work=Path(fixed.work))
t = L.derive_trusted("PRODUCTION", roots, locked=True, evidence="report")
print({k: v.get("status") for k, v in t["_evidence"].items()}, {k: v.get("reason") for k, v in t["_evidence"].items() if v.get("status") == "INVALID"})
print("HEAD", t["implementation_commit"][:12], "evidence bound to", json.loads(Path(L.REPO_PATHS["preflight"]).read_bytes())["bindings"]["implementation_commit"][:12])
# an invented owner record, bound to the commit the evidence names (an ancestor of HEAD), written only in this clone's working tree
bound = json.loads(Path(L.REPO_PATHS["preflight"]).read_bytes())["bindings"]["implementation_commit"]
keys = ("execution_package_sha256", "execution_environment_sha256", "traceability_matrix_sha256", "preflight_sha256", "scoring_manifest_sha256",
        "guard_projection_sha256", "g1_receipt_identity_sha256", "value_inventory_sha256", "verifier_sha256", "config_sha256")
from iracs import s4_trust
record = {"schema": s4_trust.OWNER_RECORD_SCHEMA, "authority": "PROJECT_OWNER", "approval": "EXPLICIT_OWNER_WRITTEN_APPROVAL",
          "run_id": "S4-RUN-001", "single_run": True, "grants": list(L.GRANTS), "field_scope_sha256": L.FIELD_SCOPE_SHA256,
          "implementation_commit": bound, **{k: t[k] for k in keys}}
owner = Path(L.REPO_PATHS["owner_authorization"])
owner.parent.mkdir(parents=True, exist_ok=True)
owner.write_text("INVENTED TEST RECORD, NOT AN AUTHORIZATION\n\n```json\n" + json.dumps(record, sort_keys=True) + "\n```\n")
t2 = L.derive_trusted("PRODUCTION", roots, locked=True, evidence="report")
print("owner status", t2["_evidence"]["owner_authorization"], "all valid:", all(v["status"] == "VALID" for v in t2["_evidence"].values()))
bindings = L.public_trusted(t2)
bindings["implementation_commit"] = bound
receipt = {"schema": L.RECEIPT_SCHEMA, "class": L.RECEIPT_CLASS["PRODUCTION"], "status": "AUTHORIZED", "run_id": "S4-RUN-001",
           "authorization": {"authorized": True, "role": "PROJECT_OWNER", "approval": "EXPLICIT_OWNER_WRITTEN_APPROVAL",
                             "authorization_record_sha256": t2["owner_authorization_record_sha256"]},
           "grants": list(L.GRANTS), "field_scope": L.FIELD_SCOPE, "bindings": bindings}
receipt["receipt_identity_sha256"] = receipt_identity(receipt)
with mock.patch.object(L, "SCORING_EXECUTION_ENABLED", True), mock.patch("iracs.s4_receipts.require_scoring_authority", lambda r, e: frozenset()):
    ctx = L.authenticate_receipt("PRODUCTION", receipt, t2, "S4-RUN-001")
    print("receipt gate accepted (switch patched in memory only):", type(ctx).__name__)
    bad = copy.deepcopy(receipt); bad["bindings"]["execution_package_sha256"] = "0" * 64; bad["receipt_identity_sha256"] = receipt_identity(bad)
    try:
        L.authenticate_receipt("PRODUCTION", bad, t2, "S4-RUN-001"); print("UNEXPECTED: altered receipt accepted")
    except Exception as exc:
        print("altered receipt refused:", str(exc)[:90])
print("value reads", L.value_reads())
E
