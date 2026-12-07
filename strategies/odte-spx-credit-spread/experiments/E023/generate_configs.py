"""E023: derive the 12 candidate configurations (v26 / v27 / v28 x four pricing cells) from the committed v25 cell files.

Create-only: refuses to overwrite. Run from anywhere: python -B generate_configs.py
Differences from v25 are exactly those frozen in experiments/E023-final-design.md section 1 and revision 2 section 14.
Writes the configurations and configuration-manifest.json (differences + SHA-256 of every file, v25 sources included).
UTF-8, LF, no BOM, two-space indent, key order of the v25 file preserved.
"""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
E022 = HERE.parent / "E022"
CELLS = ["a1.0-b1.0", "a0.6-b0.6", "a0.6-b1.0", "a1.0-b0.6"]
CREDIT = {"strikeSelection": "CREDIT", "targetCredit": 1.1, "creditBandLow": 1.0, "creditBandHigh": 1.2}

ARMS = {
    26: ("B", "Credit-only", {}),
    27: ("C", "Credit + entry window 10:00-12:00 inclusive", {"entryEnd": "12:00"}),
    28: ("D", "Common Trading Foundation: Credit + entry window + Common Exit Policy",
         {"entryEnd": "12:00", "takeProfitFraction": 0.3, "exitTriggerBasis": "ADJUSTED_DEBIT"}),
}


def sha(b):
    return hashlib.sha256(b).hexdigest()


def dump(d):
    return (json.dumps(d, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def main():
    manifest = {"format": "e023-configuration-manifest/1", "design": "experiments/E023-final-design.md", "configs": []}
    for cell in CELLS:
        src = E022 / f"v25-{cell}.json"
        raw = src.read_bytes()
        base = json.loads(raw)
        assert dump(base) == raw, f"{src.name}: formatting differs from the canonical dump; refusing to guess"
        for version, (arm, label, extra) in ARMS.items():
            d = json.loads(raw)
            s = d["settings"]
            assert s.pop("shortDelta") == 0.1
            changes = {"removed": {"shortDelta": 0.1}, "added": {}, "changed": {}}
            new_settings = {}
            for k, v in s.items():  # keep v25 key order; credit keys go where shortDelta stood
                new_settings[k] = v
            for k, v in CREDIT.items():
                new_settings[k] = v
                changes["added"][k] = v
            for k, v in extra.items():
                if k in new_settings:
                    changes["changed"][k] = {"from": new_settings[k], "to": v}
                else:
                    changes["added"][k] = v
                new_settings[k] = v
            d["settings"] = new_settings
            d["version"] = version
            d["description"] = (f"EXPERIMENTAL CONFIGURATION (E023 arm {arm}, {label}; not an approved strategy, NOT ADOPTED): "
                                f"v25 (ADD +-500) with strikeSelection CREDIT (target adjusted entry credit 1.10, inclusive band "
                                f"[1.00, 1.20], no delta limit; shortDelta key removed) "
                                + {26: "and everything else unchanged",
                                   27: "and the entry window 10:00-12:00 inclusive (entryEnd 12:00); everything else unchanged",
                                   28: ", entry window 10:00-12:00 inclusive, and the Common Exit Policy (take profit D <= 0.30*C, "
                                       "stop D >= 2.00*C on the adjusted exit debit D = mark + slippage, both inclusive; latest exit 15:45); "
                                       "everything else unchanged"}[version])
            out = HERE / f"v{version}-{cell}.json"
            data = dump(d)
            with open(out, "xb") as f:
                f.write(data)
            manifest["configs"].append({
                "file": out.name, "version": version, "arm": arm, "cell": cell, "sha256": sha(data),
                "derivedFrom": f"experiments/E022/{src.name}", "derivedFromSha256": sha(raw), "settingsDifference": changes,
                "unchangedFromV25": "rules, every other setting, priceScenario, pricing, strategyClass, dataset"})
    out = HERE / "configuration-manifest.json"
    with open(out, "xb") as f:
        f.write(dump(manifest))
    print(len(manifest["configs"]), "configurations written")


if __name__ == "__main__":
    main()
