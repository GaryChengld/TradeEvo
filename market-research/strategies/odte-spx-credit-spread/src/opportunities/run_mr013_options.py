"""Join archived Policy D labels only after authenticating the MR013 market freeze."""

from collections import Counter, defaultdict
from itertools import product
import json
from statistics import mean

from feature_analysis.association import quantiles
from market_context.analysis import link_options
from morning.audit import opened_file
from opening_range import SIDES as BOUNDARIES
from opening_range_cases import render
from opening_range_stats import comparison
from pattern_discovery.sources import decode_gzip
from pattern_discovery.stats import BlockSummary, share
from phase1.reporting import write_json
from post_open.source import read_bytes
from realistic_exit.source import OUTPUT as POLICY_ROOT
from run_mr009 import MANIFEST_HASHES, POLICY_RUN
from run_mr013_market import PREREGISTRATION, STUDY, artifact, digest, frozen_market, new_run, tape
from underlying_risk.source import fingerprints

SIDES = ("PUT", "CALL")
SPREADS = ("d10w10", "d10w5", "d20w10")
SCENARIOS = ("baseline", "conservative")
CODE = ("run_mr013_options.py", "opening_range_cases.py", "market_context/analysis.py",
        "run_mr009.py", "realistic_exit/source.py")
METRICS = ("favorable", "profitable", "pnl", "stop", "target", "mae", "holding_minutes")
ROBUST = ("robust", "stable_robust")


def exact_join(day, points, candidate_rows):
    projected = link_options(day, points, candidate_rows)
    if len(projected) != len(points) * len(SIDES) * len(SPREADS):
        raise ValueError(f"unexpected archived cell count for {day}")
    for original in candidate_rows:
        if original["policy_key"] != "D":
            continue
        key = original["entry_second"], original["side"], original["spread"]
        cell = projected[key]
        cell["policy"] = original["policy"]
        cell["spot"] = original["spot"]
        for scenario in SCENARIOS:
            metrics = cell["outcomes"][scenario]
            event = original["clocks"]["0"][scenario]["event"]
            valid = metrics["valid_exit"]
            metrics.update(profitable=int(event["net_pnl_dollars"] > 0) if valid else None,
                           target=int(event["reason"] == "profit_target") if valid else None,
                           holding_minutes=event["hold_minutes"] if valid else None,
                           reason=event["reason"] if event else None,
                           exit_second=event["exit_second"] if event else None)
        outcomes = cell["outcomes"]
        outcomes["robust"] = int(outcomes["class"] in ("stable_robust", "isolated_robust")) if outcomes["paired"] else None
    return projected


def states(row):
    if not row["opening_complete"]:
        return ("incomplete_or",)
    zone = row["region"]
    out = ["complete_all", {"U": "above_or", "L": "below_or", "inside": "inside_or", None: "missing_spx"}[zone]]
    for side in BOUNDARIES:
        event = row["events"].get(side, {})
        out.extend(f"{side}_{hypothesis}" for hypothesis in ("H01", "H02", "H03", "H04", "H05")
                   if comparison(row, hypothesis, side) is True)
        if event.get("retest") == "inside":
            out.append(f"{side}_inside_retest")
        if event.get("breakout"):
            out.append(f"{side}_any_breakout")
        if zone == "inside" and event.get("penetration"):
            out.append(f"{side}_intrabar_only")
    return tuple(out)


def metric(cell, scenario, name):
    return cell["outcomes"][name] if name in ROBUST else cell["outcomes"][scenario][name]


