# MR039 evidence and verification

| Source | Reconciliation |
| --- | --- |
| MR020 | Authenticated original market-only manifest and historical code hashes. Exact observed session fields and Call risk paths. |
| MR021 | Authenticated historical admissions receipt and report as metadata. Its strategy verdict remains fixed. |
| MR028 | Verified original and independent market freeze receipts and code hashes. Rebuilt all 3,552 Call feature/primary path keys, all 237 pairs on 81 dates, exact primary effect and interval, reference reuse, one-per-reference sensitivity and registered tail diagnostics. |
| MR029 | Authenticated the frozen Call Location candidate and original concept of prospective confirmation, including original family-continuity sensitivity. |
| MR030/MR031 | Authenticated archived receipt/report blobs as metadata. Sequential selection failed progression; same-side unions failed precision preservation. |
| MR032/MR033 | Authenticated frozen daily entry reference, archived risk-state study receipt and reports. D01 is exploratory and D02 failed progression. |
| MR034/MR037 | Authenticated archive support and historical parity receipts and reports. D03 remains insufficiently supported. |
| MR038 | Authenticated final report and evaluation receipt blob without opening economic artifacts. D04 did not advance. |
| MR012 and Track A | Authenticated the MR012 candidate registry and observation protocol, and the exact read-only Track A registry revision. The seven sealed dates remain outside the protocol. |

Metadata SHA-256 values for each parent receipt/report live in the exposure inventory. The external market lineage includes the exact MR020/MR028 manifest hashes and MR028's inherited source reconciliation for opened profiles. The two accepted executions reproduced all seven deterministic artifact hashes, including the pre-outcome pairing identity, exposure inventory, date support and power plan. See the [parity and reproduction receipt](readiness-receipt.json).

## Reproduction

From the Track B worktree with the preregistration in ancestry, set `PYTHONPATH` to strategy `src/opportunities` and run `python -m call_location_readiness` twice in fresh processes. Use the repository NumPy/SciPy environment. Compare the output maps in the run manifests and hash each file. Neither command takes cohort, calendar, raw data, pricing or economic inputs. Runs read only the exact allowlisted market tapes and the discovered date set from the independently fingerprinted MR001/MR002 opened metadata. A request outside that set or for a non-market artifact fails before the relevant content accessor.

Runs are stored under `C:\Workspaces\sharedData\ODTE-SPX\market-research\MR039-call-location-confirmation-readiness\runs`. Primary `20261207T233049Z-cd59da1de5`. Independent reproduction `20261207T233117Z-c1db97f544`. The manifest identifies the immutable results and compressed causal/match ledgers. Test scope uses the complete strategy unittest directory; common Track B tests currently contain a README. All 376 tests passed, including 11 focused synthetic cases. [Test receipt](test-receipt.json)

## Corrections

The initial preregistration described the six clock segments as equal lengths. Source review caught that wording before calculation. Clarification `a6a0a8a3d44467328c1c5c572b8fa58022f5900b` records the exact MR020 boundaries and retains the original rule. An initial source preflight compared MR020's historical code manifest against every current source file and failed because an unrelated inherited valuation file had changed. Authentication now checks source blobs at the original freeze revisions. The second preflight used a helper that also insists the working-tree file equals the historical blob. It was replaced with the read-only Git blob accessor for historical code and the Track A registry. Both preflights stopped before opening the causal/outcome tapes or producing output. Accepted causal, matching, outcome and planning definitions were unchanged. The test runner uses Python's standard platform fallback for the optional Windows WMI import, as established in MR038.
