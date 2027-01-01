package com.tradeevo.strategies.spxv002;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.function.Consumer;

import com.tradeevo.execution.FillLedger;
import com.tradeevo.pricing.OptionType;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.strategies.spxv001.Execution;
import com.tradeevo.strategies.spxv001.SessionInputs.*;
import com.tradeevo.strategies.spxv001.V001Session;
import com.tradeevo.strategies.spxv001.Valuations.*;
import org.junit.jupiter.api.Test;

import static com.tradeevo.strategies.spxv002.TradingDecisions.ExitReason.*;
import static com.tradeevo.strategies.spxv002.V002Inputs.*;
import static org.junit.jupiter.api.Assertions.*;

/**
 * EXP-V002-A controlled verification (protocol section 13.3): the same scenario run frozen and under each arm.
 * Market shapes follow the frozen V002 lifecycle examples; nothing here reads historical data.
 */
class V002ExpAExitArmTest {

    @org.junit.jupiter.api.AfterEach void writeForF13(org.junit.jupiter.api.TestInfo info) throws java.io.IOException {
        F13Dump.journals(getClass().getSimpleName() + "." + info.getTestMethod().orElseThrow().getName());
    }
    final CalendarDay day = new CalendarDay(LocalDate.of(2000,1,3),Day.NORMAL);
    final SpreadDirection PCS = SpreadDirection.BULL_PUT;

    private static BigDecimal bd(String x) { return new BigDecimal(x); }
    private Instant t(String time) { return day.at(LocalTime.parse(time)); }

    final class Fixture {
        final V002Journal journal = new V002Journal();
        final List<Execution.Order> orders = new ArrayList<>();
        final List<Object> pending = new ArrayList<>();
        final V002Session session;
        final Series series = new Series("fixture",day.date());
        final Pair pair = new Pair(series,PCS,bd("5955"),bd("5945"));
        long runtime, provider;

