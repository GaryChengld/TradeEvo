package com.tradeevo.strategies.spxv002;

import static com.tradeevo.strategies.spxv002.TradingDecisions.ExitReason.*;
import static com.tradeevo.strategies.spxv002.V002Inputs.*;
import static org.junit.jupiter.api.Assertions.*;

import java.io.IOException;
import java.math.BigDecimal;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import com.tradeevo.strategies.spxv001.Execution;
import com.tradeevo.strategies.spxv001.SessionInputs;
import com.tradeevo.strategies.spxv001.SessionInputs.Vix;
import com.tradeevo.strategies.spxv001.V001Session;
import com.tradeevo.strategies.spxv001.Valuations;
import com.tradeevo.strategies.spxv001.Valuations.Snapshot;
import com.tradeevo.strategies.spxv001.Valuations.Source;
import com.tradeevo.strategies.spxv001.VixQ1;
import org.junit.jupiter.api.Test;

/**
 * EXP-V002-A-Q1 frozen protocol section 8, fixtures F2 to F10, on the exit-arm fixture. F1 is
 * {@link V002ExpAExitArmTest}, whose VIX rows pass through VIX-Q1. F13: with -Dexpaq1.dump=file every outcome is
 * appended to the file, and two separate processes must write the same content.
 */
class ExpAQ1FixturesTest {

    @org.junit.jupiter.api.AfterEach void writeForF13(org.junit.jupiter.api.TestInfo info) throws java.io.IOException {
        F13Dump.journals(getClass().getSimpleName() + "." + info.getTestMethod().orElseThrow().getName());
    }
    private static final List<ExitArm> RULE_ARMS = List.of(ExitArm.A0_CONTROL,ExitArm.A1_NO_R2,ExitArm.A2_NO_HARVEST);
    /** Outside [5, 100], so VIX-Q1 rejects it. */
    private static final double BAD = 250.0;

    private final V002ExpAExitArmTest base = new V002ExpAExitArmTest();

    /** A fixture whose listed slots carry other raw VIX values, requalified by VIX-Q1 as a whole session. */
    private V002ExpAExitArmTest.Fixture fixture(ExitArm arm, Map<Integer,Double> raw) {
        var f = base.new Fixture(arm);
        List<Vix> rows = new ArrayList<>();
        for (int slot = 1; slot <= 78; slot++) {
            var at = end(base.day,slot);
            rows.add(new Vix(raw.getOrDefault(slot,14.02),at,at.plusSeconds(10),true));
        }
        f.pending.removeIf(Vix.class::isInstance);
        f.pending.addAll(VixQ1.apply(rows));
        return f;
    }

    /** Every VIX label inside the 10-minute window of a check is rejected. */
    private static Map<Integer,Double> unavailableAt(int slot) {
        return Map.of(slot - 2,BAD,slot - 1,BAD,slot,BAD);
    }

    private static void record(String name, V002ExpAExitArmTest.Fixture f) {
        String file = System.getProperty("expaq1.dump");
        if (file == null) return;
        var text = new StringBuilder(name).append(' ').append(f.session.state()).append(' ').append(f.outcome())
                .append(' ').append(f.closing());
        for (var s : f.session.snapshots()) if (s.exit() != null) text.append(' ').append(s.nominal()).append(':')
                .append(s.exit().reason()).append(s.exit().evaluated()).append(s.exit().cushion()).append(s.exit().debit());
        try {
            Files.writeString(Path.of(file),text.append('\n'),StandardOpenOption.CREATE,StandardOpenOption.APPEND);
        } catch (IOException e) {
            throw new java.io.UncheckedIOException(e);
        }
    }

    @Test void f2AnEarlierEligibleReadingReplacesARejectedOne() {
        for (var arm : RULE_ARMS) {
            var f = fixture(arm,Map.of(40,55.5));
            f.mark(40,"1.08");
            f.open();
            f.check(40);
            assertEquals(14.02,f.snap(40).currentVix().value());
            assertEquals(end(base.day,39),f.snap(40).currentVix().observed());
            assertNull(f.exit(40).reason());
            assertTrue(f.exit(40).evaluated().stream().allMatch(r -> !"NOT_EVALUABLE".equals(r.status())
                    || r.rule().equals("L")),() -> f.exit(40).evaluated().toString());
            record("F2 " + arm,f);
        }
    }

    @Test void f3aWithoutVixAnEligibleSnapshotStillDrivesR1AndHarvest() {
        for (var arm : RULE_ARMS) {
            var f = fixture(arm,unavailableAt(40));
            f.mark(40,"1.08");
            f.open();
            f.check(40);
            assertNull(f.snap(40).currentVix());
            assertNotNull(f.exit(40).debit());
            assertEquals("NO_TRIGGER",f.status(40,"R1"));
            assertEquals(arm == ExitArm.A1_NO_R2 ? "SUPPRESSED_CONDITION_FALSE" : "NO_TRIGGER",f.status(40,"R2"));
            assertTrue(List.of("NO_TRIGGER","SUPPRESSED_CONDITION_FALSE").contains(f.status(40,"H")));
            record("F3a " + arm,f);
        }
    }

