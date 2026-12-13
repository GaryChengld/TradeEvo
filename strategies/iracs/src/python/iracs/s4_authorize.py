"""IR011-S4 owner-gated receipt assembly and the restricted service-account entry (closeout AC-A5).

Three commands, all for the ONE registered run (``REGISTERED_RUN_ID``), all outcome-free until the launcher itself reads values:

  bindings   Report the independently derived bindings (identities and hashes only) that the owner's record must name, with the status of each
             evidence item. The service-owned home is closed to the owner, so this is how the owner learns the exact values to bind.

  assemble   Under the shared operations lock, derive every trusted expectation independently of any receipt (fixed production roots, pinned
             identities, recomputation, deployment measurement, Git ancestry), require the owner's scoring authorization record (the exact
             authenticated bytes, parsed, bound to the one approval commit that introduced it), build the canonical receipt from the
             trusted expectations, authenticate that receipt through the launcher's real receipt gate and the scoring-class validator, and only
             then write it create-only into the service home. Without an owner record it refuses and writes nothing.
  launch     Read that receipt from the service home (no-follow, owned by the service account, closed to group and other), require its bytes to be
             canonical, and call ``launch`` (which authenticates it again against freshly derived expectations before it reserves a run id).

The receipt is deterministic from the trusted state and the owner's record. It carries no authority of its own: any change to a binding, to the
record or to the deployed code changes the expectations and the launcher refuses it.

The entry (``tools/s4_service_entry.py``) accepts exactly ``assemble|launch S4-RUN-001``, runs only from the deployed immutable checkout, only as
the registered service account, with a minimal environment, isolated Python and no terminal, and takes no root, path, code or receipt from its
caller. That makes the intended invocation narrow; it is not a security boundary against an interactive process that already runs as the service
UID (the OS ownership of the layout and the owner's own escalation are the boundary; root and the owner stay trusted).
"""
from __future__ import annotations

import json
import os
import stat
from pathlib import Path
from typing import Any, Mapping

from . import s4_launcher as L
from . import s4_trust
from .s3_broker import canonical
from .s3_receipts import ReceiptError, receipt_identity

RECEIPT_NAME = "authorized-receipt-{run_id}.json"
MAX_RECEIPT_BYTES = 1 << 20
ENTRY_COMMANDS = ("bindings", "assemble", "launch")
# The only environment the entry accepts (the owner's wrapper starts it with ``env -i``). Anything else, including interpreter, loader, Git or
# tool-selection variables, refuses the invocation: the caller cannot choose code, roots or behaviour through the environment.
ENTRY_ENV = ("HOME", "PATH", "LANG", "LC_ALL", "PYTHONDONTWRITEBYTECODE", "PYTHONNOUSERSITE")


_IN_ENTRY = [False]       # set only while ``run_entry`` executes a command it has validated


class AuthorizeError(RuntimeError):
    """The assembly or the entry refused. Nothing was written and no run was reserved by this module."""


def receipt_path(home: Path, run_id: str) -> Path:
    return Path(home) / RECEIPT_NAME.format(run_id=run_id)


def build_receipt(trusted: Mapping[str, Any], run_id: str, implementation_commit: str | None = None) -> dict[str, Any]:
    """The canonical AUTHORIZED receipt for ``run_id``, from the trusted expectations only. The caller must have authenticated it.

    ``implementation_commit`` is the commit the owner's record approved. It can be an ancestor of the commit the launcher is running (the record is
    added in its own approval commit after the bindings were read), so the receipt carries the record's commit, never the current HEAD."""
    record_sha = trusted["owner_authorization_record_sha256"]
    receipt = {"schema": L.RECEIPT_SCHEMA, "class": L.RECEIPT_CLASS["PRODUCTION"], "status": "AUTHORIZED", "run_id": run_id,
               "authorization": {"authorized": True, "role": "PROJECT_OWNER", "approval": "EXPLICIT_OWNER_WRITTEN_APPROVAL",
                                 "authorization_record_sha256": record_sha},
               "grants": list(L.GRANTS), "field_scope": L.FIELD_SCOPE,
               "bindings": {**L.public_trusted(trusted), **({"implementation_commit": implementation_commit} if implementation_commit else {})},
               "purpose": "Authorized S4 scoring receipt for the one registered run, assembled from the owner's record and independently derived "
                          "expectations. It carries no authority beyond what the launcher re-derives."}
    receipt["receipt_identity_sha256"] = receipt_identity(receipt)
    return receipt


