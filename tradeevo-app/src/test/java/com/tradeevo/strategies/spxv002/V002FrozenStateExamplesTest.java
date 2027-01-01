package com.tradeevo.strategies.spxv002;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
import static com.tradeevo.strategies.spxv002.PressureEvidence.*;
import static com.tradeevo.strategies.spxv002.V002Inputs.Variant.*;

// Private source: frozen examples, O2 execution pending.
class V002FrozenStateExamplesTest {
    @Test void E1() {
        assertEquals(0, classifyDetailed(EP_F, false, null, null, null, false).row());
        assertEquals(State.CONFLICTED_DATA, classifyDetailed(EP_F, false, null, null, null, false).state());
        assertEquals(0, classifyDetailed(EP_F, false, null, null, null, true).row());
        assertEquals(State.CONFLICTED_DATA, classifyDetailed(EP_F, false, null, null, null, true).state());
        assertEquals(0, classifyDetailed(E0_F, false, null, null, null, false).row());
        assertEquals(State.CONFLICTED_DATA, classifyDetailed(E0_F, false, null, null, null, false).state());
        assertEquals(0, classifyDetailed(E0_F, false, null, null, null, true).row());
        assertEquals(State.CONFLICTED_DATA, classifyDetailed(E0_F, false, null, null, null, true).state());
    }

    @Test void E2() {
        assertEquals(1, classifyDetailed(EP_F, true, Price.P, Volatility.N, Add.NEUTRAL, false).row());
        assertEquals(State.BUILDING_OBSERVED, classifyDetailed(EP_F, true, Price.P, Volatility.N, Add.NEUTRAL, false).state());
    }

    @Test void E3() {
        assertEquals(1, classifyDetailed(EP_F, true, Price.NONE, Volatility.Y, Add.NEUTRAL, false).row());
        assertEquals(State.BUILDING_OBSERVED, classifyDetailed(EP_F, true, Price.NONE, Volatility.Y, Add.NEUTRAL, false).state());
    }

    @Test void E4() {
        assertEquals(1, classifyDetailed(EP_F, true, Price.B, Volatility.N, Add.CONFIRMATION, false).row());
        assertEquals(State.BUILDING_OBSERVED, classifyDetailed(EP_F, true, Price.B, Volatility.N, Add.CONFIRMATION, false).state());
    }

    @Test void E5() {
        assertEquals(1, classifyDetailed(E0_F, true, Price.B, Volatility.N, null, false).row());
        assertEquals(State.BUILDING_OBSERVED, classifyDetailed(E0_F, true, Price.B, Volatility.N, null, false).state());
    }

    @Test void E6() {
        assertEquals(2, classifyDetailed(EP_F, true, Price.B, Volatility.N, Add.MISSING, true).row());
        assertEquals(State.BUILDING_CONSERVATIVE, classifyDetailed(EP_F, true, Price.B, Volatility.N, Add.MISSING, true).state());
        assertEquals(2, classifyDetailed(EP_F, true, Price.B, Volatility.N, Add.INSUFFICIENT, true).row());
        assertEquals(State.BUILDING_CONSERVATIVE, classifyDetailed(EP_F, true, Price.B, Volatility.N, Add.INSUFFICIENT, true).state());
        assertEquals(2, classifyDetailed(EP_F, true, Price.B, Volatility.N, Add.UNMATCHED, true).row());
        assertEquals(State.BUILDING_CONSERVATIVE, classifyDetailed(EP_F, true, Price.B, Volatility.N, Add.UNMATCHED, true).state());
    }

    @Test void E7() {
        assertEquals(3, classifyDetailed(EP_F, true, Price.B, Volatility.N, Add.MISSING, false).row());
        assertEquals(State.CONFLICTED_DATA, classifyDetailed(EP_F, true, Price.B, Volatility.N, Add.MISSING, false).state());
        assertEquals(3, classifyDetailed(EP_F, true, Price.B, Volatility.N, Add.INSUFFICIENT, false).row());
        assertEquals(State.CONFLICTED_DATA, classifyDetailed(EP_F, true, Price.B, Volatility.N, Add.INSUFFICIENT, false).state());
        assertEquals(3, classifyDetailed(EP_F, true, Price.B, Volatility.N, Add.UNMATCHED, false).row());
        assertEquals(State.CONFLICTED_DATA, classifyDetailed(EP_F, true, Price.B, Volatility.N, Add.UNMATCHED, false).state());
    }

    @Test void E8() {
        assertEquals(3, classifyDetailed(EP_F, true, Price.NONE, Volatility.U, Add.NEUTRAL, false).row());
        assertEquals(State.CONFLICTED_DATA, classifyDetailed(EP_F, true, Price.NONE, Volatility.U, Add.NEUTRAL, false).state());
        assertEquals(3, classifyDetailed(EP_F, true, Price.NONE, Volatility.U, Add.NEUTRAL, true).row());
        assertEquals(State.CONFLICTED_DATA, classifyDetailed(EP_F, true, Price.NONE, Volatility.U, Add.NEUTRAL, true).state());
        assertEquals(3, classifyDetailed(E0_F, true, Price.NONE, Volatility.U, Add.NEUTRAL, false).row());
        assertEquals(State.CONFLICTED_DATA, classifyDetailed(E0_F, true, Price.NONE, Volatility.U, Add.NEUTRAL, false).state());
        assertEquals(3, classifyDetailed(E0_F, true, Price.NONE, Volatility.U, Add.NEUTRAL, true).row());
        assertEquals(State.CONFLICTED_DATA, classifyDetailed(E0_F, true, Price.NONE, Volatility.U, Add.NEUTRAL, true).state());
    }

