"""IR011-S3-B2 narrow schema inspection (preparation authority, section 3 of the owner continuation).

Scope: field NAMES and type names of forecast, support and geometry records, aggregated over the 148 registered
dates, to finalize ``exact_quantile_capability``. No leaf value is emitted, except the closed vocabularies listed in
``VOCAB_FIELDS`` (enumerations such as model, pool, profile, state, reason, side) needed to check compatibility.
Value files and everything under evaluation/ and DELAY5 are never opened. Files are verified against the manifests.
Usage: python s3b2_schema_probe.py MANIFEST.json GEOMETRY_INVENTORY.json OUTPUT.json
"""
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

BASE = Path(r"C:\Workspaces\sharedData\IRACS")
RUN_C_S2 = BASE / "runs" / "PKC-C-S2-001"
VOCAB_FIELDS = {"model", "pool", "profile", "side", "state", "reason", "schema", "limit", "contract", "source_kind"}
MAX_PATHS = 400


def shape(node, path, shapes, vocab):
    if isinstance(node, dict):
        for k, v in node.items():
            p = f"{path}.{k}" if path else k
            if k in VOCAB_FIELDS and isinstance(v, (str, int, float)) and not isinstance(v, bool):
                vocab[k][str(v)] += 1
            shape(v, p, shapes, vocab)
        shapes[path + "{}"] += 1
    elif isinstance(node, list):
        shapes[path + "[]"] += 1
        for v in node[:3]:
            shape(v, path + "[]", shapes, vocab)
    else:
        shapes[f"{path}:{type(node).__name__}"] += 1


def normalise(path):
    out = []
    for part in path.split("."):
        out.append("<key>" if part.isdigit() else part)
    return ".".join(out)


def probe(files, label):
    shapes, vocab, rows, bad = Counter(), defaultdict(Counter), 0, []
    for day, (path, size, sha) in files.items():
        data = path.read_bytes()
        if len(data) != size or hashlib.sha256(data).hexdigest() != sha:
            bad.append(day)
            continue
        for line in data.decode("utf-8").splitlines():
            if not line.strip():
                continue
            rows += 1
            local = Counter()
            shape(json.loads(line), "", local, vocab)
            for k in local:
                shapes[normalise(k)] += 1
    top = sorted(shapes.items(), key=lambda kv: kv[0])[:MAX_PATHS]
    return {"label": label, "files": len(files), "rows": rows, "identity_failures": bad,
            "paths_total": len(shapes), "paths": [{"path": k, "rows": v} for k, v in top],
            "vocabulary": {k: dict(sorted(v.items())) for k, v in vocab.items() if len(v) <= 60}}


def main(manifest_path, geometry_path, out):
    m = json.loads(Path(manifest_path).read_bytes())
    g = json.loads(Path(geometry_path).read_bytes())
    roots = m["roots"]
    result = {}
    for kind in ("forecast", "support"):
        files = {day: (BASE / roots[kind] / e["files"]["records"]["path"], e["files"]["records"]["bytes"], e["files"]["records"]["sha256"])
                 for day, e in m["artifacts"][kind].items()}
        result[kind] = probe(files, kind)
    files = {day: (RUN_C_S2 / e["files"]["records"]["path"], e["files"]["records"]["bytes"], e["files"]["records"]["sha256"])
             for day, e in g["entries"].items()}
    result["geometry"] = probe(files, "geometry")
    Path(out).write_bytes(json.dumps(result, indent=1, sort_keys=True).encode() + b"\n")
    print({k: (v["files"], v["rows"], v["paths_total"], v["identity_failures"]) for k, v in result.items()})


if __name__ == "__main__":
    main(*sys.argv[1:4])