        /** A null arm is the frozen session, constructed without any experiment. */
        Fixture(ExitArm arm) {
            F13Dump.opened(journal);
            var port = new Execution() {
                @Override public void submit(Order order) { orders.add(order); }
                @Override public void cancel(Order order, Instant at) {}
            };
            session = new V002Session(new SessionContext(day,LocalTime.of(16,0),null,"fixture"),
                    new V002Journal.Identity("V002","r5",V002Session.SOURCE_COMMIT,"fixture","supplied-model",Map.of(),
                            Variant.EP_F,V002Journal.effectiveParameters()),
                    Evidence.CONTROLLED,new Designation("ADD","SPY",t("09:00"),Evidence.CONTROLLED),List.of(),null,port,journal,
                    arm == null ? null : new FixedEntry.Experiment(arm,null));
            for (int j = 1; j <= 78; j++) {
                var at = end(day,j);
                pending.add(new Delivery(at,at.plusSeconds(20),6000,6000,5976,6000,true));
                pending.add(new Vix(14.02,at,at.plusSeconds(10),true));
                var add = BigDecimal.valueOf(j == 1 ? -1000 : j == 2 ? -500 : j % 2 == 0 ? -750 : -760);
                pending.add(read(Symbol.ADD,j,add,at,at.plusSeconds(5),null));
                pending.add(read(Symbol.SPY,j,bd("1000000"),at,at.plusSeconds(40),new Interval(end(day,j - 1),at)));
            }
            qualify();
            var at = end(day,30).plusSeconds(20);
            pending.add(new Listing(series,OptionType.PUT,Set.of(pair.shortStrike(),pair.longStrike()),at));
            mark(30,"1.08");
        }
        /** EXP-V002-A-Q1 F1: the parent cases run with VIX-Q1 qualifying the supplied VIX rows. */
        private void qualify() {
            var rows = pending.stream().filter(Vix.class::isInstance).map(Vix.class::cast).toList();
            pending.removeIf(Vix.class::isInstance);
            pending.addAll(com.tradeevo.strategies.spxv001.VixQ1.apply(rows));
        }
        Reading read(Symbol symbol, int slot, BigDecimal value, Instant at, Instant available, Interval interval) {
            String id = symbol + "-" + slot;
            return new Reading(day.date(),symbol,symbol.name(),new NativeKey(id.getBytes(java.nio.charset.StandardCharsets.UTF_8)),at,
                    interval == null ? Semantics.INSTANT : Semantics.INTERVAL,interval,id,0,null,Origin.AUTOMATED,
                    ClockStatus.SYNCHRONIZED,at,at,available,slot,true,value,value.toPlainString(),Evidence.CONTROLLED);
        }
        void mark(int slot, String price) {
            var at = end(day,slot);
            var available = at.plusSeconds(20);
            pending.add(new Snapshot(at,available,Source.MODEL,Map.of(pair,
                    new com.tradeevo.strategies.spxv001.Valuations.Value(bd(price),available,true)),Map.of(),"model-" + slot));
        }
        void absent(int... slots) { for (int slot : slots) pending.removeIf(o -> o instanceof BarEvent b && b.end().equals(end(day,slot))); }
        void bar(int slot, double close) {
            absent(slot);
            var at = end(day,slot);
            pending.add(new Delivery(at,at.plusSeconds(20),close,close + 1,close - 1,close,true));
        }
        Instant available(Object item) {
            if (item instanceof BarEvent b) return b.available();
            if (item instanceof Vix v) return v.available();
            if (item instanceof Reading r) return r.available();
            if (item instanceof Listing l) return l.available();
            if (item instanceof Snapshot s) return s.completed();
            return ((Execution.Event) item).available();
        }
        void advance(Instant through) {
            var due = pending.stream().filter(o -> !available(o).isAfter(through)).sorted(Comparator.comparing(this::available)).toList();
            List<V002Session.Receipt> receipts = new ArrayList<>();
            for (Object item : due) receipts.add(new V002Session.Receipt(available(item),++runtime,Evidence.CONTROLLED,item,item));
            pending.removeAll(due);
            session.advanceTo(through,receipts);
        }
        void check(int slot) { advance(cutoff(day,slot)); }
        V002Session.DecisionSnapshot snap(int slot) {
            return session.snapshots().stream().filter(s -> s.nominal().equals(end(slot))).findFirst().orElseThrow();
        }
        TradingDecisions.ExitCheck exit(int slot) { return snap(slot).exit(); }
        String status(int slot, String rule) {
            return exit(slot).evaluated().stream().filter(e -> e.rule().equals(rule)).findFirst().orElseThrow().status();
        }
        void open() {
            check(30);
            var order = orders.getFirst();
            List<FillLedger.Fill<Leg>> fills = new ArrayList<>();
            Map<Leg,Integer> quantities = new LinkedHashMap<>();
            var time = t("12:01:30");
            for (var leg : order.legs()) {
                var price = leg.leg().strike().equals(pair.shortStrike()) ? bd("3.08") : bd("2.00");
                fills.add(new FillLedger.Fill<>("entry-" + leg.leg().strike(),order.id(),leg.leg(),leg.quantity(),price,time));
                quantities.put(leg.leg(),Math.abs(leg.quantity()));
            }
            pending.add(new Execution.Report(++provider,order.id(),Execution.Status.FILLED,time,time,fills,quantities,bd("3.00")));
            advance(time);
            assertEquals(V001Session.State.IN_POSITION,session.state());
        }
        /** Every closing order stays unfilled until the close. */
        void zeroUntilClose() {
            Instant close = t("16:00");
            for (int guard = 0; guard < 50; guard++) {
                int index = orders.size() - 1;
                var order = orders.get(index);
                Instant due = order.validUntil().isBefore(close) ? order.validUntil() : close;
                advance(due);
                var final_ = due.equals(close) ? t("16:00:10") : due.plusSeconds(20);
                pending.add(new Execution.Report(++provider,order.id(),Execution.Status.CANCELLED,final_,final_,List.of(),Map.of(),BigDecimal.ZERO));
                advance(final_);
                assertTrue(orders.getLast().submitted().isBefore(close));
                if (orders.size() == index + 1) return;
            }
            fail("Unexpected retry count");
        }
        void settle(String spot) {
            var at = t("16:00:20");
            pending.add(new Execution.Settlement(++provider,series,bd(spot),t("16:00"),at,Execution.SettlementSource.OFFICIAL));
            advance(at);
        }
        List<String> closing() {
            return orders.stream().filter(o -> o.action() == Execution.Action.BUY_TO_CLOSE)
                    .map(o -> o.id() + " " + o.submitted() + " " + o.validUntil() + " " + o.legs()).toList();
        }
        String outcome() {
            var closure = session.closure();
            return closure == null ? "OPEN " + session.state()
                    : closure.reason() + " " + closure.debit().stripTrailingZeros().toPlainString();
        }
    }

