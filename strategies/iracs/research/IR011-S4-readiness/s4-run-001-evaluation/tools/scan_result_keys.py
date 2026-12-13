"""IR011-S4 S4-RUN-001: list every distinct key name of the released result.json and check the field-scope never-released names are absent.
Prints key names only, never values.   python3 -I -B scan_result_keys.py RESULT_JSON
"""
import json
import sys

NEVER = {"end", "missing", "expected", "valid", "observedMae", "mae", "bp", "timeToMae"}
keys = set()
outcome_values = set()


def walk(o, parent=""):
    if isinstance(o, dict):
        for k, v in o.items():
            keys.add(k)
            if k == "outcome" and isinstance(v, (str, int)):
                outcome_values.add(str(v))
            walk(v, k)
    elif isinstance(o, list):
        for v in o:
            walk(v, parent)


res = json.load(open(sys.argv[1], encoding="utf-8"))
walk(res)
print(f"distinct key names: {len(keys)}")
print("never-released names present:", sorted(keys & NEVER) or "none")
print("values of any scalar 'outcome' field (classification labels):", sorted(outcome_values)[:10] or "none (not a scalar)")
print("key names containing 'mae', 'magnitude' or 'bp' (case-insensitive):", sorted(k for k in keys if any(s in k.lower() for s in ("mae", "magnitude", "bp"))) or "none")
print("all key names:", ", ".join(sorted(keys)))
