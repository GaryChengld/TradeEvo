"""Verify the MR015 receipts, all outputs and the opened-universe invariants."""

from collections import Counter
import gzip
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
from xml.etree.ElementTree import parse

DOCS = Path(__file__).resolve().parent
SHARED = Path(r"C:\Workspaces\sharedData\ODTE-SPX\market-research")
RUNS = SHARED / "MR015-daily-opportunity-structure-discovery" / "runs"
PREVIOUS = SHARED / "MR014-opening-range-market-states" / "runs" / "20261205T171916Z-85d73db362"
PREVIOUS_MANIFEST = "1797a867a88ffd8de5925c7b6657d7022f7fb5f7c2b39cfe5a1ec7592a821a24"


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def tape(path):
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        return list(map(json.loads, stream))


def authenticate(name):
    receipt=load(DOCS/name)
    frames=[RUNS/receipt[k] for k in ("run_id","reproduction_run_id")]
    expected=receipt["outputs_sha256"]
    assert digest(frames[0]/"manifest.json")==receipt["manifest_sha256"]
    for folder in frames:
        m=load(folder/"manifest.json")
        assert m["status"]=="completed" and m["stage"]==receipt["stage"] and m["outputs_sha256"]==expected
        assert folder.resolve()==folder
        if "feature_freeze_commit" in receipt:
            assert m["feature_freeze"]==receipt["feature_freeze_commit"]
        for file,fingerprint in expected.items():
            path=folder/file
            assert path.resolve()==path and folder in path.parents and digest(path)==fingerprint,(folder, file)
    return frames[0],expected


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links=set()

    def handle_starttag(self, tag, attrs):
        if tag=="a":
            self.links.update(v for k,v in attrs if k=="href")


def audit():
    feature,features_hashes=authenticate("feature-freeze.json")
    output,discovery_hashes=authenticate("discovery-receipt.json")
    f=tape(feature/"features.jsonl.gz")
    schedules={(r["day"],r["entry"]):r for r in f}
    paths=tape(feature/"pre-entry-paths.jsonl.gz")
    assert len(f)==len(schedules)==len(paths)==3552
    assert set(schedules)=={(r["day"],r["entry"]) for r in paths}
    assert sum(bool(r["opening"]) for r in f)==1704
    assert all(r["or_state"] is None and r["or_distances"] is None for r in f if r["opening"] is None)
    forbidden={"window_id","original_zone","candidate_id","outcomes","hindsight_window","net_pnl_dollars"}
    for r in paths:
        assert not (set(r)&forbidden)
        assert [a["offset_minutes"] for a in r["observations"]]==list(range(-45,1,5))
        assert all(a["available_at"] is None or a["available_at"]<=r["entry"] for a in r["observations"])
        assert r["observations"][-1]["points"] in (0,None)
    assert all(not(set(r)&forbidden) and all(s["known"] <= r["entry"] for s in r["swings"].values()) for r in f)

    assert digest(PREVIOUS/"manifest.json")==PREVIOUS_MANIFEST
    historical=load(PREVIOUS/"manifest.json")
    parent_name="policy-d-cells.jsonl.gz"
    assert digest(PREVIOUS/parent_name)==historical["outputs_sha256"][parent_name]
    candidates=tape(output/"candidate-labels.jsonl.gz")
    prior={r["candidate_id"]:r for r in tape(PREVIOUS/parent_name)}
    idx={r["candidate_id"]:r for r in candidates}
    profiles=tape(output/"daily-profiles.jsonl.gz")
    dates={p["session_date"] for p in profiles}
    assert len(candidates)==len(idx)==len(prior)==21312 and idx.keys()==prior.keys()
    assert len(dates)==len(profiles)==148 and dates=={r["day"] for r in f}
    assert all(p["schema_version"]=="1.0.0" and p["scheduled_marks"]==24 and p["candidate_cells"]==144 for p in profiles)
    assert Counter((r["day"],r["entry"]) for r in candidates)=={key:6 for key in schedules}
    for item in candidates:
        p=prior[item["candidate_id"]]
        for field in ("day","entry","side","spread","policy","spot","short","long"):
            assert p[field]==item[field]
        assert item["spot"]==schedules[item["day"],item["entry"]]["spot"] and item["pricing_clock"]=="0"
        for k,v in p["outcomes"].items():
            updated=item["outcomes"][k]
            if k in ("baseline","conservative"):
                assert all(updated[k]==x for k,x in v.items())
                if updated["status"]=="unassessable":
                    assert updated["pnl"] is None
            else:
                assert updated==v

    windows=tape(output/"windows.jsonl.gz")
    zones=tape(output/"original-policy-d-zones.jsonl.gz")
    assert Counter(key for w in windows for key in w["members"])=={key:1 for key in idx}
    assert Counter(key for z in zones for key in z["candidate_ids"])=={
        key:1 for key,r in idx.items() if r["outcomes"]["robust"]}
    for w in windows:
        rows=[idx[key] for key in w["members"]]
        assert all((r["day"],r["side"],r["spread"],r["window_id"],r["outcomes"]["baseline"]["status"])==
                   (w["day"],w["side"],w["spread"],w["window_id"],w["status"]) for r in rows)
        assert all(b["nominal"]-a["nominal"]==300 for a,b in zip(rows,rows[1:]))
    for z in zones:
        members=[idx[key] for key in z["candidate_ids"]]
        assert all(r["original_zone"]==z["zone_id"] and bool(r["outcomes"]["stable_robust"])==z["stable"] for r in members)
    for profile in profiles:
        for spread in profile["spreads"].values():
            for population,cap in spread["capacity"].items():
                if cap["two"]:
                    a,b=(idx[k] for k in cap["witness"])
                    last=max(a["outcomes"][case]["exit_second"] for case in
                             (("baseline",) if population=="favorable" else ("baseline","conservative")))
                    assert last<=b["entry"]
                    key="window_id" if population=="favorable" else "original_zone"
                    assert a[key]!=b[key]

    atlas=output/"atlas"
    paths=Links()
    paths.feed((atlas/"index.html").read_text(encoding="utf-8"))
    assert {f"{d}.svg" for d in dates}.issubset(paths.links)
    assert all((atlas/k).is_file() for k in paths.links)
    figures=list(atlas.glob("*.svg"))
    assert all(parse(path).getroot().tag.endswith("}svg") for path in figures)
    print(f"{len(features_hashes)} feature artifacts and {len(discovery_hashes)} discovery artifacts reproduced byte for byte.")
    print(f"{len(profiles)} sessions, {len(schedules)} marks, {len(candidates)} exact cells, {len(windows)} windows and {len(zones)} original zones verified.")
    print(f"{len(dates)} dated charts and {len(figures)-len(dates)} additional SVG views validated.")
    print("Frozen feature/run receipts, previous Policy D parity and all witness non-overlap checks passed.")


if __name__=="__main__":
    audit()