    private Fixture run(ExitArm arm, Consumer<Fixture> scenario) {
        var fixture = new Fixture(arm);
        scenario.accept(fixture);
        return fixture;
    }

    /** Case 1: without suppression the experiment arm is indistinguishable from the frozen session. */
    @Test void a0PreservesTheFrozenStack() {
        List<Consumer<Fixture>> scenarios = List.of(
                f -> { f.bar(42,5969); f.mark(42,"4.40"); f.open(); f.check(42); f.zeroUntilClose(); f.settle("5951.00"); },
                f -> { f.bar(42,5969); f.mark(42,"4.40"); f.open(); f.check(42); },
                f -> { f.absent(37,38,39,40); f.mark(40,"0.10"); f.open(); f.check(40); },
                f -> { f.mark(31,"0.10"); f.open(); f.check(31); },
                f -> { f.open(); f.check(75); },
                f -> { f.bar(76,5958); f.mark(76,"1.90"); f.open(); f.check(76); });
        for (var scenario : scenarios) {
            var frozen = run(null,scenario);
            var control = run(ExitArm.A0_CONTROL,scenario);
            assertEquals(frozen.closing(),control.closing());
            assertEquals(frozen.session.snapshots(),control.session.snapshots());
        }
    }

    /** Case 2 and 4a: with no suppressed condition the treatment equals the control. */
    @Test void suppressionIsIsolatedWhenTheConditionNeverHolds() {
        Consumer<Fixture> quiet = f -> { f.open(); f.check(75); f.check(76); f.settle("5978.10"); };
        var control = run(ExitArm.A0_CONTROL,quiet);
        for (var arm : List.of(ExitArm.A1_NO_R2,ExitArm.A2_NO_HARVEST)) {
            var treated = run(arm,quiet);
            assertEquals(control.closing(),treated.closing());
            assertEquals(control.outcome(),treated.outcome());
            for (int slot = 31; slot <= 76; slot++) {
                var a = control.exit(slot);
                var b = treated.exit(slot);
                assertEquals(a.reason(),b.reason());
                assertEquals(a.fired(),b.fired());
                assertEquals(a.cushion(),b.cushion());
                assertEquals(a.debit(),b.debit());
                assertEquals(a.hold(),b.hold());
                assertEquals(control.snap(slot).sides(),treated.snap(slot).sides());
            }
            String rule = arm == ExitArm.A1_NO_R2 ? "R2" : "H";
            assertEquals(arm == ExitArm.A2_NO_HARVEST ? "NOT_EVALUABLE" : "SUPPRESSED_CONDITION_FALSE",treated.status(40,rule));
        }
        assertEquals("SETTLED_LATE_HOLD 0",control.outcome());
    }

    /** Case 3a: R2 with a deterioration co-trigger substitutes the reason at the same check. */
    @Test void r2AndR3CoTriggerSubstitution() {
        Consumer<Fixture> scenario = f -> { f.bar(42,5969); f.open(); f.check(42); };
        var control = run(ExitArm.A0_CONTROL,scenario);
        var treated = run(ExitArm.A1_NO_R2,scenario);
        assertEquals(List.of(EXIT_DEEP_BREAK,EXIT_DETERIORATION),control.exit(42).fired());
        assertEquals(List.of(EXIT_DETERIORATION),treated.exit(42).fired());
        assertEquals(EXIT_DETERIORATION,treated.exit(42).reason());
        assertEquals("SUPPRESSED_CONDITION_TRUE",treated.status(42,"R2"));
        assertEquals("FIRED",control.status(42,"R2"));
        assertEquals(control.closing(),treated.closing());
    }

    /** Case 3b: a higher rule exits identically; only the co-trigger record differs. */
    @Test void r1AndR2SuppressedConditionIsDiagnosticOnly() {
        Consumer<Fixture> scenario = f -> { f.bar(42,5969); f.mark(42,"4.40"); f.open(); f.check(42); };
        var control = run(ExitArm.A0_CONTROL,scenario);
        var treated = run(ExitArm.A1_NO_R2,scenario);
        assertEquals(EXIT_SURVIVAL_CAP,control.exit(42).reason());
        assertEquals(EXIT_SURVIVAL_CAP,treated.exit(42).reason());
        assertTrue(control.exit(42).fired().contains(EXIT_DEEP_BREAK));
        assertFalse(treated.exit(42).fired().contains(EXIT_DEEP_BREAK));
        assertEquals("SUPPRESSED_CONDITION_TRUE",treated.status(42,"R2"));
        assertEquals(control.closing(),treated.closing());
    }

