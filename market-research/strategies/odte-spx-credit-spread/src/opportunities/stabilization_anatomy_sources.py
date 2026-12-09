"""MR042 source adapters. Importing this module opens no research inputs."""

from hashlib import sha256
import json

from pattern_discovery.sources import decode_gzip
from pattern_priority_archive import archive, reconcile_frozen_population
from pattern_priority_causal import Mark
from stabilization_anatomy_causal import CASE_RULES, SPEC_SHA256, prepare
from stabilization_anatomy_outcomes import attach, descriptive_tables
from stabilization_anatomy_report import case_charts, path_anatomy, path_row, representative_cases
from stabilization_anatomy_timing import opportunity_bounds, recognition
from stabilization_development_causal import Episode, Observation, Transition

MR041_RECEIPT = "451b336322fc04b03de6f4918dd599400d998084249bb7185355b453db54933b"
MR041_SPEC = "0ba63806cf61745463fe357240fe03d2ce739a5c882aeccb3fece4f81d5373e3"
MR040_RECEIPT = "49ae8bb27279814b0f33c5d6c8ffb4ee98c612a8fb9ce57ec06d868d5542c312"
NEEDED = ("causal-stabilization.jsonl.gz", "fresh-onsets.jsonl.gz", "episodes-and-censoring.jsonl.gz",
          "polarity-transitions.jsonl.gz")


def decode_causal_artifacts(files):
    def observation(row):
        fields = row.copy()
        fields["mark"] = Mark(**fields["mark"])
        polarity = fields.pop("prior_polarity")
        result = Observation(**fields)
        if result.polarity != polarity:
            raise ValueError("frozen polarity disagrees with archived prior move")
        return result

    observations, onsets = (tuple(map(observation, decode_gzip(files[name]))) for name in NEEDED[:2])
    episodes = tuple(Episode(tuple(Mark(**m) for m in r["members"]), r["left_censored"], r["end_reason"],
                             Mark(**r["invalidation"]) if r["invalidation"] else None)
                     for r in decode_gzip(files[NEEDED[2]]))
    transitions = tuple(Transition(Mark(**r["previous"]), Mark(**r["current"]),
                                   r["from_polarity"], r["to_polarity"])
                        for r in decode_gzip(files[NEEDED[3]]))
    return observations, onsets, episodes, transitions


def frozen_mr041(raw_receipt, dates, read):
    if sha256(raw_receipt).hexdigest() != MR041_RECEIPT:
        raise ValueError("MR041 causal receipt differs")
    receipt = json.loads(raw_receipt)
    if receipt["specification_sha256"] != MR041_SPEC or receipt["causal_support"]["sufficient"]:
        raise ValueError("MR041 causal scope or stop differs")
    for run in receipt["runs"]:
        run_id = run["run_id"]
        manifest_bytes = read(run_id, "manifest.json", run["manifest_sha256"])
        manifest = json.loads(manifest_bytes)
        if (sha256(manifest_bytes).hexdigest() != run["manifest_sha256"]
                or manifest["run_id"] != run_id or tuple(manifest["dates"]) != tuple(dates)
                or manifest["stage"] != "historical_causal_only" or manifest["status"] != "completed"
                or manifest["specification_sha256"] != MR041_SPEC
                or manifest["outputs_sha256"] != receipt["outputs_sha256"] or manifest["outcome_files_opened"]):
            raise ValueError("MR041 causal run manifest differs")
        files = {n: read(run_id, n, h) for n, h in receipt["outputs_sha256"].items()}
        if any(sha256(raw).hexdigest() != receipt["outputs_sha256"][n] for n, raw in files.items()):
            raise ValueError("MR041 causal artifact differs")
    return decode_causal_artifacts(files)


def causal_projection(specification, dates, mr040, mr040_receipt, mr041_inputs, grids):
    """Consume already authenticated MR040 and date-local SPX completed-bar records."""
    if sha256(specification).hexdigest() != SPEC_SHA256 or mr040_receipt["freeze_sha256"] != MR040_RECEIPT:
        raise ValueError("MR042 specification or MR040 causal receipt differs")
    return prepare(dates, mr040, *mr041_inputs, grids)


def retrospective(causal, frozen_sha256, load_archive, *, require_historical_census=True):
    """Verify freeze before requesting the separately authenticated archive payloads."""
    if frozen_sha256 != causal.freeze():
        raise ValueError("causal artifact was not frozen at the supplied digest")
    construction, cells, positions, windows, zones, risk, slr_windows = load_archive()
    saved = archive(construction, cells, positions, windows, zones, risk, slr_windows)
    if require_historical_census:
        reconcile_frozen_population(saved, causal.dates)
    joined = attach(causal, frozen_sha256, saved, cells)
    timing = recognition(causal, saved, opportunity_bounds(saved, slr_windows))
    cases = representative_cases(joined)
    return {"frozen_causal_sha256": frozen_sha256, "joined": joined, "timing": timing,
            "description": descriptive_tables(joined, causal.dates), "cases": cases,
            "path_anatomy": path_anatomy(joined), "case_html": case_charts(joined, cases, timing)}


def causal_artifacts(causal):
    return {"frozen_causal_sha256": causal.freeze(), "paths": causal.anchors,
            "path_support": tuple(map(path_row, causal.anchors)), "reconciliation": causal.reconciliation,
            "specification_sha256": SPEC_SHA256, "case_rules": CASE_RULES,
            "calendar": causal.dates, "schedule": causal.schedule, "runs": causal.runs,
            "episodes": causal.episodes, "transitions": causal.transitions}