def assemble_from_trusted(trusted: Mapping[str, Any], run_id: str, home: Path, *,
                          implementation_ok=None) -> dict[str, Any]:
    """The assembly core on already-derived trusted expectations (tests pass invented ones). It requires the owner's record and writes only a
    receipt that the launcher's receipt gate and the scoring-class validator both accept."""
    from .s4_receipts import require_scoring_authority
    if run_id != L.REGISTERED_RUN_ID:
        raise AuthorizeError(f"only the registered run {L.REGISTERED_RUN_ID} can be assembled")
    if trusted.get("_mode") not in (None, "PRODUCTION") or trusted.get("owner_authorization_record_sha256") in (None, "ABSENT"):
        raise AuthorizeError("no owner scoring authorization record exists for this run: nothing is assembled")
    try:                                                   # the commit the owner approved, from the exact authenticated record bytes
        approved = s4_trust.parse_owner_authorization(L._evidence_bytes(trusted, "owner_authorization")).get("implementation_commit")
    except (s4_trust.TrustError, L.IntegrityFailure) as exc:
        raise AuthorizeError(f"the owner scoring authorization record cannot be read: {exc}") from None
    receipt = build_receipt(trusted, run_id, approved if isinstance(approved, str) else None)
    try:                                                   # the launcher's own gates re-check that commit: an ancestor of HEAD, implementation paths unchanged
        L.authenticate_receipt("PRODUCTION", receipt, trusted, run_id, implementation_ok=implementation_ok)
        require_scoring_authority(receipt, trusted, run_id=run_id, schema=L.RECEIPT_SCHEMA, grants=list(L.GRANTS), field_scope=L.FIELD_SCOPE,
                                  binding_keys=L.BINDING_KEYS,
                                  implementation_ok=implementation_ok or (lambda commit: L._implementation_matches(commit, "PRODUCTION")))
    except (ReceiptError, L.IntegrityFailure) as exc:
        raise AuthorizeError(f"the receipt does not authenticate against the independently derived expectations: {exc}") from None
    raw = canonical(receipt)
    target = receipt_path(home, run_id)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
    try:
        fd = os.open(target, flags, 0o600)
    except FileExistsError:
        raise AuthorizeError(f"{target.name} already exists: a receipt is create-only and never replaced") from None
    try:
        os.write(fd, raw)
        os.fsync(fd)
    finally:
        os.close(fd)
    return {"receipt": str(target), "receipt_sha256": L._sha(raw), "receipt_identity_sha256": receipt["receipt_identity_sha256"],
            "owner_authorization_record_sha256": trusted["owner_authorization_record_sha256"]}


def load_receipt(home: Path, run_id: str, *, service_uid: int | None = None) -> dict[str, Any]:
    """Read the assembled receipt without following links; refuse anything but a canonical receipt file the service account owns privately."""
    target = receipt_path(home, run_id)
    try:
        fd = os.open(target, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0))
    except OSError as exc:
        raise AuthorizeError(f"{target.name} cannot be opened (assemble it first): {exc.strerror or exc}") from None
    try:
        info = os.fstat(fd)
        owner = os.geteuid() if service_uid is None else service_uid
        if not stat.S_ISREG(info.st_mode) or info.st_uid != owner or info.st_mode & 0o077 or info.st_nlink != 1 or info.st_size > MAX_RECEIPT_BYTES:
            raise AuthorizeError(f"{target.name} is not a private single-name regular file owned by the service account")
        raw = b""
        while len(raw) <= MAX_RECEIPT_BYTES:
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            raw += chunk
    finally:
        os.close(fd)
    try:
        receipt = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise AuthorizeError(f"{target.name} is not JSON") from None
    if not isinstance(receipt, dict) or canonical(receipt) != raw:
        raise AuthorizeError(f"{target.name} is not in canonical form")
    return receipt


def service_home() -> Path:
    return Path(L.production_spec()["service_account"]["home"])


def _require_entry(what: str) -> None:
    """Defence in depth, not a security boundary (Python cannot stop code that already runs as the service account): the production helpers refuse
    to run unless the pinned entry validated this invocation in this process."""
    if not _IN_ENTRY[0]:
        raise AuthorizeError(f"{what} runs only through the restricted service entry (tools/s4_service_entry.py), not by direct invocation")


