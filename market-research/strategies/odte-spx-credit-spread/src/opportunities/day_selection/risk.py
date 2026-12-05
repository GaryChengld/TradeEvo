"""Archive-only underlying risk, comparison families and stage-aware coverage."""

from itertools import product

from context_signals.market import HORIZONS, METRICS, SCOPES, describe, in_scope, matched
from market_context.analysis import CASES, SPREADS
from pattern_discovery.stats import holm
from .ledger import BOOKS


def distribution(rows):
    for horizon, metric in product(HORIZONS, (*METRICS, "penetration")):
        values = []
        for r in rows:
            v = (r["strike_paths"].get(horizon) if metric == "penetration"
                 else r["paths"].get(horizon, {}).get(metric))
            if v is not None:
                values.append(v)
        yield {"horizon": horizon, "metric": metric, "eligible": len(rows),
               "deadline_duration": describe([r["paths"][horizon]["duration"] for r in rows if horizon in r["paths"]])
               if horizon == "deadline" else None, **describe(values)}


def market_tables(cells, indexed_trades, timing, dates, blocks):
    raw_tables, actual_tables, paired_tables = [], [], []
    for spread in SPREADS:
        entries = [r for r in cells.values() if r["spread"] == spread]
        for scope in SCOPES:
            eligible = [r for r in entries if in_scope(r["entry"], scope)]
            for book in BOOKS:
                selected = [r for r in eligible if r["signals"][book] is True]
                raw_tables.extend({"variant": book, "spread": spread, "scope": scope, **r}
                                  for r in distribution(selected))
        for book, price, cap, scope in product(BOOKS, CASES, (1, 2), SCOPES):
            ids = [t["candidate_id"] for day in dates for t in indexed_trades[(book, spread, price, cap, day)]
                   if in_scope(t["entry"], scope)]
            actual_tables.extend({"variant": book, "spread": spread, "pricing": price, "cap": cap, "scope": scope, **r}
                                 for r in distribution([cells[k] for k in ids]))
        for scope, horizon, measure in product(("primary", "core"), HORIZONS, (*METRICS, "penetration")):
            eligible = [r for r in entries if in_scope(r["entry"], scope)]
            mask = lambda r: r["signals"]["E04"] if r["signals"]["B"] is True else None
            if measure == "penetration":
                value = lambda r: r["strike_paths"].get(horizon)
            else:
                value = lambda r: r["paths"].get(horizon, {}).get(measure)
            result = matched(eligible, mask, value, blocks)
            paired_tables.append({"unit": "raw_matched", "spread": spread, "scope": scope, "pricing": None,
                                  "horizon": horizon, "measure": measure, **result})
        for price, h, metric in product(CASES, HORIZONS, (*METRICS, "penetration")):
            subset = [r for r in timing if r["spread"] == spread and r["pricing"] == price]
            def path(row, arm):
                return (row[f"{arm}_strike_paths"].get(h) if metric == "penetration" else
                        row[f"{arm}_paths"].get(h, {}).get(metric))
            effects = {r["day"]: path(r, "e04") - path(r, "b") for r in subset
                       if path(r, "e04") is not None and path(r, "b") is not None}
            paired_tables.append({"unit": "common_date", "spread": spread, "scope": "primary", "pricing": price,
                                  "horizon": h, "measure": metric, **blocks.paired(effects)})
    family = [r for r in paired_tables if (r["scope"], r["spread"], r["horizon"], r["measure"]) ==
              ("primary", "d10w10", "30", "adverse_bp") and r["pricing"] in (None, "baseline")]
    holm(family + [{"p_normal_block": 1.} for r in family if r["p_normal_block"] is None])
    for row in family:
        enough = row["sessions"] >= 30 and (row["unit"] != "raw_matched" or
                                            min(row["matched_exposed"], row["matched_reference"]) >= 60)
        row["passed"] = bool(enough and row["mean"] <= -1 and row["ci_high"] < 0 and row.get("holm_p", 1) < .05)
    return raw_tables, actual_tables, paired_tables
