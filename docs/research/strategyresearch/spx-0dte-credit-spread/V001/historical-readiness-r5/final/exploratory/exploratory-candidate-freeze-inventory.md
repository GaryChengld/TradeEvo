# V001 r5 exploratory candidate freeze inventory

**PREPARATION_ONLY.** These are candidate pins for future Owner review of the exploratory scope. V001 remains DRAFT / NOT_VALIDATED / NOT_FROZEN. Actual execution needs a separate freeze, trusted deployment and signed run grant.

| Item | Candidate pin |
| --- | --- |
| Strategy and Governance | StrategyResearch design 86e93134bd6f8049b7bee9fe99409039dc88ebb0 and Governance 0d12d392a9511aed92b5bece5e104badf6e129f9 |
| Strategy and integration | TradeEVO strategy d02c1c409e7c75b14af2df212c215211178447ba and exploratory runner/tests 4ec67b5528ff7e7ed07e3cc51faa68dec5530f8d |
| Historical contract | LF-normalized contract 59e068a04668d400d3ba267cbda7e8326c5a90bf52fec00ba112b6bd1a6186fe and prior amendment 6a81c1d6a3b4afdfa7a57b0383b85b4f6af89664b7274db68a62ac89f0c6091e |
| OD-H05 decision and amendment | Approval checkpoint e5fb4fa874c946e61dc7da89a30c2b435162f6d1, amendment LF SHA-256 50ad6d4873b43244e94360ca449576ae0b115a6115e8a0d376c538e8b49fdf23 |
| Fixed source evidence | LF population manifest 090b7d57c6587fe969e43d3a6ffbffb1605ec00d7144f1124976c9aed497047e and archive census digest 93a1073e3bb7581f5110acaaa55b3286708a935706661323f8321050166c6716. Population manifest binds each original file SHA-256. |
| VIX | Dated ET archived-label observation proxy and +90 elapsed seconds assumed availability. Exact approved sidecar 2a1ef58d5bcbd3175a156486e88257596eb00bc948f47d6cf61c05f568bdc351. |
| PM series, settlement and MODEL | Eligibility manifest LF digest 8e7acd2dee1047f2ce0dffeb7fc3c49e1a7975ed5c5e7b69497cfd5483a861ce. Controlled official settlement digest 535a00e94a38e39a65c553315e820517bfa89898d738a443e74ce9d20d60765b. MODEL tree 022c9af66ef37e16135985e8c054aaf7971462b3 and pricing config LF digest 932458277ec0ab178bdc57680235cbc46d5dcce2e34372d643bf443cfe3815ce. |
| Simulator, fees, reporting | Exact simulator and cost terms in the [candidate configuration](final-exploratory-candidate-configuration.json). Reporting schema v001-r5-first-evaluation-1, LF digest 592f671b371b24229a56fc359d9100f48173dba8a76401ab58bcfb93dd43dbf8, plus exploratory metadata in the pinned runner. |
| Candidate bytes and tests | Candidate SHA-256 d9398056b9e6e8d8a190cff63f1980da7cddd0932070b08688bd2da712b69798. The [readiness report](final-exploratory-historical-readiness-report.md) records 101 focused and 711 full passes and reproducible test commands. |

## Future first-run checklist

1. Obtain formal exploratory readiness acceptance and a separate Owner freeze for exact candidate revisions. Preserve original C2 as evidence-unqualified.
2. Confirm the separately reviewed deployment and trusted Owner verification material. Prepare an exact scoped release configuration with the accepted contract, both amendments, authorized sidecar, pinned population, runner revision, new run ID and canonical output. The candidate cannot be used as release configuration.
3. Check fixed archive and source-evidence fingerprints, official settlement and fees, output permissions, and the three-layer reporting and exploratory timing caveats. Keep the sidecar and controlled settlement outside Git. Any mismatch stops before evaluator or MODEL initialization.
4. Obtain a separate time-bounded signed Owner execution grant for that exact exploratory release. Verify that all signed bindings and output identity match. Use the stipulated delay and fixed population. Keep actual provider timing, vintage and possible look-ahead limitations explicit in any eventual output.

No step above authorizes or executes the first backtest.
