"""Run the authenticated MR014 market-only stage and expose its commit gate."""

from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
from uuid import uuid4

from morning.audit import SHARED_RESEARCH
from opening_states import forward_record, partial_range, pattern_states, state_history
from opening_states_cases import chart, select_cases
from opening_states_stats import context_tables, retest_tables, state_tables, summarize, transition_tables
from pattern_discovery.sources import decode_gzip
from phase1.pricing import git
from phase1.reporting import write_json
from post_open.source import RUN_ID, read_bytes
from run_morning import REPO
from run_mr013_market import artifact, digest, frozen_market as parent_market, tape
from underlying_risk.source import file_blob, fingerprints, git_blob

REFERENCE = "543ec8997c7574ccd0c147619c59b7c90b3fb2f2"
PREREG = "e060ce2cdc4d777c93131493a54db07ca924bb70"
STUDY = "MR014-opening-range-market-states"
RELATIVE = "market-research/strategies/odte-spx-credit-spread/studies/" + STUDY
SPEC = RELATIVE + "/specification.md"
FINDINGS = RELATIVE + "/market-findings.md"
RECEIPT = RELATIVE + "/market-freeze.json"
OUTPUT = SHARED_RESEARCH / STUDY
CODE = ("run_mr014_market.py", "opening_states.py", "opening_states_cases.py", "opening_states_stats.py",
        "run_mr013_market.py", "opening_range.py", "opening_range_stats.py", "pattern_discovery/market.py",
        "pattern_discovery/stats.py", "feature_analysis/features.py", "feature_analysis/association.py",
        "market_context/features.py", "underlying_risk/source.py", "underlying_risk/market.py")


def registered():
    if (git(REPO, "symbolic-ref", "--short", "HEAD") != "track-b/initialize-market-research"
            or git(REPO, "merge-base", PREREG, "HEAD") != PREREG):
        raise ValueError("MR014 requires the preregistered Track B branch")
    raw = git_blob(PREREG, SPEC)
    if raw != file_blob(SPEC):
        raise ValueError("MR014 preregistration changed")
    return digest(raw)


def new_run():
    ident = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:10]
    root = OUTPUT / "runs" / ident
    if root.resolve() != root:
        raise ValueError("unexpected MR014 output root")
    root.mkdir(parents=True, exist_ok=False)
    return root


def frozen_market():
    spec = registered()
    commit = git(REPO, "log", "-1", "--format=%H", "--", RECEIPT, FINDINGS)
    if not commit or commit == PREREG or git(REPO, "merge-base", PREREG, commit) != PREREG:
        raise ValueError("commit the MR014 market findings and receipt before opening option outcomes")
    for name in (RECEIPT, FINDINGS):
        if git_blob(commit, name) != file_blob(name):
            raise ValueError("MR014 freeze documents differ from Git")
    receipt = json.loads(git_blob(commit, RECEIPT))
    if receipt["stage"] != "market_only" or not RUN_ID.fullmatch(receipt["run_id"]):
        raise ValueError("invalid market-only receipt")
    root = OUTPUT / "runs" / receipt["run_id"]
    raw = read_bytes(root / "manifest.json")
    manifest = json.loads(raw)
    if (digest(raw) != receipt["manifest_sha256"] or manifest["stage"] != "market_only"
            or manifest["status"] != "completed" or manifest["run_id"] != root.name
            or manifest["preregistration"] != PREREG or manifest["specification_sha256"] != spec
            or manifest["policy_outcome_files_opened"] != [] or manifest["outputs_sha256"] != receipt["outputs_sha256"]):
        raise ValueError("MR014 stage manifest differs from committed receipt")
    for path, expected in manifest["source_sha256"].items():
        if digest(git_blob(commit, path)) != expected or digest(file_blob(path)) != expected:
            raise ValueError(f"market stage source differs: {path}")
    for name in manifest["outputs_sha256"]:
        artifact(root, manifest, name)
    return root, manifest, commit


def admitted_markets():
    root, manifest, commit = parent_market()
    dates = manifest["dates"]
    names = ("market-features.jsonl.gz", "market-paths.jsonl.gz", "market-observations.jsonl.gz", "opening-coverage.json")
    verified = {name: artifact(root, manifest, name) for name in names}
    by_date = defaultdict(list)
    for row in decode_gzip(verified[names[0]]):
        by_date[row["day"]].append(row)
    paths = {(r["day"], r["entry"]): r["paths"] for r in decode_gzip(verified[names[1]])}
    observations = {r["day"]: r["bars"] for r in decode_gzip(verified[names[2]])}
    coverage = {r["day"]: r for r in json.loads(verified[names[3]])}
    if (len(dates) != 148 or (dates[0], dates[-1]) != ("2026-04-01", "2026-11-24")
            or set(dates) != set(by_date) or set(dates) != set(observations) or set(dates) != set(coverage)
            or sum(bool(coverage[d]["opening"]) for d in dates) != 71):
        raise ValueError("the MR013 71/77 coverage changed")
    expected = {(d, r["entry"]) for d, rows in by_date.items() for r in rows}
    if any(len(rows) != 24 for rows in by_date.values()) or set(paths) != expected or len(expected) != 3552:
        raise ValueError("the MR013 24-mark grid or path identity changed")
    parents = {"run": root.name, "freeze_commit": commit, "manifest_sha256": digest(read_bytes(root / "manifest.json")),
               "artifacts": {name: digest(raw) for name, raw in verified.items()}}
    return dates, parents, by_date, paths, observations, coverage


