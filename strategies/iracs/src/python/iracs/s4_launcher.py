"""IR011-S4 production launcher: the one receipt-gated path to historical scoring (Repair 001 for Audit 001 A01, A03, A04, A06, A08).

Scientific scoring authorization is WITHHELD. ``SCORING_EXECUTION_ENABLED`` is ``False`` and no owner scoring authorization record exists, so a
PRODUCTION launch always stops at the receipt gate, before any value file is opened. What runs today:

  * ``dry_launch`` (PRODUCTION or DECOY): every outcome-free authentication step on the real or decoy roots, then a stop before the first
    value read. It never calls the value reader (``value_reads()`` stays 0).
  * ``launch`` in DECOY mode: the same code path end to end on invented decoy roots only (tests). A decoy launch is never historical, its
    result says ``DECOY_INVENTED_NOT_HISTORICAL`` and its receipt class is accepted by no production check.

Order of a launch (each step stops the run on failure; nothing below step 7 runs before step 6 passes):
  1. run-id reservation: create-only; a reused id (completed, failed, interrupted or reserved) is refused (A06).
  2. trusted expectations: derived by the launcher from fixed repository paths, code-pinned sealed identities and recomputation (core,
     registration, calendar, 83-stream registry). Never from the receipt or the caller (A03).
  3. receipt: class, schema, canonical identity, owner authorization record, run id, grants, field scope and every binding against the
     trusted expectations; PRODUCTION additionally needs ``SCORING_EXECUTION_ENABLED`` and the S3 scoring-class validator (A01).
  4. decision inputs: RUN-006 inventory, seal, census result and all worker files authenticated by hash and length before parsing; the
     record chain recomputed; day inputs rebuilt from the authenticated bytes (A03).
  5. value manifest: exact equality with the sealed inventory, ordered calendar, containment (no traversal, link or reparse point) and
     on-disk length by ``lstat``; no value byte is read (A04).
  6. guard projection: the sealed D02 projection authenticated by hash, exact 3 x 8 keys and the owner-accepted statuses (A08).
  7. values: each file read once, length and SHA-256 checked before parsing, strict JSON, the producer row contract
     (``s4_outcome_adapter.validate_value_rows``) and grid completeness. Any failure is an integrity failure that stops the run; it is
     never turned into UNKNOWN (A04).
  8. evaluation: the shared evaluator with the registered registry, the decision equality gate before the first outcome lookup, gate
     horizons as the only label input and UNTIL_1545 as a separate diagnostic input (A03, A07).
  9. publication: private staging, separate-process pinned independent verification with every check, then an authenticated completion
     seal; a failure keeps its evidence without a seal (A06).

Python has no unforgeable capability objects. The boundary is that no public function mints a launch context except ``launch`` after
steps 1-3, the evaluator accepts ``historical=True`` only with a PRODUCTION context, and real values can be read only after steps 1-6.
"""
from __future__ import annotations

import hmac
import json
import os
import re
import secrets
import stat
import subprocess
import sys
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Any, Callable, Mapping

from .s3_broker import canonical
from .s3_receipts import SCORING, ReceiptError, receipt_identity
from .s4_outcome_adapter import OutcomeContractError, split_day, validate_value_rows

