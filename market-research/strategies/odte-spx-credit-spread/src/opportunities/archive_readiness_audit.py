"""Reconcile historical support from existing raw and adjusted availability records only."""
from collections import Counter, defaultdict
import json

from archive_readiness_source import MR027, MR032, MR034, parent, registration, save, source_reports
from context_signals.source import market_inputs
from displacement_source import keyed
from dual_location_admission import position_key
from pattern_discovery.pricing_clock import delayed_marks
from phase1.data import BAR, label
from post_entry_lifecycle import SCENARIOS
from pricing_sensitivity_source import archive25
from pricing_sensitivity_support import phase_parameters
from practical_source import market_profile, rows
from run_mr013_market import artifact

CODE = ("archive_readiness_source.py", "archive_readiness_audit.py")
HORIZONS = dict(zip((str(n) for n in (0,5,10,15,20,25,30,45,60,90,120)), (n*60 for n in (0,5,10,15,20,25,30,45,60,90,120))))
A, B, C, D, E, F, G, H, I, J = ("RAW_SPX_MISSING", "RAW_VIX_MISSING", "RAW_INTERVAL_MISSING",
    "NORMALIZATION_OR_ALIGNMENT_FAILURE", "VALUATION_NOT_GENERATED", "LIFECYCLE_TRUNCATION",
    "ARCHIVE_SERIALIZATION_OMISSION", "IDENTITY_OR_CORRESPONDENCE_FAILURE", "OTHER_VERIFIED_REASON", "UNKNOWN")
PRECEDENCE = (A, B, C, D, E, F, G, H, I, J)


def cause(flags):
    return next((r for r in PRECEDENCE if r in flags), J)


def input_support(grid, inventory, mark, at, previous):
    row = grid.get(mark, {})
    spx = bool(row.get("candle"))
    vix = row.get("vix") is not None and row.get("at") == at
    flags, detail = set(), []
    if not spx:
        start = label(mark - BAR)
        if start in inventory["duplicate_candle_labels"] or start in inventory["invalid_candle_values"]:
            flags.add(D)
            detail.append("duplicate_or_invalid_original_candle")
        elif start in inventory["missing_candle_labels"]:
            flags.add(A)
        else:
            flags.add(J)
    if not vix:
        why = row.get("vix_status")
        if why == "duplicate" or row.get("at") != at and row:
            flags.add(D)
        elif row.get("vix_raw") is not None:
            flags.add(I)
        elif why in ("missing_or_after_mark", "missing") and row.get("at") == at:
            flags.add(B)
        else:
            flags.add(J)
        detail.append("vix:" + str(why))
    if not previous:
        detail.append("no_previous_eligible_price_clock")
    return spx, vix, spx, flags, detail


