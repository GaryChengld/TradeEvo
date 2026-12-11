"""Build the IR011-S2 audit-001 clause-level conformance matrix (JSON + Markdown).

Exact requirement text is extracted verbatim from the seven frozen core documents.
Dispositions are the auditor's judgements (authored below); nothing here executes
any policy, reads research data or touches outcomes. Re-run after editing the data.
"""
import hashlib, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[6]
CORE = ROOT / "strategies/iracs/research/IR011-S1-protocol-preparation"
S2 = ROOT / "strategies/iracs/research/IR011-S2-sequential-decision-engine"
OUTDIR = S2 / "audit-001"

DISP = {"C": "CONFORMANT", "N": "NONCONFORMANT", "P": "PARTIALLY_VERIFIED", "U": "UNVERIFIED",
        "D": "DEFERRED_TO_AUTHORIZED_LATER_STAGE"}

def R(d, code, s2, ind, gap="", f=()):
    return {"d": d, "code": code, "s2": s2, "ind": ind, "gap": gap, "f": list(f)}

# ---------------------------------------------------------------- numbered clauses (the 122 matrix identities)
M = {}
# ---- SD-SCO
M["SD-SCO-1"] = R("C", "cfg.validate_engine_config (clock grid check); pol.CLOCKS", "T_ID: load_engine_config executes the 24-clock check", "-", "")
M["SD-SCO-2"] = R("P", "pol.LIMITS; evl.OUTCOME_LIMITS; inp.QUANTILE_LEVELS; pol.required_passes", "T_GATE, T_OUT (limits, quantile levels, rank rule)", "AUD A-GATE, A-OUT", "Estimator, geometry, ADR-mapped, NSLR and label contracts are consumed as inputs only; schema compatibility cannot be shown with synthetic data and belongs to the S3 structural preflight (verification doc section 4, item 2).")
M["SD-SCO-3"] = R("P", "inp.adapt_clock_state (predictor set); pol.VARIANTS", "T_SIDE and others use R0/REF/RALL", "AUD A-POL", "Exclusion of R1/R2 is coded (ValueError) but no assertion exercises it.")
M["SD-SCO-4"] = R("C", "absence of any economics, stop, target or cost code", "-", "AUD A-SCOPE (static scan of all seqdecision modules)", "")
# ---- SD-STA
M["SD-STA-1"] = R("C", "pol.evaluate_variant (artifact capability gate); inp.ClockState.quantiles_complete", "T_RQ: capability False gives V21 NOT_EVALUABLE and V03 ENTER; T_NE", "AUD A-CAUS", "Artifact capability is tested. Per-clock absence is handled as clock-level inadmissibility, an interpretation the clause does not register (see AF-03).", ("AF-03",))
M["SD-STA-2"] = R("P", "pol.evolution_descriptor (cross products); inp._decimal rejects binary floats", "-", "AUD A-ADR", "No binary ADR is used, but the exact-rational requirement is not met under the default 28-digit Decimal context.", ("AF-04",))
M["SD-STA-3"] = R("C", "inp.ClockState.taxonomy_state; pol.evaluate_variant trace reasons", "T_TAX: priority chain 1 to 5 asserted", "AUD A-POL (random statuses)", "")
M["SD-STA-4"] = R("C", "pol.evaluate_variant P1 branch (geometry and session only)", "T_CONF (invalid CCS geometry), T_SUP", "AUD A-POL (P1 with injected NO_SUPPORT_POOL)", "")
M["SD-STA-5"] = R("C", "pol.gate_admissible; pol.evolution_descriptor", "T_RQ, T_UNAV", "AUD A-POL", "")
# ---- SD-GATE
for g in (1, 2, 3, 4):
    M[f"SD-GATE-{g}"] = R("C", "pol.gate_admissible; pol.required_passes", "T_GATE: boundaries r-1, r, r+1 for n in {30,31,60,61,90}", "AUD A-GATE (491,376 integer cases, n = 1..100, 0 mismatches)", "")
