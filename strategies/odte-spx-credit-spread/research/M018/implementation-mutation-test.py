"""M018 implementation mutation test (synthetic data only; no run file, raw data or result is read).

Each mutant is one exact text substitution in scripts/m018-entry-cutoff.py. The script is mutated in place, the
synthetic suite scripts/test_m018_entry_cutoff.py runs, and the original bytes are restored after every mutant
(SHA-256 checked at the end). A mutant is KILLED when the suite fails. A surviving mutant is EQUIVALENT only if it is
declared below, with its reason, before the run; any other survivor is SURVIVED.

Usage: python -B implementation-mutation-test.py REPO_ROOT RECORD.md   (the record is create-only)
"""
import hashlib
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

MUTANTS = [
    ("boundary: 14:00 inclusive -> exclusive", 'if entry_minute(trade["entryTime"]) >= CUTOFF',
     'if entry_minute(trade["entryTime"]) > CUTOFF'),
    ("boundary: cutoff moved to 13:55", "CUTOFF = 14 * 60 ", "CUTOFF = 13 * 60 + 55 "),
    ("identity across cells not checked", 'for c in CELLS[1:] if [identity_key(t) for t in views[c]["trades"]] != base]',
     "for c in CELLS[1:] if False]"),
    ("one trade per day not checked", "for d, n in sorted(per_day.items()) if n > 1]",
     "for d, n in sorted(per_day.items()) if n > 2]"),
    ("changed record not detected", "require(trades == pristine,", "require(True or trades == pristine,"),
    ("removed set not compared with coverage", "require(rec_removed == coverage_removed,", "require(True,"),
    ("removed identity without strikes", "return {k: t[k] for k in ALLOWED_TRADE_FIELDS}",
     'return {k: t[k] for k in ("date", "side", "entryTime")}'),
    ("daily difference sign", "diffs = [a - b for a, b in", "diffs = [b - a for a, b in"),
    ("removed day dropped instead of 0", "return [by.get(d, 0.0) for d in days]",
     "return [by.get(d, 0.0) for d in days if d in by]"),
    ("max drawdown not recomputed from the peak", "worst = max(worst, peak - cum)", "worst = max(worst, -cum)"),
    ("C6 strict", "C6_DEN * retained >= C6_NUM * total", "C6_DEN * retained > C6_NUM * total"),
    ("C6 at 75 %", "C6_NUM, C6_DEN = 4, 5", "C6_NUM, C6_DEN = 3, 4"),
    ("R2 non-strict", 'out["R2"] = {p: b["removedNet"][p] < 0 for p in PERIOD_NAMES}',
     'out["R2"] = {p: b["removedNet"][p] <= 0 for p in PERIOD_NAMES}'),
    ("R3 without the base requirement", "len(positive) >= MIN_CELLS_AGREE and BASE in positive",
     "len(positive) >= MIN_CELLS_AGREE"),
    ("R3 at 2 of 4", "MIN_CELLS_AGREE = 3", "MIN_CELLS_AGREE = 2"),
    ("R3 counts zero as improvement", 'positive = [c for c in CELLS if cells[c]["removedNet"]["combined"] < 0]',
     'positive = [c for c in CELLS if cells[c]["removedNet"]["combined"] <= 0]'),
    ("R4 non-strict", '"pass": loo is not None and loo < 0}', '"pass": loo is not None and loo <= 0}'),
    ("R5 tolerance 1 USD", "DD_TOL = 1e-9", "DD_TOL = 1.0"),
    ("R5 without the combined drawdown", 'out["R5"]["pass"] = all(out["R5"][p]["pass"] for p in PERIOD_NAMES)',
     'out["R5"]["pass"] = all(out["R5"][p]["pass"] for p in PERIODS_SPLIT)'),
    ("classification without R5", 'FORMAL_CRITERIA = ("R2", "R3", "R4", "R5", "R6")',
     'FORMAL_CRITERIA = ("R2", "R3", "R4", "R6")'),
    ("classification without R6", 'FORMAL_CRITERIA = ("R2", "R3", "R4", "R5", "R6")',
     'FORMAL_CRITERIA = ("R2", "R3", "R4", "R5")'),
    ("MIXED at a zero base net", "return MIXED if base_combined_removed_net < 0 else NO_ADVANTAGE",
     "return MIXED if base_combined_removed_net <= 0 else NO_ADVANTAGE"),
    ("R7 path risk used as a formal criterion",
     "    if all(crit[k][\"pass\"] for k in FORMAL_CRITERIA):\n        return ADVANTAGE",
     "    pr = crit[\"R7\"][\"pathRisk\"][\"holdingPeriod\"][\"stop\"]\n"
     "    if all(crit[k][\"pass\"] for k in FORMAL_CRITERIA) and (pr[\"removed\"][\"rate\"] or 0) >= "
     "(pr[\"retained\"][\"rate\"] or 0):\n        return ADVANTAGE"),
    ("projection lets every field through", "if key not in ALLOWED_TRADE_FIELDS:\n            raise ForbiddenFieldError",
     "if False:\n            raise ForbiddenFieldError"),
    ("coverage sees the raw trades", '"trades": [OutcomeFreeTrade(t) for t in trades]}', '"trades": trades}'),
    ("seal check on the raw run", '"sealProblems": m11._seal_problems(cell, meta)', '"sealProblems": m11._seal_problems(cell, run)'),
    ("valid days on the raw run", '"validDays": m16.valid_days(meta)', '"validDays": m16.valid_days(run)'),
    ("metadata projection copies whole entries", 'out.append({"date": x.get("date")})', "out.append(dict(x))"),
    ("coverage SHA not checked", "require(m12.sha256(path) == expected_sha,", "require(True,"),
    ("coverage status not checked", 'require(c.get("status") == COMPLETE,', "require(True,"),
    ("no-removed-trade stop dropped", 'reasons.append("NO_REMOVED_TRADE:',
     'reasons.append if False else (lambda *_: None)("NO_REMOVED_TRADE:'),
    ("pins checked after parsing", "    check_pins(runs_dir)\n    cfgs = load_configs()\n    views =",
     "    cfgs = load_configs()\n    views = {c: outcome_free_view(c, m12._read_json(m16.run_file(runs_dir, c))) "
     "for c in CELLS}\n    check_pins(runs_dir)\n    views ="),
    ("missing net P&L accepted", 'if not finite(t.get("netPnl")):', "if False:"),
    ("exit outside entry..16:00 accepted", "if x is None or not (e <= x <= EXPIRATION * 60):", "if x is None:"),
    ("scenario credit not verified",
     "verified = fill is not None and expected is not None and abs(fill + slip - expected) <= CREDIT_TOL",
     "verified = fill is not None"),
    ("scenario multiplier applied twice", "gross = fill + slip if verified else None",
     "gross = (fill + slip) * (scenario[0] if scenario else 1.0) if verified else None"),
    ("base credit definition not checked", "and abs(t[\"entryFill\"] + settings[BASE][\"slippage\"] - g) <= CREDIT_TOL,",
     "or True,"),
    ("EM agreement forced", "else abs(em_entry - em_rem) <= EM_AGREE_REL * em_rem),", "else True),"),
    ("unknown path values counted as no risk", "known = [r for r in rs if test(r) is not None]", "known = list(rs)"),
    ("horizon rate mixed into holding-period risk", '("touch", lambda r: r["touchedShortStrike"])),',
     '("touch", lambda r: r["touchedShortStrike"]), ("nearStrikeAt60m", lambda r: r["nearStrikeAt60m"])),'),
    ("commission counted twice per round trip", "FILLS_ROUND_TRIP = 4 ", "FILLS_ROUND_TRIP = 2 "),
    ("off-grid entry accepted by M018's own guard", "(minute - V3_ENTRY_START) % STEP_MINUTES == 0", "True"),
]

