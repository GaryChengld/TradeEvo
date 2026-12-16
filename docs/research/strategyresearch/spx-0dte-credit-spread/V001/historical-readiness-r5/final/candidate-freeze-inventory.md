# Candidate freeze inventory and authorized-run preflight

PREPARATION_ONLY. This inventory does not freeze the strategy, confer readiness or describe an authorized run.

| Candidate artifact | Revision or evidence |
| --- | --- |
| Strategy author and governance | StrategyResearch design 86e93134bd6f8049b7bee9fe99409039dc88ebb0 and governance 0d12d392a9511aed92b5bece5e104badf6e129f9. V001 r5 normative behavior and hypothesis boundaries. |
| Strategy implementation | d02c1c409e7c75b14af2df212c215211178447ba with source normalization 34f1645764e8b3733f7c0f6eae347a07564009da and adapter 82b794a978ffd3f9be00edeab74cd89e1f6df96b. |
| Guarded runner | 7b3d03a09b1196c6e119536a528758c61b7489a4. A reviewed release must provision trusted Owner verification material and pin the actual deployed runner and frozen revision. |
| Contract and decisions | [Accepted contract](../accepted-historical-contract.md), [Owner amendment](historical-contract-amendment.md), and both Owner decision records. C2 evidence still open. |
| Data/model/settings | [Candidate configuration and reproducibility manifest](candidate-historical-configuration-final.json) pins the calendar, census, input hashes, modeled PM rules, official settlement, timing, pricing, simulator, fees and reporting schema. The VIX qualification sidecar is unresolved. |
| Future run | Formal Coordinator/Owner readiness acceptance, exact frozen revision, separate signed Owner grant, run ID, output location, deploy artifact digest and actual run configuration are pending. |

After C2 is qualified, recheck the qualification sidecar against exact source bytes and qualified row ordinals. Reconfirm every calendar/date and match of rule-based eligibility to official settlement. Verify selected model/configuration and test the installed historical guard without running real inputs. Confirm charge-coverage labels and the three reporting layers. Confirm a separate Owner freeze decision and then a specific execution grant with correct signed bindings, clock validity and canonical output directory. An existing run ID causes a fail-closed output binding. Validate all input hashes and retain unavailable, excluded, attempted and unresolved counts. If any pin, provenance condition or authorization mismatches, stop before valuation.

The preparation candidate has no Owner grant and cannot be converted into a release by a mode or status switch. Evidence condition B1, formal acceptance, freeze and a separate activation review precede a first run. No artifact here is marked FROZEN.