M["SD-GATE-5"] = R("C", "pol.gate_admissible (integer comparisons only); inp.adapt_clock_state integer validation", "T_GATE", "AUD A-GATE", "")
M["SD-GATE-6"] = R("P", "descriptive property, no code", "T_GATE boundaries at n = 30 are consistent with the n = 30 examples", "AUD A-GATE6: AD1 implies NS1 for every feasible n = 9..18 and AD1 implies NS2 for n = 10..13", "The statement that the arms differ 'for every n' is false for small n. Protocol text, not an implementation defect; the audit cannot change it.", ("AF-12",))
M["SD-GATE-7"] = R("C", "pol.evaluate_variant (per-side state lookup)", "T_SIDE", "AUD A-SIDE (9,200 forced-side runs, 0 decision changes), A-POL", "")
# ---- SD-POL
M["SD-POL-0"] = R("C", "pol.evaluate_variant P0 branch", "T_ONE (all variants return one record)", "AUD A-POL", "")
M["SD-POL-1"] = R("C", "pol.evaluate_variant P1 branch; pol.conflict_tiebreak", "T_CONF, T_SUP", "AUD A-POL (797 P1 entries), A-TIE", "")
M["SD-POL-2"] = R("C", "pol.evaluate_variant P2 loop", "T_SIDE (earliest clock), T_CONF", "AUD A-POL (5,483 P2 entries)", "")
M["SD-POL-3"] = R("C", "pol.evaluate_variant P3 branch", "T_ONE (restart after lapse; k = 2, 3), T_UNAV", "AUD A-POL (835 P3 entries)", "")
M["SD-POL-4"] = R("P", "pol.evaluate_variant P4 branch; pol.evolution_descriptor", "T_UNAV, T_RQ", "AUD A-POL (1,193 P4 entries agree with the independent reference)", "Structure conforms. The A descriptor inherits the exactness defect (AF-04).", ("AF-04",))
# ---- SD-CON
M["SD-CON-1"] = R("C", "pol.evaluate_variant (conflicts counter, no entry)", "T_CONF: V03 waits once and enters at the next clock", "AUD A-POL", "")
M["SD-CON-2"] = R("C", "pol.conflict_tiebreak", "T_CONF asserts the production function against itself (circular)", "AUD A-TIE (672 independent SHA-256 vectors, 0 mismatches)", "S2 evidence for the exact rule is circular; the audit supplied independent vectors (AF-11).", ("AF-11",))
M["SD-CON-3"] = R("C", "absence of any side-priority or cross-side ranking code", "-", "AUD inspection of pol.evaluate_variant", "")
# ---- SD-EVO
M["SD-EVO-1"] = R("N", "pol.evolution_descriptor calls ClockState.isdbp, which divides ISD*10000 by S", "-", "AUD A-SG: sign of an ISDbp change is wrong when the true difference is below the 28-digit rounding", "Literal violation: the registered rule says descriptors use no division. The division feeds the stored sG diagnostic and the attribution, not the gate.", ("AF-04",))
M["SD-EVO-2"] = R("C", "pol.evolution_descriptor kind U", "T_EVO (0 to 0 admissible, 0 to positive not)", "AUD A-POL (487 P4U entries)", "")
M["SD-EVO-3"] = R("N", "pol.evolution_descriptor kind A (Decimal cross products at default precision)", "T_EVO asserts only that sG is non-zero for an ISD step; it asserts no A admissibility outcome", "AUD A-ADR: ADR_t exceeds ADR_t-1 exactly, yet descriptor A returns admissible", "Required to be evaluated exactly; the 28-digit context rounds the products. The traceability matrix lists this clause VERIFIED without a supporting assertion.", ("AF-04", "AF-02"))
M["SD-EVO-4"] = R("C", "pol.evolution_descriptor kind N", "T_EVO and T_PATH assert the SAMPLE_SIZE branch only", "AUD A-POL (283 P4N entries incl. n change and J comparison)", "S2 tests do not assert the J comparison itself; the audit differential does.")
M["SD-EVO-5"] = R("N", "pol.evolution_descriptor; eng._evolution_diagnostics; pol.evaluate_variant trace (recovery)", "T_EVO (nine sign pairs), T_PATH (classes, digest conflict); recovery asserted once (positive case only)", "AUD A-DIAG: V21 to V24 store no path identity, class or continuity; V25 stores no forecast, geometry or ADR sign diagnostics. A-SG: sG inexact", "'Always-stored diagnostics' are stored only for the descriptor kind that is gated. See AF-05. An alternative reading (diagnostics per kind) is possible; the owner should confirm.", ("AF-05", "AF-04"))
M["SD-EVO-6"] = R("C", "pol.evolution_descriptor (previous absent, unsupported, geometry-invalid, n differs)", "T_UNAV: P4 inadmissible at 10:00 and after a missing record; P1, P2, P3 unaffected", "AUD A-POL", "")
M["SD-EVO-7"] = R("C", "pol.evolution_descriptor (all four horizons)", "T_EVO", "AUD A-POL", "")
# ---- SD-OUT
for o in (1, 2, 3):
    M[f"SD-OUT-{o}"] = R("C", "evl.classify_outcome", "T_OUT: partial breach UNSAFE, equality passes, missing UNKNOWN, float rejected", "AUD A-OUT (20,000 random cases, 0 mismatches)", "Decimal products use the default context (AF-04, latent).", ("AF-04",) if o == 1 else ())
