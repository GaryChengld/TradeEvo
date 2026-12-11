"""Build the IR011-S2 Repair 002-B clause-level traceability matrix (JSON + Markdown).

Seed: the Audit 001 181-unit clause matrix (kept unchanged). This script adds, per clause:
  * function-level code references resolved with ``ast`` (module-level function, class, constant or method);
  * test references (file::class::test) resolved with ``ast``, with the count of assertions in each test;
  * independent-evidence references: Audit 001 probes, verifier stages (checked against the verifier source),
    fixed-vector and corruption tests;
  * the current disposition with a stated reason.
Rules: a reference that does not resolve fails the build (explicit references) or is listed as unresolved
(references inherited from the Audit 001 text). A CONFORMANT row must carry at least one verified executable
or independent reference, otherwise it is downgraded to PARTIALLY_VERIFIED. Nothing here executes any policy,
reads research data or touches outcomes.
"""
from __future__ import annotations

import ast
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[6]
S2 = ROOT / "strategies/iracs/research/IR011-S2-sequential-decision-engine"
SRC = ROOT / "strategies/iracs/src/python/iracs"
TESTS = ROOT / "strategies/iracs/tests"
CORE = ROOT / "strategies/iracs/research/IR011-S1-protocol-preparation"
OUT = S2 / "repair-002-B"
BASELINE = S2 / "audit-001/clause-audit-matrix.json"

MODULES = {"pol": "seqdecision_policy.py", "evl": "seqdecision_evaluation.py", "eng": "seqdecision_engine.py",
           "inp": "seqdecision_inputs.py", "cfg": "seqdecision_config.py", "prt": "seqdecision_protocol.py",
           "rsm": "seqdecision_resampler.py"}
DISP = ["CONFORMANT", "PARTIALLY_VERIFIED", "NONCONFORMANT", "UNVERIFIED", "DEFERRED_TO_AUTHORIZED_LATER_STAGE"]

# ------------------------------------------------------------------ test names
T0 = "test_ir011_s2.py::TestIR011S2::"
TU = "test_ir011_s2_repair002b_unit.py::TestRepair002BUnit::"
TC = "test_ir011_s2_repair002b.py::TestRepair002BCorruption::"
TE = "test_ir011_s2_repair002b.py::TestRepair002BEndToEnd::"
TV = "test_ir011_s2_repair002b.py::TestRepair002BVerdictBranches::"

TOKEN_TESTS = {  # Audit 001 shorthand token -> real S2 tests
    "T_GATE": [T0 + "test_sv04_exact_gate_boundaries_for_all_gates_and_sample_sizes"],
    "T_VERD": [T0 + "test_sv14_sv21_verdict_boundaries_registered_type_and_nonoverlap"],
    "T_SUP": [T0 + "test_repair_support_decomposition_is_outcome_free_and_p1_uses_fixed_clock"],
    "T_RES": [T0 + "test_sv15_sv16_all_draws_rejection_adversarial_and_ranks",
              T0 + "test_sv15_independent_reference_resampler_parity"],
    "T_REF": [T0 + "test_sv15_independent_reference_resampler_parity"],
    "T_FLOOR": [T0 + "test_registered_support_floor_and_guard_reasons"],
    "T_UNAV": [T0 + "test_sv09_evolution_unavailable_is_p4_local"],
    "T_CONF": [T0 + "test_sv06_conflict_c1_waits_c2_digest_and_p1_one_side"],
    "T_ID": [T0 + "test_sv17_registered_identity_recomputes_without_core_mutation"],
    "T_OUT": [T0 + "test_sv12_outcome_truth_table_exact_decimal_unknown_and_equality"],
    "T_EVO": [T0 + "test_sv08_evolution_zero_equal_sign_tables_and_geometry_change"],
    "T_ONE": [T0 + "test_sv02_one_entry_and_sv07_persistence_restart"],
    "T_EST": [T0 + "test_sv13_estimand_bounds_identities_and_no_entry_conditional"],
    "T_SIDE": [T0 + "test_sv03_side_independence_and_sv05_first_admissible"],
    "T_HASH": [T0 + "test_sv17_hash_layers_stream_bind_protocol_but_not_matrix"],
    "T_GUARD": [T0 + "test_sv23_unresolved_guard_never_passes_and_does_not_transfer"],
    "T_PAIR": [T0 + "test_repair_point_estimates_use_registered_pair_roles"],
    "T_RQ": [T0 + "test_sv01_causal_truncation_p1_to_p4_and_c1_c2",
             T0 + "test_repair002a_r3_structural_not_evaluable_reports_and_quantile_contract"],
    "T_DISC": [T0 + "test_sv22_decision_and_outcome_discordance_are_distinct"],
    "T_PATH": [T0 + "test_sv10_full_path_identity_attribution_and_digest_conflict"],
    "T_NE": [T0 + "test_repair_structural_not_evaluable_propagates_to_comparison"],
    "T_TAX": [T0 + "test_sv11_taxonomy_priority_and_adapter_exact_decimal_full_paths"],
    "T_CAUS": [T0 + "test_repair_p4_future_quantile_truncation_and_clock_wait"],
    "T_ISO": [T0 + "test_sv18_decision_outcome_role_separation_and_preflight_has_no_outcomes"],
    "T_DET": [T0 + "test_sv19_deterministic_decision_seal"],
    "T_PRE": [T0 + "test_sv20_structural_preflight_rejects_calendar_grid_mismatch"],
    "T_E2E": [T0 + "test_production_format_synthetic_end_to_end_publish_and_separate_verifier"],
}