def audit_rows(positions, admission_ids, life, grid, inventory, marks):
    for p in positions:
        entry, end, ident = p["entry"], p["deadline"], p["id"]
        clos, interval = set(p["raw_clocks"]), set(p["raw_interval_clocks"])
        hs = {entry + v: k for k, v in HORIZONS.items() if entry + v <= end}
        for scenario in SCENARIOS:
            f = life[ident, scenario]
            resolved = f["end"]
            adjusted = {t for t, _ in f["headroom"]}
            raw_prefix = adjusted_prefix = complete_prefix = True
            for t in range(entry, end+1, BAR):
                is_entry = t == entry
                nominal = p["geometry"]["nominal"] + (t-entry)
                previous = nominal-BAR in marks
                spx, vix, ohlc, inputs, detail = input_support(grid, inventory, nominal, t, previous)
                raw = t in clos
                intr = t in interval or is_entry
                adj = t in adjusted or is_entry and f["outcome"]["credit"] is not None
                if raw != (nominal in marks):
                    detail.append("raw_archive_and_original_input_clock_disagree")
                raw_prefix &= raw
                adjusted_prefix &= adj
                complete_prefix &= adj and (intr or t == end)
                raw_reasons, intr_reasons, adj_reasons = set(), set(), set()
                if not raw:
                    raw_reasons.update(inputs or (J,))
                if not intr:
                    if raw and not previous:
                        intr_reasons.add(I)
                        detail.append("path_builder_omitted_interval_without_previous_mark")
                    elif not raw:
                        intr_reasons.update(inputs or (J,))
                    else:
                        intr_reasons.add(J)
                if not adj:
                    if raw and resolved is not None and t > resolved:
                        adj_reasons.add(F)
                        detail.append("adjusted_export_ends_at_original_exit")
                    elif raw and resolved is not None and t < resolved and f["status"] == "deadline_liquidation":
                        adj_reasons.add(G)
                        detail.append("MR020_export_skips_deadline_path")
                    elif not raw:
                        adj_reasons.update(inputs or (J,))
                    else:
                        adj_reasons.add(J)
                flags = {"raw": raw_reasons, "interval": intr_reasons, "adjusted": adj_reasons}
                yield {"day": p["day"], "id": ident, "side": p["side"], "scenario": scenario, "at": t,
                       "D01": ident in admission_ids, "landmarks": [hs[t]] if t in hs else [],
                       "at_deadline": t == end, "raw_spx": spx, "causal_vix": vix, "raw_ohlc": ohlc,
                       "interval_inputs": ohlc and previous if not is_entry else None, "raw": raw,
                       "raw_interval": intr if not is_entry else None, "adjusted": adj,
                       "raw_prefix": raw_prefix, "adjusted_prefix": adjusted_prefix, "interval_prefix": complete_prefix,
                       "scope": "unknown" if resolved is None else "active" if t <= resolved else "after_exit",
                       "primary": {k: cause(v) if v else None for k, v in flags.items()},
                       "reason_flags": {k: sorted(v, key=PRECEDENCE.index) for k,v in flags.items()},
                       "detail": detail}


class Census:
    def __init__(self):
        self.matrix = defaultdict(Counter)
        self.dates = defaultdict(set)
        self.causes = defaultdict(Counter)
        self.physical = defaultdict(set)
        self.positions = defaultdict(set)
        self.cause_dates = defaultdict(set)
        self.d01_30 = {}

    def record(self, r):
        h = r["landmarks"] + (["deadline"] if r["at_deadline"] else [])
        cohorts = ("PCV2", "D01") if r["D01"] else ("PCV2",)
        for cohort in cohorts:
            for name in h:
                key = cohort, r["scenario"], name
                for scope in ("all", r["scope"]):
                    m = self.matrix[key + (scope,)]
                    m["expected"] += 1
                    for k in ("raw_spx", "causal_vix", "raw_ohlc", "interval_inputs", "raw", "raw_interval",
                              "adjusted", "raw_prefix", "adjusted_prefix", "interval_prefix"):
                        m[k] += r[k] is True
                    self.dates[key + (scope, "eligible")].add(r["day"])
                    if r["adjusted"]:
                        self.dates[key + (scope, "adjusted")].add(r["day"])
                    if r["interval_prefix"]:
                        self.dates[key + (scope, "interval_prefix")].add(r["day"])
                    for stream, primary in r["primary"].items():
                        if primary:
                            m[stream + "/" + primary] += 1
            for stream, primary in r["primary"].items():
                if primary:
                    key = cohort, stream, primary
                    self.causes[key][r["scenario"]] += 1
                    self.physical[key].add((r["id"], r["at"]))
                    self.positions[key].add(r["id"])
                    self.cause_dates[key].add(r["day"])
        if r["D01"] and "30" in h:
            self.d01_30[r["id"], r["scenario"]] = r

    def results(self):
        matrix = {"/".join(k): dict(v) | {s + "_dates": len(self.dates[k + (s,)]) for s in
                     ("eligible", "adjusted", "interval_prefix")} for k,v in sorted(self.matrix.items())}
        causes = {"/".join(k): dict(v) | {"unique_position_clocks":len(self.physical[k]),
                  "positions":len(self.positions[k]), "dates":len(self.cause_dates[k])}
                  for k,v in sorted(self.causes.items())}
        return matrix, causes


