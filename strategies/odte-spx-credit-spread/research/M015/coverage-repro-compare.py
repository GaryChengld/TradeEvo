"""M015 Provenance Repair / Reproducibility Verification (design §12, step 3a; user, 2026-12-04, D9).

Compares the coverage run of e096ea0 with the reproducibility run of the provenance-repair commit, item by item and
outcome-free:

  reports    the two coverage JSON reports, key by key; only the provenance metadata may differ (ALLOWED); the two
             Markdown reports from "## 1. Opening range" on, byte for byte;
  content    both commits' code, each from its own clean clone, recomputes the full research content on the same
             raw files and the same input: day classes, dropped bar records, missing bars, ranges, every event with
             its times, every step's record (states, location, events, TWO_SIDED), pullbacks, TWO_SIDED, the v3
             entries' states, observations (no outcome), skipped steps, tercile cutpoints, medians, every matched set
             with its controls and counts, redundancy, the coverage aggregates (eligibility, Q5's strike distance,
             Q6's stop-time states), stop-time state rows, read dates and raw hashes;
  controls   two planted differences (one event time, one control removed) must be detected.

outcomes() is replaced in both modules by a function that fails, so no outcome is computed. Both modules keep their
own read guard (nothing after 2026-11-24). Outputs are create-only.

  python coverage-repro-compare.py --old-repo DIR --old-commit SHA --new-repo DIR --new-commit SHA
      --raw-dir RAW --input INPUT.json --old-coverage OLD.json --new-coverage NEW.json --prefix OUT
"""
import argparse
import copy
import hashlib
import importlib.util
import json
import subprocess
from decimal import Decimal
from pathlib import Path

ALLOWED = {"provenance", "code", "provenanceRecord"}    # non-research metadata; the reports carry no timestamp
MD_FROM = "## 1. Opening range"


def git(repo, *args):
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    return r.returncode, r.stdout.strip()


def clean_clone(repo, commit):
    _, head = git(repo, "rev-parse", "HEAD")
    _, status = git(repo, "status", "--porcelain")
    _, autocrlf = git(repo, "config", "--get", "core.autocrlf")
    if head != commit or status or autocrlf != "false":
        raise SystemExit(f"{repo}: HEAD {head}, porcelain {status!r}, autocrlf {autocrlf!r}: stops")
    return {"repo": str(repo), "commit": head, "clean": True, "autocrlf": autocrlf}


