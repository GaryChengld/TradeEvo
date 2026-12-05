"""Attach existing Policy D outcomes only after authenticating the MR014 freeze."""

from collections import Counter, defaultdict
from itertools import product
import json
from statistics import mean

from feature_analysis.association import quantiles
from morning.audit import opened_file
from opening_states_stats import PRIMARY, SECONDARY
from pattern_discovery.sources import decode_gzip
from pattern_discovery.stats import chronology
from phase1.reporting import write_json
from post_open.source import read_bytes
from realistic_exit.source import OUTPUT as POLICY_ROOT
from run_mr009 import MANIFEST_HASHES, POLICY_RUN
from run_mr013_market import artifact, digest, tape
from run_mr013_options import SCENARIOS, SPREADS, exact_join, matched_tables, state_tables
from run_mr014_market import PREREG, STUDY, frozen_market, new_run
from underlying_risk.source import fingerprints

CODE = ("run_mr014_options.py", "run_mr013_options.py", "market_context/analysis.py", "realistic_exit/source.py",
        "run_mr009.py", "run_mr014_market.py")


def join_policy(day, points, archived):
    joined = exact_join(day, points, archived)
    for source in archived:
        if source["policy_key"] != "D":
            continue
        cell = joined[source["entry_second"], source["side"], source["spread"]]
        for key in SCENARIOS:
            metric = cell["outcomes"][key]
            metric["entry_credit_points"] = source["clocks"]["0"][key]["credit_points"]
    return joined


def stretch(value):
    return "0–5" if value <= 5 else ">5–10" if value <= 10 else ">10–20" if value <= 20 else ">20"


def state_tags(row):
    state = row["state"]
    if row["population"] != "complete_or":
        return ("incomplete_or",)
    if not state:
        return ("complete_all", "unknown")
    retests = [f"{s}_retest_{e['retest']}" for s, e in row["events"].items() if e.get("retest")]
    tags = ["complete_all", state, f"{state}|age={row['age_bin']}",
            f"{state}|episode={'first' if row['episode'] == 1 else 'later'}",
            f"{state}|consolidation={row['pattern'] if row['pattern'] in ('consolidation', 'missing_history') else 'other'}",
            f"{state}|clock={row['segment']}",
            f"{state}|vix={row['indicators']['vix']['review_band'] or 'unknown'}"]
    if state in ("U", "L"):
        end = "high" if state == "U" else "low"
        displacement = stretch(abs(row["distances"][end]["bp"]))
        tags.append(f"{state}|distance_bp={displacement}")
        tags.append(f"{state}|outside_retest={bool(row['events'].get(state, {}).get('retest') == 'outside')}")
    if row["transition"]:
        tags.append(row["transition"])
    return (*tags, *retests)


def credit_tables(cells):
    grouped = defaultdict(list)
    for cell in cells:
        for scope in ("primary", "core") if cell["core"] else ("primary",):
            for state in cell["states"]:
                for p in SCENARIOS:
                    credit = cell["outcomes"][p]["entry_credit_points"]
                    if credit is not None:
                        grouped[scope, cell["side"], cell["spread"], state, p].append(credit)
    for row in state_tables(cells):
        key = tuple(row[k] for k in ("scope", "side", "spread", "state", "pricing"))
        credits = grouped.get(key, [])
        yield row | {"entry_credit_points": quantiles(credits) | ({"mean": mean(credits)} if credits else {})}


def concentration(cells):
    for spread, price in product(SPREADS, SCENARIOS):
        eligible = [r for r in cells if r["spread"] == spread and r["side"] == "CALL" and "L" in r["states"]]
        dates = defaultdict(list)
        for r in eligible:
            value = r["outcomes"][price]["pnl"]
            if value is not None:
                dates[r["day"]].append(value)
        day_rows = [{"day": d, "candidate_count": len(v), "sum_for_concentration_only": sum(v),
                     "mean_candidate_pnl": mean(v)} for d, v in sorted(dates.items())]
        totals = sorted(((r["sum_for_concentration_only"], r["day"]) for r in day_rows))
        positive = sorted((r for r in totals if r[0] > 0), reverse=True)
        negative = [r for r in totals if r[0] < 0]
        n_total = sum(len(v) for v in dates.values())
        pnl_total = sum(v for v, _ in totals)
        leave_one = [(pnl_total - sum(v)) / (n_total - len(v)) for v in dates.values() if n_total > len(v)]
        yield {"spread": spread, "pricing": price, "scheduled_cells": len(eligible), "assessed_cells": n_total,
               "scheduled_dates": len({r["day"] for r in eligible}), "assessed_dates": len(dates),
               "positive_dates": len(positive), "negative_dates": len(negative),
               "flat_dates": len(dates) - len(positive) - len(negative),
               "candidate_weighted_mean": pnl_total / n_total if n_total else None,
               "equal_date_mean": mean(r["mean_candidate_pnl"] for r in day_rows) if day_rows else None,
               "largest_positive_date_sums": {str(k): sum(v for v, _ in positive[:k]) for k in (1, 3, 5)},
               "largest_negative_date_sums": {str(k): sum(v for v, _ in negative[:k]) for k in (1, 3, 5)},
               "positive_pnl_share_top5": (sum(v for v, _ in positive[:5]) / sum(v for v, _ in positive)) if positive else None,
               "dates_removed_one_at_a_time": quantiles(leave_one) |
               ({"minimum": min(leave_one), "maximum": max(leave_one)} if leave_one else {}),
               "chronology": {p: {"dates": len(v), "cells": sum(r["candidate_count"] for r in v),
                                  "equal_date_mean": mean(r["mean_candidate_pnl"] for r in v)}
                              for p in dict.fromkeys(chronology(d) for d in dates)
                              for v in [[r for r in day_rows if chronology(r["day"]) == p]]},
               "date_rows": day_rows}


