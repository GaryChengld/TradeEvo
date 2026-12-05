"""Tests for MR017 causal selection, archived policy, and schedule arithmetic."""

from gzip import compress
import json
from pathlib import Path
import sys
from unittest import TestCase, mock

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"/"opportunities"))
from chronological_capture import locate, missed, missed_report
from chronological_entries import displacement, signal_tape, reference_template, walk
from chronological_metrics import book_performance, decomposition, frequency, paired_day, paired_summary, path_metrics
from chronological_payoff import validated_outcome
from chronological_source import POLICY, entry_guard, quote_projection
from pattern_discovery.stats import BlockSummary


def item(t,raw,first=None,spot=1000):
    nominal=t//300*300
    start=spot+raw*spot/10000 if raw is not None else spot
    candles=[{"nominal":k,"available_at":k+10,"candle":{"spx":start if i==0 else spot}}
             for i,k in enumerate(range(nominal-1800,nominal+300,300))]
    value=(start-spot)/spot*10000
    recorded={"adverse_bp":value,"mr015_favorable_bp":-value} if raw is not None else None
    if recorded is None:
        candles[0].update(candle=None,available_at=None)
    row={"day":"2026-04-01","entry":t,"nominal":nominal,"spot":spot,"range_15m_bp":15,
         "directions":{"PUT":{"returns":{"30":recorded}}}}
    return row,{"observations":candles}


def window_signal(*values):
    items=[item(36010+i*300,v) for i,v in enumerate(values)]
    return list(signal_tape([r for r,_ in items],{(r["day"],r["entry"]):p for r,p in items}))


def quote(t,credit=1.0):
    return {"date":"2026-04-01","entry_second":t,"side":"PUT","spread":"d10w10","width":10,
            "spot":1000,"short":990,"long":980,"policy":POLICY,"policy_key":"D","candidate_id":f"id-{t}",
            "clocks":{"0":{"vix":20,"baseline":{"credit_points":credit},"conservative":{"credit_points":.8}}}}


def quotes_for(markers,**credit):
    return {(r["day"],r["entry"],"PUT","d10w10"):quote(r["entry"],credit.get(str(r["entry"]),1.0)) for r in markers}


def book_day(day,admission=None,value=0,ceil=None):
    return {"day":day,"admission":admission,"resolved":admission is not None and value is not None,
            "daily_pnl":value,"floor":value if value is not None else -4,"ceiling":value if value is not None else ceil,
            "outcome":{"reason":"profit_target","hold_minutes":15,"mae_dollars":0} if admission and value is not None else None,
            "unresolved_reason":"missing_exit" if value is None else None,"risk":{},"strike_distance_points":10 if admission else None,
            "attempts":[],"no_trade_reason":"no_signal" if not admission else None}


def admission(t):
    return {"candidate_id":f"id-{t}","entry":t,"entry_credit_points":1.0,"nominal":t//300*300,
            "spot":1000,"short":990,"long":980,"width":10,"policy":POLICY}


class ChronologicalEntryTest(TestCase):
    def test_mr016_parity_and_inclusive_threshold(self):
        row,path=item(36310,10)
        self.assertEqual(displacement(row,path),10)
        self.assertIs(window_signal(10)[0]["qualified"],True)
        self.assertIs(window_signal(9.9)[0]["qualified"],False)

    def test_causality_warmup_and_missing_bar(self):
        row,path=item(36010,None)
        self.assertIsNone(displacement(row,path))
        row,path=item(36310,20)
        path["observations"][2]["available_at"]=row["entry"]+1
        with self.assertRaises(ValueError):
            displacement(row,path)
        row,path=item(36310,20)
        path["observations"][2]["nominal"]+=60
        with self.assertRaises(ValueError):
            displacement(row,path)

    def test_left_censored_origin_and_rearm(self):
        rows=window_signal(None,10,15,None,22,5,11)
        self.assertEqual([r["origin"] for r in rows],[False,True,False,False,True,False,True])
        self.assertEqual([r["left_censored"] for r in rows],[False,True,False,False,True,False,False])
        self.assertEqual([r["episode"] for r in rows],[None,1,1,None,2,None,3])

    def test_first_admission_and_no_retry_in_one_episode(self):
        signals=window_signal(None,10,12,4,15,4,30)
        quotes=quotes_for(signals,**{"36310":None})
        record=walk(signals[0]["day"],signals,quotes,"E01","d10w10","baseline",{})
        self.assertEqual([r["decision"] for r in record["attempts"]],["candidate_rejected","admitted","daily_cap"])
        self.assertEqual(record["admission"]["entry"],37210)
        self.assertFalse(any(r["entry"]==36610 for r in record["attempts"]))

    def test_first_eligible_control_a_respects_complete_history(self):
        rows=window_signal(None,0,27)
        record=walk(rows[0]["day"],rows,quotes_for(rows),"A","d10w10","baseline",{})
        self.assertEqual(record["admission"]["entry"],36310)
        self.assertEqual(record["first_history_timestamp"],36310)

    def test_control_b_uses_lagged_template_only(self):
        rows=window_signal(None,0,27)
        first=None
        self.assertEqual(reference_template("2026-06-01",[])["reason"],"warmup")
        prior=[(f"2026-05-{i:02}",rows[1]) for i in range(1,21)]
        selected=reference_template("2026-06-01",prior)
        self.assertEqual(selected["nominal"],36300)
        self.assertIn(selected["source_day"],[d for d,_ in prior])
        self.assertEqual(selected,reference_template("2026-06-01",prior))
        record=walk(rows[0]["day"],rows,quotes_for(rows),"B","d10w10","baseline",selected)
        self.assertEqual(record["admission"]["entry"],36310)

    def test_archive_skips_mixed_future_fields(self):
        payload=quote(36610)
        payload["clocks"]["0"]["baseline"].update(status="unassessable",event={"illegal":"escaped \" [ ] }"})
        payload["clocks"]["0"]["class"]="stable_robust"
        payload["clocks"]["15"]={"unused":[{},2]}
        payload["feature_id"]="old"
        encoded=compress(json.dumps({"candidates":[payload],"trade_records":[{"pnl":900}]}).encode())
        self.assertEqual(list(quote_projection(encoded)),[quote(36610)])

    def test_missing_freeze_stops_before_outcome_files(self):
        with mock.patch("chronological_source.git",return_value=""),mock.patch("chronological_source.read_bytes") as reader:
            with self.assertRaises(ValueError):
                entry_guard()
            reader.assert_not_called()


