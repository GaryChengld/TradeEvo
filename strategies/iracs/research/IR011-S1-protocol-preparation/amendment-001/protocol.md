# IRACS-SEQDECISION-0.1 - normative protocol text (REGISTERED revision 1, as amended by Amendment 001)

**REGISTERED and FROZEN. Revision 1 authorized IR011-S2 synthetic implementation only; Amendment 001 (this text) authorizes S3-B1 bounded synthetic integration completion only.** Every clause has an ID (`SD-...`) used by the [traceability design](verification-and-traceability.md). Numeric values are named parameters (`PRM-...`) whose values and rationale are in the [parameter register](parameter-register.md). The protocol registration grants no structural census, historical artifact access, scoring, backtest, S3, S4, or IR012 authority.

## 1. Scope and inherited contracts (SD-SCO)

- SD-SCO-1. The protocol governs date-level sequential entry decisions for PCS and CCS candidates on the registered ordered calendar, using the 24 registered clocks 10:00, 10:05, ..., 11:55 (D-S13).
- SD-SCO-2. Inherited without change: candidate geometry and pricer (IRACS-CONSTRUCTION, 1.10 short-leg target, width 10), estimator IRACS-ESTIMATOR-0.2 with Profile B/1.00, risk limit vector `IRACS-RLV-0.1` (a = 0.40, 0.50, 0.80, 1.00 at 15, 30, 60, 120 minutes), ADR mapped definition `IRACS-ADR-MAPPED-0.1`, NSLR contract `IRACS-NSLR-0.1`, label contract `IRACS-RISK-LABEL-0.1`. Provenance of the limits: owner research hypotheses (`proposed-risk-limit-vectors.md`), not approved for trading.
- SD-SCO-3. Predictor plug-ins: `R0` (R0 PRIMARY B/1.00), `REF`, `RALL` (REF-ALL). R1 and R2 are excluded (D-S12). No predictor, geometry or limit is redesigned.
- SD-SCO-4. Out of scope: credit economics, minimum credit, premium deviation, stops, targets, costs, P&L, holding beyond 120 minutes (IR012-IR014).

## 2. Per-clock inputs and states (SD-STA)

For date d, clock t, side s in {PCS, CCS}, predictor m, the **state record** `X(d,t,s,m)` contains only fields known at t:

- `geo`: geometry state (VALID or a reason), `S` (spot), `ISD` (exact decimal, points), `ISDbp = ISD x 10000 / S` (derived, exact rational);
- `est`: `normalizedEstimateStatus` and reason; when ESTIMATED: `n`, `J`, `m15, m30, m60, m120` (exact integers), the selected path identities (dates), and the underlying quantiles `Q(p,h)` in basis points (exact rationals, SD-STA-1) for p in {80, 90}, h in {15, 30, 60, 120}.
- SD-STA-1. Exact quantile. `Q(p,h)` is the exact rational `MAE_w x 10000 / A_w` in basis points, where `MAE_w` and `A_w` are the exact stored decimal MAE (at horizon h) and anchor of the sealed order-statistic witness path w of the underlying prediction record; only exact rational arithmetic is used and Q need not terminate as a decimal. Q is valid for a record, level and horizon only if all hold: (a) the stored rank equals `r(p,n)`; (b) w is a member of the sealed selected-path set of the same record; (c) the witness `MAE_w` and `A_w` stored in the prediction record equal the exact values in the authenticated released value record of w; (d) the stored joint identity of w equals that of its released value record; (e) the exact ordering of the exact Q values of the selected paths places a value equal to Q at order-statistic rank `r(p,n)` (paths with equal exact Q values may share an order statistic regardless of tie order); (f) all source values are exact decimal text. A rounded or floating `bp` field is diagnostic only: it never authorizes, replaces or invalidates an exact Q. No binary-float fallback or approximation from floating ADR is permitted. A sealed witness is never replaced and an inherited forecast is never silently repaired: a witness failing (e) is reported as an exact-order mismatch (SD-STA-7).
- SD-STA-2. `ADR(p,h) = Q(p,h) / ISDbp` (exact rational). Decisions never use binary ADR values.
- SD-STA-3. Unsupported/missing state taxonomy, evaluated in this priority order, each recorded outcome-free:
  1. `DATA_MISSING_OR_CLOSED` (missing file, closed or early-close session);
  2. `GEOMETRY_UNPRICEABLE` (geo not VALID);
  3. `NO_SUPPORT_POOL`, 4. `NO_SUPPORT_NEIGHBOURS` (estimator support reasons);
  5. `PREDICTION_UNKNOWN` (est not ESTIMATED for another reason).
  `EVOLUTION_UNAVAILABLE` (P4 only) is separate (SD-EVO-6).
