"""Synthetic validation of the MR018 archive-only diagnostic definitions."""

from pathlib import Path
import sys
from unittest import TestCase

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"/"opportunities"))
from mechanism_accounting import accounting, asymmetry, outcome_accounting, overshoot_band, payoff_bridge
from mechanism_pairs import paired_effect, paired_geometry, transitions
from mechanism_paths import formation, holding_band, market_diagnosis, path, post_stop, taxonomy
from mechanism_source import mark_path
from mechanism_timing import shared_interval
from pattern_discovery.stats import BlockSummary


def frozen_trade(reason="stop_loss",raw_debit=5.4,book="E01",spread="d10w10",pricing="baseline"):
    short=990 if spread!="d20w10" else 980
    width=5 if spread=="d10w5" else 10
    raw_entry=2.525
    if pricing=="baseline":
        credit=2.5
        fee=2
        debit=raw_debit+.025
    else:
        credit=raw_entry*.8-.05
        fee=4
        debit=raw_debit*1.2+.05
    gross=(credit-debit)*100
    admission={"entry":36310,"candidate_id":f"archive/36310/{spread}", "entry_credit_points":credit,
               "short":short,"long":short-width,"width":width,"spot":1000}
    event={"exit_second":36910,"reason":reason,"multiplier":100,"debit_points":debit,"hold_minutes":10,
           "gross_pnl_dollars":gross,"net_pnl_dollars":gross-fee,"mae_dollars":max(0,-gross),
           "mfe_dollars":0,"minutes_to_mfe":0,"minutes_to_mae":10,"largest_pricing_gap_minutes":5}
    return {"day":"2026-04-01","book":book,"spread":spread,"pricing":pricing,"policy":"credit70-stop100-deadline1500",
            "admission_status":"admitted","admission":admission,"outcome":event,"daily_pnl":gross-fee,
            "floor":gross-fee,"ceiling":gross-fee,"resolved":True,"unresolved_reason":None}, {
                "status":"exact","marks":{36310:raw_entry,36610:3.0,36910:raw_debit,37210:2.25,37510:1.0}}


def bars(values):
    result={}
    for i,c in enumerate(values):
        t=36300+i*300
        result[t]={"at":t+10,"candle":None if c is None else {"open":1000,"spx":c,"high":c+1,"low":c-1},
                   "vix":20.0,"indicator_label_et":f"{t//3600:02}:{t//60%60:02}",
                   "indicator_available_et":f"{t//3600:02}:{t//60%60:02}:10"}
    return result


def trade_with_path(reason="stop_loss",debit=5.4,spread="d10w10",pricing="baseline"):
    view,raw=frozen_trade(reason,debit,spread=spread,pricing=pricing)
    result=accounting(view,raw)
    result["market"]=market_diagnosis(view,result,bars([1000,995,989,993,1000,1003,1002]),raw["marks"],57600,{})
    return result


class ArchiveAccountingTests(TestCase):
    def test_exact_source_path_identity_and_policy_credit(self):
        view,raw=frozen_trade()
        source={"date":view["day"],"entry_second":36310,"direction":"PUT","spread_id":"d10w10",
                "entry_spx":1000,"short_strike":990,"long_strike":980,"width":10,
                "model_entry_credit_points":2.525,"path":[["10:05:10",2.525,0],["10:10:10",3,-47.5]]}
        quote={"date":view["day"],"entry_second":36310,"side":"PUT","spread":"d10w10",
               "spot":1000,"short":990,"long":980,"width":10}
        self.assertEqual(mark_path(source,quote)["marks"][36610],3)
        source["short_strike"]=991
        self.assertEqual(mark_path(source,quote)["status"],"unmatched_geometry_or_spot")

    def test_adjusted_accounting_and_no_slippage_double_count(self):
        view,raw=frozen_trade()
        r=accounting(view,raw)
        self.assertAlmostEqual(r["gross"],-292.5)
        self.assertAlmostEqual(r["net"],-294.5)
        self.assertAlmostEqual(r["fee"],2)
        self.assertAlmostEqual(r["embedded_slippage_component"],-5)
        self.assertAlmostEqual(r["original_mark_gross"],-287.5)
        self.assertAlmostEqual(r["stop_overshoot"],42.5)
        self.assertAlmostEqual(r["stop_overshoot_credit"],.17)
        self.assertAlmostEqual(r["net_over_risk"],-294.5/750)
        self.assertAlmostEqual(payoff_bridge([r])["mechanical_accounting_sensitivity"],-252)

    def test_unresolved_has_no_trade_payoff(self):
        v,raw=frozen_trade()
        v.update(resolved=False,outcome=None,daily_pnl=None,unresolved_reason="gap")
        a=accounting(v,raw)
        self.assertIsNone(a["net"])
        self.assertIsNone(a["fee"] if "fee" in a else None)
        self.assertIsNone(a["stop_overshoot"])
        self.assertIsNone(outcome_accounting([a])["resolved_expectancy"])

    def test_strict_stop_equality_and_overshoot_bands(self):
        v,raw=frozen_trade(raw_debit=4.975)
        with self.assertRaises(ValueError):
            accounting(v,raw)
        self.assertEqual([overshoot_band(n) for n in (.1,.25,.50,1,1.01)],
                         ["0_to_10pct","gt10_to_25pct","gt25_to_50pct","gt50_to_100pct","gt100pct"])

    def test_asymmetry_zero_and_exact_break_even(self):
        r=[{"net":v,"entry":36310,"resolved":True} for v in (100,-200,0)]
        a=outcome_accounting(r)
        self.assertEqual(a["wins"],1)
        self.assertEqual(a["losses"],1)
        self.assertEqual(a["zeros"],1)
        self.assertAlmostEqual(a["empirical_breakeven_win_rate"],4/9)
        self.assertAlmostEqual(a["resolved_expectancy"],-100/3)
        b=[x|{"net":v} for x,v in zip(r,(160,-150,0))]
        self.assertAlmostEqual(asymmetry(b,r)["difference"],110/3)

    def test_exclusive_reason_bridge(self):
        regs=[trade_with_path(), trade_with_path("profit_target",.6), trade_with_path("deadline_liquidation",3.0)]
        bridge=payoff_bridge(regs)
        self.assertAlmostEqual(bridge["components"]["stop_overshoot_negative"],-42.5)
        self.assertAlmostEqual(bridge["components"]["explicit_fees_negative"],-6)
        self.assertAlmostEqual(bridge["residual"],0)
        self.assertEqual(set(bridge["reason"]),{"profit_target","stop_loss","deadline_liquidation"})


