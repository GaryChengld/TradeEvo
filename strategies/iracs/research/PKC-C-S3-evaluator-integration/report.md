# C-S3 synthetic integration report

**Scope:** invented fixtures only. The C-S2 seal was independently checked using its read-only publication verifier in the approved native Windows Python 3.12 venv. No IR010 forecast/value files, historical outcomes, market data, matching, repricing, or backtest were opened.

## Execution evidence

- C-S2 seal: `131c1144a291db32d1c2b33915f39694c683d94fcd3cca52c74478ae2d7c2ab9`; read-only verifier confirmed the sealed 14,208 geometry records and published inventory.
- IR010 lineage references are pinned by identity only: prediction seal `2a83704639c27fa2c564fccf634062028db587faef1ab0e0561525b35fcccf17`, D02 report `559d1fe18e1324f586b71607ac1f161729f9b8fe1ff72ce6dc29ead75b400b79`.
- C-S3 synthetic result artifact: `952c4c382374c8226ac0906bc40ab8eb335feedb69036ef9eb5b9f1194dcfadf`.
- C-S3 synthetic final seal: `6d83f1fbf6c1100f1b61125fa5298d56207535b2b30832b5f732d6c19dc467b4`.
- A separate read-only process verified the result artifact hash and final seal successfully.

The saved artifacts are under `evidence/synthetic-001`. The generator and independent verifier are `strategies/iracs/tools/package_c_s3_synthetic.py` and `strategies/iracs/tools/verify_package_c_s3_synthetic.py`.

## Implemented and verified

The existing evaluator exposes ADR quantile/pinball, exact joint-path NSLR, partial outcome classification and bounds, G0-G5 reconciliation, P90 guards, calibration, AUC, reliability, support rules, frozen local verdicts, and sensitivity labels. This change adds path provenance checks and equal-side paired PC estimators that share date-block draws across sides. Synthetic tests cover those additions and the result/seal verification.

## Remaining C-S4 work

This integration proof is not a full C-S4 execution package. The synthetic driver exercises a bounded synthetic scoring path; it does not yet assemble every prespecified metric, sensitivity, and report table from the sealed IR010 selections and C-S2 geometry. No owner authorization template or runnable C-S4 command is frozen here. Do not execute C-S4 until those items are implemented and reviewed, then issue a separate authorization.