- SD-STA-4. P1 requires `geo = VALID` and a valid session only; a missing or unsupported risk prediction does not affect P1.
- SD-STA-7. Exact-quantile availability classes (Amendment 001). (1) Structural absence: the predictor's artifact schema carries no exact quantile witness fields (declared in the bound artifact manifest); P4U and P4A variants of that predictor are NOT_EVALUABLE (`EXACT_QUANTILE_UNAVAILABLE`) for every date. (2) Contractually permitted local absence: one record lacks a valid Q because the registered rank exceeds n, because geometry is not VALID so no values are derived, or because an exact-order mismatch is reported under SD-STA-1(e); that clock and side has no U or A descriptor and is not admissible (WAIT) for P4U and P4A at that clock; every other clock and variant is unaffected. (3) Identity or integrity violation: a stored rank differing from `r(p,n)`, a witness outside the selected set, a witness MAE, anchor or joint identity differing from its authenticated value record, an unparseable exact source value or an identity digest mismatch; the run fails closed. Quantile availability at a later clock never invalidates, delays or alters an entry decided at an earlier clock: decisions use earlier and current information only.
- SD-STA-5. Any of states 1-5 makes a side **not admissible** for every risk-based policy at that clock (action WAIT for that side). There is no implicit fallback to another predictor; missing evolution history is never imputed (D-S9).

## 3. Admission gates (SD-GATE)

Required count function: `r(p, n) = (p x (n + 1) + 99) // 100` (integer division). Horizon quantile levels of RLV-0.1: `p15 = 90, p30 = 80, p60 = 90, p120 = 90`.

- SD-GATE-1 **AD1 (ADR-only, registered limits).** Admissible iff est ESTIMATED and for all h in {15, 30, 60, 120}: `m_h >= r(p_h, n)`. This is exactly "ADR quantile at level p_h at horizon h is at most a_h" (quantile-gate identity, `proposed-risk-gate-architecture.md`). At n = 30: m15 >= 28, m30 >= 25, m60 >= 28, m120 >= 28.
- SD-GATE-2 **AD2 (ADR-only, uniform P90).** As AD1 with p30 = 90: at n = 30, m30 >= 28.
- SD-GATE-3 **NS1 (ADR+NSLR, baseline).** AD1 and `J >= ceil(0.80 x n)`, computed as `(4n + 4) // 5`; at n = 30, J >= 24.
- SD-GATE-4 **NS2 (ADR+NSLR, stricter).** AD1 and `J >= ceil(0.90 x n)`, computed as `(9n + 9) // 10`; at n = 30, J >= 27.
- SD-GATE-5. Gates use only the exact integers `n`, `J` and `m15..m120` (PRM-GATE-*), taken either from the stored record or from an immutable normalized record derived from authorized released historical selected-path values. A derived record carries its provenance and a record hash, is distinguishable from sealed IR010 artifacts, and is derived only from released dates strictly earlier than the decision date that are members of the sealed selected set. It may hold exact rational values; the pass indicator is `MAE_i,h x S_current <= a_h x ISD_current x S_i`. Gates are never evaluated from floating ADR, from J/n, from rounded division, or from a quantile-only alternative admission test.
- SD-GATE-6. Non-redundancy: at n = 30 the NSLR condition of NS1 and NS2 does not imply AD1 (J >= 27 gives m15 >= 27 only, AD1 needs 28), and AD1 does not imply the NSLR condition (J can be as low as 19). The ADR+NSLR arm therefore differs from the ADR-only arm for every n.
- SD-GATE-7. Side independence: admissibility for side s is a function of `X(d,t,s,m)` and earlier clocks of the same session for side s only.

