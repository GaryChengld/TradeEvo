"""Read-only MR012 registry parity, evidence and design-power calculation."""

from collections import Counter
import csv
from hashlib import sha256
import io
import json
from math import ceil, isclose, sqrt
from pathlib import Path
from statistics import NormalDist
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src" / "opportunities"
sys.path.insert(0, str(SRC))

from context_signals.market import CORE, DEADLINE, END, START, flags, point
from feature_analysis.association import BLOCK, N_RESAMPLES, SEED, circular_weights
from morning.audit import SHARED_RESEARCH
from pattern_discovery.market import pattern
from pattern_discovery.sources import decode_gzip
from phase1.data import clock
from phase1.pricing import git
from post_open.source import read_bytes
from realistic_exit.policy import stop_hit
from run_morning import REPO
from signal_experiments.engine import orders
from underlying_risk.source import file_blob, git_blob

REFERENCE = "ca650318f54828ce3a382a0040f5631e0a8ae84c"
HERE = Path(__file__).resolve().parent
VERDICT = "Further exploratory research required"
RUNS = {
    "market": ("MR010-market-context-signals", "20261205T044913Z-d82a2eec7b",
               "bc16bd2dce7964887f5ad19bcc3ba2b2db15519b5358734747cf1575def81fda", "outputs_sha256"),
    "chronological": ("MR010-market-context-signals", "20261205T045558Z-7e21838d24",
                      "9f5f78d19fc772875a33008f872909f42a183f3ae9384cd1efd00dde8a7e6be0", "artifact_files"),
    "diagnostic": ("MR011-day-selection-entry-timing", "20261205T052540Z-5cb0892bcf",
                   "e85fd9a076d79d53dccc7f8170a70cb193e9503a07d523baf85c103905322381", "artifacts"),
}
BOOKS = ("A", "B", "E04")
PAIRS = (("B", "A"), ("E04", "A"), ("E04", "B"))


def digest(blob):
    return sha256(blob).hexdigest()


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def parent(kind):
    study, ident, hash_, index = RUNS[kind]
    folder = SHARED_RESEARCH / study / "runs" / ident
    raw = read_bytes(folder / "manifest.json")
    require(digest(raw) == hash_, f"{kind} manifest differs")
    manifest = json.loads(raw)
    require(manifest["status"] == "completed" and manifest["run_id"] == ident
            and len(manifest["dates"]) == 148 and manifest["dates"][0] == "2026-04-01"
            and manifest["dates"][-1] == "2026-11-24", f"{kind} date scope differs")

    def read(name):
        value = read_bytes(folder / name)
        require(digest(value) == manifest[index][name], f"{kind} artifact differs: {name}")
        return value

    return manifest, read


def csv_rows(read, name):
    return list(csv.DictReader(io.StringIO(read(name).decode("utf-8"))))


def verify_source(registry):
    setting = registry["trading"]
    candidates = registry["candidates"]
    require(registry["reference"] == REFERENCE and [(r["id"], r["archive_variant"], r["historical_verdict"])
            for r in candidates] == [("C01", "B", VERDICT), ("C02", "E04", VERDICT)], "registry identities changed")
    require(registry["reference_book"] == {"id": "Time-only", "archive_variant": "A", "mr005_variant": "T-CALL-0",
                                           "side": "CALL", "rearm_required": False}, "time-only mapping changed")
    require(setting["zone"] == "America/New_York" and setting["entry"] == ["10:00", "12:00"]
            and setting["core"] == ["10:00", "11:00"] and setting["opening_range"] == ["09:30", "10:00"]
            and setting["end_exclusive"] and not setting["overlap"] and setting["clock"] == "0"
            and list(map(clock, (*setting["core"], setting["entry"][1], setting["exit"]["deadline"])))
            == [START, CORE, END, DEADLINE], "decision scopes changed")
    require(git(REPO, "merge-base", REFERENCE, "HEAD") == REFERENCE, "MR012 must descend from its reference")
    paths = [ROOT / x for x in registry["implementation"]["config"]]
    paths += [SRC / x for x in registry["implementation"]["source"]]
    source = {}
    for path in paths:
        rel = path.resolve().relative_to(ROOT)
        name = (ROOT / rel).relative_to(REPO).as_posix()
        blob = git_blob(REFERENCE, name)
        require(blob == file_blob(name), f"frozen implementation changed: {name}")
        source[name] = digest(blob)

    cfg = lambda name: json.loads(git_blob(REFERENCE, (ROOT / "config" / name).relative_to(REPO).as_posix()))
    m5, d, phase = (cfg(x) for x in ("mr005.json", "mr006-s01.json", "phase-01.json"))
    exit_ = setting["exit"]
    require(["E01", "CALL", "consolidation", 0, False] in m5["variants"]
            and setting["caps"] == m5["caps"] and setting["primary_cap"] == 1
            and setting["primary_spread"] == m5["primary_spread"], "original C01 mapping or cap changed")
    require(["D", exit_["id"], exit_["target"], exit_["stop_loss_exceeds"], exit_["max_hold_minutes"],
             exit_["deadline"], True] in d["policies"], "strict Policy D configuration changed")
    require(setting["spreads"] == phase["spreads"] and setting["strike_step"] == phase["strike_step"]
            and setting["multiplier"] == phase["contract_multiplier"]
            and setting["capture_offset_seconds"] == phase["indicator_capture_delay_seconds"]
            and setting["decision_grid_minutes"] == phase["entry_step_minutes"]
            and setting["pricing"] == phase["scenarios"][:2] and setting["primary_pricing"] == "baseline",
            "pricing and spread configuration differ")
    return source