IR = Path(__file__).resolve().parents[3]          # strategies/iracs
REPO = IR.parents[1]
MODES = ("PRODUCTION", "DECOY")
SCORING_EXECUTION_ENABLED = False                  # changes only through a separate owner-authorized change
RECEIPT_SCHEMA = "IRACS-IR011-S4-SCORING-RECEIPT-1"
RECEIPT_CLASS = {"PRODUCTION": SCORING, "DECOY": "DECOY_SCORING_RECEIPT_TEST_ONLY"}
DATA_TIER = {"PRODUCTION": "EXPLORATORY_HISTORICAL", "DECOY": "DECOY_INVENTED_NOT_HISTORICAL"}
VERIFIER_PROFILE = {"PRODUCTION": "EXPLORATORY", "DECOY": "DECOY"}
RESULT_SCHEMA = "IRACS-SEQDECISION-0.1-HISTORICAL-RESULT-1"
STREAM_TIER = "EXPLORATORY"
RUN_ID = re.compile(r"S4-RUN-\d{3}")
GRANTS = ("OUTCOME_VALUE_READ_FOR_THE_REGISTERED_S4_SCORING_RUN",)
FIELD_SCOPE = {
    "rows": "FULL_GRID_24_CLOCKS_X_2_SIDES_ON_EVERY_REGISTERED_DATE",
    "rows_reason": "entered decisions, forced-side SCMP11 runs and the registered full-grid NON-EXECUTABLE hindsight diagnostic (SD-HIND-1/2)",
    "gate_horizons": ["H15", "H30", "H60", "H120"],
    "gate_fields_used": ["state", "observedMae", "mae"],
    "diagnostic_only_horizons": ["UNTIL_1545"],
    "diagnostic_fields_used": ["state"],
    "integrity_fields_checked_not_reported": ["end", "missing", "expected", "valid", "bp", "timeToMae", "joint", "source", "anchor"],
    "until_1545_rule": "never a gate, label or verdict input",
}
BINDING_KEYS = (
    "protocol_core_hash", "registration_hash", "amendment_id", "method_id", "calendar_hash", "calendar_dates", "stream_registry_hash",
    "census_decision_seal_sha256", "normalized_record_chain_sha256", "normalized_record_count", "decision_record_count",
    "census_receipt_identity_sha256", "run006_inventory_sha256", "value_inventory_sha256", "value_contract", "guard_projection_sha256",
    "g1_receipt_identity_sha256", "config_sha256", "verifier_sha256", "reference_resampler_sha256", "implementation_commit",
    "traceability_matrix_sha256", "preflight_sha256", "scoring_manifest_sha256", "owner_authorization_record_sha256",
)
# Sealed upstream identities (code constants, bound through the implementation commit). The launcher authenticates bytes against these.
PRODUCTION_PINS = {
    "protocol_core_hash": "aa0a236aeda22070db5df548eb9ad00e55330cfd27aa9e1387efdd381beda200",
    "registration_hash": "28e8ac9b7c819c2a23b3b8a97432b2283edb6dbad6aa2d944481c16e0baa9e0b",
    "amendment_id": "IRACS-SEQDECISION-0.1-A001",
    "method_id": "IRACS-JDMB-1",
    "calendar_hash": "c9663ba89908304fee6288cc2c06011cbfe41a529431667e3677b5cd6c2dda3f",
    "calendar_dates": 148,
    "stream_registry_hash": "31aab49cef24522fc9896dc7840b031596cc09e8886097c2db6f111fc8b4e150",
    "census_decision_seal_sha256": "da0df322c4c259c5da568eeba74325fefd5a8e5e75869497061b95d8530c5154",
    "normalized_record_chain_sha256": "ba148810b0da6cec27b0555d7b258be05085b2769eeacdbd74439b13eb8313f0",
    "normalized_record_count": 21312,
    "decision_record_count": 3848,
    "census_receipt_identity_sha256": "6591709bf0177e5ff66b151badddd5bba1e64c90b5e4d61a0af228e9668cb724",
    "run006_inventory_sha256": "0820f12c2f9a8fd38485723940a61ab8975b31e0d99000e359ce4089ba2f87f0",
    "value_inventory_sha256": "298e98aae0edf156690553039ae52cc0cbecff3bff4906a936e40bc3c4d8c98b",
    "value_contract": "IRACS-DATA-0.2",
    "guard_projection_sha256": "654e9fb7706a7b53ed83ffe03693c85335e52e45f6d6a49efa5243b484c3d0a1",
    "g1_receipt_identity_sha256": "0130dd54a038bb05b61c7063faff0acd4abd9c8c437ccf8e163f0c0c7efa5dde",
}
PINNED_KEYS = tuple(PRODUCTION_PINS)
# Fixed repository locations (relative to strategies/iracs). The launcher never takes these from a caller.
REPO_PATHS = {
    "config": "config/ir011-seqdecision-s4-exploratory.json",
    "registry": "research/IR011-S4-readiness/stream-registry-exploratory-148.json",
    "census_manifest": "research/IR011-S3-historical-support-census/s3-c-historical-census/census-manifest.json",
    "guard_projection": "research/IR011-S3-historical-support-census/s3-b2-structural-inspection/d02-guard-status-projection.json",
    "g1_receipt": "research/IR011-S4-readiness/g1-outcome-structural/r2/g1-structural-receipt.json",
    "verifier": "tests/verify_ir011_synthetic_result.py",
    "reference_resampler": "tests/reference_jdmb.py",
    "traceability_matrix": "research/IR011-S4-readiness/repair-001/final/amended-core-traceability-matrix.json",
    "preflight": "research/IR011-S4-readiness/repair-001/final/dry-launch-preflight-production.json",
    "scoring_manifest": "research/IR011-S4-readiness/repair-001/final/scoring-artifact-manifest-repair-001-unauthorized.json",
    "owner_authorization": "research/IR011-S4-readiness/scoring-authorization/owner-scoring-authorization.md",
}
DECOY_MARKER = "DECOY-ROOT-INVENTED-DATA-ONLY"
GUARD_MODELS = ("R0", "REF", "REF-ALL")
GUARD_CELLS = tuple(f"{side}_H{h}" for side in ("PCS", "CCS") for h in (15, 30, 60, 120))
GUARD_ACCEPTED = {"R0": "ADEQUATE", "REF": "ADEQUATE", "REF-ALL": "NOT_RECORDED"}   # owner-accepted sealed D02 projection
GUARD_SOURCE_PATH = "conditions.PRIMARY_1.00.comparisons.C1.six_clock.calibration.<model>.90"
D02_MANIFEST_SHA256 = "559d1fe18e1324f586b71607ac1f161729f9b8fe1ff72ce6dc29ead75b400b79"
_SAFE_PART = re.compile(r"[A-Za-z0-9._-]+")
_ISO_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
_REPARSE_POINT = 0x400
_SECRET = secrets.token_bytes(32)
_VALUE_READS = [0]


class LaunchError(RuntimeError):
    """The launch stopped. ``stage`` names the step; nothing after it ran."""

    def __init__(self, stage: str, message: str):
        super().__init__(f"{stage}: {message}")
        self.stage = stage


class IntegrityFailure(LaunchError):
    """An authenticated input is missing, changed, malformed or inconsistent. Never a legitimate UNKNOWN outcome."""


def value_reads() -> int:
    """How many value files this process has opened through the launcher (tests and dry launches assert 0)."""
    return _VALUE_READS[0]


def _sha(data: bytes) -> str:
    return sha256(data).hexdigest()


# ---------------------------------------------------------------------------------------------------------------- launch context
@dataclass(frozen=True)
class LaunchContext:
    mode: str
    run_id: str
    receipt_identity_sha256: str
    trusted_sha256: str
    tag: str


def _context_tag(mode: str, run_id: str, receipt_id: str, trusted_sha: str) -> str:
    return hmac.new(_SECRET, f"{mode}|{run_id}|{receipt_id}|{trusted_sha}".encode(), "sha256").hexdigest()


def _mint(mode: str, run_id: str, receipt_id: str, trusted: Mapping[str, Any]) -> LaunchContext:
    trusted_sha = _sha(canonical(dict(trusted)))
    return LaunchContext(mode, run_id, receipt_id, trusted_sha, _context_tag(mode, run_id, receipt_id, trusted_sha))


def require_launch_context(ctx: Any, mode: str) -> LaunchContext:
    """The evaluator's authority check: a context minted by this module after the receipt gate, for the expected mode."""
    if not isinstance(ctx, LaunchContext) or ctx.mode != mode or not hmac.compare_digest(
            ctx.tag, _context_tag(ctx.mode, ctx.run_id, ctx.receipt_identity_sha256, ctx.trusted_sha256)):
        raise ReceiptError(f"historical evaluation requires a {mode} launch context minted by the receipt-gated launcher")
    return ctx