## 4. Policy algorithms (SD-POL)

For each date the policy iterates the 24 clocks in order. At clock t it computes `adm(PCS,t)` and `adm(CCS,t)` for the variant's predictor and gate. Entry terminates the date.

- SD-POL-0 **P0**: never enter.
- SD-POL-1 **P1(c)** fixed-clock comparator, c in {10:00, 11:00}: at clock c only. Let V = {s : geo VALID at c and the session is valid}. If V is empty, NO_TRADE. If |V| = 1 enter that side. If |V| = 2, side chosen by the tie-break SD-CON-2. Predictor-free; unsupported predictions do not matter.
- SD-POL-2 **P2 first-admissible**: at the first clock where exactly one side is admissible enter that side; where both are admissible apply the conflict rule (SD-CON). If no clock qualifies, NO_TRADE.
- SD-POL-3 **P3(k) confirmed-admissible**, k in {2, 3}: a side is *confirmed* at t iff it is admissible at each of the k clocks t-(k-1)*5min, ..., t, all within the session. Same selection as P2 on confirmed sides. Clocks before the k-th clock cannot confirm. A non-admissible state breaks the run (no imputation).
- SD-POL-4 **P4 bounded risk evolution** (SD-EVO): a side is *evolution-admissible* at t iff it is admissible at t under its base gate and its descriptor condition (SD-EVO-2..4) holds with lookback exactly one clock (t - 5 min). Same selection as P2.

## 5. Conflict resolution (SD-CON)

- SD-CON-1 **C1 conflict-WAIT** (default): if both sides are admissible at the same clock, take no action at that clock and continue to the next clock.
- SD-CON-2 **C2 reproducible pseudo-random tie-break**: for date d and clock t (written `YYYY-MM-DD` and `HH:MM`), let `h = SHA-256(UTF-8("IRACS-SEQDECISION-0.1|TIEBREAK|" + d + "|" + t))`. If the least significant bit of the last byte of h is 0 choose PCS, else CCS. The input contains the fixed family string only, not the protocol hash (no circular dependency, SD-HASH-1).
- SD-CON-3. Fixed side priority and cross-side margin ranking are not registered (D-S4). The fixed preference they would embed is not side-neutral.

## 6. Risk evolution descriptors (SD-EVO)

One-clock lookback; `t-` is the previous registered clock (t - 5 minutes) of the same session for the same side and predictor.

