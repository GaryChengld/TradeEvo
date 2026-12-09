# MR043 implementation and synthetic verification

The owner approved Design Revision 0 with one earliest representative per distinct bearish confirmation mark, plus the accounting and progression clarifications. The [approved specification](specification.md) was frozen locally before coding. SHA-256 `86681c050a2c83105323e43caedcc917c23a8b82768bf8e54a399027abf358a0`.

## Implemented components

- `pullback_development_causal.py` consumes an authenticated MR040 episode ledger and date-local completed bars. It verifies original tags and episodes, records both source and decision clocks, retains independent setup lifecycles, and freezes the earliest bearish representative per confirmation mark. An incomplete representative stays selected after attachment and cannot be replaced by a later setup.
- `pullback_development_outcomes.py` verifies the causal hash and support before requesting archive inputs. It retains exact PCV2 and MR028 memberships, reports elapsed time and SPX movement, absolute and paired risk, retained or missed windows, newly available opportunities and later-only overlap. It preserves unresolved and unsupported outcomes and evaluates the approved support, SLR, chronological, tail and favorable-date gates. A numerical pass is eligible for case and human review. It is no recommendation or strategy result.
- `test_mr043_pullback_development.py` exercises boundaries, the descriptive mirror, immutable levels, invalidation equality, close precedence over wick excursions, missing/late bars, scheduled expiration, overlapping confirmations, duplicate confirmation weighting, outcome-blind stopping, frozen representative support, exact retention and strict progression references.

Reused MR040 Pullback tags, polarity-specific episodes and archive validation, inherited OHLC validation and PCV2 window identities, MR028 risk labels and windows, and inherited date-level estimation and circular blocks. The frozen thresholds apply as written. No minimum retention percentage was added.

## Reproduction

The complete Track B suite passed all 428 tests, including 16 focused MR043 tests.

Two independent Python processes, with different hash seeds and reversed source order in the second, reproduced the following synthetic SHA-256 hashes.

| Artifact | SHA-256 |
| --- | --- |
| Frozen causal payload | `f903a4f5b6a1cd23475701e8d35938aeffab638baffcc362bb68e0a6bfdacaf1` |
| Causal support summary | `a374703b3048dae7d536b53edd6e387c27cc4fa8e66ae1467a9a2156cf391b96` |
| Retrospective tables | `1ef18f1452096729c94aed7c452343f38289382eb9b8878f4c1c6b4e78b9bb0b` |

The main synthetic fixture supplies 40 unique confirmations on 20 artificial dates. Separate fixtures exercise shared confirmations, failed pre-outcome support, post-attachment support loss and lack of a permitted alternate representative. The source-order reversal reproduces both the causal payload and complete retrospective tables, including deterministic cases and all gates.

| Implementation | SHA-256 |
| --- | --- |
| `pullback_development_causal.py` | `b065cebf0c7d0dda2992646d617d903b051b0629a31fda72f6aa05d34f8b14dc` |
| `pullback_development_outcomes.py` | `4a4f5a7881b3c97a0ba4450a06c4f2527d743dedecb0feb3b8a146bfa428664c` |
| `test_mr043_pullback_development.py` | `d84710d2c0be00ea2b10de356378b76cd9331cdc5cbd07d2627bb643c83afb1c` |

The first synthetic run stopped because the inherited multi-family tag helper requires a VWAP field even when MR043 consumes only the Pullback result. The caller now explicitly projects that field to null for tag parity, and the fixture supplies the same null. The approved SPX-only rule, price levels and scientific gates were unchanged.

## Readiness

The code is ready for a separately authorized historical causal stage. That stage must authenticate the original MR040 receipt and calendar, supply the exact historical SPX grids and eligible session cutoffs, and verify actual confirmation support and independently reproduce the causal freeze. The causal stage uses no outcome archives. Historical archive attachment requires separate authorization after the freeze and causal support pass. The actual historical support, coverage, risk and mechanism disposition remain unknown. No historical research, repricing, backtest, protected-data access or Git publication occurred. Existing verdicts and MR039 independence remain intact.