def report_bindings(run_id: str) -> dict[str, Any]:
    """The expectations the launcher derived on its own for the registered run, as the owner's record must bind them. Identities and hashes only;
    evidence is reported, not enforced, so it works before the owner's record, the preflight copy and the matrix are all in place."""
    _require_entry("the bindings report")
    if run_id != L.REGISTERED_RUN_ID:
        raise AuthorizeError(f"only the registered run {L.REGISTERED_RUN_ID} has bindings")
    with L._operation_lock("PRODUCTION", "bindings report"):
        roots = L.production_roots()
        L._check_fixed_roots(roots)
        trusted = L._load_context_and_trusted("PRODUCTION", roots, True, evidence="report")
        return {"bindings": L.public_trusted(trusted), "grants": list(L.GRANTS),
                "evidence_status": {name: row["status"] for name, row in trusted["_evidence"].items()},
                "the_record_binds_every_key_except": "owner_authorization_record_sha256"}


def assemble_authorized_receipt(run_id: str, *, home: Path | None = None) -> dict[str, Any]:
    """Production assembly: shared lock, fixed roots, trusted expectations derived with the full evidence enforced, then the core. ``home`` exists
    for the invented-tree tests; the entry never passes it."""
    _require_entry("receipt assembly")
    with L._operation_lock("PRODUCTION", "receipt assembly"):
        roots = L.production_roots()
        L._check_fixed_roots(roots)
        trusted = L._load_context_and_trusted("PRODUCTION", roots, True)
        return assemble_from_trusted(trusted, run_id, home or service_home())


def launch_authorized(run_id: str, *, launcher=None, home: Path | None = None) -> dict[str, Any]:
    """Production launch of the assembled receipt: the launcher authenticates it against freshly derived expectations before anything else."""
    _require_entry("the authorized launch")
    if run_id != L.REGISTERED_RUN_ID:
        raise AuthorizeError(f"only the registered run {L.REGISTERED_RUN_ID} can be launched")
    with L._operation_lock("PRODUCTION", "authorized launch"):
        receipt = load_receipt(home or service_home(), run_id)
        return (launcher or L.launch)("PRODUCTION", receipt, run_id)


def check_entry(argv: list[str], environ: Mapping[str, str], *, spec: Mapping[str, Any], euid: int, egid: int, stdin_is_tty: bool,
                entry_file: Path, isolated: bool, realpath=os.path.realpath) -> tuple[str, str]:
    """The restricted invocation: exactly ``<assemble|launch> <registered run id>``, run from the deployed immutable checkout as the registered
    service account, with a minimal environment, isolated Python and no terminal. Returns (command, run id) or raises ``AuthorizeError``."""
    if len(argv) != 3 or argv[1] not in ENTRY_COMMANDS or argv[2] != L.REGISTERED_RUN_ID:
        raise AuthorizeError(f"usage: s4_service_entry.py {'|'.join(ENTRY_COMMANDS)} {L.REGISTERED_RUN_ID} (no other argument, root, path or code)")
    account = spec["service_account"]
    if euid == 0 or (euid, egid) != (account["uid"], account["gid"]):
        raise AuthorizeError(f"the entry runs only as the registered service account {account['name']} ({account['uid']}:{account['gid']})")
    expected = Path(spec["code"]) / "strategies/iracs/tools/s4_service_entry.py"
    if Path(entry_file) != expected or Path(realpath(entry_file)) != expected:
        raise AuthorizeError(f"the entry runs only from the immutable deployed checkout {expected}")
    stray = sorted(set(environ) - set(ENTRY_ENV))
    if stray:
        raise AuthorizeError(f"the environment carries variables other than {list(ENTRY_ENV)}: {stray}")
    if environ.get("HOME") != account["home"]:
        raise AuthorizeError("HOME is not the registered service home")
    if stdin_is_tty:
        raise AuthorizeError("the entry is noninteractive: standard input must not be a terminal")
    if not isolated:
        raise AuthorizeError("Python must run isolated (-I)")
    return argv[1], argv[2]


def run_entry(argv: list[str], environ: Mapping[str, str], **checks: Any) -> dict[str, Any]:
    """Validate the invocation, run the one command, and report outcome-free identities only."""
    command, run_id = check_entry(argv, environ, **checks)
    _IN_ENTRY[0] = True
    try:
        if command == "bindings":
            return {"command": command, "run_id": run_id, **report_bindings(run_id)}
        if command == "assemble":
            return {"command": command, "run_id": run_id, **assemble_authorized_receipt(run_id)}
        done = launch_authorized(run_id)
    finally:
        _IN_ENTRY[0] = False
    seal = done.get("seal") or {}
    return {"command": command, "run_id": run_id, "run_dir": done.get("run_dir"), "seal_identity_sha256": seal.get("seal_identity_sha256")}
