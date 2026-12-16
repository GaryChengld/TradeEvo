# V001 r5 First Backtest authorization request and checklist

**PENDING_OWNER_APPROVAL.** Request separate approval for exactly one run, proposed ID **v001-r5-exploratory-001**, scoped to **EXPLORATORY_HISTORICAL_MODEL_EVALUATION**. This document is for review. No release configuration, trust resource, or signed grant is issued here.

## Fixed bindings and outstanding confirmations

| Binding | Exact value or outstanding confirmation |
| --- | --- |
| Frozen identity | spx-0dte-credit-spread / V001 / r5, freeze tag v001-r5-exploratory-freeze-2026-12-16 |
| Strategy design / governance / strategy implementation | 86e93134bd6f8049b7bee9fe99409039dc88ebb0 / 0d12d392a9511aed92b5bece5e104badf6e129f9 / d02c1c409e7c75b14af2df212c215211178447ba |
| Frozen executable code and runner | Both 4ec67b5528ff7e7ed07e3cc51faa68dec5530f8d. Use for frozenStrategyRevision and runnerRevision. |
| Base contract and prior amendment | LF SHA-256 59e068a04668d400d3ba267cbda7e8326c5a90bf52fec00ba112b6bd1a6186fe and 6a81c1d6a3b4afdfa7a57b0383b85b4f6af89664b7274db68a62ac89f0c6091e |
| OD-H05 | ownerDecision OD-H05. Accepted amendment LF SHA-256 50ad6d4873b43244e94360ca449576ae0b115a6115e8a0d376c538e8b49fdf23. |
| Population | 2026-04-01 through 2026-11-24 inclusive. LF manifest SHA-256 090b7d57c6587fe969e43d3a6ffbffb1605ec00d7144f1124976c9aed497047e. Verify listed raw source hashes and absence of the 17 missing scheduled files. |
| Sidecar and official settlement | Sidecar raw SHA-256 2a1ef58d5bcbd3175a156486e88257596eb00bc948f47d6cf61c05f568bdc351. Settlement raw SHA-256 535a00e94a38e39a65c553315e820517bfa89898d738a443e74ce9d20d60765b. |
| PM eligibility, pricing, reporting | Eligibility LF SHA-256 8e7acd2dee1047f2ce0dffeb7fc3c49e1a7975ed5c5e7b69497cfd5483a861ce. Pricing LF SHA-256 932458277ec0ab178bdc57680235cbc46d5dcce2e34372d643bf443cfe3815ce. Reporting schema v001-r5-first-evaluation-1. |
| Canonical output parent | **Owner to specify one existing, access-controlled absolute directory.** Use the runner's resolved real path as the signed outputDirectory and CLI output argument. The child v001-r5-exploratory-001 must not exist. No destination has been selected. |
| Run, deployment and release bytes | Confirm the proposed run ID, approved JDK 25.0.4.1 and release classpath/artifact digest, locations of byte-pinned archive and evidence bundle, and SHA-256 of the exact release JSON bytes after those locations are bound. |
| Trust and grant | Owner to approve the deployment's public Ed25519 verification material and confirm its fingerprint, approve a specific validity window and separately sign the exact grant bytes. No private key handling by TradeEVO preparation. |

Use the [freeze manifest](v001-r5-exploratory-freeze-manifest.json) for immutable settings. The future release JSON must separately have status HISTORICAL_RELEASE, evaluationScope EXPLORATORY_HISTORICAL_MODEL_EVALUATION, ownerDecision as the string OD-H05, the confirmed runId and archiveDirectory, and the pinned fields designCommit, governanceCommit, implementationCommit, frozenStrategyRevision, runnerRevision, contractDigest, amendmentDigest, exploratoryAmendmentDigest, populationDigest, vixEvidenceDigest, eligibilityDigest, settlementDigest and reportingSchema. Compute configurationDigest from exact release JSON bytes. The reviewed PREPARATION_ONLY candidate remains unchanged and cannot be used as release JSON.

