"""IR011-S4 production launcher: the one receipt-gated path to historical scoring (Repair 001 for Audit 001 A01, A03, A04, A06, A08).

Scientific scoring authorization is WITHHELD. The scoring IMPLEMENTATION is enabled (``SCORING_EXECUTION_ENABLED`` is ``True``: activation change
001, owner-authorized as an implementation change only), but no owner scoring authorization record and no AUTHORIZED scoring receipt exist, so a
PRODUCTION launch still stops at the evidence and receipt gates, before any value file is opened or any run is reserved. The flag is necessary and
not sufficient: it grants nothing without the owner's record, a receipt bound to that record, and every independently derived binding. What runs today:

  * ``dry_launch`` (PRODUCTION or DECOY): every outcome-free authentication step on the real or decoy roots, then a stop before the first
    value read. It never calls the value reader (``value_reads()`` stays 0).
  * ``launch`` in DECOY mode: the same code path end to end on invented decoy roots only (tests). A decoy launch is never historical, its
    result says ``DECOY_INVENTED_NOT_HISTORICAL`` and its receipt class is accepted by no production check.

Order of a launch (each step stops the run on failure; nothing below step 7 runs before step 6 passes):
  1. run-id reservation: create-only; a reused id (completed, failed, interrupted or reserved) is refused (A06).
  2. trusted expectations: derived by the launcher from fixed repository paths, code-pinned sealed identities and recomputation (core,
     registration, calendar, 83-stream registry). Never from the receipt or the caller (A03).
  3. receipt: class, schema, canonical identity, owner authorization record, run id, grants, field scope and every binding against the
     trusted expectations; PRODUCTION additionally needs ``SCORING_EXECUTION_ENABLED``, the parsed owner record and the scoring-class validator
     (``s4_receipts.require_scoring_authority``), all of which must pass (A01).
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

Python has no unforgeable capability objects, and this module does not rely on the launch-context tag as a security boundary (delta audit
001, A01). The boundary is the operating system (``s4_locked``): a PRODUCTION launch runs only through the locked path, in which the trusted
parent authenticates every identity and receipt before reserving a run id, stages exactly the authenticated bytes into a private work area,
and runs the evaluator and the verifier as separate children under distinct Landlock and seccomp policies that grant read-only access to
those staged copies and nothing else. Steps 1-9 above are unchanged; step 1 (reservation) now follows steps 2-6 so that a refused or
invalid launch changes no output.

Closeout 001 (audit AC-A1..AC-A5): the matrix, the preflight and the owner record are read ONCE in ``derive_trusted``; the bytes that are hashed are
the bytes that are parsed (``_evidence_bytes``) and the bytes that are staged (``staged_source_bytes``), re-hashed at every use, so a file that
changes after authentication is refused, never parsed. The owner record must be the file one reviewed approval commit introduced and never edited
(``_owner_record_provenance``). Preflight, launch, recovery and the owner's checkout refresh exclude one another through the shared operations
lock (``s4_oplock``) whenever this code is the deployed checkout. Receipt assembly and the one restricted service entry are in ``s4_authorize``.
"""
from __future__ import annotations

import contextlib
import errno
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

try:                                    # Linux only: the reservation marker doubles as the liveness lock of the launch
    import fcntl
except ImportError:                     # pragma: no cover (Windows decoy tests)
    fcntl = None

from . import s4_deploy, s4_fsafe as _fsafe, s4_oplock
from .s3_broker import canonical
from .s3_receipts import SCORING, ReceiptError, receipt_identity
from .s3_stream import _publish as _publish_exclusive   # the existing write-once publisher: exclusive hard link, never overwrite
from .s4_outcome_adapter import OutcomeContractError, split_day, validate_value_rows

IR = Path(__file__).resolve().parents[3]          # strategies/iracs
REPO = IR.parents[1]
MODES = ("PRODUCTION", "DECOY")
SCORING_EXECUTION_ENABLED = True                   # activation change 001 (implementation only); authority still needs the owner record and receipt
RECEIPT_SCHEMA = "IRACS-IR011-S4-SCORING-RECEIPT-1"
RECEIPT_CLASS = {"PRODUCTION": SCORING, "DECOY": "DECOY_SCORING_RECEIPT_TEST_ONLY"}
DATA_TIER = {"PRODUCTION": "EXPLORATORY_HISTORICAL", "DECOY": "DECOY_INVENTED_NOT_HISTORICAL"}
VERIFIER_PROFILE = {"PRODUCTION": "EXPLORATORY", "DECOY": "DECOY"}
RESULT_SCHEMA = "IRACS-SEQDECISION-0.1-HISTORICAL-RESULT-1"
STREAM_TIER = "EXPLORATORY"
RUN_ID = re.compile(r"S4-RUN-\d{3}")
REGISTERED_RUN_ID = "S4-RUN-001"       # the one registered scoring run: the preflight, the receipt assembler and the service entry bind it
# Evidence parsed by the launcher. Its exact bytes are read once in derive_trusted, hashed, kept and parsed (closeout AC-A1): no second read.
EVIDENCE_SNAPSHOT_KEYS = {"traceability_matrix": "traceability_matrix_sha256", "preflight": "preflight_sha256",
                          "owner_authorization": "owner_authorization_record_sha256"}
GRANTS = ("OUTCOME_VALUE_READ_FOR_THE_REGISTERED_S4_SCORING_RUN",)
UNTIL_1545_INTEGRITY = {
    "performed_by": "the confined evaluator process only (Landlock and seccomp, read-only staged inputs, no network)",
    "fields_inspected": ["state", "end", "missing", "expected", "valid", "observedMae", "mae", "bp", "timeToMae"],
    "released": ["state"],
    "never_released_or_used": ["end", "missing", "expected", "valid", "observedMae", "mae", "bp", "timeToMae"],
    "purpose": "producer-contract integrity only: field set, state consistency, grid, monotone observed MAE across the five horizons",
    "never_an_input_of": ["gate", "label", "classification", "estimator", "bootstrap", "verdict"],
}
HINDSIGHT_SCOPE = {
    "diagnostic": "SD-HIND-1/2 registered full-grid hindsight diagnostic",
    "executable": False,
    "after": "the decision seal and the first outcome lookup",
    "rows": "FULL_GRID_24_CLOCKS_X_2_SIDES_ON_EVERY_REGISTERED_DATE",
    "fields_by_horizon": {"H15": ["state", "observedMae", "mae"], "H30": ["state", "observedMae", "mae"],
                          "H60": ["state", "observedMae", "mae"], "H120": ["state", "observedMae", "mae"], "UNTIL_1545": ["state"]},
}
FIELD_SCOPE = {
    "rows": "FULL_GRID_24_CLOCKS_X_2_SIDES_ON_EVERY_REGISTERED_DATE",
    "rows_reason": "entered decisions, forced-side SCMP11 runs and the registered full-grid NON-EXECUTABLE hindsight diagnostic (SD-HIND-1/2)",
    "gate_horizons": ["H15", "H30", "H60", "H120"],
    "gate_fields_used": ["state", "observedMae", "mae"],
    "diagnostic_only_horizons": ["UNTIL_1545"],
    "diagnostic_fields_used": ["state"],
    "integrity_fields_checked_not_reported": ["end", "missing", "expected", "valid", "bp", "timeToMae", "joint", "source", "anchor"],
    "until_1545_integrity_inspection": UNTIL_1545_INTEGRITY,
    "hindsight_diagnostic": HINDSIGHT_SCOPE,
    "until_1545_rule": "never a gate, label or verdict input",
}
FIELD_SCOPE_SHA256 = sha256(canonical(FIELD_SCOPE)).hexdigest()
# The exact file set of a completed run. Anything else in the directory, or anything missing, makes the run incomplete (delta audit A06).
MANDATORY_FILES = ("COMPLETION-SEAL.json", "launch-manifest.json", "receipt.json", "result.json", "verification-report.json",
                   "verifier-inputs.json", "verifier-outcomes.json")
SEALED_FILES = tuple(f for f in MANDATORY_FILES if f != "COMPLETION-SEAL.json")
# Protected verification exports: verifier-outcomes.json holds the per-key gate-horizon outcome cells (historical outcome magnitudes). It stays
# in the private run directory (0700 directory, 0400 files) for the owner and the independent audit, is never copied into the repository or
# any research publication, and only its SHA-256 (in the seal and the verification report) may be cited. verifier-inputs.json holds only
# outcome-free decision inputs. result.json holds aggregates and decisions: it is publishable research evidence after owner review.
PROTECTED_FILES = ("verifier-outcomes.json",)
# Retention classes (closure audit FC-A5). verifier-inputs.json is outcome-free (per-date, clock, side and model support, taxonomy and ISD rows of
# the sealed S3-C decisions) but it is the verifier's private input: it stays in the private run directory, is shown to the independent audit
# only on the owner's approval, and is never copied into the repository, a log or chat. verifier-outcomes.json is protected outcome data.
RESTRICTED_FILES = ("verifier-inputs.json",)
FILE_CLASSES = {
    "COMPLETION-SEAL.json": "OWNER_REVIEW_PUBLISHABLE", "launch-manifest.json": "OWNER_REVIEW_PUBLISHABLE", "receipt.json": "OWNER_REVIEW_PUBLISHABLE",
    "result.json": "OWNER_REVIEW_PUBLISHABLE", "verification-report.json": "OWNER_REVIEW_PUBLISHABLE",
    "verifier-inputs.json": "RESTRICTED_OUTCOME_FREE_PRIVATE", "verifier-outcomes.json": "PROTECTED_OUTCOME_NEVER_EXPORTED",
}
FAILURE_FILE_CLASSES = {"FAILURE.json": "OWNER_REVIEW_PUBLISHABLE", "diagnostics": "PROTECTED_CHILD_OUTPUT_NEVER_EXPORTED",
                        "staged files": "SAME_CLASS_AS_THEIR_NAMES_IN_THE_PUBLISHED_RUN"}
