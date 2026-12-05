"""Independent check of score-724e876-report-tables.py (A031 review, item 8): its guards really stop.

The report script and the formal outputs are not modified. The script is imported as it is recorded; every input
it reads here is a synthetic copy of the formal score file in a temporary directory, with one A/B difference made
on purpose, and every output goes to that directory. For the synthetic copies only, the module's pinned score
SHA-256 is set to the copy's own SHA-256 so that the run reaches the A/B checks (the pin itself is tested as case 1).

Usage: python score-724e876-report-tables-verification.py SCORE.json RUNS_DIR RECORDED_TABLES.md
"""
import copy
import hashlib
import importlib.util
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPORT_SCRIPT = HERE / "score-724e876-report-tables.py"
REPORT_SCRIPT_SHA = "5dc0dbb8bf6f9e59975f7268a6ffbacaa536853926f845b25e8d7708d6d5027e"
TABLES_SHA = "ed0a921f7d659c892eda2c27f11cf8d30de59d67941423df53c065dafb840cc3"


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load():
    spec = importlib.util.spec_from_file_location("report_tables", REPORT_SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def first_held(score, cell):
    return next(t for t in score["trades"][cell] if t["group"] == "HELD_PAST_1500")


def first_not_held(score, cell):
    return next(t for t in score["trades"][cell] if t["group"] != "HELD_PAST_1500")


# Each mutation makes exactly one A/B (or A-to-15:00) difference that the report script must stop on.
def m_net(s):
    first_held(s, "1-1")["B"]["netPnl"] += 0.01


def m_net_tiny(s):
    first_held(s, "1.0-0.6")["B"]["netPnl"] += 1e-7


def m_time(s):
    first_held(s, "0.6-0.6")["B"]["trigger"] = "15:05"


def m_b_missing(s):
    first_held(s, "1-1")["B"] = None


def m_a_missing(s):
    first_held(s, "1.0-0.6")["A"] = None


def m_outside_held(s):
    t = first_not_held(s, "1-1")
    t["A"] = {"exit": "15:00", "delay": 0, "status": "EXACT_1500", "netPnl": t["v3"]["netPnl"], "minutesBeforeV3": 0}
    t["B"] = {"trigger": "15:00", "d3": 0.5, "netPnl": t["v3"]["netPnl"], "minutesBeforeV3": 0}


def m_a_not_1500_fill(s):
    t = first_held(s, "0.6-0.6")
    t["A"]["netPnl"] += 0.5
    t["B"]["netPnl"] += 0.5


def m_metrics(s):
    s["measures"]["cells"]["1-1"]["variants"]["B"]["periods"]["reference"]["metrics"]["netPnl"] += 1.0


def m_paired(s):
    s["measures"]["cells"]["0.6-1.0"]["variants"]["B"]["periods"]["development"]["paired"]["mean"] = 0.01


def m_benefit(s):
    s["measures"]["cells"]["1.0-0.6"]["variants"]["B"]["periods"]["combined"]["benefitCost"]["profitSacrifice"] += 1


def m_early(s):
    s["measures"]["cells"]["1-1"]["variants"]["B"]["periods"]["development"]["earlyExits"]["count"] -= 1


def m_bminusa(s):
    s["measures"]["cells"]["0.6-0.6"]["BminusA"]["reference"]["mean"] = -0.01


def m_bminusa_ci(s):
    s["measures"]["cells"]["1-1"]["BminusA"]["combined"]["ci"] = [0.0, 0.02]


def m_population(s):
    s["measures"]["cells"]["1-1"]["populations"]["heldAt1500"]["combined"]["B"]["netPnl"] += 1.0


def m_means(s):
    s["measures"]["meansByVariant"]["B"]["1.0-0.6"]["combined"] += 0.01


def m_trade_count(s):
    s["trades"]["0.6-1.0"].pop()


MUTATIONS = [m_net, m_net_tiny, m_time, m_b_missing, m_a_missing, m_outside_held, m_a_not_1500_fill, m_metrics,
             m_paired, m_benefit, m_early, m_bminusa, m_bminusa_ci, m_population, m_means, m_trade_count]


def run(mod, score_path, runs_dir, out, pin=None):
    """Run the report script's main; return (stopped, message)."""
    saved = mod.SCORE_SHA
    if pin is not None:
        mod.SCORE_SHA = pin
    try:
        mod.main(str(score_path), str(runs_dir), str(out))
        return False, "completed"
    except SystemExit as e:
        return True, str(e).splitlines()[0]
    except Exception as e:  # an uncontrolled stop: recorded as such, never counted as the guard working
        return True, f"UNCONTROLLED {type(e).__name__}: {e}"
    finally:
        mod.SCORE_SHA = saved


def main(score_path, runs_dir, recorded_tables):
    score_path, recorded_tables = Path(score_path), Path(recorded_tables)
    formal = {score_path: sha(score_path), recorded_tables: sha(recorded_tables), REPORT_SCRIPT: sha(REPORT_SCRIPT)}
    if formal[REPORT_SCRIPT] != REPORT_SCRIPT_SHA or formal[recorded_tables] != TABLES_SHA:
        raise SystemExit("the recorded report script or tables differ from their recorded SHA-256: stops")
    mod = load()
    if formal[score_path] != mod.SCORE_SHA:
        raise SystemExit("the formal score file differs from the recorded SHA-256: stops")
    base = json.loads(score_path.read_text(encoding="utf-8"))
    rows, bad = [], []
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)

        # 0. control: the unmodified formal file reproduces the recorded tables byte for byte
        stopped, msg = run(mod, score_path, runs_dir, tmp / "control.md")
        same = not stopped and (tmp / "control.md").read_bytes() == recorded_tables.read_bytes()
        rows.append(("control: formal score, unmodified", "completes, identical bytes",
                     f"{msg}; identical {same}"))
        bad += [] if same else ["control"]

        # 1. the pin: a modified copy without a matching pin stops at the SHA-256 check
        s = copy.deepcopy(base)
        m_net(s)
        p = tmp / "pin.json"
        p.write_text(json.dumps(s), encoding="utf-8")
        stopped, msg = run(mod, p, runs_dir, tmp / "pin.md")
        ok = stopped and "differs from the recorded scoring output" in msg and not (tmp / "pin.md").exists()
        rows.append(("pin: modified copy, recorded pin", "stops at SHA-256", msg))
        bad += [] if ok else ["pin"]

        # 2. create-only: an existing output file stops the run and is left as it was
        existing = tmp / "existing.md"
        existing.write_bytes(b"keep\n")
        stopped, msg = run(mod, score_path, runs_dir, existing)
        ok = stopped and "create-only" in msg and existing.read_bytes() == b"keep\n"
        rows.append(("create-only: output exists", "stops, file unchanged", msg))
        bad += [] if ok else ["create-only"]

        # 3. one synthetic A/B difference at a time
        for mut in MUTATIONS:
            s = copy.deepcopy(base)
            mut(s)
            p = tmp / f"{mut.__name__}.json"
            p.write_text(json.dumps(s), encoding="utf-8")
            out = tmp / f"{mut.__name__}.md"
            stopped, msg = run(mod, p, runs_dir, out, pin=sha(p))
            ok = stopped and not out.exists() and ("A/B material difference" in msg)
            rows.append((mut.__name__, "stops, no output", msg))
            if not ok:
                bad.append(mut.__name__)

    for f, h in formal.items():
        if sha(f) != h:
            bad.append(f"formal file changed: {f}")
    print("| case | expected | observed |")
    print("|---|---|---|")
    for r in rows:
        print(f"| {r[0]} | {r[1]} | {r[2]} |")
    print(f"\nformal files unchanged: {all(sha(f) == h for f, h in formal.items())}")
    print("RESULT:", "PASSED" if not bad else "FAILED " + ", ".join(bad))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main(*sys.argv[1:4])