M["SD-OUT-4"] = R("C", "evl.classify_outcome (label semantics only; no profit field)", "-", "AUD inspection", "")
# ---- SD-EST
M["SD-EST-1"] = R("C", "evl.date_level_metrics", "T_EST", "S2 ver.independent_estimand (26 groups); AUD A-BOOT", "")
M["SD-EST-2"] = R("C", "evl.date_level_metrics", "T_EST: coverage = SEY + UEY + unknown yield", "S2 ver.independent_estimand", "")
M["SD-EST-3"] = R("C", "evl.date_level_metrics (conditional None when no entries)", "T_EST", "S2 ver.independent_estimand", "")
M["SD-EST-4"] = R("C", "evl.date_level_metrics (bounds)", "T_EST: bounds (1/4, 1/2)", "S2 ver.independent_estimand", "")
M["SD-EST-5"] = R("C", "evl._rate_value, _paired_draw_values, _point_delta", "T_PAIR: independently written expected values, both treatments", "S2 ver.point_values (48 comparisons); AUD A-DRAW (1,200 draws x masks), A-BOOT", "")
M["SD-EST-6"] = R("P", "eng._support_mask", "T_SUP (P1 fixed clock; supported/common mask)", "none: ver reads the masks from the result under test", "Primary full-calendar population is correct. Support masks are not recomputed independently.", ("AF-01",))
M["SD-EST-7"] = R("C", "pol.evaluate_variant; eng._support_mask", "T_SUP", "AUD A-POL", "")
M["SD-EST-8"] = R("C", "absence of composite scores", "-", "AUD inspection", "")
M["SD-EST-9"] = R("C", "evl.DateResult.decision_tuple / class_vector; evl.evaluate_comparison", "T_DISC: equal outcome classes with different decisions", "AUD A-FLOOR (1,500 floor cases)", "")
M["SD-EST-10"] = R("P", "eng._availability_decomposition", "T_SUP", "-", "Decomposition exists and is outcome-free. The registry also requires labelling the full-calendar result as the combined effect (AF-13); NOT_EVALUABLE variants appear as zero coverage (AF-03).", ("AF-13", "AF-03"))
# ---- SD-HIND, SD-HASH
M["SD-HIND-1"] = R("P", "eng._hindsight_diagnostic", "T_E2E generates it; ver checks only the label", "-", "No assertion on content (counts and earliest clock).")
M["SD-HIND-2"] = R("P", "eng.run_synthetic (computed after join_outcomes); constant flag used_for_policy_or_verdict", "ver checks the flag", "AUD inspection", "Isolation is by construction; no test shows the diagnostic cannot enter a decision.")
M["SD-HASH-1"] = R("C", "prt.compute_protocol_core_hash; prt.canonical_document_bytes", "T_ID", "AUD A-HASH: independent recomputation equals 0f48fa7a...8967", "The matrix maps this clause to evl.seal_decisions, which is wrong (AF-02). Canonicalisation normalises a missing final LF rather than rejecting it (AF-12).", ("AF-02", "AF-12"))
M["SD-HASH-2"] = R("P", "prt.load_and_validate_registration; tools/generate_ir011_traceability.py", "T_HASH (reads the identity-hierarchy text; no dependency-graph test)", "AUD A-GIT: registration commit 75bf96d precedes implementation 6dd685c", "No executable acyclicity test.", ("AF-11",))
# ---- SM
M["SM-1"] = R("C", "rsm.draw_indices; rsm.calendar_hash", "T_REF", "AUD A-ERR (N < b, unsorted calendar rejected)", "")
M["SM-2"] = R("C", "eng.run_synthetic (decisions sealed once); evl._paired_draw_values (rows only)", "T_E2E", "AUD inspection", "")
M["SM-3"] = R("C", "eng._support_mask; evl.evaluate_comparison (full mask)", "T_SUP", "AUD A-DRAW", "")
M["SM-4"] = R("C", "rsm.draw_indices", "T_REF (n = 12, 17, 20; b = 5, 10)", "S2 ref (reference_jdmb); AUD A-RES (n = 148, 13, 5, 10)", "")
M["SM-5"] = R("C", "rsm.sampled_block_start", "T_RES (forced rejection, 64-attempt cap, M = 5 sweep), T_REF", "S2 ref; AUD A-RES, A-UNIF (50,000-draw uniformity, M = 5)", "")
M["SM-6"] = R("C", "rsm.draw_indices", "T_REF (identical index sequences)", "S2 ref; AUD A-RES, A-BOOT", "")
M["SM-7"] = R("C", "absence of side-specific streams in primary comparisons", "-", "AUD inspection", "")
M["SM-8"] = R("C", "evl._paired_draw_values", "T_PAIR (full population)", "AUD A-DRAW (restricted populations, empty selections)", "")
M["SM-9"] = R("C", "rsm.interval_from_all_draws; evl.verdict_from_intervals; evl.evaluate_comparison", "T_RES: UNDEFINED interval and DEGENERATE verdict", "AUD A-DRAW (376 undefined draws seen), A-ERR (short draw set rejected)", "")
M["SM-10"] = R("C", "evl._paired_draw_values", "T_PAIR", "S2 ver; AUD A-DRAW", "")
M["SM-11"] = R("P", "eng.run_synthetic side-restricted block", "T_E2E (inventory only)", "-", "Side-restricted runs use their own stream identity, not the combined comparison's index sequence that SM-11 says to reuse; the clause and SM-18 can be read either way.", ("AF-08",))
M["SM-12"] = R("C", "rsm.order_statistic_rank; rsm.interval_from_all_draws", "T_RES", "AUD A-BOOT (intervals recomputed from reference draws)", "")
M["SM-13"] = R("C", "rsm.order_statistic_rank; evl.evaluate_comparison", "T_RES: 101/9900, 51/9950, 251/9750", "AUD A-RES, A-BOOT", "")
M["SM-14"] = R("C", "evl.evaluate_comparison; evl.verdict_from_intervals", "T_VERD", "AUD A-VERD (1,250 cases), A-BOOT (12 comparisons)", "The INCONCLUSIVE reason label is a separate finding (AF-09).")
M["SM-15"] = R("C", "evl._point_delta", "T_PAIR", "S2 ver.point_values; AUD A-BOOT", "")
M["SM-16"] = R("P", "eng.run_synthetic (block-10 pass and BLOCK_SENSITIVE field)", "T_E2E (counts only)", "-", "No assertion of the BLOCK_SENSITIVE logic.")
M["SM-17"] = R("C", "rsm.calendar_hash", "-", "AUD A-RES (independent hash equal)", "")
M["SM-18"] = R("P", "rsm.stream_identity (hashes canonical_json_bytes, which appends LF; tier SYNTHETIC added)", "T_HASH asserts length only", "AUD A-RES: the registered text hashed literally (no final LF) gives a different identity", "SM-18 does not say whether canonical JSON ends with LF; SM-19 says so for registration records. Needs owner clarification before any stream is registered.", ("AF-07", "AF-12"))
M["SM-19"] = R("P", "prt.load_and_validate_registration; eng.make_synthetic_receipt", "T_ID, T_HASH", "AUD A-GIT", "Layers 1 to 3 conform. The synthetic receipt binds only core and registration hashes; stream registry, matrix and implementation commit binding belongs to later receipts (S3/S4).", ("AF-07",))
M["SM-20"] = R("N", "not implemented: evaluate_comparison derives stream_id but never compares it to a receipt or registry", "-", "-", "SV-17 requires the evaluator to recompute stream identities and stop on mismatch at S2; no such behaviour or test exists.", ("AF-07",))
M["SM-21"] = R("P", "rsm.stream_identity tier argument", "-", "-", "Only the SYNTHETIC tier is exercised; no test of tier separation.")
M["SM-22"] = R("C", "eng.run_synthetic; evl.evaluate_comparison (calendar rows retained)", "T_SUP, T_E2E", "AUD A-POL", "")
M["SM-23"] = R("C", "evl.classify_outcome (None gives UNKNOWN)", "T_OUT", "AUD A-OUT", "")
M["SM-24"] = R("C", "pol.evolution_descriptor", "T_UNAV", "AUD A-POL", "")
# ---- PRM
M["PRM-CLK"] = R("C", "pol.CLOCKS; cfg.validate_engine_config", "T_ID", "-", "")
M["PRM-RLV"] = R("C", "pol.LIMITS; evl.OUTCOME_LIMITS; config", "T_OUT, T_ID", "AUD A-OUT", "")
M["PRM-QLV"] = R("C", "inp.QUANTILE_LEVELS; config", "T_GATE", "AUD A-GATE", "")
M["PRM-RANK"] = R("C", "pol.required_passes", "T_GATE (independent Decimal ceiling)", "AUD A-GATE", "")
M["PRM-AD2"] = R("C", "pol.gate_admissible AD2", "T_GATE", "AUD A-GATE", "")
M["PRM-RHO1"] = R("C", "pol.gate_admissible NS1", "T_GATE", "AUD A-GATE (Fraction ceiling)", "")
M["PRM-RHO2"] = R("C", "pol.gate_admissible NS2", "T_GATE", "AUD A-GATE (Fraction ceiling)", "")
M["PRM-P1C"] = R("C", "pol.VARIANTS V01, V02", "T_SUP, T_CONF", "AUD A-POL", "")
M["PRM-K"] = R("C", "pol.VARIANTS V17 to V20", "T_ONE", "AUD A-POL (k = 2, 3)", "")
M["PRM-LB"] = R("C", "pol.evaluate_variant (index - 1)", "T_UNAV", "AUD A-POL", "")
M["PRM-TIE"] = R("C", "pol.conflict_tiebreak", "T_CONF (circular)", "AUD A-TIE", "", ("AF-11",))
M["PRM-BLK"] = R("C", "rsm.draw_indices (5, 10 only)", "T_REF", "S2 ref; AUD A-RES, A-ERR", "")
M["PRM-DRAW"] = R("C", "rsm.draw_indices; rsm.interval_from_all_draws", "T_RES, T_REF", "AUD A-ERR", "")
M["PRM-ALPHA"] = R("C", "config tails; evl.evaluate_comparison", "T_RES", "AUD A-BOOT", "")
M["PRM-DS"] = R("C", "evl.verdict_from_intervals; config margins", "T_VERD (tie at 0.02)", "AUD A-VERD (tie and +/-1e-4 cases)", "")
M["PRM-NU"] = R("C", "evl.verdict_from_intervals", "T_VERD", "AUD A-VERD", "")
M["PRM-DU"] = R("C", "evl.verdict_from_intervals", "T_VERD (tie at -0.02)", "AUD A-VERD", "")
M["PRM-ES"] = R("C", "evl.verdict_from_intervals", "T_VERD", "AUD A-VERD", "")
M["PRM-COV"] = R("C", "evl._floor_failures", "-", "AUD A-FLOOR", "")
M["PRM-DISC"] = R("C", "evl._floor_failures", "T_FLOOR", "AUD A-FLOOR", "")
M["PRM-ODISC"] = R("C", "evl._floor_failures", "T_DISC (counts only)", "AUD A-FLOOR", "")
M["PRM-SAFEN"] = R("P", "evl._floor_failures (A only)", "T_FLOOR", "AUD A-FLOOR", "The register says 'per policy'; the comparison registry says A. The code follows the registry. Protocol text inconsistency.", ("AF-12",))
M["PRM-UNK"] = R("C", "evl._floor_failures", "T_FLOOR", "AUD A-FLOOR", "")
M["PRM-DEG"] = R("C", "rsm.interval_from_all_draws; evl.evaluate_comparison", "T_RES", "AUD A-DRAW", "")
M["PRM-SIDEN"] = R("P", "evl.evaluate_comparison (side floor, secondary only)", "-", "-", "No assertion exercises the side floor.")
M["PRM-GUARD"] = R("P", "evl._guard_ok; config key guard_status_required", "T_GUARD, T_FLOOR", "AUD A-GCFG: weakened config key is accepted and passes UNRESOLVED", "The comparison guard works as registered, but the required status is read from an unvalidated configuration key (AF-06).", ("AF-06",))
M["PRM-NCONF"] = R("D", "config only", "-", "-", "Confirmation sample size; registered boundary: confirmation-plan.md section 3 (S5).")
M["PRM-MISS"] = R("D", "-", "-", "-", "Registered boundary: confirmation-plan.md section 3 (S5).")
M["PRM-AMEND"] = R("C", "governance; no code", "-", "AUD A-GIT: seven core documents, manifest and registration record unchanged since 75bf96d", "")
M["PRM-GATE"] = R("U", "not applicable", "-", "-", "Dangling reference in SD-GATE-5 ('PRM-GATE-*'); the parameter register has no such row. Documentation defect.", ("AF-12", "AF-02"))
# ---- comparisons
M["PCMP1"] = R("C", "evl.PRIMARY_COMPARISONS (V03 vs V11, Type I)", "T_GUARD (REF-ALL NOT_RECORDED blocks), T_E2E", "AUD A-BOOT, A-VERD; registry identity checked by inspection", "")
M["PCMP2"] = R("C", "evl.PRIMARY_COMPARISONS (V06 vs V03, Type F)", "T_E2E", "AUD inspection, A-BOOT", "")
M["PCMP3"] = R("C", "evl.PRIMARY_COMPARISONS (V17 vs V03, Type F)", "T_E2E", "AUD inspection, A-BOOT", "")
M["PCMP4"] = R("P", "evl.PRIMARY_COMPARISONS (V21 vs V03, Type F); evl.evaluate_comparison NOT_EVALUABLE branch", "T_NE (unit level only)", "AUD inspection", "No end-to-end run exercises NOT_EVALUABLE through run_synthetic; standalone estimands conflate it with NO_TRADE (AF-03).", ("AF-03",))
M["PCMP5"] = R("C", "evl.PRIMARY_COMPARISONS (V03 vs V01, Type F)", "T_SUP, T_E2E", "AUD inspection, A-BOOT", "")
M["SCMP1"] = R("C", "promoted to PCMP5 (no standalone comparison)", "-", "AUD inspection", "Reference row, not a separate requirement.")
for cid, who in (("SCMP2", "V06 vs V01 F"), ("SCMP3", "V03 vs V02 F"), ("SCMP4", "V03 vs V07 I"), ("SCMP5", "V06 vs V14 I"),
                 ("SCMP6", "V04 vs V03 F"), ("SCMP7", "V05 vs V03 F"), ("SCMP8", "V18/V03, V19/V06, V22/V06 F"),
                 ("SCMP9", "V23/V03, V24/V06, V25/V06 F"), ("SCMP10", "V15/V03, V16/V06 I")):
    M[cid] = R("C", f"evl.SECONDARY_COMPARISONS ({who})", "T_E2E (38-comparison inventory)", "AUD inspection against the registry table", "Identities and types are not checked by the S2 verifier (AF-01).", ("AF-01",))
