"""E023 PCV2 Level 1: reproduction of the frozen PCV2 contract SELECTION on the authorized 146-date subset.

Runs Track B's own frozen functions (exported byte-for-byte from df5fb9b into a scratch directory) on inputs rebuilt from
the authorized raw files. PCV2 configuration, 0.025 entry slippage, search boundary, tolerance, tie-break and status logic
are PCV2's. No payoff, exit or price path after the entry time is read or computed. 2026-04-01 / 04-02 are not opened and
their archived rows are discarded before parsing. This is a SUBSET reproduction, never the full 148-date run.

Usage: python -B level1.py <new scratch directory>     (JAVA_HOME = the JDK the PCV runs used)
"""
import gzip
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[4]
SHARED = Path("C:/Workspaces/sharedData/ODTE-SPX")
RAW = SHARED / "rawdata"
RESEARCH = SHARED / "market-research"
OUT = SHARED / "backtest-results" / "E023" / "phase2-pcv2"
TIP = "df5fb9b"
STRATEGY = "market-research/strategies/odte-spx-credit-spread"
SRC = STRATEGY + "/src/opportunities"
EXCLUDED = ("2026-04-01", "2026-04-02")
MR001 = RESEARCH / "phase-01-opportunity-discovery" / "runs" / "20261204T165424Z-0838c836e1"
PCV1 = STRATEGY + "/studies/MR019-practical-credit-construction"
PCV2 = STRATEGY + "/studies/MR019-S01-unconstrained-target-credit"
PCV1_PREREG = "19acdc3f9f3a55b0871523312e4731c2f24b07c5"
PCV2_PREREG = "29818ccc783a70adc26ddfc257af67dfc2200503"
M012 = REPO / "strategies/odte-spx-credit-spread/research/M012/q0-9c0951b.json"
DAY = re.compile(rb'"day":\s*"(\d{4}-\d{2}-\d{2})"')


def sha(b):
    return hashlib.sha256(b).hexdigest()


def stop(m):
    sys.exit("STOP: " + m)


def blob(rev, path):
    return subprocess.check_output(["git", "-C", str(REPO), "cat-file", "blob", f"{rev}:{path}"])


def export(target):
    target.mkdir(parents=True)
    names = subprocess.check_output(["git", "-C", str(REPO), "ls-tree", "-r", "--name-only", TIP, SRC], text=True)
    for name in names.splitlines():
        path = target / name[len(SRC) + 1:]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(blob(TIP, name))
    return target


def archived(study, stage_dir, receipt_rev_path):
    receipt = json.loads(blob(TIP, receipt_rev_path).decode("utf-8-sig"))
    root = RESEARCH / stage_dir / "runs" / receipt["run_id"]
    raw = (root / "manifest.json").read_bytes()
    manifest = json.loads(raw)
    if sha(raw) != receipt["manifest_sha256"] or manifest["outputs_sha256"] != receipt["outputs_sha256"]:
        stop(study + " manifest identity")
    return root, manifest


def rows(root, manifest, name):
    """Rows of an archived stream for the authorized dates; rows of excluded dates are never parsed."""
    raw = (root / name).read_bytes()
    if sha(raw) != manifest["outputs_sha256"][name]:
        stop("artifact identity " + name)
    dropped = 0
    out = []
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as f:
        for line in f:
            found = DAY.search(line)
            if not found:
                stop("row without a date in " + name)
            if found.group(1).decode() in EXCLUDED:
                dropped += 1
                continue
            out.append(json.loads(line))
    return out, dropped


def write(path, data):
    with open(path, "xb") as f:
        f.write(data)


