package com.tradeevo.strategies.spxv002;

import static com.tradeevo.strategies.spxv002.TradingDecisions.ExitReason;
import static com.tradeevo.strategies.spxv002.PressureEvidence.State;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.List;

import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.strategies.spxv001.SessionInputs;
import com.tradeevo.strategies.spxv001.SessionInputs.BarStatus;
import com.tradeevo.strategies.spxv001.SessionInputs.Vix;
import com.tradeevo.strategies.spxv001.VixQ1;

import org.junit.jupiter.api.Test;

/** Frozen VIX-Q1 policy section 5, D9 and D10, on the frozen exit-rule fixtures. */
class VixQ1ExitExamplesTest {
    private final V002FrozenExitRuleExamplesTest exits = new V002FrozenExitRuleExamplesTest();

    private static Instant at(String time) {
        return LocalDate.of(2000, 1, 3).atTime(LocalTime.parse(time)).atZone(SessionInputs.EXCHANGE).toInstant();
    }

    private static Vix row(String label, double value) {
        return new Vix(value, at(label), at(label).plusSeconds(90), true);
    }

    private static Vix current(List<Vix> raw, String decision) {
        return SessionInputs.vixAt(VixQ1.apply(raw), at(decision).minusSeconds(600), at(decision).plusSeconds(60),
                at(decision).plusSeconds(60), false, ignored -> {});
    }

    /** An ordinary check of an open put spread with a valid price bar. */
    private TradingDecisions.ExitCheck open(Double vix, String debit) {
        State state = vix == null ? State.CONFLICTED_DATA : State.QUIET;
        return exits.check(SpreadDirection.BULL_PUT, true, 30, 6000, BarStatus.VALID, state, 0.70, vix, debit,
                exits.none(), false);
    }

    @Test void D9() {
        var selected = current(List.of(row("15:40", 14.02), row("15:44", 66.0)), "15:45");
        assertEquals(14.02, selected.value());
        var held = exits.late(5980, BarStatus.VALID, State.QUIET, selected.value(), "0.09", false, exits.none());
        assertTrue(held.hold());
        assertEquals(2.4056, held.lateCushion(), 1e-4);
        // Without the 15:40 row the only value in the window is rejected; an earlier, stale row is the reference.
        assertNull(current(List.of(row("15:00", 14.02), row("15:44", 66.0)), "15:45"));
        var unavailable = exits.late(5980, BarStatus.VALID, State.CONFLICTED_DATA, null, "0.02", false,
                exits.missingCurrentVix());
        assertEquals(ExitReason.EXIT_TIME, unavailable.reason());
    }

    @Test void D10() {
        assertNull(current(List.of(row("10:49", 16.0), row("10:59", 66.0)), "11:00"));
        var unavailable = open(null, "0.09");
        assertEquals(PressureEvidence.Volatility.U, unavailable.inputs().side().volatility().state());
        assertEquals(open(16.0, "0.09").cushion(), unavailable.cushion());
        var rules = unavailable.evaluated().stream().map(TradingDecisions.RuleEvaluation::rule).toList();
        assertTrue(rules.containsAll(List.of("R2", "R3")), rules::toString);
        assertTrue(unavailable.reason() == null || unavailable.reason() != ExitReason.EXIT_TIME);
        var noMark = open(null, null);
        assertTrue(noMark.markUnavailable());
        var statuses = noMark.evaluated().stream()
                .collect(java.util.stream.Collectors.toMap(TradingDecisions.RuleEvaluation::rule, r -> r));
        // R1 and the harvest are skipped; the session logs EXIT_CHECK_UNAVAILABLE for a markUnavailable check.
        assertEquals("NOT_EVALUABLE", statuses.get("R1").status());
        assertEquals("MARK_UNAVAILABLE", statuses.get("R1").detail());
        assertEquals("NOT_EVALUABLE", statuses.get("H").status());
        assertNull(noMark.debit());
    }
}
