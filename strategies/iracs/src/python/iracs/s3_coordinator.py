"""IR011-S3-C trusted chronological staging coordinator.

The coordinator is the only unconfined component. For each decision date, in calendar order, it

1. stages and authenticates (size and SHA-256 against the sealed manifest) that date's forecast, support and geometry
   files and, at their release boundary only, the value file of the PREVIOUS date (and any earlier date not yet staged);
   the value file of the current date or of any later date is never copied, opened or hashed;
2. builds the exact read-grant list for that date (current-date forecast and geometry, support of every date up to and
   including the current one, value files of strictly earlier released dates);
3. launches one fresh, separately confined worker for the date and keeps its sealed daily output.

Landlock cannot be relaxed once applied, so no worker is ever reused or expanded. Staged files are immutable and reused
across later dates (no re-copy, no re-hash). The coordinator never derives a risk value; the aggregator recomputes
decisions from the persisted normalized records and compares them with the workers' own.
"""

from __future__ import annotations

import json
import os
from hashlib import sha256
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from .s3_broker import AccessDenied, IntegrityError, canonical

CAUSAL_KINDS = ("forecast", "support", "geometry")


class Stager:
    """Copy-and-verify of manifest-listed files exactly once, at the boundary the caller declares."""

    def __init__(self, real_base: str | os.PathLike, stage_root: str | os.PathLike, manifest: Mapping[str, Any]):
        self._real, self._stage = Path(real_base), Path(stage_root)
        self._m = manifest
        self._done: dict[tuple[str, str], Path] = {}
        self.log: list[dict[str, Any]] = []
        self.grant_log: list[dict[str, Any]] = []  # per-worker read-grant summary, kept apart from the sealed daily results

    def entries(self, kind: str, day: str) -> list[str]:
        return sorted(rel for rel, e in self._m["inventory"][kind].items() if e.get("day") == day)

    def stage(self, kind: str, rel: str, *, for_decision: str) -> Path:
        key = (kind, rel)
        if key in self._done:
            return self._done[key]
        meta = self._m["inventory"][kind][rel]
        root = (self._m.get("roots") or {}).get(kind, kind)
        src, dst = self._real / root / rel, self._stage / root / rel
        data = src.read_bytes()
        if len(data) != meta["bytes"] or sha256(data).hexdigest() != meta["sha256"]:
            raise IntegrityError(f"staged artifact identity mismatch for {kind}/{meta.get('day')}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(data)
        os.chmod(dst, 0o444)
        self._done[key] = dst
        self.log.append({"seq": len(self.log), "kind": kind, "day": meta["day"], "relative_path": rel, "bytes": meta["bytes"],
                         "sha256": meta["sha256"], "staged_for_decision_date": for_decision})
        return dst


def release_ok(manifest: Mapping[str, Any], day: str, decision: str) -> bool:
    rel = manifest["release_index"].get(day)
    return (rel is not None and rel.get("lineage") == manifest["registered_lineage"] and day < decision
            and rel.get("available_from", "9999-12-31") <= decision)


def run_days(manifest: Mapping[str, Any], stager: Stager, out_root: str | os.PathLike,
             launch: Callable[[str, list[str], Path], Mapping[str, Any]],
             calendar: Sequence[str] | None = None) -> tuple[list[dict], list[dict]]:
    """Process the registered calendar chronologically. ``launch(day, grants, outdir)`` runs ONE fresh confined worker."""
    calendar = tuple(calendar or manifest["calendar"])
    out_root = Path(out_root)
    days: list[dict] = []
    staged_values: set[str] = set()
    for index, day in enumerate(calendar):
        # value files of strictly earlier, released dates only; the current and later dates stay unstaged
        for earlier in calendar[:index]:
            if earlier in staged_values:
                continue
            if not release_ok(manifest, earlier, day):
                raise AccessDenied(f"historical release of {earlier} is not available before the decision on {day}")
            for rel in stager.entries("values", earlier):
                stager.stage("values", rel, for_decision=day)
            staged_values.add(earlier)
        grants: list[str] = []
        for kind in CAUSAL_KINDS:
            span = calendar[:index + 1] if kind == "support" else (day,)
            for d in span:
                rels = stager.entries(kind, d)
                if not rels:
                    raise IntegrityError(f"no {kind} file for {d} in the manifest")
                grants += [str(stager.stage(kind, rel, for_decision=day)) for rel in rels]
        for earlier in calendar[:index]:
            grants += [str(stager.stage("values", rel, for_decision=day)) for rel in stager.entries("values", earlier)]
        if any(e["kind"] == "values" and e["day"] >= day for e in stager.log):
            raise AccessDenied("a current-date or later value file was staged before its release boundary")
        outdir = out_root / f"worker-{day}"
        outdir.mkdir(parents=True, exist_ok=True)
        result = dict(launch(day, sorted(set(grants)), outdir))
        if result.get("day") != day:
            raise IntegrityError("worker result belongs to a different decision date")
        stager.grant_log.append({"day": day, "read_files": len(set(grants)), "grants_sha256": grants_digest(grants),
                                 "value_files": sum(len(stager.entries("values", d)) for d in calendar[:index]), "value_dates": index})
        days.append(result)
    return days, stager.log


def grants_digest(grants: Sequence[str]) -> str:
    return sha256(canonical(sorted(grants))).hexdigest()