    @Test void f3bWithoutVixOrMarkNothingExitsForTheMissingVix() {
        for (var arm : RULE_ARMS) {
            var f = fixture(arm,unavailableAt(40));
            f.open();
            f.check(40);
            assertNull(f.exit(40).debit());
            assertTrue(f.exit(40).markUnavailable());
            assertEquals("NOT_EVALUABLE",f.status(40,"R1"));
            assertNull(f.exit(40).reason());
            assertTrue(f.closing().isEmpty());
            record("F3b " + arm,f);
        }
    }

    /** A slow decline that reaches the deep cushion without a burst, hot tape or deterioration gate. */
    private static void drift(V002ExpAExitArmTest.Fixture f, int through) {
        for (int slot = 31; slot <= through; slot++) f.bar(slot,6000 - 1.6 * (slot - 30));
    }

    @Test void f4aWithoutVixTheDeepBreakFiresInA0AndA2AndIsOnlyLoggedInA1() {
        var probe = fixture(ExitArm.A0_CONTROL,Map.of());
        drift(probe,57);
        probe.open();
        int slot = 30;
        while (probe.session.state() == V001Session.State.IN_POSITION) probe.check(++slot);
        int trigger = slot;
        assertEquals(List.of(EXIT_DEEP_BREAK),probe.exit(trigger).fired(),"the decline must reach R2 alone");
        for (var arm : RULE_ARMS) {
            var f = fixture(arm,unavailableAt(trigger));
            drift(f,trigger);
            f.mark(trigger,"1.08");
            f.open();
            for (int s = 31; s <= trigger; s++) f.check(s);
            assertNull(f.snap(trigger).currentVix());
            assertTrue(f.snap(trigger).activity() <= 1.50,() -> "activity " + f.snap(trigger).activity());
            if (arm == ExitArm.A1_NO_R2) {
                assertEquals("SUPPRESSED_CONDITION_TRUE",f.status(trigger,"R2"));
                assertNull(f.exit(trigger).reason());
                assertTrue(f.closing().isEmpty());
            } else {
                assertEquals(EXIT_DEEP_BREAK,f.exit(trigger).reason(),arm.name());
                assertEquals(1,f.closing().size());
            }
            record("F4a " + arm,f);
        }
    }

    @Test void f4bHighActivityFiresDeteriorationInA1WithoutVix() {
        var f = fixture(ExitArm.A1_NO_R2,unavailableAt(40));
        f.bar(40,5925);
        f.mark(40,"1.08");
        f.open();
        f.check(40);
        assertTrue(f.snap(40).activity() > 1.50,() -> "activity " + f.snap(40).activity());
        assertEquals(EXIT_DETERIORATION,f.exit(40).reason());
        assertEquals("SUPPRESSED_CONDITION_TRUE",f.status(40,"R2"));
        record("F4b",f);
    }

    @Test void f4cTheSurvivalCapFiresWithoutVix() {
        for (var arm : RULE_ARMS) {
            var f = fixture(arm,unavailableAt(40));
            f.mark(40,"4.40");
            f.open();
            f.check(40);
            assertEquals(EXIT_SURVIVAL_CAP,f.exit(40).reason(),arm.name());
            record("F4c " + arm,f);
        }
    }

    @Test void f4dTheDataGapExitFiresWithoutVix() {
        for (var arm : RULE_ARMS) {
            var f = fixture(arm,unavailableAt(40));
            f.absent(37,38,39,40);
            f.open();
            f.check(40);
            assertEquals(EXIT_DATA_GAP,f.exit(40).reason(),arm.name());
            record("F4d " + arm,f);
        }
    }

    @Test void f5AfterTheControlsHarvestA2UsesOnlyQualifiedReadings() {
        var control = fixture(ExitArm.A0_CONTROL,Map.of(40,55.5));
        control.mark(31,"0.10");
        control.open();
        control.check(31);
        assertEquals(EXIT_HARVEST,control.exit(31).reason());
        var f = fixture(ExitArm.A2_NO_HARVEST,Map.of(40,55.5));
        f.mark(31,"0.10");
        f.mark(40,"1.08");
        f.open();
        f.check(31);
        assertEquals("SUPPRESSED_CONDITION_TRUE",f.status(31,"H"));
        f.check(40);
        assertEquals(end(base.day,39),f.snap(40).currentVix().observed());
        assertEquals(14.02,f.snap(40).currentVix().value());
        assertTrue(f.session.snapshots().stream().noneMatch(s -> s.currentVix() != null
                && s.currentVix().value() > 100));
        record("F5",f);
    }

    @Test void f6WithoutVixAt1545TheFrozenLateDecisionApplies() {
        for (var arm : RULE_ARMS) {
            var f = fixture(arm,unavailableAt(75));
            f.open();
            f.check(75);
            assertNull(f.snap(75).currentVix());
            assertFalse(f.exit(75).hold());
            assertEquals(EXIT_TIME,f.exit(75).reason(),arm.name());
            record("F6 " + arm,f);
        }
    }

