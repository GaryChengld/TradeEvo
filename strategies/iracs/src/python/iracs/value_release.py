"""Separate content-addressed risk-value and estimate ledgers over Package A."""
from .artifacts import canonical, publish, read_verified, sha
from .calendar import CLOCKS
from .census_contract import AVAILABILITY, decision_keys
from .provision import _run_role
from .risk_values import PREDICTION, SIDES, VALUES, validate_values
from .support import VERSION as SUPPORT

PHASES = ("DECIDE", "OPEN", "RELEASE")
SCHEMA = "IRACS-VALUE-PHASE-0.1"
PRED_KEYS = ("day","minute","side","model","pool","profile","limit")
PATH_KEYS = ("day","minute","side")


class ValueJournal:
    def __init__(self, root, support_journal, *, configuration=None):
        self.support = support_journal
        self.dates = support_journal.dates
        self.lineage = {"support": support_journal.lineage, "valuation": VALUES, "prediction": PREDICTION}
        self.configuration = support_journal.configuration if configuration is None else configuration
        self.keys = set(decision_keys(self.configuration))
        if not self.keys <= set(decision_keys(support_journal.configuration)):
            raise ValueError("prediction matrix is not a subset of the sealed matching matrix")
        if configuration is not None:
            self.lineage["predictionConfiguration"] = sha(canonical(configuration))
        self.root = root / sha(canonical(self.lineage))
        self._checked_releases = {}
        self._verified_paths = {}

    def receipt(self, day, phase):
        if day not in self.dates or phase not in PHASES:
            raise ValueError("unauthorized value phase")
        folder = self.root/day/phase
        if not folder.exists():
            return None
        identities = sorted(p.name for p in folder.iterdir() if not p.name.startswith(".quarantine-"))
        if not identities:
            return None
        (identity,) = identities
        manifest, rows = read_verified(folder, identity, SCHEMA, key_fields=("day","phase"))
        (row,) = rows
        if manifest["lineage"] != self.lineage or (row["day"],row["phase"]) != (day,phase):
            raise ValueError("value receipt provenance differs")
        return identity,row

    def artifact(self, day, kind, identity):
        schema, keys = (VALUES,PATH_KEYS) if kind == "values" else (PREDICTION,PRED_KEYS)
        manifest, rows = read_verified(self.root/day/kind, identity, schema, key_fields=keys)
        if manifest["lineage"] != self.lineage or any(r["day"] != day for r in rows):
            raise ValueError("value artifact provenance differs")
        return rows

    def prior(self, day):
        index = self.dates.index(day)
        return self.receipt(self.dates[index-1],"RELEASE")[0] if index else None

    def advance(self, day, phase, parent, payload):
        folder = self.root/day/phase
        folder.mkdir(parents=True,exist_ok=True)
        lock = folder/".quarantine-writer.lock"
        row = {"schema": SCHEMA, "day": day, "phase": phase, "parent": parent, "payload": payload}
        with lock.open("x",encoding="ascii"):
            pass
        try:
            existing = self.receipt(day,phase)
            if existing:
                if existing[1] != row:
                    raise ValueError("conflicting immutable value phase")
                return existing[0]
            return publish(folder,[row],schema=SCHEMA,key_fields=("day","phase"),lineage=self.lineage)
        finally:
            lock.unlink()

    def _released(self, day, parent):
        if day not in self._checked_releases:
            seal, decided = self.receipt(day,"DECIDE")
            opening, opened = self.receipt(day,"OPEN")
            release, released = self.receipt(day,"RELEASE")
            if ((decided["parent"],opened["parent"],released["parent"]) != (parent,seal,opening)
                    or released["payload"]["values"] != opened["payload"]["values"]):
                raise ValueError("broken prior value release chain")
            self._checked_releases[day] = parent,release,released["payload"]
        previous,release,payload = self._checked_releases[day]
        if previous!=parent:
            raise ValueError("changed prior value release parent")
        return release,payload

    def _paths(self, day, payload):
        # Retain authenticated released bytes as parsed records within this
        # process. Restart creates a new cache and re-authenticates from disk.
        if day not in self._verified_paths:
            support_release,parent_row = self.support._receipt(day,"RELEASE")
            if support_release!=payload["support_release"]:
                raise ValueError("released support identity differs")
            rows = self.artifact(day,"values",payload["values"])
            flags = self.support._artifact(day,"support",parent_row["payload"]["support"],SUPPORT)
            validate_values(rows,flags,day,self.support.contract)
            features = self.support.features(day,parent_row["payload"]["features"])
            supported = {feature["minute"]:feature["inputDigest"] for feature,flag in
                         zip(features,flags,strict=True) if flag["joint_primary"]}
            self._verified_paths[day] = rows,supported
        return self._verified_paths[day]

    def prediction(self, day, availability, support_decide, workspace, *, probes=()):
        prior = self.prior(day)
        if self.support.committed_decide(day) != (support_decide,availability):
            raise ValueError("uncommitted or changed matching input")
        existing = self.receipt(day,"DECIDE")
        if existing:
            identity, row = existing
            if row["parent"] != prior or row["payload"]["support_decide"] != support_decide:
                raise ValueError("committed prediction no longer matches support DECIDE")
            self.artifact(day,"predictions",row["payload"]["predictions"])
            return identity
        if self.support._receipt(day,"OPEN") is not None:
            raise ValueError("prediction must seal before current support OPEN")
        marks = self.support._artifact(day,"availability",availability,AVAILABILITY)
        marks = [{**mark, "availability": [d for d in mark["availability"]
                  if tuple(d[k] for k in ("model", "pool", "profile", "limit")) in self.keys]}
                 for mark in marks]
        if any(d["state"] == "ERROR" for m in marks for d in m["availability"]):
            raise ValueError("upstream matching ERROR")
        wanted = {(s[0],s[1],s[2]) for m in marks for d in m["availability"] for s in d["selected"]}
        key_by_day = {}
        for d,minute,digest in wanted:
            if d >= day:
                raise ValueError("current or future selection")
            keys = key_by_day.setdefault(d,{})
            if minute in keys and keys[minute] != digest:
                raise ValueError("conflicting causal digests")
            keys[minute] = digest
        selected = []
        parent = None
        for past in self.dates[:self.dates.index(day)]:
            parent,payload = self._released(past,parent)
            if past not in key_by_day:
                continue
            rows,supported = self._paths(past,payload)
            if any(supported.get(m)!=token for m,token in key_by_day[past].items()):
                raise ValueError("selected value path disagrees with released causal support")
            selected.extend(r for r in rows if r["minute"] in key_by_day[past])
        envelope = {"schema":"IRACS-ESTIMATE-INPUT-0.1","day":day,"config":self.configuration,
                    "availability": marks,"selected": selected}
        _, rows = _run_role("iracs.value_worker", envelope, [], workspace, "predictions.jsonl", probes)
        expected = {(m,s,k[0],k[1],k[2],k[3]) for m in CLOCKS for s in SIDES
                    for k in self.keys}
        observed = {(r["minute"],r["side"],r["model"],r["pool"],r["profile"],r["limit"]) for r in rows}
        if observed != expected or len(rows) != len(expected):
            raise ValueError("incomplete prediction grid")
        artifact = publish(self.root/day/"predictions",rows,schema=PREDICTION,key_fields=PRED_KEYS,lineage=self.lineage)
        return self.advance(day,"DECIDE",prior,{"predictions":artifact,"support_decide":support_decide})

    def open(self, day, build_rows):
        committed = self.receipt(day,"DECIDE")
        if not committed:
            raise ValueError("value OPEN requires committed prediction")
        decide, row = committed
        self.artifact(day,"predictions",row["payload"]["predictions"])
        if self.support.committed_decide(day)[0] != row["payload"]["support_decide"]:
            raise ValueError("value OPEN contradicts matching DECIDE")
        existing = self.receipt(day,"OPEN")
        support_open, opened = self.support._receipt(day,"OPEN")
        flags = self.support._artifact(day,"support",opened["payload"]["support"],SUPPORT)
        if existing:
            identity, receipt = existing
            if receipt["parent"] != decide or receipt["payload"]["support_open"] != support_open:
                raise ValueError("committed value OPEN conflicts")
            validate_values(self.artifact(day,"values",receipt["payload"]["values"]),flags,day,self.support.contract)
            return identity
        rows = list(build_rows())
        validate_values(rows,flags,day,self.support.contract)
        artifact = publish(self.root/day/"values",rows,schema=VALUES,key_fields=PATH_KEYS,lineage=self.lineage)
        return self.advance(day,"OPEN",decide,{"values":artifact,"support_open":support_open})

    def release(self, day):
        opening, opened = self.receipt(day,"OPEN")
        support_release, support = self.support._receipt(day,"RELEASE")
        payload = self.support._receipt(day,"OPEN")
        if opened["payload"]["support_open"] != payload[0] or support["payload"]["support"] != payload[1]["payload"]["support"]:
            raise ValueError("value release support differs")
        values = opened["payload"]["values"]
        validate_values(self.artifact(day,"values",values),
                        self.support._artifact(day,"support",support["payload"]["support"],SUPPORT),day,self.support.contract)
        return self.advance(day,"RELEASE",opening,{"values":values,"support_release":support_release})
