"""Independent S4 audit probes. Reads checked-in metadata only. All draw inputs are invented."""
import ast
import hashlib
import json
import sys
import tempfile
from collections import Counter
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
IR = HERE.parents[2]
ROOT = IR.parents[1]
sys.path[:0] = [str(IR / "src/python"), str(IR / "tests")]
from iracs import s4_runner as runner
from iracs import seqdecision_evaluation as ev
from iracs.s3_receipts import ReceiptError
from iracs.s4_outcome_adapter import cell_for_classifier
from iracs.s4_preflight import binding_mismatches, validate_scoring_manifest_inventoried
from iracs.s4_receipts import validate_g1_receipt
from iracs.seqdecision_resampler import stream_identity


def canon(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def without(obj, key):
    return {k: v for k, v in obj.items() if k != key}


def load(path):
    return json.loads(path.read_bytes())


def probe():
    pre = HERE.parent
    final = pre / "final"
    g1 = pre / "g1-outcome-structural"
    r2 = g1 / "r2"
    s3 = IR / "research/IR011-S3-historical-support-census"
    core = IR / "research/IR011-S1-protocol-preparation/amendment-001"
    paths = [line["path"] for line in load(core / "core-manifest.json")["document_order"]]
    framed = bytearray(bytes.fromhex("49524143532d5345514445434953494f4e2d302e3100434f524500763100"))
    framed.extend(len(paths).to_bytes(4, "big"))
    for name in paths:
        path = name.encode()
        raw = (core / name).read_bytes().replace(b"\r\n", b"\n").rstrip(b"\n") + b"\n"
        assert b"\r" not in raw and not raw.startswith(b"\xef\xbb\xbf")
        framed.extend(len(path).to_bytes(4, "big") + path + len(raw).to_bytes(8, "big") + raw)
    core_hash = sha(framed)
    registration_hash = sha(canon(load(core / "registration_record.json")))
    score_manifest_path = final / "scoring-artifact-manifest-inventoried-unauthorized.json"
    manifest = load(score_manifest_path)
    receipt = load(final / "draft-scoring-receipt-v5-unauthorized.json")
    b = receipt["bindings"]
    matrix_path = final / "amended-core-traceability-matrix.json"
    matrix = load(matrix_path)
    counts = Counter()
    bad_refs, deferrals = [], []
    for unit in matrix["units"]:
        counts["units"] += 1
        req, state = unit["requires"], unit["state"]
        counts["mapping_required"] += req["production_code_mapping"]
        counts["mapping_claimed"] += req["production_code_mapping"] and state["code_and_test_mapped"]
        counts["independence_required"] += req["independent_inference_verification"]
        counts["independence_claimed"] += req["independent_inference_verification"] and state["independent_inference_verified"]
        if state["deferred_not_verified"]:
            deferrals.append(unit["unit"])
        for ref in unit["code_refs"] + unit["test_refs"]:
            test = "::" in ref
            name, _, sym = ref.partition("::" if test else ":")
            candidates = [IR / "tests" / name] if test else [IR / d / name for d in ("", "src/python/iracs", "tools")]
            path = next((p for p in candidates if p.is_file()), None)
            if path is None:
                bad_refs.append([unit["unit"], ref])
                continue
            tree = ast.parse(path.read_bytes())
            names = {x.name for x in ast.walk(tree) if isinstance(x, (ast.FunctionDef, ast.ClassDef))}
            names |= {x.id for x in ast.walk(tree) if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store)}
            if sym.split(".")[-1] not in names:
                bad_refs.append([unit["unit"], ref])
    assert len({u["unit"] for u in matrix["units"]}) == counts["units"]
    registry_path = pre / "stream-registry-exploratory-148.json"
    registry = load(registry_path)
    calendar = load(r2 / "g1-outcome-manifest.json")["calendar"]
    ch = sha(("\n".join(calendar) + "\n").encode())
    assert calendar == sorted(set(calendar)) and len(calendar) == 148
    streams = {}
    for key in registry["streams"]:
        comparison, population, block, draws = key.split("|")
        streams[key] = sha(canon(dict(family="IRACS-SEQDECISION-0.1", protocol_core_hash=core_hash,
            tier="EXPLORATORY", comparison_id=comparison, population_id=population, calendar_hash=ch,
            block_length=int(block), n_draws=10000, method_id="IRACS-JDMB-1")))
    assert streams == registry["streams"] and len(set(streams.values())) == 83
    assert b["protocol_core_hash"] == core_hash and b["registration_hash"] == registration_hash
    assert b["calendar_hash"] == ch and b["stream_registry_hash"] == sha(canon(registry))
    for key, path in [("artifact_manifest_sha256", score_manifest_path), ("traceability_matrix_sha256", matrix_path),
                      ("s4_preflight_hash", pre / "stage-b/preflight-stage-b-run-001.json"),
                      ("g1_structural_result_sha256", r2 / "run-002/outcome-structural-result.json")]:
        assert b[key] == sha(path.read_bytes()), (key, sha(path.read_bytes()), b[key])
    assert receipt["authorization"]["authorized"] is False and not receipt["grants"] and receipt["status"] == "DRAFT_UNAUTHORIZED"
    assert receipt["receipt_identity_sha256"] == sha(canon(without(receipt, "receipt_identity_sha256")))
    independent_expected = {k: b[k] for k in ("amendment_id", "s4_implementation_commit", "census_decision_seal_sha256")}
    independent_expected.update(protocol_core_hash=core_hash, registration_hash=registration_hash, calendar_hash=ch,
        stream_registry_hash=sha(canon(registry)), traceability_matrix_sha256=sha(matrix_path.read_bytes()),
        s4_preflight_hash=sha((pre / "stage-b/preflight-stage-b-run-001.json").read_bytes()),
        artifact_manifest_sha256=sha(score_manifest_path.read_bytes()))
    assert not binding_mismatches(b, independent_expected)

    census = load(s3 / "s3-c-historical-census/census-manifest.json")
    sealed_values = {p: v for p, v in census["inventory"]["values"].items() if v["role"] == "records"}
    g1_ids = {}
    for location in (g1, r2):
        g1_receipt = load(location / "g1-structural-receipt.json")
        g1_manifest = load(location / "g1-outcome-manifest.json")
        expected = load(location / "g1-trusted-expected-identities.json")
        assert validate_g1_receipt(g1_receipt, expected) == {"OUTCOME_STRUCTURE_READ"}
        assert expected["authorization_record_sha256"] == sha(canon({"g1_owner_authorization": sha((g1 / "owner-authorization-g1.md").read_bytes())}))
        assert expected["artifact_manifest_sha256"] == sha(canon(without(g1_manifest, "manifest_sha256")))
        assert g1_manifest["inventory"]["values"] == sealed_values
        assert expected["entered_keys_sha256"] == sha(canon(load(location / "g1-entered-keys.json")["keys"]))
        g1_ids[location.name] = g1_receipt["receipt_identity_sha256"]
    assert b["g1_receipt_identity_sha256"] == g1_ids["r2"]
    value_manifest = manifest["outcome_inputs"]["files"]
    assert {e["path"]: (e["sha256"], e["length_bytes"], e["day"]) for e in value_manifest} == {
        p: (v["sha256"], v["bytes"], v["day"]) for p, v in sealed_values.items()}
    assert {e["day"] for e in value_manifest} == set(calendar)
    assert sha(canon(value_manifest)) == manifest["outcome_inputs"]["inventory_sha256"]
    census_receipt = load(s3 / "s3-c-historical-census/census-receipt.json")
    assert b["census_receipt_identity_sha256"] == census_receipt["receipt_identity_sha256"]
    projection = load(s3 / "s3-b2-structural-inspection/d02-guard-status-projection.json")
    assert projection["source_path"] == "conditions.PRIMARY_1.00.comparisons.C1.six_clock.calibration.<model>.90"
    c_receipt = IR / "research/PKC-C-S3-evaluator-integration/evidence/primary-only/production-execution/owner-authorized-receipt.json"
    assert projection["identity"]["manifest.json"]["sha256"] in c_receipt.read_text(encoding="utf-8")
    for name, status in (("R0", "ADEQUATE"), ("REF", "ADEQUATE"), ("REF-ALL", "NOT_RECORDED")):
        cells = projection["models"][name]["cells"]
        assert set(cells) == {f"{side}_H{h}" for side in ("PCS", "CCS") for h in (15, 30, 60, 120)}
        assert set(cells.values()) == {status}
    print("METADATA", json.dumps(dict(counts=counts, unresolved_symbol_refs=bad_refs, deferrals=deferrals,
          stream_ids_independently_recomputed=len(streams), g1_receipts=g1_ids, registered_value_entries=len(value_manifest),
          inventoried_decision_entries=len(manifest["decision_inputs"]["files"]), hash_checks="PASS", guards="PASS"), sort_keys=True))

    calls = []
    try:
        runner.run_scoring(receipt, {}, data=(), load_outcomes=lambda: calls.append(True), config={},
                           registration={}, registration_hash="", guards={}, reuse={})
    except ReceiptError:
        pass
    else:
        raise AssertionError("draft was accepted")
    assert calls == []
    cfg, reg, reg_hash = runner.load_s4_context(ROOT)
    import ir011_repair002b_fixtures as fixtures
    invented = fixtures.build_days("small", fixtures.SMALL_CALENDAR, r0_exact_quantiles=False)
    with patch.object(runner, "run_evaluation", return_value="SENTINEL") as stub:
        assert runner.execute_authorized(runner.Authority("invented"), invented, {}, cfg, reg,
                                         reg_hash, {}, {"decisions_equal_sealed": False}) == "SENTINEL"
        assert stub.call_args.kwargs["historical"] is True
    print("AUTHORITY: draft stopped before loader. Constructed Authority reached evaluator stub with historical=True and unverified reuse.")

    changed = json.loads(canon(manifest))
    changed["outcome_inputs"]["files"][0].update(path="../invented.jsonl", day="not-a-date")
    validate_scoring_manifest_inventoried(changed)
    print("MANIFEST: shape validator accepted invented traversal path and bogus date. No path was dereferenced.")

    good = {"state": "COMPLETE", "mae": "4", "observedMae": "4"}
    malformed = dict(good, observedMae="3")
    adapted = cell_for_classifier(malformed)
    horizons = {h: cell_for_classifier(good) for h in ("H15", "H30", "H60", "H120")}
    horizons["H15"] = adapted
    assert ev.classify_outcome("9", horizons) == "SAFE"
    assert ev.classify_outcome("9", {**horizons, "H15": cell_for_classifier(good)}) == "UNSAFE"
    print("ADAPTER: valid producer COMPLETE cell agrees with registered label. Malformed inconsistent COMPLETE cell accepted and can flip label.")

    days = ("2099-01-05", "2099-01-06", "2099-01-07", "2099-01-08", "2099-01-09")
    a = tuple(ev.DateResult(d, "V03", "ENTER", "10:00", "PCS", "SAFE", "9") for d in days)
    b_rows = tuple(ev.DateResult(d, "V02", "NO_TRADE", None, None, "NOT_ENTERED", None) for d in days)
    sid = stream_identity(core_hash, "SYNTHETIC", "SCMP3", "FULL", days, 5)[0]
    result = ev.evaluate_comparison(ev.Comparison("SCMP3", "V03", "V02", "F", False),
                                   {"V03": a, "V02": b_rows}, days, core_hash, {},
                                   expected_stream_id=sid)
    assert result["draw_count"] == 10000 and set(result["intervals"]) == {
        "sey_adverse", "uey_adverse", "sey_favourable", "uey_favourable"}
    assert ev.date_level_metrics(b_rows)["conditional_breach"] is None
    print("SM-8/9 and CR-R: invented zero-entry comparator, 10000 draws, paired intervals present, conditional bootstrap interval absent.")
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp)
        (p / "scoring-result-synth.sha256").write_text("prior", encoding="ascii")
        try:
            runner.publish_result({"invented": True}, p, "synth")
        except FileExistsError:
            assert (p / "scoring-result-synth.json").is_file()
        else:
            raise AssertionError("sidecar conflict did not fail")
    print("PUBLICATION: synthetic sidecar collision left a result JSON behind after the error.")


if __name__ == "__main__":
    probe()