E2E_NEW = [TE + "test_small_fixture_structural_not_evaluable_branch_end_to_end",
           TE + "test_main_fixture_evaluable_branch_end_to_end"]
BOOT_STAGES = ["inventory", "stream", "indices", "point", "interval", "floors", "verdict"]

# ------------------------------------------------------------------ group evidence added by Repair 002-B (tests, verifier stages)
def group_evidence(cid: str):
    if cid.startswith(("PCMP", "SCMP")):
        tests = list(E2E_NEW)
        if cid in {"PCMP1", "PCMP5"}:
            tests.append(TV + "test_pass_fail_and_both_inconclusive_reasons_match_the_independent_verifier")
        return tests, BOOT_STAGES
    if re.fullmatch(r"SD-EST-[1-9]", cid):
        return [E2E_NEW[1]], ["estimand", "join", "support", "availability"]
    if cid in {"SM-4", "SM-5", "SM-6", "SM-7", "SM-8", "SM-9", "SM-10", "SM-12", "SM-13", "SM-14", "SM-15", "SM-17"}:
        return [E2E_NEW[1]], ["indices", "interval", "point", "stream", "ranks"]
    if cid in {"SM-1", "SM-2", "SM-3", "SM-22", "SM-23"}:
        return [E2E_NEW[1]], ["membership", "join", "support", "calendar"]
    if cid.startswith("SD-OUT-"):
        return [TC + "test_outcome_export_substitution_is_caught_by_independent_classification"], ["join"]
    if cid.startswith(("SD-POL-", "SD-CON-")) or cid in {"SM-24"}:
        return [], ["records"]
    return [], []


# ------------------------------------------------------------------ explicit updates (clause -> change)
def U(disp, why, tests=(), stages=(), code=(), audit=(), gap="", keep_gap=False):
    return {"disp": disp, "why": why, "tests": list(tests), "stages": list(stages), "code": list(code),
            "audit": list(audit), "gap": gap, "keep_gap": keep_gap}


