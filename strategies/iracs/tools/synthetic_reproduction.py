"""Build two-session support artifacts from invented observations."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from iracs.artifacts import canonical, publish, sha
from iracs.data import PRIMARY
from iracs.features import VERSION, record
from iracs.pipeline import decide_session
from iracs.release import Journal
from test_foundation import DAY, NEXT, availability, supported_rows

with TemporaryDirectory(prefix="iracs-synthetic-repro-") as tmp:
    spec = Path(__file__).resolve().parents[1] / "research/IR008-A-support-foundation/specification.md"
    config = sha(canonical({"profile": "B", "distance": "1.0", "mode": "SYNTHETIC"}))
    journal = Journal(tmp, (DAY, NEXT), config, PRIMARY, sha(spec.read_bytes().replace(b"\r\n", b"\n")))
    first, second = availability(DAY), availability(NEXT)
    l1 = publish(Path(tmp) / "L1", [record(f) for f in first + second], schema=VERSION,
                 key_fields=("day", "minute"), lineage=journal.lineage)
    d1, a1 = decide_session(journal, DAY, first, {}, profiles=("B",), limits=(1.0,))
    o1 = journal.open_support(DAY, lambda: supported_rows(DAY, skip=(735,)))
    r1 = journal.release(DAY)
    d2, a2 = decide_session(journal, NEXT, second, {DAY: first}, profiles=("B",), limits=(1.0,))
    o2 = journal.open_support(NEXT, lambda: supported_rows(NEXT))
    r2 = journal.release(NEXT)
    summary = dict(l1=l1, decide=[d1, d2], availability=[a1, a2], open=[o1, o2], release=[r1, r2])
    print(json.dumps(summary, sort_keys=True))
    print("summary_sha256=" + sha(canonical(summary)))
