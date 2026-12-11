"""IR011-S3-B2 exact quantile witness availability by predictor (preparation authority, narrow schema inspection).

Counts only. For the registered binding (PRIMARY, SHARED, profile B, limit 1.0 and every other limit as context)
it classifies each quantile cell of R0, REF and REF-ALL by field availability and by the textual FORMAT class of the
mae and anchor strings. No numeric value is emitted. Usage: python s3b2_quantile_capability_probe.py MANIFEST OUT
"""
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

BASE = Path(r"C:\Workspaces\sharedData\IRACS")
WITNESS = ("rank", "path", "joint", "mae", "anchor", "bp", "state")
DEC = re.compile(r"^-?\d+(\.\d+)?$")
FRAC = re.compile(r"^-?\d+/\d+$")
MODELS = ("R0", "REF", "REF-ALL")


def fmt(v):
    if v is None:
        return "null"
    if not isinstance(v, str):
        return type(v).__name__
    return "decimal" if DEC.fullmatch(v) else "fraction" if FRAC.fullmatch(v) else "other_text"


def main(manifest_path, out):
    m = json.loads(Path(manifest_path).read_bytes())
    root = BASE / m["roots"]["forecast"]
    per = defaultdict(Counter)
    keysets = defaultdict(Counter)
    for day, e in m["artifacts"]["forecast"].items():
        f = e["files"]["records"]
        data = (root / f["path"]).read_bytes()
        if len(data) != f["bytes"] or hashlib.sha256(data).hexdigest() != f["sha256"]:
            raise SystemExit(f"STOP: {day} identity mismatch")
        for line in data.decode("utf-8").splitlines():
            row = json.loads(line)
            if row["model"] not in MODELS:
                continue
            key = f"{row['model']}|limit={row['limit']}"
            per[key]["rows"] += 1
            per[key][f"row_state={row['state']}"] += 1
            for h, levels in row["quantiles"].items():
                for p, cell in levels.items():
                    keysets[row["model"]][tuple(sorted(cell))] += 1
                    per[key]["cells"] += 1
                    present = cell.get("state")
                    per[key][f"cell_state={present}"] += 1
                    if all(cell.get(k) is not None for k in WITNESS):
                        per[key]["cells_all_witness_fields_non_null"] += 1
                    per[key][f"mae_format={fmt(cell.get('mae'))}"] += 1
                    per[key][f"anchor_format={fmt(cell.get('anchor'))}"] += 1
                    per[key][f"bp_format={fmt(cell.get('bp'))}"] += 1
    result = {"counts": {k: dict(sorted(v.items())) for k, v in sorted(per.items())},
              "cell_key_sets": {k: [{"fields": list(ks), "cells": n} for ks, n in v.items()] for k, v in keysets.items()}}
    Path(out).write_bytes(json.dumps(result, indent=1, sort_keys=True).encode() + b"\n")
    for k, v in sorted(per.items()):
        if k.endswith("limit=1.0"):
            print(k, dict(sorted(v.items())))


if __name__ == "__main__":
    main(*sys.argv[1:3])