# ---------------------------------------------------------------------------------------------------------------- contained file access
def _contained(root: Path, rel: str) -> tuple[Path, os.stat_result]:
    """Resolve ``rel`` strictly below ``root``: plain relative parts, no traversal, no symbolic link or reparse point anywhere."""
    if (type(rel) is not str or not rel or rel.startswith("/") or "\\" in rel or ":" in rel
            or any(part in ("", ".", "..") or not _SAFE_PART.fullmatch(part) for part in rel.split("/"))):
        raise IntegrityFailure("containment", f"path is not a plain relative path: {rel!r}")
    path = Path(root)
    for node in (path, *(path / "/".join(rel.split("/")[:i + 1]) for i in range(len(rel.split("/"))))):
        try:
            st = os.lstat(node)
        except FileNotFoundError:
            raise IntegrityFailure("containment", f"missing: {rel}") from None
        if stat.S_ISLNK(st.st_mode) or getattr(st, "st_file_attributes", 0) & _REPARSE_POINT:
            raise IntegrityFailure("containment", f"link or reparse point on the path of {rel}")
    if not stat.S_ISREG(st.st_mode):
        raise IntegrityFailure("containment", f"not a regular file: {rel}")
    return path / rel, st


def _read_authenticated(root: Path, rel: str, sha256_hex: str | None = None, length: int | None = None) -> bytes:
    path, st = _contained(root, rel)
    if length is not None and st.st_size != length:
        raise IntegrityFailure("length", f"{rel} has {st.st_size} bytes, expected {length}")
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags)
    try:
        chunks = []
        while chunk := os.read(fd, 1 << 20):
            chunks.append(chunk)
    finally:
        os.close(fd)
    data = b"".join(chunks)
    if (length is not None and len(data) != length) or (sha256_hex is not None and _sha(data) != sha256_hex):
        raise IntegrityFailure("hash", f"{rel} does not have its authenticated identity")
    return data


def _strict_json(data: bytes) -> Any:
    def refuse(value):
        raise IntegrityFailure("json", f"non-exact JSON number {value!r}")
    return json.loads(data.decode("utf-8"), parse_float=refuse, parse_constant=refuse)


# ---------------------------------------------------------------------------------------------------------------- 2. trusted expectations
@dataclass(frozen=True)
class Roots:
    """Where the sealed artifacts live. Contents are authenticated against the trusted identities, so a root only says where to look."""
    run006: Path
    values: Path
    runs: Path
    decoy: Path | None = None


def _repo_file(rel: str) -> Path:
    return IR / rel


def _git(*args: str) -> str:
    out = subprocess.run(["git", "-C", str(IR), *args], capture_output=True, text=True, check=False)
    if out.returncode:
        raise LaunchError("git", (out.stderr or out.stdout).strip()[:200])
    return out.stdout.strip()


def implementation_identity(mode: str) -> str:
    """The commit whose src/, tools/, tests/ and config/ the launcher is running. PRODUCTION requires them unmodified in the working tree."""
    head = _git("rev-parse", "HEAD")
    if mode == "PRODUCTION" and _git("status", "--porcelain", "--", "src", "tools", "tests", "config"):
        raise LaunchError("git", "implementation paths have uncommitted changes")
    return head


def _implementation_matches(bound: str, mode: str) -> bool:
    """The bound commit is an ancestor of HEAD and the implementation paths are unchanged since it (later commits may add documents)."""
    if not re.fullmatch(r"[0-9a-f]{40}", str(bound)):
        return False
    implementation_identity(mode)
    ancestor = subprocess.run(["git", "-C", str(IR), "merge-base", "--is-ancestor", bound, "HEAD"], capture_output=True).returncode == 0
    same = subprocess.run(["git", "-C", str(IR), "diff", "--quiet", bound, "HEAD", "--", "src", "tools", "tests", "config"],
                          capture_output=True).returncode == 0
    return ancestor and same


def _decoy_spec(roots: Roots) -> dict[str, Any]:
    if roots.decoy is None or not (roots.decoy / DECOY_MARKER).is_file():
        raise LaunchError("decoy", "a DECOY launch needs a decoy root carrying the decoy marker")
    base = roots.decoy.resolve()
    for root in (roots.run006, roots.values, roots.runs):
        if base not in Path(root).resolve().parents:
            raise LaunchError("decoy", "every DECOY root must lie inside the decoy root")
    spec = json.loads((roots.decoy / "decoy-trust.json").read_bytes())
    for key in ("calendar_hash", "census_decision_seal_sha256", "value_inventory_sha256", "run006_inventory_sha256"):
        if spec["pins"][key] == PRODUCTION_PINS[key]:
            raise LaunchError("decoy", f"decoy pin {key} equals the production identity")
    return spec


