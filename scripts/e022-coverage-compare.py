#!/usr/bin/env python
"""E022 coverage reproduction check (design 22.12): two Phase 2A coverage records of the same research question must
agree on every research field. Only the registered provenance fields may differ; there is no wildcard.

  python -B scripts/e022-coverage-compare.py --a COVERAGE_A --b COVERAGE_B --out FILE

Compared: everything else, section by section (valid days, periods, entries of the five arms by day with their time,
side and strikes, lost-at-entry-step flags, transitions with their decision classification, E008 binding verdicts,
strength, monthly diagnostics, contamination and its source mapping, scenario fill, reach and the Phase 2A table).
Exit 0 when identical in substance, 3 when anything differs. The output is create-only; no economic value is read.
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path

# the only fields allowed to differ between two executions: the implementation commit, the JAR, the design hash, the
# output path, the execution time and other source metadata live in these three records (design 22.12)
ALLOWED = ("provenance", "code", "bindingsSha256")


def diff(a, b, path="", out=None, limit=25):
    out = [] if out is None else out
    if len(out) >= limit:
        return out
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append(f"{path}/{k}: present in only one record")
            else:
                diff(a[k], b[k], f"{path}/{k}", out, limit)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append(f"{path}: length {len(a)} != {len(b)}")
        for i, (x, y) in enumerate(zip(a, b)):
            diff(x, y, f"{path}[{i}]", out, limit)
    elif a != b or type(a) is not type(b):
        out.append(f"{path}: {str(a)[:60]} != {str(b)[:60]}")
    return out


def count_items(o):
    if isinstance(o, dict):
        return sum(count_items(v) for v in o.values()) or 1
    if isinstance(o, list):
        return sum(count_items(v) for v in o) or 1
    return 1


def compare(a, b):
    sections, differences = {}, []
    for k in sorted(set(a) | set(b)):
        if k in ALLOWED:
            continue
        d = diff(a.get(k), b.get(k), f"/{k}") if (k in a and k in b) else [f"/{k}: present in only one record"]
        sections[k] = {"equal": not d, "items": count_items(a.get(k))}
        differences += d
    return {"ignoredFields": list(ALLOWED), "sections": sections, "differences": differences[:50],
            "identical": not differences}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", required=True)
    ap.add_argument("--b", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    ba, bb = Path(args.a).read_bytes(), Path(args.b).read_bytes()
    rec = {"format": "e022-coverage-reproduction/1", "a": {"path": Path(args.a).as_posix(), "sha256": hashlib.sha256(ba).hexdigest()},
           "b": {"path": Path(args.b).as_posix(), "sha256": hashlib.sha256(bb).hexdigest()},
           **compare(json.loads(ba), json.loads(bb)),
           "note": "all research fields compared; only the registered provenance fields are ignored"}
    with open(args.out, "x", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(rec, indent=1, sort_keys=True) + "\n")
    print(json.dumps({"identical": rec["identical"], "sections": len(rec["sections"]),
                      "differences": len(rec["differences"])}))
    return 0 if rec["identical"] else 3


if __name__ == "__main__":
    sys.exit(main())
