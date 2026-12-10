"""Authenticate independent IR009 PRIMARY and IR010 artifact inventories."""
from pathlib import Path
import re

from iracs.artifacts import read_verified, sha, strict_json
from iracs.calendar import authorized_calendar
from iracs.census_contract import configuration
from iracs.data import PRIMARY
from iracs.package_c_evaluator import (CS2_SEAL, IR010_D02_REPORT,
    IR010_INVENTORY_SHA256, IR010_PREDICTION_SEAL)
from iracs.validation_run import CensusReplay, verify_release_chain
from iracs.value_release import ValueJournal
from iracs.release import validate_support
from iracs.census_contract import forecast_configuration, validation_configuration
from iracs.support import VERSION as SUPPORT_SCHEMA
from iracs.artifacts import canonical
from prepare_package_c_s4_input_manifest import _identity_dirs

HEX = re.compile(r"^[0-9a-f]{64}$")
PRIMARY_CENSUS_SEAL = "97f87247b914bbfaabb77034ce369d896d4837a31be77199820c62e0455aed78"
PRIMARY_CENSUS_TIP = "e228210f4c87040250e88b53bda710a356df3786ed4431973c24ebb8d532ba96"
PRIMARY_SCOPE = "1e4dbbafa656c6379f81a72aa049ec8de9e7f08295ca61dc54a5ff68597ec8d6"
PRIMARY_MATCHING = "6aec66148abcd58f07b3e292a19348ae64252cfa5020c29b6215a979f277571f"
PRIMARY_CONTRACT = "IRACS-DATA-0.2"


def verify_primary_census(run_root, inventory_path, *, inventory_sha256,
                          source_manifest_sha256, dates, ir010_run_root):
    run_root, inventory_path = Path(run_root).resolve(strict=True), Path(inventory_path).resolve(strict=True)
    raw = inventory_path.read_bytes()
    if sha(raw) != inventory_sha256 or inventory_sha256 != PRIMARY_CENSUS_SEAL:
        raise ValueError("PRIMARY census completion inventory identity mismatch")
    inventory = strict_json(raw)
    matching = configuration()
    if sha(canonical(matching)) != PRIMARY_MATCHING:
        raise ValueError("PRIMARY frozen matching configuration identity mismatch")
    journal = CensusReplay(run_root / "journal", dates, matching, PRIMARY_CONTRACT,
        PRIMARY_SCOPE, source_manifest=source_manifest_sha256, sealed_run=run_root,
        inventory=inventory, seal=PRIMARY_CENSUS_SEAL, tip=PRIMARY_CENSUS_TIP)
    if journal.identity != {"seal": PRIMARY_CENSUS_SEAL, "tip": PRIMARY_CENSUS_TIP,
                            "lineage": journal.root.name}:
        raise ValueError("PRIMARY source census identity mismatch")
    if journal.root.name != "4d80ae6234f93ce94dd342bf9893d34c3e03e4a0187e8c92b1a15929e93f1f28":
        raise ValueError("PRIMARY census journal lineage differs from accepted lineage")
    ir010_run_root = Path(ir010_run_root).resolve(strict=True)
    value_ledger = ValueJournal(ir010_run_root / "ledgers" / "PRIMARY", journal,
        configuration=forecast_configuration(validation_configuration()))

    features = {}
    previous, previous_value = None, None
    for day in dates:
        # Verify each IR010 DECIDE against the source DECIDE before exposing
        # the current source OPEN/RELEASE to this read-only lineage audit.
        seal_id, seal_row = journal._receipt(day, "SEAL")
        decide_id, decide_row = journal._receipt(day, "DECIDE")
        value_decide_id, value_decide = value_ledger.receipt(day, "DECIDE")
        if (seal_id is None or decide_id is None or value_decide_id is None or
                journal._tip_before(day) != previous or seal_row["parent"] != previous or
                decide_row["parent"] != seal_id or
                seal_row["payload"].get("previousRelease") != previous or
                decide_row["payload"].get("seal") != seal_id or
                value_decide["parent"] != previous_value or
                value_decide["payload"].get("support_decide") != decide_id):
            raise ValueError("PRIMARY or IR010 DECIDE does not bind the prior release and source SEAL")
        journal.visible.add(day)
        open_id, open_row = journal._receipt(day, "OPEN")
        release_id, release_row = journal._receipt(day, "RELEASE")
        value_open_id, value_open = value_ledger.receipt(day, "OPEN")
        value_release_id, value_release = value_ledger.receipt(day, "RELEASE")
        if (open_id is None or release_id is None or value_open_id is None or value_release_id is None or
                open_row["parent"] != decide_id or release_row["parent"] != open_id or
                journal._chain_before(day, "RELEASE") != open_id or
                open_row["payload"].get("support") != release_row["payload"].get("support") or
                release_row["payload"] != {**seal_row["payload"], **open_row["payload"]} or
                value_open["parent"] != value_decide_id or
                value_open["payload"].get("support_open") != open_id or
                value_release["parent"] != value_open_id or
                value_release["payload"].get("support_release") != release_id or
                value_release["payload"].get("values") != value_open["payload"].get("values")):
            raise ValueError("PRIMARY source release and IR010 value receipts do not reconcile")
        _decide_identity, availability_identity = journal.committed_decide(day)
        journal._artifact(day, "availability", availability_identity,
                          "IRACS-AVAILABILITY-MARK-0.2")
        feature_identity = seal_row["payload"]["features"]
        feature_rows = journal.features(day, feature_identity)
        support_identity = open_row["payload"]["support"]
        support_rows = journal._artifact(day, "support", support_identity, SUPPORT_SCHEMA)
        validate_support(support_rows, day, PRIMARY_CONTRACT)
        if len(feature_rows) != 24 or len(support_rows) != 24:
            raise ValueError("PRIMARY census artifact does not cover 24 scheduled clocks")
        features[day] = {"root": str((journal.root / day / "features").resolve()),
                         "identity": feature_identity}
        previous, previous_value = release_id, value_release_id
    if previous != PRIMARY_CENSUS_TIP:
        raise ValueError("PRIMARY final release tip differs from the frozen census")
    return journal, inventory, features