class PathAndPairTests(TestCase):
    def test_completed_path_excludes_anchor_and_retains_equal_touch(self):
        g=bars([1000,991,992])
        p=path(g,36310,36910,1000,990,980)
        self.assertEqual(p["short_touch_at"],36610)
        self.assertIsNone(p["short_cross_at"])
        self.assertEqual(p["peak_adverse_at"],36610)
        self.assertEqual(p["duration_minutes"],10)

    def test_missing_bar_or_unavailable_exit_is_not_zero(self):
        g=bars([1000,None,992])
        self.assertIsNone(path(g,36310,36910,1000,990,980))
        g=bars([1000,995,992])
        self.assertIsNone(path(g,36310,36900,1000,990,980))

    def test_same_bar_cannot_identify_strike_stop_order(self):
        g=bars([1000,996,989,993])
        v,raw=frozen_trade()
        a=accounting(v,raw)
        held=path(g,36310,36910,1000,990,980)
        r=formation(g,v["admission"],a,raw["marks"],held,53710)
        self.assertEqual(r["strike_order"],"same_bar_order_unknown")
        self.assertEqual(r["first_observed_threshold_close"],36910)
        self.assertEqual(r["first_observed_gross_loss"],36610)
        self.assertAlmostEqual(r["prior_stop_buffer_points"],1.975)

    def test_post_stop_recovery_separates_original_position(self):
        g=bars([1000,995,989,995,1001,1004,1005,1002,1000])
        v,raw=frozen_trade()
        p=post_stop(g,v["admission"],36910,38710,raw["marks"],10,"baseline")
        self.assertEqual(p["thirty_minute_response"],"recovery_only")
        self.assertEqual(p["paths"]["15"]["close_at_or_above_original_entry"],37510)
        self.assertIsNone(p["paths"]["30"]["option_mark_at_end"])

    def test_holding_bands_and_taxonomy_precedence(self):
        self.assertEqual(holding_band(15),"15")
        self.assertEqual(holding_band(15.1),"30")
        a={"adverse_points":10,"favorable_points":0,"terminal_return_points":-5}
        both=a|{"favorable_points":11}
        self.assertEqual(taxonomy({"15":a,"30":a,"60":both}),"P06_wide_two_sided")
        self.assertEqual(taxonomy({"15":a,"30":a,"60":a}),"P01_immediate_adverse")
        self.assertEqual(taxonomy({"15":a}),"P08_unsupported")

    def test_same_entry_geometry_and_transition_reconciles(self):
        ref=trade_with_path()
        alt=trade_with_path("profit_target",.6,spread="d20w10")
        pair=paired_geometry(alt,ref,"spread")
        self.assertEqual(pair["deltas"]["actual_short_distance"],10)
        self.assertAlmostEqual(transitions([pair],"reason")["stop_loss -> profit_target"]["known_difference"],
                               alt["net"]-ref["net"])
        with self.assertRaises(ValueError):
            paired_geometry(alt|{"entry":36610},ref,"spread")

    def test_exact_common_pricing_pair(self):
        base=trade_with_path()
        stress=trade_with_path(pricing="conservative")
        p=paired_geometry(stress,base,"price")
        self.assertTrue(p["same_exit"])
        self.assertAlmostEqual(p["paired_net"],p["deltas"]["credit_dollars"]-p["deltas"]["adjusted_debit_dollars"]-p["deltas"]["fee"])
        with self.assertRaises(ValueError):
            paired_geometry(stress|{"candidate_id":"foreign"},base,"price")

    def test_equal_date_resampling_and_shared_clock(self):
        d=["2026-04-01","2026-04-02"]
        result=paired_effect([(d[0],1),(d[0],3),(d[1],10)],BlockSummary(d))
        self.assertEqual(result["mean"],6)
        self.assertEqual(result["valid_pairs"],3)
        g=bars([1000,998,995,989,991,990,999,1001])
        p=shared_interval(g,36310,36910,{"spot":1000,"short":990,"long":980},
                          {"spot":995,"short":985,"long":975})
        self.assertEqual(p["duration"],20)
        self.assertLess(p["later_minus_initial"],0)