def load(repo, tag):
    spec = importlib.util.spec_from_file_location(f"m015_{tag}", Path(repo, "scripts", "m015-or-boundary.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def norm(x):
    """A canonical, JSON-ready form: Decimal as tagged text, tuples as lists, sets sorted, every key as text."""
    if isinstance(x, Decimal):
        return "D:" + str(x)
    if isinstance(x, dict):
        return {(k if isinstance(k, str) else json.dumps(norm(k))): norm(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [norm(v) for v in x]
    if isinstance(x, (set, frozenset)):
        return sorted((norm(v) for v in x), key=lambda v: json.dumps(v, sort_keys=True))
    return x


def canon(x):
    return json.dumps(norm(x), sort_keys=True, separators=(",", ":")).encode("utf-8")


def first_diff(a, b, path="", out=None, limit=5):
    out = [] if out is None else out
    if len(out) >= limit:
        return out
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append((f"{path}/{k}", "missing on one side"))
            elif a[k] != b[k]:
                first_diff(a[k], b[k], f"{path}/{k}", out, limit)
            if len(out) >= limit:
                break
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append((path, f"length {len(a)} vs {len(b)}"))
        for i, (x, y) in enumerate(zip(a, b)):
            if x != y:
                first_diff(x, y, f"{path}[{i}]", out, limit)
            if len(out) >= limit:
                break
    else:
        out.append((path, f"{str(a)[:120]} vs {str(b)[:120]}"))
    return out


def content(X, raw_dir, ex):
    """Everything coverage derives from the raw files and the input, at full detail (no outcome)."""
    def forbidden(*a, **k):
        raise AssertionError("an outcome was computed")
    X.outcomes = forbidden
    X.READ_DATES.clear()
    X.RAW_HASHES.clear()
    days = X.load_days(raw_dir, set(ex["dataErrors"]))
    mismatches = X.prepare(days, X.load_second())
    if mismatches:
        raise SystemExit(f"second replay mismatches: {sorted(mismatches)[:3]}")
    X.check_read_dates()
    ok = {d: day for d, day in sorted(days.items()) if day.get("status") == "ok"}
    obs, skipped = X.observations(days, with_outcomes=False)
    cuts = X.tercile_cutpoints(obs)
    entry_states = []
    for e in ex["entries"]:
        day = days.get(e["date"])
        step = X.m12.step_of(e["entryTime"])
        entry_states.append({**e, "step": step, "record": None if e["date"] not in ok else day["byStep"][step]})
    c = {
        "dayClasses": {d: X.day_class(day) for d, day in sorted(days.items())},
        "droppedBarRecords": {d: day.get("barProblems") for d, day in sorted(days.items()) if day.get("barProblems")},
        "missingBars": {d: [m for m in range(X.FIRST_EVENT_LABEL, X.LAST_EVENT_LABEL + 1, X.BAR)
                            if m not in day["bars"]] for d, day in ok.items()},
        "ranges": {d: day["range"] for d, day in ok.items()},
        "events": {d: X.day_events(day["records"]) for d, day in ok.items()},
        "stepRecords": {d: day["records"] for d, day in ok.items()},
        "pullbacks": {d: [(e["side"], e["bar"], e["pullbacks"], e["shrinking"])
                          for e in X.day_events(day["records"]) if e["type"] == "PRESSURE"] for d, day in ok.items()},
        "twoSided": {d: day["records"][-1]["twoSidedInfo"] if day["records"] else None for d, day in ok.items()},
        "entryStates": entry_states,
        "observations": obs,
        "skippedSteps": dict(skipped),
        "terciles": cuts,
        "medians": X.medians(obs),
        "stopStateRows": X.stop_states(ex["stops"], days),
        "strikeDistance": X.strike_distances(ex["entries"]),
    }
    for name in X.HYPOTHESES:
        items, counts = X.matched_sets(obs, name, cuts)
        c[f"matchedSets{name}"] = {"items": items, "counts": dict(counts)}
        c[f"redundancy{name}"] = X.redundancy(items)
    c["coverageAggregates"] = X.coverage(days, ex)
    c["readDates"] = sorted(set(X.READ_DATES))
    c["rawFiles"] = X._raw_binding()
    sizes = {"days": len(days), "usableDays": len(ok), "events": sum(len(v) for v in c["events"].values()),
             "stepRecords": sum(len(v) for v in c["stepRecords"].values()), "observations": len(obs),
             "entries": len(entry_states), "stops": len(c["stopStateRows"]),
             **{f"matchedSets{n}": len(c[f"matchedSets{n}"]["items"]) for n in X.HYPOTHESES},
             **{f"controls{n}": sum(len(i["controls"]) for i in c[f"matchedSets{n}"]["items"]) for n in X.HYPOTHESES}}
    return c, sizes


def compare_content(old, new):
    rows = []
    for k in sorted(set(old) | set(new)):
        a, b = canon(old.get(k)), canon(new.get(k))
        row = {"item": k, "equal": a == b, "sha256Old": hashlib.sha256(a).hexdigest(),
               "sha256New": hashlib.sha256(b).hexdigest(), "bytes": len(a)}
        if a != b:
            row["firstDifferences"] = first_diff(json.loads(a), json.loads(b))
        rows.append(row)
    return rows


def compare_reports(old_path, new_path):
    old, new = (json.loads(Path(p).read_text(encoding="utf-8")) for p in (old_path, new_path))
    rows = []
    for k in sorted(set(old) | set(new)):
        eq = canon(old.get(k)) == canon(new.get(k))
        rows.append({"key": k, "equal": eq, "allowed": k in ALLOWED,
                     **({} if eq or k in ALLOWED else {"firstDifferences": first_diff(old.get(k), new.get(k))})})
    md = []
    for p in (old_path, new_path):
        text = Path(p).with_suffix(".md").read_text(encoding="utf-8")
        md.append(text[text.index(MD_FROM):])
    return rows, {"from": MD_FROM, "equal": md[0] == md[1],
                  "sha256Old": hashlib.sha256(md[0].encode()).hexdigest(),
                  "sha256New": hashlib.sha256(md[1].encode()).hexdigest()}


def negative_controls(new):
    """Planted differences that the comparison must report."""
    out = []
    a = copy.deepcopy(new["events"])
    d = next(d for d, ev in a.items() if ev)
    a[d][0]["usable"] += 5
    out.append({"planted": f"events {d}[0].usable + 5",
                "detected": not compare_content({"events": new["events"]}, {"events": a})[0]["equal"]})
    m = copy.deepcopy(new["matchedSetsH1"])
    m["items"][0]["controls"] = m["items"][0]["controls"][1:]
    out.append({"planted": "matchedSetsH1 items[0] one control removed",
                "detected": not compare_content({"m": new["matchedSetsH1"]}, {"m": m})[0]["equal"]})
    return out


def render(rep):
    L = ["# M015 Provenance Repair / Reproducibility Verification", "",
         "Item-by-item comparison of the coverage of `e096ea0` with the reproducibility run (outcome-free).", "",
         f"**Verdict: {rep['verdict']}**", "", "## Code and inputs", ""]
    for side in ("old", "new"):
        r = rep["clones"][side]
        L.append(f"- {side}: `{r['commit']}` (clean {r['clean']}, autocrlf {r['autocrlf']}), `{r['repo']}`")
    L += [f"- Input: `{rep['input']['name']}` sha256 `{rep['input']['sha256']}`",
          f"- Raw files: {rep['rawFiles']['files']}, overall `{rep['rawFiles']['overall']}`; latest date read "
          f"{rep['latestDateRead']}", "", "## 1. Coverage reports, key by key", "",
          "| key | equal | may differ |", "|---|---|---|"]
    L += [f"| {r['key']} | {r['equal']} | {'yes' if r['allowed'] else 'no'} |" for r in rep["reports"]]
    L += ["", f"Markdown from `{rep['markdown']['from']}`: equal {rep['markdown']['equal']} "
          f"(sha256 `{rep['markdown']['sha256New']}`).", "", "## 2. Research content recomputed by both commits", "",
          "| item | equal | canonical bytes | sha256 (both, if equal) |", "|---|---|---|---|"]
    L += [f"| {r['item']} | {r['equal']} | {r['bytes']} | `{r['sha256New'] if r['equal'] else 'DIFFERENT'}` |"
          for r in rep["content"]]
    L += ["", f"Sizes (identical for both): {rep['sizes']['new']}", "", "## 3. Planted differences", ""]
    L += [f"- {r['planted']}: detected {r['detected']}" for r in rep["negativeControls"]]
    diffs = [r for r in rep["reports"] if not r["equal"] and not r["allowed"]] + \
        [r for r in rep["content"] if not r["equal"]]
    if diffs:
        L += ["", "## Differences", ""] + [f"- {r.get('key') or r.get('item')}: {r.get('firstDifferences')}"
                                           for r in diffs]
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser()
    for a in ("old-repo", "old-commit", "new-repo", "new-commit", "raw-dir", "input", "old-coverage",
              "new-coverage", "prefix"):
        ap.add_argument(f"--{a}", required=True)
    a = ap.parse_args()
    clones = {"old": clean_clone(a.old_repo, a.old_commit), "new": clean_clone(a.new_repo, a.new_commit)}
    for p in (f"{a.prefix}.json", f"{a.prefix}.md"):
        if Path(p).exists():
            raise SystemExit(f"{p} exists: outputs are create-only")
    ex = json.loads(Path(a.input).read_text(encoding="utf-8"))
    old_c, old_sizes = content(load(a.old_repo, "old"), a.raw_dir, ex)
    new_c, new_sizes = content(load(a.new_repo, "new"), a.raw_dir, ex)
    rows = compare_content(old_c, new_c)
    reports, md = compare_reports(a.old_coverage, a.new_coverage)
    neg = negative_controls(new_c)
    same = (all(r["equal"] for r in rows) and all(r["equal"] or r["allowed"] for r in reports) and md["equal"]
            and old_sizes == new_sizes and all(r["detected"] for r in neg))
    rep = {"verdict": "IDENTICAL" if same else "DIFFERENT", "clones": clones,
           "input": {"name": Path(a.input).name, "sha256": hashlib.sha256(Path(a.input).read_bytes()).hexdigest()},
           "rawFiles": {"files": len(new_c["rawFiles"]["files"]), "overall": new_c["rawFiles"]["overall"]},
           "latestDateRead": max(new_c["readDates"] + old_c["readDates"]),
           "reports": reports, "markdown": md, "content": rows, "sizes": {"old": old_sizes, "new": new_sizes},
           "negativeControls": neg, "allowedToDiffer": sorted(ALLOWED)}
    with open(f"{a.prefix}.json", "x", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(rep, indent=2, sort_keys=True) + "\n")
    with open(f"{a.prefix}.md", "x", encoding="utf-8", newline="\n") as f:
        f.write(render(rep))
    print(rep["verdict"])
    raise SystemExit(0 if same else 1)


if __name__ == "__main__":
    main()
