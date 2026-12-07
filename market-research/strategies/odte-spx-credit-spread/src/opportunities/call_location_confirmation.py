"""Frozen MR028 C02 market-only adapter. No enrollment or data I/O."""
from collections import Counter, defaultdict
from datetime import date

from feature_analysis.features import OR_SLOTS, early_bars
from location_admission import location
from multi_horizon_matches import PRIMARY, STAGES, adverse, diff, membership, selection, slr, tails
from multi_horizon_paths import describe
from phase1.data import BAR, clock
from practical_selection import label_segment
from risk_discovery_market import completed_range, path

CLOCKS = tuple(range(clock("10:00"), clock("12:00"), BAR))
DELAY = 10
MIN_QUALITY_MARKS = 18


def features_at(day, nominal, grid):
    at = nominal + DELAY
    anchor = grid.get(nominal)
    candle = anchor["candle"] if anchor and anchor["at"] == at else None
    spot = candle["spx"] if candle else None
    seen = [r["candle"] for r in grid.values() if r["at"] <= at and r["candle"]]
    high = max((r["high"] for r in seen), default=None)
    low = min((r["low"] for r in seen), default=None)
    value = location(spot, low, high)
    return {"day":day, "entry":at, "nominal":nominal, "spot":spot, "session_high":high, "session_low":low,
            "location":value,"segment":label_segment(nominal), "core":nominal < clock("11:00"),
            "opening_complete":sum(r["at"] <= at for r in early_bars(grid)) == OR_SLOTS,
            "ranges":{str(h):completed_range(grid,nominal,h,at) if candle else None for h in (15,30)}}


def fixed_paths(feature, grid, session_close):
    at, nominal, spot = (feature[k] for k in ("entry","nominal","spot"))
    return {h: path(grid, at, at + int(h)*60, spot, "CALL")
            if nominal + int(h)*60 <= session_close else None for h in PRIMARY}


def causal_matches(features):
    """Pass only decision-time inputs to the original matching implementation."""
    projected = [{k:r[k] for k in ("day","entry","segment","location","ranges")} for r in features]
    if any(r["nominal"] not in CLOCKS or r["entry"] != r["nominal"] + DELAY for r in features):
        raise ValueError("outside the frozen completed observation grid")
    return selection(projected,"C02")


def attach(pairs, index):
    """Retain all matched identities when support is discovered."""
    links, unique, rows = [], {}, []
    for pair in pairs:
        d, x, y = (pair[k] for k in ("day","exposed","reference"))
        a,b = index[d,x], index[d,y]
        links.append((a,b))
        unique.setdefault((d,y),(a,b))
        supported = slr(a) is not None and slr(b) is not None
        rows.append(pair | {"condition":"C02","side":"CALL","paired_complete":supported,
                            "slr_exposed":a["label"]["slr"],"slr_reference":b["label"]["slr"],
                            "pair_delta":int(slr(a))-int(slr(b)) if supported else None})
    return links, unique, rows


def endpoint_estimates(links, unique, blocks):
    common = [(x,y) for x,y in links if x["label"]["complete"] and y["label"]["complete"]]
    refs = Counter((y["day"],y["entry"]) for _,y in common)
    return {"E01":diff(links,slr,blocks,True),
            "E02":diff(links,lambda r:r["label"]["delayed_unconditional"],blocks),
            "E03":diff(links,lambda r:r["label"]["delayed"],blocks),
            "E04":{h:{m:diff(links,lambda r:adverse(r,h,m),blocks)
                       for m in ("adverse","adverse_bp","terminal")} for h in PRIMARY},
            "E05":{f"{a}_{b}":diff(links,lambda r:r["label"]["incremental_peaks"][f"{a}_{b}"],blocks)
                   for a,b in STAGES},
            "E06":{h:tails(links,h,blocks) for h in PRIMARY},
            "E06_common":{h:tails(common,h,blocks) for h in ("60","120")},
            "unique_reference_sensitivity":diff(unique.values(),slr,blocks),
            "unique_references":len(refs),"reference_reuse":len(common)-len(refs),"max_reference_use":max(refs.values(),default=0)}


def date_support(dates, features, index, pairs):
    groups = defaultdict(list)
    for r in pairs:
        groups[r["day"]].append(r)
    complete = Counter()
    causal = Counter()
    opening = {}
    for r in features:
        day = r["day"]
        if all(r["ranges"][k] is not None for k in ("15","30")) and r["location"] is not None:
            causal[day] += 1
            complete[day] += index[day,r["entry"]]["label"]["complete"]
        opening[day] = r["opening_complete"]
    for d in dates:
        supported = [r["pair_delta"] for r in groups[d] if r["paired_complete"]]
        yield {"day":d,"matched_pairs":len(groups[d]),"supported_pairs":len(supported),
               "effect":sum(supported)/len(supported) if supported else None,"causal_marks":causal[d],
               "complete_marks":complete[d],"quality_date":complete[d] >= MIN_QUALITY_MARKS,
               "opening_complete":opening.get(d,False)}


def exposure_status(*, exposed, sealed, future, verified_nonexposure):
    # A known exposure wins over labels such as sealed or unassigned.
    if exposed:
        return "EXPLORATORY_EXPOSED"
    if sealed:
        return "SEALED_HOLDOUT"
    if future:
        return "PROSPECTIVE_NOT_ENROLLED"
    return "UNTOUCHED_CANDIDATE" if verified_nonexposure else "EXPOSURE_UNKNOWN"


def calendar_plan(authorization, signed, full_regular_dates, count):
    """Pure prospective design function. No registration, data or calendar access."""
    if not signed or type(authorization) is not date or count < 1:
        raise ValueError("authorization and fixed positive count are required")
    first_month = date(authorization.year + int(authorization.month == 12),
                       authorization.month % 12 + 1,1)
    if any(type(d) is not date for d in full_regular_dates) or sorted(set(full_regular_dates)) != full_regular_dates:
        raise ValueError("calendar must be uniquely ordered officially eligible dates")
    slots = [d for d in full_regular_dates if d >= first_month][:count]
    if len(slots) != count:
        raise ValueError("official calendar does not yet cover all planned slots")
    return slots


def cohort_lock(slots, observed, signed_cutoff):
    """Only decide whether a synthetic/design manifest is final. Never release content."""
    if not slots or sorted(set(slots)) != slots or not set(observed) <= set(slots):
        raise ValueError("unregistered or duplicated calendar slot")
    if signed_cutoff is None or signed_cutoff < slots[-1]:
        raise ValueError("no interim release")
    return [(d, observed.get(d,"MISSING")) for d in slots]