BINDING_KEYS = (
    "protocol_core_hash", "registration_hash", "amendment_id", "method_id", "calendar_hash", "calendar_dates", "stream_registry_hash",
    "census_decision_seal_sha256", "normalized_record_chain_sha256", "normalized_record_count", "decision_record_count",
    "census_receipt_identity_sha256", "run006_inventory_sha256", "value_inventory_sha256", "value_contract", "guard_projection_sha256",
    "g1_receipt_identity_sha256", "config_sha256", "verifier_sha256", "reference_resampler_sha256", "implementation_commit",
    "traceability_matrix_sha256", "preflight_sha256", "scoring_manifest_sha256", "owner_authorization_record_sha256",
    "execution_package_sha256", "execution_environment_sha256", "execution_roots_sha256", "field_scope_sha256",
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
    # the accepted G1 RUN-002 structural result, by raw bytes, and the exact set of inspection checks it carries (closure audit FC-A2)
    "g1_result_sha256": "528bae9c97a8deb82e15e22a4fc6e49442d44e478365a6fe9e5ed82be18961d3",
    "g1_check_keys": ("all_cells_have_the_expected_field_set", "all_rows_have_the_expected_field_set", "anchor_and_source_equal_across_the_two_sides",
                      "cells_use_state_not_status", "contract_equals_support_contract", "day_field_equals_file_day", "horizon_keys_are_the_producer_set",
                      "joint_is_sha256_and_equal_across_the_two_sides", "key_grid_equals_24_clocks_x_2_sides", "key_set_equals_24_clocks_x_2_sides",
                      "minutes_are_integers", "row_schema_is_the_producer_schema", "sides_are_registered"),
}
# The reviewed clause inventory (row identities, requirements, deferrals, cited tests, carried-evidence reference, required test modules). It is
# committed with the implementation; the matrix cannot define its own requirements (closure audit FC-A1).
REVIEWED_EVIDENCE_PATH = "config/ir011-s4-reviewed-evidence.json"
REVIEWED_EVIDENCE_SHA256 = "df3f72107365d050526da171ffe745f19dcc0d8eeefd84ba7476ea51ad73b20d"   # config/ir011-s4-reviewed-evidence.json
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
    "traceability_matrix": "research/IR011-S4-readiness/final-controls/closure-001/final/amended-core-traceability-matrix-r9.json",
    # the committed copy of the FIXED_ROOTS preflight. The preflight itself is written by the service account into its own home (the deployed
    # checkout is read-only to it) and the owner copies it here (diagnostic override preflights are never admission evidence)
    "preflight": "research/IR011-S4-readiness/final-controls/closure-001/deployment/fixed-roots-preflight.json",
    "scoring_manifest": "research/IR011-S4-readiness/final-controls/closure-001/final/scoring-artifact-manifest-closure-001-unauthorized.json",
    "production_roots": "config/ir011-s4-production-roots.json",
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
_LIVE: dict[str, int] = {}     # run id -> descriptor holding the launch's exclusive lock on its reservation marker
_CONFINED = [False]       # set by the locked evaluator child after its Landlock and seccomp policy is in force


class LaunchError(RuntimeError):
    """The launch stopped. ``stage`` names the step; nothing after it ran."""

    def __init__(self, stage: str, message: str):
        super().__init__(f"{stage}: {message}")
        self.stage = stage


class IntegrityFailure(LaunchError):
    """An authenticated input is missing, changed, malformed or inconsistent. Never a legitimate UNKNOWN outcome."""


def mark_confined() -> None:
    """Called by the locked evaluator child once its OS policy is loaded. Production value validation refuses to run without it."""
    _CONFINED[0] = True


def value_reads() -> int:
    """How many value files this process has opened through the launcher (tests and dry launches assert 0)."""
    return _VALUE_READS[0]


def _sha(data: bytes) -> str:
    return sha256(data).hexdigest()


def sealed_form(raw: bytes, pin: str) -> bytes | None:
    """The sealed identity of a pinned text document is the hash of its bytes as the accepted evidence recorded them. The D02 guard projection
    was sealed (S3-C receipt) in its CRLF form on Windows, while the repository stores it with LF (eol=lf). A checkout on Linux therefore holds
    the LF form. This returns the bytes whose hash IS the pin: the file as found, or, only when it holds no carriage return, its deterministic
    CRLF form. Nothing else is reconciled; any other difference returns None and the caller refuses."""
    if _sha(raw) == pin:
        return raw
    if b"\r" not in raw:
        crlf = raw.replace(b"\n", b"\r\n")
        if _sha(crlf) == pin:
            return crlf
    return None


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
    trusted_sha = _sha(canonical({k: v for k, v in trusted.items() if k != "_evidence_bytes"}))   # the snapshot bytes are identified by their digests
    return LaunchContext(mode, run_id, receipt_id, trusted_sha, _context_tag(mode, run_id, receipt_id, trusted_sha))


def require_launch_context(ctx: Any, mode: str) -> LaunchContext:
    """The evaluator's authority check: a context minted by this module after the receipt gate, for the expected mode."""
    if not isinstance(ctx, LaunchContext) or ctx.mode != mode or not hmac.compare_digest(
            ctx.tag, _context_tag(ctx.mode, ctx.run_id, ctx.receipt_identity_sha256, ctx.trusted_sha256)):
        raise ReceiptError(f"historical evaluation requires a {mode} launch context minted by the receipt-gated launcher")
    return ctx


# ---------------------------------------------------------------------------------------------------------------- contained file access
def _plain_relative(rel: str) -> None:
    if (type(rel) is not str or not rel or rel.startswith("/") or "\\" in rel or ":" in rel
            or any(part in ("", ".", "..") or not _SAFE_PART.fullmatch(part) for part in rel.split("/"))):
        raise IntegrityFailure("containment", f"path is not a plain relative path: {rel!r}")


def _contained(root: Path, rel: str) -> tuple[Path, os.stat_result]:
    """Resolve ``rel`` strictly below ``root``: plain relative parts, no traversal, no symbolic link or reparse point anywhere.

    On Linux the object is resolved by the kernel in one step below a pinned root descriptor (``s4_fsafe``), so nothing can be substituted
    between the check and the use. Elsewhere (decoy tests on Windows) the ``lstat`` walk is kept."""
    _plain_relative(rel)
    if _fsafe.available():
        try:
            st = _fsafe.stat_beneath(Path(root), rel)
        except OSError as exc:
            raise IntegrityFailure("containment", f"{rel}: {exc.strerror or exc}") from None
        if not stat.S_ISREG(st.st_mode):
            raise IntegrityFailure("containment", f"not a regular file: {rel}")
        return Path(root) / rel, st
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
    _plain_relative(rel)
    if _fsafe.available():                         # one resolved descriptor: size check and read on the same object
        try:
            data = _fsafe.read_beneath(Path(root), rel, length=length)
        except OSError as exc:
            raise IntegrityFailure("containment" if exc.errno != errno.EIO else "length", f"{rel}: {exc.strerror or exc}") from None
    else:
        path, st = _contained(root, rel)
        if length is not None and st.st_size != length:
            raise IntegrityFailure("length", f"{rel} has {st.st_size} bytes, expected {length}")
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0))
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
    work: Path | None = None          # private work area for the locked path (must share a native ext4 filesystem with ``runs`` in practice)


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


def derive_trusted(mode: str, roots: Roots, *, locked: bool | None = None, evidence: str = "enforce", measure: bool = True) -> dict[str, Any]:
    """Every expected identity, from pinned constants, fixed repository files and recomputation. Opens no value file.

    ``evidence="enforce"`` (every launch) refuses any evidence item that is absent or invalid; ``"report"`` (dry launch and the preflight tool)
    records each item's status instead, so the outcome-free steps can still run and produce the preflight that later evidence needs. PRODUCTION
    is always locked."""
    from .seqdecision_engine import build_stream_registry
    from .seqdecision_protocol import canonical_json_bytes, load_and_validate_amendment_001
    from .seqdecision_resampler import calendar_hash
    if mode not in MODES:
        raise LaunchError("mode", "unknown launch mode")
    locked = True if mode == "PRODUCTION" else bool(locked)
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
    file_digests: dict[str, str] = {}
    snapshot: dict[str, bytes] = {}
    for key, trusted_key in (("config", "config_sha256"), ("verifier", "verifier_sha256"), ("reference_resampler", "reference_resampler_sha256"),
                             ("traceability_matrix", "traceability_matrix_sha256"), ("preflight", "preflight_sha256"),
                             ("scoring_manifest", "scoring_manifest_sha256"), ("guard_projection", "guard_projection_sha256"),
                             ("owner_authorization", "owner_authorization_record_sha256")):
        path = locate(files[key])
        try:
            raw = path.read_bytes()                                  # the one read: these bytes are hashed, kept (evidence) and later parsed
        except FileNotFoundError:
            raw = None
        digest = _sha(raw) if raw is not None else "ABSENT"
        if key in EVIDENCE_SNAPSHOT_KEYS and raw is not None:
            snapshot[key] = raw
        if key == "guard_projection":
            if raw is not None and sealed_form(raw, pins["guard_projection_sha256"]) is None:
                raise LaunchError("trusted", "guard projection differs from its pinned identity")
            digest = pins["guard_projection_sha256"] if raw is not None else "ABSENT"
        trusted[trusted_key] = digest
        file_digests[key] = digest
    for key in ("registry", "census_manifest"):
        file_digests[key] = _sha(locate(files[key]).read_bytes())
    roots_path = locate(files["production_roots"])
    file_digests["production_roots"] = _sha(roots_path.read_bytes()) if roots_path.is_file() else "ABSENT"
    g1 = json.loads(_repo_file(REPO_PATHS["g1_receipt"]).read_bytes())
    if g1.get("receipt_identity_sha256") != PRODUCTION_PINS["g1_receipt_identity_sha256"]:
        raise LaunchError("trusted", "G1 receipt identity differs from its pinned identity")
    trusted["implementation_commit"] = implementation_identity(mode)
    trusted["field_scope_sha256"] = FIELD_SCOPE_SHA256
    trusted["_calendar"] = list(calendar)
    trusted["_files"] = {k: str(v) for k, v in files.items()}
    trusted["_file_sha256"] = file_digests
    trusted["_evidence_bytes"] = snapshot                            # in-process only (never sent to the confined child)
    trusted["_mode"] = mode
    trusted["_locked"] = locked
    _execution_identities(mode, roots, locked, trusted, measure)
    trusted["_evidence"] = _validate_evidence(mode, trusted, locate, inventory, pins, evidence)
    return trusted


