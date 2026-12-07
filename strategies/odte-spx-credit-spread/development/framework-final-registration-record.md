# Framework Final Registration Record (2026-12-07)

**Status: APPROVED (user, 2026-12-07).** The management commit **`d7dec580399915af70f36dbe8376fccd6cffd381`** (local at the time of
approval; not pushed) is accepted. This record is append-only; it does not change any document it lists.

## 1. Formal research status
- E008 CLOSED. E022 CLOSED - MIXED / INSUFFICIENT REACH (closing commit `cea5d54`, pushed). A021 / A022 and Track B unchanged.
- **Official Baseline v3. Development Baseline v25 - UNVALIDATED** (ADD +-500; ledger D-001, a PRE-PROTOCOL DEVELOPMENT ADOPTION
  DECISION, not a DA-1 pass, not Formal Strategy Adoption). v22, v23, v24 EXPERIMENTAL / NOT ADOPTED.
- M021 CLOSED - DIAGNOSTIC STUDY (A035). M022 design revision 0 (DRAFT). M023 FUTURE FORWARD VALIDATION CANDIDATE (not started).
  M024 Entry Reselection Risk (hypothesis registered, backlog). M019, M020 backlog. Paper Trading DRAFT - DEFERRED.

## 2. Accepted documents (SHA-256 at `d7dec58`)
| Document | Status | SHA-256 |
|---|---|---|
| framework revision 1 design | APPROVED (DRAFT/DEFERRED parts marked) | `26330340913281e2cbf26d3879a9c8edfdacef1de5362a673f1e13859e976bfb` |
| framework revision 0 design | SUPERSEDED, kept as history | `06dbe98e5cc1f2f3db433cf4bbc1f48328e3dff5377fdd0e561c928969232562` |
| dual baseline registry | APPROVED | `550ccde2948d5ce9d0fad79b7a5617f9cea15741027b6863242e242660eace84` |
| development adoption ledger (D-001) | APPROVED | `6247ec716484037d1dc5d818d1de589cad5e1b529053213bab72b5a35c46108d` |
| data exposure registry | APPROVED | `7c309238b505be06b5e1df017b8f78f161b539b17a642b2f70667c329a1e3e4f` |
| standard research execution protocol | APPROVED | `991b8bb67c894831ca581aa2849f747a9169051410c8d7c0971b5f4a441091f1` |
| DA-1 / DA-2 protocol design | structure APPROVED, numeric criteria DRAFT | `8ea7af5bc283ee07f640dd3089050ea3eb43e26d557da0fd0c3655a1239833d7` |
| DA protocol supplement | general design ACCEPTED, numeric standards DRAFT | `7004d729632a9a9b0133882e5017fbba555939fa23038647b5c60180792047be` |
| paper trading MVP design | DRAFT - DEFERRED | `89e35e52edb1ffce83f18cebb179b4fe5de2aa7b731e9d259a1d328795db343f` |
| M021 research design revision 1 | FROZEN, executed | `84bc2f86b3c5e7c249d9cca897a144f65a9bb90b4d8923fd628b8b2c36cb24d3` |

Shared Market Research (Market Findings Registry, Evidence Use Record) and Multi-Strategy Development (Research Transfer
Record, Cross-strategy Review) are sections of the framework revision 1 design (section 3, 7, 10, 11A). Paper Trading is not a
precondition of the framework.

## 3. Dual baseline verification
The four v25 configuration hashes match the E022 r3 bindings (a1.0-b1.0 `fa806d31...5b4a`, a0.6-b0.6 `326c75e3...2c45`,
a0.6-b1.0 `42b3a26d...13f0`, a1.0-b0.6 `240d6030...386e`; full values in the dual baseline registry). M021 re-verified all eight
configurations against the bindings before use. Neither version was modified or reimplemented.

## 4. Rollback (D-001, unchanged)
Formal grounds: substantive implementation defect, substantive data-integrity defect, new clear risk evidence, new independent
validation evidence, manual review decision. A later descriptive DA-1 audit is allowed; failing a post-hoc protocol is not by
itself a ground. No rollback is started; v25 is not rescored. M021 (A035) is observational evidence and triggers nothing.

## 5. Known limitations
BACKUP NOT AVAILABLE; v25 UNVALIDATED; cumulative overfitting risk; shared-data statistical dependence; option pricing simulator
limitations; observational diagnosis limitations; Paper Trading DEFERRED; M021 code bound by file SHA-256, not a clean commit.
