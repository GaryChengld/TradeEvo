"""Content-addressed, restartable support-only phase journal."""
from pathlib import Path

from .artifacts import canonical, publish, read_verified, sha, strict_json
from .calendar import CLOCKS, Session, check_dates
from .data import DELAY, PRIMARY
from .support import HORIZONS, VERSION

from .census_contract import (AVAILABILITY, REPRESENTATION, validate_availability, validate_config, validate_features)
from .features import VERSION as FEATURE_VERSION

SCHEMA = "IRACS-SUPPORT-PHASE-0.2"
PHASES = ("SEAL", "DECIDE", "OPEN", "RELEASE")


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
    def __init__(self, root, dates, configuration, contract, specification_sha, *, source_manifest=None):
        self.dates = check_dates(dates)
        self.contract = contract
        if contract not in (PRIMARY, DELAY):
            raise ValueError("invalid observation contract")
        self._configuration_bytes = canonical(validate_config(configuration))
        self.lineage = {"calendar": list(self.dates), "configuration": sha(self._configuration_bytes),
                        "specification": require_digest(specification_sha), "contract": contract,
                        "featureVersion": FEATURE_VERSION, "representation": REPRESENTATION, "mode": "SUPPORT"}
        if source_manifest is not None:
            self.lineage["sourceManifest"] = require_digest(source_manifest)
        self.root = Path(root) / sha(canonical(self.lineage))

    @property
    def configuration(self):
        return strict_json(self._configuration_bytes)

    def _check_day(self, day):
        if day not in self.dates:
            raise ValueError("unauthorized session")

    def _receipt(self, day, phase):
        self._check_day(day)
        if phase not in PHASES:
            raise ValueError("invalid phase")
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
        self._check_day(day)
        parent = None
        # A previous committed RELEASE already binds its complete parent chain.
        index = self.dates.index(day)
        if index:
            receipt = self._receipt(self.dates[index - 1], "RELEASE")
            if receipt is None:
                raise ValueError("previous session not released")
            parent = receipt[0]
        return parent

    def _chain_before(self, day, phase, previous=None):
        parent = self._tip_before(day) if previous is None else previous
        for earlier in PHASES[:PHASES.index(phase)]:
            receipt = self._receipt(day, earlier)
            if receipt is None or receipt[1]["parent"] != parent:
                raise ValueError("phase order or parent mismatch")
            parent = receipt[0]
        return parent

    def conflict(self, day, phase, committed, attempted):
        self._check_day(day)
        row = {"schema": "IRACS-PHASE-CONFLICT-0.1", "day": day, "phase": phase,
               "committed": committed, "attempted": attempted}
        publish(self.root / day / "conflicts", [row], schema=row["schema"],
                key_fields=("day", "phase"), lineage=self.lineage)
        raise ValueError(f"conflicting published {phase} phase")

    def _advance(self, day, phase, payload):
        prior = self._chain_before(day, phase)
        row = {"schema": SCHEMA, "day": day, "phase": phase, "parent": prior, "payload": payload}
        folder = self.root / day / phase
        folder.mkdir(parents=True, exist_ok=True)
        lock = folder / ".quarantine-writer.lock"
        with lock.open("x", encoding="ascii") as stream:
            stream.write("SUPPORT")
        try:
            existing = self._receipt(day, phase)
            if existing:
                if existing[1] != row:
                    self.conflict(day, phase, existing[1]["payload"], payload)
                return existing[0]
            return publish(folder, [row], schema=SCHEMA, key_fields=("day", "phase"), lineage=self.lineage)
        finally:
            lock.unlink()

    def _artifact(self, day, kind, identity, schema):
        self._check_day(day)
        manifest, rows = read_verified(self.root / day / kind, identity, schema,
                                       key_fields=("day", "minute"))
        if manifest["lineage"] != self.lineage:
            raise ValueError("artifact lineage mismatch")
        return rows

    def stage_features(self, day, rows):
        self._check_day(day)
        prior = self._tip_before(day)
        validate_features(rows, day, self.contract)
        identity = publish(self.root / day / "features", rows, schema=FEATURE_VERSION,
                           key_fields=("day", "minute"), lineage=self.lineage)
        return self._advance(day, "SEAL", {"previousRelease": prior, "features": identity}), identity

    def features(self, day, identity):
        rows = self._artifact(day, "features", identity, FEATURE_VERSION)
        validate_features(rows, day, self.contract)
        return rows

    def history(self, day):
        self._chain_before(day, "DECIDE")
        history = []
        parent = None
        for earlier in self.dates[:self.dates.index(day)]:
            release = self._receipt(earlier, "RELEASE")
            if release is None or release[1]["parent"] != self._chain_before(earlier, "RELEASE", parent):
                raise ValueError("invalid earlier release chain")
            payload = release[1]["payload"]
            seal = self._receipt(earlier, "SEAL")[1]["payload"]
            opened = self._receipt(earlier, "OPEN")[1]["payload"]
            if (payload["previousRelease"] != parent or seal["previousRelease"] != parent
                    or payload["features"] != seal["features"] or payload["support"] != opened["support"]):
                raise ValueError("invalid released artifact binding")
            rows = self._artifact(earlier, "support", payload["support"], VERSION)
            validate_support(rows, earlier, self.contract)
            history.append({"day": earlier, "release": release[0], "features": payload["features"],
                            "support": payload["support"], "l1": self.features(earlier, payload["features"]),
                            "l2": rows})
            parent = release[0]
        return history

    def _check_availability_features(self, day, rows):
        seal = self._receipt(day, "SEAL")[1]
        features = self.features(day, seal["payload"]["features"])
        if any(a["inputDigest"] != f["inputDigest"] or a["opening_complete"] != f["opening_complete"]
               for a, f in zip(rows, features)):
            raise ValueError("availability artifact does not match sealed L1")

    def decide(self, day, availability):
        prior = self._chain_before(day, "DECIDE")
        rows = self._artifact(day, "availability", availability, AVAILABILITY)
        validate_availability(rows, day, self.configuration)
        self._check_availability_features(day, rows)
        return self._advance(day, "DECIDE", {"availability": availability, "seal": prior})

    def committed_decide(self, day):
        receipt = self._receipt(day, "DECIDE")
        if receipt is None:
            return None
        seal = self._chain_before(day, "DECIDE")
        payload = receipt[1]["payload"]
        if receipt[1]["parent"] != seal or payload["seal"] != seal:
            raise ValueError("invalid DECIDE binding")
        rows = self._artifact(day, "availability", payload["availability"], AVAILABILITY)
        validate_availability(rows, day, self.configuration)
        self._check_availability_features(day, rows)
        return receipt[0], payload["availability"]

    def open_support(self, day, read_records, *, expected_support=None):
        self._chain_before(day, "OPEN")
        self.committed_decide(day)
        existing = self._receipt(day, "OPEN")
        if existing is not None:
            identity = existing[1]["payload"]["support"]
            if expected_support is not None and identity != expected_support:
                self.conflict(day, "OPEN", identity, expected_support)
            rows = self._artifact(day, "support", identity, VERSION)
            validate_support(rows, day, self.contract)
            return existing[0]
        rows = list(read_records())
        validate_support(rows, day, self.contract)
        identity = publish(self.root / day / "support", rows, schema=VERSION,
                           key_fields=("day", "minute"), lineage=self.lineage)
        if expected_support is not None and identity != expected_support:
            self.conflict(day, "OPEN", expected_support, identity)
        return self._advance(day, "OPEN", {"support": identity})

    def release(self, day):
        self._chain_before(day, "RELEASE")
        self.committed_decide(day)
        opened = self._receipt(day, "OPEN")
        seal = self._receipt(day, "SEAL")[1]["payload"]
        rows = self._artifact(day, "support", opened[1]["payload"]["support"], VERSION)
        validate_support(rows, day, self.contract)
        self.features(day, seal["features"])
        return self._advance(day, "RELEASE", {**seal, **opened[1]["payload"]})
