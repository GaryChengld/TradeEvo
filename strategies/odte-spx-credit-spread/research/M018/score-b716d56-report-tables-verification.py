"""Independent verification of the M018 report tables script (score-b716d56-report-tables.py).

1. Formal: the recorded script, run on the unmodified formal score and coverage records, must reproduce the recorded
   report tables byte for byte.
2. Synthetic invalid inputs: each case changes a copy of the score record (or of the coverage record) in one way.
   A stop case passes only if the script stops through its own controlled check (SystemExit) with the expected
   message and writes no output; any other exception is UNCONTROLLED and fails. A display case passes only if the
   script completes and shows the expected NOT AVAILABLE cells.

Every synthetic input and output lives in a temporary directory that is deleted afterwards. For a synthetic score
copy only, the module's in-memory score pin is set to the copy's own SHA-256 so the run reaches the later checks; the
pins themselves are tested with the recorded values (cases "pin-score" and "pin-coverage"). The formal records are
only read.

Usage: python -B score-b716d56-report-tables-verification.py SCORE.json COVERAGE.json TABLES.md RECORD.md
(RECORD.md is create-only)
"""
import copy
import hashlib
import importlib.util
import json
import platform
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "score-b716d56-report-tables.py"


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load():
    spec = importlib.util.spec_from_file_location("m18tables", SCRIPT)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def cell(s, c):
    return s["cells"][c]


def m_set(path, value):
    def f(s):
        d = s
        for k in path[:-1]:
            d = d[k]
        d[path[-1]] = value(d[path[-1]]) if callable(value) else value
    return f


def m_del(path):
    def f(s):
        d = s
        for k in path[:-1]:
            d = d[k]
        del d[path[-1]]
    return f


def swap(c):
    def f(s):
        r = cell(s, c)["removedTrades"]
        r[0], r[1] = r[1], r[0]
    return f


RT = lambda c, i, k: ("cells", c, "removedTrades", i, k)
PER = lambda c, p, *k: ("cells", c, "periods", p, *k)

