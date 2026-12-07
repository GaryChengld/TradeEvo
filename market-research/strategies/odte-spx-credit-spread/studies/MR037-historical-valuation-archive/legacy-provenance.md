# Legacy spread-only provenance

Archive v1.2.0 uses the MR036 atomic partition protocol with a legacy validator. Existing MR035 and MR036 schemas retain their separate readers and semantics. The selected PCV2 identity stays fixed. Archive identity also includes schema, source-data, pricing-model, pricing configuration, and construction configuration identities. Every slot carries the corresponding source position, directly or through its immutable position definition.

| Provenance | Meaning |
| --- | --- |
| DIRECT_ARCHIVED | Original raw close or original ordered numerical bounds are present in an authenticated record. |
| DERIVED_ORIGINAL_ADJUSTMENT | Scenario exit adjustment was calculated from that exact raw value using the existing helper. |
| LEGACY_PROVENANCE_UNAVAILABLE | Individual leg, named high/low or request-level provenance was unavailable in the legacy raw spread tape. |
| SOURCE_UNSUPPORTED | Required numerical source value is absent. |
| UNKNOWN | An upstream cause could not be established from evidence. |

The legacy interval fields hold numeric minimum and maximum. They do not identify the underlying high and low. The v1.1.0 named-high/low fields and individual leg values are null. Per-request traces are empty. The broker forwards only exact scenario-specific close and bounds through a trusted sequential clock. A new IPC session resets its previous position/scenario state, and the policy process never receives an archive path or an original outcome.

The entry slot separates the authenticated opening credit from a liquidation mark calculated from the same raw spread. The Policy D replay skips the entry valuation as before. The gap criterion and ambiguity/exit precedence are inherited. Fees are charged only at a modeled exit. Numerical absence and archival provenance absence remain independently observable.

The historical records intentionally carry null underlying OHLC and VIX inputs away from entry where the raw-price tape does not attach those inputs. Session cutoff uses only authenticated metadata for authorized dates. MR035 flags explain raw support gaps where verified. A populated physical slot remains distinct from numerical valuation support.
