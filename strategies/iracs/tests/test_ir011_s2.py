"""Registered S2 synthetic conformance suite. All inputs are invented."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal
from decimal import ROUND_CEILING
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import random
import subprocess
import sys

import unittest
import tempfile

from iracs.seqdecision_config import load_engine_config
from iracs.seqdecision_engine import make_synthetic_receipt, run_synthetic, structural_preflight
from iracs.seqdecision_evaluation import (
    DateResult, classify_outcome, date_level_metrics, evaluate_comparison,
    join_outcomes, seal_decisions, verdict_from_intervals,
)
from iracs.seqdecision_inputs import (
    DATA_MISSING_OR_CLOSED, GEOMETRY_UNPRICEABLE, NO_SUPPORT_NEIGHBOURS,
    NO_SUPPORT_POOL, PREDICTION_UNKNOWN, NeighborIdentity, adapt_clock_state,
)
from iracs.seqdecision_policy import (
    CLOCKS, VARIANTS, VARIANT_BY_ID, conflict_tiebreak, evolution_attribution,
    evolution_descriptor, evaluate_variant, gate_admissible, required_passes,
)
from iracs.seqdecision_protocol import (
    canonical_json_bytes, compute_protocol_core_hash, load_and_validate_registration,
    validate_synthetic_receipt,
)
from iracs.seqdecision_resampler import (
    draw_indices, interval_from_all_draws, order_statistic_rank,
    sampled_block_start, stream_identity,
)
from ir011_synthetic_helpers import CALENDAR, PATHS, build_day, ready_day, safe_outcomes


ROOT = Path(__file__).resolve().parents[3]
CORE = "0f48fa7a496667fcf26f04c3e6a4328f3d8bb9d137ffea77e10f104f20818967"


def _state(day, clock="10:00", side="PCS", predictor="R0", *, n=30, j=30,
           m=None, q=Decimal("1"), isd=Decimal("20"), spot=Decimal("5000"),
           paths=None, geo="VALID", session=True, status="ESTIMATED", complete=True):
    from iracs.seqdecision_inputs import ClockState
    m = m if m is not None else {h: n for h in (15, 30, 60, 120)}
    quantiles = {(90, 15): q, (80, 30): q, (90, 60): q, (90, 120): q}
    return ClockState(day, clock, side, predictor, session, geo, spot, isd,
                      status, None, True, n, j, m, quantiles,
                      tuple(paths if paths is not None else [NeighborIdentity(*x) for x in PATHS[:n]]), complete)


def _admit(day, clock, side, model, ok=True):
    return {"n": 30 if ok else 30, "J": 30 if ok else 0,
            "marginalPassingCounts": {h: (30 if ok else 0) for h in (15, 30, 60, 120)},
            "quantilesBp": {"H15":{"P90":"1"},"H30":{"P80":"1"},
                            "H60":{"P90":"1"},"H120":{"P90":"1"}},
            "normalizedEstimateStatus": "ESTIMATED",
            "selectedNeighborIdentity": [
                {"date": d, "clock": c, "inputDigest": digest} for d, c, digest in PATHS
            ], "causalAvailable": True}


def _interval(lo, hi):
    return {"status": "DEFINED", "interval": (Fraction(lo), Fraction(hi)), "draw_count": 10_000}


def _interval_set(a_sey=(1, 1), a_uey=(0, 0), f_sey=(1, 1), f_uey=(0, 0)):
    return {"sey_adverse": _interval(*a_sey), "uey_adverse": _interval(*a_uey),
            "sey_favourable": _interval(*f_sey), "uey_favourable": _interval(*f_uey)}


class TestIR011S2(unittest.TestCase):
    def test_sv17_registered_identity_recomputes_without_core_mutation(self):
        registration = load_and_validate_registration(ROOT)
        core_hash, _ = compute_protocol_core_hash(ROOT)
        assert core_hash == CORE == registration["protocol_core_hash"]
        config = load_engine_config(ROOT)
        assert config["protocol_core_hash"] == CORE
        assert len(VARIANTS) == 26


    def test_sv17_receipt_scope_rejects_unauthorized_or_historical_scoring(self):
        registration = load_and_validate_registration(ROOT)
        receipt = make_synthetic_receipt(registration)
        validate_synthetic_receipt(receipt, registration)
        for key, bad in (("owner_authorized", False), ("historical_access", True),
                         ("scoring_tier", "HISTORICAL"), ("data_tier", "HISTORICAL")):
            changed = dict(receipt, **{key: bad})
            with self.assertRaises(PermissionError):
                validate_synthetic_receipt(changed, registration)


    def test_sv04_exact_gate_boundaries_for_all_gates_and_sample_sizes(self):
        day = CALENDAR[0]
        for n in (30, 31, 60, 61, 90):
            for gate in ("AD1", "AD2", "NS1", "NS2"):
                for h in (15, 30, 60, 120):
                    p = 90 if gate == "AD2" and h == 30 else (80 if h == 30 else 90)
                    threshold = required_passes(p, n)
                    independent = int((Decimal(p) * Decimal(n + 1) / Decimal(100))
                                     .to_integral_value(rounding=ROUND_CEILING))
                    assert threshold == independent
                    for m_value, expected in ((threshold - 1, False), (threshold, True),
                                              (min(n, threshold + 1), True)):
                        counts = {hh: n for hh in (15, 30, 60, 120)}
                        counts[h] = m_value
                        j = n if gate not in ("NS1", "NS2") else (
                            (8*n+9)//10 if gate == "NS1" else (9*n+9)//10)
                        assert gate_admissible(_state(day, n=n, j=j, m=counts), gate) is expected
                if gate in ("NS1", "NS2"):
                    j0 = (8*n+9)//10 if gate == "NS1" else (9*n+9)//10
                    assert not gate_admissible(_state(day, n=n, j=j0-1), gate)
                    assert gate_admissible(_state(day, n=n, j=j0), gate)


    def test_sv11_taxonomy_priority_and_adapter_exact_decimal_full_paths(self):
        geometry = {"state": "UNPRICEABLE", "spot": "5000", "ISD": "20", "session_valid": False}
        prediction = {"status": "NO_SUPPORT_POOL"}
        state = adapt_clock_state(day=CALENDAR[0], clock="10:00", side="PCS", predictor="R0",
                                  geometry=geometry, prediction=prediction)
        assert state.taxonomy_state == DATA_MISSING_OR_CLOSED
        geometry["session_valid"] = True
        state = adapt_clock_state(day=CALENDAR[0], clock="10:00", side="PCS", predictor="R0",
                                  geometry=geometry, prediction=prediction)
        assert state.taxonomy_state == GEOMETRY_UNPRICEABLE
        for status, expected in (("NO_SUPPORT_POOL", NO_SUPPORT_POOL),
                                 ("NO_SUPPORT_NEIGHBOURS", NO_SUPPORT_NEIGHBOURS),
                                 ("MISSING", PREDICTION_UNKNOWN)):
            s = adapt_clock_state(day=CALENDAR[0], clock="10:00", side="PCS", predictor="R0",
                                  geometry={"state": "VALID", "spot": "5000", "ISD": "20"},
                                  prediction={"status": status})
            assert s.taxonomy_state == expected
        record = _admit(*[CALENDAR[0], "10:00", "PCS", "R0"])
        adapted = adapt_clock_state(day=CALENDAR[0], clock="10:00", side="PCS", predictor="R0",
                                    geometry={"state": "VALID", "spot": "5000.00", "ISD": "20.0"},
                                    prediction=record)
        assert adapted.quantiles_complete and len(adapted.selected_neighbors) == 30
        assert adapted.isdbp == Decimal("40.00")
        first = record["selectedNeighborIdentity"][0]
        bad = dict(record, selectedNeighborIdentity=record["selectedNeighborIdentity"]+
                   [dict(first, inputDigest="f"*64)])
        with self.assertRaises(ValueError):
            adapt_clock_state(day=CALENDAR[0], clock="10:00", side="PCS", predictor="R0",
                              geometry={"state": "VALID", "spot": "5000", "ISD": "20"}, prediction=bad)


    def test_sv03_side_independence_and_sv05_first_admissible(self):
        day = ready_day(day_index=0)
        variant = VARIANT_BY_ID["V03"]
        before = evaluate_variant(variant, day)
        states = dict(day.states)
        for key in list(states):
            if key[1] == "CCS":
                states[key] = replace(states[key], n=None, joint_pass_count=None,
                                      marginal_pass_counts={}, estimate_status="MISSING")
        after = evaluate_variant(variant, replace(day, states=states))
        assert (before.clock, before.side) == (after.clock, after.side)
        assert before.clock == CLOCKS[0]


    def test_sv01_causal_truncation_p1_to_p4_and_c1_c2(self):
        for variant_id in ("V01", "V02", "V03", "V15", "V17", "V18", "V21", "V23", "V25"):
            original = ready_day(day_index=1)
            baseline = evaluate_variant(variant_id, original)
            assert baseline.action == "ENTER"
            stop = baseline.clock or "11:00"
            poisoned = dict(original.states)
            for key, value in list(poisoned.items()):
                if key[0] > stop:
                    poisoned[key] = replace(value, estimate_status="MISSING", n=None,
                                             joint_pass_count=None, marginal_pass_counts={},
                                             geometry_state="POISON")
            truncated = evaluate_variant(variant_id, replace(original, states=poisoned))
            assert (truncated.action, truncated.clock, truncated.side) == (baseline.action, baseline.clock, baseline.side)

    def test_repair_p4_future_quantile_truncation_and_clock_wait(self):
        for variant_id in ("V21", "V23"):
            day = ready_day(day_index=4)
            baseline = evaluate_variant(variant_id, day)
            self.assertEqual(baseline.action, "ENTER")
            poisoned = dict(day.states)
            for key, state in list(poisoned.items()):
                if key[0] > baseline.clock:
                    poisoned[key] = replace(state, quantiles_complete=False, quantiles_bp={})
            truncated = evaluate_variant(variant_id, replace(day, states=poisoned))
            self.assertEqual((truncated.action, truncated.clock, truncated.side),
                             (baseline.action, baseline.clock, baseline.side))

            current_missing = dict(day.states)
            for key, state in list(current_missing.items()):
                if key[0] == CLOCKS[1] and key[1] == "PCS" and key[2] == "R0":
                    current_missing[key] = replace(state, quantiles_complete=False, quantiles_bp={})
            waited = evaluate_variant(variant_id, replace(day, states=current_missing))
            self.assertTrue(waited.clock is None or waited.clock > CLOCKS[1])
            self.assertIn("EXACT_QUANTILE_UNAVAILABLE",
                          {row.get("reason") for row in waited.trace} |
                          {row.get("reason") for row in waited.evolution})

        incapable = replace(ready_day(day_index=4),
                            exact_quantile_capability={"R0":False,"REF":True,"RALL":True})
        self.assertEqual(evaluate_variant("V21", incapable).action, "NOT_EVALUABLE")
        self.assertEqual(evaluate_variant("V03", incapable).action, "ENTER")

    def test_repair_structural_not_evaluable_propagates_to_comparison(self):
        from iracs.seqdecision_evaluation import Comparison
        dates=tuple(f"2026-04-{i+1:02d}" for i in range(5))
        a=tuple(DateResult(d,"V21","NOT_EVALUABLE",None,None,"NOT_ENTERED",None,
                           "EXACT_QUANTILE_UNAVAILABLE") for d in dates)
        b=tuple(DateResult(d,"V03","NO_TRADE",None,None,"NOT_ENTERED",None) for d in dates)
        sid=stream_identity(CORE,"SYNTHETIC","PCMP4","FULL",dates,5,10_000)[0]
        result=evaluate_comparison(Comparison("PCMP4","V21","V03","F",True),
            {"V21":a,"V03":b},dates,CORE,{"R0":{}},n_draws=10_000,expected_stream_id=sid)
        self.assertEqual(result["status"],"NOT_EVALUABLE")
        self.assertEqual(result["verdict"],"NOT_EVALUABLE")
        self.assertEqual(result["draw_count"],0)

    def test_repair_point_estimates_use_registered_pair_roles(self):
        from iracs.seqdecision_evaluation import _paired_draw_values, _point_delta
        dates=tuple(f"2026-05-{i+1:02d}" for i in range(6))
        labels_a=("UNKNOWN","UNKNOWN","SAFE","UNSAFE","SAFE","NOT_ENTERED")
        labels_b=("UNKNOWN","SAFE","UNKNOWN","UNSAFE","NOT_ENTERED","SAFE")
        def rows(variant, labels, side):
            return tuple(DateResult(d,variant,"NO_TRADE" if label=="NOT_ENTERED" else "ENTER",
                None if label=="NOT_ENTERED" else "10:00",None if label=="NOT_ENTERED" else side,
                label,None if label=="NOT_ENTERED" else "20") for d,label in zip(dates,labels))
        a,b=rows("V03",labels_a,"PCS"),rows("V01",labels_b,"CCS")
        indexes=tuple(range(len(dates)))
        mask=tuple(True for _ in dates)
        paired=_paired_draw_values(a,b,indexes,mask)
        for treatment in ("ADVERSE","FAVOURABLE"):
            suffix=treatment.lower()
            for metric in ("sey","uey"):
                def independent_value(label, role):
                    if label=="NOT_ENTERED": return 0
                    if label=="SAFE": return int(metric=="sey")
                    if label=="UNSAFE": return int(metric=="uey")
                    safe=(treatment=="ADVERSE" and role=="B") or (treatment=="FAVOURABLE" and role=="A")
                    return int((metric=="sey") == safe)
                expected=Fraction(sum(independent_value(x,"A") for x in labels_a)-
                                  sum(independent_value(x,"B") for x in labels_b),len(dates))
                point=_point_delta(a,b,mask,metric,treatment)
                self.assertEqual(point,expected)
                self.assertEqual(paired[f"{metric}_{suffix}"],expected)

    def test_repair_support_decomposition_is_outcome_free_and_p1_uses_fixed_clock(self):
        from iracs.seqdecision_engine import _availability_decomposition, _support_mask
        from iracs.seqdecision_evaluation import PRIMARY_COMPARISONS
        from iracs.seqdecision_policy import DayInput
        days=[]
        for index in range(3):
            base=ready_day(day_index=index)
            states=dict(base.states)
            if index==1:
                for key,state in list(states.items()):
                    if key[2]=="R0":
                        states[key]=replace(state,causal_available=False)
            if index==2:
                for side in ("PCS","CCS"):
                    for model in ("R0","REF","RALL"):
                        key=("10:00",side,model)
                        states[key]=replace(states[key],geometry_state="INVALID")
            days.append(DayInput(base.day,base.calendar,states))
        cmp=next(c for c in PRIMARY_COMPARISONS if c.id=="PCMP5")
        self.assertEqual(_support_mask(cmp,tuple(days),"B"),(True,True,False))
        rows_a=(DateResult(CALENDAR[0],"V03","ENTER","10:00","PCS","SAFE","20"),
                DateResult(CALENDAR[1],"V03","NO_TRADE",None,None,"NOT_ENTERED",None),
                DateResult(CALENDAR[2],"V03","ENTER","10:00","PCS","UNSAFE","20"))
        rows_b=(DateResult(CALENDAR[0],"V01","ENTER","10:00","PCS","SAFE","20"),
                DateResult(CALENDAR[1],"V01","ENTER","10:00","PCS","SAFE","20"),
                DateResult(CALENDAR[2],"V01","NO_TRADE",None,None,"NOT_ENTERED",None))
        out=_availability_decomposition(cmp,tuple(days),{"V03":rows_a,"V01":rows_b})
        self.assertTrue(all(group["outcome_free_mask"] for group in out.values()))
        self.assertEqual(out["A_UNSUPPORTED"]["count"],1)
        self.assertEqual(out["A_UNSUPPORTED"]["share"],"1/3")
        self.assertEqual(out["COMMON_SUPPORT"]["policy_metrics"]["V03"]["coverage"],"1/1")
        self.assertEqual(out["COMMON_SUPPORT"]["policy_metrics"]["V03"]["sey"],"1/1")


    def test_sv02_one_entry_and_sv07_persistence_restart(self):
        random.seed(113)
        for idx in range(len(CALENDAR)):
            day = ready_day(day_index=idx)
            for variant in VARIANTS:
                decision = evaluate_variant(variant, day)
                assert decision.action in {"ENTER", "NO_TRADE", "NOT_EVALUABLE"}
                assert decision.action != "ENTER" or (decision.clock in CLOCKS and decision.side in {"PCS", "CCS"})
        day = ready_day(day_index=0)
        states = dict(day.states)
        states[(CLOCKS[1], "PCS", "R0")] = replace(states[(CLOCKS[1], "PCS", "R0")],
            marginal_pass_counts={h: 0 for h in (15,30,60,120)}, joint_pass_count=0)
        for key in list(states):
            if key[1] == "CCS":
                states[key] = replace(states[key], marginal_pass_counts={h: 0 for h in (15,30,60,120)},
                                      joint_pass_count=0)
        d = evaluate_variant("V17", replace(day, states=states))
        assert d.clock == CLOCKS[3]
        assert evaluate_variant("V18", day).clock == CLOCKS[2]
        recovery_states = dict(day.states)
        recovery_states[(CLOCKS[0],"CCS","R0")] = replace(
            recovery_states[(CLOCKS[0],"CCS","R0")],
            marginal_pass_counts={h:30 for h in (15,30,60,120)}, joint_pass_count=30)
        for clock in CLOCKS[1:3]:
            for side in ("PCS", "CCS"):
                recovery_states[(clock,side,"R0")] = replace(
                    recovery_states[(clock,side,"R0")],
                    marginal_pass_counts={h:0 for h in (15,30,60,120)}, joint_pass_count=0)
        recovery = evaluate_variant("V03", replace(day, states=recovery_states))
        assert recovery.clock == CLOCKS[3] and recovery.side == "PCS"
        assert any(row["recovery"] for row in recovery.trace)


    def test_sv06_conflict_c1_waits_c2_digest_and_p1_one_side(self):
        day = build_day(day_index=2, admissions={
            (clock, side, model): (clock == CLOCKS[0] or (clock == CLOCKS[1] and side == "PCS"))
            for clock in CLOCKS for side in ("PCS", "CCS") for model in ("R0", "REF", "RALL")
        })
        c1 = evaluate_variant("V03", day)
        c2 = evaluate_variant("V15", day)
        assert c1.clock == CLOCKS[1] and c2.clock == CLOCKS[0]
        assert c1.conflict_waits == 1
        assert c2.side == conflict_tiebreak(day.day, CLOCKS[0])
        assert conflict_tiebreak("2026-01-03", "10:00") in {"PCS", "CCS"}
        states = dict(day.states)
        for key in list(states):
            if key[0] == "10:00" and key[1] == "CCS":
                states[key] = replace(states[key], geometry_state="INVALID")
        assert evaluate_variant("V01", replace(day, states=states)).side == "PCS"


    def test_sv08_evolution_zero_equal_sign_tables_and_geometry_change(self):
        for sq in (-1, 0, 1):
            for sg in (-1, 0, 1):
                label = evolution_attribution(sq, sg)
                assert label in {"NONE", "FORECAST", "GEOMETRY", "ALIGNED", "OFFSETTING"}
                expected = ("NONE" if sq == sg == 0 else "FORECAST" if sg == 0 else
                            "GEOMETRY" if sq == 0 else "ALIGNED" if sq == -sg else "OFFSETTING")
                assert label == expected
        assert evolution_attribution(0, 0) == "NONE"
        assert evolution_attribution(-1, 1) == "ALIGNED"
        day = CALENDAR[0]
        prev = _state(day, q=Decimal("0"), isd=Decimal("20"))
        cur0 = _state(day, "10:05", q=Decimal("0"), isd=Decimal("20"))
        curpos = replace(cur0, quantiles_bp={(90,15):Decimal("1"),(80,30):Decimal("1"),
                                              (90,60):Decimal("1"),(90,120):Decimal("1")})
        assert evolution_descriptor(cur0, prev, "U")["admissible"]
        assert not evolution_descriptor(curpos, prev, "U")["admissible"]
        prevzero = replace(prev, quantiles_bp={(90,15):Decimal("0"),(80,30):Decimal("0"),
                                              (90,60):Decimal("0"),(90,120):Decimal("0")})
        assert not evolution_descriptor(curpos, prevzero, "U")["admissible"]
        geometry_step = replace(prev, isd=Decimal("30"))
        ratio_change = replace(cur0, isd=Decimal("20"))
        assert evolution_descriptor(ratio_change, geometry_step, "A")["horizons"][15]["sG"] != 0
        changed_n = replace(cur0, n=31)
        assert evolution_descriptor(changed_n, prev, "N")["pathChangeClass"] == "SAMPLE_SIZE"


    def test_sv09_evolution_unavailable_is_p4_local(self):
        day = ready_day(day_index=3)
        assert evaluate_variant("V21", day).clock != CLOCKS[0]
        assert evaluate_variant("V03", day).clock == CLOCKS[0]
        assert evaluate_variant("V17", day).clock == CLOCKS[1]
        states = dict(day.states)
        for model in ("R0",):
            states.pop((CLOCKS[0], "PCS", model))
        missing = evaluate_variant("V21", replace(day, states=states))
        assert missing.action in {"ENTER", "NO_TRADE"}
        unavailable = {e["clock"] for e in missing.evolution
                       if e.get("reason") == "EVOLUTION_UNAVAILABLE"}
        assert CLOCKS[0] in unavailable and CLOCKS[1] in unavailable


    def test_sv10_full_path_identity_attribution_and_digest_conflict(self):
        day = CALENDAR[0]
        prev_paths = [NeighborIdentity("2030-01-01", "09:00", "a"*64),
                      NeighborIdentity("2030-01-02", "09:05", "b"*64)]
        same_date_other_clock = [NeighborIdentity("2030-01-01", "09:05", "c"*64),
                                 NeighborIdentity("2030-01-02", "09:10", "d"*64)]
        prev = _state(day, paths=prev_paths, n=2)
        cur = _state(day, "10:05", paths=same_date_other_clock, n=2)
        desc = evolution_descriptor(cur, prev, "N")
        assert desc["pathChangeClass"] == "DISJOINT" and desc["continuity"] == "0/1"
        partial = replace(cur, selected_neighbors=(prev_paths[0], same_date_other_clock[1]))
        assert evolution_descriptor(partial, prev, "N")["pathChangeClass"] == "PARTIAL_OVERLAP"
        same = replace(cur, selected_neighbors=tuple(prev_paths))
        assert evolution_descriptor(same, prev, "N")["pathChangeClass"] == "SAME_PATHS"
        conflict = replace(cur, selected_neighbors=(NeighborIdentity("2030-01-01", "09:00", "f"*64),
                                                    prev_paths[1]))
        with self.assertRaisesRegex(ValueError, "conflicting inputDigest"):
            evolution_descriptor(conflict, prev, "N")


    def test_sv12_outcome_truth_table_exact_decimal_unknown_and_equality(self):
        assert classify_outcome("20", {15:{"status":"COMPLETE","mae":"8.01"}}) == "UNSAFE"
        assert classify_outcome("20", {h:{"status":"COMPLETE","observedMae":str(v)}
                                        for h,v in ((15,8),(30,10),(60,16),(120,20))}) == "SAFE"
        assert classify_outcome("20", {15:{"status":"MISSING","mae":"9"}}) == "UNSAFE"
        assert classify_outcome("20", {15:{"status":"COMPLETE","mae":"8"}}) == "UNKNOWN"
        assert classify_outcome("20", None) == "UNKNOWN"
        with self.assertRaises(TypeError):
            classify_outcome(20.0, {})
        with self.assertRaises(TypeError):
            classify_outcome("20", {15:{"status":"COMPLETE","mae":8.0}})


    def test_sv13_estimand_bounds_identities_and_no_entry_conditional(self):
        rows = (DateResult("d1","V03","ENTER","10:00","PCS","SAFE","20"),
                DateResult("d2","V03","ENTER","10:00","PCS","UNSAFE","20"),
                DateResult("d3","V03","ENTER","10:00","PCS","UNKNOWN","20"),
                DateResult("d4","V03","NO_TRADE",None,None,"NOT_ENTERED",None))
        adverse = date_level_metrics(rows, "ADVERSE")
        favourable = date_level_metrics(rows, "FAVOURABLE")
        assert adverse["coverage"] == adverse["sey"] + adverse["uey"] + adverse["unknown_yield"]
        assert adverse["sey_bounds"] == (Fraction(1,4), Fraction(1,2))
        assert favourable["uey_bounds"] == (Fraction(1,4), Fraction(1,2))
        empty = date_level_metrics((rows[-1],))
        assert empty["conditional_breach"] is None and empty["conditional_bounds"] is None


    def test_sv14_sv21_verdict_boundaries_registered_type_and_nonoverlap(self):
        type_i_pass = _interval_set(a_sey=(Fraction(3,100),Fraction(4,100)),
                                    a_uey=(0,Fraction(1,100)))
        assert verdict_from_intervals("I", type_i_pass)["verdict"] == "PASS"
        type_f_pass = _interval_set(a_sey=(Fraction(-3,100),0),
                                    a_uey=(Fraction(-4,100),Fraction(-2,100)),
                                    f_sey=(Fraction(-3,100),0),
                                    f_uey=(Fraction(-4,100),Fraction(-2,100)))
        assert verdict_from_intervals("F", type_f_pass)["verdict"] == "PASS"
        assert verdict_from_intervals("I", _interval_set(a_sey=(Fraction(2,100),)*2))["verdict"] == "INCONCLUSIVE"
        type_f_equal = _interval_set(a_sey=(Fraction(-3,100),0),
            a_uey=(Fraction(-2,100),)*2, f_sey=(Fraction(-3,100),0),
            f_uey=(Fraction(-2,100),)*2)
        assert verdict_from_intervals("F", type_f_equal)["verdict"] == "PASS"
        bad = dict(type_i_pass)
        bad["sey_favourable"] = _interval(Fraction(-1), Fraction(-1))
        with self.assertRaises(RuntimeError):
            verdict_from_intervals("I", bad)
        with self.assertRaises(ValueError):
            verdict_from_intervals("X", type_i_pass)
        assert {x.kind for x in __import__("iracs.seqdecision_evaluation", fromlist=["PRIMARY_COMPARISONS"]).PRIMARY_COMPARISONS} == {"I", "F"}

    def test_registered_support_floor_and_guard_reasons(self):
        from iracs.seqdecision_evaluation import Comparison, _floor_failures
        dates=tuple(f"2026-03-{i+1:02d}" for i in range(20))
        guards={"R0":{f"{s}:H{h}":"ADEQUATE" for s in ("PCS","CCS") for h in (15,30,60,120)}}
        a=tuple(DateResult(d,"V03","ENTER","10:00","PCS",
            "UNSAFE" if i < 10 else "SAFE","20") for i,d in enumerate(dates))
        b=tuple(DateResult(d,"V04","ENTER","10:05","PCS",
            "SAFE" if i < 10 else "UNSAFE","20") for i,d in enumerate(dates))
        cmp=Comparison("SYN-FLOORS","V03","V04","F",True)
        assert _floor_failures(cmp,a,b,guards)==[]
        same_decisions=tuple(replace(row,clock="10:00") for row in b)
        assert "INSUFFICIENT_SUPPORT" in _floor_failures(cmp,a,same_decisions,guards)
        no_safe=tuple(replace(row,outcome="UNSAFE") for row in a)
        assert "INSUFFICIENT_SUPPORT" in _floor_failures(cmp,no_safe,b,guards)
        too_unknown=tuple(replace(row,outcome="UNKNOWN") if i<3 else row for i,row in enumerate(a))
        assert "UNKNOWN_OUTCOME_SENSITIVITY" in _floor_failures(cmp,too_unknown,b,guards)
        assert "GUARD" in _floor_failures(cmp,a,b,{"R0":{}})


    def test_sv15_sv16_all_draws_rejection_adversarial_and_ranks(self):
        sid = bytes.fromhex("12"*32)
        values = iter([b"\xff"*8, (4).to_bytes(8,"big")])
        assert sampled_block_start(sid, 0, 0, 9, 5, lambda _m: next(values)) == 5
        with self.assertRaisesRegex(RuntimeError, "64 attempts"):
            sampled_block_start(sid, 0, 0, 9, 5, lambda _m: b"\xff"*8)
        # With M=5, a deterministic sweep of every accepted residue maps each
        # candidate exactly once onto the five legal starts.
        starts = [sampled_block_start(sid, i, 0, 9, 5,
                  lambda _m, value=i: value.to_bytes(8,"big")) for i in range(5)]
        assert starts == [1,2,3,4,5]
        assert order_statistic_rank(1,100) == 101
        assert 10_001-order_statistic_rank(1,100) == 9900
        assert order_statistic_rank(1,200) == 51
        assert 10_001-order_statistic_rank(1,200) == 9950
        assert order_statistic_rank(1,40) == 251
        assert 10_001-order_statistic_rank(1,40) == 9750
        full = interval_from_all_draws([Fraction(1)]*10_000,101,9900)
        assert full["status"] == "DEFINED" and full["draw_count"] == 10_000
        undefined = interval_from_all_draws([Fraction(1)]*9999+[None],101,9900)
        assert undefined["status"] == "UNDEFINED" and undefined["draw_count"] == 10_000
        bad = _interval_set()
        bad["sey_adverse"] = undefined
        assert verdict_from_intervals("I", bad)["reason"] == "DEGENERATE"


    def test_sv15_independent_reference_resampler_parity(self):
        for n,b in [(12,5),(17,5),(20,10)]:
            sid="ab"*32
            request={"stream_id":sid,"n":n,"block":b,"draws":10_000}
            reference=Path(__file__).with_name("reference_jdmb.py")
            proc=subprocess.run([sys.executable,str(reference)],input=json.dumps(request),text=True,
                                capture_output=True,check=True)
            independent=json.loads(proc.stdout)
            local=draw_indices(n,b,sid,10_000)
            expected=tuple(tuple(row) for row in independent["indices"])
            assert local == expected
            assert len(independent["starts"]) == len(local) == 10_000
        request={"stream_id":"ab"*32,"n":9,"block":5,"draws":10_000,
                 "adversarial_candidates":[2**64-1,4]}
        proc=subprocess.run([sys.executable,str(reference)],input=json.dumps(request),text=True,
                            capture_output=True,check=True)
        independent=json.loads(proc.stdout)
        forced=iter([2**64-1,4])
        local=sampled_block_start(bytes.fromhex("ab"*32),0,0,9,5,
                                  lambda _message: next(forced).to_bytes(8,"big"))
        assert independent["adversarial_start"]==local==5


    def test_sv17_hash_layers_stream_bind_protocol_but_not_matrix(self):
        registration=load_and_validate_registration(ROOT)
        base,_=compute_protocol_core_hash(ROOT)
        stream,_=stream_identity(base,"SYNTHETIC","PCMP1","FULL",CALENDAR,5)
        assert len(stream)==64 and base==CORE
        assert canonical_json_bytes({"b":1,"a":2})==b'{"a":2,"b":1}\n'
        from strategies.iracs.tools.generate_ir011_traceability import generate
        matrix_bytes=canonical_json_bytes(generate())
        matrix_path=ROOT/"strategies/iracs/research/IR011-S2-sequential-decision-engine/traceability-matrix.json"
        assert matrix_path.read_bytes()==matrix_bytes
        hierarchy=(ROOT/"strategies/iracs/research/IR011-S1-protocol-preparation/identity-hierarchy.md").read_text(encoding="utf-8")
        assert "registration record is created and committed before implementation" in hierarchy


    def test_sv18_decision_outcome_role_separation_and_preflight_has_no_outcomes(self):
        registration=load_and_validate_registration(ROOT)
        receipt=make_synthetic_receipt(registration,CALENDAR)
        day=ready_day(day_index=0)
        config=load_engine_config(ROOT)
        pre=structural_preflight([ready_day(day_index=i) for i in range(len(CALENDAR))],config,registration,receipt)
        assert pre["status"]=="PASS" and pre["outcome_fields_opened"] is False
        decisions=[evaluate_variant("V03",ready_day(day_index=i)) for i in range(len(CALENDAR))]
        bundle=seal_decisions(CALENDAR,decisions,CORE,receipt["registration_hash"],("V03",))
        rows=join_outcomes(bundle,safe_outcomes(CALENDAR),CORE,receipt["registration_hash"])
        assert len(rows["V03"])==len(CALENDAR)
        with self.assertRaises(PermissionError):
            join_outcomes(dict(bundle,payload_sha256="0"*64),safe_outcomes(CALENDAR),CORE,
                          receipt["registration_hash"])
        policy=Path(__file__).parents[1]/"src/python/iracs/seqdecision_policy.py"
        assert "seqdecision_evaluation" not in policy.read_text(encoding="utf-8")


    def test_sv19_deterministic_decision_seal(self):
        day=ready_day(day_index=0)
        decisions=[evaluate_variant(v,day) for v in VARIANTS]
        reg=load_and_validate_registration(ROOT)
        receipt=make_synthetic_receipt(reg)
        first=seal_decisions(CALENDAR[:1],decisions,CORE,receipt["registration_hash"])
        second=seal_decisions(CALENDAR[:1],reversed(decisions),CORE,receipt["registration_hash"])
        assert first["payload_bytes"]==second["payload_bytes"]
        decisions[0]=replace(decisions[0], evolution=({"horizons":{2:"b",10:"a"}},))
        normalized=seal_decisions(CALENDAR[:1],decisions,CORE,receipt["registration_hash"])
        published=json.loads(normalized["payload_bytes"])
        assert normalized["payload_sha256"] == hashlib.sha256(canonical_json_bytes(published)).hexdigest()
        assert published["records"][0]["evolution"][0]["horizons"] == {"10":"a","2":"b"}


    def test_sv20_structural_preflight_rejects_calendar_grid_mismatch(self):
        registration=load_and_validate_registration(ROOT)
        receipt=make_synthetic_receipt(registration,CALENDAR)
        config=load_engine_config(ROOT)
        day=ready_day(day_index=0)
        assert structural_preflight([ready_day(day_index=i) for i in range(len(CALENDAR))],config,registration,receipt)["scoring_started"] is False
        with self.assertRaises(ValueError):
            structural_preflight([replace(day, calendar=(day.day, "2026-01-01"))],config,registration,receipt)


    def test_sv22_decision_and_outcome_discordance_are_distinct(self):
        dates=tuple(f"2026-02-{i+1:02d}" for i in range(5))
        a=tuple(DateResult(d,"V03","ENTER","10:00","PCS","SAFE","20") for d in dates)
        b=tuple(DateResult(d,"V01","ENTER","11:00","CCS","SAFE","20") for d in dates)
        from iracs.seqdecision_evaluation import Comparison
        sid=stream_identity(CORE,"SYNTHETIC","PCMP5","FULL",dates,5,10_000)[0]
        result=evaluate_comparison(Comparison("PCMP5", "V03","V01","F",True),
            {"V03":a,"V01":b},dates,CORE,{"R0":{},"REF":{},"REF-ALL":{}},
            n_draws=10_000,expected_stream_id=sid)
        assert result["decision_discordant_dates"]==5
        assert result["outcome_discordant_dates"]==0


    def test_sv23_unresolved_guard_never_passes_and_does_not_transfer(self):
        from iracs.seqdecision_evaluation import Comparison, _guard_ok
        guards={"R0":{f"{s}:H{h}":"ADEQUATE" for s in ("PCS","CCS") for h in (15,30,60,120)},
                "REF":{f"{s}:H{h}":"UNRESOLVED" for s in ("PCS","CCS") for h in (15,30,60,120)},
                "REF-ALL":{f"{s}:H{h}":"NOT_RECORDED" for s in ("PCS","CCS") for h in (15,30,60,120)}}
        assert _guard_ok(Comparison("x","V03","V04","F",True),guards)
        assert not _guard_ok(Comparison("x","V03","V07","F",True),guards)
        assert not _guard_ok(Comparison("x","V03","V11","I",True),guards)


    def test_production_format_synthetic_end_to_end_publish_and_separate_verifier(self):
        with tempfile.TemporaryDirectory() as tmp:
            registration=load_and_validate_registration(ROOT)
            receipt=make_synthetic_receipt(registration,CALENDAR)
            config=load_engine_config(ROOT)
            days=[ready_day(day_index=i) for i in range(len(CALENDAR))]
            outcome=safe_outcomes(CALENDAR)
            guards={"R0":{f"{s}:H{h}":"ADEQUATE" for s in ("PCS","CCS") for h in (15,30,60,120)},
                    "REF":{f"{s}:H{h}":"UNRESOLVED" for s in ("PCS","CCS") for h in (15,30,60,120)},
                    "REF-ALL":{f"{s}:H{h}":"NOT_RECORDED" for s in ("PCS","CCS") for h in (15,30,60,120)}}
            result=run_synthetic(days,outcome,config,registration,receipt,guards)
            assert result["data_tier"]=="SYNTHETIC" and result["decision_record_count"]==len(CALENDAR)*26
            assert len(result["primary_comparisons"])==5
            assert len(result["primary_block10_sensitivity"])==5
            assert len(result["secondary_comparisons"])==38
            assert len(result["availability_decomposition"])==5
            assert all(group["outcome_free_mask"]
                       for value in result["availability_decomposition"].values()
                       for group in value.values())
            assert set(result["evolution_diagnostics"])=={"V21","V22","V23","V24","V25"}
            assert result["delay5"]==result["configuration_robustness"]=="NOT_ASSESSABLE"
            evidence_dir=Path(os.environ.get("IR011_S2_EVIDENCE_DIR", tmp))
            evidence_dir.mkdir(parents=True, exist_ok=True)
            out=evidence_dir/"synthetic-result.json"
            out.write_bytes(canonical_json_bytes(result))
            verifier=Path(__file__).with_name("verify_ir011_synthetic_result.py")
            proc=subprocess.run([sys.executable,str(verifier),str(out)],capture_output=True,text=True,check=True)
            verified=json.loads(proc.stdout)
            assert verified["status"]=="PASS" and len(verified["result_sha256"])==64
            assert verified["paired_point_estimates_independently_recomputed"]==48
            (evidence_dir/"independent-verification.json").write_bytes(canonical_json_bytes(verified))

    def test_z_repair_verifier_rejects_seal_point_and_draw_corruption(self):
        evidence_dir=Path(os.environ.get(
            "IR011_S2_EVIDENCE_DIR",
            ROOT/"strategies/iracs/research/IR011-S2-sequential-decision-engine/evidence"))
        evidence=evidence_dir/"synthetic-result.json"
        if not evidence.exists():
            self.skipTest("full synthetic end-to-end result is generated earlier in the suite")
        from strategies.iracs.tests.verify_ir011_synthetic_result import verify_object
        base=json.loads(evidence.read_bytes())
        self.assertEqual(verify_object(base)["status"],"PASS")
        corrupt=json.loads(json.dumps(base))
        corrupt["decision_records"][0]["action"]="CORRUPT"
        with self.assertRaisesRegex(ValueError,"decision seal"):
            verify_object(corrupt)
        corrupt=json.loads(json.dumps(base))
        corrupt["primary_comparisons"]["PCMP1"]["point_estimates"]["dSEY_adverse"]="9/9"
        with self.assertRaisesRegex(ValueError,"paired point estimate"):
            verify_object(corrupt)
        corrupt=json.loads(json.dumps(base))
        corrupt["secondary_comparisons"]["SCMP2"]["draw_count"]=9999
        with self.assertRaisesRegex(ValueError,"draw count"):
            verify_object(corrupt)

    def test_repair002a_r3_structural_not_evaluable_reports_and_quantile_contract(self):
        from iracs.seqdecision_engine import (
            _availability_decomposition, _entry_clock_distribution,
            _standalone_estimand_report,
        )
        from iracs.seqdecision_evaluation import PRIMARY_COMPARISONS
        from iracs.seqdecision_engine import structural_preflight
        dates=CALENDAR
        ne=tuple(DateResult(d,"V21","NOT_EVALUABLE",None,None,"NOT_ENTERED",None,
                            "STRUCTURAL_NOT_EVALUABLE") for d in dates)
        metrics=date_level_metrics(ne)
        self.assertEqual(metrics["status"],"NOT_EVALUABLE")
        self.assertIsNone(metrics["coverage"])
        self.assertEqual(_standalone_estimand_report(ne)["status"],"NOT_EVALUABLE")
        self.assertIsNone(_standalone_estimand_report(ne)["safe_entries"])
        self.assertIsNone(_entry_clock_distribution(ne)["counts"])
        day_inputs=tuple(ready_day(day_index=i) for i in range(len(CALENDAR)))
        decomposition=_availability_decomposition(PRIMARY_COMPARISONS[3],day_inputs,
            {"V21":ne,
             "V03":tuple(DateResult(d,"V03","NO_TRADE",None,None,"NOT_ENTERED",None)
                         for d in CALENDAR)})
        self.assertEqual(decomposition["COMMON_SUPPORT"]["policy_metrics"]["V21"]["status"],
                         "NOT_EVALUABLE")

        registration=load_and_validate_registration(ROOT)
        receipt=make_synthetic_receipt(registration,CALENDAR)
        config=load_engine_config(ROOT)
        first=day_inputs[0]
        states=dict(first.states)
        key=(CLOCKS[2],"PCS","R0")
        states[key]=replace(states[key],quantiles_bp={},quantiles_complete=False,
                            quantile_missing_permitted=True)
        permitted=(replace(first,states=states),*day_inputs[1:])
        self.assertEqual(structural_preflight(permitted,config,registration,receipt)["status"],"PASS")
        bad_states=dict(states)
        bad_states[key]=replace(bad_states[key],quantile_missing_permitted=False)
        with self.assertRaisesRegex(ValueError,"completeness contract"):
            structural_preflight((replace(first,states=bad_states),*day_inputs[1:]),
                                 config,registration,receipt)
        unavailable_days=[]
        for item in day_inputs:
            rows=dict(item.states)
            for key,state in list(rows.items()):
                if key[2]=="R0":
                    rows[key]=replace(state,quantiles_bp={},quantiles_complete=False)
            unavailable_days.append(replace(item,states=rows,
                exact_quantile_capability={"R0":False,"REF":True,"RALL":True}))
        self.assertEqual(structural_preflight(unavailable_days,config,registration,receipt)["status"],"PASS")
        self.assertEqual(evaluate_variant("V21",unavailable_days[0]).action,"NOT_EVALUABLE")
        declared_unavailable=tuple(replace(item,exact_quantile_capability={
            "R0":False,"REF":True,"RALL":True}) for item in day_inputs)
        with self.assertRaisesRegex(ValueError,"conflict with declared structural capability"):
            structural_preflight(declared_unavailable,config,registration,receipt)
        from iracs.seqdecision_inputs import adapt_clock_state
        raw=_admit(CALENDAR[0],CLOCKS[0],"PCS","R0")
        raw["quantilesBp"]={"H15":{"P90":"1"},"H60":{"P90":"1"},"H120":{"P90":"1"}}
        raw["quantileMissingPermitted"]=True
        adapted=adapt_clock_state(day=CALENDAR[0],clock=CLOCKS[0],side="PCS",predictor="R0",
            geometry={"state":"VALID","spot":"5000","ISD":"20"},prediction=raw)
        self.assertTrue(adapted.quantile_missing_permitted)
        raw["quantileMissingPermitted"]="true"
        with self.assertRaisesRegex(ValueError,"must be a boolean"):
            adapt_clock_state(day=CALENDAR[0],clock=CLOCKS[0],side="PCS",predictor="R0",
                geometry={"state":"VALID","spot":"5000","ISD":"20"},prediction=raw)
        raw["quantileMissingPermitted"]=True
        raw["quantilesBp"]["H999"]={"P90":"1"}
        with self.assertRaisesRegex(ValueError,"unregistered quantile horizon"):
            adapt_clock_state(day=CALENDAR[0],clock=CLOCKS[0],side="PCS",predictor="R0",
                geometry={"state":"VALID","spot":"5000","ISD":"20"},prediction=raw)

    def test_repair002a_r4_exact_rational_counterexamples(self):
        prev=_state(CALENDAR[0],q=Decimal("1"),isd=Decimal("1"),spot=Decimal("3"))
        cur=replace(_state(CALENDAR[0],"10:05",q=Decimal("1.00000000000000000000000000001"),
                           isd=Decimal("1"),spot=Decimal("3")),
                    quantiles_bp={(90,15):Decimal("1.00000000000000000000000000001"),
                                  (80,30):Decimal("1.00000000000000000000000000001"),
                                  (90,60):Decimal("1.00000000000000000000000000001"),
                                  (90,120):Decimal("1.00000000000000000000000000001")})
        self.assertFalse(evolution_descriptor(cur,prev,"A")["admissible"])
        geom_cur=replace(cur,quantiles_bp=prev.quantiles_bp,
                         isd=Decimal("1.0000000000000000000000000000001"))
        geom=evolution_descriptor(geom_cur,prev,"U")
        self.assertEqual(geom["horizons"][15]["sG"],1)
        self.assertEqual(classify_outcome("1.000000000000000000000000000001",
            {15:{"status":"COMPLETE","mae":"0.400000000000000000000000000001"}}),"UNSAFE")

    def test_repair002a_r5_all_descriptors_and_base_gate_recovery(self):
        day=ready_day(day_index=0)
        decision=evaluate_variant("V21",day)
        diagnostics=decision.evolution
        self.assertEqual({row["diagnostic_kind"] for row in diagnostics},{"U","A","N"})
        for row in diagnostics:
            if row["diagnostic_kind"]=="U" and row["status"]=="AVAILABLE":
                self.assertEqual(set(row["horizons"]),{15,30,60,120})
            if row["diagnostic_kind"]=="N" and row["status"]=="AVAILABLE":
                self.assertTrue(row["pathIdentitiesCurrent"])

        conflict_day=build_day(CALENDAR,0,admissions={
            (clock,side,model):True for clock in CLOCKS for side in ("PCS","CCS")
            for model in ("R0","REF","RALL")})
        def sequence(gate_gap):
            states=dict(conflict_day.states)
            for index, q in ((0,"1"),(1,"1"),(2,"2"),(3,"1")):
                for side in ("PCS","CCS"):
                    key=(CLOCKS[index],side,"R0")
                    state=states[key]
                    quantiles={(90,15):Decimal(q),(80,30):Decimal(q),
                               (90,60):Decimal(q),(90,120):Decimal(q)}
                    changes={"quantiles_bp":quantiles,"quantiles_complete":True}
                    if gate_gap and index==2:
                        changes.update({"marginal_pass_counts":{15:0,30:0,60:0,120:0},
                                        "joint_pass_count":0})
                    states[key]=replace(state,**changes)
            return evaluate_variant("V21",replace(conflict_day,states=states))
        no_gate_gap=sequence(False)
        recovery_row=next(row for row in no_gate_gap.trace if row["clock"]==CLOCKS[3] and row["side"]=="PCS")
        self.assertFalse(recovery_row["recovery"])
        with_gate_gap=sequence(True)
        recovery_row=next(row for row in with_gate_gap.trace if row["clock"]==CLOCKS[3] and row["side"]=="PCS")
        self.assertTrue(recovery_row["recovery"])

    def test_repair002a_r6_guard_configuration_is_frozen(self):
        from iracs.seqdecision_config import validate_engine_config
        from iracs.seqdecision_evaluation import Comparison, _guard_ok
        config=load_engine_config(ROOT)
        weakened=dict(config)
        weakened["guard_status_required"]="UNRESOLVED"
        with self.assertRaisesRegex(ValueError,"exactly ADEQUATE"):
            validate_engine_config(weakened,load_and_validate_registration(ROOT))
        with self.assertRaisesRegex(ValueError,"exactly ADEQUATE"):
            _guard_ok(Comparison("PCMP5","V03","V01","F",True),{},"UNRESOLVED")

    def test_repair002a_r7_stream_lf_identity_and_fail_closed_registry(self):
        from hashlib import sha256
        from iracs.seqdecision_evaluation import Comparison
        from iracs.seqdecision_engine import structural_preflight
        from iracs.seqdecision_resampler import calendar_hash, stream_identity
        import json as json_module
        payload={"family":"IRACS-SEQDECISION-0.1","protocol_core_hash":CORE,
                 "tier":"SYNTHETIC","comparison_id":"PCMP5","population_id":"FULL",
                 "calendar_hash":calendar_hash(CALENDAR),"block_length":5,
                 "n_draws":10000,"method_id":"IRACS-JDMB-1"}
        expected_bytes=(json_module.dumps(payload,sort_keys=True,separators=(",",":"),
                            ensure_ascii=False)+"\n").encode("utf-8")
        sid,_=stream_identity(CORE,"SYNTHETIC","PCMP5","FULL",CALENDAR,5,10000)
        self.assertEqual(sid,sha256(expected_bytes).hexdigest())
        registration=load_and_validate_registration(ROOT)
        receipt=make_synthetic_receipt(registration,CALENDAR)
        receipt["stream_registry"]["PCMP5|FULL|5|10000"]="0"*64
        with self.assertRaisesRegex(ValueError,"stream registry"):
            structural_preflight([ready_day(day_index=i) for i in range(len(CALENDAR))],
                                 load_engine_config(ROOT),registration,receipt)
        rows=tuple(DateResult(d,"V03","NO_TRADE",None,None,"NOT_ENTERED",None) for d in CALENDAR[:5])
        p1=tuple(DateResult(d,"V01","NO_TRADE",None,None,"NOT_ENTERED",None) for d in CALENDAR[:5])
        with self.assertRaisesRegex(ValueError,"does not match registered"):
            evaluate_comparison(Comparison("PCMP5","V03","V01","F",True),
                {"V03":rows,"V01":p1},CALENDAR[:5],CORE,{},expected_stream_id="0"*64)

    def test_repair002a_r8_side_comparison_reuses_registered_source_draws(self):
        from iracs.seqdecision_evaluation import Comparison, _paired_draw_values
        from iracs.seqdecision_resampler import draw_indices
        dates=CALENDAR[:5]
        a=tuple(DateResult(d,"V03","ENTER","10:00","PCS","SAFE","20") for d in dates)
        b=tuple(DateResult(d,"V01","NO_TRADE",None,None,"NOT_ENTERED",None) for d in dates)
        source,_=stream_identity(CORE,"SYNTHETIC","PCMP5","FULL",dates,5,10000)
        side,_=stream_identity(CORE,"SYNTHETIC","SCMP11-V03-PCS","SIDE_PCS",dates,5,10000)
        indexes=draw_indices(len(dates),5,source,10000)
        result=evaluate_comparison(Comparison("SCMP11-V03-PCS","V03","V01","F",False),
            {"V03":a,"V01":b},dates,CORE,{"R0":{}},population_id="SIDE_PCS",
            expected_stream_id=side,precomputed_indexes=indexes,source_stream_id=source)
        self.assertEqual(result["index_sequence_source_stream_id"],source)
        expected=[_paired_draw_values(a,b,index,(True,)*len(dates))["sey_adverse"] for index in indexes]
        self.assertEqual(result["intervals"]["sey_adverse"]["draw_count"],len(expected))
        self.assertEqual(result["intervals"]["sey_adverse"]["interval"],
                         (sorted(expected)[250],sorted(expected)[9749]))
        with self.assertRaisesRegex(ValueError,"registered combined index stream"):
            evaluate_comparison(Comparison("SCMP11-V03-PCS","V03","V01","F",False),
                {"V03":a,"V01":b},dates,CORE,{"R0":{}},population_id="SIDE_PCS",
                expected_stream_id=side,precomputed_indexes=indexes,source_stream_id="0"*64)

    def test_repair002a_r9_pass_tail_reason_and_registered_comparison_identity(self):
        from iracs.seqdecision_evaluation import Comparison, validate_comparison_identity
        favourable_pass={"sey":{"status":"DEFINED","interval":(Fraction(3,100),Fraction(4,100))},
                         "uey":{"status":"DEFINED","interval":(Fraction(0),Fraction(1,200))}}
        intervals=_interval_set(a_sey=(Fraction(0),Fraction(0)),
            a_uey=(Fraction(0),Fraction(1,200)),
            f_sey=(Fraction(15,1000),Fraction(3,100)),
            f_uey=(Fraction(0),Fraction(1,200)))
        verdict=verdict_from_intervals("I",intervals,favourable_pass_intervals=favourable_pass)
        self.assertEqual(verdict,{"verdict":"INCONCLUSIVE","reason":"UNKNOWN_OUTCOME_SENSITIVITY"})
        validate_comparison_identity(Comparison("PCMP5","V03","V01","F",True))
        for bad in (Comparison("PCMP5","V03","V01","I",True),
                    Comparison("PCMP5","V03","V01","F",False),
                    Comparison("SCMP2","V06","V01","F",True)):
            with self.assertRaisesRegex(ValueError,"differs from registry"):
                validate_comparison_identity(bad)