def main():
    scratch = Path(sys.argv[1]).resolve()
    src = export(scratch / "opportunities")
    sys.path.insert(0, str(src))
    from pattern_discovery.pricing_clock import delayed_marks
    from phase1.data import clock, market_session
    from phase1.pricing import Calculator
    from phase1.reporting import json_text
    from practical_selection import construction, enumeration, geometry, pricing_settings
    from unconstrained_selection import select

    root1, m1 = archived("PCV1", "MR019-practical-credit-construction", PCV1 + "/selection-freeze.json")
    root2, m2 = archived("PCV2", "MR019-S01-unconstrained-target-credit", PCV2 + "/selection-freeze.json")
    for path, value in m2["source_sha256"].items():
        if sha(blob(TIP, path)) != value:
            stop("frozen PCV2 source identity " + path)
    cfg1_raw = blob(PCV1_PREREG, PCV1 + "/pcv1.json")
    phase_raw = blob(PCV1_PREREG, STRATEGY + "/config/phase-01.json")
    cfg2_raw = blob(PCV2_PREREG, PCV2 + "/pcv2.json")
    cfg1, phase, cfg2 = json.loads(cfg1_raw), json.loads(phase_raw), json.loads(cfg2_raw)

    mr001 = json.loads((MR001 / "manifest.json").read_bytes())
    source_config, recorded = mr001["config"], mr001["archive_hashes_verified_unchanged"]
    for key in ("session_open", "session_close", "early_closes", "indicator_capture_delay_seconds", "vix_range",
                "vix_max_step_change", "opening_range_minutes"):
        if source_config[key] != phase[key]:
            stop("input configuration differs: " + key)
    m012 = json.loads(M012.read_text(encoding="utf-8"))["rawFiles"]["files"]
    dates = sorted(d for d in m2["dates"] if d not in EXCLUDED)
    if len(m2["dates"]) != 148 or len(dates) != 146:
        stop("date set")

    old1, dropped1 = rows(root1, m1, "construction.jsonl.gz")
    old1 = {(r["day"], r["entry"], r["side"]): r for r in old1 if r["width"] == 10}
    old2, dropped2 = rows(root2, m2, "construction.jsonl.gz")
    old2 = {(r["day"], r["entry"], r["side"]): r for r in old2}
    grid2, _ = rows(root2, m2, "expanded-strike-grid.jsonl.gz")
    grid2 = {(r["day"], r["entry"], r["side"]): r for r in grid2}
    if set(old1) != set(old2):
        stop("PCV1 and PCV2 decision keys differ")

    calc = Calculator(REPO, scratch / "classes")
    identity = {"git_version": calc.revision, "source_sha256": calc.fingerprints,
                "jars_sha256": calc.dependency_fingerprints, "java_version": calc.java_version,
                "bridge_sha256": sha((src / "phase1/PricingBridge.java").read_bytes())}
    recorded_calc = m2["pcv1_lineage"]["calculator"]
    differences = sorted(k for k in identity if identity[k] != recorded_calc[k])
    if differences:
        stop("calculator identity differs: " + str(differences))
    settings = pricing_settings(phase)
    version = recorded_calc["git_version"]
    hash1, hash2 = sha(cfg1_raw), sha(cfg2_raw)

    bad = {"inputs": [], "pcv1": [], "pcv2": [], "grid": []}
    mine, inputs, seen = [], [], set()
    for day in dates:
        data = (RAW / f"{day}.json").read_bytes()
        if not sha(data) == recorded[day] == m012[day]:
            stop("raw file identity " + day)
        observations, inventory, _ = market_session(data, day, source_config)
        keys = sorted(k for k in old2 if k[0] == day)
        times = sorted({(old2[k]["entry"], old2[k]["nominal"]) for k in keys})
        if [t[1] for t in times] != list(range(36000, 43200, 300)) or any(a != n + 10 for a, n in times):
            stop("schedule " + day)
        entry_grid = {a // 300 * 300: observations[a // 300 * 300] for a, _ in times}
        marks, _ = delayed_marks(entry_grid, 0, phase["indicator_capture_delay_seconds"], cfg1["entry_window"][1] - 1)
        requested = set()
        for _, nominal in times:
            mark = marks.get(nominal)
            if mark:
                for side in cfg1["sides"]:
                    permitted, near = enumeration(mark.spot, side, cfg1)
                    for short in permitted + near:
                        order = geometry(short, side, 10)
                        if min(order["short_strike"], order["long_strike"]) > 0:
                            requested.update(mark.request(order[k], side, 1.0) for k in ("short_strike", "long_strike"))
        close = clock(inventory["session_close_et"])
        prices = calc.price(sorted(requested), clock(phase["session_open"]), close)
        for key in keys:
            at, side = key[1], key[2]
            nominal = old2[key]["nominal"]
            mark = marks.get(nominal)
            candle = observations[nominal]["candle"]
            spot = None if candle is None else candle["spx"]
            record, detail = construction(day, at, nominal, spot, mark, side, 10, prices, cfg1, settings, hash1, version)
            record1 = json.loads(json_text(record))
            current = (spot, mark.vix if mark else None, mark is not None and mark.at == at)
            archive = (old2[key]["spot"], old2[key]["vix"], old2[key]["pricing_supported"])
            if current != archive:
                bad["inputs"].append(list(key) + [list(current), list(archive)])
            if record1 != old1[key]:
                bad["pcv1"].append(list(key) + [sorted(k for k in set(record1) | set(old1[key])
                                                       if record1.get(k) != old1[key].get(k))])
            result, grid = select(old1[key], None if detail is None else json.loads(json_text(detail)), cfg2, cfg1,
                                  settings, hash2, version)
            result = json.loads(json_text(result))
            if result != old2[key]:
                bad["pcv2"].append(list(key) + [sorted(k for k in set(result) | set(old2[key])
                                                       if result.get(k) != old2[key].get(k))])
            if grid is not None:
                grid = json.loads(json_text(grid))
                seen.add(key)
                if grid["quotes"] != grid2[key]["quotes"]:
                    bad["grid"].append(list(key))
            mine.append(result)
            inputs.append({"day": day, "entry": at, "nominal": nominal, "side": side, "spot": spot,
                           "vix": mark.vix if mark else None, "available": mark is not None})
    if seen != set(grid2):
        bad["grid"].append(["quote table key set differs"])

    status = {}
    for r in mine:
        status[r["status"]] = status.get(r["status"], 0) + 1
    chosen = [r for r in mine if r["position"]]
    OUT.mkdir(parents=True, exist_ok=False)
    for name, content in (("level1-rows.jsonl.gz", mine), ("level1-inputs.jsonl.gz", inputs)):
        packed = gzip.compress("".join(json_text(r) + "\n" for r in content).encode("utf-8"), mtime=0)
        write(OUT / name, packed)
    verdict = "PASS" if not any(bad.values()) else "STOP"
    report = {
        "format": "e023-pcv2-level1/1", "verdict": verdict,
        "scope": "AUTHORIZED-DATE SUBSET REPRODUCTION: 146 of the 148 dates of the frozen run; NOT a full reproduction",
        "notReproduced": {"dates": list(EXCLUDED), "archivedRowsDiscardedUnparsed": {"pcv1": dropped1, "pcv2": dropped2},
                          "also": "full-run output file hashes and the 148-date aggregate feasibility.json"},
        "sourceTip": TIP, "runs": {"pcv1": root1.name, "pcv2": root2.name},
        "configurationSha256": {"pcv1": hash1, "pcv2": hash2, "phase01": sha(phase_raw)},
        "entrySlippage": settings["baseline"]["slippage_points"], "calculator": identity,
        "rawFilesVerified": len(dates), "decisions": len(mine), "decisionKeys": "date, entry second, side",
        "selected": len(chosen), "status": status,
        "inputUnavailable": sum(not r["pricing_supported"] for r in mine),
        "compared": ["market inputs (spot, VIX, availability)", "PCV1 decision row", "PCV2 decision row (strikes, adjusted "
                     "credit, status, fingerprint position_id)", "full strike quote table"],
        "mismatchCounts": {k: len(v) for k, v in bad.items()}, "mismatchExamples": {k: v[:10] for k, v in bad.items()},
        "fingerprintSha256": sha("".join((r["position"] or {}).get("position_id", "-") + "\n" for r in mine).encode()),
        "outputs": {n: sha((OUT / n).read_bytes()) for n in ("level1-rows.jsonl.gz", "level1-inputs.jsonl.gz")},
    }
    write(HERE / "level1-result.json", (json.dumps(report, indent=1) + "\n").encode("utf-8"))
    print(json.dumps({k: report[k] for k in ("verdict", "decisions", "selected", "status", "mismatchCounts",
                                             "notReproduced")}, indent=1))


if __name__ == "__main__":
    main()
