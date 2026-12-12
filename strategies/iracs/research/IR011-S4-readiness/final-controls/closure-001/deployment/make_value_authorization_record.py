#!/usr/bin/env python3
"""Make the owner's value-provisioning authorization record from the unsigned draft. Outcome-free; needs no privilege; never writes the draft.

  python3 make_value_authorization_record.py --owner "NAME" --approved-at-utc 2026-12-12T20:15:00Z --output NEW_RECORD.json [--valid-hours 24]

The OWNER supplies the actual identity and the actual approval time; nothing is defaulted from the clock. The record is the draft with exactly four
fields changed (status, owner, authorized_at_utc, valid_until_utc = approved time + valid-hours, default 24, at most 72). Every other field stays
byte-for-byte what the draft binds, and stage_inputs.py recomputes them at use. The draft must still be the published unsigned draft. Output is
created exclusively (an existing file is never overwritten).
"""
import argparse
import hashlib
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
DRAFT = HERE / "value-provisioning-authorization-DRAFT-unsigned.json"
DRAFT_SHA256 = "3a6ec6073dddf6c586da21b476280b400fe2183959defd53d3bdd0ea0ee56113"
CHANGED = ("authorized_at_utc", "owner", "status", "valid_until_utc")


def fail(message: str) -> None:
    raise SystemExit(f"STOP: {message}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--owner", required=True)
    ap.add_argument("--approved-at-utc", required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--valid-hours", type=int, default=24)
    ap.add_argument("--draft", default=str(DRAFT))
    a = ap.parse_args()
    raw = Path(a.draft).read_bytes()
    if hashlib.sha256(raw).hexdigest() != DRAFT_SHA256:
        fail("the draft is not the published unsigned draft (digest differs); the draft is never edited")
    draft = json.loads(raw)
    if draft.get("status") != "DRAFT_NOT_AUTHORIZED" or draft.get("owner") or draft.get("authorized_at_utc") or draft.get("valid_until_utc"):
        fail("the draft is not unsigned")
    owner = a.owner.strip()
    if not owner or len(owner) > 200 or any(ord(c) < 32 for c in owner):
        fail("the owner identity must be a non-empty single-line name (at most 200 characters)")
    if not 1 <= a.valid_hours <= 72:
        fail("the validity window must be between 1 and 72 hours")
    try:
        approved = datetime.fromisoformat(a.approved_at_utc.replace("Z", "+00:00"))
    except ValueError:
        fail("--approved-at-utc must be an ISO 8601 time such as 2026-12-12T20:15:00Z")
    if approved.tzinfo is None:
        fail("--approved-at-utc must carry a time zone (use a trailing Z for UTC)")
    approved = approved.astimezone(timezone.utc)
    now = datetime.now(timezone.utc)
    if approved > now:
        fail("the approval time is in the future")
    until = approved + timedelta(hours=a.valid_hours)
    if until <= now:
        fail("the validity window has already ended; supply the real, recent approval time")
    record = dict(draft)
    record.update(status="AUTHORIZED", owner=owner, authorized_at_utc=approved.strftime("%Y-%m-%dT%H:%M:%SZ"),
                  valid_until_utc=until.strftime("%Y-%m-%dT%H:%M:%SZ"))
    changed = sorted(k for k in record if record[k] != draft.get(k))
    if changed != sorted(CHANGED):
        fail(f"internal check: expected exactly {CHANGED} to change, got {changed}")
    data = (json.dumps(record, indent=1, sort_keys=True) + "\n").encode("ascii", "strict")
    try:
        with open(a.output, "xb") as handle:                   # exclusive: an existing file is never overwritten
            handle.write(data)
    except FileExistsError:
        fail(f"{a.output} already exists; a record is never overwritten (choose a new name)")
    print(json.dumps({"output": a.output, "sha256": hashlib.sha256(data).hexdigest(), "changed_fields": changed, "status": "AUTHORIZED",
                      "owner": owner, "authorized_at_utc": record["authorized_at_utc"], "valid_until_utc": record["valid_until_utc"],
                      "draft_unchanged_sha256": DRAFT_SHA256}, indent=1))


if __name__ == "__main__":
    sys.exit(main())