- SD-EVO-1. All descriptors are computed from exact values (stored, or exact rationals under SD-STA-1 and SD-GATE-5) by exact comparison, never with rounded division, binary floating point or logarithms. Zero quantiles are handled by sign comparison.
- SD-EVO-2 **U (underlying-forecast non-deterioration)**: for all h in {15, 30, 60, 120}: `Q(p_h,h)(t) <= Q(p_h,h)(t-)` (exact rational comparison, equivalently `MAE_t x A_{t-} <= MAE_{t-} x A_t` for the sealed witnesses). Equality, including 0 = 0, is non-deterioration; 0 to positive is deterioration.
- SD-EVO-3 **A (ADR non-deterioration)**: for all h: `ADR(p_h,h)(t) <= ADR(p_h,h)(t-)`, evaluated exactly as `Q_t x S_t x ISD_{t-} <= Q_{t-} x S_{t-} x ISD_t` with Q the exact rational of SD-STA-1 (ISD > 0 for VALID geometry; both sides multiplied by positive quantities). A zero quantile needs no special case in this form.
- SD-EVO-4 **N (NSLR non-deterioration)**: requires `n_t = n_{t-}`; then `J_t >= J_{t-}`. If `n_t != n_{t-}` the descriptor is EVOLUTION_UNAVAILABLE for this variant (it does not compare J/n across different n).
- SD-EVO-5 **Always-stored diagnostics (no gate)**, per horizon and side:
  - `sQ = sign(Q_t - Q_{t-})`, `sG = sign(ISDbp_t - ISDbp_{t-})`, `sA = sign(ADR_t - ADR_{t-})` (exact);
  - `attribution`: NONE if sQ = 0 and sG = 0; FORECAST if sQ != 0 and sG = 0; GEOMETRY if sQ = 0 and sG != 0; ALIGNED if sQ != 0, sG != 0 and sQ = -sG (both push ADR the same way); OFFSETTING if sQ != 0, sG != 0 and sQ = sG. The ADR direction `sA` is always the exact comparison, never inferred from the attribution.
  - NSLR path identity and change class. A selected historical path is identified by its **full identity (historical date, historical clock)** as stored in `selectedNeighborIdentity`; dates alone never identify a path, and the stored `inputDigest` is checked as an integrity field, not part of the key. With `P_t` the set of selected path identities at t and `P_{t-}` at t-: class `SAMPLE_SIZE` if `n` differs (overlap still computed); else `SAME_PATHS` if `P_t = P_{t-}`, `PARTIAL_OVERLAP` if the sets intersect, `DISJOINT` otherwise. Continuity `|P_t intersect P_{t-}| / n` is stored (and `|P_t intersect P_{t-}| / min(n_t, n_{t-})` when n differs). The `RECOVERY` flag = admissible at t and not admissible at some earlier clock of the session that was itself preceded by an admissible clock.
  These diagnostics support attribution tables and secondary strata; they are not gates.
- SD-EVO-6. `EVOLUTION_UNAVAILABLE` applies **only to P4 variants**. It occurs when the previous clock record is absent, unsupported, geometry-invalid, or (for N) n differs. At 10:00 no previous clock exists, so a P4 side is never admissible at 10:00. P1, P2 and P3 are never affected by it.
- SD-EVO-7. Multi-horizon consistency is operationalised by requiring the descriptor to hold at all four horizons (U, A) and by the four marginal counts of the gate. No other consistency statistic is registered.

## 7. Outcome classification (SD-OUT)

Applies to the entered candidate `(d, t_d, s_d)` using its own future path and own distance, exactly as the NSLR calibration target E_j.

- SD-OUT-1. `UNSAFE` iff some horizon h has `observedMae_h > a_h x ISD_j` (also from a PARTIAL horizon, which proves failure). Exact decimal test, inclusive limits (`mae <= a x ISD` passes).
- SD-OUT-2. `SAFE` iff all four horizons are COMPLETE and every horizon satisfies `mae_h <= a_h x ISD_j`.
- SD-OUT-3. Otherwise `UNKNOWN`. Never converted to SAFE or UNSAFE and never imputed.
- SD-OUT-4. SAFE means passing the registered risk limits of RLV-0.1 over 120 minutes. It does not mean profitable, stop-loss avoidance, target hit, or safe beyond 120 minutes. UNSAFE means failing those limits.

## 8. Date-level estimands (SD-EST)

Population P (ordered dates, size N). Per date: `E = [action != NO_TRADE]`, `S = E x [SAFE]`, `U = E x [UNSAFE]`, `K = E x [UNKNOWN]`.