class ChronologicalOutcomeTest(TestCase):
    def test_unresolved_is_admitted_and_has_no_fictional_pnl(self):
        q=quote(36610)
        q["clocks"]["0"]["baseline"].update(status="unassessable",event=None)
        self.assertEqual(validated_outcome(q,admission(36610),"baseline",57600,{}),(None,None,"missing_exit_mark"))
        row=book_day("2026-04-01",admission(36610),None,2)
        view=book_performance([row,book_day("2026-04-02")])
        self.assertEqual((view["admissions"],view["unresolved"],view["known_no_trade"]),(1,1,1))
        self.assertIsNone(view["equity"][0]["known_equity"])
        self.assertEqual(view["equity"][1]["pnl"],0)

    def test_pair_zero_bound_and_partition(self):
        a=book_day("2026-04-01",admission(36610),None,2)
        shared=paired_day(a,a)
        self.assertEqual((shared["floor"],shared["ceiling"]),(0,0))
        self.assertIsNone(shared["paired_delta"])
        self.assertIs(shared["paired_algebraic_zero"],True)
        b=book_day("2026-04-02",admission(36610),17)
        d=paired_day(b,book_day("2026-04-02"))
        summary=paired_summary([shared,d],BlockSummary(["2026-04-01","2026-04-02"]))
        self.assertEqual(summary["complete_case"]["mean"],17)
        self.assertEqual(summary["known_contribution_per_scheduled"],8.5)
        self.assertEqual(decomposition([shared,d])["experiment_only"]["known_difference"],17)

    def test_strict_stop_and_valid_liquidation_clock(self):
        q=quote(36610)
        event={"exit_second":36910,"debit_points":2.0,"gross_pnl_dollars":-100,"net_pnl_dollars":-102,
               "hold_minutes":5,"mode":"fixed","assessable":True,"ambiguous":False,"multiplier":100,
               "reason":"stop_loss","return_on_risk":-.1,"mae_dollars":100}
        quality={"minimum_credit_points":.3,"minimum_net_return_on_risk":.03,"maximum_mae_multiple_of_credit":.5,
                 "minimum_hold_minutes":5,"maximum_oracle_hold_minutes":90}
        q["clocks"]["0"]["baseline"].update(status="unfavorable",event=event)
        with self.assertRaises(ValueError):
            validated_outcome(q,admission(36610),"baseline",57600,quality)
        event.update(debit_points=2.1,gross_pnl_dollars=-110,net_pnl_dollars=-112)
        got,_,reason=validated_outcome(q,admission(36610),"baseline",57600,quality)
        self.assertIsNone(reason)
        self.assertEqual(got["reason"],"stop_loss")

    def test_risk_uses_contiguous_supported_horizon_only(self):
        one={"risk":{"30":{"adverse_bp":10,"adverse_points":5,"favorable_bp":0,"favorable_points":0,
             "terminal_adverse_bp":2,"range_points":5,"range_bp":10,"duration":30,"short_strike_minimum_distance":0,
             "short_strike_penetrated":False,"strict_exceedance":{str(n):False for n in (5,10,15,20,30)}}}}
        stats=path_metrics([one,{"risk":{}}],"30")
        self.assertEqual(stats["with_path"],1)
        self.assertEqual(stats["strict_exceedance"]["5"],0)
        self.assertIsNone(path_metrics([one],"deadline")["strike_penetration"])

    def test_frequency_reports_thin_reference(self):
        r=book_day("2026-04-01",admission(36610),10)
        stats=frequency([r],[])
        self.assertFalse(stats[0]["supported"])
        self.assertEqual(stats[0]["draws"],0)

    def test_exact_capture_and_early_missed_window(self):
        row={"day":"2026-04-01","spread":"d10w10","pricing":"baseline","admission":admission(36610),"attempts":[]}
        c={"day":row["day"],"entry":36610,"candidate_id":"id-36610","window_id":"w","original_zone":"z",
           "outcomes":{"baseline":{"assessable":True,"status":"favorable"},"paired":True,"robust":1,"stable_robust":1}}
        row["label"]=c
        w={"day":row["day"],"window_id":"w","start":36610,"end":36910,"members":["id-36610"],"span_seconds":300,
           "representative":"id-36610","representative_entry":36610}
        self.assertEqual(locate(row,[w],{})["relationship"],"inside")
        self.assertIsNone(missed(row,w,{},{},{}))
        row["admission"]=None
        market={(row["day"],36610):{"entry":36610,"qualified":None,"origin":False}}
        fs={(row["day"],36610):{"directions":{"PUT":{"returns":{"15":{"adverse_bp":11}}}}}}
        m=missed(row,w,market,{("id-36610",):c},fs)
        self.assertEqual(m["primary_reason"],"M01")
        self.assertEqual(m["early_descriptive_15m"][0]["adverse_bp"],11)
        self.assertEqual(missed_report([m|{"date_not_captured":True}])[0]["missed_opportunity_dates"],1)