# (name, description, mutation of the score copy, expected message fragment)
STOP_CASES = [
    ("m_identity_date", "REMOVED trade 1 dated 2026-06-18 in 0.6-1.0", m_set(RT("0.6-1.0", 0, "date"), "2026-06-18"),
     "REMOVED identities differ from the coverage record"),
    ("m_identity_time", "REMOVED trade 2 entry 14:15 in 1.0-0.6", m_set(RT("1.0-0.6", 1, "entryTime"), "14:15:00"),
     "REMOVED identities differ from the coverage record"),
    ("m_identity_side", "REMOVED trade 1 side PUT in 1-1", m_set(RT("1-1", 0, "side"), "PUT"),
     "REMOVED identities differ from the coverage record"),
    ("m_order", "REMOVED trades swapped in 0.6-0.6", swap("0.6-0.6"), "REMOVED identities differ"),
    ("m_extra", "a third REMOVED record (copy of trade 2) in 1-1",
     lambda s: cell(s, "1-1")["removedTrades"].append(copy.deepcopy(cell(s, "1-1")["removedTrades"][1])),
     "REMOVED identities differ"),
    ("m_missing", "REMOVED trade 2 dropped in 0.6-1.0", lambda s: cell(s, "0.6-1.0")["removedTrades"].pop(),
     "REMOVED identities differ"),
    ("m_not_object", "REMOVED trade 1 replaced by a string in 1-1", m_set(("cells", "1-1", "removedTrades", 0), "x"),
     "REMOVED record is missing or not an object"),
    ("m_no_list", "removedTrades deleted in 1.0-0.6", m_del(("cells", "1.0-0.6", "removedTrades")),
     "removedTrades is missing or not a list"),
    ("m_no_netpnl", "net P&L key deleted on trade 2 in 0.6-0.6", m_del(RT("0.6-0.6", 1, "netPnl")),
     "lacks an identity field or net P&L"),
    ("m_netpnl_null", "net P&L null on trade 1 in 1-1", m_set(RT("1-1", 0, "netPnl"), None),
     "is not a finite number"),
    ("m_count", "combined REMOVED count 3 in 1-1", m_set(PER("1-1", "combined", "removed", "count"), 3),
     "REMOVED count differs"),
    ("m_period_count", "reference REMOVED count 1 in 0.6-1.0",
     m_set(PER("0.6-1.0", "reference", "removed", "count"), 1), "REMOVED count differs"),
    ("m_group_count", "REMOVED group size 1 (development) in 1.0-0.6",
     m_set(PER("1.0-0.6", "development", "groups", "REMOVED", "count"), 1), "REMOVED count differs"),
    ("m_net", "combined REMOVED net + 0.01 in 0.6-0.6",
     m_set(PER("0.6-0.6", "combined", "removed", "net"), lambda x: x + 0.01), "REMOVED net differs"),
    ("m_trade_net", "trade 2 net P&L + 1e-6 in 1-1", m_set(RT("1-1", 1, "netPnl"), lambda x: x + 1e-6),
     "REMOVED net differs"),
    ("m_candidate_net", "candidate net + 1 (combined) in 1-1",
     m_set(PER("1-1", "combined", "candidate", "netPnl"), lambda x: x + 1), "v3 net - candidate net"),
    ("m_no_period", "reference period deleted in 0.6-1.0", m_del(("cells", "0.6-1.0", "periods", "reference")),
     "period reference is missing or not an object"),
    ("m_entry_fact", "entryEmPts of trade 1 + 0.01 in 0.6-1.0",
     m_set(RT("0.6-1.0", 0, "entryEmPts"), lambda x: x + 0.01), "entry fact entryEmPts differs"),
    ("m_entry_distance", "raw signed distance of trade 2 + 1 in 1.0-0.6",
     m_set(RT("1.0-0.6", 1, "rawSignedDistancePts"), lambda x: x + 1), "entry fact rawSignedDistancePts differs"),
    ("m_label", "classification ADVANTAGE", m_set(("classification",), "ADVANTAGE"), "is not one of"),
    ("m_r7_pass", "R7 carries pass = true", m_set(("criteria", "R7", "pass"), True), "R7 carries a pass value"),
    ("m_r7_role", "r7Role formal", m_set(("r7Role",), "formal"), "R7 is not descriptive"),
    ("m_no_pass", "R4 pass deleted", m_del(("criteria", "R4", "pass")), "criterion R4 has no pass value"),
    ("m_cov_named", "score names another coverage SHA-256",
     m_set(("provenanceRecord", "coverage", "sha256"), "0" * 64), "does not name the approved coverage record"),
    ("m_code", "score made by different code (one script hash changed)",
     m_set(("code", "scripts", 0, "sha256"), "0" * 64), "made by different code"),
    ("m_commit", "score made at another commit", m_set(("provenanceRecord", "commit"), "0" * 40),
     "different commits"),
    ("m_inputs", "score names another run hash", m_set(("provenanceRecord", "inputs", "runs", "1-1", "sha256"), "0" * 64),
     "differ in inputs"),
    ("m_days", "score names other valid days", m_set(("provenanceRecord", "validDays", "count"), 145),
     "differ in validDays"),
]

# (name, description, mutation, the row prefix that must show NOT AVAILABLE, how many NOT AVAILABLE cells it needs)
DISPLAY_CASES = [
    ("d_unverified_credit", "creditVerified false on trade 1 in 0.6-0.6: every credit value NOT AVAILABLE",
     m_set(RT("0.6-0.6", 0, "creditVerified"), False), "| 2026-06-17 | 0.6-0.6 | no |", 6),
    ("d_missing_mae", "MAE missing on trade 2 in 1-1", m_del(RT("1-1", 1, "maeUsd")),
     "| 2026-08-04 | 1-1 | TAKE_PROFIT |", 1),
    ("d_unknown_touch", "touched short strike unknown on trade 1 in 1.0-0.6",
     m_set(RT("1.0-0.6", 0, "touchedShortStrike"), None), "| 2026-06-17 | 1.0-0.6 | STOP_LOSS |", 1),
]


