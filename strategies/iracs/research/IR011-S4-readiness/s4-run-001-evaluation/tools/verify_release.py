"""IR011-S4 S4-RUN-001: independent checks of the five owner-released run files (seal, manifest, receipt, verification report, completion ledger)
against the owner-recorded seal digest and the bindings report verified before the run. Reads only the released copies. Reads no value file.

    python3 -B verify_release.py RELEASE_DIR BINDINGS_REPORT IRACS_SRC_PYTHON
IRACS_SRC_PYTHON is the repository's strategies/iracs/src/python (for the launcher's own canonical JSON form).
"""
import hashlib
import json
import sys
from pathlib import Path

D, BIND, SRC = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
OWNER_SEAL = "0f7c2010062b54f6ea94ecc9b4f67c7f36697c447c1ce0b03faaaa23068b4cb3"
F = "f9c92e85450156d223bee4157b5e5745b3fe80b1"
sys.path.insert(0, SRC)
from iracs.s3_broker import canonical as canon      # the launcher's own canonical form

sha = lambda b: hashlib.sha256(b).hexdigest()
raw = {p.name: p.read_bytes() for p in D.iterdir() if p.is_file()}
J = {n: json.loads(b) for n, b in raw.items() if n.endswith(".json")}
seal, man, rec, vr, led = J["COMPLETION-SEAL.json"], J["launch-manifest.json"], J["receipt.json"], J["verification-report.json"], J["completion-S4-RUN-001.json"]
ok = []


def chk(name, cond):
    ok.append(bool(cond))
    print(("PASS " if cond else "FAIL ") + name)


body = {k: v for k, v in seal.items() if k != "seal_identity_sha256"}
chk("seal identity recomputes from its body (canonical JSON)", sha(canon(body)) == seal["seal_identity_sha256"])
chk("seal identity equals the digest the launch returned and the owner recorded", seal["seal_identity_sha256"] == OWNER_SEAL)
chk("seal verification_status PASS, mode PRODUCTION, confinement LOCKED, run S4-RUN-001",
    seal["verification_status"] == "PASS" and seal["mode"] == "PRODUCTION" and seal["confinement"] == "LOCKED" and seal["run_id"] == "S4-RUN-001")
for n in ("launch-manifest.json", "receipt.json", "result.json", "verification-report.json"):
    if n in raw:
        chk(f"sealed digest of {n} equals the file", seal["files"][n] == sha(raw[n]))
if "result.json" in raw:
    chk("result_sha256 / verification_report_sha256 fields equal the files", seal["result_sha256"] == sha(raw["result.json"]) and seal["verification_report_sha256"] == sha(raw["verification-report.json"]))
chk("completion ledger: seal file digest, seal identity, receipt identity", led["seal_file_sha256"] == sha(raw["COMPLETION-SEAL.json"]) and led["seal_identity_sha256"] == seal["seal_identity_sha256"] and led["receipt_identity_sha256"] == seal["receipt_identity_sha256"])
chk("sealed set = the six other mandatory files; protected and restricted classes as registered",
    set(seal["files"]) == {"launch-manifest.json", "receipt.json", "result.json", "verification-report.json", "verifier-inputs.json", "verifier-outcomes.json"}
    and seal["protected_files"] == ["verifier-outcomes.json"] and seal["restricted_files"] == ["verifier-inputs.json"]
    and seal["file_classes"]["verifier-outcomes.json"] == "PROTECTED_OUTCOME_NEVER_EXPORTED" and seal["file_classes"]["verifier-inputs.json"] == "RESTRICTED_OUTCOME_FREE_PRIVATE")
chk("seal bindings_sha256 = sha(canonical(manifest bindings)) = sha(canonical(receipt bindings))", seal["bindings_sha256"] == sha(canon(man["bindings"])) == sha(canon(rec["bindings"])))
chk("manifest bindings == receipt bindings", man["bindings"] == rec["bindings"])
chk("receipt identity agrees in seal, manifest, receipt, verification report and ledger",
    len({seal["receipt_identity_sha256"], man["receipt_identity_sha256"], rec["receipt_identity_sha256"], vr["receipt_identity_sha256"], led["receipt_identity_sha256"]}) == 1)
chk("receipt file sha256 = the assemble report 5a718970...", sha(raw["receipt.json"]) == "5a7189702f2ec79e8879c50d17196930fde31e0fbecae57f08cdf2ec298982bb")
chk("receipt identity = the assemble report a73e558b...", rec["receipt_identity_sha256"] == "a73e558b0c43c02a2acb549d397d186aaeab33bf575a5458e32cf4551c7c7612")
b = json.loads(next(l for l in BIND.read_text().splitlines() if l.startswith('{"bindings"')))["bindings"]
diff = sorted(k for k in set(b) | set(man["bindings"]) if b.get(k) != man["bindings"].get(k))
print("keys differing between the verified pre-run bindings report and the run's bindings:", diff)
chk("run bindings equal the verified pre-run bindings in every key except the owner record digest (added once the record existed)", diff == ["owner_authorization_record_sha256"])
chk("implementation commit in seal, manifest and receipt is F", seal["implementation_commit"] == man["bindings"]["implementation_commit"] == rec["bindings"]["implementation_commit"] == F)
chk("owner record digest = the approved record 7e55cb2e...", man["bindings"]["owner_authorization_record_sha256"] == "7e55cb2e03ae73076a3168436c5d3b03b8e09efbf92855ec81203d0a79f22c5f")
chk("field scope digest = registered d75ed3fc...", man["field_scope_sha256"] == "d75ed3fca29fdb6c6afb071d96849d3e376fc61e35f418d9eef26403d1ad50eb")
chk("receipt grant = the one registered grant", rec["grants"] == ["OUTCOME_VALUE_READ_FOR_THE_REGISTERED_S4_SCORING_RUN"])
chk("verification report: exit 0, status PASS; result, outcomes, inputs and verifier digests agree with the seal",
    vr["exit_code"] == 0 and vr["report"]["status"] == "PASS" and vr["report"]["result_sha256"] == seal["result_sha256"]
    and vr["outcomes_sha256"] == seal["files"]["verifier-outcomes.json"] and vr["inputs_sha256"] == seal["files"]["verifier-inputs.json"] and vr["verifier_sha256"] == seal["verifier_sha256"])
chk("verification report covers every sealed decision record and all bootstrap draws",
    vr["report"]["checks_performed"]["sealed_records_checked"] == 3848 and vr["report"]["checks_performed"]["bootstrap_draws_recomputed"] == 830000
    and vr["report"]["checks_performed"]["bootstrap_comparisons_recomputed"] == 83 and vr["report"]["comparisons"]["estimable"] == 83 and vr["report"]["comparisons"]["not_evaluable"] == 0)
print("verification profile:", vr["profile"], "| verifier:", vr["report"]["verifier"])
print("ALL PASS" if all(ok) else "SOME FAILED", sum(ok), "of", len(ok))
sys.exit(0 if all(ok) else 1)