def derive_trusted(mode: str, roots: Roots) -> dict[str, Any]:
    """Every expected identity, from pinned constants, fixed repository files and recomputation. Opens no value file."""
    from .seqdecision_engine import build_stream_registry
    from .seqdecision_protocol import canonical_json_bytes, load_and_validate_amendment_001
    from .seqdecision_resampler import calendar_hash
    if mode not in MODES:
        raise LaunchError("mode", "unknown launch mode")
    files = dict(REPO_PATHS)
    if mode == "PRODUCTION":
        pins = dict(PRODUCTION_PINS)
        locate = _repo_file
    else:
        spec = _decoy_spec(roots)
        pins = {**PRODUCTION_PINS, **spec["pins"]}
        files.update(spec["files"])               # decoy registry, census manifest, projection, manifest, authorization
        locate = lambda rel: (roots.decoy / rel) if rel in spec["files"].values() else _repo_file(rel)  # noqa: E731
    registration = load_and_validate_amendment_001(REPO)
    trusted: dict[str, Any] = {k: pins[k] for k in PINNED_KEYS}
    if registration["protocol_core_hash"] != PRODUCTION_PINS["protocol_core_hash"] or \
            _sha(canonical_json_bytes(registration)) != PRODUCTION_PINS["registration_hash"]:
        raise LaunchError("trusted", "Amendment 001 core or registration identity differs from the pinned identity")
    census_manifest = json.loads(locate(files["census_manifest"]).read_bytes())
    calendar = tuple(census_manifest["calendar"])
    if calendar_hash(calendar) != pins["calendar_hash"] or len(calendar) != pins["calendar_dates"]:
        raise LaunchError("trusted", "registered calendar differs from the pinned calendar identity")
    registry = json.loads(locate(files["registry"]).read_bytes())
    if _sha(canonical(registry)) != pins["stream_registry_hash"]:
        raise LaunchError("trusted", "registered stream registry differs from its pinned identity")
    if registry["streams"] != build_stream_registry(pins["protocol_core_hash"], calendar, STREAM_TIER):
        raise LaunchError("trusted", "registered stream registry differs from its recomputation")
    inventory = value_inventory(census_manifest, calendar)
    if _sha(canonical(inventory)) != pins["value_inventory_sha256"]:
        raise LaunchError("trusted", "sealed value inventory differs from its pinned identity")
    if mode == "DECOY":
        real = json.loads(_repo_file(REPO_PATHS["census_manifest"]).read_bytes())["inventory"]["values"]
        if {e["sha256"] for e in inventory} & {v["sha256"] for v in real.values()}:
            raise LaunchError("decoy", "a decoy inventory lists a real value file")
    for key in ("config", "verifier", "reference_resampler", "traceability_matrix", "preflight", "scoring_manifest", "guard_projection",
                "owner_authorization"):
        path = locate(files[key])
        trusted_key = {"config": "config_sha256", "verifier": "verifier_sha256", "reference_resampler": "reference_resampler_sha256",
                       "traceability_matrix": "traceability_matrix_sha256", "preflight": "preflight_sha256",
                       "scoring_manifest": "scoring_manifest_sha256", "guard_projection": "guard_projection_sha256",
                       "owner_authorization": "owner_authorization_record_sha256"}[key]
        digest = _sha(path.read_bytes()) if path.is_file() else "ABSENT"
        if key == "guard_projection" and digest != pins["guard_projection_sha256"]:
            raise LaunchError("trusted", "guard projection differs from its pinned identity")
        trusted[trusted_key] = digest
    g1 = json.loads(_repo_file(REPO_PATHS["g1_receipt"]).read_bytes())
    if g1.get("receipt_identity_sha256") != PRODUCTION_PINS["g1_receipt_identity_sha256"]:
        raise LaunchError("trusted", "G1 receipt identity differs from its pinned identity")
    trusted["implementation_commit"] = implementation_identity(mode)
    trusted["_calendar"] = list(calendar)
    trusted["_files"] = {k: str(v) for k, v in files.items()}
    trusted["_mode"] = mode
    return trusted


def value_inventory(census_manifest: Mapping[str, Any], calendar: tuple[str, ...]) -> list[dict[str, Any]]:
    """The sealed value-record inventory in calendar order, in the scoring-manifest entry form."""
    entries = [{"path": rel, "day": e["day"], "sha256": e["sha256"], "length_bytes": e["bytes"], "role": "VALUE_RECORDS"}
               for rel, e in census_manifest["inventory"]["values"].items() if e["role"] == "records"]
    entries.sort(key=lambda e: e["day"])
    if [e["day"] for e in entries] != list(calendar):
        raise LaunchError("trusted", "sealed value inventory is not exactly one file per registered date")
    return entries


def public_trusted(trusted: Mapping[str, Any]) -> dict[str, Any]:
    return {k: trusted[k] for k in BINDING_KEYS}


# ---------------------------------------------------------------------------------------------------------------- 3. receipt
def authenticate_receipt(mode: str, receipt: Mapping[str, Any], trusted: Mapping[str, Any], run_id: str) -> LaunchContext:
    """Validate a scoring receipt against the trusted expectations; mint the launch context only if everything holds."""
    if receipt.get("class") != RECEIPT_CLASS[mode]:
        raise ReceiptError(f"receipt class is not {RECEIPT_CLASS[mode]}")
    if receipt.get("schema") != RECEIPT_SCHEMA:
        raise ReceiptError("receipt schema differs")
    if receipt.get("receipt_identity_sha256") != receipt_identity(receipt):
        raise ReceiptError("receipt identity does not recompute")
    if receipt.get("status") != "AUTHORIZED":
        raise ReceiptError("receipt is not authorized")
    auth = receipt.get("authorization") or {}
    if (auth.get("authorized") is not True or auth.get("role") != "PROJECT_OWNER"
            or auth.get("approval") != "EXPLICIT_OWNER_WRITTEN_APPROVAL"
            or trusted["owner_authorization_record_sha256"] == "ABSENT"
            or auth.get("authorization_record_sha256") != trusted["owner_authorization_record_sha256"]):
        raise ReceiptError("receipt carries no registered owner scoring authorization")
    if receipt.get("run_id") != run_id or not RUN_ID.fullmatch(str(run_id)):
        raise ReceiptError("receipt names another run")
    if list(receipt.get("grants", [])) != list(GRANTS) or receipt.get("field_scope") != FIELD_SCOPE:
        raise ReceiptError("receipt grants or field scope differ from the registered scoring scope")
    bindings = receipt.get("bindings") or {}
    if set(bindings) != set(BINDING_KEYS):
        raise ReceiptError("receipt binding set differs")
    for key in BINDING_KEYS:
        if key == "implementation_commit":
            if not _implementation_matches(bindings[key], mode):
                raise ReceiptError("receipt implementation commit is not the running implementation")
        elif bindings[key] != trusted[key]:
            raise ReceiptError(f"receipt binding {key} differs from the trusted expectation")
    if mode == "PRODUCTION":
        if not SCORING_EXECUTION_ENABLED:
            raise ReceiptError("scientific scoring execution is not enabled in this repository state")
        from .s4_receipts import require_scoring_authority
        require_scoring_authority(receipt, trusted)   # the S3 scoring-class validator: refuses in this repository state
    return _mint(mode, run_id, receipt["receipt_identity_sha256"], trusted)


# ---------------------------------------------------------------------------------------------------------------- 1. run reservation
def _reservation_conflicts(runs: Path, run_id: str) -> list[str]:
    names = (run_id, f"{run_id}.FAILED", f".staging-{run_id}", f".reserved-{run_id}")
    return [n for n in names if os.path.lexists(runs / n)]