EQUIVALENT = {
    "off-grid entry accepted by M018's own guard":
        "m12.step_of raises for any time that is not on the 5-minute grid with seconds 0 before this guard runs, "
        "and 10:00 is on the grid, so the guard is redundant: removing it cannot change behaviour. Kept as a "
        "defensive check.",
}


def sha(b):
    return hashlib.sha256(b).hexdigest()


def main(root, record):
    root, record = Path(root), Path(record)
    if record.exists():
        raise FileExistsError(f"{record} exists: the record is create-only")
    scripts = root / "scripts"
    target = scripts / "m018-entry-cutoff.py"
    tests = scripts / "test_m018_entry_cutoff.py"
    orig = target.read_bytes()
    orig_sha, tests_sha, self_sha = sha(orig), sha(tests.read_bytes()), sha(Path(__file__).read_bytes())
    base = subprocess.run([sys.executable, "-B", "-m", "unittest", "test_m018_entry_cutoff"], cwd=scripts,
                          capture_output=True, text=True)
    if base.returncode != 0:
        raise SystemExit("the unmutated suite fails: no mutation run")
    results = []
    try:
        for name, old, new in MUTANTS:
            text = orig.decode("utf-8")
            n = text.count(old)
            if n != 1:
                results.append((name, f"INVALID (pattern found {n} times)"))
                continue
            target.write_bytes(text.replace(old, new).encode("utf-8"))
            r = subprocess.run([sys.executable, "-B", "-m", "unittest", "test_m018_entry_cutoff"], cwd=scripts,
                               capture_output=True, text=True)
            target.write_bytes(orig)
            if r.returncode != 0:
                results.append((name, "KILLED"))
            else:
                results.append((name, "EQUIVALENT" if name in EQUIVALENT else "SURVIVED"))
    finally:
        target.write_bytes(orig)
    if sha(target.read_bytes()) != orig_sha:
        raise SystemExit("restore failed")
    counts = {k: sum(1 for _, r in results if r == k) for k in ("KILLED", "EQUIVALENT", "SURVIVED")}
    invalid = sum(1 for _, r in results if r.startswith("INVALID"))
    lines = ["# M018 implementation mutation test", "",
             f"- Run {datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}, Python {platform.python_version()}, "
             f"{platform.system()} {platform.release()}.",
             f"- Mutated script `scripts/m018-entry-cutoff.py` sha256 `{orig_sha}` (restored byte for byte after "
             "every mutant and checked at the end).",
             f"- Test suite `scripts/test_m018_entry_cutoff.py` sha256 `{tests_sha}` (synthetic data only).",
             f"- Mutation script `{Path(__file__).name}` sha256 `{self_sha}`.",
             f"- Unmutated suite: passed.",
             f"- **Result: {len(results)} mutants: {counts['KILLED']} KILLED, {counts['EQUIVALENT']} EQUIVALENT, "
             f"{counts['SURVIVED']} SURVIVED, {invalid} INVALID.**", "",
             "| # | mutant | result |", "|---|---|---|"]
    lines += [f"| {i} | {name} | {res} |" for i, (name, res) in enumerate(results, 1)]
    lines += ["", "Equivalent mutants (declared before the run):", ""]
    lines += [f"- {k}: {v}" for k, v in EQUIVALENT.items()]
    text = "\n".join(lines) + "\n"
    with open(record, "x", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print(text)
    return 0 if counts["SURVIVED"] == 0 and invalid == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
