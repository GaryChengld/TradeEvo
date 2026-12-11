"""IR011-S3-C outcome-free production preflight. Runs every check that precedes released-path derivation, with no value read.

Writes preflight-evidence.json. Its SHA-256 (of the file bytes) is the preflight hash the census receipt binds. Nothing here
opens a value file, an evaluation artifact, DELAY5 or the raw D02 source; the sealed value inventory is only stat()ed for
existence and size when a real base is given (metadata, no open, no hash).

Usage: python s3c_preflight.py IMPLEMENTATION_COMMIT [REAL_BASE]
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(REPO / "strategies/iracs/src/python")]
from iracs import s3_receipts as rc  # noqa: E402
from iracs.s3_broker import Broker, manifest_identity  # noqa: E402
from iracs.s3_reasons import reason_map_identity  # noqa: E402
from iracs.s3_runner import calendar_hash  # noqa: E402
from iracs.seqdecision_protocol import AMENDMENT_001_ID, AMENDMENT_001_RELATIVE_DIR, load_and_validate_amendment_001  # noqa: E402

B2 = REPO / "strategies/iracs/research/IR011-S3-historical-support-census/s3-b2-structural-inspection"
C = REPO / "strategies/iracs/research/IR011-S3-historical-support-census/s3-c-historical-census"
ACCEPTED = {"structural_implementation": "0c32613cda73ca1ae885d1c7a3ba430cb07c6418", "amendment_registration": "1ca4c2cdee2a28ce0969737f856ca231cf1f784a",
            "starting_commit": "e7cc13fa1f4ebb09262c6d8f264700fe4d1dcc9c",
            "protocol_core_hash": "aa0a236aeda22070db5df548eb9ad00e55330cfd27aa9e1387efdd381beda200",
            "registration_hash": "28e8ac9b7c819c2a23b3b8a97432b2283edb6dbad6aa2d944481c16e0baa9e0b",
            "structural_manifest": "0d4634f5b9123d203dcabfc47c6fa0ca2fa31ecaa6b4e16ff8587b4cf5349b6c",
            "structural_receipt": "1d3a3e1d34dc1beca4939abb2eb2e6ef62e9f19027b040b96c65026a9410b93d"}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def git(*a):
    return subprocess.run(["git", "-C", str(REPO), *a], capture_output=True, text=True)


def main(commit: str, real_base: str | None = None) -> dict:
    checks: list[dict] = []

    def check(name, ok, detail):
        checks.append({"check": name, "pass": bool(ok), "detail": detail})

    head = git("rev-parse", "HEAD").stdout.strip()
    check("implementation commit is HEAD", head == commit, {"head": head, "implementation_commit": commit})
    dirty = git("status", "--porcelain", "--", "strategies/iracs/src", "strategies/iracs/tools", "strategies/iracs/tests").stdout.strip()
    check("execution implementation, tools and tests are committed and unmodified", dirty == "", dirty[:300])
    for label, c in (("accepted structural implementation", ACCEPTED["structural_implementation"]),
                     ("amendment registration", ACCEPTED["amendment_registration"]), ("starting commit", ACCEPTED["starting_commit"])):
        check(f"{label} is an ancestor of the implementation commit", git("merge-base", "--is-ancestor", c, commit).returncode == 0, c)
    amend = load_and_validate_amendment_001(REPO)
    reg_hash = (REPO / AMENDMENT_001_RELATIVE_DIR / "registration_record.sha256").read_text().strip()
    check("protocol core hash recomputes to the accepted value", amend["protocol_core_hash"] == ACCEPTED["protocol_core_hash"], amend["protocol_core_hash"])
    check("registration hash equals the accepted value", reg_hash == ACCEPTED["registration_hash"], reg_hash)
    aborted_invs: dict = {}
    auth = sha(C / "owner-authorization-s3-c.md")
    supp = sha(C / "owner-authorization-s3-c-supplement-2.md")
    check("supplemental authorization record (selected-path compatibility repair) is present", len(supp) == 64, supp)
    supp3 = sha(C / "owner-authorization-s3-c-supplement-3.md")
    check("supplemental authorization record 3 (streaming aggregation repair and RUN-006) is present", len(supp3) == 64, supp3)
    for run in ("IR011-S3-C-CENSUS-RUN-003-ABORTED_RESOURCE_EXHAUSTION", "IR011-S3-C-CENSUS-RUN-004-ABORTED_TOOL_DEFECT_SEAL_CHECK",
                "IR011-S3-C-CENSUS-RUN-005-ABORTED_RESOURCE_EXHAUSTION"):
        inv = Path("C:/Workspaces/sharedData/IRACS/runs") / run / "inventory.sha256"
        inv = inv if inv.exists() else Path("/mnt/c/Workspaces/sharedData/IRACS/runs") / run / "inventory.sha256"
        check(f"aborted {run.split('-ABORTED')[0].split('CENSUS-')[1]} partial output is preserved with an inventory (not census evidence)", inv.exists(),
              sha(inv) if inv.exists() else None)
        aborted_invs[run] = sha(inv) if inv.exists() else None
    aborted = Path("C:/Workspaces/sharedData/IRACS/runs/IR011-S3-C-ABORTED-ATTEMPT-2/inventory.sha256")
    aborted_alt = Path("/mnt/c/Workspaces/sharedData/IRACS/runs/IR011-S3-C-ABORTED-ATTEMPT-2/inventory.sha256")
    aborted = aborted if aborted.exists() else aborted_alt
    check("aborted attempt 2 partial output is preserved with an inventory (not census evidence)", aborted.exists(), sha(aborted) if aborted.exists() else None)
    check("aborted attempts 1 and 2 are recorded", (C / "aborted-attempts.md").exists(), sha(C / "aborted-attempts.md") if (C / "aborted-attempts.md").exists() else None)
    check("owner authorization record identity", len(auth) == 64, auth)
    structural_receipt = json.loads((B2 / "structural-inspection-receipt.json").read_bytes())
    structural_expected = json.loads((B2 / "trusted-expected-identities.json").read_bytes())
    try:
        rc.validate_receipt(structural_receipt, rc.STRUCTURAL, structural_expected)
        ok = structural_receipt["receipt_identity_sha256"] == ACCEPTED["structural_receipt"]
    except rc.ReceiptError as exc:
        ok = False
    check("accepted structural receipt validates and has the accepted identity", ok, structural_receipt["receipt_identity_sha256"])
    final = json.loads((B2 / "artifact-manifest-final.json").read_bytes())
    check("accepted structural manifest identity", final["manifest_sha256"] == ACCEPTED["structural_manifest"] and manifest_identity(final) == final["manifest_sha256"], final["manifest_sha256"])
    m = json.loads((C / "census-manifest.json").read_bytes())
    check("census manifest identity recomputes", manifest_identity(m) == m["manifest_sha256"], m["manifest_sha256"])
    check("census manifest derives from the accepted structural manifest", m["parent_structural_manifest_sha256"] == ACCEPTED["structural_manifest"] and m["calendar"] == final["calendar"], m["parent_structural_manifest_sha256"])
    calendar = json.loads((REPO / "strategies/iracs/config/authorized-calendar.json").read_bytes())["dates"]
    check("manifest calendar equals the authorized calendar (148 dates, 2026-04-01 to 2026-11-24)", m["calendar"] == calendar and len(calendar) == 148 and calendar[0] == "2026-04-01" and calendar[-1] == "2026-11-24", len(calendar))
    cal_hash = calendar_hash(calendar)
    check("calendar hash equals the S3-B2 receipt binding", cal_hash == structural_receipt["bindings"]["calendar_hash"], cal_hash)
    for kind in ("forecast", "support", "geometry", "values"):
        days = sorted(e["day"] for e in m["inventory"][kind].values())
        check(f"{kind} inventory covers each of the 148 dates exactly once", days == sorted(calendar), len(days))
    check("no control, guard, evaluation or DELAY5 kind in the census manifest", set(m["inventory"]) == {"forecast", "support", "geometry", "values"}, sorted(m["inventory"]))
    check("exact-quantile capability declared (R0, REF, RALL)", m["exact_quantile_capability"] == {"R0": True, "REF": True, "RALL": True}, m["exact_quantile_capability"])
    rel = m["release_index"]
    check("release lineage index covers every date with the registered lineage and a later availability date",
          all(rel[d]["lineage"] == m["registered_lineage"] and rel[d]["available_from"] > d for d in calendar[:-1]) and set(rel) == set(calendar), len(rel))
    try:
        Broker(".", m, {"FORECAST_SUPPORT", "GEOMETRY", "RELEASED_HISTORICAL_PATH_VALUES"})
        broker_ok = True
    except Exception as exc:  # noqa: BLE001
        broker_ok = str(exc)
    check("broker accepts the census manifest under the census grants only", broker_ok is True, broker_ok)
    check("value contract declared", m["value_contract"] == "IRACS-DATA-0.2", m["value_contract"])
    if real_base:
        base, missing, wrong = Path(real_base), [], []
        for kind, files in m["inventory"].items():
            for rel_path, e in files.items():
                p = base / m["roots"][kind] / rel_path
                try:
                    size = os.stat(p).st_size
                except OSError:
                    missing.append(f"{kind}/{e['day']}")
                    continue
                if size != e["bytes"]:
                    wrong.append(f"{kind}/{e['day']}")
        check("every manifest file exists with its sealed size (stat only; no value file opened or hashed)", not missing and not wrong, {"missing": missing[:5], "wrong_size": wrong[:5]})
    proj_path = B2 / "d02-guard-status-projection.json"
    proj = json.loads(proj_path.read_bytes())
    ok = (proj["models"]["R0"]["aggregate"] == "ADEQUATE" and proj["models"]["REF"]["aggregate"] == "ADEQUATE" and
          proj["models"]["REF-ALL"]["aggregate"] == "NOT_RECORDED" and all(v == "ADEQUATE" for v in proj["models"]["R0"]["cells"].values()) and
          all(v == "ADEQUATE" for v in proj["models"]["REF"]["cells"].values()))
    check("sealed D02 guard projection is the owner-accepted one (R0 8/8, REF 8/8 ADEQUATE; REF-ALL NOT_RECORDED)", ok, sha(proj_path))
    iso = json.loads((C / "isolation-probe-evidence.json").read_bytes())
    check("isolation evidence passes for this implementation commit and census manifest",
          iso["all_expectations_met"] is True and iso["implementation_commit"] == commit and iso["manifest_sha256_real"] == m["manifest_sha256"] and not iso["failed"],
          {"checks": len(iso["part_a_real_layout_decoys"]["results"]), "landlock_abi": iso["environment"]["landlock_abi"]})
    tests = (C / "test-output.txt").read_text(encoding="utf-8")
    check("targeted synthetic and integration tests passed at this commit", "OK" in tests.splitlines()[-1] and f"commit={commit}" in tests, tests.strip().splitlines()[-1])
    check("general historical and scoring execution stay disabled", rc.HISTORICAL_EXECUTION_ENABLED is False, {"census_path_enabled": rc.CENSUS_EXECUTION_ENABLED})
    try:
        rc.validate_receipt({}, rc.SCORING, {})
        scoring = "reachable"
    except rc.ReceiptError:
        scoring = "refused"
    check("no scoring receipt can validate", scoring == "refused", scoring)
    trace = sha(B2 / "traceability-supplement-s3-b2.md")
    check("traceability identity recorded (S4 traceability remains outstanding)", trace == structural_receipt["bindings"]["traceability_identity"], trace)
    evidence = {"schema": "IRACS-IR011-S3-C-PREFLIGHT-0.1", "phase": "OUTCOME_FREE_PRODUCTION_PREFLIGHT", "implementation_commit": commit,
                "identities": {"protocol_core_hash": amend["protocol_core_hash"], "registration_hash": reg_hash, "amendment_id": AMENDMENT_001_ID,
                               "owner_authorization_record_sha256": auth, "supplement_record_sha256": supp,
                               "supplement_3_record_sha256": supp3, "aborted_run_inventories_sha256": aborted_invs,
                               "aborted_attempt_2_inventory_sha256": sha(aborted), "aborted_attempts_record_sha256": sha(C / "aborted-attempts.md"), "structural_manifest": final["manifest_sha256"],
                               "structural_receipt": structural_receipt["receipt_identity_sha256"], "census_manifest": m["manifest_sha256"],
                               "calendar_hash": cal_hash, "traceability_identity": trace, "isolation_evidence_sha256": sha(C / "isolation-probe-evidence.json"),
                               "guard_projection_sha256": sha(proj_path), "reason_map_identity": reason_map_identity(), "test_output_sha256": sha(C / "test-output.txt")},
                "checks": checks, "all_passed": all(c["pass"] for c in checks),
                "outstanding_s4_prerequisites": ["100% registered traceability", "independent inference-test completeness", "owner review of the census"]}
    (C / "preflight-evidence.json").write_bytes(json.dumps(evidence, sort_keys=True, indent=1).encode() + b"\n")
    return {"all_passed": evidence["all_passed"], "failed": [c["check"] for c in checks if not c["pass"]], "preflight_hash": sha(C / "preflight-evidence.json")}


if __name__ == "__main__":
    print(json.dumps(main(*sys.argv[1:3])))