R2A = lambda n: T0 + n  # noqa: E731
UPD = {
    "PCMP4": U("CONFORMANT", "AF-03 repaired in 002-A (R3); 002-B exercises the NOT_EVALUABLE branch through run_synthetic "
               "(small fixture) and the evaluable branch (main fixture), independently verified.",
               [TE + "test_small_fixture_structural_not_evaluable_branch_end_to_end",
                TE + "test_main_fixture_evaluable_branch_end_to_end", TC + "test_structural_not_evaluable_handling_is_enforced",
                R2A("test_repair002a_r3_structural_not_evaluable_reports_and_quantile_contract")],
               ["floors", "verdict", "estimand", "report"], ["eng._structural_not_evaluable_reporting"]),
    "PRM-GUARD": U("CONFORMANT", "AF-06 repaired (R6: configuration is frozen to ADEQUATE); the verifier recomputes the "
                   "registered documented guard statuses and rejects upgrades.",
                   [R2A("test_repair002a_r6_guard_configuration_is_frozen"), TC + "test_guard_status_upgrade_is_rejected",
                    TV + "test_guard_precedes_a_pass_shaped_result_and_unresolved_ref_never_passes"], ["guard", "floors"],
                   ["cfg.validate_engine_config", "evl._guard_ok"]),
    "PRM-SIDEN": U("CONFORMANT", "The side-entry floor (12) fails on the small fixture (all four SCMP11 runs) and on one main-fixture "
                   "run (SCMP11-V06-CCS) and passes on the others; the verifier recomputes it.",
                   E2E_NEW, ["floors"], ["evl._floor_failures"]),
    "SCMP11": U("CONFORMANT", "AF-08 repaired in 002-A (R8); 002-B verifies source stream identity, restricted side sequences and "
                "the registered V03->PCMP5 and V06->SCMP2 draw reuse independently; side-restricted decisions are covered by "
                "Audit 001 A-SIDE only.",
                E2E_NEW + [TU + "test_r10_source_index_substitution_is_rejected",
                           TC + "test_stream_identity_and_source_stream_substitution",
                           TC + "test_side_restricted_row_substitution",
                           R2A("test_repair002a_r8_side_comparison_reuses_registered_source_draws")],
                BOOT_STAGES + ["join"], ["eng.run_synthetic"], ["AUD A-SIDE"]),
    "SCMP13": U("CONFORMANT", "AF-01 repaired: the verifier derives support masks from the sealed outcome-free support flags, "
                "cross-checks the flags against the inputs export, and recomputes the 15 populations.",
                E2E_NEW + [TC + "test_support_flag_and_mask_substitution"], BOOT_STAGES + ["support"],
                ["eng.variant_supported", "eng._support_mask"]),
    "SCMP14": U("CONFORMANT", "AF-01 repaired: variable monthly inventories (two months small, three months main) are derived from "
                "the calendar and verified; inventory corruption is rejected.",
                E2E_NEW + [TC + "test_variable_monthly_inventory_and_registered_inventory_substitution"],
                BOOT_STAGES + ["support"], ["eng.run_synthetic"]),
    "SD-EST-10": U("CONFORMANT", "AF-13 and AF-03 repaired: the decomposition is recomputed independently, NOT_EVALUABLE is "
                   "reported distinctly and the primary result carries the combined-effect label.",
                   E2E_NEW + [TE + "test_r11_reporting_content_on_both_fixtures",
                              TC + "test_report_section_corruption"], ["availability", "report"],
                   ["eng._availability_decomposition", "evl.COMBINED_EFFECT_LABEL"]),
    "SD-EST-6": U("CONFORMANT", "AF-01 repaired: support masks and counts are recomputed from sealed flags and inputs.",
                  E2E_NEW + [TC + "test_support_flag_and_mask_substitution"], ["support", "availability"],
                  ["eng._support_mask"]),
    "SD-EVO-1": U("CONFORMANT", "AF-04 repaired (R4): signs and admissibility use exact cross products; static test shows no "
                  "true division, rounding or logarithm in decision code. ISDbp remains a stored exact-Fraction diagnostic that "
                  "never feeds a sign or gate.",
                  [R2A("test_repair002a_r4_exact_rational_counterexamples"),
                   TU + "test_r10_no_rounded_division_in_the_decision_path",
                   TU + "test_r10_descriptor_signs_equal_independent_integer_cross_products"], [],
                  ["pol.evolution_descriptor"]),
    "SD-EVO-3": U("CONFORMANT", "AF-04 repaired (R4): exact cross products; 400 randomized and counterexample cases agree with an "
                  "independent integer cross-product recomputation, also under a 5-digit trapped Decimal context.",
                  [R2A("test_repair002a_r4_exact_rational_counterexamples"),
                   TU + "test_r10_descriptor_signs_equal_independent_integer_cross_products",
                   TU + "test_r10_exact_boundary_counterexamples_under_a_tiny_decimal_context"], [],
                  ["pol.evolution_descriptor"]),
    "SD-EVO-5": U("CONFORMANT", "AF-05 repaired (R5): U, A and N diagnostics are stored for every P4 variant; recovery uses the "
                  "base gate and has positive and negative tests; 002-B recomputes the diagnostic summaries from sealed rows "
                  "(descriptor values are covered by the R10 integer cross-product test, not by the verifier).",
                  [R2A("test_repair002a_r5_all_descriptors_and_base_gate_recovery"),
                   TE + "test_r11_reporting_content_on_both_fixtures"], ["report"],
                  ["eng._evolution_diagnostics", "pol.evolution_descriptor"]),
    "SD-HASH-2": U("CONFORMANT", "AF-11 repaired: an executable acyclicity and perturbation test covers the SM-19 hierarchy and "
                   "amendment invalidation.",
                   [TU + "test_r10_hash_layers_are_acyclic_by_perturbation_and_amendment_invalidates_identities"],
                   ["identity"], ["prt.load_and_validate_registration", "prt.compute_protocol_core_hash"]),
    "SD-HIND-1": U("CONFORMANT", "Hindsight diagnostics now carry per-variant summaries; the verifier recomputes the content "
                   "for all 26 variants and the NON-EXECUTABLE boundary.",
                   [TE + "test_r11_reporting_content_on_both_fixtures"], ["hindsight"], ["eng._hindsight_diagnostic"]),
    "SD-HIND-2": U("CONFORMANT", "Isolation is shown by the import-graph test (policy imports no evaluation or outcome code), the "
                   "seal-before-outcome ordering test and the verifier's boundary check.",
                   [TU + "test_r10_policy_import_graph_is_outcome_free",
                    R2A("test_sv18_decision_outcome_role_separation_and_preflight_has_no_outcomes")], ["hindsight"],
                   ["eng._hindsight_diagnostic"]),
    "SD-POL-4": U("CONFORMANT", "AF-04 repaired (R4); P4 entries agree with the Audit 001 independent reference.",
                  [R2A("test_repair002a_r5_all_descriptors_and_base_gate_recovery"),
                   TU + "test_r10_descriptor_signs_equal_independent_integer_cross_products"], ["records"],
                  ["pol.evaluate_variant", "pol.evolution_descriptor"], ["AUD A-POL"]),
    "SD-STA-2": U("CONFORMANT", "AF-04 repaired (R4): exact arithmetic independent of the Decimal context.",
                  [TU + "test_r10_exact_boundary_counterexamples_under_a_tiny_decimal_context",
                   R2A("test_repair002a_r4_exact_rational_counterexamples")], [], ["pol.evolution_descriptor"]),
    "SM-11": U("CONFORMANT", "AF-08 repaired (R8).",
               [R2A("test_repair002a_r8_side_comparison_reuses_registered_source_draws"),
                TU + "test_r10_source_index_substitution_is_rejected",
                TC + "test_stream_identity_and_source_stream_substitution"], ["stream", "indices"],
               ["eng.run_synthetic", "evl.evaluate_comparison"]),
    "SM-18": U("CONFORMANT", "AF-07 and the LF ambiguity resolved by owner direction (R7); byte-level identity test plus the "
               "verifier's independent recomputation of every stream identity.",
               [R2A("test_repair002a_r7_stream_lf_identity_and_fail_closed_registry")], ["stream"], ["rsm.stream_identity"]),
    "SM-20": U("CONFORMANT", "AF-07 repaired (R7): preflight and evaluation recompute stream identities and fail closed.",
               [R2A("test_repair002a_r7_stream_lf_identity_and_fail_closed_registry"),
                TU + "test_r10_stream_registry_mismatch_missing_and_extra_entries_are_rejected"],
               ["stream"], ["eng.structural_preflight", "evl.evaluate_comparison"]),
    "SM-21": U("CONFORMANT", "Tier separation test added: exploratory, confirmatory and synthetic identities never coincide; unknown "
               "tiers are rejected.",
               [TU + "test_r10_exploratory_confirmatory_and_synthetic_identities_never_coincide"], [],
               ["rsm.stream_identity"]),
    "CR-2.1": U("CONFORMANT", "AF-13 and AF-03 repaired (R11): combined-effect label, distinct NOT_EVALUABLE reporting.",
                [TE + "test_r11_reporting_content_on_both_fixtures"], ["report", "availability"],
                ["evl.COMBINED_EFFECT_LABEL", "eng._availability_decomposition"]),
    "CR-F6": U("CONFORMANT", "AF-06 repaired (R6).",
               [R2A("test_repair002a_r6_guard_configuration_is_frozen"), TC + "test_guard_status_upgrade_is_rejected"],
               ["guard", "floors"], ["evl._guard_ok", "evl._floor_failures"]),
    "CR-F8": U("CONFORMANT", "The side floor is exercised in both fail and pass directions and recomputed independently.",
               E2E_NEW, ["floors"], ["evl.evaluate_comparison"]),
    "CR-V5": U("CONFORMANT", "AF-09 repaired (R9); the designed INCONCLUSIVE branch reproduces UNKNOWN_OUTCOME_SENSITIVITY in "
               "production and in the independent verifier.",
               [R2A("test_repair002a_r9_pass_tail_reason_and_registered_comparison_identity"),
                TV + "test_pass_fail_and_both_inconclusive_reasons_match_the_independent_verifier"],
               ["verdict"], ["evl.verdict_from_intervals"]),
    "CR-R": U("CONFORMANT", "AF-13 repaired (R11): guard evidence sources and limitations, C1 conflict-WAIT aggregates and taxonomy "
              "state counts are reported and recomputed independently.",
              [TE + "test_r11_reporting_content_on_both_fixtures", TC + "test_report_section_corruption"], ["report"],
              ["eng._guard_evidence", "eng._conflict_wait_aggregates", "eng._taxonomy_state_counts"]),
    "SV-04": U("CONFORMANT", "AF-11 repaired: m and J are recounted from synthetic path sets independently (1,200 cases).",
               [TU + "test_r10_gate_decisions_from_independently_counted_path_sets"], [], ["pol.gate_admissible"]),
    "SV-06": U("CONFORMANT", "AF-11 repaired: 20 fixed vectors from an independent SHA-256 computation plus the verifier's own "
               "tie-break rule.",
               [TU + "test_r10_fixed_independent_tie_break_vectors"], ["records"], ["pol.conflict_tiebreak"]),
    "SV-08": U("CONFORMANT", "AF-04 and AF-11 repaired: exact boundary cases, independent cross products and a static no-division "
               "check.",
               [TU + "test_r10_no_rounded_division_in_the_decision_path",
                TU + "test_r10_descriptor_signs_equal_independent_integer_cross_products",
                TU + "test_r10_exact_boundary_counterexamples_under_a_tiny_decimal_context",
                R2A("test_sv08_evolution_zero_equal_sign_tables_and_geometry_change")], [], ["pol.evolution_descriptor"]),
    "SV-10": U("CONFORMANT", "AF-05 repaired (R5): recovery positive and negative cases, diagnostics for every kind.",
               [R2A("test_repair002a_r5_all_descriptors_and_base_gate_recovery"),
                R2A("test_sv10_full_path_identity_attribution_and_digest_conflict")], ["report"],
               ["eng._evolution_diagnostics"]),
    "SV-15": U("CONFORMANT", "AF-11 repaired: the verifier recomputes registered ranks from the registry and every interval "
               "endpoint from its own integer statistics over the reference index sequences (comparisons verified: see the "
               "verification evidence). Residual: the reference resampler remains an S2-authored implementation.",
               [R2A("test_sv15_independent_reference_resampler_parity"),
                R2A("test_sv15_sv16_all_draws_rejection_adversarial_and_ranks"),
                TC + "test_point_interval_draw_rank_verdict_and_floor_corruption"], ["ranks", "interval", "indices"],
               ["rsm.draw_indices"]),
    "SV-17": U("CONFORMANT", "AF-07 and AF-11 repaired: identity recomputation, acyclic hierarchy, amendment invalidation, "
               "registry mismatch rejection.",
               [R2A("test_sv17_registered_identity_recomputes_without_core_mutation"),
                TU + "test_r10_hash_layers_are_acyclic_by_perturbation_and_amendment_invalidates_identities",
                TU + "test_r10_stream_registry_mismatch_missing_and_extra_entries_are_rejected"], ["stream", "identity"],
               ["eng.structural_preflight"]),
    "SV-18": U("CONFORMANT", "AF-11 repaired: the import graph is traversed and checked (policy depends on inputs only).",
               [TU + "test_r10_policy_import_graph_is_outcome_free",
                R2A("test_sv18_decision_outcome_role_separation_and_preflight_has_no_outcomes")], [],
               ["evl.join_outcomes"]),
    "SV-19": U("CONFORMANT", "AF-11 repaired: repeated-run byte identity on the small fixture; main-fixture decision seal "
               "recomputed twice and independently.",
               [TE + "test_small_fixture_repeated_run_is_byte_identical",
                TE + "test_main_fixture_decision_phase_is_deterministic_and_matches_the_sealed_identity",
                R2A("test_sv19_deterministic_decision_seal")], ["seal"], ["evl.seal_decisions"]),
    "SV-21": U("CONFORMANT", "AF-10 repaired (R9): registered identity is validated; overrides rejected for every registered "
               "comparison.",
               [R2A("test_repair002a_r9_pass_tail_reason_and_registered_comparison_identity"),
                TU + "test_r10_registered_comparison_override_is_rejected_for_every_registered_identity",
                TC + "test_registered_comparison_identity_override_is_rejected"], ["inventory"],
               ["evl.validate_comparison_identity"]),
    # ---- clauses that remain open after 002-B
    "PRM-GATE": U("UNVERIFIED", "Frozen-text defect: SD-GATE-5 cites 'PRM-GATE-*' which the parameter register does not define. "
                  "A frozen core document cannot be edited without an amendment.", keep_gap=True),
    "PRM-SAFEN": U("PARTIALLY_VERIFIED", "Implementation follows the comparison registry (floor applies to A); the parameter "
                   "register wording 'per policy' remains inconsistent in the frozen text (AF-12).",
                   E2E_NEW, ["floors"], ["evl._floor_failures"], keep_gap=True),
    "SD-GATE-6": U("PARTIALLY_VERIFIED", "Owner direction limits the clause to the n = 30 example; the frozen text still says "
                   "'for every n', which Audit 001 showed false for small n (AF-12).",
                   [R2A("test_sv04_exact_gate_boundaries_for_all_gates_and_sample_sizes")], [], ["pol.gate_admissible"],
                   ["AUD A-GATE6"], keep_gap=True),
    "SD-SCO-2": U("PARTIALLY_VERIFIED", "Input contract schema compatibility with real artifacts cannot be shown with synthetic "
                  "data; it belongs to the S3 structural preflight.", keep_gap=True),
    "SD-SCO-3": U("PARTIALLY_VERIFIED", "Exclusion of R1/R2 is coded but no assertion exercises it (not addressed by 002-B).",
                  keep_gap=True),
    "SM-16": U("PARTIALLY_VERIFIED", "The block-10 pass is run and verified for every primary comparison (flag recomputed, "
               "corruption rejected), but no fixture produced a BLOCK_SENSITIVE case, so the positive branch is unexercised.",
               E2E_NEW + [TC + "test_block10_sensitivity_flag_corruption"], ["verdict"], ["eng.run_synthetic"]),
    "SM-19": U("PARTIALLY_VERIFIED", "Layers 1 to 3 and acyclicity are verified; matrix and implementation-commit binding in a "
               "receipt belongs to S3/S4.",
               [TU + "test_r10_hash_layers_are_acyclic_by_perturbation_and_amendment_invalidates_identities"],
               ["identity"], ["prt.load_and_validate_registration", "eng.make_synthetic_receipt"], keep_gap=True),
    "VT-2": U("PARTIALLY_VERIFIED", "This matrix replaces the unreliable 122-row matrix with function-level, AST-verified "
              "references and honest dispositions; the 100% completeness rule is an S4 authorization condition and is not met.",
              keep_gap=True),
    "VT-5a": U("PARTIALLY_VERIFIED", "The synthetic receipt binds core, registration and stream-registry identities; matrix and "
               "implementation-commit binding belongs to later receipts. The verifier is code-independent of iracs but "
               "authored in the same repair series as the engine.", keep_gap=True),
}

