"""IR011-S3-C formal outcome-free historical census entry point (Linux, WSL2 native ext4). Scoring is not reachable here.

Trusted coordinator (unconfined): validates the structural and census receipts against identities from the trusted records,
checks the committed implementation, then processes the 148 registered dates chronologically. For each date it stages and
authenticates only that date's released files, writes the date's grant list and launches ONE fresh Landlock/seccomp worker.
Afterwards the deterministic aggregator (no value access) recomputes every decision from the persisted normalized records,
compares it with the worker's own, seals the decisions and writes the outcome-free census outputs.

Usage (WSL): python3 s3c_run_census.py REAL_BASE MANIFEST CENSUS_RECEIPT STRUCTURAL_RECEIPT CENSUS_EXPECTED STRUCTURAL_EXPECTED
             GUARD_PROJECTION PREFLIGHT STAGE OUT
"""
from __future__ import annotations

import json
import subprocess
import sys
from hashlib import sha256
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(REPO / "strategies/iracs/src/python")]

from iracs.s3_broker import canonical  # noqa: E402
from iracs.s3_census import guards_from_projection  # noqa: E402
from iracs.s3_resources import peak_rss_mb  # noqa: E402
from iracs.s3_stream import aggregate_stream, file_meta, verify_seal_file  # noqa: E402
from iracs.s3_coordinator import Stager, run_days  # noqa: E402
from iracs.s3_receipts import CENSUS, STRUCTURAL, validate_receipt  # noqa: E402

WORKER = REPO / "strategies/iracs/tools/s3c_worker.py"
BINDING = {"pool": "SHARED", "profile": "B", "limit": "1.0"}


def file_sha(path: str) -> str:
    return sha256(Path(path).read_bytes()).hexdigest()


def git(*args: str) -> str:
    return subprocess.run(["git", "-c", "safe.directory=*", "-C", str(REPO), *args], capture_output=True, text=True, check=True).stdout.strip()


def main(real_base, manifest_path, census_receipt_path, structural_receipt_path, census_expected_path, structural_expected_path,
         projection_path, preflight_path, stage, out) -> dict:
    manifest = json.loads(Path(manifest_path).read_bytes())
    census = json.loads(Path(census_receipt_path).read_bytes())
    structural = json.loads(Path(structural_receipt_path).read_bytes())
    census_expected = json.loads(Path(census_expected_path).read_bytes())
    structural_expected = json.loads(Path(structural_expected_path).read_bytes())
    validate_receipt(structural, STRUCTURAL, structural_expected)
    grants = validate_receipt(census, CENSUS, {k: v for k, v in census_expected.items() if k != "preflight_hash"},
                              structural_identity=structural["receipt_identity_sha256"])
    if census["bindings"]["artifact_manifest_sha256"] != manifest["manifest_sha256"] or manifest.get("tier") != "HISTORICAL":
        raise SystemExit("STOP: the census receipt does not bind this manifest")
    if census["preflight_hash"] != census_expected["preflight_hash"] or census["preflight_hash"] != file_sha(preflight_path):
        raise SystemExit("STOP: the census receipt preflight hash is not the recorded preflight evidence")
    if file_sha(projection_path) != census["bindings"]["guard_projection_sha256"]:
        raise SystemExit("STOP: the guard projection differs from the receipt binding")
    head = git("rev-parse", "HEAD")
    if head != census["bindings"]["s3_integration_commit"] or git("status", "--porcelain", "--", "strategies/iracs/src", "strategies/iracs/tools"):
        raise SystemExit("STOP: the execution implementation is not exactly the committed receipt-bound commit")
    outdir, stagedir = Path(out), Path(stage)
    outdir.mkdir(parents=True, exist_ok=False)
    stagedir.mkdir(parents=True, exist_ok=True)

    def launch(day, grant_list, workdir):
        gpath = Path(workdir) / "grants.json"  # written before the worker confines itself
        gpath.write_bytes(canonical(grant_list))
        proc = subprocess.run([sys.executable, str(WORKER), manifest_path, str(stagedir), str(gpath), str(workdir), day, json.dumps(BINDING)],
                              capture_output=True, text=True)
        if proc.returncode:
            raise SystemExit(f"STOP: worker for {day} failed: {proc.stderr[-1200:]}")
        return {"day": day, **file_meta(Path(workdir) / f"day-{day}.json")}  # compact metadata only; the body stays on disk

    stager = Stager(real_base, stagedir, manifest)
    day_meta, staging_log = run_days(manifest, stager, outdir / "workers", launch)
    coordinator_rss = peak_rss_mb()
    guards = guards_from_projection(json.loads(Path(projection_path).read_bytes()))
    calendar = tuple(manifest["calendar"])
    for name, data in (("staging-log.json", canonical(staging_log)), ("worker-grants.json", canonical(stager.grant_log))):
        with open(outdir / name, "xb") as handle:
            handle.write(data)
    extra = {"run_identity": outdir.name, "census_receipt_identity_sha256": census["receipt_identity_sha256"], "manifest_sha256": manifest["manifest_sha256"],
             "preflight_hash": census["preflight_hash"], "grants": sorted(grants), "staging_log_sha256": sha256(canonical(staging_log)).hexdigest(),
             "staged_value_files": sum(e["kind"] == "values" for e in staging_log), "staged_files": len(staging_log)}
    agg = aggregate_stream(day_meta, calendar, manifest, census["bindings"]["protocol_core_hash"], census["bindings"]["registration_hash"],
                           guards, {"artifact_tier": "HISTORICAL"}, outdir, extra_result=extra, extra_files=("staging-log.json", "worker-grants.json"))
    verify_seal_file(outdir / "decision-seal.json", census["bindings"]["protocol_core_hash"], census["bindings"]["registration_hash"], calendar,
                     agg["decision_seal_sha256"])
    worker_rss = []
    for d in calendar:
        m = json.loads((outdir / "workers" / f"worker-{d}" / "worker-metrics.json").read_bytes())
        worker_rss.append(m["peak_rss_mb"])
    metrics = {"schema": "IRACS-IR011-S3-C-OPERATIONAL-METRICS-0.1", "operational_only": True, "run_identity": outdir.name,
               "coordinator_peak_rss_mb_after_workers": coordinator_rss, "aggregator_peak_rss_mb": agg["peak_rss_mb"],
               "worker_peak_rss_mb_max": max(worker_rss), "worker_peak_rss_mb_median": sorted(worker_rss)[len(worker_rss) // 2],
               "workers": len(worker_rss), "output_sizes_bytes": agg["sizes"]}
    with open(outdir / "operational-metrics.json", "xb") as handle:
        handle.write(canonical(metrics))
    result = agg["result"]
    return {"normalized_records": result["normalized_record_count"], "decisions": result["decision_record_count"],
            "decision_seal_sha256": result["decision_seal_sha256"], "access_log_entries": result["access_log_entries"], "metrics": metrics}


if __name__ == "__main__":
    print(json.dumps(main(*sys.argv[1:11])))
