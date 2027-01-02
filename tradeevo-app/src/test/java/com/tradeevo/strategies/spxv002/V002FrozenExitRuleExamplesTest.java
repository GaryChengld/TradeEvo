package com.tradeevo.strategies.spxv002;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.strategies.spxv001.SessionInputs.*;
import com.tradeevo.strategies.spxv001.Valuations.*;
import org.junit.jupiter.api.Test;
import static com.tradeevo.strategies.spxv002.V002Inputs.*;
import static com.tradeevo.strategies.spxv002.PressureEvidence.*;
import static com.tradeevo.strategies.spxv002.TradingDecisions.*;
import static org.junit.jupiter.api.Assertions.*;

// Restricted rule-level frozen fixtures. Expected values are independent specification inputs.
class V002FrozenExitRuleExamplesTest {
    final CalendarDay day=new CalendarDay(LocalDate.of(2000,1,3),Day.NORMAL);
    final SpreadDirection PCS=SpreadDirection.BULL_PUT, CCS=SpreadDirection.BEAR_CALL;
    private BigDecimal bd(String value) { return new BigDecimal(value); }
    private EntryReference entry(SpreadDirection side,boolean structured) {
        boolean pcs=side==PCS;
        var pair=new Pair(new Series("fixture",day.date()),side,bd(pcs?"5955":"6045"),bd(pcs?"5945":"6055"));
        return new EntryReference(pair,6000,14.02,45/(6000*0.1402/Math.sqrt(19656)*Math.sqrt(48)),
                structured?new Line(pcs?5992:6008,LineType.VWAP):null,0,State.QUIET,"fixture");
    }
    private List<BarCheck> bars(int slot,double spot,BarStatus status) {
        List<BarCheck> checks=new ArrayList<>();
        for (int j=1;j<=slot;j++) {
            double close=j==slot?spot:6000;
            var b=new Delivery(end(day,j),end(day,j).plusSeconds(20),close,close+1,close-1,close,true);
            BarStatus actual=j==slot?status:BarStatus.VALID;
            checks.add(new BarCheck(b.end(),actual,actual==BarStatus.PENDING?null:b.available(),
                    actual==BarStatus.VALID||actual==BarStatus.INVALID?b:null));
        }
        return checks;
    }
    private SideView view(SpreadDirection side,State state,Double vix,int slot,BarStatus bar) {
        boolean evaluable=bar==BarStatus.VALID;
        Vix current=!evaluable||vix==null?null:new Vix(vix,end(day,slot),end(day,slot).plusSeconds(20),true);
        var volatility=new VixSummary(current==null?Volatility.U:Volatility.N,current,null,null,null,null);
        Classification classification=null;
        if(!evaluable || vix==null) {
            classification=classifyDetailed(Variant.EP_F,evaluable,evaluable?Price.NONE:null,volatility.state(),Add.NEUTRAL,true);
            assertEquals(state,classification.state());
        }
        return new SideView(side,evaluable,evaluable?Price.NONE:null,volatility,null,state,classification,
                null,null,null,null,false,false,List.of());
    }
    /** False runs the same example with the harvest exit disabled (profile A2). */
    boolean harvest=true;
    ExitCheck check(SpreadDirection side,boolean structured,int slot,double spot,BarStatus bar,
                            State state,double activity,Double vix,String debit,List<Volatility> warnings,boolean late) {
        return check(side,structured,slot,bars(slot,spot,bar),view(side,state,vix,slot,bar),activity,debit,warnings,late);
    }
    private ExitCheck check(SpreadDirection side,boolean structured,int slot,List<BarCheck> bars,SideView view,
                            double activity,String debit,List<Volatility> warnings,boolean late) {
        var e=entry(side,structured);
        var at=end(day,slot).plusSeconds(20);
        var snapshot=debit==null?null:new Snapshot(end(day,slot),at,Source.MODEL,Map.of(e.pair(),new com.tradeevo.strategies.spxv001.Valuations.Value(bd(debit),at,true)),Map.of(),"fixture-exit");
        return exit(slot,e,bd(side==PCS?"1.08":"1.06"),bars,view,activity,warnings,snapshot,late,harvest);
    }
    private ExitCheck h(double spot,State state,double activity,String debit) {
        return check(PCS,true,42,spot,BarStatus.VALID,state,activity,14.02,debit,List.of(),false);
    }
    private ExitCheck at(int slot,State state,String debit) {
        return check(PCS,true,slot,6000,BarStatus.VALID,state,0.70,14.02,debit,List.of(),false);
    }
    ExitCheck late(double spot,BarStatus bar,State state,Double vix,String debit,boolean structured,List<Volatility> warnings) {
        return check(PCS,structured,75,spot,bar,state,0.70,vix,debit,warnings,false);
    }
    private ExitCheck late50(double spot,BarStatus bar,String debit) {
        return check(PCS,false,76,spot,bar,bar==BarStatus.VALID?State.QUIET:State.CONFLICTED_DATA,0.70,14.02,debit,List.of(),true);
    }
    List<Volatility> none() { return java.util.Collections.nCopies(7,Volatility.N); }
    List<Volatility> missingCurrentVix() {
        var warnings=new ArrayList<>(none());warnings.set(6,Volatility.U);return warnings;
    }
    private void reason(ExitCheck actual,ExitReason expected) { assertEquals(expected,actual.reason()); }
    private void deterioration(ExitCheck actual,String expected) {
        reason(actual,ExitReason.EXIT_DETERIORATION);
        assertEquals(expected,actual.deterioration());
    }
    private void decimal(BigDecimal expected,BigDecimal actual) { assertEquals(0,expected.compareTo(actual)); }
    @Test void H1(){reason(h(5985,State.QUIET,.70,"4.32"),ExitReason.EXIT_SURVIVAL_CAP);}
    @Test void H2(){reason(h(5985,State.QUIET,.70,"4.31"),null);}
    @Test void H3(){reason(h(5969,State.QUIET,.70,"1.50"),ExitReason.EXIT_DEEP_BREAK);}
    @Test void H4(){reason(h(5970,State.QUIET,.70,"1.50"),null);}
    @Test void H5(){deterioration(h(5980,State.BUILDING_OBSERVED,.70,"1.50"),"CUSHION");}
    @Test void H6(){reason(h(5980,State.CONFLICTED_ATTEMPT,.70,"1.50"),null);}
    @Test void H7(){deterioration(h(5981,State.BUILDING_OBSERVED,.70,"1.50"),"STRUCTURE");}
    @Test void H8(){deterioration(h(5991.75,State.QUIET,1.52,"1.50"),"STRUCTURE");}
    @Test void D6(){deterioration(h(5991.75,State.QUIET,1.52,"1.50"),"STRUCTURE");}
    @Test void H9(){reason(h(5992,State.QUIET,1.52,"1.50"),null);reason(h(5991.75,State.QUIET,1.50,"1.50"),null);}
    @Test void H11(){
        var actual=at(54,State.QUIET,"0.32"); decimal(bd("38.88"),actual.harvestNumerator());assertEquals(120,actual.harvestDenominator());
        assertTrue(harvestEligible(bd("0.32"),bd("0.02"),actual.harvestNumerator(),120));
        assertFalse(harvestEligible(bd("0.33"),bd("0.02"),actual.harvestNumerator(),120));
        reason(actual,ExitReason.EXIT_HARVEST);reason(at(54,State.QUIET,"0.33"),null);
    }
    @Test void H12(){
        var actual=at(66,State.QUIET,"0.17");decimal(bd("19.44"),actual.harvestNumerator());
        assertFalse(harvestEligible(bd("0.17"),bd("0.02"),actual.harvestNumerator(),120));reason(actual,null);
    }
    @Test void H13(){
        var actual=at(66,State.CONFLICTED_ATTEMPT,"0.17");decimal(bd("0.324"),actual.harvestNumerator());
        assertTrue(harvestEligible(bd("0.17"),bd("0.02"),actual.harvestNumerator(),1));
        reason(actual,ExitReason.EXIT_HARVEST);assertFalse(actual.dataConservative());
    }
    @Test void H14(){
        var state=classify(Variant.EP_F,true,Price.NONE,Volatility.N,Add.MISSING,true);
        assertEquals(State.CONFLICTED_DATA,state);var actual=at(66,state,"0.17");
        assertTrue(harvestEligible(bd("0.17"),bd("0.02"),actual.harvestNumerator(),1));
        reason(actual,ExitReason.EXIT_HARVEST);assertTrue(actual.dataConservative());
    }
    @Test void H15(){
        var actual=at(74,State.QUIET,"0.00");decimal(bd("6.48"),actual.harvestNumerator());
        assertTrue(harvestEligible(bd("0.00"),bd("0"),actual.harvestNumerator(),120));
    }
    @Test void H16(){
        var actual=at(75,State.QUIET,"0.03");decimal(bd("4.86"),actual.harvestNumerator());
        reason(actual,ExitReason.EXIT_HARVEST);
    }
    @Test void H17(){var actual=at(75,State.QUIET,"0.02");assertFalse(actual.fired().contains(ExitReason.EXIT_HARVEST));}
    @Test void H18(){
        for(State state:State.values()){
            var actual=at(54,state,"0.30");
            assertFalse(harvestEligible(bd("0.30"),bd("0.40"),actual.harvestNumerator(),actual.harvestDenominator()));
            assertFalse(harvestEligible(bd("0.40"),bd("0.40"),actual.harvestNumerator(),actual.harvestDenominator()));
        }
    }
    @Test void H19(){
        var actual=h(5968,State.BUILDING_OBSERVED,.70,"4.40");
        reason(actual,ExitReason.EXIT_SURVIVAL_CAP);
        assertEquals(List.of(ExitReason.EXIT_SURVIVAL_CAP,ExitReason.EXIT_DEEP_BREAK,ExitReason.EXIT_DETERIORATION),actual.fired());
        assertEquals("CUSHION",actual.deterioration());
    }
    @Test void H20(){
        var actual=h(5968,State.BUILDING_OBSERVED,.70,"4.31");
        reason(actual,ExitReason.EXIT_DEEP_BREAK);
        assertEquals(List.of(ExitReason.EXIT_DEEP_BREAK,ExitReason.EXIT_DETERIORATION),actual.fired());
        assertEquals("CUSHION",actual.deterioration());
    }
    @Test void H22(){reason(check(PCS,true,42,6000,BarStatus.PENDING,State.CONFLICTED_DATA,.70,14.02,"4.40",List.of(),false),ExitReason.EXIT_SURVIVAL_CAP);}
    @Test void H23(){
        var actual=check(PCS,true,42,6000,BarStatus.PENDING,State.CONFLICTED_DATA,.70,14.02,"2.00",List.of(),false);
        reason(actual,null);
        for(String rule:List.of("R2","R3","H"))assertEquals("NOT_EVALUABLE",actual.evaluated().stream().filter(r->r.rule().equals(rule)).findFirst().orElseThrow().status());
        assertEquals(State.CONFLICTED_DATA,classify(Variant.EP_F,false,null,Volatility.U,null,true));
    }
    @Test void H24(){var actual=at(75,State.QUIET,"0.04");reason(actual,ExitReason.EXIT_HARVEST);assertEquals("NOT_EVALUATED",actual.evaluated().getLast().status());}
    @Test void H25(){
        var state=classify(Variant.EP_F,true,Price.B,Volatility.N,Add.MISSING,true);
        assertEquals(State.BUILDING_CONSERVATIVE,state);
        var actual=h(5980,state,.70,"1.50");deterioration(actual,"CUSHION");assertTrue(actual.dataConservative());
    }
    @Test void H26(){
        // The acceptance row supplies sub-cent d directly at rule level. A MODEL snapshot
        // rounds to cents at its boundary, so exercise the exact supplied d via the rule.
        var actual=at(75,State.QUIET,"0.05");decimal(bd("4.86"),actual.harvestNumerator());
        assertFalse(actual.fired().contains(ExitReason.EXIT_HARVEST));
        assertFalse(harvestEligible(bd("0.041"),bd("0.03"),actual.harvestNumerator(),actual.harvestDenominator()));
        assertTrue(harvestEligible(bd("0.041"),bd("0.03"),bd("1.12").multiply(bd("0.30")).multiply(bd("15")),120));
        assertTrue(harvestEligible(bd("0.035"),bd("0.03"),actual.harvestNumerator(),actual.harvestDenominator()));
        reason(at(75,State.QUIET,"0.04"),ExitReason.EXIT_HARVEST);
    }
    @Test void J1(){var actual=late(5980,BarStatus.VALID,State.QUIET,14.02,"0.09",false,none());assertTrue(actual.hold());reason(actual,null);}
    @Test void J2(){var actual=late(5980,BarStatus.VALID,State.QUIET,18.0,"0.09",false,none());reason(actual,ExitReason.EXIT_TIME);assertTrue(actual.cushion()>=2);assertTrue(actual.lateCushion()<2);}
    @Test void J3(){var actual=late(5980,BarStatus.VALID,State.QUIET,13.0,"0.09",false,none());assertTrue(actual.hold());assertEquals(14.02,actual.lateConditions().effectiveVix());}
    @Test void J4(){var warnings=new ArrayList<>(none());warnings.set(1,Volatility.Y);reason(late(5980,BarStatus.VALID,State.QUIET,14.02,"0.09",false,warnings),ExitReason.EXIT_TIME);assertTrue(late(5980,BarStatus.VALID,State.QUIET,14.02,"0.09",false,none()).hold());}
    @Test void J5(){var warnings=new ArrayList<>(none());warnings.set(3,Volatility.U);assertTrue(late(5980,BarStatus.VALID,State.QUIET,14.02,"0.09",false,warnings).hold());}
    @Test void J6(){
        var actual=late(5980,BarStatus.VALID,State.CONFLICTED_DATA,null,"0.02",false,missingCurrentVix());
        assertE2MissingVix(actual);
        assertE2Exit(actual,ExitReason.EXIT_TIME,false);
        var conditions=actual.lateConditions();
        assertTrue(conditions.priceValid());assertFalse(conditions.vixDeterminate());assertFalse(conditions.stateFavorable());
        assertNull(conditions.effectiveVix());assertNull(actual.lateCushion());assertNull(conditions.cushionPass());
        assertTrue(conditions.linePass());assertTrue(conditions.warningsPass());
    }
    @Test void J6a(){
        var actual=late(5980,BarStatus.VALID,State.CONFLICTED_DATA,null,"0.09",false,missingCurrentVix());
        assertE2MissingVix(actual);
        assertE2Exit(actual,ExitReason.EXIT_HARVEST,true);
    }
    @Test void J7(){reason(late(5980,BarStatus.PENDING,State.CONFLICTED_DATA,14.02,"0.09",false,none()),ExitReason.EXIT_TIME);}
    @Test void J8(){assertTrue(late(5980,BarStatus.VALID,State.DEFICIT,14.02,"0.09",false,none()).hold());}
    @Test void J9(){
        var actual=late(5980,BarStatus.VALID,State.CONFLICTED_UNRESOLVED,14.02,"0.09",false,none());
        assertE2Unresolved(actual);
        assertE2Exit(actual,ExitReason.EXIT_HARVEST,false);
    }
    @Test void J9a(){
        var actual=late(5980,BarStatus.VALID,State.CONFLICTED_UNRESOLVED,14.02,"0.02",false,none());
        assertE2Unresolved(actual);
        assertE2Exit(actual,ExitReason.EXIT_TIME,false);
        var conditions=actual.lateConditions();
        assertTrue(conditions.priceValid());assertTrue(conditions.vixDeterminate());assertFalse(conditions.stateFavorable());
        assertEquals(14.02,conditions.effectiveVix());assertTrue(conditions.cushionPass());
        assertTrue(conditions.linePass());assertTrue(conditions.warningsPass());
    }
    private void assertE2MissingVix(ExitCheck actual){
        var side=actual.inputs().side();
        assertTrue(side.evaluable());assertNull(side.volatility().current());assertEquals(Volatility.U,side.volatility().state());
        assertEquals(State.CONFLICTED_DATA,side.state());assertEquals(3,side.classification().row());
        assertEquals(List.of("VIX_UNDETERMINED"),side.classification().reasons());
        assertEquals(missingCurrentVix(),actual.inputs().lateWarnings());
    }
    private void assertE2Unresolved(ExitCheck actual){
        var side=actual.inputs().side();
        assertEquals(State.CONFLICTED_UNRESOLVED,side.state());
        assertEquals(Volatility.N,side.volatility().state());assertEquals(14.02,side.volatility().current().value());
        assertEquals(none(),actual.inputs().lateWarnings());
    }
    private void assertE2Exit(ExitCheck actual,ExitReason expected,boolean conservative){
        reason(actual,expected);assertEquals(List.of(expected),actual.fired());assertEquals(conservative,actual.dataConservative());
        assertTrue(actual.inputs().side().evaluable());assertFalse(actual.hold());
        decimal(bd("0.324"),actual.harvestNumerator());assertEquals(1,actual.harvestDenominator());
        decimal(bd("4.86"),actual.baseHarvestNumerator());
        assertEquals(25/(6000*.1402/Math.sqrt(19656)*Math.sqrt(3)),actual.cushion(),1e-12);
        var statuses=actual.evaluated().stream().map(RuleEvaluation::status).toList();
        boolean harvest=expected==ExitReason.EXIT_HARVEST;
        assertEquals(List.of("NO_TRIGGER","NO_TRIGGER","NO_TRIGGER","NO_TRIGGER",harvest?"FIRED":"NO_TRIGGER",harvest?"NOT_EVALUATED":"FIRED"),statuses);
        if(harvest){assertNull(actual.lateConditions());assertTrue(actual.debit().compareTo(bd("0.0405"))>0);}
        else {assertTrue(actual.debit().compareTo(bd("0.03"))<0);assertNotNull(actual.lateConditions());}
    }
    @Test void J10(){reason(late(5991,BarStatus.VALID,State.QUIET,14.02,"0.09",true,none()),ExitReason.EXIT_TIME);assertTrue(late(5992,BarStatus.VALID,State.QUIET,14.02,"0.09",true,none()).hold());}
    @Test void J14(){reason(late50(6000,BarStatus.VALID,"4.40"),ExitReason.EXIT_SURVIVAL_CAP);}
    @Test void J17(){var actual=late50(6000,BarStatus.MISSING,null);reason(actual,ExitReason.EXIT_LATE_DATA);assertTrue(actual.markUnavailable());assertTrue(actual.dataConservative());}
    @Test void J18(){var actual=late50(6000,BarStatus.VALID,"0.03");assertFalse(actual.fired().contains(ExitReason.EXIT_HARVEST));assertTrue(actual.inputs().nonApplicableRules().contains("H"));}
    @Test void J20(){var actual=late50(6000,BarStatus.PENDING,"4.40");reason(actual,ExitReason.EXIT_SURVIVAL_CAP);assertEquals(List.of(ExitReason.EXIT_SURVIVAL_CAP,ExitReason.EXIT_LATE_DATA),actual.fired());assertFalse(actual.dataConservative());}
    @Test void J21(){var actual=late50(6000,BarStatus.INVALID,"0.06");reason(actual,ExitReason.EXIT_LATE_DATA);assertTrue(actual.dataConservative());}
    @Test void J24(){var actual=late50(5958,BarStatus.VALID,null);reason(actual,ExitReason.EXIT_DEEP_BREAK);assertTrue(actual.markUnavailable());}
    @Test void M4(){reason(check(CCS,true,42,6031,BarStatus.VALID,State.QUIET,.70,14.02,"1.50",List.of(),false),ExitReason.EXIT_DEEP_BREAK);reason(check(CCS,true,42,6030,BarStatus.VALID,State.QUIET,.70,14.02,"1.50",List.of(),false),null);}
    @Test void M5(){deterioration(check(CCS,true,42,6008.25,BarStatus.VALID,State.QUIET,1.52,14.02,"1.50",List.of(),false),"STRUCTURE");reason(check(CCS,true,42,6008.00,BarStatus.VALID,State.QUIET,1.52,14.02,"1.50",List.of(),false),null);}
    @Test void M6(){deterioration(check(CCS,true,42,6020,BarStatus.VALID,State.BUILDING_OBSERVED,.70,14.02,"1.50",List.of(),false),"CUSHION");}
    @Test void H10(){
        var before=check(PCS,true,41,5978,BarStatus.VALID,State.QUIET,.70,14.02,"1.50",List.of(),false);
        reason(before,null);
        var bars=bars(42,5978,BarStatus.VALID);var at=end(day,36);var d=new Delivery(at,at.plusSeconds(20),5979,5980,5978,5979,true);bars.set(35,new BarCheck(at,BarStatus.VALID,d.available(),d));
        var reference=new Vix(14.02,at,at.plusSeconds(20),true);var now=new Vix(14.74,end(day,42),end(day,42).plusSeconds(20),true);
        double ruler=6000*.1402/Math.sqrt(19656);var v=volatility(day,List.of(reference,now),bars,42,-1,ruler,displacement(bars,1,42,6,-1,ruler));
        assertEquals(Volatility.Y,v.state());var classification=classifyDetailed(Variant.EP_F,true,Price.NONE,v.state(),Add.NEUTRAL,true);assertEquals(State.BUILDING_OBSERVED,classification.state());
        var observed=new SideView(PCS,true,Price.NONE,v,null,classification.state(),classification,null,null,null,null,false,false,List.of());
        var after=check(PCS,true,42,bars,observed,.70,"1.50",List.of(),false);deterioration(after,"CUSHION");
        assertEquals(23/(6000*.1402/Math.sqrt(19656)*Math.sqrt(36)),after.cushion(),1e-12);
    }}