    @Test void E9() {
        assertEquals(3, classifyDetailed(EP_F, true, Price.A_CONTRADICTED, Volatility.N, Add.MISSING, false).row());
        assertEquals(State.CONFLICTED_DATA, classifyDetailed(EP_F, true, Price.A_CONTRADICTED, Volatility.N, Add.MISSING, false).state());
        assertEquals(3, classifyDetailed(EP_F, true, Price.A_CONTRADICTED, Volatility.N, Add.INSUFFICIENT, false).row());
        assertEquals(State.CONFLICTED_DATA, classifyDetailed(EP_F, true, Price.A_CONTRADICTED, Volatility.N, Add.INSUFFICIENT, false).state());
        assertEquals(3, classifyDetailed(EP_F, true, Price.A_CONTRADICTED, Volatility.N, Add.UNMATCHED, false).row());
        assertEquals(State.CONFLICTED_DATA, classifyDetailed(EP_F, true, Price.A_CONTRADICTED, Volatility.N, Add.UNMATCHED, false).state());
    }

    @Test void E10() {
        assertEquals(4, classifyDetailed(EP_F, true, Price.B, Volatility.N, Add.DIVERGENCE, false).row());
        assertEquals(State.CONFLICTED_ATTEMPT, classifyDetailed(EP_F, true, Price.B, Volatility.N, Add.DIVERGENCE, false).state());
    }

    @Test void E11() {
        assertEquals(5, classifyDetailed(EP_F, true, Price.NONE, Volatility.N, Add.CONFIRMATION, false).row());
        assertEquals(State.CONFLICTED_LEADING, classifyDetailed(EP_F, true, Price.NONE, Volatility.N, Add.CONFIRMATION, false).state());
    }

    @Test void E12() {
        assertEquals(6, classifyDetailed(EP_F, true, Price.A_UNRESOLVED, Volatility.N, Add.NEUTRAL, false).row());
        assertEquals(State.CONFLICTED_UNRESOLVED, classifyDetailed(EP_F, true, Price.A_UNRESOLVED, Volatility.N, Add.NEUTRAL, false).state());
    }

    @Test void E13() {
        assertEquals(7, classifyDetailed(EP_F, true, Price.A_CONTRADICTED, Volatility.N, Add.DIVERGENCE, false).row());
        assertEquals(State.DEFICIT, classifyDetailed(EP_F, true, Price.A_CONTRADICTED, Volatility.N, Add.DIVERGENCE, false).state());
    }

    @Test void E14() {
        assertEquals(1, classifyDetailed(EP_F, true, Price.A_CONTRADICTED, Volatility.Y, Add.NEUTRAL, false).row());
        assertEquals(State.BUILDING_OBSERVED, classifyDetailed(EP_F, true, Price.A_CONTRADICTED, Volatility.Y, Add.NEUTRAL, false).state());
    }

    @Test void E15() {
        assertEquals(8, classifyDetailed(EP_F, true, Price.NONE, Volatility.N, Add.DIVERGENCE, false).row());
        assertEquals(State.QUIET, classifyDetailed(EP_F, true, Price.NONE, Volatility.N, Add.DIVERGENCE, false).state());
    }

    @Test void E16() {
        assertEquals(8, classifyDetailed(EP_F, true, Price.NONE, Volatility.N, Add.NEUTRAL, false).row());
        assertEquals(State.QUIET, classifyDetailed(EP_F, true, Price.NONE, Volatility.N, Add.NEUTRAL, false).state());
    }

    @Test void E17() {
        assertEquals(7, classifyDetailed(E0_F, true, Price.A_CONTRADICTED, Volatility.N, null, false).row());
        assertEquals(State.DEFICIT, classifyDetailed(E0_F, true, Price.A_CONTRADICTED, Volatility.N, null, false).state());
    }

    @Test void E18() {
        assertEquals(1, classifyDetailed(EP_F, true, Price.P, Volatility.U, Add.MISSING, true).row());
        assertEquals(State.BUILDING_OBSERVED, classifyDetailed(EP_F, true, Price.P, Volatility.U, Add.MISSING, true).state());
        assertEquals(1, classifyDetailed(EP_F, true, Price.P, Volatility.U, Add.INSUFFICIENT, true).row());
        assertEquals(State.BUILDING_OBSERVED, classifyDetailed(EP_F, true, Price.P, Volatility.U, Add.INSUFFICIENT, true).state());
        assertEquals(1, classifyDetailed(EP_F, true, Price.P, Volatility.U, Add.UNMATCHED, true).row());
        assertEquals(State.BUILDING_OBSERVED, classifyDetailed(EP_F, true, Price.P, Volatility.U, Add.UNMATCHED, true).state());
    }

    @Test void E1PriceReason() {
        assertEquals(java.util.List.of("PRICE_UNOBSERVED"), classifyDetailed(EP_F, false, null, null, null, false).reasons());
    }
    @Test void E8VixReason() {
        assertEquals(java.util.List.of("VIX_UNDETERMINED"), classifyDetailed(EP_F, true, Price.NONE, Volatility.U, Add.NEUTRAL, false).reasons());
        assertEquals(java.util.List.of("VIX_UNDETERMINED"), classifyDetailed(E0_F, true, Price.NONE, Volatility.U, null, true).reasons());
    }
}
