# MR020 adverse movement risk discovery

[Specification](specification.md) · [Accepted PCV2](pcv2-acceptance.md) · [Frozen market findings](market-findings.md) · [Report](report.md) · [Evidence register](evidence-register.md) · [Verification](verification.md)

The core estimand is 15-minute adverse SPX excursion with equal-date inference. The separately committed Stage A precedes the exact PCV2 outcome join. Adverse market risk, modeled debit risk and historical opportunity labels have different observation times. All research uses the authorized reused dates.

## Reproduction

From the Track B worktree with the existing Python environment:

```powershell
$env:PYTHONPATH='market-research/strategies/odte-spx-credit-spread/src/opportunities'
$env:OPENBLAS_NUM_THREADS='1'
python -B -m risk_discovery_market
python -B -m risk_discovery_join
python -B -m unittest discover -s market-research/strategies/odte-spx-credit-spread/tests
python -B market-research/strategies/odte-spx-credit-spread/studies/MR020-adverse-movement-risk-discovery/verify_reproduction.py
```

After the two joined runs, pass their IDs to `python -B -m risk_discovery_diagnostics JOINED REPRODUCTION` to reproduce the extra descriptive tables. Open the atlas in the joined output directory. See [schemas and source authentication](artifact-schema.md).