def _execution_identities(mode: str, roots: Roots, locked: bool, trusted: dict[str, Any], measure: bool = True) -> None:
    """Package, environment and fixed-roots identities (the locked path). Unlocked DECOY runs carry an explicit not-applicable marker."""
    from . import s4_trust
    na = "NOT_APPLICABLE_UNLOCKED_DECOY"
    if not locked:
        trusted.update(execution_package_sha256=na, execution_environment_sha256=na, execution_roots_sha256=na)
        return
    if not measure:                                        # expectations only (tools that never launch, e.g. the Stage B receipt refusals)
        nm = "NOT_MEASURED"
        trusted.update(execution_package_sha256=nm, execution_environment_sha256=nm, execution_roots_sha256=nm)
        return
    try:
        commit = trusted["implementation_commit"] if mode == "PRODUCTION" else None
        trusted["execution_package_sha256"], trusted["_package_files"] = s4_trust.package_identity(IR, commit)
        if roots.work is None:
            raise s4_trust.TrustError("a locked launch needs its private work area")
        if mode == "PRODUCTION" and _is_fixed(roots):
            spec = production_spec()
            if Path(IR).resolve() != Path(spec["code"]) / "strategies/iracs":
                raise s4_trust.TrustError(f"the running code is not the immutable deployed checkout {spec['code']}")
            try:
                deployment = s4_deploy.measure_deployment(spec)
            except s4_deploy.DeploymentError as exc:
                raise s4_trust.TrustError(f"deployment admission refused: {exc}") from None
            environment = s4_trust.measure_environment(runs=Path(roots.runs), work=Path(roots.work), admission=s4_deploy.ADMISSION_FIXED,
                                                       deployment=deployment)
        else:
            environment = s4_trust.measure_environment(runs=Path(roots.runs), work=Path(roots.work),
                                                       admission=s4_deploy.ADMISSION_DIAGNOSTIC if mode == "PRODUCTION" else "DECOY")
        trusted["execution_environment_sha256"] = s4_trust.environment_identity(environment)
        trusted["_environment"] = environment
    except s4_trust.TrustError as exc:
        raise LaunchError("environment", str(exc)) from None
    if mode == "PRODUCTION":
        trusted["execution_roots_sha256"] = trusted["_file_sha256"].get("production_roots", "ABSENT")
    else:
        trusted["execution_roots_sha256"] = _sha(canonical({"decoy_roots": ["run006", "values", "runs", "work"]}))


def _is_deployed_checkout() -> bool:
    """True when this code is the registered immutable deployed checkout. Only that tree can be refreshed under a running operation."""
    try:
        return Path(IR).resolve() == Path(production_spec()["code"]) / "strategies/iracs"
    except LaunchError:
        return False


def _operation_lock(mode: str, purpose: str):
    """The shared operations lock for the deployed checkout (refresh, preflight, launch, recovery exclude one another). A busy, missing or
    untrusted lock refuses the operation before it starts. Development trees and DECOY runs have no refresh to exclude and take no lock."""
    if mode != "PRODUCTION" or not _is_deployed_checkout():
        return contextlib.nullcontext()
    return _LockAsLaunchError(purpose)


@contextlib.contextmanager
def _LockAsLaunchError(purpose: str):
    try:
        with s4_oplock.operations_lock(purpose, require_root_owner=s4_oplock.REQUIRE_ROOT_OWNER):
            yield
    except s4_oplock.OperationsLockError as exc:
        raise LaunchError("lock", str(exc)) from None


def production_spec() -> dict[str, Any]:
    """The registered deployment (dedicated account and fixed-root layout), from the registered configuration file only."""
    try:
        return s4_deploy.load_spec(_repo_file(REPO_PATHS["production_roots"]).read_bytes())
    except (s4_deploy.DeploymentError, OSError) as exc:
        raise LaunchError("roots", f"production roots configuration is not valid: {exc}") from None


def production_roots() -> Roots:
    """The fixed production roots, from the registered configuration file only. A caller cannot supply or change them."""
    spec = production_spec()
    return Roots(Path(spec["run006"]), Path(spec["values"]), Path(spec["runs"]), None, Path(spec["work"]))


def _is_fixed(roots: Roots) -> bool:
    fixed = production_roots()
    return all(getattr(roots, key) is not None and Path(getattr(roots, key)) == Path(getattr(fixed, key)) for key in ("run006", "values", "runs", "work"))


def _evidence_bytes(trusted: Mapping[str, Any], key: str) -> bytes:
    """The exact bytes of an evidence file that the trusted digest was computed from. In the parent these are the snapshot bytes read once in
    ``derive_trusted``; the confined child has no snapshot and reads its staged copy. Either way the bytes are re-hashed against the trusted
    digest before anyone parses them, so a file that changed after authentication is refused, never parsed."""
    snapshot = trusted.get("_evidence_bytes") or {}
    try:
        data = snapshot[key] if key in snapshot else _locate_trusted(trusted, key).read_bytes()
    except OSError as exc:
        raise IntegrityFailure("evidence", f"{key} cannot be read: {exc.strerror or exc}") from None
    expected = trusted.get(EVIDENCE_SNAPSHOT_KEYS[key])
    if expected in (None, "ABSENT") or _sha(data) != expected:
        raise IntegrityFailure("evidence", f"{key} does not have the digest the trusted expectations were derived from")
    return data


def staged_source_bytes(trusted: Mapping[str, Any], key: str, source: Path) -> bytes:
    """The bytes to stage for a trusted file: the authenticated snapshot for the three evidence files, otherwise a read of the source
    (``stage_inputs`` re-hashes either against the trusted digest)."""
    snapshot = trusted.get("_evidence_bytes") or {}
    return snapshot[key] if key in snapshot else source.read_bytes()


