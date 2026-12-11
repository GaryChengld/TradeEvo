"""IR011-S3-C streaming aggregation: one decision date at a time, bounded memory.

Equivalent to ``s3_census.aggregate_days`` (the accepted in-memory reference) in every scientific output byte, but it never holds more
than one daily result. Per date it loads the daily file, verifies its identity, rebuilds that date's policy inputs from the persisted
normalized records, recomputes all 26 decisions and requires equality with the worker's own, then appends the normalized records, the
access-audit entries and the sealed decision records to temporary files while updating incremental counters and hashes. Only compact
information is retained across dates. Finalization is exclusive and a completion marker is written last, so an interrupted run can
never be mistaken for a sealed census.
"""

from __future__ import annotations

import json
import os
from collections import Counter
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Mapping, Sequence

from .s3_broker import IntegrityError, canonical
from .s3_census import decision_rows
from .s3_normalized import EXACT_Q_DECISION_USE
from .s3_resources import peak_rss_mb
from .s3_runner import (GATES, PREDICTORS, SCHEMA, availability_counts, clock_state, exact_quantile_capability, pairwise_populations)
from .seqdecision_policy import VARIANTS, DayInput, gate_admissible

SEAL_SCHEMA = "IRACS-SEQDECISION-0.1-DECISION-SEAL-1"
OUTPUTS = ("normalized-records.jsonl", "access-audit-log.jsonl", "decision-seal.json")
COMPLETE_MARKER = "census-complete.json"


