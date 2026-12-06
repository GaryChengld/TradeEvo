"""E008 randomization (algorithm E008-RNG-1): the frozen seed manifest for arms C and D.

Design: strategies/odte-spx-credit-spread/experiments/E008-add-information-value.md (revision 1, section 5).

Every random value comes from SHA-256 over ASCII text, so the result does not depend on the Python or Java version,
the operating system, threads, hash randomization or dictionary order.

  text encoding   UTF-8 of ASCII fields joined by "|", no trailing newline; integers in decimal without leading
                  zeros; dates yyyy-MM-dd; times HH:MM
  seed            seed_hex(arm, i) = hex SHA-256 of "E008-RNG-1|seed|<arm>|<master seed>|<i>", i = 0 .. N-1
  arm C draw      the lowest bit of the first byte of SHA-256("E008-RNG-1|C-draw|<seed hex>|<date>|<time>"):
                  0 -> C (the CALL point), 1 -> P (the PUT point); one draw per (seed, date, window step)
  u64 stream      u64(key, k) = the first 8 bytes, big-endian, of SHA-256("<key>|<k>"), k = 0, 1, 2, ...
  integer         uniform_int(stream, n): the next u64 below floor(2^64 / n) * n, modulo n (rejection; no bias)
  arm D           per seed and period, stream key "E008-RNG-1|D-perm|<seed hex>|<period>"; Fisher-Yates
                  (i = n-1 down to 1, j = uniform_int(i + 1), swap) over the period's dates in ISO order; a result
                  with a fixed point is redrawn with the same stream (uniform over derangements). The donor of
                  dates[t] is dates[perm[t]].

The manifest is canonical JSON (sorted keys, no spaces, ASCII, final newline). Seed ids are C0000..C0999 and
D0000..D0999. This module reads no data: the valid days per period are its only input.
"""

import hashlib
import json

ALGORITHM = "E008-RNG-1"
MASTER_SEED = 20261206
N_SEEDS = 1000
FORMAT = "e008-manifest/1"
CALL_RULE, PUT_RULE = "call-add-weak", "put-add-strong"
LAST_OPEN = "2026-11-24"
PERIOD_ORDER = ("development", "reference")
STEPS = tuple(f"{m // 60:02d}:{m % 60:02d}" for m in range(10 * 60, 15 * 60 + 1, 5))   # 10:00 .. 15:00, 61


class ManifestError(ValueError):
    pass


def _sha(text):
    return hashlib.sha256(text.encode("ascii"))


def seed_hex(arm, i, master=MASTER_SEED):
    return _sha(f"{ALGORITHM}|seed|{arm}|{master}|{i}").hexdigest()


def c_draw(seed, date, time):
    return "C" if _sha(f"{ALGORITHM}|C-draw|{seed}|{date}|{time}").digest()[0] & 1 == 0 else "P"


class Stream:
    """u64 values from SHA-256 of "<key>|<counter>"."""

    def __init__(self, key):
        self.key = key
        self.counter = 0

    def next_u64(self):
        x = int.from_bytes(_sha(f"{self.key}|{self.counter}").digest()[:8], "big")
        self.counter += 1
        return x


