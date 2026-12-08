# E023 — PCV2 verification and pre-backtest hold

Date 2026-12-07. **Held before the 12 candidate backtests. No candidate run, exit evaluation, P&L or economic read exists.**
Two interpretations of frozen gates need the user's decision; they were put in a question dialog, which was declined, so no
decision is recorded. v3 = OFFICIAL BASELINE; v25 = DEVELOPMENT BASELINE — UNVALIDATED.

## 1. Done

| Step | Result | Record |
|---|---|---|
| Phase 1 closing verification and local commit `1de04c3` | done, not pushed | [phase1-closing.md](../phase1/phase1-closing.md) |
| PCV2 Level 1, **authorized-date subset** | **PASS on 146 of 148 dates** (not a full reproduction) | [level1-result.json](../phase2/level1-result.json) |
| PCV2 Level 2, matched inputs | PASS | [level2-result.json](../phase2/level2-result.json) |
| Level 3, common selection semantics | PASS (synthetic) | section 3 |
| Scoring and verification tools, written and frozen before any candidate economics | 33 tests, 16/16 mutations | [pre-backtest-gate.json](pre-backtest-gate.json) |

## 2. PCV2

**Level 1.** Track B's own functions, exported byte-for-byte from `df5fb9b`, run with the PCV configurations, 0.025 entry
slippage and the PCV runs' Java 17.0.11 and calculator identity. Market inputs were rebuilt from the 146 raw files. 7,008
decisions (146 days × 24 times × 2 sides): 5,173 constructed, 1,365 no eligible spread, 470 input unavailable. **Zero
differences** in market inputs, PCV1 rows, PCV2 rows (strikes, adjusted credit, status, fingerprint) and the full quote tables.
Not reproduced: 2026-04-01 / 04-02 (their archived rows were discarded unparsed), the full-run output hashes and the 148-date
aggregate.

**Level 2.** The production Java selector (frozen JAR) on Track B's exact spot, VIX and second of day, against Track B's
functions: at 0.025 and at the common 0.05, status mapping, strikes and credit agree on all 7,008 decisions (credit
difference 0). The Java run repeated byte-identically; no strike was unresolved. Missing inputs were injected as missing, so
their Java reason code is MD1.
**Clock:** at the 3,269 available marks Track A sees the same spot and VIX at the 5-minute label, but pricing at the label
instead of +10 s changes 37 (0.025) and 43 (0.05) of the selections. A same-minute label is therefore **not** the same
input, and Level 2 does not compare Track A steps with Track B marks. **Q9 stays UNVERIFIED**; no unified two-Track foundation
is claimed. The pricing-parameter values of Track B's run are now matched by recorded source and file hashes.

## 3. Level 3 and exit-policy synthetic verification

Full suite in the clean clone of `4255d8b`: core 63 and app 547 tests, no failure, error or skip; JAR unchanged. Log:
`sharedData/.../E023/phase2-pcv2/level3-mvn-test.log`, SHA-256
`da3113f6659053fc7bf9fb35de8bf0f0a31d35418b75e3b9f3bf28cfbbb813d5`.

- Selection (`StrikeSelectorCreditTest`, `Pcv2OracleVectorsTest`): complete search, non-monotonic prices, missing quotes,
  IC1, IC2 recorded but never traded, supported-no-feasible only when everything is resolved.
- Exits (`CreditStrategyTest`, `BacktestReplayTest`): inclusive debit boundaries, MARK basis unchanged, one slippage per side,
  overshoot kept, 15:45, late exit, settlement, unresolved with no payoff.

The historical (PCV2) status logic and the common (IR-1) status logic are reported separately: on these inputs they gave the
same status on every decision, because no quote was unresolved. IR-1 differences are therefore shown only synthetically.

## 4. The two open decisions

### D1 — G1 "Frozen Input Provenance" cannot be performed literally

The frozen check needs the overall hash of **148** raw files; two of them are the EXCLUDED dates, which may not be read.

- Verified: 148 file names; the 146 valid files read and equal to two independent records; the 146-day list hash; the overall
  hash **composed** with the two excluded files' recorded hashes equals the frozen `90076494…`.
- **Missing evidence:** the current bytes of `2026-04-01.json` and `2026-04-02.json`. They are inputs of no E023 run.
- Options: (a) accept the composed verification as the check, with this limit recorded; (b) authorize a hash-only read of the
  two files, no parsing; (c) keep the hold.
- **Recommendation: (a).** It reads no excluded data and the two files cannot affect any result.

### D2 — PCV2 reproduction is a subset

The G1 table lists no 148-date reproduction, and frozen Q12 sets cross-Track comparison on the 146 days. My reading: the
146-date subset PASS suffices to continue and is never called a full reproduction. If G1 is read to require the full run, it
cannot be done within the authorization. **Recommendation: accept the subset reading.**

## 5. To resume

Record the decisions in `input-provenance-decision.md` (the runner refuses to start without it), then, with the frozen tools:
`run.py` (12 backtests) → `parity.py` → `score.py` → Final Research Review. Track B tip observed now `d655916` (external);
the frozen PCV2 sources and pricing files are unchanged at that tip and E023 keeps `df5fb9b`.

One further point for the review, known now: the frozen engine evaluates entries again in every pricing cell (selection does
not read the scenario); it has no way to inject a frozen identity, and changing it is not authorized. `parity.py` therefore
checks every cell's trades against the frozen entry-identity manifest and stops on any difference.

**BACKUP NOT AVAILABLE.**