def reserve_run(runs: Path, run_id: str) -> Path:
    """Create-only reservation. A run id is used once: completed, failed, interrupted or reserved ids are all refused."""
    if not RUN_ID.fullmatch(str(run_id)):
        raise LaunchError("run_id", "run id is not S4-RUN-nnn")
    runs.mkdir(parents=True, exist_ok=True)
    conflicts = _reservation_conflicts(runs, run_id)
    if conflicts:
        raise LaunchError("run_id", f"run id already used: {conflicts}")
    marker = runs / f".reserved-{run_id}"
    fd = os.open(marker, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0))
    try:
        os.write(fd, canonical({"run_id": run_id, "reserved": True}))
        os.fsync(fd)
    finally:
        os.close(fd)
    return marker


# ---------------------------------------------------------------------------------------------------------------- 4. decision inputs
def authenticate_decision_inputs(trusted: Mapping[str, Any], run006: Path) -> dict[str, Any]:
    """Authenticated RUN-006 bytes: inventory, seal, census result and every worker file. Returns rebuilt day inputs and sealed records."""
    from .s4_runner import rebuild_day_inputs
    inv_raw = _read_authenticated(run006, "inventory.sha256", trusted["run006_inventory_sha256"])
    listed = {}
    for line in inv_raw.decode("ascii").splitlines():
        digest, name = line.split(" *./", 1)
        listed[name] = digest
    seal_raw = _read_authenticated(run006, "decision-seal.json", trusted["census_decision_seal_sha256"])
    if listed.get("decision-seal.json") != trusted["census_decision_seal_sha256"]:
        raise IntegrityFailure("run006", "inventory does not list the pinned decision seal")
    seal = _strict_json(seal_raw)
    result = _strict_json(_read_authenticated(run006, "census-result.json", listed.get("census-result.json", "MISSING")))
    if (result.get("decision_seal_sha256") != trusted["census_decision_seal_sha256"]
            or result.get("census_receipt_identity_sha256") != trusted["census_receipt_identity_sha256"]
            or result.get("normalized_record_chain_sha256") != trusted["normalized_record_chain_sha256"]):
        raise IntegrityFailure("run006", "census result identities differ from the trusted identities")
    calendar = tuple(seal["calendar"])
    if list(calendar) != trusted["_calendar"] or any(not _ISO_DAY.fullmatch(d) for d in calendar):
        raise IntegrityFailure("run006", "sealed calendar differs from the registered ordered calendar")
    chain, count, bodies = sha256(), 0, []
    for day in calendar:
        rel = f"workers/worker-{day}/day-{day}.json"
        body = _strict_json(_read_authenticated(run006, rel, listed.get(rel, "MISSING")))
        if _sha(canonical({k: v for k, v in body.items() if k != "day_sha256"})) != body.get("day_sha256") or body.get("day") != day:
            raise IntegrityFailure("run006", f"worker body for {day} does not match its identity")
        for record in body["records"]:
            chain.update(record["record_sha256"].encode() + b"\n")
            count += 1
        bodies.append(body)
    if chain.hexdigest() != trusted["normalized_record_chain_sha256"] or count != trusted["normalized_record_count"]:
        raise IntegrityFailure("run006", "normalized record chain differs from the pinned chain")
    records = sorted(seal["records"], key=lambda r: (r["day"], r["variant_id"]))
    if len(records) != trusted["decision_record_count"]:
        raise IntegrityFailure("run006", "sealed decision record count differs")
    data = rebuild_day_inputs(bodies, calendar, result["exact_quantile_capability"])
    return {"data": data, "calendar": calendar, "sealed_records": records, "seal_raw_sha256": _sha(seal_raw),
            "capability": result["exact_quantile_capability"], "worker_files": len(bodies), "records_in_chain": count}


def decision_gate(sealed_records: list[Mapping[str, Any]], calendar: tuple[str, ...]) -> Callable[[Mapping[str, Any]], None]:
    """Equality gate between the decisions the evaluator sealed and the authenticated RUN-006 records (identity translation:
    both are ``decision_record_dict`` outputs with the outcome-free support flag)."""
    expected = canonical(list(sealed_records))

    def gate(bundle: Mapping[str, Any]) -> None:
        body = bundle["body"]
        if tuple(body["calendar"]) != tuple(calendar) or canonical(body["records"]) != expected:
            raise IntegrityFailure("decision_gate", "evaluated decisions differ from the authenticated sealed decisions")
    return gate


# ---------------------------------------------------------------------------------------------------------------- 5. value manifest
def authenticate_value_manifest(trusted: Mapping[str, Any], values: Path) -> list[dict[str, Any]]:
    """Manifest entries equal to the sealed inventory, in calendar order; each path contained and of the inventoried length. No read."""
    manifest = _strict_json(_manifest_bytes(trusted))
    entries = manifest["outcome_inputs"]["files"]
    expected = _expected_inventory(trusted)
    if entries != expected:
        raise IntegrityFailure("manifest", "scoring manifest entries differ from the sealed value inventory")
    for entry in entries:
        if not _ISO_DAY.fullmatch(entry["day"]) or f"/{entry['day']}/" not in f"/{entry['path']}":
            raise IntegrityFailure("manifest", f"entry date is not the date of its path: {entry['path']}")
        _path, st = _contained(values, entry["path"])
        if st.st_size != entry["length_bytes"]:
            raise IntegrityFailure("length", f"{entry['path']} has {st.st_size} bytes on disk, inventoried {entry['length_bytes']}")
    return entries


def _manifest_bytes(trusted: Mapping[str, Any]) -> bytes:
    path = _locate_trusted(trusted, "scoring_manifest")
    data = path.read_bytes()
    if _sha(data) != trusted["scoring_manifest_sha256"]:
        raise IntegrityFailure("manifest", "scoring manifest changed after the trusted expectations were derived")
    return data


def _locate_trusted(trusted: Mapping[str, Any], key: str) -> Path:
    rel = trusted["_files"][key]
    decoy = trusted.get("_decoy_root")
    if decoy and (Path(decoy) / rel).is_file():
        return Path(decoy) / rel
    return _repo_file(rel)