def uniform_int(stream, n):
    if n < 1:
        raise ValueError("n must be at least 1")
    limit = (2 ** 64 // n) * n
    while True:
        x = stream.next_u64()
        if x < limit:
            return x % n


def fisher_yates(stream, n):
    a = list(range(n))
    for i in range(n - 1, 0, -1):
        j = uniform_int(stream, i + 1)
        a[i], a[j] = a[j], a[i]
    return a


def derangement(stream, n):
    """(permutation without a fixed point, number of rejected shuffles)."""
    if n < 2:
        raise ValueError("a derangement needs at least 2 elements")
    redraws = 0
    while True:
        p = fisher_yates(stream, n)
        if all(p[i] != i for i in range(n)):
            return p, redraws
        redraws += 1


def applied_c(real, draw):
    """Arm C at a step with real code C, P, 0 or -: a real zero or an invalid ADD is kept."""
    return real if real in "0-" else draw


def applied_d(real, donor):
    """Arm D: the target's invalid ADD is kept; otherwise the donor's C or P, and 0 for a donor zero or invalid."""
    if real == "-":
        return "-"
    return donor if donor in ("C", "P") else "0"


def log_digest(lines):
    """The engine's AddOverrideLog digest: date -> (real codes, applied codes)."""
    h = hashlib.sha256()
    for d in sorted(lines):
        a, b = lines[d]
        h.update(f"{d}|{a}|{b}\n".encode("ascii"))
    return h.hexdigest()


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def seed_table_sha256(entry):
    table = {k: v for k, v in entry.items() if k in ("seedId", "seed", "calls", "donors")}
    return hashlib.sha256(canonical(table).encode("ascii")).hexdigest()


def _check_periods(periods):
    if set(periods) != set(PERIOD_ORDER):
        raise ManifestError(f"periods must be exactly {PERIOD_ORDER}")
    seen = set()
    out = {}
    for p in PERIOD_ORDER:
        days = sorted(periods[p])
        if len(set(days)) != len(days):
            raise ManifestError(f"{p}: duplicate dates")
        if seen & set(days):
            raise ManifestError(f"{p}: dates shared with another period")
        if any(not (len(d) == 10 and d[4] == "-" and d[7] == "-") or d > LAST_OPEN for d in days):
            raise ManifestError(f"{p}: every date must be yyyy-MM-dd and at most {LAST_OPEN}")
        if len(days) < 2:
            raise ManifestError(f"{p}: a derangement needs at least 2 days")
        seen |= set(days)
        out[p] = days
    return out


def build_manifest(periods, n_seeds=N_SEEDS, master=MASTER_SEED):
    periods = _check_periods(periods)
    days = periods["development"] + periods["reference"]
    c_list, d_list, shas = [], [], {}
    for i in range(n_seeds):
        s = seed_hex("C", i, master)
        entry = {"seedId": f"C{i:04d}", "seed": s,
                 "calls": {d: "".join(c_draw(s, d, t) for t in STEPS) for d in days}}
        c_list.append(entry)
        shas[entry["seedId"]] = seed_table_sha256(entry)
    for i in range(n_seeds):
        s = seed_hex("D", i, master)
        donors, redraws = {}, {}
        for p in PERIOD_ORDER:
            ds = periods[p]
            perm, k = derangement(Stream(f"{ALGORITHM}|D-perm|{s}|{p}"), len(ds))
            donors.update({ds[t]: ds[perm[t]] for t in range(len(ds))})
            redraws[p] = k
        entry = {"seedId": f"D{i:04d}", "seed": s, "donors": donors, "redraws": redraws}
        d_list.append(entry)
        shas[entry["seedId"]] = seed_table_sha256(entry)
    return {"format": FORMAT, "algorithm": ALGORITHM, "masterSeed": master, "nSeeds": n_seeds,
            "callRule": CALL_RULE, "putRule": PUT_RULE, "steps": list(STEPS), "periods": periods,
            "arms": {"C": c_list, "D": d_list}, "seedTableSha256": shas}


def manifest_bytes(manifest):
    return (canonical(manifest) + "\n").encode("ascii")


def verify_manifest(data, periods, n_seeds=N_SEEDS, master=MASTER_SEED):
    """The manifest bytes must equal a fresh regeneration from the same inputs, byte for byte."""
    expected = manifest_bytes(build_manifest(periods, n_seeds, master))
    if data != expected:
        try:
            got = json.loads(data)
            ids = [s.get("seedId") for arm in ("C", "D") for s in got.get("arms", {}).get(arm, [])]
            detail = f"{len(ids)} seed entries, {len(set(ids))} distinct ids"
        except ValueError:
            detail = "not JSON"
        raise ManifestError(f"the manifest differs from its regeneration ({detail})")
    return hashlib.sha256(data).hexdigest()
