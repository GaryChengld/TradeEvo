"""E023 Level-2 synthetic matched-input oracle (design final, section 7; no historical data, no economic result).

Builds selection vectors with an INDEPENDENT oracle:
  * the PCV2 universe and the PCV2 closest-to-target choice come from Track B's own functions (`nearest`, `otm_grid`,
    `choose`), extracted by AST from the Track B git objects at the pinned commit (read-only; nothing in Track B is changed
    or imported as a module), and
  * the decision status is a second, separate implementation of the E023 status table (written from the specification,
    not from the Java code).
The Java test `Pcv2OracleVectorsTest` replays every vector through the production StrikeSelector.

This shows agreement of SELECTION LOGIC on identical synthetic inputs. It is NOT PCV2 historical reproduction (Level 1) and
NOT evidence of run equivalence between the Tracks.

Create-only output: tradeevo-app/src/test/resources/e023/pcv2-oracle-vectors.json (UTF-8, LF, deterministic seed).
Usage: python -B generate_oracle_vectors.py
"""
import ast
import hashlib
import json
import math
import random
import subprocess
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
TRACK_B = "track-b/initialize-market-research"
BASE = "market-research/strategies/odte-spx-credit-spread/src/opportunities/"
SOURCES = {"practical_selection.py": ("distance", "nearest", "choose"), "unconstrained_selection.py": ("otm_grid",)}
OUT = REPO / "tradeevo-app/src/test/resources/e023/pcv2-oracle-vectors.json"
SEED = 20261207
WIDTH = 10
TARGET, LOW, HIGH = 1.10, 1.00, 1.20


def git(*args):
    return subprocess.check_output(["git", "-C", str(REPO), *args], text=True, encoding="utf-8")


def load_pcv2():
    commit = git("rev-parse", TRACK_B).strip()
    ns = {"Decimal": Decimal, "ROUND_CEILING": ROUND_CEILING, "ROUND_FLOOR": ROUND_FLOOR}
    identity = {}
    for name, funcs in SOURCES.items():
        text = git("show", f"{TRACK_B}:{BASE}{name}")
        tree = ast.parse(text)
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name in funcs:
                segment = ast.get_source_segment(text, node)
                exec(compile(segment, f"{name}:{node.name}", "exec"), ns)
                identity[f"{name}:{node.name}"] = hashlib.sha256(segment.encode()).hexdigest()
    return commit, identity, ns


def status_oracle(shorts, credits, width=WIDTH):
    """Independent E023 status table. credits[i] is None (unresolved) or the adjusted credit; shorts that cannot be valued
    (long leg <= 0) are structural and are passed as credits[i] == "S"."""
    valued = [c for c in credits if c != "S"]
    if not valued:
        return "INVALID_PRICING", "IP1"
    unresolved = [c for c in valued if c is None]
    if len(unresolved) == len(valued):
        return "INVALID_PRICING", "IP2"
    in_band = [c for c in valued if c is not None and 0 < c < width and LOW <= c <= HIGH]
    if unresolved:
        return "INCOMPLETE_SEARCH", ("IC2" if in_band else "IC1")
    if in_band:
        return "FEASIBLE", "OK"
    outer = valued[-1]
    return ("INCOMPLETE_SEARCH", "IC3") if outer > HIGH else ("SUPPORTED_NO_FEASIBLE_SPREAD", "NF1")


def curve(rng, n):
    """A random, deliberately non-monotonic gross-credit curve over n strikes (some unresolved)."""
    kind = rng.choice(["decay", "bump", "noise", "rich", "poor", "plateau", "ties"])
    out = []
    for i in range(n):
        if kind == "decay":
            v = 4.0 * math.exp(-i / rng.uniform(4, 20))
        elif kind == "bump":
            v = 0.3 + 1.5 * math.exp(-((i - rng.randint(0, n - 1)) ** 2) / 50.0)
        elif kind == "noise":
            v = rng.uniform(0.2, 2.2)
        elif kind == "rich":
            v = rng.uniform(1.5, 3.0)
        elif kind == "poor":
            v = rng.uniform(0.05, 0.9)
        elif kind == "plateau":
            v = 1.10
        else:  # exact tie candidates around the target
            v = rng.choice([1.05, 1.15, 1.10, 1.0, 1.2, 0.9, 1.3])
        out.append(round(v, rng.choice([2, 3, 4, 6])))
    return out


def main():
    commit, identity, ns = load_pcv2()
    otm_grid, choose = ns["otm_grid"], ns["choose"]
    cfg = {"strike_grid": 5, "legacy_outer_anchor_distance": 30, "outer_offset_points": 500,
           "target_credit": TARGET, "credit_band": [LOW, HIGH]}
    rng = random.Random(SEED)
    vectors = []
    spots = [6000, 6000.0, 6003.2, 6004.99, 6000.01, 5999.99, 5997.5, 6012, 4800.4, 6500.05, 12, 30, 33.3, 400.1]
    for i in range(420):
        spot = rng.choice(spots) if i < 120 else round(rng.uniform(3000, 7000), rng.choice([0, 1, 2]))
        side = rng.choice(["CALL", "PUT"])
        slip = rng.choice([0.05, 0.025])
        shorts, _anchor = otm_grid(spot, side, cfg)
        gross = curve(rng, len(shorts))
        for j in range(len(gross)):
            if rng.random() < rng.choice([0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.003, 0.05]):
                gross[j] = None
        if rng.random() < 0.03:
            gross = [None] * len(gross)
        quotes, credits = [], []
        for short, g in zip(shorts, gross):
            long = short + WIDTH if side == "CALL" else short - WIDTH
            if long <= 0:
                credits.append("S")
                continue
            if g is None:
                credits.append(None)
                quotes.append({"short_strike": short, "long_strike": long, "baseline_credit": None, "executable": False})
                continue
            adj = min(WIDTH, max(0, g - slip))  # PCV2 `bounded(raw*1 - slippage, width)`
            ok = math.isfinite(adj) and 0 < adj < WIDTH and min(short, long) > 0
            credits.append(adj if ok else adj)
            quotes.append({"short_strike": short, "long_strike": long, "baseline_credit": adj, "executable": ok})
        # E023 compares min(width, gross) - slippage; for the in-band question both forms agree (checked by the Java test)
        e023 = [("S" if c == "S" else (None if c is None else (min(WIDTH, g) - slip)))
                for c, g in zip(credits, gross)]
        pick, _off, n_in = choose([q for q in quotes], spot, side, cfg)
        status, reason = status_oracle(shorts, e023)
        vectors.append({
            "id": i, "spot": spot, "side": side, "slippage": slip, "gross": gross, "shorts": shorts,
            "pcv2PickShort": pick["short_strike"] if pick else None, "pcv2InBand": n_in,
            "status": status, "reason": reason})
    doc = {"format": "e023-pcv2-oracle-vectors/1", "seed": SEED, "trackBCommit": commit, "trackBFunctionSha256": identity,
           "note": "Level-2 synthetic matched-input vectors; not PCV2 historical reproduction; not run equivalence",
           "width": WIDTH, "target": TARGET, "band": [LOW, HIGH], "vectors": vectors}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "xb") as f:
        f.write((json.dumps(doc, indent=1) + "\n").encode("utf-8"))
    from collections import Counter
    print(len(vectors), Counter(v["status"] for v in vectors), Counter(v["reason"] for v in vectors))


if __name__ == "__main__":
    main()