def state_tables(cells):
    all_states = defaultdict(list)
    for cell in cells:
        for scope in ("primary", "core") if cell["core"] else ("primary",):
            for state in cell["states"]:
                all_states[scope, cell["side"], cell["spread"], state].append(cell)
    for (scope, side, spread, state), group in sorted(all_states.items()):
        complete = all_states[scope, side, spread, "complete_all"] if state != "incomplete_or" else group
        total_stable = sum(r["outcomes"]["stable_robust"] or 0 for r in complete)
        stable_dates = {r["day"] for r in group if r["outcomes"]["stable_robust"]}
        stable_total_dates = {r["day"] for r in complete if r["outcomes"]["stable_robust"]}
        for scenario in SCENARIOS:
            records = [r["outcomes"][scenario] for r in group]
            classified = sum(r["assessable"] for r in records)
            valid = sum(r["valid_exit"] for r in records)
            paired = sum(r["outcomes"]["paired"] for r in group)
            stable = sum(r["outcomes"]["stable_robust"] or 0 for r in group)
            summary = {"scope": scope, "side": side, "spread": spread, "state": state, "pricing": scenario,
                       "scheduled_cells": len(group), "scheduled_dates": len({r["day"] for r in group}),
                       "classified": classified, "valid_exits": valid, "paired": paired,
                       "robust_rate": share(sum(r["outcomes"]["robust"] or 0 for r in group), paired),
                       "stable_robust": stable, "stable_robust_rate": share(stable, paired),
                       "stable_robust_dates": len(stable_dates),
                       "stable_robust_cell_coverage": share(stable, total_stable),
                       "stable_robust_date_coverage": share(len(stable_dates), len(stable_total_dates)),
                       "exit_reasons": dict(Counter(r["reason"] for r in records if r["valid_exit"]))}
            for measure in METRICS:
                values = [r[measure] for r in records if r[measure] is not None]
                summary[measure] = (quantiles(values) | {"mean": mean(values)}
                                    if values and measure in ("pnl", "mae", "holding_minutes") else
                                    {"n": len(values), "rate": share(sum(values), len(values))})
            yield summary


def matched_tables(cells, matches, dates):
    blocks = BlockSummary(dates)
    selection = defaultdict(list)
    for r in matches:
        if (r["scope"], r["horizon"], r["mode"]) == ("primary", "30", "calipers"):
            selection[r["hypothesis"], r["side"]].append(r)
    for (hypothesis, boundary), links in sorted(selection.items()):
        for side, spread, scenario in product(SIDES, SPREADS, SCENARIOS):
            for name in METRICS + (ROBUST if scenario == "baseline" else ()):
                support = defaultdict(list)
                for link in links:
                    a, b = (cells[link["day"], link[key], side, spread] for key in ("event_at", "reference_at"))
                    left, right = metric(a, scenario, name), metric(b, scenario, name)
                    if left is not None and right is not None:
                        support[link["day"]].append(left - right)
                res = blocks.evaluate(support)
                if res["sessions"] < 2:
                    res.update(ci_low=None, ci_high=None, p_normal_block=None)
                yield {"hypothesis": hypothesis, "boundary": boundary, "side": side, "spread": spread,
                       "pricing": "paired" if name in ROBUST else scenario, "metric": name,
                       "market_matches": len(links), "paired_outcomes": sum(map(len, support.values())), **res}


def draw_cases(output, market, manifest, keyed, market_index):
    cases = json.loads(artifact(market, manifest, "case-selection.json"))
    all_days = {r["day"]: r["bars"] for r in decode_gzip(artifact(market, manifest, "market-observations.jsonl.gz"))}
    paths = {(p["day"], p["entry"]): p["paths"] for p in
             decode_gzip(artifact(market, manifest, "market-paths.jsonl.gz"))}
    (output / "cases").mkdir()
    details, files = [], []
    for name, case in cases.items():
        if not case:
            details.append({"name": name, "support": "absent"})
            continue
        day, entry = case["day"], case["entry"]
        clock = market_index[day][entry]
        labels = {side: keyed[day, entry, side, "d10w10"] for side in SIDES}
        outcome = paths[day, entry]["30"]
        file = f"cases/{name}.svg"
        render(output / file, name, case, all_days[day], clock["opening"], outcome, labels)
        details.append({"name": name, **case, "observable": clock, "forward_30m": outcome, "archived_policy_d": labels})
        files.append(file)
    write_json(output / "case-details.json", details)
    return ["case-details.json", *files]