    /** Case 3c and 7: R2 alone without a mark, then recovery; A1 does nothing and exits later by another rule. */
    @Test void r2AloneThenRecoveryExitsLaterByTheFirstActiveRule() {
        Consumer<Fixture> scenario = f -> { drift(f); f.bar(58,6000); f.mark(58,"0.10"); f.open(); };
        var control = run(ExitArm.A0_CONTROL,scenario);
        var treated = run(ExitArm.A1_NO_R2,scenario);
        int first = 31;
        while (control.session.state() == V001Session.State.IN_POSITION) control.check(first++);
        int trigger = first - 1;
        assertEquals(List.of(EXIT_DEEP_BREAK),control.exit(trigger).fired(),"fixture must produce R2 alone");
        for (int slot = 31; slot <= trigger; slot++) treated.check(slot);
        assertNull(treated.exit(trigger).reason());
        assertEquals(V001Session.State.IN_POSITION,treated.session.state());
        assertTrue(treated.exit(trigger).markUnavailable());
        assertEquals("NOT_EVALUABLE",treated.status(trigger,"R1"));
        assertEquals("SUPPRESSED_CONDITION_TRUE",treated.status(trigger,"R2"));
        int later = trigger + 1;
        while (treated.session.state() == V001Session.State.IN_POSITION) treated.check(later++);
        assertNotEquals(EXIT_DEEP_BREAK,treated.exit(later - 1).reason());
        assertTrue(later - 1 > trigger);
    }

    /** Slow decline that reaches the deep cushion without a burst, hot tape or deterioration gate. */
    private void drift(Fixture f) {
        for (int slot = 31; slot <= 57; slot++) f.bar(slot,6000 - 1.6 * (slot - 30));
    }

    /** Case 4b: harvest suppression raises no order and later rules act normally. */
    @Test void harvestSuppression() {
        Consumer<Fixture> scenario = f -> { f.mark(31,"0.10"); f.open(); f.check(31); };
        assertEquals(EXIT_HARVEST,run(ExitArm.A0_CONTROL,scenario).exit(31).reason());
        var treated = run(ExitArm.A2_NO_HARVEST,scenario);
        assertNull(treated.exit(31).reason());
        assertTrue(treated.closing().isEmpty());
        assertEquals("SUPPRESSED_CONDITION_TRUE",treated.status(31,"H"));
        treated.bar(42,5969);
        treated.check(42);
        assertEquals(EXIT_DEEP_BREAK,treated.exit(42).reason());
    }

    /** Case 4c: a higher rule and harvest both true; only the co-trigger record differs. */
    @Test void higherRuleWinsOverASuppressedHarvest() {
        Consumer<Fixture> scenario = f -> { f.bar(42,5969); f.mark(42,"0.10"); f.open(); f.check(42); };
        var control = run(ExitArm.A0_CONTROL,scenario);
        var treated = run(ExitArm.A2_NO_HARVEST,scenario);
        assertEquals(EXIT_DEEP_BREAK,control.exit(42).reason());
        assertEquals(EXIT_DEEP_BREAK,treated.exit(42).reason());
        assertTrue(control.exit(42).fired().contains(EXIT_HARVEST));
        assertEquals(control.exit(42).fired().stream().filter(r -> r != EXIT_HARVEST).toList(),treated.exit(42).fired());
        assertEquals("SUPPRESSED_CONDITION_TRUE",treated.status(42,"H"));
        assertEquals(control.closing(),treated.closing());
    }

    /** Case 5: the comparator never closes; debits follow the settlement formula. */
    @Test void holdComparatorSettlement() {
        for (String[] expected : new String[][] {{"5978.10","0"},{"5950.00","5"},{"5900.00","10"}}) {
            var f = run(ExitArm.A3_HOLD,x -> { x.bar(42,5940); x.mark(42,"9.00"); x.open(); x.check(75); x.check(76); x.settle(expected[0]); });
            assertTrue(f.closing().isEmpty());
            assertEquals("SETTLED_HOLD_COMPARATOR " + expected[1],f.outcome());
            assertEquals("SUPPRESSED_CONDITION_TRUE",f.status(42,"R2"));
            assertEquals("SUPPRESSED_CONDITION_TRUE",f.status(42,"R1"));
            // Price has recovered by 15:45, so the frozen late rule would have held.
            assertEquals("SUPPRESSED_CONDITION_FALSE",f.status(75,"L"));
            assertNull(f.exit(76).reason());
        }
    }