M["SCMP11"] = R("P", "eng.run_synthetic side-restricted block (V03 and V06 vs V01 per side)", "T_E2E (inventory)", "-", "Separate stream identity (AF-08); side floor untested.", ("AF-08",))
M["SCMP12"] = R("C", "eng.run_synthetic primary_block10", "T_E2E (5 comparisons), ver inventory", "-", "")
M["SCMP13"] = R("P", "eng.run_synthetic (SUPPORTED_A/B, COMMON_SUPPORT)", "T_SUP", "AUD A-DRAW (restricted draws)", "Support masks are taken from the result by the verifier (AF-01).", ("AF-01",))
M["SCMP14"] = R("P", "eng.run_synthetic (month masks)", "T_E2E (single-month calendar)", "AUD A-MASK: verifier uses an all-true mask for MONTH_ populations", "Month splits untested on a multi-month calendar; verifier wrong for them (AF-01).", ("AF-01",))

# ---------------------------------------------------------------- unnumbered normative units (anchor-extracted)
U = {}  # id -> (doc, anchor, nlines, result)
def UN(uid, doc, anchor, n, res):
    U[uid] = (doc, anchor, n, res)
UN("CR-1", "comparison-registry.md", "Type I and Type F are **distinct", 6, R("C", "evl.PRIMARY_COMPARISONS / SECONDARY_COMPARISONS fix the type per comparison", "T_VERD (kinds I and F present)", "AUD inspection", "Override prevention is SV-21 (AF-10).", ("AF-10",)))
UN("CR-2", "comparison-registry.md", "Population: full registered ordered calendar", 9, R("C", "eng.run_synthetic primary block (FULL, block 5, 10,000 draws, tails 1/100 and 1/200)", "T_E2E", "AUD A-BOOT", ""))
UN("CR-2.1", "comparison-registry.md", "A full-calendar comparison combines two things", 1, R("P", "eng._availability_decomposition; eng.run_synthetic common-support secondaries", "T_SUP", "-", "No 'combined effect' label on the primary result; NOT_EVALUABLE variants appear as zero coverage (AF-13, AF-03).", ("AF-13", "AF-03")))
UN("CR-F1", "comparison-registry.md", "| Coverage |", 1, R("C", "evl._floor_failures", "-", "AUD A-FLOOR", ""))
UN("CR-F2", "comparison-registry.md", "| Decision-discordant dates |", 1, R("C", "evl._floor_failures", "T_FLOOR", "AUD A-FLOOR", ""))
UN("CR-F3", "comparison-registry.md", "| Outcome-discordant dates |", 1, R("C", "evl._floor_failures", "-", "AUD A-FLOOR", ""))
UN("CR-F4", "comparison-registry.md", "| SAFE entries |", 1, R("C", "evl._floor_failures", "T_FLOOR", "AUD A-FLOOR", ""))
UN("CR-F5", "comparison-registry.md", "| Unknown share |", 1, R("C", "evl._floor_failures", "T_FLOOR", "AUD A-FLOOR", ""))
UN("CR-F6", "comparison-registry.md", "| Guard |", 1, R("P", "evl._guard_ok; evl._floor_failures", "T_GUARD, T_FLOOR", "AUD A-FLOOR; A-GCFG", "Required status read from an unvalidated config key (AF-06).", ("AF-06",)))
UN("CR-F7", "comparison-registry.md", "| Undefined statistic |", 1, R("C", "evl.evaluate_comparison (DEGENERATE appended)", "T_RES", "AUD A-DRAW", ""))
UN("CR-F8", "comparison-registry.md", "| Side-restricted analyses |", 1, R("P", "evl.evaluate_comparison side floor", "-", "-", "Untested.", ()))
UN("CR-F9", "comparison-registry.md", "Failed checks are evaluated in the order", 1, R("C", "evl._floor_failures order; all_failures field", "-", "AUD A-FLOOR (ordered list equality, 1,500 cases)", ""))
UN("CR-V1", "comparison-registry.md", "- PASS iff floors and guards pass, `LB_{1/100}(dSEY_adv)", 1, R("C", "evl.verdict_from_intervals kind I", "T_VERD", "AUD A-VERD, A-BOOT", ""))
UN("CR-V2", "comparison-registry.md", "- FAIL iff `UB_{1/200}(dSEY_fav)", 1, R("C", "evl.verdict_from_intervals kind I", "T_VERD (PASS/FAIL clash only)", "AUD A-VERD, A-BOOT", ""))
UN("CR-V3", "comparison-registry.md", "- PASS iff floors and guards pass, `UB_{1/100}(dUEY_adv)", 1, R("C", "evl.verdict_from_intervals kind F", "T_VERD", "AUD A-VERD, A-BOOT", ""))
UN("CR-V4", "comparison-registry.md", "- FAIL iff `LB_{1/200}(dUEY_fav)", 1, R("C", "evl.verdict_from_intervals kind F", "-", "AUD A-VERD, A-BOOT", ""))
UN("CR-V5", "comparison-registry.md", "**Otherwise INCONCLUSIVE**", 1, R("N", "evl.verdict_from_intervals (favourable_pass uses the 1/200 favourable ranks)", "-", "AUD A-REASON: label PRECISION where the registered rule gives UNKNOWN_OUTCOME_SENSITIVITY", "Reason label only; the verdict INCONCLUSIVE is unchanged.", ("AF-09",)))
UN("CR-M1", "comparison-registry.md", "- **PASS is an intersection test.**", 4, R("C", "evl.evaluate_comparison; evl.verdict_from_intervals (RuntimeError on PASS and FAIL together)", "T_VERD", "AUD A-VERD (240 clash cases raise), inspection for no combined verdict", ""))
UN("CR-M2", "comparison-registry.md", "| 1/100 (PASS) |", 3, R("C", "rsm.order_statistic_rank", "T_RES", "AUD A-RES, A-BOOT", ""))
UN("CR-T", "comparison-registry.md", "On the 148 existing dates all verdicts", 1, R("D", "-", "-", "-", "Applies to results on the 148 dates (S4) and to confirmation (S5); registered in comparison-registry.md section 6 and confirmation-plan.md sections 2 and 3. The synthetic result is labelled SYNTHETIC."))
UN("CR-R", "comparison-registry.md", "TradeCoverage, SEY, UEY and unknown yield with bounds", 1, R("P", "eng.run_synthetic output", "T_E2E", "-", "Guard sources, C1 wait aggregates and taxonomy state counts are not all present in the result (AF-13).", ("AF-13",)))
UN("VR-1", "variant-registry.md", "| V00 |", 26, R("C", "pol.VARIANTS (26 unique entries)", "T_ID (len = 26), T_ONE", "AUD A-POL (all 26 variants), inspection against the table", ""))
UN("VR-2", "variant-registry.md", "26 variants including the anchor V00.", 1, R("C", "pol.evaluate_variant forced_side", "-", "AUD A-SIDE", ""))
UN("VR-3a", "variant-registry.md", "- Designated primary variants (bold)", 1, R("C", "evl.PRIMARY_COMPARISONS", "T_E2E", "AUD inspection", ""))
UN("VR-3b", "variant-registry.md", "- The owner may, at the policy freeze", 1, R("D", "-", "-", "-", "Replacement at policy freeze; registered boundary: confirmation-plan.md section 3 (S5)."))
UN("VT-2", "verification-and-traceability.md", "- Every normative clause carries an ID", 5, R("P", "tools/generate_ir011_traceability.py", "T_HASH (byte equality of the committed matrix)", "-", "Matrix reliability and coverage defects (AF-02). The 100% completeness rule is an S4 authorization condition, so the 8/122 figure is not itself a defect.", ("AF-02",)))
UN("VT-3", "verification-and-traceability.md", "- A structural receipt can never authorize scoring", 2, R("D", "-", "-", "-", "Structural receipts are used from S3; scoring receipts at S4 and S5 (verification doc section 3, last bullet)."))
UN("VT-4", "verification-and-traceability.md", "Before any scoring authorization (S4 and S5)", 12, R("D", "-", "-", "-", "Real-artifact production preflight; registered boundary: before S4 and S5 scoring (verification doc section 4). The synthetic structural_preflight is SV-20."))
UN("VT-5a", "verification-and-traceability.md", "1. Normative text with exact method identifier", 4, R("P", "prt.METHOD_ID; tools matrix; tests/reference_jdmb.py; eng.make_synthetic_receipt", "T_REF", "S2 ref", "The synthetic receipt binds core and registration hashes only; matrix, stream registry and implementation commit are bound by later receipts. The reference resampler is code-independent but was authored in the same commit (AF-11).", ("AF-11", "AF-07")))
UN("VT-5b", "verification-and-traceability.md", "5. Pre-execution conformance review", 1, R("D", "-", "-", "-", "This audit is the written read-only review; owner acceptance is required before a scoring receipt (verification doc section 3)."))
UN("VT-5c", "verification-and-traceability.md", "6. Amendment discipline", 3, R("C", "governance", "-", "AUD A-GIT: core unchanged since registration; registration commit precedes implementation", ""))
UN("VT-5d", "verification-and-traceability.md", "9. (Added) Structural versus scientific", 2, R("D", "-", "-", "-", "See VT-3 and VT-4."))
UN("CP-1", "confirmation-plan.md", "## 1. Tracks", 8, R("D", "-", "-", "-", "Track labels apply to S3 to S5 results; registered boundary in the document."))
UN("CP-2", "confirmation-plan.md", "## 2. Exploratory plan (S3-S4)", 6, R("D", "-", "-", "-", "Registered boundary: S3 and S4."))
UN("CP-3", "confirmation-plan.md", "## 3. Prospective confirmation plan (S5)", 24, R("D", "-", "-", "-", "Registered boundary: S5."))
UN("CP-4", "confirmation-plan.md", "## 5. Sample size note", 3, R("D", "-", "-", "-", "Registered boundary: before the S5 freeze."))