def build_primary_manifest(config_path):
    config = strict_json(Path(config_path).read_bytes())
    if config.get("scope") != "PRIMARY_ONLY_AMENDMENT_003":
        raise ValueError("configuration is not the registered PRIMARY-only amendment")
    dates = authorized_calendar(Path(config["calendar"]))
    if len(dates) != 148:
        raise ValueError("PRIMARY manifest calendar does not match frozen 148-date design")
    ir010_root = Path(config["ir010_run_root"]).resolve(strict=True)
    ir010_inventory_path = Path(config["ir010_completion_inventory"]).resolve(strict=True)
    ir010_inventory_bytes = ir010_inventory_path.read_bytes()
    if sha(ir010_inventory_bytes) != IR010_INVENTORY_SHA256:
        raise ValueError("IR010 completion inventory identity mismatch")
    ir010_inventory = strict_json(ir010_inventory_bytes)
    primary_root = Path(config["primary_census_run_root"]).resolve(strict=True)
    primary_inventory_path = Path(config["primary_census_inventory"]).resolve(strict=True)
    primary_inventory_sha = config["primary_census_inventory_sha256"]
    journal, _source_inventory, support_refs = verify_primary_census(
        primary_root, primary_inventory_path, inventory_sha256=primary_inventory_sha,
        source_manifest_sha256=config["source_manifest_sha256"], dates=dates,
        ir010_run_root=ir010_root)

    seal_root = ir010_root / "prediction-seal"
    _, seal_rows = read_verified(seal_root, IR010_PREDICTION_SEAL,
        "IRACS-IR010-PREDICTION-SEAL-0.1", key_fields=("run_id",))
    if len(seal_rows) != 1:
        raise ValueError("expected one sealed IR010 prediction record")
    source_id = seal_rows[0]["source_censuses"].get("PRIMARY")
    expected_source = {"seal": PRIMARY_CENSUS_SEAL, "tip": PRIMARY_CENSUS_TIP,
                       "lineage": journal.root.name}
    if source_id != expected_source:
        raise ValueError("IR010 PRIMARY source reference differs from original census seal/tip/lineage")

    lineage_roots = sorted(p for p in (ir010_root / "ledgers" / "PRIMARY").iterdir()
                           if p.is_dir() and HEX.fullmatch(p.name))
    if len(lineage_roots) != 1:
        raise ValueError("expected one sealed IR010 PRIMARY value lineage")
    ledger_root = lineage_roots[0]
    ledger = ValueJournal(ir010_root / "ledgers" / "PRIMARY", journal,
                          configuration=forecast_configuration(validation_configuration()))
    if ledger.root != ledger_root:
        raise ValueError("IR010 PRIMARY ledger lineage differs from frozen source lineage")
    if verify_release_chain(ledger) != seal_rows[0]["tips"].get("PRIMARY"):
        raise ValueError("IR010 PRIMARY value release chain differs from prediction seal")

    forecasts, values = {}, {}
    for day in dates:
        folder = ledger_root / day
        forecasts[day] = _identity_dirs(folder / "predictions", "PRIMARY prediction",
            "IRACS-PREDICTION-0.1", ir010_inventory, ir010_root)
        values[day] = _identity_dirs(folder / "values", "PRIMARY value",
            "IRACS-RISK-VALUES-0.1", ir010_inventory, ir010_root)

    report_root = ir010_root / "evaluation"
    report_artifact = report_root / IR010_D02_REPORT
    if sha((report_artifact / "manifest.json").read_bytes()) != IR010_D02_REPORT:
        raise ValueError("IR010 D02 report artifact identity mismatch")
    manifest = {
        "schema": "IRACS-PKC-C-S4-PRIMARY-INPUT-MANIFEST-0.1",
        "status": "SEALED_COMPLETE_PRIMARY_ONLY",
        "scope": "PRIMARY_ONLY_AMENDMENT_003",
        "amendmentSha256": config["amendment_sha256"],
        "conditions": {"PRIMARY": {"forecast": forecasts, "value": values,
                                      "support": support_refs}},
        "deferredConditions": {"DELAY5": {"status": "NOT_ASSESSABLE",
              "reason": "MISSING_ORIGINAL_SEALED_CENSUS_DEPENDENCY"}},
        "configurationRobustness": "NOT_ASSESSABLE",
        "primaryCensus": {"runId": "IR009-S01-001", "contract": PRIMARY_CONTRACT,
            "archiveSha256": config["primary_census_archive_sha256"],
            "inventorySha256": primary_inventory_sha, "seal": PRIMARY_CENSUS_SEAL,
            "tip": PRIMARY_CENSUS_TIP, "lineage": journal.root.name,
            "runRoot": str(primary_root), "inventoryPath": str(primary_inventory_path)},
        "ir010": {"runId": "IR010-001", "inventorySha256": IR010_INVENTORY_SHA256,
            "predictionSeal": IR010_PREDICTION_SEAL, "reportIdentity": IR010_D02_REPORT,
            "runRoot": str(ir010_root), "inventoryPath": str(ir010_inventory_path)},
        "cS2Seal": CS2_SEAL, "calendar": dates,
        "sourceManifestSha256": config["source_manifest_sha256"]}
    destination = Path(config["input_manifest"])
    if destination.exists():
        raise FileExistsError(destination)
    raw = canonical(manifest)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(raw)
    return {"manifest": str(destination), "manifestSha256": sha(raw),
            "status": manifest["status"], "primaryForecastArtifacts": len(forecasts),
            "primaryValueArtifacts": len(values), "primaryFeatureArtifacts": len(support_refs),
            "primaryCensusInventorySha256": primary_inventory_sha,
            "ir010InventorySha256": IR010_INVENTORY_SHA256}


if __name__ == "__main__":
    import argparse
    import json
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True)
    args = parser.parse_args()
    print(json.dumps(build_primary_manifest(args.config), sort_keys=True, separators=(",", ":")))
