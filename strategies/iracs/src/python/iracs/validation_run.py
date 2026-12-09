"""Chronological IR010 replay over authenticated, read-only census selections."""
from collections import Counter
from dataclasses import replace

from .artifacts import canonical, publish, read_verified, sha
from .calendar import CLOCKS
from .census_contract import AVAILABILITY
from .evaluation import MODEL_PAIRS, sensitivity_status
from .provision import _run_role
from .release import Journal, PHASES
from .risk_values import SIDES, labels
from .value_release import ValueJournal

REPORT = "IRACS-IR010-REPORT-0.1"
CONDITIONS = ("PRIMARY_1.00", "PRIMARY_1.25", "PRIMARY_0.75", "DELAY5_1.00")


class CensusReplay(Journal):
    """Read sealed causal inputs; make support visible only after value DECIDE."""

    def __init__(self, *args, sealed_run, inventory, seal, tip, **kwargs):
        super().__init__(*args, **kwargs)
        if self.root.parent!=sealed_run/"journal":
            raise ValueError("census journal is not under its sealed run")
        self.visible = set()
        self.index = {}
        for filename, entry in inventory["files"].items():
            parts = filename.split("/")
            if (len(parts) == 6 and parts[:2] == ["journal",self.root.name]
                    and parts[2] in self.dates and parts[3] in (*PHASES,"availability","features","support")
                    and parts[-1] == "manifest.json" and not parts[-2].startswith(".")):
                key = parts[2],parts[3]
                if key in self.index or parts[-2] != entry["sha256"]:
                    raise ValueError("ambiguous or unpinned census manifest")
                self.index[key] = parts[-2]
        if len(self.index) != len(self.dates)*7 or self.index.get((self.dates[-1],"RELEASE")) != tip:
            raise ValueError("sealed census grid or tip differs")
        self.identity = {"seal":seal,"tip":tip,"lineage":self.root.name}

    def _manifest(self, day, kind):
        identity = self.index[day,kind]
        parent = self.root/day/kind/identity
        for name in ("manifest.json","records.jsonl"):
            path = parent/name
            if path.resolve(strict=True) != path or not path.is_file():
                raise ValueError("redirected census artifact")
        return identity

    def _receipt(self, day, phase):
        if phase in ("OPEN","RELEASE") and day not in self.visible:
            return None
        identity = self._manifest(day,phase)
        record = super()._receipt(day,phase)
        if record is None or record[0] != identity:
            raise ValueError("census receipt differs from sealed inventory")
        return record

    def _artifact(self, day, kind, identity, schema):
        if kind == "support" and day not in self.visible:
            raise PermissionError("realized support cannot enter prediction DECIDE")
        if identity != self._manifest(day,kind):
            raise ValueError("census artifact differs from sealed inventory")
        return super()._artifact(day,kind,identity,schema)

    def reveal(self, day, values, decide):
        receipt = values.receipt(day,"DECIDE")
        if receipt is None or receipt[0]!=decide or receipt[1]["payload"]["support_decide"]!=self._receipt(day,"DECIDE")[0]:
            raise PermissionError("census OPEN requires matching sealed value DECIDE")
        if set(self.dates[:self.dates.index(day)]) != self.visible:
            raise ValueError("out-of-order census OPEN")
        self.visible.add(day)
        opening = self._receipt(day,"OPEN")
        released = self._receipt(day,"RELEASE")
        seal = self._receipt(day,"SEAL")[1]["payload"]
        if (opening[1]["parent"] != decide_support(receipt)
                or released[1]["parent"] != opening[0] or released[1]["payload"] != {**seal,**opening[1]["payload"]}):
            raise ValueError("census support release chain differs")

    def _advance(self, *args, **kwargs):
        raise PermissionError("the census is read-only")

    def stage_features(self, *args, **kwargs):
        raise PermissionError("the census is read-only")

    def open_support(self, *args, **kwargs):
        raise PermissionError("the census is read-only")

    def conflict(self, *args, **kwargs):
        raise PermissionError("the census is read-only")


def decide_support(receipt):
    return receipt[1]["payload"]["support_decide"]


def walk(root, journals, configuration, sessions, source, *, probes=()):
    """The source callback is unreachable until both predictions have sealed."""
    work = root/"roles"
    ledgers = {tag:ValueJournal(root/"ledgers"/tag,j,configuration=configuration[tag])
               for tag,j in journals.items()}
    tips = {}
    for session in sessions:
        day = session.day
        decisions = {}
        for tag,journal in journals.items():
            decide, availability = journal.committed_decide(day)
            decisions[tag] = ledgers[tag].prediction(day,availability,decide,work,probes=probes)
        for tag,journal in journals.items():
            journal.reveal(day,ledgers[tag],decisions[tag])
        day_source = None
        for tag,journal in journals.items():
            ledger = ledgers[tag]
            def build_rows():
                nonlocal day_source
                if day_source is None:
                    day_source = source(session)
                prefix, source_digest = day_source
                # Availability changes only VIX. The label builder consumes SPX bars.
                return labels(replace(prefix,version=journal.contract),source_digest)
            ledger.open(day,build_rows)
            tips[tag] = ledger.release(day)
    summary = {"schema":"IRACS-IR010-PREDICTION-SEAL-0.1","run_id":root.name,"tips":tips,
               "source_censuses":{tag:j.identity for tag,j in journals.items()},
               "dates":len(sessions),"clocks":len(sessions)*len(CLOCKS),
               "value_rows":len(sessions)*len(CLOCKS)*len(SIDES)*len(ledgers),
               "forecast_rows":len(sessions)*len(CLOCKS)*len(SIDES)*sum(len(l.keys) for l in ledgers.values())}
    identity = publish(root/"prediction-seal",[summary],schema=summary["schema"],key_fields=("run_id",),lineage=tips)
    return ledgers, summary, identity


