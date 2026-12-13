"""The two audit probes (activation-001/audit-001/probe.py) re-run against the repaired code. Invented owner records and preflight mutations only.

Before the repair both probes ended in NEGATIVE lines (a context was minted; the report was admitted). After it each must be REFUSED, and the
unmutated control must still be accepted, so a refusal cannot come from a broken fixture.
"""
import sys
from pathlib import Path
from unittest.mock import patch

IR = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(IR / "src/python"), str(IR / "tests")]
from iracs import s4_launcher as L, s4_trust as T
from iracs.s3_receipts import ReceiptError
from test_ir011_s4_final_controls import AC1ActivatedScoringGate, FC3TrustedEvidence


def main():
    outcome = {}
    ac = AC1ActivatedScoringGate()
    ac.setUp()
    try:
        receipt = ac.receipt()
        L.authenticate_receipt("PRODUCTION", receipt, ac.trusted, ac.RUN)
        print("PROBE 1 control: the unaltered invented receipt and record are accepted")
        owner = ac.root / L.REPO_PATHS["owner_authorization"]
        owner.write_bytes(owner.read_bytes() + b"\n")                            # the audit's byte change after the trusted hash
        try:
            with patch.object(L, "load_values", side_effect=AssertionError("value access")):
                L.authenticate_receipt("PRODUCTION", receipt, ac.trusted, ac.RUN)
        except ReceiptError as exc:
            outcome["probe1"] = "REFUSED"
            print("PROBE 1 REFUSED:", str(exc)[:160])
        else:
            outcome["probe1"] = "ADMITTED"
            print("PROBE 1 STILL ADMITTED: owner-record bytes changed after the trusted hash, and a context was minted")
    finally:
        ac.doCleanups()

    pre = FC3TrustedEvidence()
    report, trusted = pre.good_preflight()
    pre.preflight_check(report, trusted)
    print("PROBE 2 control: the unaltered invented fixed-root report is admitted")
    report["run_id_checked"] = "S4-RUN-999"
    report["boundary"]["bootstrap_run"] = True
    report["boundary"]["census_rerun"] = True
    try:
        pre.preflight_check(report, trusted)
    except T.TrustError as exc:
        outcome["probe2"] = "REFUSED"
        print("PROBE 2 REFUSED:", str(exc)[:160])
    else:
        outcome["probe2"] = "ADMITTED"
        print("PROBE 2 STILL ADMITTED: a report attesting another run and computation outside the dry boundary was admitted")
    print("RESULT:", outcome)
    return 0 if outcome == {"probe1": "REFUSED", "probe2": "REFUSED"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