def _validate_evidence(mode: str, trusted: dict[str, Any], locate, inventory, pins, how: str) -> dict[str, Any]:
    """Parse and recompute the matrix, preflight, G1 lineage and owner record; do not accept them for being present or hashing."""
    from . import s4_trust
    status: dict[str, Any] = {}
    if mode == "DECOY":
        for name in ("traceability_matrix", "preflight", "g1_lineage", "owner_authorization"):
            status[name] = {"status": "NOT_APPLICABLE_DECOY"}
        return status
    files = trusted["_files"]

    def run(name, absent, fn):
        if absent:
            status[name] = {"status": "ABSENT"}
            return
        try:
            status[name] = {"status": "VALID", **fn()}
        except (s4_trust.TrustError, IntegrityFailure, KeyError, TypeError, ValueError, OSError) as exc:
            status[name] = {"status": "INVALID", "reason": str(exc)[:300] or type(exc).__name__}
    def matrix_check():
        reviewed = s4_trust.load_reviewed(IR, REVIEWED_EVIDENCE_PATH, REVIEWED_EVIDENCE_SHA256)
        return s4_trust.validate_matrix(_evidence_bytes(trusted, "traceability_matrix"), ir=IR, pins=pins, reviewed=reviewed,
                                        implementation_ok=lambda commit: commit == trusted["implementation_commit"] or _implementation_matches(commit, mode))
    run("traceability_matrix", trusted["traceability_matrix_sha256"] == "ABSENT", matrix_check)
    run("preflight", trusted["preflight_sha256"] == "ABSENT",
        lambda: s4_trust.validate_preflight(_evidence_bytes(trusted, "preflight"), trusted_public=trusted,
                                            environment_sha256=trusted["execution_environment_sha256"],
                                            package_sha256=trusted["execution_package_sha256"],
                                            scoring_execution_enabled=SCORING_EXECUTION_ENABLED, registered_run_id=REGISTERED_RUN_ID,
                                            spec=production_spec(),
                                            implementation_ok=lambda commit: _implementation_matches(commit, mode)))
    run("g1_lineage", False, lambda: s4_trust.validate_g1_lineage(
        IR, pins=pins, inventory=inventory, paths={"g1_dir": "research/IR011-S4-readiness/g1-outcome-structural/r2",
                                                   "g1_result": "run-002/outcome-structural-result.json"}))
    run("owner_authorization", trusted["owner_authorization_record_sha256"] == "ABSENT", lambda: {"checked_at_the_receipt_gate": True})
    if how == "enforce":
        bad = {k: v for k, v in status.items() if v["status"] != "VALID"}
        if bad:
            raise LaunchError("evidence", "trusted evidence is not complete and passed: " + json.dumps(bad, sort_keys=True)[:400])
    return status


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
def _owner_record_provenance(raw: bytes, record: Mapping[str, Any]) -> dict[str, str]:
    """The owner record is the file one separately reviewed approval commit introduced, and the deployed checkout holds exactly that.

    Required: the record path is tracked and unmodified in the deployed tree; exactly one commit adds or modifies it (it was never edited after
    its approval); that commit has a parent, changes no implementation path (src, tools, tests, config), is a descendant of the implementation
    commit the record binds, and its blob equals the authenticated bytes (line endings normalised). An untracked, edited or amended record, or one
    whose introducing commit also changed the implementation, is refused. Root and the owner's escalation stay trusted: this proves what the
    deployed history says, it is not a defence against a hostile root."""
    from . import s4_trust
    rel = REPO_PATHS["owner_authorization"]

    def git(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", "-C", str(IR), *args], capture_output=True)
    if git("ls-files", "--error-unmatch", "--", rel).returncode or git("status", "--porcelain", "--", rel).stdout.strip():
        raise s4_trust.TrustError("the owner record is not a tracked, unmodified file of the deployed checkout")
    log = git("log", "--format=%H", "--diff-filter=AM", "HEAD", "--", rel)
    commits = log.stdout.decode().split()
    if log.returncode or len(commits) != 1:
        raise s4_trust.TrustError(f"the owner record must be introduced by exactly one approval commit and never edited ({len(commits)} found)")
    approval = commits[0]
    changed = git("diff", "--name-only", "--relative", f"{approval}^", approval, "--")
    if changed.returncode:
        raise s4_trust.TrustError("the approval commit has no parent to compare with")
    names = changed.stdout.decode().split("\n")
    if rel not in names or [n for n in names if n.split("/")[0] in ("src", "tools", "tests", "config")]:
        raise s4_trust.TrustError("the approval commit must add the owner record and change no implementation path")
    bound = str(record.get("implementation_commit"))
    if not re.fullmatch(r"[0-9a-f]{40}", bound) or git("merge-base", "--is-ancestor", bound, approval).returncode:
        raise s4_trust.TrustError("the approval commit is not a descendant of the implementation commit the record binds")
    blob = git("show", f"{approval}:./{rel}")
    if blob.returncode or blob.stdout.replace(b"\r\n", b"\n") != raw.replace(b"\r\n", b"\n"):
        raise s4_trust.TrustError("the owner record bytes are not the bytes the approval commit introduced")
    return {"approval_commit": approval}


def authenticate_receipt(mode: str, receipt: Mapping[str, Any], trusted: Mapping[str, Any], run_id: str,
                         implementation_ok: Callable[[str], bool] | None = None) -> LaunchContext:
    """Validate a scoring receipt against the trusted expectations; mint the launch context only if everything holds.

    ``implementation_ok`` is for the locked evaluator child, which has no repository: it accepts only the commit the trusted parent already
    matched against the running implementation (the parent passes it in the work order)."""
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
            matches = implementation_ok(bindings[key]) if implementation_ok else _implementation_matches(bindings[key], mode)
            if not matches:
                raise ReceiptError("receipt implementation commit is not the running implementation")
        elif bindings[key] != trusted[key]:
            raise ReceiptError(f"receipt binding {key} differs from the trusted expectation")
    if mode == "PRODUCTION":
        if not SCORING_EXECUTION_ENABLED:
            raise ReceiptError("scientific scoring execution is not enabled in this repository state")
        from . import s4_trust
        try:                                                  # the owner's record: the exact bytes the trusted hash covers, parsed and cross-checked
            owner_raw = _evidence_bytes(trusted, "owner_authorization")
            record = s4_trust.validate_owner_authorization(owner_raw, trusted=trusted, run_id=run_id,
                                                           field_scope_sha256=FIELD_SCOPE_SHA256, grants=list(GRANTS),
                                                           implementation_ok=implementation_ok or (lambda commit: _implementation_matches(commit, mode)),
                                                           bound_keys=tuple(k for k in BINDING_KEYS if k != "owner_authorization_record_sha256"))
            if record["implementation_commit"] != bindings["implementation_commit"]:     # the commit the owner approved is the commit the receipt carries
                raise s4_trust.TrustError("the receipt does not carry the implementation commit the owner's record approved")
            if not _CONFINED[0]:                              # the confined child has no repository; the parent proved this before staging
                _owner_record_provenance(owner_raw, record)
        except (s4_trust.TrustError, IntegrityFailure, OSError) as exc:
            raise ReceiptError(f"owner scoring authorization record is not valid: {exc}") from None
        from .s4_receipts import require_scoring_authority
        require_scoring_authority(receipt, trusted, run_id=run_id, schema=RECEIPT_SCHEMA, grants=list(GRANTS), field_scope=FIELD_SCOPE,
                                  binding_keys=BINDING_KEYS,
                                  implementation_ok=implementation_ok or (lambda commit: _implementation_matches(commit, mode)))
    return _mint(mode, run_id, receipt["receipt_identity_sha256"], trusted)


# ---------------------------------------------------------------------------------------------------------------- 1. run reservation
def _reservation_conflicts(runs: Path, run_id: str) -> list[str]:
    names = (run_id, f"{run_id}.FAILED", f".staging-{run_id}", f".reserved-{run_id}")
    return [n for n in names if os.path.lexists(runs / n)]


def reserve_run(runs: Path, run_id: str) -> Path:
    """Create-only reservation. A run id is used once: completed, failed, interrupted or reserved ids are all refused. On Linux the launching
    process also holds an exclusive lock on the reservation marker until it releases the run (``release_live``) or dies: the kernel drops the
    lock at process death, so recovery can prove that no launcher is still alive without trusting a process id."""
    if not RUN_ID.fullmatch(str(run_id)):
        raise LaunchError("run_id", "run id is not S4-RUN-nnn")
    runs.mkdir(parents=True, exist_ok=True)
    conflicts = _reservation_conflicts(runs, run_id)
    if conflicts:
        raise LaunchError("run_id", f"run id already used: {conflicts}")
    marker = runs / f".reserved-{run_id}"
    fd = os.open(marker, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    try:
        os.write(fd, canonical({"run_id": run_id, "reserved": True}))
        os.fsync(fd)
        if fcntl is not None:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BaseException:
        os.close(fd)
        raise
    if fcntl is not None:
        _LIVE[run_id] = fd
    else:
        os.close(fd)
    return marker


def release_live(run_id: str) -> None:
    """The launch of ``run_id`` ends: drop its liveness lock (closing the descriptor releases the lock)."""
    fd = _LIVE.pop(run_id, None)
    if fd is not None:
        os.close(fd)


def _prove_not_live(runs: Path, run_id: str):
    """Take the run's liveness lock without blocking. Failure means a launcher of this run is alive (or a child still holds the lock)."""
    marker = runs / f".reserved-{run_id}"
    if fcntl is None:
        raise LaunchError("recover", "launch liveness can be proved only on Linux")
    if not os.path.lexists(marker):
        raise LaunchError("recover", f"run {run_id} has no reservation marker to prove liveness against")
    fd = os.open(marker, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        os.close(fd)
        raise LaunchError("recover", f"a launcher of {run_id} is still alive; recovery refuses to touch its work") from None
    return fd


# ---------------------------------------------------------------------------------------------------------------- 4. decision inputs
def authenticate_decision_inputs(trusted: Mapping[str, Any], run006: Path) -> dict[str, Any]:
    """Authenticated RUN-006 bytes: inventory, seal, census result and every worker file. Returns rebuilt day inputs and sealed records."""
    from .s4_runner import rebuild_day_inputs
    inv_raw = _read_authenticated(run006, "inventory.sha256", trusted["run006_inventory_sha256"])
    captured: dict[str, bytes] = {"inventory.sha256": inv_raw}      # exactly the authenticated bytes, for staging (no second read, no TOCTOU)
    listed = {}
    for line in inv_raw.decode("ascii").splitlines():
        digest, name = line.split(" *./", 1)
        listed[name] = digest
    seal_raw = _read_authenticated(run006, "decision-seal.json", trusted["census_decision_seal_sha256"])
    captured["decision-seal.json"] = seal_raw
    if listed.get("decision-seal.json") != trusted["census_decision_seal_sha256"]:
        raise IntegrityFailure("run006", "inventory does not list the pinned decision seal")
    seal = _strict_json(seal_raw)
    result_raw = _read_authenticated(run006, "census-result.json", listed.get("census-result.json", "MISSING"))
    captured["census-result.json"] = result_raw
    result = _strict_json(result_raw)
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
        body_raw = _read_authenticated(run006, rel, listed.get(rel, "MISSING"))
        captured[rel] = body_raw
        body = _strict_json(body_raw)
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
            "capability": result["exact_quantile_capability"], "worker_files": len(bodies), "records_in_chain": count,
            "captured": captured}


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
    raw = sealed_form(path.read_bytes(), trusted["guard_projection_sha256"])
    if raw is None:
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
    if ctx.mode == "PRODUCTION" and not _CONFINED[0]:
        raise LaunchError("values", "production values are read only inside the confined evaluator process")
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
def _fsync_dir(path: Path) -> None:
    if sys.platform == "win32":
        return
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _write_create_only(path: Path, data: bytes) -> str:
    """Write-once publication through the repository's existing exclusive publisher: a private temporary file, fsync, then an exclusive
    hard link to the final name (it fails if the name exists, so nothing is ever overwritten), then read-only and a directory fsync."""
    tmp = path.with_name(f".{path.name}.tmp-{os.getpid()}")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    try:
        os.write(fd, data)
        os.fsync(fd)
    finally:
        os.close(fd)
    try:
        _publish_exclusive(tmp, path)
    except BaseException:
        if os.path.lexists(tmp):
            os.unlink(tmp)
        raise
    os.chmod(path, stat.S_IREAD)
    _fsync_dir(path.parent)
    return _sha(data)


def _rename_directory(source: Path, target: Path) -> None:
    """Publish by renaming a private directory on the same filesystem. On Windows a sharing violation by an indexer or scanner is
    transient, so the rename is retried briefly; a persistent denial is raised unchanged (the audit's WinError 5 evidence is preserved).
    The intended execution filesystem is native ext4, where rename is atomic."""
    import time
    delay = 0.0
    for attempt in range(6 if sys.platform == "win32" else 1):
        try:
            os.rename(source, target)
            return
        except PermissionError:
            if sys.platform != "win32" or attempt == 5:
                raise
            delay += 0.2
            time.sleep(delay)


def run_independent_verifier(staging: Path, mode: str, trusted: Mapping[str, Any], roots: Roots) -> dict[str, Any]:
    """The pinned verifier in a separate isolated process over the staged bytes, every check enabled (unlocked DECOY path only; the locked
    path runs the same verifier under its own read-only Landlock policy)."""
    verifier = _locate_trusted(trusted, "verifier")
    if _sha(verifier.read_bytes()) != trusted["verifier_sha256"] or \
            _sha(_locate_trusted(trusted, "reference_resampler").read_bytes()) != trusted["reference_resampler_sha256"]:
        raise LaunchError("verify", "verifier bytes differ from the bound identity")
    projection = sealed_form(_locate_trusted(trusted, "guard_projection").read_bytes(), trusted["guard_projection_sha256"])
    if projection is None:
        raise LaunchError("verify", "guard projection does not have its pinned identity")
    import tempfile
    with tempfile.TemporaryDirectory(prefix="s4-verify-") as private:       # the authenticated bytes, not whatever the checkout holds
        projection_path = Path(private) / "guard-projection.json"
        projection_path.write_bytes(projection)
        command = [sys.executable, "-I", "-B", str(verifier), "--profile", VERIFIER_PROFILE[mode], str(staging / "result.json"),
                   "--outcomes", str(staging / "verifier-outcomes.json"), "--inputs", str(staging / "verifier-inputs.json"),
                   "--receipt", str(staging / "receipt.json"), "--registry", str(_locate_trusted(trusted, "registry")),
                   "--projection", str(projection_path),
                   "--sealed-decisions", str(Path(roots.run006) / "decision-seal.json")]
        out = subprocess.run(command, capture_output=True, text=True, check=False)
    return parse_verifier_output(out.returncode, out.stdout, out.stderr)


def child_output_digest(*texts: str) -> dict[str, Any]:
    raw = "\x00".join(texts).encode("utf-8", "replace")
    return {"bytes": len(raw), "sha256": _sha(raw)}


def parse_verifier_output(returncode: int, stdout: str, stderr: str) -> dict[str, Any]:
    """The verifier's report. A passing report is the verifier's own summary. Anything else (a failure report, a crash, no report) is reduced to
    its exit code, size and digest: the verifier's text may quote values, so it is kept only in the protected diagnostics (``_diagnostic``)."""
    lines = [line for line in stdout.splitlines() if line.strip()]
    try:
        report = json.loads(lines[-1])
    except (IndexError, json.JSONDecodeError):
        report = None
    if isinstance(report, dict) and report.get("status") == "PASS" and returncode == 0:
        return {"exit_code": returncode, "report": report}
    detail = child_output_digest(stdout, stderr)
    return {"exit_code": returncode, "report": {"status": "FAIL", "error": f"verifier did not pass (exit {returncode}); child output withheld "
                                                                          f"({detail['bytes']} bytes, sha256 {detail['sha256']})"},
            "_diagnostic": {"stdout": stdout, "stderr": stderr}}


def keep_diagnostics(runs: Path, run_id: str, role: str, returncode: int | None, stdout: str, stderr: str) -> dict[str, Any]:
    """Raw child output goes only to a private file under the run's protected diagnostics directory (0700 directory, 0400 file), never into an
    exception message, a failure record, a published report or a log. Returns the size and digest that may be cited."""
    directory = Path(runs) / f".diagnostics-{run_id}"
    try:
        os.mkdir(directory, 0o700)
    except FileExistsError:
        pass
    _write_create_only(directory / f"{role}-{os.getpid()}.json", canonical({"role": role, "returncode": returncode, "stdout": stdout, "stderr": stderr}))
    return child_output_digest(stdout, stderr)


STANDING_VERIFIER_LIMITATIONS = [
    "policy decisions are not recomputed from predictor states (no P0-P4 re-implementation); Audit 001 probe A-POL is the retained evidence",
    "P4 descriptor values and predictor state taxonomy classification are not recomputed",
    "side-restricted V03/V06 decisions are not recomputed (only their identity, side constraint, outcomes and statistics)",
]


# The check inventory of the pinned verifier: every key its PASS summary carries. A report that lacks one has skipped a check (closure audit FC-A3).
REQUIRED_VERIFIER_CHECKS: tuple[str, ...] = (
    "production_bindings_recomputed", "sealed_census_decisions_compared", "conditional_diagnostics_recomputed", "until_1545_variants_recomputed",
    "hindsight_variants_recomputed", "receipt_stream_ids_checked", "bootstrap_comparisons_recomputed", "bootstrap_draws_recomputed",
    "comparison_inventory_checked", "stream_ids_recomputed")


def _verification_passed(verification: Mapping[str, Any], result_sha: str) -> bool:
    report = verification["report"]
    return (verification["exit_code"] == 0 and report.get("status") == "PASS" and report.get("result_sha256") == result_sha
            and report.get("checks_not_performed") == STANDING_VERIFIER_LIMITATIONS)


def launch_manifest(ctx: LaunchContext, trusted: Mapping[str, Any], receipt: Mapping[str, Any], confinement: str) -> dict[str, Any]:
    """Written by the trusted parent (never by a child): what this run is bound to. The bindings are the authenticated receipt's, which the
    receipt gate already proved equal to the independently derived expectations."""
    bindings = dict(receipt["bindings"])
    return {"schema": "IRACS-IR011-S4-LAUNCH-MANIFEST-1", "run_id": ctx.run_id, "mode": ctx.mode, "confinement": confinement,
            "receipt_identity_sha256": ctx.receipt_identity_sha256, "bindings": bindings,
            "bindings_sha256": _sha(canonical(bindings)), "mandatory_files": list(MANDATORY_FILES),
            "protected_files": list(PROTECTED_FILES), "restricted_files": list(RESTRICTED_FILES), "file_classes": dict(FILE_CLASSES),
            "field_scope_sha256": FIELD_SCOPE_SHA256}


def stage_outputs(ctx: LaunchContext, roots: Roots, trusted: Mapping[str, Any], receipt: Mapping[str, Any],
                  files: Mapping[str, bytes], confinement: str) -> tuple[Path, dict[str, str]]:
    """Private ``.staging-<run>`` directory (0700) with the run's files, each written create-only. Exactly the evaluator's three outputs plus
    the receipt are accepted from the caller; the launch manifest is the parent's."""
    expected = {"result.json", "verifier-outcomes.json", "verifier-inputs.json", "receipt.json"}
    if set(files) != expected:
        raise LaunchError("publish", f"staged file set differs from the evaluator contract: {sorted(set(files) ^ expected)}")
    staging = Path(roots.runs) / f".staging-{ctx.run_id}"
    os.mkdir(staging, 0o700)                                              # fails if it exists
    payload = {**files, "launch-manifest.json": canonical(launch_manifest(ctx, trusted, receipt, confinement))}
    return staging, {name: _write_create_only(staging / name, data) for name, data in sorted(payload.items())}


def _strict_load(raw: bytes, what: str) -> Any:
    try:
        return _strict_json(raw)
    except (ValueError, UnicodeDecodeError, IntegrityFailure) as exc:
        raise IntegrityFailure("seal", f"{what} is not strict JSON: {exc}") from None


def cross_check_run(files: Mapping[str, bytes], trusted: Mapping[str, Any], run_id: str, mode: str, confinement: str | None = None) -> dict[str, Any]:
    """Independent cross-check of one run's bytes against expectations the checker derived itself: the whole receipt (class, schema, identity,
    authorization, grants, field scope, every binding), run id, launch manifest, result and verification report must all name the same run,
    receipt, bindings, implementation, verifier and confinement. Used before sealing and when a published run is audited. A set of files that
    agree with each other but not with these expectations is rejected."""
    receipt = _strict_load(files["receipt.json"], "receipt.json")
    manifest = _strict_load(files["launch-manifest.json"], "launch-manifest.json")
    result = _strict_load(files["result.json"], "result.json")
    report = _strict_load(files["verification-report.json"], "verification-report.json")
    expected_public = public_trusted(trusted)
    expected_confinement = "LOCKED" if (mode == "PRODUCTION" or trusted.get("_locked")) else "NONE"
    if confinement is not None and confinement != expected_confinement:
        raise IntegrityFailure("cross_check", f"this run is expected under {expected_confinement} confinement, not {confinement}")
    if receipt.get("receipt_identity_sha256") != receipt_identity(receipt) or receipt.get("class") != RECEIPT_CLASS[mode] \
            or receipt.get("schema") != RECEIPT_SCHEMA or receipt.get("status") != "AUTHORIZED":
        raise IntegrityFailure("cross_check", "receipt is not an authorized receipt of the expected class with a recomputing identity")
    auth = receipt.get("authorization") or {}
    if (auth.get("authorized") is not True or auth.get("role") != "PROJECT_OWNER" or auth.get("approval") != "EXPLICIT_OWNER_WRITTEN_APPROVAL"
            or trusted["owner_authorization_record_sha256"] == "ABSENT"
            or auth.get("authorization_record_sha256") != trusted["owner_authorization_record_sha256"]):
        raise IntegrityFailure("cross_check", "receipt carries no registered owner scoring authorization")
    if list(receipt.get("grants", [])) != list(GRANTS) or receipt.get("field_scope") != FIELD_SCOPE:
        raise IntegrityFailure("cross_check", "receipt grants or field scope differ from the registered scoring scope")
    if receipt.get("run_id") != run_id or not RUN_ID.fullmatch(run_id):
        raise IntegrityFailure("cross_check", "receipt names another run")
    bindings = receipt.get("bindings", {})
    if set(bindings) != set(BINDING_KEYS):
        raise IntegrityFailure("cross_check", "receipt bindings differ from the registered binding set")
    for key in BINDING_KEYS:
        if key == "implementation_commit":
            if not _implementation_matches(bindings[key], mode):
                raise IntegrityFailure("cross_check", "receipt implementation commit is not the checking implementation")
        elif bindings[key] != expected_public[key]:
            raise IntegrityFailure("cross_check", f"receipt binding {key} differs from the independently derived expectation")
    if (manifest.get("schema") != "IRACS-IR011-S4-LAUNCH-MANIFEST-1" or manifest.get("run_id") != run_id or manifest.get("mode") != mode
            or manifest.get("receipt_identity_sha256") != receipt["receipt_identity_sha256"]
            or manifest.get("bindings") != bindings or manifest.get("bindings_sha256") != _sha(canonical(bindings))
            or manifest.get("mandatory_files") != list(MANDATORY_FILES)
            or manifest.get("field_scope_sha256") != FIELD_SCOPE_SHA256 or manifest.get("protected_files") != list(PROTECTED_FILES)
            or manifest.get("restricted_files") != list(RESTRICTED_FILES) or manifest.get("file_classes") != FILE_CLASSES
            or manifest.get("confinement") != expected_confinement):
        raise IntegrityFailure("cross_check", "launch manifest differs from the receipt, run, registered file set or retention classes")
    if (result.get("run_id") != run_id or result.get("launch_mode") != mode or result.get("schema") != RESULT_SCHEMA
            or result.get("scoring_receipt_identity_sha256") != receipt["receipt_identity_sha256"]
            or result.get("receipt_bindings") != bindings or result.get("data_tier") != DATA_TIER[mode]):
        raise IntegrityFailure("cross_check", "result does not name this run, receipt, bindings and data tier")
    reuse = result.get("sealed_decision_reuse", {})
    if reuse.get("decisions_equal_sealed") is not True or reuse.get("records") != trusted["decision_record_count"] \
            or reuse.get("dates") != len(trusted["_calendar"]):
        raise IntegrityFailure("cross_check", "result does not record equality with the sealed decisions")
    verification = report if "exit_code" in report else {"exit_code": None, "report": report}
    if not _verification_passed(verification, _sha(files["result.json"])):
        raise IntegrityFailure("cross_check", "verification report is not a PASS over this result with only the standing limitations")
    performed = verification["report"].get("checks_performed")
    missing_checks = [c for c in REQUIRED_VERIFIER_CHECKS
                      if not isinstance(performed, dict) or type(performed.get(c)) is not int or performed[c] <= 0]
    if missing_checks:
        raise IntegrityFailure("cross_check", f"verification report does not show the pinned verifier's required checks performed: {missing_checks[:5]}")
    if (report.get("verifier_sha256") != trusted["verifier_sha256"] or report.get("profile") != VERIFIER_PROFILE[mode]
            or report.get("run_id") != run_id or report.get("receipt_identity_sha256") != receipt["receipt_identity_sha256"]
            or report.get("outcomes_sha256") != _sha(files["verifier-outcomes.json"])
            or report.get("inputs_sha256") != _sha(files["verifier-inputs.json"])):
        raise IntegrityFailure("cross_check", "verification report is not bound to the pinned verifier, profile, run, receipt and inputs")
    return {"receipt_identity_sha256": receipt["receipt_identity_sha256"], "bindings_sha256": manifest["bindings_sha256"],
            "confinement": expected_confinement}


def _run_snapshot(path: Path, names: tuple[str, ...]) -> tuple[dict[str, bytes], os.stat_result, dict[str, os.stat_result]]:
    """Read exactly ``names`` from a run directory through descriptors: the directory is opened once without following a link, its listing and
    each member are taken relative to that descriptor (``openat2`` beneath it, no link followed), and every test is made on the open object.
    Nothing is resolved by path string after the directory is pinned. The directory must hold those regular files and nothing else."""
    path = Path(path)
    if not _fsafe.available():                                           # Windows decoy tests: the lstat walk
        if not path.is_dir() or path.is_symlink():
            raise IntegrityFailure("seal", f"run directory missing: {path.name}")
        present = {p.name for p in path.iterdir()}
        if present != set(names):
            raise IntegrityFailure("seal", f"run directory file set differs from the mandatory set: {sorted(present ^ set(names))}")
        out, stats = {}, {}
        for name in names:
            st = os.lstat(path / name)
            if not stat.S_ISREG(st.st_mode) or stat.S_ISLNK(st.st_mode):
                raise IntegrityFailure("seal", f"{name} is not a regular file")
            out[name], stats[name] = (path / name).read_bytes(), st
        return out, os.lstat(path), stats
    try:
        root_fd = _fsafe.open_root(path)
    except OSError:
        raise IntegrityFailure("seal", f"run directory missing or not a real directory: {path.name}") from None
    try:
        dir_st = os.fstat(root_fd)
        present = set(os.listdir(root_fd))
        if present != set(names):
            raise IntegrityFailure("seal", f"run directory file set differs from the mandatory set: {sorted(present ^ set(names))}")
        out, stats = {}, {}
        for name in names:
            try:
                fd = _fsafe.open_beneath(root_fd, name)
            except OSError:
                raise IntegrityFailure("seal", f"{name} is not a regular file reachable without a link") from None
            try:
                st = os.fstat(fd)
                if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
                    raise IntegrityFailure("seal", f"{name} is not a regular file with a single name")
                chunks = []
                while chunk := os.read(fd, 1 << 20):
                    chunks.append(chunk)
                out[name], stats[name] = b"".join(chunks), st
            finally:
                os.close(fd)
        return out, dir_st, stats
    finally:
        os.close(root_fd)


def _classify_run_dir(path: Path, names: tuple[str, ...]) -> dict[str, bytes]:
    return _run_snapshot(path, names)[0]


def finalize_publication(ctx: LaunchContext, roots: Roots, trusted: Mapping[str, Any], receipt: Mapping[str, Any], staging: Path,
                         digests: dict[str, str], verification: Mapping[str, Any], confinement: str) -> dict[str, Any]:
    """Verified publication. The verification report is written, every staged byte is re-authenticated against what was written, the run is
    cross-checked against independent expectations, the directory is renamed and re-authenticated again, and only then is the seal written."""
    runs = Path(roots.runs)
    names_before_report = tuple(sorted(digests))
    diagnostic = verification.get("_diagnostic")
    if diagnostic is not None:
        keep_diagnostics(runs, ctx.run_id, "verifier", verification.get("exit_code"), diagnostic.get("stdout", ""), diagnostic.get("stderr", ""))
    verification = {k: v for k, v in verification.items() if k != "_diagnostic"}
    report_bytes = canonical({**verification, "verifier_sha256": trusted["verifier_sha256"], "profile": VERIFIER_PROFILE[ctx.mode],
                              "run_id": ctx.run_id, "receipt_identity_sha256": ctx.receipt_identity_sha256,
                              "outcomes_sha256": digests["verifier-outcomes.json"], "inputs_sha256": digests["verifier-inputs.json"]})
    passed = _verification_passed(verification, digests["result.json"])
    digests["verification-report.json"] = _write_create_only(staging / "verification-report.json", report_bytes)
    try:
        if not passed:
            raise LaunchError("verify", f"independent verification did not pass: {str(verification['report'].get('error', ''))[:200]}")
        staged = _classify_run_dir(staging, tuple(sorted(SEALED_FILES)))
        for name, data in staged.items():                                           # re-authenticate staged bytes before completion
            if _sha(data) != digests[name]:
                raise IntegrityFailure("seal", f"{name} changed between writing and sealing")
        cross_check_run(staged, trusted, ctx.run_id, ctx.mode, confinement)
        final = runs / ctx.run_id
        if os.path.lexists(final):
            raise LaunchError("publish", "final run directory appeared during the run")
        _rename_directory(staging, final)
        _fsync_dir(runs)
        for name, data in _classify_run_dir(final, tuple(sorted(SEALED_FILES))).items():       # and again after the rename
            if _sha(data) != digests[name]:
                raise IntegrityFailure("seal", f"{name} changed during publication")
    except BaseException as exc:
        _record_failure(runs, ctx.run_id, ctx.mode, exc)
        raise
    seal_body = {"schema": "IRACS-IR011-S4-RUN-COMPLETION-SEAL-2", "run_id": ctx.run_id, "mode": ctx.mode, "confinement": confinement,
                 "receipt_identity_sha256": ctx.receipt_identity_sha256, "bindings_sha256": _sha(canonical(receipt["bindings"])),
                 "implementation_commit": receipt["bindings"]["implementation_commit"], "verifier_sha256": trusted["verifier_sha256"],
                 "scoring_manifest_sha256": trusted["scoring_manifest_sha256"], "execution_package_sha256": trusted["execution_package_sha256"],
                 "execution_environment_sha256": trusted["execution_environment_sha256"], "files": dict(sorted(digests.items())),
                 "result_sha256": digests["result.json"], "verification_report_sha256": digests["verification-report.json"],
                 "verification_status": "PASS", "protected_files": list(PROTECTED_FILES), "restricted_files": list(RESTRICTED_FILES),
                 "file_classes": dict(FILE_CLASSES)}
    seal = {**seal_body, "seal_identity_sha256": _sha(canonical(seal_body))}
    _write_create_only(final / "COMPLETION-SEAL.json", canonical(seal))
    os.chmod(final, 0o500 if sys.platform != "win32" else stat.S_IREAD | stat.S_IWRITE | stat.S_IEXEC)
    ledger = write_completion_ledger(runs, ctx.run_id, seal, receipt["receipt_identity_sha256"])
    return {"run_dir": str(final), "seal": seal, "completion": ledger}


def write_completion_ledger(runs: Path, run_id: str, seal: Mapping[str, Any], receipt_identity_sha256: str) -> dict[str, Any]:
    """Completion evidence outside the run directory, written only after the seal and the read-only mode are in place. The same digests are
    returned to the caller, whose written record is the trusted copy; recovery uses the ledger to tell a finished run from an interrupted one."""
    record = {"schema": "IRACS-IR011-S4-COMPLETION-LEDGER-1", "run_id": run_id, "seal_identity_sha256": seal["seal_identity_sha256"],
              "seal_file_sha256": _sha(canonical(dict(seal))), "receipt_identity_sha256": receipt_identity_sha256}
    _write_create_only(Path(runs) / f".completion-{run_id}.json", canonical(record))
    return record


SEAL_KEYS = {"schema", "run_id", "mode", "confinement", "receipt_identity_sha256", "bindings_sha256", "implementation_commit", "verifier_sha256",
             "scoring_manifest_sha256", "execution_package_sha256", "execution_environment_sha256", "files", "result_sha256",
             "verification_report_sha256", "verification_status", "protected_files", "restricted_files", "file_classes", "seal_identity_sha256"}


def verify_completed_run(run_dir: Path, *, trusted: Mapping[str, Any], run_id: str, mode: str, confinement: str | None = None,
                         expected_seal_sha256: str | None = None, reverify: Roots | None = None,
                         require_sealed_modes: bool = True) -> dict[str, Any]:
    """Authenticate a published run against independently derived expectations. A seal is the run's own claim and is never the evidence. The
    run is accepted only when it (1) has the exact mandatory file set, read through descriptors; (2) carries a seal with exactly the registered
    fields, each of which equals what the checker derived from the trusted expectations and from the receipt in the run (receipt identity,
    bindings digest, implementation, verifier, package, environment, confinement, retention classes); (3) passes the full cross-check; (4) is
    sealed on disk (read-only private tree); and (5) is backed by trusted completion evidence from outside the run directory, the seal digest
    that the launcher returned and the owner recorded, and/or an independent re-run of the pinned verifier (``reverify`` roots). With neither,
    nothing is accepted: an unkeyed digest proves integrity relative to a trusted expectation, not authorship."""
    run_dir = Path(run_dir)
    if run_dir.name != run_id or not RUN_ID.fullmatch(run_id):
        raise IntegrityFailure("seal", "run directory name is not the named run id")
    if expected_seal_sha256 is None and reverify is None:
        raise IntegrityFailure("seal", "no trusted completion evidence or independent verification was supplied")
    files, dir_st, file_stats = _run_snapshot(run_dir, MANDATORY_FILES)
    seal = _strict_load(files["COMPLETION-SEAL.json"], "COMPLETION-SEAL.json")
    body = {k: v for k, v in seal.items() if k != "seal_identity_sha256"}
    if (set(seal) != SEAL_KEYS or seal.get("schema") != "IRACS-IR011-S4-RUN-COMPLETION-SEAL-2" or seal.get("seal_identity_sha256") != _sha(canonical(body))
            or seal.get("verification_status") != "PASS" or seal.get("run_id") != run_id or seal.get("mode") != mode):
        raise IntegrityFailure("seal", "completion seal does not have the registered fields, does not recompute, or does not name this run")
    if expected_seal_sha256 is not None and seal["seal_identity_sha256"] != expected_seal_sha256:
        raise IntegrityFailure("seal", "completion seal is not the one recorded as the run's completion outside the run directory")
    if set(seal.get("files", {})) != set(SEALED_FILES) or any(_sha(files[n]) != d for n, d in seal["files"].items()):
        raise IntegrityFailure("seal", "a sealed file differs from its sealed identity, or the sealed set is not the mandatory set")
    checked = cross_check_run({n: files[n] for n in SEALED_FILES}, trusted, run_id, mode, confinement)
    receipt = _strict_load(files["receipt.json"], "receipt.json")
    bindings = receipt["bindings"]
    expected = {"receipt_identity_sha256": receipt["receipt_identity_sha256"], "bindings_sha256": _sha(canonical(bindings)),
                "implementation_commit": bindings["implementation_commit"], "confinement": checked["confinement"],
                "verifier_sha256": trusted["verifier_sha256"], "scoring_manifest_sha256": trusted["scoring_manifest_sha256"],
                "execution_package_sha256": trusted["execution_package_sha256"], "execution_environment_sha256": trusted["execution_environment_sha256"],
                "protected_files": list(PROTECTED_FILES), "restricted_files": list(RESTRICTED_FILES), "file_classes": FILE_CLASSES,
                "result_sha256": _sha(files["result.json"]), "verification_report_sha256": _sha(files["verification-report.json"])}
    for key, value in expected.items():
        if seal.get(key) != value:
            raise IntegrityFailure("seal", f"seal {key} differs from the independently derived expectation")
    if require_sealed_modes and sys.platform != "win32":
        if stat.S_IMODE(dir_st.st_mode) != 0o500 or any(stat.S_IMODE(st.st_mode) & 0o377 for st in file_stats.values()):
            raise IntegrityFailure("seal", "the published run is not sealed on disk (a read-only private directory of read-only private files)")
    if reverify is not None:
        again = run_independent_verifier(run_dir, mode, trusted, reverify)
        if again.get("exit_code") != 0 or again["report"] != json.loads(files["verification-report.json"])["report"]:
            raise IntegrityFailure("seal", "an independent re-run of the pinned verifier does not reproduce the sealed verification report")
    return seal


def verify_published_run(mode: str, roots: Roots, run_id: str, *, expected_seal_sha256: str | None = None, reverify: bool = False) -> dict[str, Any]:
    """Audit a published run by deriving the expectations independently of the run (no input from the run directory). Production is always
    checked as LOCKED; the caller must supply the completion digest recorded outside the run directory and/or ask for the independent re-run."""
    locked = True if mode == "PRODUCTION" else None
    trusted = _load_context_and_trusted(mode, roots, locked=locked, evidence="report")
    expected = "LOCKED" if (mode == "PRODUCTION" or trusted.get("_locked")) else "NONE"
    return verify_completed_run(Path(roots.runs) / run_id, trusted=trusted, run_id=run_id, mode=mode, confinement=expected,
                                expected_seal_sha256=expected_seal_sha256, reverify=roots if reverify else None)



def run_phase(runs: Path, run_id: str) -> str:
    """The exact lifecycle phase of a run id, from what exists on disk (each phase is an interruption point):

      UNUSED                 nothing exists
      RESERVED               only the reservation marker
      STAGED                 a private staging directory (outputs written, not yet renamed)
      POST_RENAME_PRE_SEAL   the final directory exists without a completion seal
      SEALED_UNVERIFIED      a seal exists but the completion ledger does not (killed after the seal, before or at the read-only step)
      COMPLETE               seal and completion ledger exist
      FAILED                 a failure directory exists and no final directory
    """
    runs = Path(runs)
    final, failed = runs / run_id, runs / f"{run_id}.FAILED"
    if os.path.lexists(final):
        if not os.path.lexists(final / "COMPLETION-SEAL.json"):
            return "POST_RENAME_PRE_SEAL"
        return "COMPLETE" if os.path.lexists(runs / f".completion-{run_id}.json") else "SEALED_UNVERIFIED"
    if os.path.lexists(failed):
        return "FAILED"
    if os.path.lexists(runs / f".staging-{run_id}"):
        return "STAGED"
    return "RESERVED" if os.path.lexists(runs / f".reserved-{run_id}") else "UNUSED"


def run_state(runs: Path, run_id: str) -> str:
    """COMPLETE_CANDIDATE only for a run directory with a seal; absence of the completion marker is decisive for everything else."""
    return {"POST_RENAME_PRE_SEAL": "INCOMPLETE_NO_COMPLETION_MARKER", "SEALED_UNVERIFIED": "COMPLETE_CANDIDATE", "COMPLETE": "COMPLETE_CANDIDATE",
            "FAILED": "FAILED", "STAGED": "INTERRUPTED_RESERVED", "RESERVED": "INTERRUPTED_RESERVED", "UNUSED": "UNUSED"}[run_phase(runs, run_id)]


def publish_and_verify(ctx: LaunchContext, roots: Roots, trusted: Mapping[str, Any], receipt: Mapping[str, Any],
                       files: Mapping[str, bytes], verify: Callable[..., dict[str, Any]] | None = None) -> dict[str, Any]:
    """Unlocked DECOY publication. ``verify`` may replace the verifier only for an unlocked DECOY launch (a test hook); the PRODUCTION
    path has no such parameter and ``launch`` refuses it unconditionally."""
    require_launch_context(ctx, ctx.mode)
    if verify is not None and (ctx.mode != "DECOY" or trusted.get("_locked")):
        raise LaunchError("verifier", "the verifier cannot be substituted outside an unlocked DECOY test")
    staging, digests = stage_outputs(ctx, roots, trusted, receipt, files, "NONE")
    try:
        verification = (verify or run_independent_verifier)(staging, ctx.mode, trusted, roots)
    except Exception as exc:                                             # a verifier crash keeps its evidence
        verification = {"exit_code": None, "report": {"status": "FAIL", "error": repr(exc)[:300]}}
    except BaseException as exc:                                         # an interruption keeps its evidence and writes no seal
        _record_failure(Path(roots.runs), ctx.run_id, ctx.mode, exc)
        raise
    return finalize_publication(ctx, roots, trusted, receipt, staging, digests, verification, "NONE")


# ---------------------------------------------------------------------------------------------------------------- entry points
def _load_context_and_trusted(mode: str, roots: Roots, locked: bool | None = None, evidence: str = "enforce") -> dict[str, Any]:
    trusted = derive_trusted(mode, roots, locked=locked, evidence=evidence)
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


def dry_launch(mode: str, receipt: Mapping[str, Any] | None, run_id: str, roots: Roots | None = None, *,
               locked: bool | None = None) -> dict[str, Any]:
    """Every authentication step that needs no value byte, then stop. The receipt verdict is recorded; refusal does not stop the
    outcome-free checks, and acceptance does not read values. Raises on any integrity failure. Evidence statuses are reported, not
    enforced, so the preflight that later evidence needs can be produced."""
    with _operation_lock(mode, "dry launch"):
        return _dry_launch(mode, receipt, run_id, roots, locked)


def _dry_launch(mode: str, receipt: Mapping[str, Any] | None, run_id: str, roots: Roots | None, locked: bool | None) -> dict[str, Any]:
    roots = roots or production_roots()
    reads_before = value_reads()
    conflicts = _reservation_conflicts(Path(roots.runs), run_id) if Path(roots.runs).exists() else []
    trusted = _load_context_and_trusted(mode, roots, locked, evidence="report")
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
        "schema": "IRACS-IR011-S4-DRY-LAUNCH-2", "mode": mode, "run_id": run_id, "run_id_conflicts": conflicts,
        "stopped": "BEFORE_THE_FIRST_VALUE_READ", "value_files_read": 0, "receipt": receipt_verdict,
        "trusted_expectations": public_trusted(trusted), "evidence_status": trusted["_evidence"],
        "environment": trusted.get("_environment"),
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


def launch(mode: str, receipt: Mapping[str, Any], run_id: str, roots: Roots | None = None, *, confinement: str | None = None,
           verify: Callable[..., dict[str, Any]] | None = None) -> dict[str, Any]:
    """The only path that reads values. PRODUCTION: fixed roots from the registered configuration, locked execution, the pinned verifier and
    nothing else, always; the parameters that would change any of those are refused here. Without the registered owner record and an
    AUTHORIZED receipt bound to it, it stops at the evidence or receipt gate, before any value read and before any run is reserved. A PRODUCTION
    launch on the deployed checkout holds the shared operations lock for its whole duration (a refresh or another operation is refused)."""
    with _operation_lock(mode, "launch"):
        return _launch(mode, receipt, run_id, roots, confinement, verify)


def _launch(mode: str, receipt: Mapping[str, Any], run_id: str, roots: Roots | None, confinement: str | None,
            verify: Callable[..., dict[str, Any]] | None) -> dict[str, Any]:
    if mode == "PRODUCTION":
        if verify is not None:
            raise LaunchError("verifier", "the production verifier cannot be substituted")
        if roots is not None or confinement not in (None, "LOCKED"):
            raise LaunchError("roots", "production roots and the locked confinement are fixed by the registered configuration")
        roots, confinement = production_roots(), "LOCKED"
    else:
        confinement = confinement or "NONE"
        if roots is None or confinement not in ("NONE", "LOCKED") or (verify is not None and confinement != "NONE"):
            raise LaunchError("mode", "a DECOY launch needs decoy roots; a verifier hook is allowed only without confinement")
    if not RUN_ID.fullmatch(str(run_id)):
        raise LaunchError("run_id", "run id is not S4-RUN-nnn")
    locked = confinement == "LOCKED"
    if locked:
        _check_fixed_roots(roots)
    trusted = _load_context_and_trusted(mode, roots, locked)                      # 2: trusted expectations and evidence (no mutation)
    ctx = authenticate_receipt(mode, receipt, trusted, run_id)                    # 3: receipt gate
    steps = _outcome_free_steps(mode, roots, trusted)                             # 4-6: every identity before any outcome load
    conflicts = _reservation_conflicts(Path(roots.runs), run_id) if Path(roots.runs).exists() else []
    if conflicts:
        raise LaunchError("run_id", f"run id already used: {conflicts}")          # refused before any output is created or changed
    reserve_run(Path(roots.runs), run_id)                                         # 1: the first mutation, after every authentication
    try:
        if locked:
            from .s4_locked import run_locked
            return run_locked(ctx, receipt, trusted, steps, roots)
        return _run_unlocked(ctx, receipt, trusted, steps, roots, verify)
    except BaseException as exc:                                                  # interruption, OS error or integrity failure
        _record_failure(Path(roots.runs), run_id, mode, exc)
        raise
    finally:
        release_live(run_id)


def _check_fixed_roots(roots: Roots) -> None:
    """The roots of a locked launch exist and are private. PRODUCTION: the dedicated-account deployment is admitted in ``derive_trusted``
    (``s4_deploy.measure_deployment``), which also covers ownership, ancestors, ACLs, mounts and aliases. A DECOY launch: each root is a real
    directory owned by the launching account with no group or other access bit and no ACL."""
    if _is_fixed(roots):
        return
    for name in ("run006", "values", "runs", "work"):
        path = getattr(roots, name)
        try:
            if path is None:
                raise OSError(f"{name} root is not set")
            _fsafe.check_private_root(Path(path))
        except OSError as exc:
            raise LaunchError("roots", f"fixed root {name} is not an existing private directory: {exc}") from None


def recover_interrupted(roots: Roots, run_id: str, *, mode: str | None = None) -> dict[str, Any]:
    """Audited recovery after a crash or kill. Order, and why:

      1. The run's liveness lock is taken without blocking. If a launcher of the run is alive recovery refuses (nothing is touched).
      2. Every process that belongs to the run (the evaluator and the verifier children, found by their private work-area path and by the
         sessions they started) is stopped and then PROVEN gone by a scan. Protected work is never removed or moved while a child lives.
      3. By phase: RESERVED and STAGED are preserved as ``<run>.FAILED``; POST_RENAME_PRE_SEAL (killed between the final rename and the seal)
         is preserved as ``<run>.FAILED``; SEALED_UNVERIFIED (killed after the seal) is independently re-verified and, only if it verifies, finished
         (read-only mode and completion ledger), otherwise preserved as ``<run>.FAILED``. COMPLETE and FAILED runs are refused.
      4. The private work area, which holds the staged input copies, is removed only after step 2.

    The reservation marker and every failure artifact stay; protected exports stay private; there is no automatic retry and no completion marker
    is ever created for a run that did not finish and verify."""
    with _operation_lock(mode or ("DECOY" if roots.decoy is not None else "PRODUCTION"), "recovery"):
        return _recover_interrupted(roots, run_id, mode)


def _recover_interrupted(roots: Roots, run_id: str, mode: str | None) -> dict[str, Any]:
    runs = Path(roots.runs)
    phase = run_phase(runs, run_id)
    if phase in ("UNUSED", "COMPLETE", "FAILED"):
        raise LaunchError("recover", f"run {run_id} is {run_state(runs, run_id)} ({phase}), not an interrupted run")
    mode = mode or ("DECOY" if roots.decoy is not None else "PRODUCTION")
    lock_fd = _prove_not_live(runs, run_id)
    try:
        from .s4_locked import stop_and_prove_children
        work = Path(roots.work) / run_id if roots.work else None
        children = stop_and_prove_children(work) if work is not None else []
        final, staging, failed = runs / run_id, runs / f".staging-{run_id}", runs / f"{run_id}.FAILED"
        outcome = {"run_id": run_id, "phase_found": phase, "children_stopped": children}
        if phase == "SEALED_UNVERIFIED":
            verdict = _finish_or_quarantine_sealed(roots, run_id, mode, runs, final, failed)
            outcome.update(verdict)
        else:
            if phase == "POST_RENAME_PRE_SEAL":
                os.chmod(final, 0o700)
                os.rename(final, failed)
            elif phase == "STAGED":
                os.rename(staging, failed)
            else:
                os.mkdir(failed, 0o700)
            _attach_diagnostics(runs, run_id, failed)
            _write_create_only(failed / "FAILURE.json", canonical({
                "schema": "IRACS-IR011-S4-RUN-FAILURE-1", "run_id": run_id, "mode": mode, "completed": False, "stage": f"INTERRUPTED_RECOVERED_{phase}",
                "children_stopped_proof": children,
                "reason": "the launch was killed or lost; this directory preserves what existed; no completion marker was or will be written; "
                          "owner action is required before any retry (a new run id)"}))
        work_removed = False
        if work is not None and os.path.lexists(work):
            import shutil
            for dirpath, _dirs, _files in os.walk(work):
                os.chmod(dirpath, 0o700)
            shutil.rmtree(work)
            work_removed = not work.exists()
        outcome.update({"state": run_state(runs, run_id), "phase_after": run_phase(runs, run_id), "work_area_removed": work_removed})
        return outcome
    finally:
        os.close(lock_fd)


def _finish_or_quarantine_sealed(roots: Roots, run_id: str, mode: str, runs: Path, final: Path, failed: Path) -> dict[str, Any]:
    """A seal exists without the completion ledger. It is finished only after an independent re-derivation of the expectations and an
    independent re-run of the pinned verifier accept it; otherwise the whole directory is preserved as a failure, never deleted."""
    try:
        locked = True                                               # PRODUCTION is always locked; a DECOY run says which expectations to derive
        if mode != "PRODUCTION":
            try:
                locked = json.loads((final / "launch-manifest.json").read_bytes()).get("confinement") == "LOCKED"
            except (OSError, ValueError):
                locked = False
        trusted = _load_context_and_trusted(mode, roots, locked=locked, evidence="report")
        seal = verify_completed_run(final, trusted=trusted, run_id=run_id, mode=mode, require_sealed_modes=False, reverify=roots,
                                    confinement="LOCKED" if locked else "NONE")
    except (IntegrityFailure, LaunchError, OSError, ValueError, KeyError) as exc:
        os.chmod(final, 0o700)
        os.rename(final, failed)
        _write_create_only(failed / "FAILURE.json", canonical({
            "schema": "IRACS-IR011-S4-RUN-FAILURE-1", "run_id": run_id, "mode": mode, "completed": False, "stage": "SEAL_NOT_VERIFIED",
            "error_type": type(exc).__name__, "reason": "a seal was found without completion evidence and did not verify; preserved unchanged"}))
        return {"sealed_run": "QUARANTINED_NOT_VERIFIED"}
    os.chmod(final, 0o500 if sys.platform != "win32" else stat.S_IREAD | stat.S_IWRITE | stat.S_IEXEC)
    for name in MANDATORY_FILES:
        os.chmod(final / name, stat.S_IREAD)
    write_completion_ledger(runs, run_id, seal, seal["receipt_identity_sha256"])
    return {"sealed_run": "VERIFIED_AND_FINISHED", "seal_identity_sha256": seal["seal_identity_sha256"]}


def _attach_diagnostics(runs: Path, run_id: str, failed: Path) -> None:
    diagnostics = Path(runs) / f".diagnostics-{run_id}"
    if os.path.lexists(diagnostics) and not os.path.lexists(failed / "diagnostics"):
        os.rename(diagnostics, failed / "diagnostics")


def _safe_error(exc: BaseException) -> str:
    """Only messages this code wrote (launch, integrity and interruption errors) are recorded; anything else is reduced to its type, size and
    digest, because an arbitrary exception may quote a value."""
    if isinstance(exc, (LaunchError, KeyboardInterrupt)):
        return str(exc)[:500]
    detail = child_output_digest(str(exc))
    return f"{type(exc).__name__}: message withheld ({detail['bytes']} bytes, sha256 {detail['sha256']})"


def _record_failure(runs: Path, run_id: str, mode: str, exc: BaseException) -> None:
    """Failed or interrupted run: keep the evidence, write FAILURE.json, never a completion seal. Best effort; marker absence stays decisive.
    A run that already holds a seal is never renamed or failed (it stays a candidate that must verify); a note records the interruption."""
    try:
        final, failed, staging = runs / run_id, runs / f"{run_id}.FAILED", runs / f".staging-{run_id}"
        if os.path.lexists(final / "COMPLETION-SEAL.json"):
            if not os.path.lexists(runs / f".post-seal-note-{run_id}.json"):
                _write_create_only(runs / f".post-seal-note-{run_id}.json", canonical({
                    "schema": "IRACS-IR011-S4-POST-SEAL-NOTE-1", "run_id": run_id, "error_type": type(exc).__name__,
                    "reason": "an error occurred after the completion seal was written; the run is a candidate only until it is verified"}))
            return
        if os.path.lexists(final) and not os.path.lexists(failed):
            os.chmod(final, 0o700)
            os.rename(final, failed)
        elif os.path.lexists(staging) and not os.path.lexists(failed):
            os.rename(staging, failed)
        if not os.path.lexists(failed):
            os.mkdir(failed, 0o700)
        _attach_diagnostics(runs, run_id, failed)
        if not os.path.lexists(failed / "FAILURE.json"):
            _write_create_only(failed / "FAILURE.json", canonical({
                "schema": "IRACS-IR011-S4-RUN-FAILURE-1", "run_id": run_id, "mode": mode, "completed": False,
                "stage": getattr(exc, "stage", type(exc).__name__), "error_type": type(exc).__name__, "error": _safe_error(exc),
                "value_files_read_in_process": value_reads(),
                "reason": "the launch stopped or was interrupted; owner action is required before any retry (a new run id)"}))
    except OSError:
        pass


def _run_unlocked(ctx: LaunchContext, receipt: Mapping[str, Any], trusted: Mapping[str, Any], steps: Mapping[str, Any], roots: Roots,
                  verify: Callable[..., dict[str, Any]] | None) -> dict[str, Any]:
    """In-process evaluation for unlocked DECOY launches only (test regression on any platform). It never runs for PRODUCTION."""
    from .seqdecision_engine import run_evaluation
    if ctx.mode != "DECOY":
        raise LaunchError("mode", "unlocked execution is never used for PRODUCTION")
    decisions = steps["decisions"]
    gate_cells, diag_cells = load_values(ctx, steps["entries"], Path(roots.values), trusted["value_contract"], decisions["calendar"])
    result = evaluate_run(ctx, receipt, steps, gate_cells, diag_cells, trusted)
    files = {"result.json": canonical(result), "verifier-outcomes.json": canonical(export_outcomes(gate_cells, diag_cells)),
             "verifier-inputs.json": canonical(export_inputs(decisions["data"])), "receipt.json": canonical(dict(receipt))}
    return publish_and_verify(ctx, roots, trusted, receipt, files, verify)


def evaluate_run(ctx: LaunchContext, receipt: Mapping[str, Any], steps: Mapping[str, Any], gate_cells, diag_cells,
                 trusted: Mapping[str, Any]) -> dict[str, Any]:
    from .seqdecision_engine import run_evaluation
    decisions = steps["decisions"]
    return run_evaluation(
        decisions["data"], gate_cells, steps["cfg"], steps["registration"], steps["registration_hash"], steps["registry"]["streams"],
        steps["guards"], preflight=steps["preflight"], tier=STREAM_TIER, schema=RESULT_SCHEMA, data_tier=DATA_TIER[ctx.mode],
        historical=ctx.mode == "PRODUCTION", launch_context=ctx, decision_gate=steps["gate"], until_1545_cells=diag_cells,
        guard_provenance=steps["guard_provenance"],
        extra={"run_id": ctx.run_id, "launch_mode": ctx.mode, "scoring_receipt_identity_sha256": ctx.receipt_identity_sha256,
               "receipt_bindings": dict(receipt["bindings"]),
               "sealed_decision_reuse": {"seal_file_sha256": decisions["seal_raw_sha256"], "records": len(decisions["sealed_records"]),
                                         "decisions_equal_sealed": True, "dates": len(decisions["calendar"])}})