# ---------------------------------------------------------------- SV requirements (anchor-extracted)
SVD = {
 "SV-01": R("C", "pol.evaluate_variant", "T_CAUS (9 variants), T_RQ", "AUD A-CAUS (6,561 entries, all P2 to P4 variants, future records poisoned, 0 changes)", ""),
 "SV-02": R("C", "pol.evaluate_variant (single return)", "T_ONE (12 days x 26 variants)", "AUD A-POL (10,400 decisions)", ""),
 "SV-03": R("C", "pol.evaluate_variant", "T_SIDE", "AUD A-SIDE (9,200 runs)", ""),
 "SV-04": R("P", "pol.gate_admissible", "T_GATE", "AUD A-GATE", "The agreement with an independent recomputation from synthetic path sets is not performed: m and J are inputs, not derived from paths.", ("AF-11",)),
 "SV-05": R("C", "pol.evaluate_variant", "T_SIDE", "AUD A-POL", ""),
 "SV-06": R("P", "pol.conflict_tiebreak", "T_CONF (production compared with itself)", "AUD A-TIE (672 vectors)", "S2 test has no fixed expected vector (AF-11).", ("AF-11",)),
 "SV-07": R("C", "pol.evaluate_variant P3", "T_ONE, T_UNAV", "AUD A-POL", ""),
 "SV-08": R("P", "pol.evolution_descriptor", "T_EVO (zero equality, sign table)", "AUD A-POL; A-ADR, A-SG counterexamples", "Positive-to-zero, spot-change and ISD-step cases are not asserted; the static no-division/no-logarithm check does not exist and division is present (AF-04).", ("AF-04", "AF-11")),
 "SV-09": R("C", "pol.evolution_descriptor", "T_UNAV", "AUD A-POL", ""),
 "SV-10": R("P", "pol.evolution_descriptor; eng._evolution_diagnostics", "T_PATH, T_EVO", "AUD A-DIAG", "Recovery flag has no negative case; diagnostics incomplete by kind (AF-05).", ("AF-05",)),
 "SV-11": R("C", "inp.ClockState.taxonomy_state", "T_TAX", "AUD A-POL", ""),
 "SV-12": R("C", "evl.classify_outcome", "T_OUT", "AUD A-OUT", ""),
 "SV-13": R("C", "evl.date_level_metrics", "T_EST", "S2 ver; AUD A-BOOT", ""),
 "SV-14": R("C", "evl.verdict_from_intervals", "T_VERD (partial table)", "AUD A-VERD (1,250-case truth table with margin ties)", "S2 table is not exhaustive; the audit's is."),
 "SV-15": R("P", "rsm.*; tests/reference_jdmb.py", "T_REF, T_RES", "S2 ref; AUD A-RES", "The reference does not compute order statistics or ranks, so rank parity is not between two implementations; the reference was authored in the same commit as the engine (AF-11).", ("AF-11",)),
 "SV-16": R("C", "rsm.interval_from_all_draws; evl.verdict_from_intervals", "T_RES", "AUD A-DRAW", ""),
 "SV-17": R("N", "prt; rsm.stream_identity", "T_ID, T_HASH", "AUD A-GIT", "The evaluator does not recompute stream identities against a receipt, there is no executable acyclicity test, and no amendment-invalidation test (AF-07, AF-11).", ("AF-07", "AF-11")),
 "SV-18": R("P", "evl.join_outcomes (verifies the seal first); pol imports no evaluation module", "T_ISO: tampered digest raises; policy file does not contain the string 'seqdecision_evaluation'", "AUD inspection of imports", "The static dependency check is a substring test, not an import-graph test.", ("AF-11",)),
 "SV-19": R("P", "evl.seal_decisions; canonical_json_bytes", "T_DET (order independence, key normalisation)", "-", "No repeated-run or process-order byte-identity test of result files.", ("AF-11",)),
 "SV-20": R("C", "eng.structural_preflight (no outcomes parameter, constant flags)", "T_PRE", "AUD inspection", "Real-artifact preflight is VT-4 (deferred)."),
 "SV-21": R("N", "evl.evaluate_comparison accepts a caller-supplied Comparison", "T_VERD (kinds I and F exist; PASS/FAIL clash raises)", "AUD inspection", "A caller can pass any type and primary flag; the type is not read from the registry (AF-10).", ("AF-10",)),
 "SV-22": R("C", "evl.DateResult; evl.evaluate_comparison", "T_DISC", "AUD A-FLOOR", ""),
 "SV-23": R("C", "evl._guard_ok", "T_GUARD", "AUD inspection", "Config bypass of the required status is PRM-GUARD (AF-06).", ("AF-06",)),
}

