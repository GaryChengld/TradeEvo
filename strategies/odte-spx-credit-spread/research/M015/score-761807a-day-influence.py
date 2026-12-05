"""M015 Phase 3, descriptive day influence (answers review question 9 of the user's D9; not pre-registered).

From the scored commit's own code (a clean clone), recompute each hypothesis's event-day statistics exactly as the
scoring did, check that their mean equals the scored theta, and describe how much a few days drive it:
  - the share of days whose statistic is in the hypothesized direction;
  - theta without the 1, 3 and 5 days most favourable to the hypothesis;
  - leave-one-day-out theta (min, max);
  - the largest single-day statistics.
No bootstrap, no p-value, no reading: the scored readings stand unchanged. Read guard as in the scoring.

  python score-761807a-day-influence.py --repo CLONE --commit SHA --raw-dir RAW --base-run RUN.json
      --coverage COVERAGE.json --score SCORE.json --prefix OUT
"""
import argparse
import hashlib
import importlib.util
import json
import math
import subprocess
from pathlib import Path


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True).stdout.strip()


def day_stats(items):
    per_day = {}
    for it in items:
        ys = [y for _, y, _ in it["controls"]]
        per_day.setdefault(it["date"], []).append(it["y"] - math.fsum(ys) / len(ys))
    return {d: math.fsum(v) / len(v) for d, v in sorted(per_day.items())}


def mean(xs):
    return math.fsum(xs) / len(xs) if xs else None


def influence(stats, sign):
    vals = sorted(stats.items(), key=lambda kv: -sign * kv[1])          # most favourable first
    allv = [v for _, v in vals]
    loo = [mean(allv[:i] + allv[i + 1:]) for i in range(len(allv))]
    return {"days": len(allv), "theta": mean(allv),
            "shareInDirection": sum(1 for v in allv if sign * v > 0) / len(allv),
            "thetaWithoutTop": {str(k): mean(allv[k:]) for k in (1, 3, 5)},
            "leaveOneOut": {"min": min(loo), "max": max(loo)},
            "topDays": [{"date": d, "stat": v} for d, v in vals[:5]]}


def main():
    ap = argparse.ArgumentParser()
    for a in ("repo", "commit", "raw-dir", "base-run", "coverage", "score", "prefix"):
        ap.add_argument(f"--{a}", required=True)
    a = ap.parse_args()
    if git(a.repo, "rev-parse", "HEAD") != a.commit or git(a.repo, "status", "--porcelain"):
        raise SystemExit("the clone is not clean at the scored commit: stops")
    spec = importlib.util.spec_from_file_location("m015_scored", Path(a.repo, "scripts", "m015-or-boundary.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    cov = json.loads(Path(a.coverage).read_text(encoding="utf-8"))
    score = json.loads(Path(a.score).read_text(encoding="utf-8"))
    if cov["code"] != m.code_binding() or score["code"] != cov["code"]:
        raise SystemExit("the code differs from the scored code: stops")
    run = json.loads(Path(a.base_run).read_text(encoding="utf-8"))
    m.READ_DATES.clear()
    m.RAW_HASHES.clear()
    days = m.load_days(a.raw_dir, {e.get("date") for e in run["details"].get("dataErrors") or []})
    if m.prepare(days, m.load_second()):
        raise SystemExit("second replay mismatches: stops")
    obs, _ = m.observations(days, with_outcomes=True)
    m.check_read_dates()
    out = {}
    for name, h in m.HYPOTHESES.items():
        items, _ = m.matched_sets(obs, name, cov["terciles"], h["outcome"])
        res = {}
        for per in ("development", "reference", "combined"):
            sel = items if per == "combined" else [i for i in items if i["period"] == per]
            st = day_stats(sel)
            scored = score["primaries"][name]["periods"][per]["theta"]
            inf = influence(st, h["sign"])
            if abs(inf["theta"] - scored) > 1e-12:
                raise SystemExit(f"{name} {per}: theta {inf['theta']} differs from the scored {scored}: stops")
            res[per] = inf
        out[name] = {"reading": score["primaries"][name]["reading"], "sign": h["sign"], "min": h["min"],
                     "periods": res}
    rep = {"commit": a.commit, "script": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
           "score": {"name": Path(a.score).name, "sha256": hashlib.sha256(Path(a.score).read_bytes()).hexdigest()},
           "latestDateRead": max(m.READ_DATES), "hypotheses": out}
    L = ["# M015 Phase 3 — descriptive day influence (not pre-registered; no test)", "",
         f"Commit `{a.commit}`; score `{rep['score']['name']}` sha256 `{rep['score']['sha256']}`; latest date read "
         f"{rep['latestDateRead']}. Every theta equals the scored theta.", "",
         "| H | reading | period | days | theta | share in direction | without top 1 / 3 / 5 | leave-one-out min..max |",
         "|---|---|---|---|---|---|---|---|"]
    for name, h in out.items():
        for per, r in h["periods"].items():
            w = r["thetaWithoutTop"]
            L.append(f"| {name} | {h['reading']} | {per} | {r['days']} | {r['theta']:.3f} | "
                     f"{r['shareInDirection']:.2f} | {w['1']:.3f} / {w['3']:.3f} / {w['5']:.3f} | "
                     f"{r['leaveOneOut']['min']:.3f}..{r['leaveOneOut']['max']:.3f} |")
    L += ["", "Most favourable days (combined):", ""]
    for name, h in out.items():
        L.append(f"- {name}: " + ", ".join(f"{t['date']} {t['stat']:.3f}" for t in h["periods"]["combined"]["topDays"]))
    for suffix, text in ((".json", json.dumps(rep, indent=2, sort_keys=True) + "\n"), (".md", "\n".join(L) + "\n")):
        with open(f"{a.prefix}{suffix}", "x", encoding="utf-8", newline="\n") as f:
            f.write(text)


if __name__ == "__main__":
    main()