def _expected_inventory(trusted: Mapping[str, Any]) -> list[dict[str, Any]]:
    census = json.loads(_locate_trusted(trusted, "census_manifest").read_bytes())
    inventory = value_inventory(census, tuple(trusted["_calendar"]))
    if _sha(canonical(inventory)) != trusted["value_inventory_sha256"]:
        raise IntegrityFailure("manifest", "sealed value inventory changed")
    return inventory


# ---------------------------------------------------------------------------------------------------------------- 6. guard projection
def authenticate_guard_projection(trusted: Mapping[str, Any]) -> tuple[dict[str, dict[str, str]], dict[str, Any]]:
    path = _locate_trusted(trusted, "guard_projection")
    raw = path.read_bytes()
    if _sha(raw) != trusted["guard_projection_sha256"]:
        raise IntegrityFailure("guard", "guard projection does not have its pinned identity")
    projection = _strict_json(raw)
    if (set(projection.get("models", {})) != set(GUARD_MODELS) or projection.get("required_cells") != list(GUARD_CELLS)
            or projection.get("source_path") != GUARD_SOURCE_PATH
            or projection.get("identity", {}).get("manifest.json", {}).get("sha256") != D02_MANIFEST_SHA256):
        raise IntegrityFailure("guard", "guard projection does not have the registered models, cells, source and D02 identity")
    statuses = {}
    for model in GUARD_MODELS:
        cells = projection["models"][model].get("cells", {})
        if set(cells) != set(GUARD_CELLS) or set(cells.values()) != {GUARD_ACCEPTED[model]}:
            raise IntegrityFailure("guard", f"{model} cells are not exactly the eight owner-accepted {GUARD_ACCEPTED[model]} cells")
        statuses[model] = {cell.replace("_", ":"): status for cell, status in cells.items()}
    provenance = {
        "sha256": trusted["guard_projection_sha256"], "path": trusted["_files"]["guard_projection"], "source_path": GUARD_SOURCE_PATH,
        "d02_manifest_sha256": D02_MANIFEST_SHA256,
        "accepted_by": "Owner: S3-C authorization section 2A (REF 8/8 ADEQUATE); S4 Audit 001 repair disposition (qualifying sealed projection)",
        "limitation": ("Six-clock IR010 C1 PRIMARY B/1.00 validation population; it does not establish 24-clock policy calibration. "
                       "The guard accepts qualifying sealed evidence without transferring status or amending the rule."),
        "ref_all": ("NOT_RECORDED: PCMP1 and SCMP5 retain GUARD among their failed checks; the first reason follows the registered "
                    "failure order, so an earlier floor or unknown-share failure precedes GUARD."),
    }
    return statuses, provenance


# ---------------------------------------------------------------------------------------------------------------- 7. values
def load_values(ctx: LaunchContext, entries: list[Mapping[str, Any]], values: Path, contract: str,
                calendar: tuple[str, ...]) -> tuple[dict, dict]:
    """Read each authenticated value file once; producer contract and full grid; integrity failures stop the run."""
    require_launch_context(ctx, ctx.mode)
    gate: dict = {}
    diagnostic: dict = {}
    for entry in entries:
        _VALUE_READS[0] += 1
        raw = _read_authenticated(values, entry["path"], entry["sha256"], entry["length_bytes"])
        try:
            rows = [_strict_json(line.encode("utf-8")) for line in raw.decode("utf-8").split("\n") if line]
            validate_value_rows(rows, entry["day"], contract)
            day_gate, day_diag = split_day(rows, entry["day"])
        except (OutcomeContractError, ValueError, KeyError, TypeError) as exc:
            raise IntegrityFailure("values", f"{entry['day']}: {exc}") from None
        gate.update(day_gate)
        diagnostic.update(day_diag)
    if sorted({k[0] for k in gate}) != list(calendar) or len(gate) != len(calendar) * 48:
        raise IntegrityFailure("values", "value grid is incomplete for the registered calendar")
    return gate, diagnostic


# ---------------------------------------------------------------------------------------------------------------- exports
def export_inputs(data) -> dict[str, Any]:
    rows = []
    for item in data:
        for (clock, side, model), state in sorted(item.states.items()):
            rows.append([item.day, clock, side, model, int(bool(state.causal_available)), int(bool(state.geometry_valid)),
                         str(state.isd) if state.isd is not None else None, state.taxonomy_state or "AVAILABLE"])
    return {"schema": "IRACS-SEQDECISION-0.1-REPAIR-002B-VERIFIER-INPUTS-1",
            "columns": ["day", "clock", "side", "predictor", "causal_available", "geometry_valid", "isd", "taxonomy"],
            "calendar": list(data[0].calendar), "rows": rows}


def export_outcomes(gate: Mapping, diagnostic: Mapping) -> dict[str, Any]:
    records = []
    for (day, clock, side), cells in sorted(gate.items()):
        records.append({"day": day, "clock": clock, "side": side,
                        "horizons": {h[1:]: dict(cell) for h, cell in cells.items()},
                        "until_1545": dict(diagnostic[(day, clock, side)])})
    return {"schema": "IRACS-IR011-S4-VERIFIER-OUTCOMES-1", "records": records}


# ---------------------------------------------------------------------------------------------------------------- 9. publication
def _write_create_only(path: Path, data: bytes) -> str:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0))
    try:
        os.write(fd, data)
        os.fsync(fd)
    finally:
        os.close(fd)
    os.chmod(path, stat.S_IREAD)
    return _sha(data)


def run_independent_verifier(staging: Path, mode: str, trusted: Mapping[str, Any], roots: Roots) -> dict[str, Any]:
    """The pinned verifier in a separate isolated process over the staged bytes, every check enabled."""
    verifier = _locate_trusted(trusted, "verifier")
    if _sha(verifier.read_bytes()) != trusted["verifier_sha256"] or \
            _sha(_locate_trusted(trusted, "reference_resampler").read_bytes()) != trusted["reference_resampler_sha256"]:
        raise LaunchError("verify", "verifier bytes differ from the bound identity")
    command = [sys.executable, "-I", "-B", str(verifier), "--profile", VERIFIER_PROFILE[mode], str(staging / "result.json"),
               "--outcomes", str(staging / "verifier-outcomes.json"), "--inputs", str(staging / "verifier-inputs.json"),
               "--receipt", str(staging / "receipt.json"), "--registry", str(_locate_trusted(trusted, "registry")),
               "--projection", str(_locate_trusted(trusted, "guard_projection")),
               "--sealed-decisions", str(Path(roots.run006) / "decision-seal.json")]
    out = subprocess.run(command, capture_output=True, text=True, check=False)
    lines = [line for line in out.stdout.splitlines() if line.strip()]
    try:
        report = json.loads(lines[-1])
    except (IndexError, json.JSONDecodeError):
        report = {"status": "FAIL", "error": f"no verifier report (exit {out.returncode}): {out.stderr[-300:]}"}
    return {"exit_code": out.returncode, "report": report}