# ---------------------------------------------------------------- extraction helpers
DOC_CACHE = {}
def lines_of(doc):
    if doc not in DOC_CACHE:
        DOC_CACHE[doc] = (CORE / doc).read_bytes().decode("utf-8").replace("\r\n", "\n").split("\n")
    return DOC_CACHE[doc]

def clause_text(cid):
    if cid.startswith("SD-"): doc, pat = "protocol.md", rf"^- {re.escape(cid)}[ .]"
    elif cid.startswith("SM-"): doc, pat = "statistical-method.md", rf"^- {re.escape(cid)}\."
    elif cid.startswith("PRM-"): doc, pat = "parameter-register.md", rf"^\| {re.escape(cid)} \|"
    else: doc, pat = "comparison-registry.md", rf"^\| {re.escape(cid)} \|"
    ls = lines_of(doc)
    for i, line in enumerate(ls):
        if re.match(pat, line):
            j = i + 1
            while j < len(ls) and ls[j].startswith(" ") and ls[j].strip():
                j += 1
            return doc, i + 1, "\n".join(ls[i:j])
    return doc, 0, "(no defining row; the identifier appears only as a reference)"

def anchored(doc, anchor, n):
    ls = lines_of(doc)
    for i, line in enumerate(ls):
        if anchor in line:
            return doc, i + 1, "\n".join(ls[i:i + n]).rstrip()
    raise SystemExit(f"anchor not found: {doc}: {anchor}")

