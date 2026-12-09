"""Read-only adapters for authenticated MR019-S01 and MR028 record iterables."""

from collections import Counter
from dataclasses import dataclass

from multi_horizon_paths import describe, windows
from pattern_priority_causal import CLOCKS, DELAY, SIDES, Mark
from pattern_discovery.stats import FAVORABLE
from phase1.data import BAR

POPULATIONS = ("favorable", "stable_robust", "slr", "stable_slr")
SCENARIOS = ("baseline", "conservative")


@dataclass(frozen=True)
class Opportunity:
    population: str
    identity: str | tuple
    members: tuple


@dataclass(frozen=True)
class Archive:
    labels: dict
    opportunities: tuple
    prices: dict
    risk: dict
    construction: dict


def key(row):
    return Mark(row["day"], row["entry"], row["side"])


def unique(rows, identity):
    result = {}
    for row in rows:
        k = identity(row)
        if k is None or k in result:
            raise ValueError("invalid or duplicate archive identity")
        result[k] = row
    return result


def archive(construction, cells, positions, favorable_windows, zones, risk, slr_windows):
    """Validate identities and membership without rewriting authoritative records."""
    selection = unique(construction, key)
    cells = unique(cells, key)
    market = unique(risk, key)
    if selection.keys() != cells.keys() or selection.keys() != market.keys():
        raise ValueError("archive side-clock populations differ")
    selected = {k: row["position"] for k, row in selection.items() if row["position"] is not None}
    positions = unique(positions, lambda row: row["position"]["position_id"])
    ids = unique(selected.items(), lambda item: item[1]["position_id"])
    if positions.keys() != ids.keys():
        raise ValueError("archived position population differs")
    prices = {}
    labels = {}
    for k, row in cells.items():
        p = selected.get(k)
        if row["position_id"] != (p["position_id"] if p else None):
            raise ValueError("opportunity cell position differs from construction")
        if p:
            stored = positions[p["position_id"]]
            if stored["position"] != p or key(p) != k:
                raise ValueError("position geometry or mark differs")
            scenarios = stored["pricing"]
            if set(scenarios) != set(SCENARIOS):
                raise ValueError("unexpected scenario archive")
            for name, outcome in scenarios.items():
                if (outcome["candidate_id"] != p["position_id"] + "/" + name
                        or outcome["scenario"] != name
                        or outcome["resolved"] != (outcome["pnl"] is not None)):
                    raise ValueError("scenario identity or resolution differs")
            prices[k] = scenarios
        label = market[k]["label"]
        # Compare inherited label fields that define the opportunity. Additional
        # archived diagnostics remain untouched.
        expected = describe(market[k]["paths"])
        fields = ("slr", "complete", "early_safe", "delayed", "delayed_unconditional")
        if any(label[name] != expected[name] for name in fields):
            raise ValueError("MR028 archived outcome semantics differ")
        cls = row["classification"]
        favorable = (cls in FAVORABLE) if cls in (*FAVORABLE, "unfavorable") else None
        stable = (True if cls == "stable_robust" else
                  False if cls in ("isolated_robust", "baseline_only_failure", "unfavorable") else None)
        if p and (favorable is not None) != prices[k]["baseline"]["resolved"]:
            raise ValueError("archived Baseline classification and support differ")
        labels[k] = {"favorable": favorable, "stable_robust": stable, "slr": label["slr"],
                     "stable_slr": False if label["complete"] or label["slr"] is False else None}

    output = []
    for row in unique(favorable_windows, lambda r:r["window_id"]).values():
        if row["status"] == "favorable":
            members = tuple(Mark(row["day"], at, row["side"]) for at in row["members"])
            if not members or tuple(m.at for m in members) != tuple(range(row["start"], row["end"] + BAR, BAR)):
                raise ValueError("favorable window clock differs")
            if row["marks"] != len(members) or any(cells[m]["window_id"] != row["window_id"] for m in members):
                raise ValueError("favorable window identity differs")
            output.append(Opportunity("favorable", row["window_id"], members))
    for row in unique(zones, lambda r:r["zone_id"]).values():
        members = tuple(ids[i][0] for i in row["members"])
        if tuple(m.at for m in members) != tuple(range(row["start"], row["end"] + BAR, BAR)):
            raise ValueError("robust zone clock differs")
        if any((m.day, m.side) != (row["day"], row["side"]) for m in members):
            raise ValueError("robust zone date or side differs")
        expected_class = "stable_robust" if row["stable"] else "isolated_robust"
        if len(members) != row["marks"] or row["stable"] != (len(members) > 1) or any(
                cells[m]["classification"] != expected_class for m in members):
            raise ValueError("robust zone membership differs")
        if row["stable"]:
            output.append(Opportunity("stable_robust", row["zone_id"], members))

    def window_key(row):
        return row["day"], row["side"], row["start"], row["end"]

    original = unique(slr_windows, window_key)
    reconstructed = unique(windows(market.values()), window_key)
    if original.keys() != reconstructed.keys():
        raise ValueError("SLR window identities differ")
    for identity, row in original.items():
        expected = reconstructed[identity]
        if any(row[k] != v for k, v in expected.items()):
            raise ValueError("SLR window definition differs")
        members = tuple(Mark(row["day"], at, row["side"]) for at in range(row["start"], row["end"] + BAR, BAR))
        output.append(Opportunity("slr", identity, members))
        if row["stable"]:
            for mark in members:
                labels[mark]["stable_slr"] = True
            output.append(Opportunity("stable_slr", identity, members))

    for population in POPULATIONS:
        counts = Counter(m for row in output if row.population == population for m in row.members)
        expected = {k for k, value in labels.items() if value[population] is True}
        if counts.keys() != expected or any(n != 1 for n in counts.values()):
            raise ValueError(f"{population} archive window membership disagrees with exact marks")
    return Archive(labels, tuple(sorted(output, key=lambda row: (row.population, row.members[0]))),
                   prices, market, {k: selection[k]["status"] for k in selection})


def reconcile_frozen_population(archive, authorized_dates):
    """Check archived keys against the separately authenticated opened-date manifest."""
    expected = {"PUT": (2827, 433, 86, 421, 199), "CALL": (2368, 515, 48, 470, 192)}
    dates = tuple(authorized_dates)
    keys = {Mark(d, t+DELAY, s) for d in dates for t in CLOCKS for s in SIDES}
    if len(dates) != 148 or dates != tuple(sorted(set(dates))) or archive.labels.keys() != keys:
        raise ValueError("MR040 requires the exact scheduled population")
    for side, counts in expected.items():
        actual = (sum(m.side == side for m in archive.prices),) + tuple(
            sum(w.population == p and w.members[0].side == side for w in archive.opportunities)
            for p in POPULATIONS)
        if actual != counts:
            raise ValueError(f"frozen {side} opportunity census differs")