def run():
    registration()
    raw, rm = parent(MR027, "support-freeze.json")
    a, am = parent(MR032, "admission-freeze.json")
    cap, cm = parent(MR034, "capability-freeze.json")
    _, _, l, lm = archive25()
    dates, attest = market_inputs()
    phase, _, phase_hash = phase_parameters()
    if any(m["dates"] != dates for m in (rm, am, cm, lm)) or len(dates) != 148:
        raise ValueError("original archive date mismatch")
    picked = rows(raw, rm, "capability-ledger.jsonl.gz")
    if len(picked) != 5195 or sum(r["complete"] for r in picked) != 1588:
        raise ValueError("MR027 raw-capability counts differ")
    active = {position_key(r)[2] for r in rows(a, am, "admission-ledger.jsonl.gz")
              if r["book"] == "D01" and r["admission"]}
    prefix_checks = rows(cap, cm, "checkpoint-support.jsonl.gz")
    if len(active) != 143 or active != {r["id"] for r in prefix_checks}:
        raise ValueError("frozen D01 cohort differs")
    life = keyed(rows(l, lm, "lifecycles.jsonl.gz"), ("id", "scenario"))
    if len(life) != 10390 or {r["id"] for r in picked} != {k[0] for k in life}:
        raise ValueError("archived adjusted identity mismatch")
    by_day = defaultdict(list)
    for r in picked:
        by_day[r["day"]].append(r)
    census = Census()

    def ledgers():
        for day in dates:
            grid, inventory = market_profile(day, attest)
            if day not in by_day:
                continue
            cutoff = {r["deadline"] for r in by_day[day]}
            if len(cutoff) != 1:
                raise ValueError("original scheduled cutoff mismatch within the date")
            marks, _ = delayed_marks(grid, 0, phase["indicator_capture_delay_seconds"], next(iter(cutoff)))
            for r in audit_rows(by_day[day], active, life, grid, inventory, marks):
                census.record(r)
                if any(r["primary"].values()):
                    yield r

    # The streaming tape populates counters before their deterministic publication.
    registration()
    scan_count = sum(1 for _ in ledgers())
    matrix, causes = census.results()
    qc = json.loads(artifact(cap, cm, "capability.json"))
    for s in SCENARIOS:
        g = [r for r in prefix_checks if r["scenario"] == s and r["applicability"] == "KNOWN_OPEN"]
        marks = [census.d01_30[r["id"], s] for r in g]
        source = qc["scenarios"][s]
        if (len(g), sum(r["adjusted"] for r in marks), sum(r["adjusted_prefix"] for r in marks)) != (
                source["known_open"], source["present_open_checkpoint"], source["supported_checkpoint"]):
            raise ValueError("MR034 published 30-minute counts differ from historical join")
    def missing_again():
        for day in dates:
            if not by_day[day]:
                continue
            grid, inventory = market_profile(day, attest)
            marks, _ = delayed_marks(grid, 0, phase["indicator_capture_delay_seconds"], by_day[day][0]["deadline"])
            yield from (r for r in audit_rows(by_day[day], active, life, grid, inventory, marks)
                        if any(r["primary"].values()))
    save("historical", dates, CODE, {"historical_prices_generated": False, "strategy_replay": False},
         {"capability-matrix.json": matrix, "root-cause-summary.json": causes,
          "source-reconciliation.json": {"sessions":148, "morning_marks":3552, "side_marks":7104, "selected":5195,
              "D01":143, "raw_MR027_complete":1588, "MR034":qc, "missing_scenario_slots":scan_count,
              "phase":phase_hash, "parents":source_reports(), "MR025":lm["outputs_sha256"]["lifecycles.jsonl.gz"],
              "MR027":rm["outputs_sha256"], "MR034_outputs":cm["outputs_sha256"]}},
         {"missingness-ledger.jsonl.gz": missing_again()})


if __name__ == "__main__":
    run()