# ------------------------------------------------------------------ AST index
def index_module(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8-sig"))
    names: set[str] = set()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            names.add(node.name)
            if isinstance(node, ast.ClassDef):
                for item in node.body:
                    if isinstance(item, ast.FunctionDef):
                        names.add(f"{node.name}.{item.name}")
        elif isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name):
                    names.add(t.id)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.add(node.target.id)
    return names


def index_tests() -> dict[str, int]:
    out: dict[str, int] = {}
    for f in sorted(TESTS.glob("test_ir011*.py")):
        tree = ast.parse(f.read_text(encoding="utf-8-sig"))
        for cls in [n for n in tree.body if isinstance(n, ast.ClassDef)]:
            for fn in [n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test")]:
                asserts = sum(isinstance(n, ast.Assert) for n in ast.walk(fn))
                asserts += sum(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and
                               n.func.attr.startswith("assert") for n in ast.walk(fn))
                out[f"{f.name}::{cls.name}::{fn.name}"] = asserts
    return out


def verifier_stages() -> set[str]:
    text = (TESTS / "verify_ir011_synthetic_result.py").read_text(encoding="utf-8")
    stages = set(re.findall(r'fail\("([a-z_0-9]+)"', text))
    block = re.search(r"stage = \{(.*?)\}\.get\(key", text, re.S)
    if block:  # stages chosen through the field-to-stage table in _compare
        stages |= set(re.findall(r':\s*"([a-z_0-9]+)"', block.group(1)))
    return stages


MODULE_INDEX = {k: index_module(SRC / v) for k, v in MODULES.items()}
TEST_INDEX = index_tests()
STAGES = verifier_stages()
CODE_RE = re.compile(r"\b(pol|evl|eng|inp|cfg|prt|rsm)\.([A-Za-z_][A-Za-z0-9_]*)(?:\.([A-Za-z_][A-Za-z0-9_]*))?")


def resolve_code(ref: str):
    """Return (resolved, unresolved) lists of 'module.py:symbol' for the references in a text."""
    resolved, unresolved = [], []
    for m in CODE_RE.finditer(ref):
        prefix, a, b = m.groups()
        if a == "*":
            continue
        for symbol in ((f"{a}.{b}",) if b else ()) + (a,):
            if symbol in MODULE_INDEX[prefix]:
                entry = f"{MODULES[prefix]}:{symbol}"
                if entry not in resolved:
                    resolved.append(entry)
                break
        else:
            entry = f"{MODULES[prefix]}:{a}" + (f".{b}" if b else "")
            if entry not in unresolved:
                unresolved.append(entry)
    return resolved, unresolved


def check_explicit(clause: str, upd: dict, errors: list[str]) -> None:
    for t in upd["tests"]:
        if t not in TEST_INDEX:
            errors.append(f"{clause}: test not found: {t}")
    for s in upd["stages"]:
        if s not in STAGES:
            errors.append(f"{clause}: verifier stage not found: {s}")
    for c in upd["code"]:
        resolved, unresolved = resolve_code(c)
        if unresolved or not resolved:
            errors.append(f"{clause}: code reference not found: {c}")


def main() -> int:
    baseline = json.loads(BASELINE.read_bytes().decode("utf-8"))
    core_text = {p.name: p.read_text(encoding="utf-8") for p in CORE.glob("*.md")}
    errors: list[str] = []
    rows = []
    for base in baseline["rows"]:
        cid = base["id"]
        upd = UPD.get(cid)
        if upd:
            check_explicit(cid, upd, errors)
        # code refs: baseline text plus explicit
        code_ok, code_bad = resolve_code(base["code"])
        for c in (upd["code"] if upd else []):
            for entry in resolve_code(c)[0]:
                if entry not in code_ok:
                    code_ok.append(entry)
        # tests: baseline tokens + group evidence + explicit
        tokens = re.findall(r"T_[A-Z0-9_]+", base["s2"])
        tests, unresolved_tokens = [], []
        for tok in tokens:
            if tok in TOKEN_TESTS:
                tests.extend(TOKEN_TESTS[tok])
            else:
                unresolved_tokens.append(tok)
        g_tests, g_stages = group_evidence(cid)
        tests.extend(g_tests)
        stages = list(g_stages)
        if upd:
            tests.extend(upd["tests"])
            stages.extend(upd["stages"])
        tests = sorted(dict.fromkeys(tests))
        stages = sorted(dict.fromkeys(stages))
        for t in tests:
            if t not in TEST_INDEX:
                errors.append(f"{cid}: test not found: {t}")
        for s in stages:
            if s not in STAGES:
                errors.append(f"{cid}: verifier stage not found: {s}")
        audit = sorted(set(re.findall(r"AUD A-[A-Z0-9]+", base["ind"])) | set(upd["audit"] if upd else []))
        # source line check
        src_doc, _, src_line = base["source"].partition(":")
        requirement_present = base["requirement"].strip() and (
            base["requirement"].strip()[:60] in core_text.get(src_doc, "") or
            base["requirement"].strip().lstrip("- ")[:60] in core_text.get(src_doc, "") or
            base["requirement"].split("|")[1].strip()[:30] in core_text.get(src_doc, "") if "|" in base["requirement"] else
            base["requirement"].strip().lstrip("- ")[:60] in core_text.get(src_doc, ""))
        absence = base["code"].startswith(("absence of", "descriptive property", "config only", "not applicable", "-"))
        disp = upd["disp"] if upd else base["disposition"]
        reason = upd["why"] if upd else "unchanged from Audit 001"
        # honesty rule
        executable = [t for t in tests if TEST_INDEX.get(t, 0) > 0]
        has_evidence = bool(executable or stages or audit)
        downgraded = False
        if disp == "CONFORMANT" and not has_evidence:
            disp, downgraded = "PARTIALLY_VERIFIED", True
            reason = "downgraded: no executable test, verifier stage or audit probe reference found. " + reason
        gap = upd["gap"] if upd and upd["gap"] else (base["gap"] if (not upd or upd["keep_gap"]) and disp != "CONFORMANT" else "")
        if disp != "CONFORMANT" and not gap:
            gap = reason
        rows.append({
            "id": cid, "set": base["set"], "source": base["source"], "requirement": base["requirement"],
            "requirement_text_found_in_frozen_document": bool(requirement_present),
            "inference": base["inference"],
            "code_refs": sorted(code_ok), "unresolved_baseline_code_refs": sorted(code_bad),
            "absence_or_descriptive_property": absence,
            "test_refs": [{"test": t, "assertions": TEST_INDEX[t]} for t in tests],
            "unresolved_baseline_test_tokens": sorted(set(unresolved_tokens)),
            "independent_evidence": {"audit_001_probes": audit, "verifier_stages": stages,
                                     "audit_001_text": base["ind"]},
            "baseline_disposition": base["disposition"], "disposition": disp,
            "disposition_changed": disp != base["disposition"], "disposition_reason": reason,
            "findings": base["f"], "remaining_gap": gap if disp != "CONFORMANT" else "",
            "downgraded_by_honesty_rule": downgraded,
        })
    if errors:
        print("\n".join(errors))
        return 1

    def tally(sub):
        c = Counter(r["disposition"] for r in sub)
        return {**{d: c.get(d, 0) for d in DISP}, "TOTAL": len(sub)}

    def evidence(sub):
        return {
            "with_function_level_code_ref": sum(bool(r["code_refs"]) for r in sub),
            "with_verified_test_ref": sum(bool(r["test_refs"]) for r in sub),
            "with_independent_verifier_stage": sum(bool(r["independent_evidence"]["verifier_stages"]) for r in sub),
            "with_audit_001_independent_probe": sum(bool(r["independent_evidence"]["audit_001_probes"]) for r in sub),
            "with_any_independent_evidence": sum(bool(r["independent_evidence"]["verifier_stages"] or
                                                      r["independent_evidence"]["audit_001_probes"]) for r in sub),
            "with_no_executable_or_independent_evidence": sum(
                not (r["test_refs"] or r["independent_evidence"]["verifier_stages"] or
                     r["independent_evidence"]["audit_001_probes"]) for r in sub),
            "absence_or_descriptive_property_rows": sum(r["absence_or_descriptive_property"] for r in sub),
            "rows_with_unresolved_baseline_code_refs": sum(bool(r["unresolved_baseline_code_refs"]) for r in sub),
            "rows_with_unresolved_baseline_test_tokens": sum(bool(r["unresolved_baseline_test_tokens"]) for r in sub),
        }

    matrix = {
        "schema": "IRACS-SEQDECISION-0.1-S2-REPAIR-002B-CLAUSE-MATRIX-1",
        "seed": "audit-001/clause-audit-matrix.json (181 units, retained unchanged)",
        "protocol_core_hash": baseline["protocol_core_hash"],
        "registered_protocol_commit": baseline["registered_protocol_commit"],
        "baseline_totals": baseline["totals"]["all"],
        "totals": {"all": tally(rows), **{f"set_{s}": tally([r for r in rows if r["set"] == s]) for s in "ABC"}},
        "evidence_totals": {"all": evidence(rows), **{f"set_{s}": evidence([r for r in rows if r["set"] == s]) for s in "ABC"}},
        "dispositions_changed": sum(r["disposition_changed"] for r in rows),
        "downgraded_by_honesty_rule": [r["id"] for r in rows if r["downgraded_by_honesty_rule"]],
        "rows_with_requirement_text_not_found_in_frozen_document": [
            r["id"] for r in rows if not r["requirement_text_found_in_frozen_document"]],
        "reference_verification": {"code_symbols_resolved_with_ast": True, "tests_resolved_with_ast": True,
                                   "verifier_stages_checked_against_verifier_source": True,
                                   "test_count_indexed": len(TEST_INDEX), "verifier_stage_names": sorted(STAGES)},
        "rows": rows,
    }
    OUT.mkdir(exist_ok=True)
    payload = (json.dumps(matrix, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")
    (OUT / "clause-matrix-002-B.json").write_bytes(payload)
    (OUT / "clause-matrix-002-B.json.sha256").write_text(hashlib.sha256(payload).hexdigest() + "\n", encoding="utf-8")

    t = matrix["totals"]
    lines = ["# IR011-S2 Repair 002-B clause matrix", "",
             "Generated by `probes/build-clause-matrix-002b.py` from the Audit 001 181-unit matrix (retained unchanged). "
             "References are resolved with `ast`; the build fails on an explicit reference that does not resolve.", "",
             "## Totals", "", "| Set | Units | CONFORMANT | PARTIALLY_VERIFIED | NONCONFORMANT | UNVERIFIED | DEFERRED |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    for key, label in (("all", "All"), ("set_A", "A matrix identities"), ("set_B", "B unnumbered units"), ("set_C", "C SV-01..SV-23")):
        x = t[key]
        lines.append(f"| {label} | {x['TOTAL']} | {x['CONFORMANT']} | {x['PARTIALLY_VERIFIED']} | {x['NONCONFORMANT']} | "
                     f"{x['UNVERIFIED']} | {x['DEFERRED_TO_AUTHORIZED_LATER_STAGE']} |")
    b = baseline["totals"]["all"]
    lines += ["", f"Audit 001 baseline: {b['CONFORMANT']} CONFORMANT, {b['PARTIALLY_VERIFIED']} PARTIALLY_VERIFIED, "
              f"{b['NONCONFORMANT']} NONCONFORMANT, {b['UNVERIFIED']} UNVERIFIED, {b['DEFERRED_TO_AUTHORIZED_LATER_STAGE']} deferred.",
              "", "## Evidence totals (all 181 units)", ""]
    for k, v in matrix["evidence_totals"]["all"].items():
        lines.append(f"- {k.replace('_', ' ')}: {v}")
    lines += ["", "## Rows that are not CONFORMANT, with reason", "",
              "| ID | Disposition | Findings | Reason / remaining gap |", "|---|---|---|---|"]
    for r in rows:
        if r["disposition"] != "CONFORMANT":
            lines.append(f"| {r['id']} | {r['disposition']} | {', '.join(r['findings']) or '-'} | "
                         f"{(r['remaining_gap'] or r['disposition_reason']).replace('|', '/')[:400]} |")
    lines += ["", "## Dispositions changed from Audit 001", "", "| ID | From | To | Reason |", "|---|---|---|---|"]
    for r in rows:
        if r["disposition_changed"]:
            lines.append(f"| {r['id']} | {r['baseline_disposition']} | {r['disposition']} | "
                         f"{r['disposition_reason'].replace('|', '/')[:300]} |")
    lines += ["", "## All units", "", "| ID | Set | Disposition | Code refs | Tests (assertions) | Verifier stages | Audit probes |",
              "|---|---|---|---:|---:|---:|---:|"]
    for r in rows:
        lines.append(f"| {r['id']} | {r['set']} | {r['disposition']} | {len(r['code_refs'])} | {len(r['test_refs'])} | "
                     f"{len(r['independent_evidence']['verifier_stages'])} | {len(r['independent_evidence']['audit_001_probes'])} |")
    (OUT / "clause-matrix-002-B.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"totals": t["all"], "evidence": matrix["evidence_totals"]["all"],
                      "changed": matrix["dispositions_changed"], "downgraded": matrix["downgraded_by_honesty_rule"],
                      "text_not_found": matrix["rows_with_requirement_text_not_found_in_frozen_document"]}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