matrix_ids = {r["clause_id"] for r in json.loads((S2 / "traceability-matrix.json").read_text(encoding="utf-8"))["rows"]}
assert set(M) == matrix_ids, (sorted(matrix_ids - set(M)), sorted(set(M) - matrix_ids))
INFER = tuple(("SM-", "SD-EST-", "SD-OUT-", "PCMP", "SCMP"))

rows = []
for cid in sorted(M):
    doc, ln, text = clause_text(cid)
    rows.append(dict(id=cid, set="A", source=f"{doc}:{ln}", requirement=text, inference=cid.startswith(INFER), **M[cid]))
for uid, (doc, anchor, n, res) in U.items():
    d, ln, text = anchored(doc, anchor, n)
    rows.append(dict(id=uid, set="B", source=f"{d}:{ln}", requirement=text, inference=uid.startswith(("CR-V", "CR-M", "CR-F")), **res))
for sid, res in SVD.items():
    d, ln, text = anchored("verification-and-traceability.md", f"| {sid} |", 1)
    rows.append(dict(id=sid, set="C", source=f"{d}:{ln}", requirement=text, inference=False, **res))

def has_ind_s2(r):
    return "S2 " in r["ind"] or r["ind"].startswith("S2")
def has_ind_aud(r):
    # an independent recomputation or probe; plain code inspection is not counted
    return "AUD A-" in r["ind"]
for r in rows:
    r["disposition"] = DISP[r["d"]]
    r["independent_s2"] = has_ind_s2(r)
    r["independent_audit"] = has_ind_aud(r)

