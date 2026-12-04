# Data management

Raw market data stays in its approved external source and is accessed read-only. External locations and allowable data scope are supplied separately. Until authorized, leave external paths undiscovered and avoid enumeration, reads, copies, hashing, and modification. Respect TradeEvo's Track A data governance and sealed-data restrictions.

Record approved data sources, scope, restrictions, and the authority for access. Before opening any file, future implementations must enforce the approved boundary against the resolved source, permitted inputs, access mode, and sealed-data restrictions. Configuration flags are records of intent. Out-of-scope or unresolved access must fail closed.

Store derived datasets, intermediates, caches, and generated research outputs in separately configured external locations. During authorized work, commit only small approved manifests, summaries, and documents. Use approved data reference identifiers and sanitized metadata for provenance. Keep raw data, credentials, local absolute paths, and large outputs out of Git.

Each approved design should define how to handle missing, invalid, or out-of-scope data and how to record the resulting limitations.