    /** Cases 6 and 14: unfilled closing orders expire, are resubmitted and settle with the trigger reason. */
    @Test void unfilledClosesSettleWithTheTriggerReason() {
        Map<ExitArm,String> expected = Map.of(ExitArm.A0_CONTROL,"EXIT_DEEP_BREAK_SETTLED 4",
                ExitArm.A1_NO_R2,"EXIT_DETERIORATION_SETTLED 4",ExitArm.A2_NO_HARVEST,"EXIT_DEEP_BREAK_SETTLED 4");
        expected.forEach((arm,outcome) -> {
            var f = run(arm,x -> { x.bar(42,5969); x.open(); x.check(42); x.zeroUntilClose(); x.settle("5951.00"); });
            assertEquals(outcome,f.outcome());
            assertTrue(f.closing().size() > 1);
        });
    }

    /** Case 14: a late exit with no eligible mark until 16:00 expires, is resubmitted and settles. */
    @Test void lateExitWithoutAMarkSettles() {
        for (var arm : List.of(ExitArm.A0_CONTROL,ExitArm.A1_NO_R2,ExitArm.A2_NO_HARVEST)) {
            var f = run(arm,x -> { x.bar(76,5958); x.open(); x.check(75); x.check(76); x.zeroUntilClose(); x.settle("5951.00"); });
            assertTrue(f.exit(76).markUnavailable());
            assertEquals("EXIT_DEEP_BREAK_SETTLED 4",f.outcome(),arm.name());
        }
    }

    /** Case 8a: HOLD at 15:45 and a deep break at 15:50 exit in A0, A1 and A2. */
    @Test void lateDeepBreakIsRetained() {
        for (var arm : List.of(ExitArm.A0_CONTROL,ExitArm.A1_NO_R2,ExitArm.A2_NO_HARVEST)) {
            var f = run(arm,x -> { x.bar(76,5958); x.mark(76,"1.90"); x.open(); x.check(75); x.check(76); });
            assertTrue(f.exit(75).hold());
            assertEquals(EXIT_DEEP_BREAK,f.exit(76).reason(),arm.name());
            assertEquals("FIRED",f.status(76,"R2"));
        }
    }

    /** Case 8b: a non-valid 15:50 bar exits in A0 to A2; the comparator takes no action. */
    @Test void lateDataExit() {
        Consumer<Fixture> scenario = f -> { f.absent(76); f.mark(76,"0.06"); f.open(); f.check(75); f.check(76); };
        for (var arm : List.of(ExitArm.A0_CONTROL,ExitArm.A1_NO_R2,ExitArm.A2_NO_HARVEST))
            assertEquals(EXIT_LATE_DATA,run(arm,scenario).exit(76).reason(),arm.name());
        var held = run(ExitArm.A3_HOLD,scenario);
        assertNull(held.exit(76).reason());
        assertTrue(held.closing().isEmpty());
    }

    /** Case 13: the underlying data gap exits in A0 to A2 and is only recorded by the comparator. */
    @Test void underlyingGap() {
        Consumer<Fixture> scenario = f -> { f.absent(37,38,39,40); f.open(); f.check(40); };
        for (var arm : List.of(ExitArm.A0_CONTROL,ExitArm.A1_NO_R2,ExitArm.A2_NO_HARVEST))
            assertEquals(EXIT_DATA_GAP,run(arm,scenario).exit(40).reason(),arm.name());
        var held = run(ExitArm.A3_HOLD,scenario);
        assertNull(held.exit(40).reason());
        assertEquals("SUPPRESSED_CONDITION_TRUE",held.status(40,"D"));
    }

    @Test void onlyControlledEvidenceMayOmitARecordedEntry() {
        assertThrows(IllegalArgumentException.class,() -> new V002Session(new SessionContext(day,LocalTime.of(16,0),null,"fixture"),
                new V002Journal.Identity("V002","r5",V002Session.SOURCE_COMMIT,"fixture","supplied-model",Map.of(),
                        Variant.E0_H,V002Journal.effectiveParameters()),
                Evidence.MODELED,null,List.of(),null,null,new V002Journal(),new FixedEntry.Experiment(ExitArm.A1_NO_R2,null)));
    }
}