def _dumps(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


class _Sink:
    """Append-only temporary file with a running SHA-256 and byte count."""

    def __init__(self, path: Path):
        self.path, self.handle, self.hash, self.size = path, open(path, "xb"), sha256(), 0

    def write(self, data: bytes) -> None:
        self.handle.write(data)
        self.hash.update(data)
        self.size += len(data)

    def close(self) -> None:
        self.handle.flush()
        os.fsync(self.handle.fileno())
        self.handle.close()


def _publish(tmp: Path, final: Path) -> None:
    os.link(tmp, final)  # exclusive: fails if the final name exists
    os.unlink(tmp)


def file_meta(path: str | os.PathLike) -> dict[str, Any]:
    """Identity of one daily worker file for the coordinator (compact; the body is not retained)."""
    data = Path(path).read_bytes()
    return {"path": str(path), "file_sha256": sha256(data).hexdigest(), "bytes": len(data)}


def aggregate_stream(day_meta: Sequence[Mapping[str, Any]], calendar: Sequence[str], manifest: Mapping[str, Any],
                     protocol_core_hash: str, registration_hash: str, guards: Mapping[str, Any], expected: Mapping[str, Any],
                     outdir: str | os.PathLike, *, extra_result: Mapping[str, Any] | None = None,
                     extra_files: Sequence[str] = (), fail_after: int | None = None) -> dict[str, Any]:
    calendar = tuple(calendar)
    if [m["day"] for m in day_meta] != list(calendar):
        raise IntegrityError("daily result files do not cover the registered calendar in order")
    out = Path(outdir)
    capability = exact_quantile_capability(manifest)
    sinks = {name: _Sink(out / (name + ".tmp")) for name in OUTPUTS}
    try:
        sinks["decision-seal.json"].write(("{\"calendar\":" + _dumps(list(calendar)) + ",\"phase\":\"DECISIONS_ONLY\",\"protocol_core_hash\":" +
                                           _dumps(protocol_core_hash) + ",\"records\":[").encode("utf-8"))
        taxonomy = {p: Counter() for p in PREDICTORS}
        gate_counts: dict[str, dict] = {}
        variants: dict[str, dict] = {}
        availability = {p: Counter() for p in PREDICTORS}
        flags: dict[tuple[str, str], bool] = {}
        chain, log_hash = sha256(), sha256()
        log_hash.update(b"[")
        n_records = n_log = n_decisions = common = excluded = 0
        rep_totals: Counter = Counter()
        rep_by_day: dict[str, list[str]] = {}
        first_decision = first_log = True
        for index, meta in enumerate(day_meta):
            if fail_after is not None and index >= fail_after:
                raise RuntimeError("simulated interruption")
            day = calendar[index]
            try:
                data = Path(meta["path"]).read_bytes()
            except OSError as exc:
                raise IntegrityError(f"daily result file for {day} is missing or unreadable") from exc
            if sha256(data).hexdigest() != meta["file_sha256"] or len(data) != meta["bytes"]:
                raise IntegrityError(f"daily result file for {day} changed after its worker finished")
            body = json.loads(data)
            del data
            if body.get("day") != day:
                raise IntegrityError(f"daily result file for {day} belongs to another date")
            stored = body["day_sha256"]
            if sha256(canonical({k: v for k, v in body.items() if k != "day_sha256"})).hexdigest() != stored:
                raise IntegrityError(f"daily result {day} does not match its identity")
            geometry = {(g["minute"], g["side"]): g for g in body["geometry"]}
            states = {(r["clock"], r["side"], r["predictor"]): clock_state(r, geometry[(r["clock"], r["side"])], capability[r["predictor"]])
                      for r in body["records"]}
            item = DayInput(day, calendar, states, dict(capability))
            decisions, day_flags, dicts = decision_rows(item)
            if canonical(dicts) != canonical(body["decisions"]):
                raise IntegrityError(f"worker decisions for {day} differ from the aggregator recomputation")
            # counters (same definitions as census_report)
            for (clock, side, predictor), state in item.states.items():
                taxonomy[predictor][state.taxonomy_state or "AVAILABLE"] += 1
                if state.taxonomy_state is None:
                    for gate in GATES:
                        cell = gate_counts.setdefault(f"{predictor}|{gate}|{side}", {"estimated": 0, "admissible": 0})
                        cell["estimated"] += 1
                        cell["admissible"] += int(gate_admissible(state, gate))
            for d in decisions:
                v = variants.setdefault(d.variant_id, {"actions": Counter(), "entry_clock": Counter(), "entry_side": Counter(),
                                                       "conflict_waits": 0, "dates_with_wait": 0, "evolution": Counter(),
                                                       "not_evaluable_reasons": Counter()})
                v["actions"][d.action] += 1
                v["conflict_waits"] += d.conflict_waits
                v["dates_with_wait"] += int(d.conflict_waits > 0)
                if d.action == "ENTER":
                    v["entry_clock"][d.clock] += 1
                    v["entry_side"][d.side] += 1
                if d.action == "NOT_EVALUABLE":
                    v["not_evaluable_reasons"][str(d.reason)] += 1
                for ev in d.evolution:
                    v["evolution"][f"{ev.get('status')}|{ev.get('reason')}"] += 1
            for vid, flag in day_flags.items():
                flags[(day, vid)] = flag
            common += int(all(any(s.causal_available and s.geometry_valid for (_c, _sd, m), s in item.states.items() if m == p)
                              for p in PREDICTORS))
            for p, counts in availability_counts(body["records"]).items():
                availability[p].update(counts)
            # incremental outputs, in the same order as the in-memory reference
            for record in body["records"]:
                sinks["normalized-records.jsonl"].write(canonical(record) + b"\n")  # reference framing: canonical LF plus LF
                chain.update(record["record_sha256"].encode() + b"\n")
                n_records += 1
            for entry in body["access_log"]:
                entry = dict(entry, worker_day=day)
                sinks["access-audit-log.jsonl"].write(canonical(entry) + b"\n")
                log_hash.update((b"" if first_log else b",") + _dumps(entry).encode("utf-8"))
                first_log = False
                n_log += 1
            if sorted(d["variant_id"] for d in dicts) != sorted(v.id for v in VARIANTS):
                raise IntegrityError(f"decision set for {day} is not exactly the registered variants")
            for row in sorted(dicts, key=lambda r: (r["day"], r["variant_id"])):
                sinks["decision-seal.json"].write((b"" if first_decision else b",") + _dumps(row).encode("utf-8"))
                first_decision = False
                n_decisions += 1
            excluded += body["excluded_forecast_rows"]
            rep = body["source_representation"]
            rep_totals.update(rep)
            rep_by_day[day] = sorted({k.split("_")[1] for k in rep if k.startswith(("selected_side", "selected_digest"))})
            del body, states, item, decisions, dicts, geometry
        sinks["decision-seal.json"].write(("],\"registration_hash\":" + _dumps(registration_hash) + ",\"schema\":" + _dumps(SEAL_SCHEMA) + "}\n").encode("utf-8"))
        log_hash.update(b"]\n")
        expected_decisions = len(calendar) * len(VARIANTS)
        if n_decisions != expected_decisions:
            raise IntegrityError("decision seal requires exactly one record per registered variant/date")
        seal_sha = sinks["decision-seal.json"].hash.hexdigest()
        supported = {vid: sum(flag for (_d, v), flag in flags.items() if v == vid) for vid in sorted({v for _d, v in flags})}
        dates = [SimpleNamespace(day=d) for d in calendar]
        result = {
            "schema": SCHEMA, "phase": "OUTCOME_FREE_CENSUS", "tier": expected.get("artifact_tier"),
            "dates": len(calendar), "variants": len(VARIANTS), "predictors": list(PREDICTORS),
            "normalized_record_count": n_records, "normalized_record_chain_sha256": chain.hexdigest(),
            "decision_seal_sha256": seal_sha, "decision_record_count": n_decisions,
            "predictor_taxonomy_counts": {p: dict(sorted(c.items())) for p, c in taxonomy.items()},
            "gate_admissibility": dict(sorted(gate_counts.items())),
            "supported_dates_by_variant": supported, "common_supported_dates_all_predictors": common,
            "variant_reports": {k: {kk: (dict(sorted(vv.items())) if isinstance(vv, Counter) else vv) for kk, vv in v.items()}
                                for k, v in sorted(variants.items())},
            "guard_status_recorded": guards,
            "exact_quantile_decision_use": EXACT_Q_DECISION_USE, "exact_quantile_capability": dict(capability),
            "availability_counts": {p: dict(sorted(c.items())) for p, c in availability.items()},
            "pairwise_populations": pairwise_populations(dates, flags),
            "access_log_sha256": log_hash.hexdigest(), "access_log_entries": n_log,
            "outcome_fields_opened": False, "evaluation_artifacts_opened": False,
            "safe_unsafe_classified": False, "bootstrap_run": False, "scoring_started": False,
        }
        result["tier"] = manifest.get("tier")
        result["architecture"] = "TRUSTED_COORDINATOR_AND_ONE_CONFINED_WORKER_PER_DECISION_DATE"
        result["worker_days"] = len(day_meta)
        result["excluded_forecast_rows_total"] = excluded
        result["source_representation"] = {
            "totals": dict(sorted(rep_totals.items())),
            "dates_side_only": [k for k, v in rep_by_day.items() if v == ["side"]],
            "dates_digest_only": [k for k, v in rep_by_day.items() if v == ["digest"]],
            "dates_mixed": [k for k, v in rep_by_day.items() if len(v) > 1],
            "dates_without_selected_paths": [k for k, v in rep_by_day.items() if not v]}
        result.update(dict(extra_result or {}))
    except BaseException:
        for sink in sinks.values():
            try:
                sink.handle.close()
            except Exception:  # noqa: BLE001
                pass
        raise  # temporary files stay as *.tmp; no final name and no completion marker exist
    for sink in sinks.values():
        sink.close()
    result_bytes = canonical(result)
    result_sink = _Sink(out / "census-result.json.tmp")
    result_sink.write(result_bytes)
    result_sink.close()
    names = {n: sinks[n] for n in OUTPUTS}
    names["census-result.json"] = result_sink
    for name, sink in names.items():
        _publish(sink.path, out / name)
    marker = {"schema": "IRACS-IR011-S3-C-CENSUS-COMPLETE-0.1", "files": {n: {"sha256": s.hash.hexdigest(), "bytes": s.size} for n, s in sorted(names.items())},
              "extra_files": {n: {"sha256": sha256((out / n).read_bytes()).hexdigest()} for n in extra_files},
              "decision_seal_sha256": seal_sha, "normalized_record_count": n_records, "decision_record_count": n_decisions}
    marker_sink = _Sink(out / (COMPLETE_MARKER + ".tmp"))
    marker_sink.write(canonical(marker))
    marker_sink.close()
    _publish(marker_sink.path, out / COMPLETE_MARKER)
    return {"result": result, "decision_seal_sha256": seal_sha, "peak_rss_mb": peak_rss_mb(), "flags": flags,
            "sizes": {n: s.size for n, s in names.items()}}


def verify_seal_file(path: str | os.PathLike, protocol_core_hash: str, registration_hash: str, calendar: Sequence[str], expected_sha256: str) -> None:
    """Streaming check of the sealed decision file: identity, header (calendar, phase, core hash) and trailer (registration hash, schema)."""
    path = Path(path)
    digest = sha256()
    with open(path, "rb") as handle:
        head = handle.read(1 << 16)
        digest.update(head)
        while True:
            chunk = handle.read(1 << 20)
            if not chunk:
                break
            digest.update(chunk)
        size = handle.tell()
        handle.seek(max(0, size - 512))
        tail = handle.read()
    prefix = ("{\"calendar\":" + _dumps(list(calendar)) + ",\"phase\":\"DECISIONS_ONLY\",\"protocol_core_hash\":" + _dumps(protocol_core_hash) + ",\"records\":[").encode("utf-8")
    suffix = ("],\"registration_hash\":" + _dumps(registration_hash) + ",\"schema\":" + _dumps(SEAL_SCHEMA) + "}\n").encode("utf-8")
    if digest.hexdigest() != expected_sha256 or not head.startswith(prefix) or not tail.endswith(suffix):
        raise PermissionError("decision seal bytes, header or identity mismatch")