The reviewed deployment supplies the package-relative resource com/tradeevo/strategies/spxv001/v001-r5-owner-release-trust.json with publicKey (Base64 X.509 DER Ed25519), frozenStrategyRevision and runnerRevision. The grant envelope must use scope OWNER_AUTHORIZED_HISTORICAL and UTC notBefore and exclusive expiresAt. Its binding object must match frozenStrategyRevision, runnerRevision, contractDigest, amendmentDigest, populationDigest, configurationDigest, runId, outputDirectory, evaluationScope, ownerDecision, exploratoryAmendmentDigest and vixEvidenceDigest exactly. The detached signature is the raw Ed25519 signature over exact grant file bytes. A trusted deployment, public key and signed grant remain future prerequisites.

## Minimum operational checklist after separate authorization

1. Confirm freeze tag and manifest digest, exact frozen code, repository state and release classpath against the approved deployment record.
2. Bind and hash the approved separate release configuration. Verify the trusted public key fingerprint, detached signature, validity window, exact binding and exploratory scope before any actual run.
3. Verify original source archive fingerprints, fixed present/absent census, approved VIX sidecar, exact-series official settlement, eligibility and pricing pins. The controlled bundle must supply accepted-historical-contract.md, historical-contract-amendment.md, accepted-od-h05-amendment.md, population-and-pm-series.json, proposed-exploratory-vix-quality-sidecar.json, modeled-pm-eligibility.json, official-pm-settlement-mapping-r5.json and pricing-models.json.
4. Verify the approved canonical output parent exists and is access-controlled, and that its run ID child is absent. Complete source-only fail-closed preflight. Any digest, path, scope, clock or grant discrepancy stops execution. Guarded HISTORICAL additionally performs its binding and bundle checks before evaluation.
5. Execute once over the complete frozen population. Keep missing, unresolved and unattempted census dispositions distinct. On failure, preserve diagnostics for review without retrying under the same authorization.
6. Preserve exact release, grant, signature, deployment, source and output fingerprints, and the complete three-layer report in controlled storage. Stop for Coordinator review. Evidence transfer and publication require separate authorization.

### Future PowerShell commands for the approved environment

Set RunnerJava, ReleaseClasspath, ReleaseConfig, OwnerGrant, OwnerSignature, ApprovedBundle, ApprovedArchive and ApprovedOutputParent to the confirmed values. ReleaseClasspath must contain the frozen bridge classes, runtime dependencies and reviewed trust resource. ApprovedArchive must equal archiveDirectory in the signed release config. These commands were not executed during freeze.

~~~powershell
git rev-parse 'v001-r5-exploratory-freeze-2026-12-16^{commit}'
git rev-parse --verify '4ec67b5528ff7e7ed07e3cc51faa68dec5530f8d^{commit}'
Get-FileHash -Algorithm SHA256 -LiteralPath $ReleaseConfig, $OwnerGrant, $OwnerSignature
$bridge = 'com.tradeevo.strategies.spxv001.V001HistoricalBridge'
& $RunnerJava -cp $ReleaseClasspath $bridge PREFLIGHT (Join-Path $ApprovedBundle 'population-and-pm-series.json') (Join-Path $ApprovedBundle 'official-pm-settlement-mapping-r5.json') (Join-Path $ApprovedBundle 'pricing-models.json') $ApprovedArchive
if ($LASTEXITCODE -ne 0) { throw 'Source-only preflight failed' }

# Actual run. Proceed only after the separate authorization and checks above.
& $RunnerJava -cp $ReleaseClasspath $bridge HISTORICAL $ReleaseConfig $OwnerGrant $OwnerSignature $ApprovedBundle $ApprovedOutputParent
if ($LASTEXITCODE -ne 0) { throw 'Historical run stopped. Preserve diagnostics for review.' }
~~~

PREFLIGHT verifies source integrity and census. Its generic VIX counters do not replace the frozen OD-H05 coverage evidence or verify the grant. The guarded run checks the signed bindings, exact sidecar and contracts before evaluation. The expected controlled report location is the Owner-approved canonical output parent followed by the approved run ID and report.json.