def collect(ledger, limit):
    forecasts, paths, opening = [],[],[]
    diagnostic = Counter()
    for day in ledger.dates:
        prediction = ledger.receipt(day,"DECIDE")[1]["payload"]
        released = ledger.receipt(day,"RELEASE")[1]["payload"]
        available = ledger.support.committed_decide(day)[1]
        marks = ledger.support._artifact(day,"availability",available,AVAILABILITY)
        opening.extend([m["day"],m["minute"],m["opening_complete"]] for m in marks)
        for mark in marks:
            for item in mark["availability"]:
                if item["profile"]=="B" and item["limit"]==str(float(limit)):
                    diagnostic[item["pool"],item["model"],item["state"],item["reason"] or "-"] += 1
        paths.extend(ledger.artifact(day,"values",released["values"]))
        for row in ledger.artifact(day,"predictions",prediction["predictions"]):
            if row["limit"]!=str(float(limit)):
                continue
            if row["pool"]!="SHARED":
                raise ValueError("OWN forecasts are outside IR010 evaluation scope")
            forecasts.append({k:row[k] for k in ("day","minute","side","model","pool","profile","limit",
                                                  "n","state","reason","quantiles")})
    expected = len(ledger.dates)*len(CLOCKS)
    if sum(diagnostic.values())!=expected*10 or len(forecasts)!=expected*10 or len(paths)!=expected*2:
        raise ValueError("incomplete evaluation population")
    return forecasts,paths,opening,[list(key)+[value] for key,value in sorted(diagnostic.items())]


def verify_release_chain(ledger):
    previous = None
    for day in ledger.dates:
        decide,decided = ledger.receipt(day,"DECIDE")
        opening,opened = ledger.receipt(day,"OPEN")
        release,released = ledger.receipt(day,"RELEASE")
        if ((decided["parent"],opened["parent"],released["parent"])!=(previous,decide,opening)
                or decided["payload"]["support_decide"]!=ledger.support._receipt(day,"DECIDE")[0]
                or opened["payload"]["support_open"]!=ledger.support._receipt(day,"OPEN")[0]
                or released["payload"]["support_release"]!=ledger.support._receipt(day,"RELEASE")[0]
                or released["payload"]["values"]!=opened["payload"]["values"]):
            raise ValueError("IR010 value or support release chain differs")
        previous = release
    return previous


def evaluate_run(root, ledgers, seal, summary, *, probes=(), check_population=None):
    results = {}
    manifest, sealed = read_verified(root/"prediction-seal",seal,"IRACS-IR010-PREDICTION-SEAL-0.1",
                                     key_fields=("run_id",))
    if sealed!=[summary] or manifest["lineage"]!=summary["tips"]:
        raise ValueError("IR010 evaluation disagrees with the prediction seal")
    # Complete reconciled prediction/value release is required before this role.
    if set(summary["tips"])!=set(ledgers) or any(
            verify_release_chain(ledger)!=summary["tips"][tag] for tag,ledger in ledgers.items()):
        raise ValueError("IR010 evaluation requires complete releases")
    archive = root/"evaluation"
    existing = ([path.name for path in archive.iterdir() if not path.name.startswith(".quarantine-")]
                if archive.exists() else [])
    if existing:
        (identity,) = existing
        manifest, records = read_verified(archive,identity,REPORT,key_fields=("run_id",))
        (record,) = records
        if (manifest["lineage"]!=summary["tips"] or record["seal"]!=seal or record["run_id"]!=root.name
                or set(record["conditions"])!=set(CONDITIONS)):
            raise ValueError("committed evaluation differs from the prediction seal")
        if check_population:
            for condition, result in record["conditions"].items():
                check_population(condition,result)
        return identity
    for condition in CONDITIONS:
        tag,limit = condition.split("_")
        rows,values,opening,availability = collect(ledgers[tag],limit)
        envelope = {"schema":"IRACS-IR010-EVAL-INPUT-0.1","seal":seal,"condition":condition,
                    "forecasts":rows,"labels":values,"opening":opening}
        _, report = _run_role("iracs.protocol_worker",envelope,[],root/"roles","protocol.jsonl",probes,timeout=1800)
        (result,) = report
        if result["condition"]!=condition or result["seal"]!=seal:
            raise ValueError("evaluation receipt binding differs")
        if check_population:
            check_population(condition,result)
        results[condition] = {**result,"availability":availability}
    labels = {}
    for condition in CONDITIONS[1:]:
        labels[condition] = {}
        for comparison in MODEL_PAIRS:
            base = results[CONDITIONS[0]]["comparisons"][comparison]["six_clock"]
            case = results[condition]["comparisons"][comparison]["six_clock"]
            identifiable = (case["reason"]!="DEGENERATE_RESAMPLES" and case["reason"]!="DEGENERATE_REFERENCE")
            labels[condition][comparison] = sensitivity_status(
                None if base["estimate"] is None else float(base["estimate"]),
                None if case["estimate"] is None or not identifiable else float(case["estimate"]),
                case["reason"]!="INSUFFICIENT_SUPPORT",
            )
        labels[condition]["ALL"] = ("DESCRIPTIVE" if results[condition]["all"]["six_clock"]["floor_met"]
                                    else "INSUFFICIENT_SUPPORT")
    record = {"schema":REPORT,"run_id":root.name,"seal":seal,"conditions":results,"sensitivity":labels}
    return publish(archive,[record],schema=REPORT,key_fields=("run_id",),lineage=summary["tips"])
