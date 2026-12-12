"""Activation audit checks. All owner records and preflight mutations are invented."""
import json
import sys
from collections import Counter
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

IR = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(IR / "src/python"), str(IR / "tests")]
from iracs import s4_launcher as L, s4_trust as T
from test_ir011_s4_final_controls import AC1ActivatedScoringGate, FC3TrustedEvidence


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def main():
    commit = "17e8e777a8d52746cd597f5a455d31f00573154a"
    closure = IR / "research/IR011-S4-readiness/final-controls/closure-001"
    matrix = IR / L.REPO_PATHS["traceability_matrix"]
    assert digest(matrix) == "c95b21f3de9d8aaf5a3d60950181dc920bb41e4996e36c03cb961d96e0fac849"
    rev = json.loads(matrix.read_bytes())
    records = list((closure / "test-records/activation-001").glob("*/record-*.json"))
    assert len(records) == 23 and {digest(p) for p in records} == {r["sha256"] for r in rev["test_records"]}
    counts = {}
    for path in records:
        row = json.loads(path.read_bytes())
        assert row["head"] == commit and row["implementation_paths_modified_since_head"] is False
        totals = Counter(row["tests"].values())
        assert all(totals[k] == n for k, n in row["totals"].items())
        counts.setdefault(row["platform"], Counter()).update(totals)
    reviewed = T.load_reviewed(IR, L.REVIEWED_EVIDENCE_PATH, L.REVIEWED_EVIDENCE_SHA256)
    print("Matrix admission:", T.validate_matrix(matrix.read_bytes(), ir=IR, pins=L.PRODUCTION_PINS,
                                                reviewed=reviewed, implementation_ok=lambda c: c == commit))
    print("Recorded totals:", counts)
    for name, expected in {
        "owner-refresh-code.sh": "d04cc2321353de61e42cf6351e4a34e6a6ba390eb27ef4048c219cf85f17e2f5",
        "owner-run-fixed-roots-preflight.sh": "7c78e36838b08c40e06939a430a0df77ffadc7da9fafeffa38c3dc480f6eb14d",
    }.items():
        raw = (closure / "deployment" / name).read_bytes().replace(b"\r\n", b"\n")
        assert sha256(raw).hexdigest() == expected
    print("Both script LF digests match the handoff.")
    ac = AC1ActivatedScoringGate()
    ac.setUp()
    try:
        receipt = ac.receipt()
        owner = ac.root / L.REPO_PATHS["owner_authorization"]
        owner.write_bytes(owner.read_bytes() + b"\n")
        assert digest(owner) != ac.trusted["owner_authorization_record_sha256"]
        with patch.object(L, "load_values", side_effect=AssertionError("value access")):
            L.authenticate_receipt("PRODUCTION", receipt, ac.trusted, ac.RUN)
        print("NEGATIVE: owner-record bytes changed after the trusted hash, but receipt authentication minted a context.")
    finally:
        ac.doCleanups()

    pre = FC3TrustedEvidence()
    report, trusted = pre.good_preflight()
    report["run_id_checked"] = "S4-RUN-999"
    report["boundary"]["bootstrap_run"] = True
    report["boundary"]["census_rerun"] = True
    pre.preflight_check(report, trusted)
    print("NEGATIVE: a fixed-root report attesting a different run and computation outside the dry boundary was admitted.")


if __name__ == "__main__":
    main()