def run():
    # This must precede every read of an option artifact, including the replay manifest.
    market, manifest, freeze = frozen_market()
    raw = read_bytes(POLICY_ROOT / "runs" / POLICY_RUN / "replay-manifest.json")
    parent = json.loads(raw)
    dates = manifest["dates"]
    if (digest(raw) != MANIFEST_HASHES["mr006_s01"] or parent["opened_dates"] != dates
            or sorted(parent["dates"]) != dates or parent["run_id"] != POLICY_RUN
            or parent["status"] != "completed" or parent["study"] != "MR006-S01"):
        raise ValueError("Policy D replay lineage differs from the admitted scope")
    folder = POLICY_ROOT / "runs" / POLICY_RUN
    output = new_run()
    state = {"status": "started", "stage": "archived_option_join", "study": STUDY, "run_id": output.name,
             "preregistration": PREREGISTRATION, "market_freeze": freeze, "market_run": market.name,
             "market_manifest_sha256": digest(read_bytes(market / "manifest.json")),
             "source_sha256": fingerprints(CODE), "dates": dates, "policy_run": POLICY_RUN,
             "policy_manifest_sha256": digest(raw)}
    write_json(output / "manifest.json", state)
    print(f"MR013 option-label run {output.name}", flush=True)
    try:
        index = defaultdict(dict)
        for row in decode_gzip(artifact(market, manifest, "market-features.jsonl.gz")):
            day, entry = row["day"], row["entry"]
            if entry in index[day]:
                raise ValueError("duplicate frozen market mark")
            index[day][entry] = row
        if sorted(index) != dates or any(len(rows) != 24 for rows in index.values()):
            raise ValueError("frozen market grid differs from the expected 24 decision marks")
        keyed = {}
        for count, day in enumerate(dates, 1):
            compressed = read_bytes(opened_file(folder, "replay-days", day, ".jsonl.gz"))
            expected = parent["dates"][day]
            if digest(compressed) != expected["sha256"]:
                raise ValueError(f"changed Policy D replay for {day}")
            record, = decode_gzip(compressed)
            if len(record["candidates"]) != expected["candidates"]:
                raise ValueError(f"Policy D replay cell count differs for {day}")
            for (entry, side, spread), cell in exact_join(day, list(index[day].values()), record["candidates"]).items():
                row = index[day][entry]
                cell.update(core=row["core"], states=states(row))
                keyed[day, entry, side, spread] = cell
            if count % 50 == 0 or count == len(dates):
                print(f"Reconciled Policy D on {count}/{len(dates)} dates", flush=True)
        cells = list(keyed.values())
        match_lines = decode_gzip(artifact(market, manifest, "market-matches.jsonl.gz"))
        write_json(output / "policy-d-by-state.json", list(state_tables(cells)))
        write_json(output / "policy-d-matched.json", list(matched_tables(keyed, match_lines, dates)))
        tape(output / "policy-d-exact-cells.jsonl.gz", cells)
        files = ["policy-d-by-state.json", "policy-d-matched.json", "policy-d-exact-cells.jsonl.gz"]
        files.extend(draw_cases(output, market, manifest, keyed, index))
        if state["source_sha256"] != fingerprints(CODE):
            raise ValueError("MR013 option source changed during execution")
        state.update(status="completed", cells=len(cells),
                     complete_or_cells=sum("complete_all" in r["states"] for r in cells),
                     outputs_sha256={name: digest(read_bytes(output / name)) for name in files})
    except BaseException as error:
        state.update(status="failed", error=str(error))
        raise
    finally:
        write_json(output / "manifest.json", state)
    return output


if __name__ == "__main__":
    print(run())