    @Test void f7EveryOutcomeAfterALateHold() {
        record Case(String name, java.util.function.Consumer<V002ExpAExitArmTest.Fixture> setup,
                    TradingDecisions.ExitReason reason) {}
        var cases = List.of(
                new Case("R1",f -> f.mark(76,"4.40"),EXIT_SURVIVAL_CAP),
                new Case("LATE_DATA",f -> f.absent(76),EXIT_LATE_DATA),
                new Case("DEEP_BREAK",f -> { f.bar(76,5958); f.mark(76,"1.90"); },EXIT_DEEP_BREAK),
                new Case("HOLD",f -> {},null));
        for (var scenario : cases) for (var arm : RULE_ARMS) {
            var f = fixture(arm,Map.of());
            scenario.setup().accept(f);
            f.open();
            f.check(75);
            assertTrue(f.exit(75).hold(),arm.name());
            f.check(76);
            assertEquals(scenario.reason(),f.exit(76).reason(),scenario.name() + " " + arm);
            record("F7 " + scenario.name() + " " + arm,f);
        }
    }

    @Test void f8TheHoldComparatorOrdersNothingWhateverIsMissing() {
        var f = fixture(ExitArm.A3_HOLD,Map.of(40,BAD,41,BAD,42,BAD));
        f.bar(42,5969);
        f.open();
        f.check(42);
        assertTrue(f.closing().isEmpty());
        assertNull(f.exit(42).reason());
        f.settle("5978.10");
        assertEquals("SETTLED_HOLD_COMPARATOR",f.session.closure().reason().name());
        assertTrue(f.closing().isEmpty());
        record("F8",f);
    }

    @Test void f9AnAbnormalExposureActivatesTheSafeguardInTheHoldComparator() {
        var f = fixture(ExitArm.A3_HOLD,Map.of());
        f.check(30);
        var order = f.orders.getFirst();
        var leg = order.legs().getFirst();
        var time = base.day.at(LocalTime.of(12,1,30));
        f.pending.add(new Execution.Report(++f.provider,order.id(),Execution.Status.CANCELLED,time,time,
                List.of(new com.tradeevo.execution.FillLedger.Fill<>("one-leg",order.id(),leg.leg(),leg.quantity(),
                        new BigDecimal("3.08"),time)),Map.of(leg.leg(),1),new BigDecimal("1.50")));
        f.advance(time);
        assertEquals(V001Session.State.EXCEPTION,f.session.state());
        assertTrue(f.orders.size() > 1,"the safeguard must submit its flattening order");
        assertNotEquals(Execution.Action.SELL_LIMIT,f.orders.getLast().action());
        record("F9",f);
        var abnormal = new HistoricalRun.Result(null,null,HistoricalRun.Status.COMPLETED,null,null,
                f.session.state(),null,null,null,0,null,null);
        var refused = assertThrows(IllegalStateException.class,() -> requireUsable(abnormal));
        assertTrue(refused.getMessage().startsWith("STOP"),refused.getMessage());
    }

    /** The launcher's abnormal-result rule lives in the launcher package. */
    private static void requireUsable(HistoricalRun.Result result) {
        try {
            var method = Class.forName("com.tradeevo.strategies.spxv001.ExpAReplay").getDeclaredMethod("requireUsable",
                    ExitArm.class,java.time.LocalDate.class,boolean.class,HistoricalRun.Result.class);
            method.setAccessible(true);
            method.invoke(null,ExitArm.A3_HOLD,java.time.LocalDate.of(2000,1,3),true,result);
        } catch (java.lang.reflect.InvocationTargetException e) {
            throw (RuntimeException) e.getCause();
        } catch (ReflectiveOperationException e) {
            throw new IllegalStateException(e);
        }
    }

    @Test void f12ANoTradeSessionHasNoEntryNoOrderAndNoOutcomeInAnyArm() {
        for (var arm : ExitArm.values()) {
            var f = fixture(arm,Map.of());
            f.pending.removeIf(com.tradeevo.strategies.spxv001.Valuations.Listing.class::isInstance);
            for (int slot = 30; slot <= 49; slot++) f.check(slot);
            f.settle("5978.10");
            assertTrue(f.orders.isEmpty(),arm.name());
            assertEquals(V001Session.State.DONE_NO_TRADE,f.session.state(),arm.name());
            assertNull(f.session.closure(),arm.name());
            record("F12 " + arm,f);
        }
    }

    @Test void f10TheSnapshotAgeBoundaryIsInclusiveAt300Seconds() {
        var at = end(base.day,40);
        var age = SessionInputs.Timing.R4.valuationAge();
        assertEquals(java.time.Duration.ofSeconds(300),age);
        for (var seconds : List.of(300L,301L)) {
            var observed = at.minusSeconds(seconds);
            var snapshot = new Snapshot(observed,observed,Source.MODEL,Map.of(),Map.of(),"model");
            var chosen = Valuations.snapshotAt(List.of(snapshot),at,at.plusSeconds(60),age,Source.MODEL).snapshot();
            assertEquals(seconds == 300,chosen != null,"age " + seconds);
            F13Dump.outcome("F10-" + seconds,chosen);
        }
    }
}