def verify_boundaries(registry):
    spec = registry["candidates"][0]["signal"]
    r30, r5, width = (spec[k][op] for k, op in (("absolute_return_30m_bp", "lte"),
                                                ("absolute_return_5m_bp", "lt"), ("range_15m_bp", "lte")))
    require((r30, r5, width) == (10, 5, 15), "C01 exact thresholds changed")
    k = registry["candidates"][1]["signal"]
    require(spec["prior_25m_return_required"] is True and k == {
        "parent": "C01", "spx_return_15m_bp": {"lt": 0}, "add_change_15m_native": {"gt": 0},
        "missing_constituent_is_unknown": True}, "C02's precise strict or missing bounds changed")
    for args, expected in (((r30, r5 - .01, width, 50), "consolidation"),
                           ((-r30, r5, width, 50), "continuation"),
                           ((-r30, -r5, width, 50), "pullback"),
                           ((r30 + .01, 4, width, 0), "sideways_other"),
                           ((r30, 4, width + .01, 0), "sideways_other"),
                           ((r30, 4, width, None), "missing_history")):
        require(pattern(*args) == expected, f"C01 threshold/precedence mismatch: {args}")
    for args, expected in (((True, -1, +1, None), True), ((True, 0, 1, None), False),
                           ((True, -1, 0, None), False), ((False, -1, None, None), None),
                           ((None, -1, 1, None), None), ((True, None, 1, None), None)):
        require(flags(*args)["E04"] is expected, f"C02 strict/missing mismatch: {args}")
    ticks = [START + i * 300 + 10 for i in range(5)]
    values = dict(zip(ticks, ("yes", None, "yes", "no", "yes"), strict=True))
    require([r.due for r in orders(ticks, values, "yes", 0, False, episode=True, end=END)]
            == [ticks[0], ticks[-1]], "unknown re-armed a signal")
    require([r.due for r in orders(ticks, values, "time", 0, False, episode=True, end=END)]
            == ticks and not stop_hit(2, 2, True) and stop_hit(2.001, 2, True), "time or stop rule changed")


def archived_signal_parity(days):
    counts = Counter()
    for day in days:
        grid = {r["nominal"]: r for r in day["observations"]}
        for observed in day["points"]:
            replay = point(grid, observed["nominal"])
            require(all(replay[k] == observed[k] for k in ("pattern", "ret15", "range15", "add_change",
                                                          "indicator_available", "signals", "entry")),
                    f"archived feature/signal parity failed for {day['day']}/{observed['entry']}")
            for book in BOOKS:
                counts[book] += int(replay["signals"][book] is True)
    require(dict(counts) == {"A": 3552, "B": 727, "E04": 107}, "raw signal count differs")
    return dict(counts)


def planning(dates, ledger, registry):
    weights = circular_weights(len(dates))
    norms = NormalDist()
    multiplier = norms.inv_cdf(1 - .05 / 6) + norms.inv_cdf(.80)
    n_plan = registry["observation"]["scheduled_full_sessions"]
    effect = registry["observation"]["design_effect_dollars_per_scheduled_session"]
    output = []
    for book, control in PAIRS:
        arms = [(ledger[book, d], ledger[control, d]) for d in dates]
        known = np.array([not (a["day_pnl"] is None or b["day_pnl"] is None) for a, b in arms])
        x = np.array([a["day_pnl"] - b["day_pnl"] if valid else 0. for (a, b), valid in zip(arms, known, strict=True)])
        n = weights @ known
        draws = (weights @ x)[n > 0] / n[n > 0]
        block_scale = float(draws.std(ddof=1) * sqrt(len(dates)))
        iid = float(x[known].std(ddof=1))
        reserve = 1.25 * max(block_scale, iid)
        output.append({"candidate": book, "control": control, "paired_dates": int(known.sum()),
                       "joint_active_assessed": sum(a["assessed_trades"] > 0 and b["assessed_trades"] > 0
                                                    for (a, b), valid in zip(arms, known, strict=True) if valid),
                       "mean_paired_resolved": float(x[known].mean()),
                       "known_paired_subtotal_per_scheduled": float(x.sum() / len(dates)),
                       "block_interval": np.quantile(draws, [.025, .975]).tolist(),
                       "iid_sd": iid, "block_scale": block_scale,
                       "sessions_for_15_block": ceil((multiplier * block_scale / effect) ** 2),
                       "sessions_for_15_stress": ceil((multiplier * reserve / effect) ** 2 / .95),
                       "mde_block": {str(n): multiplier * block_scale / sqrt(n) for n in (120, 250, n_plan)},
                       "mde_observation_stress": multiplier * reserve / sqrt(.95 * n_plan)})
    return {"method": "paired_scheduled_circular_block_normal_planning", "draws": N_RESAMPLES, "seed": SEED, "block": BLOCK,
            "family_size": 3, "two_sided_family_alpha": .05, "power": .80, "effect": effect, "rows": output}