# ---------------------------------------------------------------- totals
def tally(sel):
    out = {v: 0 for v in DISP.values()}
    for r in sel:
        out[r["disposition"]] += 1
    out["TOTAL"] = len(sel)
    return out
totals = {
    "set_A_matrix_identities": tally([r for r in rows if r["set"] == "A"]),
    "set_B_unnumbered_normative_units": tally([r for r in rows if r["set"] == "B"]),
    "set_C_SV_requirements": tally([r for r in rows if r["set"] == "C"]),
    "all": tally(rows),
}
infer = [r for r in rows if r["set"] == "A" and r["inference"]]
ind = {
    "inference_clauses_in_matrix": len(infer),
    "inference_with_S2_independent_evidence": sum(r["independent_s2"] for r in infer),
    "inference_with_audit_independent_evidence": sum(r["independent_audit"] for r in infer),
    "inference_with_any_independent_evidence": sum(r["independent_s2"] or r["independent_audit"] for r in infer),
    "all_units": len(rows),
    "all_with_S2_independent_evidence": sum(r["independent_s2"] for r in rows),
    "all_with_audit_independent_evidence": sum(r["independent_audit"] for r in rows),
    "all_with_any_independent_evidence": sum(r["independent_s2"] or r["independent_audit"] for r in rows),
    "all_with_no_independent_evidence": sum(not (r["independent_s2"] or r["independent_audit"]) for r in rows),
}
doc = {"schema": "IRACS-SEQDECISION-0.1-S2-AUDIT-001-CLAUSE-MATRIX-1", "pinned_implementation_commit": "3271de8b8e585b9092b0ff95fde287a9307a5585",
       "registered_protocol_commit": "75bf96dd2ed1afecad98c55992ed4686c6cefa3a",
       "protocol_core_hash": "0f48fa7a496667fcf26f04c3e6a4328f3d8bb9d137ffea77e10f104f20818967",
       "dispositions": list(DISP.values()), "totals": totals, "independent_verification_totals": ind, "rows": rows}
payload = (json.dumps(doc, sort_keys=True, indent=1, ensure_ascii=False) + "\n").encode("utf-8")
(OUTDIR / "clause-audit-matrix.json").write_bytes(payload)
(OUTDIR / "clause-audit-matrix.json.sha256").write_text(hashlib.sha256(payload).hexdigest() + "\n", encoding="ascii")

# ---------------------------------------------------------------- Markdown
def cell(s, n=None):
    s = s.replace("|", "\\|").replace("\n", " ")
    if n and len(s) > n:
        s = s[:n - 1].rstrip() + "…"
    return s
def req_cell(text):
    parts = []
    for ln in text.split("\n"):
        if ln.startswith("|"):
            ln = " ; ".join(c.strip() for c in ln.strip().strip("|").split("|"))
        parts.append(ln.strip())
    return cell(" ".join(parts), 200)
md = ["# IR011-S2 audit-001 clause-level conformance matrix", "",
      "Pinned implementation commit `3271de8b8e585b9092b0ff95fde287a9307a5585`; registered protocol commit `75bf96dd2ed1afecad98c55992ed4686c6cefa3a`; protocol core hash `0f48fa7a496667fcf26f04c3e6a4328f3d8bb9d137ffea77e10f104f20818967`.", "",
      "The complete verbatim requirement text for every row, the source document and line, and the evidence fields are in [clause-audit-matrix.json](clause-audit-matrix.json) (SHA-256 in the sidecar). The tables below truncate long requirement text at 200 characters.", "",
      "Evidence tags: `T_*` are tests in `tests/test_ir011_s2.py` (legend in the README); `S2 ver` and `S2 ref` are the existing separate-process verifier and reference resampler; `AUD A-*` are audit probes in `probes/`; `AUD inspection` is a direct audit reading of the code against the clause. Code tags: `pol`, `inp`, `evl`, `rsm`, `eng`, `cfg`, `prt` are the `seqdecision_*` modules.", "",
      "## Totals", "", "| Set | CONFORMANT | NONCONFORMANT | PARTIALLY_VERIFIED | UNVERIFIED | DEFERRED | Total |", "|---|---|---|---|---|---|---|"]
for key, label in (("set_A_matrix_identities", "A. Traceability-matrix identities"), ("set_B_unnumbered_normative_units", "B. Unnumbered normative units"),
                   ("set_C_SV_requirements", "C. SV-01 to SV-23 verification requirements"), ("all", "**All**")):
    t = totals[key]
    md.append(f"| {label} | {t['CONFORMANT']} | {t['NONCONFORMANT']} | {t['PARTIALLY_VERIFIED']} | {t['UNVERIFIED']} | {t['DEFERRED_TO_AUTHORIZED_LATER_STAGE']} | {t['TOTAL']} |")
md += ["", "## Independent verification totals", "", "| Measure | Count |", "|---|---|"]
for k, v in ind.items():
    md.append(f"| {k.replace('_', ' ')} | {v} |")
SETS = (("A", "Set A. Clause identities in the S2 traceability matrix (122)"), ("B", "Set B. Unnumbered normative units"), ("C", "Set C. SV-01 to SV-23"))
for s, title in SETS:
    md += ["", f"## {title}", "", "| ID | Requirement (verbatim, truncated) | Code location | S2 test and assertion | Independent evidence | Disposition | Gap, counterexample, finding |", "|---|---|---|---|---|---|---|"]
    for r in rows:
        if r["set"] != s:
            continue
        gap = r["gap"] + (f" [{', '.join(r['f'])}]" if r["f"] else "")
        md.append(f"| {r['id']} | {req_cell(r['requirement'])} | {cell(r['code'])} | {cell(r['s2'])} | {cell(r['ind'])} | {r['disposition']} | {cell(gap)} |")
(OUTDIR / "clause-audit-matrix.md").write_text("\n".join(md) + "\n", encoding="utf-8", newline="\n")
print(json.dumps({"totals": totals, "independent": ind}, indent=1))