# The verifier's standing, owner-accepted limitations (VT-5a). Any other entry means a check was skipped or an input was missing.
STANDING_VERIFIER_LIMITATIONS = [
    "policy decisions are not recomputed from predictor states (no P0-P4 re-implementation); Audit 001 probe A-POL is the retained evidence",
    "P4 descriptor values and predictor state taxonomy classification are not recomputed",
    "side-restricted V03/V06 decisions are not recomputed (only their identity, side constraint, outcomes and statistics)",
]


def _verification_passed(verification: Mapping[str, Any], result_sha: str) -> bool:
    report = verification["report"]
    return (verification["exit_code"] == 0 and report.get("status") == "PASS" and report.get("result_sha256") == result_sha
            and report.get("checks_not_performed") == STANDING_VERIFIER_LIMITATIONS)


def publish_and_verify(ctx: LaunchContext, roots: Roots, trusted: Mapping[str, Any], receipt: Mapping[str, Any],
                       files: Mapping[str, bytes], verify: Callable[..., dict[str, Any]] = run_independent_verifier) -> dict[str, Any]:
    """Private staging, verification, then publication with a completion seal; or failure evidence without a seal."""
    require_launch_context(ctx, ctx.mode)
    runs = Path(roots.runs)
    staging = runs / f".staging-{ctx.run_id}"
    os.mkdir(staging)                                                    # fails if it exists
    digests = {name: _write_create_only(staging / name, data) for name, data in files.items()}
    try:
        verification = verify(staging, ctx.mode, trusted, roots)
        passed = _verification_passed(verification, digests["result.json"])
    except Exception as exc:                                             # interruption or verifier crash: keep the evidence
        verification, passed = {"exit_code": None, "report": {"status": "FAIL", "error": repr(exc)[:300]}}, False
    report_bytes = canonical(verification)
    digests["verification-report.json"] = _write_create_only(staging / "verification-report.json", report_bytes)
    if not passed:
        failure = {"schema": "IRACS-IR011-S4-RUN-FAILURE-1", "run_id": ctx.run_id, "mode": ctx.mode, "completed": False,
                   "files": digests, "reason": "independent verification did not PASS; owner action is required before any retry"}
        _write_create_only(staging / "FAILURE.json", canonical(failure))
        os.rename(staging, runs / f"{ctx.run_id}.FAILED")
        raise LaunchError("verify", f"independent verification did not pass: {verification['report'].get('error', '')[:200]}")
    final = runs / ctx.run_id
    if os.path.lexists(final):
        raise LaunchError("publish", "final run directory appeared during the run")
    os.rename(staging, final)
    seal_body = {"schema": "IRACS-IR011-S4-RUN-COMPLETION-SEAL-1", "run_id": ctx.run_id, "mode": ctx.mode,
                 "receipt_identity_sha256": ctx.receipt_identity_sha256, "bindings_sha256": _sha(canonical(receipt["bindings"])),
                 "implementation_commit": receipt["bindings"]["implementation_commit"], "verifier_sha256": trusted["verifier_sha256"],
                 "scoring_manifest_sha256": trusted["scoring_manifest_sha256"], "files": dict(sorted(digests.items())),
                 "result_sha256": digests["result.json"], "verification_report_sha256": digests["verification-report.json"],
                 "verification_status": "PASS"}
    seal = {**seal_body, "seal_identity_sha256": _sha(canonical(seal_body))}
    _write_create_only(final / "COMPLETION-SEAL.json", canonical(seal))
    return {"run_dir": str(final), "seal": seal}


def verify_completed_run(run_dir: Path) -> dict[str, Any]:
    """Authenticate a published run: the seal recomputes and every sealed file still has its sealed bytes."""
    run_dir = Path(run_dir)
    seal = json.loads((run_dir / "COMPLETION-SEAL.json").read_bytes())
    body = {k: v for k, v in seal.items() if k != "seal_identity_sha256"}
    if seal.get("seal_identity_sha256") != _sha(canonical(body)) or seal.get("verification_status") != "PASS":
        raise IntegrityFailure("seal", "completion seal does not recompute")
    for name, digest in seal["files"].items():
        if _sha((run_dir / name).read_bytes()) != digest:
            raise IntegrityFailure("seal", f"{name} differs from its sealed identity")
    if set(p.name for p in run_dir.iterdir()) != set(seal["files"]) | {"COMPLETION-SEAL.json"}:
        raise IntegrityFailure("seal", "run directory holds unsealed files")
    return seal


# ---------------------------------------------------------------------------------------------------------------- entry points
def _load_context_and_trusted(mode: str, roots: Roots) -> dict[str, Any]:
    trusted = derive_trusted(mode, roots)
    if mode == "DECOY":
        trusted["_decoy_root"] = str(roots.decoy)
    return trusted