def run():
    spec = registered()
    dates, parents, data, source_paths, observations, opening_dates = admitted_markets()
    root = new_run()
    state = {"status": "started", "stage": "market_only", "study": STUDY, "run_id": root.name, "dates": dates,
             "preregistration": PREREG, "specification_sha256": spec, "parents": parents,
             "source_sha256": fingerprints(CODE), "policy_outcome_files_opened": []}
    write_json(root / "manifest.json", state)
    print(f"MR014 market-only {root.name}", flush=True)
    try:
        all_features, partial_features, episodes, coverage = [], [], [], []
        paths, partial_paths = {}, {}
        for day in dates:
            grid = {r["nominal"]: r for r in observations[day]}
            complete_opening = opening_dates[day]["opening"]
            partial_opening, missing_partial = partial_range(grid)
            rows = data[day]
            complete, finished = state_history(rows, complete_opening)
            partial, _ = state_history(rows, partial_opening, partial=True)
            patterns = pattern_states(grid, rows)
            for f, q, original in zip(complete, partial, rows, strict=True):
                if f["state"] != original["region"] or bool(f["opening"]) != original["opening_complete"]:
                    raise ValueError(f"MR013 state or OR availability changed on {day}/{f['entry']}")
                key = day, f["entry"]
                f["pattern"] = q["pattern"] = patterns[f["entry"]]
                f["population"] = "complete_or" if complete_opening else "incomplete_or"
                q["population"] = "25m_complete_dates" if complete_opening else "25m_incomplete_dates"
                paths[key] = forward_record(f, source_paths[key], grid)
                partial_paths[key] = forward_record(q, source_paths[key], grid, partial=True)
            all_features.extend(complete)
            partial_features.extend(partial)
            episodes.extend(finished)
            coverage.append({"day": day, "complete_opening": complete_opening, "partial_opening": partial_opening,
                             "missing_full_slots": opening_dates[day]["missing_opening"], "missing_partial_slots": missing_partial,
                             "full_states": dict(Counter(r["state"] or "unknown" for r in complete)),
                             "partial_states": dict(Counter(r["state"] or "unknown" for r in partial)),
                             "known_transitions": sum(r["transition"] is not None for r in complete),
                             "gap_jumps": sum(r["gap_jump"] for r in complete)})
        print(f"Authenticated {len(dates)} dates and {len(all_features)} observed decision slots", flush=True)
        selected = [r for r in all_features if r["population"] == "complete_or"]
        tables, hypotheses, match_links = summarize(selected, paths, dates)
        choices = select_cases(selected, paths)
        index = {(r["day"], r["entry"]): r for r in selected}
        counts = {"scheduled_dates": len(dates), "slots": len(all_features), "complete_dates": 71, "incomplete_dates": 77,
                  "state_counts": dict(Counter(r["state"] or "unknown" for r in all_features)),
                  "core_state_counts": dict(Counter(r["state"] or "unknown" for r in all_features if r["core"])),
                  "state_dates": {key: len({r["day"] for r in selected if r["state"] == key}) for key in ("inside", "U", "L")},
                  "known_transitions": dict(Counter(r["transition"] for r in selected if r["transition"])),
                  "observed_episodes": dict(Counter(r["state"] for r in episodes)),
                  "episode_endings": dict(Counter(r["termination"] for r in episodes)),
                  "gaps": sum(r["gap_jump"] for r in selected),
                  "path_coverage": dict(Counter(h for path in paths.values() for h in path))}
        artifacts = {"market-summary.json": counts, "coverage.json": coverage, "primary.json": hypotheses,
                     "comparisons.json": tables, "full-state-risk.json": list(state_tables(selected, paths)),
                     "partial-state-risk.json": {name: list(state_tables([r for r in partial_features if r["population"] == name],
                                                                        partial_paths))
                                                 for name in ("25m_complete_dates", "25m_incomplete_dates")},
                     "transition-risk.json": list(transition_tables(selected, paths)),
                     "market-context.json": list(context_tables(selected)), "retest-risk.json": list(retest_tables(selected, paths)),
                     "case-selection.json": choices}
        tapes = {"state-features.jsonl.gz": all_features, "episode-ends.jsonl.gz": episodes, "matches.jsonl.gz": match_links,
                 "state-forward.jsonl.gz": ({"day": k[0], "entry": k[1], "paths": p} for k, p in paths.items()),
                 "partial-state-features.jsonl.gz": partial_features,
                 "partial-state-forward.jsonl.gz": ({"day": k[0], "entry": k[1], "paths": p} for k, p in partial_paths.items())}
        for name, value in artifacts.items():
            write_json(root / name, value)
        for name, rows in tapes.items():
            tape(root / name, rows)
        (root / "cases").mkdir()
        figs = []
        for name, selected_case in choices.items():
            if selected_case:
                key = selected_case["day"], selected_case["entry"]
                path = f"cases/{name}.svg"
                chart(root / path, name, index[key], observations[key[0]], paths[key]["30"])
                figs.append(path)
        if registered() != spec or fingerprints(CODE) != state["source_sha256"]:
            raise ValueError("MR014 market code or specification changed during execution")
        state.update(status="completed", counts=counts,
                     outputs_sha256={name: digest(read_bytes(root / name)) for name in (*artifacts, *tapes, *figs)})
    except BaseException as error:
        state.update(status="failed", error=str(error))
        raise
    finally:
        write_json(root / "manifest.json", state)
    return root


if __name__ == "__main__":
    print(run())