def main():
    registry = json.loads((HERE / "candidate-registry.json").read_bytes())
    source = verify_source(registry)
    verify_boundaries(registry)
    market, read_market = parent("market")
    option, read_option = parent("chronological")
    diagnosis, read_diagnosis = parent("diagnostic")
    dates = option["dates"]
    require(dates == market["dates"] == diagnosis["dates"] and option["market_manifest_sha256"] == RUNS["market"][2],
            "archive ancestry differs")
    require(archived_signal_parity(decode_gzip(read_market("market-days.jsonl.gz"))) == {"A": 3552, "B": 727, "E04": 107},
            "frozen candidate parity failed")
    old = git_blob(REFERENCE, (ROOT / "studies/MR005-market-pattern-signals/report.md").relative_to(REPO).as_posix()).decode()
    require(f"| E01 Call Consolidation | **{VERDICT}**" in old, "MR005 C01 verdict changed")
    require({r["variant"]: r["verdict"] for r in json.loads(read_option("verdicts.json"))}["E04"] == VERDICT,
            "MR010 C02 verdict changed")
    require(json.loads(read_diagnosis("diagnostic-verdict.json")) ==
            {"separate_early_day_suitability_supported": False, "passed_early_feature_tests": 0,
             "mr010_verdict_preserved": True}, "MR011 progression finding differs")
    primary = lambda r: r["variant"] in BOOKS and r["spread"] == "d10w10" and str(r["cap"]) == "1"
    ledger = {(r["variant"], r["day"]): r for r in decode_gzip(read_option("daily-books.jsonl.gz"))
              if primary(r) and r["pricing"] == "baseline"}
    require(set(ledger) == {(book, day) for book in BOOKS for day in dates}, "complete planning pairs required")
    rows = [r for r in csv_rows(read_option, "performance.csv") if primary(r) and r["position"] == "all"
            and r["scope"] in ("primary", "41400")]
    performance = [{k: r[k] for k in ("variant", "pricing", "scope")} |
                   {k: float(r[k]) if r[k] else None for k in ("trades", "assessed_trades", "zero_trade_days",
                                                               "unresolved_trades", "win_rate", "expectancy",
                                                               "assessed_pnl", "profit_factor", "maximum_drawdown")}
                   for r in rows]
    for book, n, net in (("A", 143, -1308.4551587420249), ("B", 114, 3276.7707939521442), ("E04", 60, 4984.9717994552975)):
        old_row, = [r for r in performance if (r["variant"], r["pricing"], r["scope"]) == (book, "baseline", "primary")]
        archived = [ledger[book, day] for day in dates]
        require(sum(r["assessed_trades"] for r in archived) == old_row["assessed_trades"] == n and
                isclose(sum(r["assessed_pnl"] for r in archived), old_row["assessed_pnl"], abs_tol=1e-8) and
                isclose(old_row["assessed_pnl"], net, abs_tol=1e-8), "historical book figures do not reconcile")
    split = [r for r in csv_rows(read_diagnosis, "decomposition-groups.csv")
             if (r["spread"], r["pricing"], r["cap"]) == ("d10w10", "baseline", "1")]
    counts = {r["group"]: int(r["dates"]) for r in split}
    require(counts == {"shared": 60, "b_only": 54, "e04_only": 0, "neither": 33, "unresolved": 1, "all": 148},
            "MR011 schedule accounting differs")
    checked_pricer = option["calculator_archive"]["fingerprints"]
    for name, expected in checked_pricer.items():
        require(name == "config/pricing-models.json" or
                name.startswith("tradeevo-app/src/main/java/com/tradeevo/pricing/"), "unexpected pricing input path")
        require(digest(git_blob(REFERENCE, name)) == expected, f"archived production pricer hash differs: {name}")
    result = {"study": "MR012", "reference": REFERENCE, "dates": len(dates), "first": dates[0], "last": dates[-1],
              "market_signal_counts": {"A": 3552, "B": 727, "E04": 107}, "source_sha256": source,
              "archives": {name: {"run": row[1], "manifest_sha256": row[2]} for name, row in RUNS.items()},
              "pricer_revision": option["calculator_archive"]["revision"], "archived_pricer_sha256": checked_pricer,
              "historical_verdicts": {"C01_original_E01": VERDICT, "C02_MR010_E04": VERDICT},
              "historical_designated_books": performance, "mr011_day_groups": counts,
              "mr011_early_tests_passed": 0, "sample_size_planning": planning(dates, ledger, registry)}
    print(json.dumps(result, ensure_ascii=True, allow_nan=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