def _outcome_free_steps(mode: str, roots: Roots, trusted: Mapping[str, Any]) -> dict[str, Any]:
    """Steps 4-6 plus the evaluator's decision phase and structural preflight. Opens no value file."""
    from .s4_runner import load_s4_context
    from .seqdecision_engine import preflight_day_inputs, seal_decision_phase
    cfg, registration, reg_hash = load_s4_context(REPO)
    if _sha(_repo_file(REPO_PATHS["config"]).read_bytes()) != trusted["config_sha256"]:
        raise LaunchError("config", "S4 config differs from the trusted identity")
    decisions = authenticate_decision_inputs(trusted, Path(roots.run006))
    gate = decision_gate(decisions["sealed_records"], decisions["calendar"])
    gate(seal_decision_phase(decisions["data"], cfg, registration, reg_hash))   # outcome-free equality proof before any value read
    entries = authenticate_value_manifest(trusted, Path(roots.values))
    guards, provenance = authenticate_guard_projection(trusted)
    registry = json.loads(_locate_trusted(trusted, "registry").read_bytes())
    preflight = preflight_day_inputs(decisions["data"], cfg, registry["streams"], STREAM_TIER)
    return {"cfg": cfg, "registration": registration, "registration_hash": reg_hash, "decisions": decisions, "gate": gate,
            "entries": entries, "guards": guards, "guard_provenance": provenance, "registry": registry, "preflight": preflight}


def dry_launch(mode: str, receipt: Mapping[str, Any] | None, run_id: str, roots: Roots) -> dict[str, Any]:
    """Every authentication step that needs no value byte, then stop. The receipt verdict is recorded; refusal does not stop the
    outcome-free checks, and acceptance does not read values. Raises on any integrity failure."""
    reads_before = value_reads()
    conflicts = _reservation_conflicts(Path(roots.runs), run_id) if Path(roots.runs).exists() else []
    trusted = _load_context_and_trusted(mode, roots)
    try:
        authenticate_receipt(mode, receipt or {}, trusted, run_id)
        receipt_verdict = "ACCEPTED"
    except ReceiptError as exc:
        receipt_verdict = f"REFUSED: {exc}"
    steps = _outcome_free_steps(mode, roots, trusted)
    decisions = steps["decisions"]
    if value_reads() != reads_before:
        raise LaunchError("dry_launch", "a value file was read")
    return {
        "schema": "IRACS-IR011-S4-DRY-LAUNCH-1", "mode": mode, "run_id": run_id, "run_id_conflicts": conflicts,
        "stopped": "BEFORE_THE_FIRST_VALUE_READ", "value_files_read": 0, "receipt": receipt_verdict,
        "trusted_expectations": public_trusted(trusted),
        "decision_inputs": {"dates": len(decisions["calendar"]), "worker_files_authenticated": decisions["worker_files"],
                            "normalized_records_in_chain": decisions["records_in_chain"],
                            "sealed_decision_records": len(decisions["sealed_records"]),
                            "evaluator_decision_phase_equals_the_authenticated_seal": True},
        "value_manifest": {"entries": len(steps["entries"]), "ordered_calendar": True, "contained_and_inventoried_length": True,
                           "bytes_read": 0},
        "guard_projection": {"statuses": {m: sorted(set(c.values())) for m, c in steps["guards"].items()},
                             "provenance": steps["guard_provenance"]},
        "stream_registry": {"streams": len(steps["registry"]["streams"]), "pinned_and_recomputed": True},
        "structural_preflight": {k: steps["preflight"][k] for k in ("status", "tier", "calendar_dates", "state_records",
                                                                     "expected_state_records", "exact_quantile_capability")},
        "scoring_execution_enabled": SCORING_EXECUTION_ENABLED,
    }


def launch(mode: str, receipt: Mapping[str, Any], run_id: str, roots: Roots,
           verify: Callable[..., dict[str, Any]] = run_independent_verifier) -> dict[str, Any]:
    """The only path that reads values. PRODUCTION stops at the receipt gate in this repository state."""
    reserve_run(Path(roots.runs), run_id)                                         # 1
    try:
        return _launch_reserved(mode, receipt, run_id, roots, verify)
    except (LaunchError, ReceiptError, OutcomeContractError) as exc:
        failed = Path(roots.runs) / f"{run_id}.FAILED"
        if not os.path.lexists(failed):                                           # verification failures already kept their evidence
            os.mkdir(failed)
            _write_create_only(failed / "FAILURE.json", canonical({
                "schema": "IRACS-IR011-S4-RUN-FAILURE-1", "run_id": run_id, "mode": mode, "completed": False,
                "stage": getattr(exc, "stage", type(exc).__name__), "error": str(exc)[:500], "value_files_read_in_process": value_reads(),
                "reason": "the launch stopped; owner action is required before any retry (a new run id)"}))
        raise


def _launch_reserved(mode: str, receipt: Mapping[str, Any], run_id: str, roots: Roots,
                     verify: Callable[..., dict[str, Any]]) -> dict[str, Any]:
    from .seqdecision_engine import run_evaluation
    trusted = _load_context_and_trusted(mode, roots)                              # 2
    ctx = authenticate_receipt(mode, receipt, trusted, run_id)                    # 3
    steps = _outcome_free_steps(mode, roots, trusted)                             # 4-6 (+ decision gate, preflight)
    decisions = steps["decisions"]
    gate_cells, diag_cells = load_values(ctx, steps["entries"], Path(roots.values), trusted["value_contract"],
                                         decisions["calendar"])                   # 7
    result = run_evaluation(                                                      # 8
        decisions["data"], gate_cells, steps["cfg"], steps["registration"], steps["registration_hash"], steps["registry"]["streams"],
        steps["guards"], preflight=steps["preflight"], tier=STREAM_TIER, schema=RESULT_SCHEMA, data_tier=DATA_TIER[mode],
        historical=mode == "PRODUCTION", launch_context=ctx, decision_gate=steps["gate"], until_1545_cells=diag_cells,
        guard_provenance=steps["guard_provenance"],
        extra={"run_id": run_id, "launch_mode": mode, "scoring_receipt_identity_sha256": ctx.receipt_identity_sha256,
               "receipt_bindings": dict(receipt["bindings"]),
               "sealed_decision_reuse": {"seal_file_sha256": decisions["seal_raw_sha256"], "records": len(decisions["sealed_records"]),
                                         "decisions_equal_sealed": True, "dates": len(decisions["calendar"])}})
    files = {"result.json": canonical(result), "verifier-outcomes.json": canonical(export_outcomes(gate_cells, diag_cells)),
             "verifier-inputs.json": canonical(export_inputs(decisions["data"])), "receipt.json": canonical(dict(receipt))}
    return publish_and_verify(ctx, roots, trusted, receipt, files, verify)       # 9
