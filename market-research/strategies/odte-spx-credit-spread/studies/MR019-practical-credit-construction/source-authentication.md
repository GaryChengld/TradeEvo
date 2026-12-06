# MR019 source authentication

| Input | Authentication and permitted use |
| --- | --- |
| MR001 daily generated market profiles | The opened schedule and generated manifest must match the audited MR002 source list. Each generated profile is checked against its recorded SHA-256 before use. Stage A projects the scheduled completed SPX spot, contemporaneous accepted VIX, availability time and scheduled expiration used by the existing calculator. |
| MR006-S01 Policy D archive | The committed replay manifest and all 148 day digests are checked against the MR017 entry freeze. The original 21,312 quote identities and archived Policy D cells must match exactly. |
| MR010 market descriptors | The committed market-only receipt supplies the original Consolidation and Consolidation plus ADD divergence flags. The study uses their exact date, available-at second and spot. |
| MR015 labels and windows | The archived labels, windows, stable robust identities and daily profiles are authenticated against the committed discovery receipt and individually reconciled to the prior candidate tapes. |
| MR016 market tapes | The committed feature and market-only receipts authenticate the historical causal inputs and market-risk endpoints. The new strike geometry and threshold times are applied to supported contiguous SPX paths at the same clocks. |
| MR017 admissions and payable ledger | The committed admission freeze is used at selection time. Later ledger access verifies the separate committed payoff receipt and original identities. R1 and R2 amounts are preserved from that ledger. |
| Existing calculator | The Java calculator sources and pricing config are checked against Git and pinned by SHA-256, as are the bridge and Jackson dependencies. The exact production calculator revision is `e3d817e652adf6fd55bff1ca8b357188e6ae7c1c`. The cases use inherited phase-01 scenario scalars without calibration changes. |

The stage manifests store the full per-date, source and build fingerprint sets. The [selection freeze](selection-freeze.json) authenticates both census runs and the [revaluation receipt](revaluation-receipt.json) binds the independent payoff reproductions. The authorized local generated archive is the only market input.
