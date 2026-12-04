"""M012 Q0 descriptive note: first known state step, split by whether the day has its 09:30 bar.

Outcome-free. Re-reads only the raw files bound by the Q0 report, checking each file's SHA-256 against the report
before and after it is read. Uses the M012 code of the given clean clone unchanged, and the second replay on every
step. The formal Q0 outputs are not touched.

Usage (from the clean clone's root):
  python <this file> --clone . --raw-dir RAW --q0 q0-9c0951b.json --prefix q0-0930-split-9c0951b
"""
import argparse
import hashlib
import importlib.util
import json
import statistics
import sys
from collections import Counter
from pathlib import Path


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def file_sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--clone", required=True)
    ap.add_argument("--raw-dir", required=True)
    ap.add_argument("--q0", required=True)
    ap.add_argument("--prefix", required=True)
    a = ap.parse_args()

    sys.path.insert(0, str(Path(a.clone, "scripts")))
    m = load_module(str(Path(a.clone, "scripts", "m012-structure.py")), "m012")
    second = load_module(str(Path(a.clone, "scripts", "m012-structure-check.py")), "m012check")
    prov = m.provenance()
    m.check_provenance(prov, True)
    q0 = json.loads(Path(a.q0).read_bytes().decode("utf-8"))
    if q0["provenance"]["commit"] != prov["commit"]:
        raise ValueError("the clone is not at Q0's commit")
    bound = q0["rawFiles"]["files"]

    out_json, out_md = Path(a.prefix + ".json"), Path(a.prefix + ".md")
    if out_json.exists() or out_md.exists():
        raise FileExistsError("outputs exist; nothing is overwritten")

    for date, h in bound.items():                                   # every hash checked before any replay
        if file_sha(Path(a.raw_dir, f"{date}.json")) != h:
            raise ValueError(f"{date}: raw file differs from the hash Q0 recorded")

    groups = {p: {"with 09:30 bar": Counter(), "without 09:30 bar": Counter()} for p in m.PERIOD_NAMES}
    steps = {p: {"with 09:30 bar": [], "without 09:30 bar": []} for p in m.PERIOD_NAMES}
    for date in sorted(bound):
        d = m.load_day(a.raw_dir, date, second)
        if m.RAW_HASHES[date] != bound[date]:
            raise ValueError(f"{date}: raw file changed while read")
        if d["status"] != "ok":
            raise ValueError(f"{date}: {d['status']}, but Q0 had every bound day ok")
        if d["mismatches"]:
            raise ValueError(f"{date}: second replay mismatch {d['mismatches'][0]}")
        leading, _ = m.gap_lengths(d["bars"])
        group = "with 09:30 bar" if leading == 0 else "without 09:30 bar"
        if leading > 1:
            raise ValueError(f"{date}: {leading} leading missing bars")
        known = next((r["step"] for r in d["records"] if r["output"] != "UNKNOWN"), None)
        for p in (m.period_of(date), "combined"):
            groups[p][group][m.hhmm(known) if known else "never"] += 1
            if known:
                steps[p][group].append(known)

    for p in m.PERIOD_NAMES:                                         # must reproduce Q0's own distribution
        total = groups[p]["with 09:30 bar"] + groups[p]["without 09:30 bar"]
        if dict(total) != q0["q0"]["firstKnown"][p]:
            raise ValueError(f"{p}: the split does not add up to Q0's firstKnown")

    def describe(xs):
        if not xs:
            return None
        xs = sorted(xs)
        return {"days": len(xs), "earliest": m.hhmm(xs[0]), "median": m.hhmm(int(statistics.median_low(xs))),
                "latest": m.hhmm(xs[-1]), "meanMinutes": round(statistics.mean(xs) - 570, 1),
                "knownBy1100": sum(x <= 660 for x in xs), "knownBy1200": sum(x <= 720 for x in xs)}

    rep = {"provenance": prov, "q0Report": {"file": Path(a.q0).name, "sha256": file_sha(a.q0)},
           "script": {"file": Path(__file__).name, "sha256": file_sha(__file__)},
           "rawFiles": m.raw_binding(list(bound)), "secondReplay": {"daysChecked": len(bound), "mismatchedDays": 0},
           "firstKnown": {p: {g: dict(sorted(c.items())) for g, c in groups[p].items()} for p in m.PERIOD_NAMES},
           "summary": {p: {g: describe(steps[p][g]) for g in steps[p]} for p in m.PERIOD_NAMES}}
    if rep["rawFiles"]["overall"] != q0["rawFiles"]["overall"]:
        raise ValueError("overall raw hash differs from Q0's")

    lines = ["# M012 Q0 descriptive note: first known state by 09:30 bar (outcome-free)", "",
             f"Commit `{prov['commit']}` (clean clone, autocrlf false). Q0 report `{rep['q0Report']['file']}` "
             f"sha256 `{rep['q0Report']['sha256']}`. Raw files: {len(bound)}, every SHA-256 equal to Q0's, overall "
             f"`{rep['rawFiles']['overall']}`. Second replay: 0 mismatched days. The split adds up to Q0's "
             "firstKnown in every period.", "",
             "| period | group | days | earliest | median | latest | mean (min after 09:30) | known by 11:00 | by 12:00 |",
             "|---|---|---|---|---|---|---|---|---|"]
    for p in m.PERIOD_NAMES:
        for g, s in rep["summary"][p].items():
            if s:
                lines.append(f"| {p} | {g} | {s['days']} | {s['earliest']} | {s['median']} | {s['latest']} | "
                             f"{s['meanMinutes']} | {s['knownBy1100']} | {s['knownBy1200']} |")
    lines += ["", "## Distributions", ""]
    for p in m.PERIOD_NAMES:
        for g, c in rep["firstKnown"][p].items():
            lines.append(f"- {p}, {g}: " + ", ".join(f"{k} {v}" for k, v in c.items()))
    text = "\n".join(lines) + "\n"
    out_json.write_bytes(json.dumps(rep, indent=1).encode("utf-8"))
    out_md.write_bytes(text.encode("utf-8"))
    print(text)


if __name__ == "__main__":
    main()
