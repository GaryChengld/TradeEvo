# IRACS-SEQDECISION-0.1 Amendment 001 - amendment record

Non-normative record. The normative texts are the seven documents in this directory; their hash is the amended `protocol_core_hash`. Revision 1 in the parent directory is preserved unmodified.

## Identities

| Item | Value |
|---|---|
| Amendment id | `IRACS-SEQDECISION-0.1-A001` |
| Superseded core hash (revision 1) | `0f48fa7a496667fcf26f04c3e6a4328f3d8bb9d137ffea77e10f104f20818967` |
| Superseded registration hash (revision 1) | `1669a2fa5b40e46e9b78845c715f9ef77b48074ef0ce4933ac83c227daa6df6c` |
| New protocol core hash | `aa0a236aeda22070db5df548eb9ad00e55330cfd27aa9e1387efdd381beda200` |
| New core manifest sha256 | `25f19b7aabae1fac602309211a1bdf2f8ce8eb427047a759b4b914205047e762` |
| New registration record hash | `28e8ac9b7c819c2a23b3b8a97432b2283edb6dbad6aa2d944481c16e0baa9e0b` |

## Owner authorization

The owner's written instruction in the conversation named in `registration_record.json` approves objectives A (exact rational quantiles), B (derived normalized risk records) and C (exact arithmetic), recorded as decisions A-01 to A-06. No approval time and no signature were supplied, so `authorized_at_utc` and `signature` are null. Nothing is fabricated.

## Affected clauses: exact old and new text

### HEADER-1 (`protocol.md`)

Old:

> (REGISTERED revision 1)

New:

> (REGISTERED revision 1, as amended by Amendment 001)

### HEADER-2 (`protocol.md`)

Old:

> **REGISTERED and FROZEN for IR011-S2 synthetic implementation only.**

New:

> **REGISTERED and FROZEN. Revision 1 authorized IR011-S2 synthetic implementation only; Amendment 001 (this text) authorizes S3-B1 bounded synthetic integration completion only.**

### SD-STA-0 (`protocol.md`)

Old:

> the underlying quantiles `Q(p,h)` in basis points (exact decimals) for p in {80, 90}

New:

> the underlying quantiles `Q(p,h)` in basis points (exact rationals, SD-STA-1) for p in {80, 90}

### SD-STA-1 (`protocol.md`)

Old:

> - SD-STA-1. Dependency to confirm in S3 structural inspection: exact decimal `Q(p,h)` must be available in the underlying prediction record. If unavailable, P4U and P4A variants are marked NOT_EVALUABLE; no approximation from floating ADR is permitted.

New:

> - SD-STA-1. Exact quantile. `Q(p,h)` is the exact rational `MAE_w x 10000 / A_w` in basis points, where `MAE_w` and `A_w` are the exact stored decimal MAE (at horizon h) and anchor of the sealed order-statistic witness path w of the underlying prediction record; only exact rational arithmetic is used and Q need not terminate as a decimal. Q is valid for a record, level and horizon only if all hold: (a) the stored rank equals `r(p,n)`; (b) w is a member of the sealed selected-path set of the same record; (c) the witness `MAE_w` and `A_w` stored in the prediction record equal the exact values in the authenticated released value record of w; (d) the stored joint identity of w equals that of its released value record; (e) the exact ordering of the exact Q values of the selected paths places a value equal to Q at order-statistic rank `r(p,n)` (paths with equal exact Q values may share an order statistic regardless of tie order); (f) all source values are exact decimal text. A rounded or floating `bp` field is diagnostic only: it never authorizes, replaces or invalidates an exact Q. No binary-float fallback or approximation from floating ADR is permitted. A sealed witness is never replaced and an inherited forecast is never silently repaired: a witness failing (e) is reported as an exact-order mismatch (SD-STA-7).

### SD-STA-7 (`protocol.md`)

Old:

> - SD-STA-5. Any of states 1-5

New:

> - SD-STA-7. Exact-quantile availability classes (Amendment 001). (1) Structural absence: the predictor's artifact schema carries no exact quantile witness fields (declared in the bound artifact manifest); P4U and P4A variants of that predictor are NOT_EVALUABLE (`EXACT_QUANTILE_UNAVAILABLE`) for every date. (2) Contractually permitted local absence: one record lacks a valid Q because the registered rank exceeds n, because geometry is not VALID so no values are derived, or because an exact-order mismatch is reported under SD-STA-1(e); that clock and side has no U or A descriptor and is not admissible (WAIT) for P4U and P4A at that clock; every other clock and variant is unaffected. (3) Identity or integrity violation: a stored rank differing from `r(p,n)`, a witness outside the selected set, a witness MAE, anchor or joint identity differing from its authenticated value record, an unparseable exact source value or an identity digest mismatch; the run fails closed. Quantile availability at a later clock never invalidates, delays or alters an entry decided at an earlier clock: decisions use earlier and current information only.
> - SD-STA-5. Any of states 1-5

### SD-GATE-5 (`protocol.md`)

Old:

> - SD-GATE-5. Gates use only exact integers from the stored record (PRM-GATE-*). They are never evaluated from floating ADR or J/n.

New:

