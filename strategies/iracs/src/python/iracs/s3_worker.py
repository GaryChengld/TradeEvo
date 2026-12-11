"""IR011-S3-C per-date worker core. Imports everything first, then confines itself, then derives one date.

``confine`` is the repository's Landlock and seccomp restriction (``iracs.sandbox.restrict``). It cannot be relaxed after
it is applied, so a worker serves exactly one decision date and exits.
"""

from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from .s3_broker import Broker, canonical
from .s3_census import process_day
from .s3_resources import peak_rss_mb
from .s3_runner import exact_quantile_capability

CENSUS_GRANTS = frozenset({"FORECAST_SUPPORT", "GEOMETRY", "RELEASED_HISTORICAL_PATH_VALUES"})


def run_worker(manifest_path: str, stage_root: str, grants: Sequence[str], out_dir: str, day: str,
               binding: Mapping[str, str], confine: Callable[[Sequence[str], str], None] | None,
               task: Callable[..., Any] | None = None) -> dict[str, Any]:
    """Returns the compact daily-file metadata (path, sha256, bytes); the sealed body stays on disk."""
    manifest = json.loads(Path(manifest_path).read_bytes())  # read BEFORE confinement
    capability = exact_quantile_capability(manifest)
    calendar = tuple(manifest["calendar"])
    if confine is not None:
        confine(list(grants), out_dir)
    broker = Broker(stage_root, manifest, CENSUS_GRANTS)
    result = (task or process_day)(broker, day, calendar, binding, capability)
    target = Path(out_dir, f"day-{day}.json")
    data = canonical(result)
    target.write_bytes(data)
    del result
    Path(out_dir, "worker-metrics.json").write_bytes(canonical({"day": day, "peak_rss_mb": peak_rss_mb()}))  # operational only
    return {"day": day, "path": str(target), "file_sha256": sha256(data).hexdigest(), "bytes": len(data)}  # compact: the daily body is read back by the streaming aggregator
