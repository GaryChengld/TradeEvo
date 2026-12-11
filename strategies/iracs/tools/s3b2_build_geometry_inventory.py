"""IR011-S3-B2 structural preparation: derive the C-S2 PRIMARY geometry inventory.

The derived inventory is NOT an independent historical seal. It is a hash-bound listing derived from the inherited
C-S2 sealed publication (run PKC-C-S2-001, seal 131c1144...), resolved per date through the sealed commit marker
(IRACS-WINDOWS-COMMIT-MARKER-0.1). Geometry is a non-value artifact: its two files per date are hashed (D10).
Only the PRIMARY geometry directory is read. DELAY5 and every other C-S2 directory are never opened.
Usage: python s3b2_build_geometry_inventory.py OUTPUT.json
"""
import hashlib
import json
import re
import sys
from pathlib import Path

RUN = Path(r"C:\Workspaces\sharedData\IRACS\runs\PKC-C-S2-001")
C_S2_SEAL = "131c1144a291db32d1c2b33915f39694c683d94fcd3cca52c74478ae2d7c2ab9"
C_S2_CONFIG_SHA = "62a6d4540f8fe0d6a7ce3935fd77937cac470f4daf33cbe0ea8f52f6f3bf305b"
CALENDAR_SHA = "f3744cefd4e64643c9729ce58dd0df54da84062cc8e4fbbe4306436a3f830e75"
HEX = re.compile(r"^[0-9a-f]{64}$")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def main(out):
    cal_raw = (Path(__file__).resolve().parents[1] / "config" / "authorized-calendar.json").read_bytes()
    if sha(cal_raw) != CALENDAR_SHA:
        raise SystemExit("STOP: calendar identity mismatch")
    calendar = json.loads(cal_raw)["dates"]
    seal_markers = list((RUN / "seal" / ".iracs-commits" / C_S2_SEAL).glob("commit-*.json"))
    if len(seal_markers) != 1:
        raise SystemExit("STOP: the inherited C-S2 seal commit marker is not unique")
    seal = json.loads(seal_markers[0].read_bytes())
    if seal["artifactIdentity"] != C_S2_SEAL or seal["manifestSha256"] != C_S2_SEAL:
        raise SystemExit("STOP: C-S2 seal marker identity mismatch")
    findings, entries, layouts = [], {}, {"visible_directory": 0, "attempt_directory": 0}
    base = RUN / "geometry" / "PRIMARY"
    on_disk = sorted(p.name for p in base.iterdir())
    if on_disk != sorted(calendar):
        findings.append(f"geometry date directories differ from the registered calendar: {len(on_disk)} vs {len(calendar)}")
    for day in calendar:
        ddir = base / day
        commits = ddir / ".iracs-commits"
        visible_ids = sorted(p.name for p in ddir.iterdir() if p.is_dir() and not p.name.startswith("."))
        idents = sorted(p.name for p in commits.iterdir()) if commits.is_dir() else []
        marker = None
        if idents:  # recovery publication: resolved through the sealed commit marker
            if len(idents) != 1 or not HEX.fullmatch(idents[0]):
                findings.append(f"{day}: expected exactly one committed artifact identity, found {len(idents)}")
                continue
            ident = idents[0]
            markers = sorted((commits / ident).glob("commit-*.json"))
            if len(markers) != 1:
                findings.append(f"{day}: commit marker is missing or not unique")
                continue
            marker = json.loads(markers[0].read_bytes())
            attempt = marker["attemptId"]
            visible, attempt_dir = ddir / ident, ddir / ".iracs-attempts" / ident / attempt
            if visible.is_dir() and (visible / "manifest.json").is_file():
                folder, layout = visible, "visible_directory"
            elif attempt_dir.is_dir():
                folder, layout = attempt_dir, "attempt_directory"
            else:
                findings.append(f"{day}: no published directory for the committed identity")
                continue
        else:  # original-run publication: one visible hash directory and no marker (identity checks still apply)
            if len(visible_ids) != 1 or not HEX.fullmatch(visible_ids[0]):
                findings.append(f"{day}: no commit marker and not exactly one visible hash directory")
                continue
            ident, attempt, folder, layout = visible_ids[0], None, ddir / visible_ids[0], "original_run_no_marker"
        layouts[layout] = layouts.get(layout, 0) + 1
        mraw, rraw = (folder / "manifest.json").read_bytes(), (folder / "records.jsonl").read_bytes()
        man = json.loads(mraw)
        checks = {"manifest hash equals the directory identity": sha(mraw) == ident,
                  "manifest hash equals the marker": marker is None or marker["manifestSha256"] == ident,
                  "records hash equals manifest rowsSha256": sha(rraw) == man["rowsSha256"],
                  "records hash equals the marker": marker is None or sha(rraw) == marker["rowsSha256"],
                  "records size equals manifest bytes": len(rraw) == man["bytes"],
                  "record count equals manifest count": rraw.count(b"\n") == man["count"],
                  "lineage run is PKC-C-S2-001": man["lineage"]["run_id"] == "PKC-C-S2-001",
                  "scientific configuration matches": man["lineage"]["scientific_configuration"] ==
                  "4813ae4ee4c5ee2bc738fa68ea900b965d35fb1c6a524113e03f2e500f7c4d4d"}
        for name, ok in checks.items():
            if not ok:
                findings.append(f"{day}: {name} FAILED")
        entries[day] = {"identity": ident, "layout": layout, "count": man["count"], "attempt_id": attempt,
                        "files": {"manifest": {"path": folder.relative_to(RUN).as_posix() + "/manifest.json", "bytes": len(mraw), "sha256": sha(mraw)},
                                  "records": {"path": folder.relative_to(RUN).as_posix() + "/records.jsonl", "bytes": len(rraw), "sha256": sha(rraw)}}}
    ids = [v["identity"] for v in entries.values()]
    if len(set(ids)) != len(ids):
        findings.append("duplicate geometry identities across dates")
    inv = {"schema": "IRACS-IR011-S3-B2-DERIVED-GEOMETRY-INVENTORY-0.1",
           "status": "DERIVED_NOT_AN_INDEPENDENT_HISTORICAL_SEAL",
           "derivation": "per-date resolution through the sealed commit marker of the inherited C-S2 publication; each file hashed in place; "
                         "cross-checked against the manifest and the marker; no source file was regenerated or altered",
           "inherited_identities": {"c_s2_run_root": "runs/PKC-C-S2-001", "c_s2_seal": C_S2_SEAL, "c_s2_seal_marker_rows_sha256": seal["rowsSha256"],
                                    "c_s2_configuration_sha256": C_S2_CONFIG_SHA, "calendar_sha256": CALENDAR_SHA},
           "condition": "PRIMARY", "dates": len(entries), "layouts": layouts, "entries": entries, "findings": findings}
    Path(out).write_bytes(json.dumps(inv, sort_keys=True, indent=1).encode() + b"\n")
    canon = hashlib.sha256(json.dumps(inv, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode() + b"\n").hexdigest()
    print(json.dumps({"dates": len(entries), "layouts": layouts, "findings": findings, "canonical_sha256": canon,
                      "records": sum(v["count"] for v in entries.values())}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
