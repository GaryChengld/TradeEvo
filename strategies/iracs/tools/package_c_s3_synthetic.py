"""Synthetic-only C-S3 integration proof; never opens source or historical artifacts."""
from __future__ import annotations

import argparse
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path

from iracs.artifacts import canonical, publish, sha
from iracs.package_c import (LIMITS, outcome_completeness, paired_two_side_brier,
                             paired_two_side_relative_pinball, reconcile_populations,
                             nslr_record, support_disposition)

C_S2_SEAL = "131c1144a291db32d1c2b33915f39694c683d94fcd3cca52c74478ae2d7c2ab9"
IR010_PREDICTION_SEAL = "2a83704639c27fa2c564fccf634062028db587faef1ab0e0561525b35fcccf17"
IR010_D02_REPORT = "559d1fe18e1324f586b71607ac1f161729f9b8fe1ff72ce6dc29ead75b400b79"
RUN = "PKC-C-S3-SYNTHETIC-001"


def _wire(value):
    if isinstance(value, Fraction):
        return f"{value.numerator}/{value.denominator}"
    if isinstance(value, float):
        return format(value, ".17g")
    if isinstance(value, dict):
        return {str(key): _wire(child) for key, child in value.items()}
    if isinstance(value, (tuple, list)):
        return [_wire(child) for child in value]
    return value


def run(root: Path):
    """Execute invented rows through populations, estimands, publication, and seal."""
    start = date(2026, 7, 1)
    dates = [(start + timedelta(days=i)).isoformat() for i in range(12)]
    scheduled, geometry, forecasts, labels = [], {}, {}, {}
    side_pc, side_brier, path_provenance, outcome_counts = {}, {}, [], {}
    for side in ("PCS", "CCS"):
        side_pc[side], side_brier[side] = {}, {}
        for di, day in enumerate(dates):
            date_cells, date_brier = [], []
            for clock in range(6):
                key = (day, 570 + clock * 5, side)
                scheduled.append(key)
                geometry[key] = {"state": "VALID", "ISD": "10"}
                horizons = {h: {"state": "COMPLETE", "mae": str(1 + (di + clock) % 2)} for h in LIMITS}
                labels[key] = {"anchor": "5000", "horizons": horizons}
                for model in ("R0", "REF", "REF-ALL"):
                    forecasts[(model, *key)] = {"state": "SUPPORTED"}
                date_cells.append((Fraction(8 + di % 3, 100), Fraction(10 + di % 3, 100)))
                date_brier.append((Fraction(8 + di % 3, 100), Fraction(10 + di % 3, 100)))
            # One synthetic equal-date, equal-cell pair per side/date.
            side_pc[side][day] = [(sum(x for x, _ in date_cells) / len(date_cells),
                                   sum(y for _, y in date_cells) / len(date_cells))]
            side_brier[side][day] = (sum(x for x, _ in date_brier) / len(date_brier),
                                     sum(y for _, y in date_brier) / len(date_brier))
    for side in ("PCS", "CCS"):
        populations = reconcile_populations(scheduled, geometry, forecasts, labels, side=side)
        path = [{"pathIdentity": f"{side}-path-{i}", "anchor": "5000",
                 "horizons": {h: {"mae": str(1 + i % 2)} for h in LIMITS}} for i in range(8)]
        provenance = nslr_record(path, "5000", "10", vector_version="IRACS-RLV-0.1",
                                 support_identity=IR010_PREDICTION_SEAL,
                                 value_identity=IR010_D02_REPORT,
                                 expected_path_identities=[row["pathIdentity"] for row in path])
        path_provenance.append({"side": side, "record": provenance})
        outcome_counts[side] = {"complete": sum(outcome_completeness(labels[k], "10")["classification"].startswith("COMPLETE")
                                                  for k in scheduled if k[2] == side)}
        if side == "PCS":
            population_summary = {side: {name: {"count": info["count"], "dates": info["dates"]}
                                         for name, info in populations.items()}}
        else:
            population_summary[side] = {name: {"count": info["count"], "dates": info["dates"]}
                                        for name, info in populations.items()}

    pc1 = paired_two_side_relative_pinball(side_pc, identity="PKC|SYNTHETIC|PC1", block=5, draws=200)
    pc3 = paired_two_side_brier(side_brier, identity="PKC|SYNTHETIC|PC3", block=5, draws=200)
    support = support_disposition(scheduled, minimum_dates=60)
    result = {"schema": "IRACS-PKC-C-S3-SYNTHETIC-RESULT-0.1", "run_id": RUN,
              "inputs": {"kind": "INVENTED_ONLY", "c_s2_seal": C_S2_SEAL,
                         "ir010_prediction_seal": IR010_PREDICTION_SEAL,
                         "ir010_d02_report": IR010_D02_REPORT},
              "populations": population_summary, "outcomes": outcome_counts,
              "nslrProvenance": path_provenance, "PC1": pc1, "PC3": pc3,
              "support": support, "sensitivity": {"all_dates": "DIAGNOSTIC_ONLY"},
              "prohibitedAccess": "NONE"}
    result = _wire(result)
    result_id = publish(root / "result", [result], schema=result["schema"], key_fields=("run_id",),
                        lineage={"run_id": RUN, "c_s2_seal": C_S2_SEAL,
                                 "ir010_seal": IR010_PREDICTION_SEAL})
    seal = {"schema": "IRACS-PKC-C-S3-SYNTHETIC-SEAL-0.1", "run_id": RUN,
            "result_artifact_identity": result_id, "result_sha256": sha(canonical(result)),
            "c_s2_seal": C_S2_SEAL, "ir010_prediction_seal": IR010_PREDICTION_SEAL,
            "prohibitedAccess": "NONE", "syntheticOnly": True}
    seal_id = publish(root / "seal", [seal], schema=seal["schema"], key_fields=("run_id",),
                      lineage={"result": result_id, "c_s2_seal": C_S2_SEAL,
                               "ir010_seal": IR010_PREDICTION_SEAL})
    return {"result_artifact_identity": result_id, "seal_artifact_identity": seal_id,
            "result_sha256": seal["result_sha256"], "path": str(root)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(run(args.output.resolve()))


if __name__ == "__main__":
    main()