> - SD-GATE-5. Gates use only the exact integers `n`, `J` and `m15..m120` (PRM-GATE-*), taken either from the stored record or from an immutable normalized record derived from authorized released historical selected-path values. A derived record carries its provenance and a record hash, is distinguishable from sealed IR010 artifacts, and is derived only from released dates strictly earlier than the decision date that are members of the sealed selected set. It may hold exact rational values; the pass indicator is `MAE_i,h x S_current <= a_h x ISD_current x S_i`. Gates are never evaluated from floating ADR, from J/n, from rounded division, or from a quantile-only alternative admission test.

### SD-EVO-1 (`protocol.md`)

Old:

> - SD-EVO-1. All descriptors are computed from stored exact values only, never with division or logarithms.

New:

> - SD-EVO-1. All descriptors are computed from exact values (stored, or exact rationals under SD-STA-1 and SD-GATE-5) by exact comparison, never with rounded division, binary floating point or logarithms.

### SD-EVO-2 (`protocol.md`)

Old:

> `Q(p_h,h)(t) <= Q(p_h,h)(t-)`. Equality,

New:

> `Q(p_h,h)(t) <= Q(p_h,h)(t-)` (exact rational comparison, equivalently `MAE_t x A_{t-} <= MAE_{t-} x A_t` for the sealed witnesses). Equality,

### SD-EVO-3 (`protocol.md`)

Old:

> evaluated exactly as `Q_t x S_t x ISD_{t-} <= Q_{t-} x S_{t-} x ISD_t` (ISD

New:

> evaluated exactly as `Q_t x S_t x ISD_{t-} <= Q_{t-} x S_{t-} x ISD_t` with Q the exact rational of SD-STA-1 (ISD

### SD-HASH-1 (`protocol.md`)

Old:

> all within `research/IR011-S1-protocol-preparation/`. The encoded path is exactly the listed UTF-8 basename, relative to that directory (not the repository root).

New:

> all within the directory that holds the registered core manifest of the revision (revision 1: `research/IR011-S1-protocol-preparation/`; Amendment 001: `research/IR011-S1-protocol-preparation/amendment-001/`). The encoded path is exactly the listed UTF-8 basename, relative to that directory (not the repository root).

### VER-STRUCT (`verification-and-traceability.md`)

Old:

> (for example exact decimal quantiles)

New:

> (for example the exact quantile witness fields of SD-STA-1)

### VER-FIELDS (`verification-and-traceability.md`)

Old:

> exact decimal `Q(p,h)` (SD-STA-1)

New:

> exact rational `Q(p,h)` derived under SD-STA-1

### SV-24..26 (`verification-and-traceability.md`)

Old:

> | SV-23 | Guard handling:

New:

> | SV-24 | Exact rational quantile (Amendment 001): non-terminating Q, zero Q, equal-valued witness ties, an exact-order mismatch reported and not repaired, corrupted witness MAE, anchor or joint failing closed, a rounded `bp` never authorizing or blocking, the three availability classes of SD-STA-7, causal truncation (a later missing quantile never alters an earlier entry), and all four P4U and P4A variants. |
> | SV-25 | Derived normalized records (Amendment 001): provenance and record hash, strictly earlier-date derivation, selection authorized only from the authenticated sealed forecast record (forged membership rejected), current inputDigest equal to the support digest, no quantile-only gate, agreement with an independent exact reference. |
> | SV-26 | Receipt binding (Amendment 001): receipts bound to a superseded core hash are rejected. |
> | SV-23 | Guard handling:

### CONF-1 (`confirmation-plan.md`)

Old:

> exact-decimal `Q(p,h)` availability

New:

> exact-rational `Q(p,h)` availability (SD-STA-1, SD-STA-7)

## Scientific effects

- Variants V21, V22, V23 and V24 (P4U and P4A) were NOT_EVALUABLE whenever exact decimal quantiles were absent from the prediction record. They can now be evaluated from exact rational quantiles derived under SD-STA-1, so the primary comparison PCMP4 (V21 vs V03) becomes assessable instead of structurally NOT_EVALUABLE. This is a scientific effect: it changes which registered primary comparisons can produce a verdict, and it adds rank-order information from the V21 to V24 decisions. It is not claimed to leave inferential decision rules unchanged. The registered family size m = 5 and the tails are unchanged.
- Some cells can still be unavailable (rank above n, invalid geometry, exact-order mismatch). They make the affected clock WAIT for P4U and P4A. This lowers availability for those variants in a way the old rule (all-or-nothing NOT_EVALUABLE) did not.
- Gate inputs derived from released historical paths replace the requirement that m_h and J be stored. The gate predicates are unchanged. The derived records can differ from sealed IR010 summaries only if the sealed artifacts are inconsistent, which fails closed.
- No outcome data enters any amended rule.

## Unchanged rules

The 26 variants, AD1/AD2/NS1/NS2 thresholds and count function, the risk limit vector, conflict rules C1 and C2, persistence lengths k = 2 and 3, primary comparison designations, statistical margins and floors, the bootstrap method and the support-population rules (SD-EST-6, SD-EST-7). The other documents are carried over byte for byte except where listed above.

## Preserved evidence

Revision 1 core documents, manifest and registration record, the S2 implementation 4ebc55d, S2 closure evidence and Package C evidence are not modified. Receipts bound to the revision 1 core hash do not validate under this amendment.