- SD-EST-1 TradeCoverage = sum E / N.
- SD-EST-2 SafeEntryYield (SEY) = sum S / N; UnsafeEntryYield (UEY) = sum U / N; UnknownEntryYield = sum K / N. TradeCoverage = SEY + UEY + unknown yield.
- SD-EST-3 Conditional risk-breach rate = sum U / sum E if sum E > 0, else undefined (DEGENERATE). Reported separately, never a primary criterion.
- SD-EST-4 Unknown-outcome bounds: SEY in [sum S / N, sum (S + K) / N]; UEY in [sum U / N, sum (U + K) / N]; conditional rate in [sum U / sum E, sum (U + K) / sum E].
- SD-EST-5 Paired differences between policy A and comparator B on the same dates: `dSEY = SEY_A - SEY_B`, `dUEY = UEY_A - UEY_B`. **Adverse treatment**: A's unknowns are unsafe and not safe (S_A lower, U_A upper), B's unknowns are favourable to B (S_B upper, U_B lower). **Favourable treatment** is the reverse. Verdicts use both (see [comparison registry](comparison-registry.md)).
- SD-EST-6. Primary population = full registered ordered calendar (D-S5). Supported and common populations are secondary: supported = dates with at least one clock where the variant's predictor has causal input availability (outcome-free, from S3); common = dates supported for every compared predictor.
- SD-EST-7. Unsupported dates stay in the calendar as NO_TRADE for risk-based policies. P1 trades on them if geometry is valid.
- SD-EST-8. No composite utility, no weights across SEY, UEY and coverage.
- SD-EST-9. **Decision-discordant date** (policies A and B): the decision records `(action, clock, side)` differ. It is known outcome-free. **Outcome-discordant date**: the outcome class vectors differ, `(S_A, U_A, K_A) != (S_B, U_B, K_B)`. It is known only at scoring. A decision difference does not imply an outcome difference (different entries can share an outcome class) and is not treated as outcome information.
- SD-EST-10. Operational availability is the share of dates on which a policy can decide (predictor causal availability, valid geometry). Risk-based decision quality is assessed only on dates where every compared policy can decide (common support). The full-calendar estimate is the combined effect and is labelled so.

## 9. Hindsight diagnostic (SD-HIND)

- SD-HIND-1. Missed-opportunity diagnostic only, in a separate section labelled NON-EXECUTABLE: for dates where a policy is NO_TRADE, the number of dates with at least one geometry-valid (clock, side) candidate labelled SAFE, and the earliest such clock.
- SD-HIND-2. Computed by the evaluator after decisions are sealed. Never used in policy decisions, parameter or variant selection, or any acceptance criterion.

## 10. Hashing and identity (SD-HASH)

- SD-HASH-1. `protocol_core_hash` = SHA-256 over the framed canonical bytes of the **core documents** in this exact order: `protocol.md`, `statistical-method.md`, `variant-registry.md`, `parameter-register.md`, `comparison-registry.md`, `verification-and-traceability.md`, `confirmation-plan.md`, all within the directory that holds the registered core manifest of the revision (revision 1: `research/IR011-S1-protocol-preparation/`; Amendment 001: `research/IR011-S1-protocol-preparation/amendment-001/`). The encoded path is exactly the listed UTF-8 basename, relative to that directory (not the repository root). For each document, canonical content is UTF-8 without BOM, CRLF is normalized to LF, bare CR is forbidden, trailing LFs are reduced to exactly one, and exactly one final LF is required. The hash input starts with the exact prefix octets `49524143532d5345514445434953494f4e2d302e3100434f524500763100` (hex), followed by a four-byte unsigned big-endian document count, then for each document in order: four-byte unsigned big-endian path-byte length, path bytes, eight-byte unsigned big-endian content-byte length, and canonical content bytes. Lengths count bytes. The fixed order, explicit lengths, and domain prefix make framing unambiguous. The core excludes every derived identity (stream identities, traceability matrix, receipts), the owner approval record and non-normative files. No core document contains a value derived from `protocol_core_hash`. The tie-break string references only the fixed family string.
- SD-HASH-2. The acyclic dependency graph is: core hash -> owner registration record/hash; core hash + a registered calendar -> stream registry/hash; core hash + implementation and tests -> traceability matrix/hash; and those identities + implementation commit + preflight evidence -> later receipts. The registration record is committed before implementation and therefore does not contain implementation-derived hashes. See [statistical method SM-19](statistical-method.md#5-stream-identity-and-hash-binding-acyclic).
