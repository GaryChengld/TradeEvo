"""Focused acceptance probes. All approval and receipt contents are invented."""
import json
import sys
from collections import Counter
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

IR = Path(__file__).resolve().parents[5]
sys.path[:0] = [str(IR / "src/python"), str(IR / "tests")]
from iracs import s4_authorize as A, s4_launcher as L, s4_trust as T
from test_ir011_s4_final_controls import FC3TrustedEvidence, make_git_repo


def sha(raw):
    return sha256(raw).hexdigest()


def matrix_evidence():
    matrix = (IR / L.REPO_PATHS["traceability_matrix"]).read_bytes()
    assert sha(matrix) == "b33d842f4395a5d54fdd013d9634405375355571f479ec471f8b6cab0c17c6c2"
    root = IR / "research/IR011-S4-readiness/final-controls/closure-001"
    paths = list((root / "test-records/closeout-001").glob("*/record-*.json"))
    assert len(paths) == 23
    assert {sha(p.read_bytes()) for p in paths} == {r["sha256"] for r in json.loads(matrix)["test_records"]}
    totals = {}
    for path in paths:
        record = json.loads(path.read_bytes())
        assert record["head"] == "5770cebeb0ca6097e29b91ae5c312a201491bc81"
        assert record["implementation_paths_modified_since_head"] is False
        counts = Counter(record["tests"].values())
        assert all(counts[k] == v for k, v in record["totals"].items())
        totals.setdefault(record["platform"], Counter()).update(counts)
    reviewed = T.load_reviewed(IR, L.REVIEWED_EVIDENCE_PATH, L.REVIEWED_EVIDENCE_SHA256)
    print("MATRIX", T.validate_matrix(matrix, ir=IR, pins=L.PRODUCTION_PINS, reviewed=reviewed,
                                     implementation_ok=lambda commit: L._implementation_matches(commit, "PRODUCTION")))
    print("TEST RECORDS", totals)
    hashes = {
        "owner-refresh-code-r2.sh": "362f90825330f3c8d3d3a9021d20b4509f15edba1a0f3925abb4df45bf13f530",
        "owner-run-fixed-roots-preflight-r2.sh": "281978fab3ffcd776bdef5060b4b919f28f709bf1ae551ed4d5bdcd88d5220bc",
        "owner-launch-s4.sh": "cc0bac304d00c087bd2570c5f1da46473db11749a83da7722404c76f6c37f3ef",
    }
    for name, expected in hashes.items():
        assert sha((root / "deployment" / name).read_bytes().replace(b"\r\n", b"\n")) == expected
    print("RUNBOOK: all three LF script digests match.")


def handoff():
    with TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        root = Path(tmp)
        repo, git, impl = make_git_repo(root)
        home = root / "home"
        home.mkdir()
        (repo / "preflight-publication.md").write_text("Invented preflight publication.\n")
        git("add", "-A")
        git("commit", "-q", "-m", "invented preflight publication")
        f = git("rev-parse", "HEAD").stdout.decode().strip()
        run = L.REGISTERED_RUN_ID
        trusted = {k: f"{i+1:064x}" for i, k in enumerate(L.BINDING_KEYS)}
        trusted.update(implementation_commit=f, field_scope_sha256=L.FIELD_SCOPE_SHA256,
                       _files={"owner_authorization": L.REPO_PATHS["owner_authorization"]})
        record = {k: trusted[k] for k in L.BINDING_KEYS if k != "owner_authorization_record_sha256"}
        record.update(schema=T.OWNER_RECORD_SCHEMA, authority="PROJECT_OWNER",
                      approval="EXPLICIT_OWNER_WRITTEN_APPROVAL", run_id=run, single_run=True, grants=list(L.GRANTS))
        raw = FC3TrustedEvidence.owner_md(record)
        owner = repo / L.REPO_PATHS["owner_authorization"]
        owner.parent.mkdir(parents=True)
        owner.write_bytes(raw)
        git("add", "-A")
        git("commit", "-q", "-m", "invented separate owner approval")
        a = git("rev-parse", "HEAD").stdout.decode().strip()
        assert len({impl, f, a}) == 3
        trusted.update(implementation_commit=a, owner_authorization_record_sha256=sha(raw))
        with patch.object(L, "IR", repo), patch.object(L, "load_values", side_effect=AssertionError("value read")), \
                patch.object(L, "reserve_run", side_effect=AssertionError("reservation")):
            assert L._implementation_matches(f, "PRODUCTION")
            A.assemble_from_trusted(trusted, run, home)
            receipt = json.loads(A.receipt_path(home, run).read_bytes())
            assert receipt["bindings"]["implementation_commit"] == a
            L.authenticate_receipt("PRODUCTION", receipt, trusted, run)
            print("HANDOFF positive parent: owner record bound to F, assembled receipt bound to A; parent admitted both.")

            def confined_gate(receipt):
                order_commit = receipt["bindings"]["implementation_commit"]
                with patch.object(L, "_CONFINED", [True]):
                    return L.authenticate_receipt("PRODUCTION", receipt, trusted, run,
                                                  implementation_ok=lambda commit: commit == order_commit)

            try:
                confined_gate(receipt)
            except L.ReceiptError as exc:
                assert "owner record binding implementation_commit differs" in str(exc)
                print("HANDOFF negative child: documented F -> A sequence refused:", exc)
            else:
                raise AssertionError("unexpected admission")
            control = A.build_receipt({**trusted, "implementation_commit": f}, run)
            L.authenticate_receipt("PRODUCTION", control, trusted, run)
            confined_gate(control)
            print("HANDOFF positive child: same owner-approved F binding in the invented receipt passes both gates.")


if __name__ == "__main__":
    matrix_evidence()
    handoff()

