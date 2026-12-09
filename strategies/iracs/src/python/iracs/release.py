"""Content-addressed, restartable support-only phase journal."""
from pathlib import Path

from .artifacts import canonical, publish, read_verified, sha
from .calendar import CLOCKS, Session, check_dates
from .data import DELAY, PRIMARY
from .support import HORIZONS, VERSION

SCHEMA = "IRACS-SUPPORT-PHASE-0.1"
PHASES = ("SEAL", "DECIDE", "OPEN", "RELEASE")
DECISION_SCHEMA = "IRACS-AVAILABILITY-0.1"


def require_digest(value):
    if type(value) is not str or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
        raise ValueError("expected lowercase SHA-256")
    return value


def validate_support(records, day, contract):
    if [row.get("minute") for row in records] != list(CLOCKS):
        raise ValueError("support must cover the exact scheduled grid")
    if len({row.get("session_close") for row in records}) != 1:
        raise ValueError("inconsistent session cutoff")
    for row in records:
        if (set(row) != {"schema", "day", "minute", "contract", "anchor_valid", "horizons", "joint_primary", "session_close"}
                or row["day"] != day or row["contract"] != contract or row["schema"] != VERSION
                or type(row["joint_primary"]) is not bool or type(row["anchor_valid"]) is not bool
                or set(row["horizons"]) != set(HORIZONS)):
            raise ValueError("invalid support identity")
        Session(day, row["session_close"])
        for name, end in zip(HORIZONS, (row["minute"] + 15, row["minute"] + 30, row["minute"] + 60,
                                        row["minute"] + 120, 945)):
            h = row["horizons"][name]
            grid = set(range(row["minute"] + 5, end + 1, 5))
            if (set(h) != {"expected", "valid", "missing", "state"} or type(h["expected"]) is not int
                    or type(h["valid"]) is not int or type(h["missing"]) is not list
                    or any(type(slot) is not int for slot in h["missing"])
                    or sorted(set(h["missing"])) != h["missing"] or not set(h["missing"]) <= grid
                    or h["expected"] != len(grid) or h["valid"] != len(grid) - len(h["missing"])):
                raise ValueError("invalid support account")
            expected = ("UNKNOWN" if not row["anchor_valid"] or not h["valid"]
                        else "PARTIAL" if h["missing"] else "COMPLETE")
            if end > row["session_close"] or row["minute"] >= row["session_close"]:
                expected = "NOT_APPLICABLE"
            if h["state"] != expected:
                raise ValueError("invalid support state")
        if row["joint_primary"] != all(row["horizons"][h]["state"] == "COMPLETE" for h in HORIZONS[:4]):
            raise ValueError("invalid joint support")


class Journal:
    def __init__(self, root, dates, configuration_sha, contract, specification_sha):
        self.dates = check_dates(dates)
        self.contract = contract
        if contract not in (PRIMARY, DELAY):
            raise ValueError("invalid observation contract")
        self.lineage = {"calendar": list(self.dates), "configuration": require_digest(configuration_sha),
                        "specification": require_digest(specification_sha), "contract": contract, "mode": "SUPPORT"}
        self.root = Path(root) / sha(canonical(self.lineage))

    def _receipt(self, day, phase):
        if day not in self.dates or phase not in PHASES:
            raise ValueError("unauthorized phase identity")
        path = self.root / day / phase
        if not path.exists():
            return None
        manifests = [p.name for p in path.iterdir() if not p.name.startswith(".quarantine-")]
        if not manifests:
            return None
        if len(manifests) != 1:
            raise ValueError("multiple sealed phase outputs")
        identity = manifests[0]
        manifest, rows = read_verified(path, identity, SCHEMA, key_fields=("day", "phase"))
        if (manifest["lineage"] != self.lineage or len(rows) != 1 or rows[0]["day"] != day or rows[0]["phase"] != phase
                or set(rows[0]) != {"schema", "day", "phase", "parent", "payload"}):
            raise ValueError("receipt provenance mismatch")
        return identity, rows[0]

    def _tip_before(self, day):
        parent = None
        for earlier in self.dates[:self.dates.index(day)]:
            for phase in PHASES:
                receipt = self._receipt(earlier, phase)
                if receipt is None or receipt[1]["parent"] != parent:
                    raise ValueError("unreleased or broken earlier session")
                parent = receipt[0]
        return parent

    def _chain_before(self, day, phase):
        i = PHASES.index(phase)
        prior = self._tip_before(day)
        for earlier in PHASES[:i]:
            receipt = self._receipt(day, earlier)
            if receipt is None or receipt[1]["parent"] != prior:
                raise ValueError("phase order or parent mismatch")
            prior = receipt[0]
        return prior

    def _advance(self, day, phase, payload):
        prior = self._chain_before(day, phase)
        row = {"schema": SCHEMA, "day": day, "phase": phase, "parent": prior, "payload": payload}
        existing = self._receipt(day, phase)
        if existing:
            if existing[1] != row:
                raise ValueError("conflicting published phase")
            return existing[0]
        folder = self.root / day / phase
        folder.mkdir(parents=True, exist_ok=True)
        # A per-phase lock serializes cooperating writers. If a process is interrupted,
        # its lock requires review and remains evidence, never silently reclaimed.
        lock = folder / ".quarantine-writer.lock"
        with lock.open("x", encoding="ascii") as stream:
            stream.write("SUPPORT")
        try:
            existing = self._receipt(day, phase)
            if existing:
                if existing[1] != row:
                    raise ValueError("conflicting published phase")
                return existing[0]
            return publish(folder, [row], schema=SCHEMA, key_fields=("day", "phase"), lineage=self.lineage)
        finally:
            lock.unlink()

    def seal(self, day):
        return self._advance(day, "SEAL", {"previousRelease": self._tip_before(day),
                                          "releasedDates": list(self.dates[:self.dates.index(day)])})

    def history(self, day):
        if self._receipt(day, "SEAL") is None:
            raise ValueError("session must be sealed before matching")
        self._chain_before(day, "DECIDE")
        history = {}
        for earlier in self.dates[:self.dates.index(day)]:
            receipt = self._receipt(earlier, "RELEASE")
            _, rows = read_verified(self.root / earlier / "support", receipt[1]["payload"]["support"], VERSION,
                                    key_fields=("day", "minute"))
            validate_support(rows, earlier, self.contract)
            history[earlier] = rows
        return history

    def decide(self, day, availability):
        if set(availability) != set(CLOCKS):
            raise ValueError("availability must cover the exact decision grid")
        # Each mark names a canonical availability result sealed by the matching role.
        payload = {"schema": DECISION_SCHEMA, "availability": [[m, require_digest(availability[m])] for m in CLOCKS]}
        return self._advance(day, "DECIDE", payload)

    def open_support(self, day, read_records):
        self._chain_before(day, "OPEN")
        rows = list(read_records())
        validate_support(rows, day, self.contract)
        identity = publish(self.root / day / "support", rows, schema=VERSION,
                           key_fields=("day", "minute"), lineage=self.lineage)
        return self._advance(day, "OPEN", {"support": identity})

    def release(self, day):
        opened = self._receipt(day, "OPEN")
        if opened is None:
            raise ValueError("OPEN must commit before RELEASE")
        self._chain_before(day, "RELEASE")
        _, rows = read_verified(self.root / day / "support", opened[1]["payload"]["support"], VERSION,
                                key_fields=("day", "minute"))
        validate_support(rows, day, self.contract)
        return self._advance(day, "RELEASE", opened[1]["payload"])