def run_case(m, score, cov_path, tmp, name, mutate, score_pin=True):
    s = copy.deepcopy(score)
    mutate(s)
    sp = tmp / f"{name}-score.json"
    sp.write_text(json.dumps(s, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    out = tmp / f"{name}-out.md"
    m.SCORE_SHA = sha(sp) if score_pin else ORIG_PIN
    try:
        m.main(str(sp), str(cov_path), str(out))
        return "COMPLETED", None, out
    except SystemExit as e:
        return "STOPPED", str(e), out
    except Exception as e:                                         # noqa: BLE001 - an uncontrolled stop is a finding
        return "UNCONTROLLED", f"{type(e).__name__}: {e}", out


def main(score_path, cov_path, tables_path, record):
    global ORIG_PIN
    record = Path(record)
    if record.exists():
        raise SystemExit(f"{record} exists: the record is create-only")
    formal = {p: sha(p) for p in (score_path, cov_path, tables_path)}
    m = load()
    ORIG_PIN = m.SCORE_SHA
    score = json.loads(Path(score_path).read_text(encoding="utf-8"))
    rows = []
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        out = tmp / "control.md"
        m.SCORE_SHA = ORIG_PIN
        m.main(score_path, cov_path, str(out))
        same = out.read_bytes() == Path(tables_path).read_bytes()
        rows.append(("control", "formal score and coverage, unmodified", "completes, identical bytes",
                     f"completed; output sha256 `{sha(out)[:8]}…`, {'identical' if same else 'DIFFERENT'}",
                     "PASS" if same else "FAIL"))
        # pins with the recorded values
        st, msg, o = run_case(m, score, cov_path, tmp, "pin-score", m_set(("flags",), ["x"]), score_pin=False)
        ok = st == "STOPPED" and "differs from the recorded scoring output" in msg and not o.exists()
        rows.append(("pin-score", "modified score copy, recorded pin", "stops at the SHA-256 check", f"{st}: {msg}",
                     "PASS" if ok else "FAIL"))
        bad_cov = tmp / "cov.json"
        bad_cov.write_bytes(Path(cov_path).read_bytes() + b" ")
        m.SCORE_SHA = ORIG_PIN
        o = tmp / "pin-cov-out.md"
        try:
            m.main(score_path, str(bad_cov), str(o))
            st, msg = "COMPLETED", None
        except SystemExit as e:
            st, msg = "STOPPED", str(e)
        except Exception as e:                                     # noqa: BLE001
            st, msg = "UNCONTROLLED", f"{type(e).__name__}: {e}"
        ok = st == "STOPPED" and "differs from the approved coverage record" in msg and not o.exists()
        rows.append(("pin-coverage", "coverage copy with one extra byte", "stops at the SHA-256 check",
                     f"{st}: {msg}", "PASS" if ok else "FAIL"))
        o = tmp / "exists.md"
        o.write_text("keep\n", encoding="utf-8")
        try:
            m.main(score_path, cov_path, str(o))
            st, msg = "COMPLETED", None
        except SystemExit as e:
            st, msg = "STOPPED", str(e)
        ok = st == "STOPPED" and "create-only" in msg and o.read_text(encoding="utf-8") == "keep\n"
        rows.append(("create-only", "output file exists", "stops, file unchanged", f"{st}: {msg}",
                     "PASS" if ok else "FAIL"))
        for name, desc, mut, frag in STOP_CASES:
            st, msg, o = run_case(m, score, cov_path, tmp, name, mut)
            ok = st == "STOPPED" and frag in (msg or "") and not o.exists()
            rows.append((name, desc, f"stops: \"{frag}\"", f"{st}: {msg}", "PASS" if ok else "FAIL"))
        for name, desc, mut, prefix, n_na in DISPLAY_CASES:
            st, msg, o = run_case(m, score, cov_path, tmp, name, mut)
            seen = None
            if st == "COMPLETED":
                lines = [ln for ln in o.read_text(encoding="utf-8").splitlines() if ln.startswith(prefix)]
                seen = [ln.count(m.NA) for ln in lines]
            ok = st == "COMPLETED" and seen is not None and len(seen) == 1 and seen[0] >= n_na
            rows.append((name, desc, f"completes, >= {n_na} NOT AVAILABLE in the row",
                         f"{st}{'' if msg is None else ': ' + msg}; NOT AVAILABLE cells in the row: {seen}",
                         "PASS" if ok else "FAIL"))
    unchanged = all(sha(p) == h for p, h in formal.items())
    n_pass = sum(1 for r in rows if r[4] == "PASS")
    lines = ["# M018 report tables: independent verification record", "",
             f"- Run {datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}, Python {platform.python_version()}, "
             f"{sys.platform} (platform.system() is not called: its WMI query hangs on this machine).",
             f"- Verified script `{SCRIPT.name}` sha256 `{sha(SCRIPT)}` (imported unchanged).",
             f"- This script `{Path(__file__).name}` sha256 `{sha(__file__)}`.",
             f"- Formal inputs (read only, unchanged after the run: {unchanged}): " + ", ".join(
                 f"`{Path(p).name}` `{h}`" for p, h in formal.items()) + ".",
             f"- **Result: {n_pass} of {len(rows)} cases PASS, {len(rows) - n_pass} FAIL.**", "",
             "| case | input | expected | observed | status |", "|---|---|---|---|---|"]
    lines += [f"| {a} | {b} | {c} | {d.replace('|', '/')} | {e} |" for a, b, c, d, e in rows]
    text = "\n".join(lines) + "\n"
    with open(record, "x", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print(text)
    return 0 if n_pass == len(rows) and unchanged else 1


ORIG_PIN = None

if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:5]))
