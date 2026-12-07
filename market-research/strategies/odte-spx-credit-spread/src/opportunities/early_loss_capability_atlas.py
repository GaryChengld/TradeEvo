"""Publish MR034's capability-only view after the archive stop gate."""
from collections import defaultdict
from html import escape
import json

from displacement_source import keyed
from early_loss_source import freeze, save
from post_entry_atlas import clock, doc, table
from practical_source import rows
from run_mr013_market import artifact

CODE = ("early_loss_capability_atlas.py",)


def render(root, dates, audits, observations, identities, cases):
    folder = root / "atlas"
    folder.mkdir()
    checks = defaultdict(list)
    for r in audits:
        checks[r["day"]].append(r)
    for day in dates:
        entry = identities[day]
        label = f"{entry[1]} at {clock(entry[0])}" if entry else "No frozen D01 admission"
        body = f'<p><a href="index.html">All sessions</a></p><h1>{day}</h1><p>{label}</p>'
        body += "<p>Archive capability only. Sequential replay and paired payoff evaluation were stopped by the support gate.</p>"
        body += table("Checkpoint support", ("Scenario", "Checkpoint", "Original lifecycle status", "Debit present",
                      "Usable prefix", "Adjusted observations", "Supported warning"),
                      ((r["scenario"], clock(r["checkpoint"]), r["applicability"], r["checkpoint_valuation_present"],
                        r["supported"], r["prefix_marks"], r["supported_warning"]) for r in checks[day]))
        for r in checks[day]:
            prefix = observations[r["id"], r["scenario"]]["observations"]
            body += table(r["scenario"] + " causal archive through checkpoint",
                          ("Available-at", "Original Policy D exit marker", "Archived adjusted liquidation debit"),
                          ((clock(x["at"]), x["policy_exit"], x["debit"]) for x in prefix))
        (folder / f"{day}.html").write_text(doc(f"MR034 capability {day}", body), encoding="utf-8", newline="\n")
    examples = "".join(f'<li><a href="{r["day"]}.html">{escape(k)} ({r["day"]})</a></li>'
                       if r else f"<li>{escape(k)} (absent)</li>" for k, r in cases.items())
    index = "<h1>MR034 capability atlas</h1><h2>Representative cases</h2><ul>" + examples + "</ul>"
    index += "<h2>Authorized dates</h2><nav>" + "".join(f'<a href="{d}.html">{d}</a>' for d in dates) + "</nav>"
    (folder / "index.html").write_text(doc("MR034 capability atlas", index), encoding="utf-8", newline="\n")
    return [f"atlas/{d}.html" for d in dates] + ["atlas/index.html"]


def run():
    a, m, rev = freeze("capability")
    q = json.loads(artifact(a, m, "capability.json"))
    if q["status"] != "FAIL":
        raise ValueError("use capability-only atlas for the registered stop")
    audits = rows(a, m, "checkpoint-support.jsonl.gz")
    observations = keyed(rows(a, m, "causal-lifecycle-observations.jsonl.gz"), ("id", "scenario"))
    identities = {r["day"]: r["identity"] for r in rows(a, m, "entry-identity.jsonl.gz")}
    predicates = {
        "Original exits before checkpoint": lambda r: r["applicability"] == "RESOLVED_BEFORE",
        "Original priority at exact checkpoint": lambda r: r["applicability"] == "RESOLVED_AT",
        "Checkpoint value present but prefix unusable": lambda r: r["checkpoint_valuation_present"] and not r["supported"],
        "Known open with no adjusted checkpoint mark": lambda r: r["applicability"] == "KNOWN_OPEN" and not r["checkpoint_valuation_present"],
        "Confirmed threshold crossing on supported prefix": lambda r: r["supported_warning"] is True,
        "Unknown original status": lambda r: r["applicability"] == "UNKNOWN_LIFECYCLE",
    }
    cases = {k: next((r for r in audits if test(r)), None) for k, test in predicates.items()}
    save("publication", m["dates"], CODE, {"capability_commit": rev, "capability_outputs": m["outputs_sha256"]},
         {"cases.json": cases}, {}, lambda out: render(out, m["dates"], audits, observations, identities, cases))


if __name__ == "__main__":
    run()