def adapted_matches(links):
    for link in links:
        if link["scope"] == "primary" and link["layer"] == "B" and not link["vix_control"]:
            yield {"scope": "primary", "horizon": "30", "mode": "calipers",
                   "hypothesis": link["comparison"], "side": (PRIMARY | SECONDARY)[link["comparison"]][0],
                   "day": link["day"], "event_at": link["entry"], "reference_at": link["ref_entry"]}


def run():
    market, manifest, freeze = frozen_market()
    # Do not read the archive manifest or candidate files before the guard above.
    folder = POLICY_ROOT / "runs" / POLICY_RUN
    raw = read_bytes(folder / "replay-manifest.json")
    parent = json.loads(raw)
    dates = manifest["dates"]
    if (digest(raw) != MANIFEST_HASHES["mr006_s01"] or parent["opened_dates"] != dates
            or sorted(parent["dates"]) != dates or parent["run_id"] != POLICY_RUN
            or parent["status"] != "completed" or parent["study"] != "MR006-S01"):
        raise ValueError("the approved Policy D replay lineage changed")
    output = new_run()
    state = {"stage": "archived_option_join", "study": STUDY, "run_id": output.name, "status": "started",
             "dates": dates, "preregistration": PREREG, "market_freeze": freeze, "market_run": market.name,
             "market_manifest_sha256": digest(read_bytes(market / "manifest.json")),
             "source_sha256": fingerprints(CODE), "policy_run": POLICY_RUN, "policy_manifest_sha256": digest(raw)}
    write_json(output / "manifest.json", state)
    print(f"MR014 archived Policy D join {output.name}", flush=True)
    try:
        market_rows = defaultdict(dict)
        partial = {}
        for r in decode_gzip(artifact(market, manifest, "state-features.jsonl.gz")):
            if r["entry"] in market_rows[r["day"]]:
                raise ValueError("duplicate frozen market mark")
            market_rows[r["day"]][r["entry"]] = r
        for r in decode_gzip(artifact(market, manifest, "partial-state-features.jsonl.gz")):
            key = r["day"], r["entry"]
            if key in partial:
                raise ValueError("duplicate frozen partial mark")
            partial[key] = (r["population"], r["state"])
        if sorted(market_rows) != dates or any(len(rows) != 24 for rows in market_rows.values()) or len(partial) != 3552:
            raise ValueError("frozen market marks differ from the expected grid")
        keyed = {}
        for n, day in enumerate(dates, 1):
            raw_day = read_bytes(opened_file(folder, "replay-days", day, ".jsonl.gz"))
            expected = parent["dates"][day]
            record, = decode_gzip(raw_day)
            if digest(raw_day) != expected["sha256"] or len(record["candidates"]) != expected["candidates"]:
                raise ValueError(f"changed Policy D candidate source on {day}")
            for (entry, side, spread), cell in join_policy(day, list(market_rows[day].values()), record["candidates"]).items():
                observed = market_rows[day][entry]
                cell.update(states=state_tags(observed), core=observed["core"], population=observed["population"],
                            partial_population=partial[day, entry][0], partial_state=partial[day, entry][1])
                keyed[day, entry, side, spread] = cell
            if n % 50 == 0 or n == len(dates):
                print(f"Verified archived candidate identity on {n}/{len(dates)} dates", flush=True)
        cells = list(keyed.values())
        if len(cells) != 21312 or len({r["candidate_id"] for r in cells}) != len(cells):
            raise ValueError("candidate count or identity changed")
        matches = list(adapted_matches(decode_gzip(artifact(market, manifest, "matches.jsonl.gz"))))
        case_selections = json.loads(artifact(market, manifest, "case-selection.json"))
        case_labels = {name: {side: keyed[case["day"], case["entry"], side, "d10w10"] for side in ("PUT", "CALL")}
                       for name, case in case_selections.items() if case is not None}
        partial_tables = {pop: list(credit_tables([dict(r, states=("complete_all", r["partial_state"] or "unknown"))
                                                   for r in cells if r["partial_population"] == pop]))
                          for pop in ("25m_complete_dates", "25m_incomplete_dates")}
        tables = {"policy-d-by-state.json": list(credit_tables(cells)),
                  "policy-d-partial-sensitivity.json": partial_tables,
                  "policy-d-matched.json": list(matched_tables(keyed, matches, dates)),
                  "below-call-concentration.json": list(concentration(cells)),
                  "case-policy-d-outcomes.json": case_labels}
        for name, table in tables.items():
            write_json(output / name, table)
        tape(output / "policy-d-cells.jsonl.gz", cells)
        if fingerprints(CODE) != state["source_sha256"]:
            raise ValueError("MR014 option code changed during execution")
        state.update(status="completed", cells=len(cells), by_population=dict(Counter(r["population"] for r in cells)),
                     outputs_sha256={name: digest(read_bytes(output / name))
                                     for name in (*tables, "policy-d-cells.jsonl.gz")})
    except BaseException as error:
        state.update(status="failed", error=str(error))
        raise
    finally:
        write_json(output / "manifest.json", state)
    return output


if __name__ == "__main__":
    print(run())
