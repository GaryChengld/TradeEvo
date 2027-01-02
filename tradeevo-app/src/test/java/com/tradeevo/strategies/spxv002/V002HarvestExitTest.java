package com.tradeevo.strategies.spxv002;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Test;

import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.strategies.spxv001.SessionInputs.BarStatus;
import com.tradeevo.strategies.spxv002.TradingDecisions.ExitCheck;
import com.tradeevo.strategies.spxv002.TradingDecisions.ExitReason;

/** Disabling the harvest exit removes EXIT_HARVEST and changes no other rule. */
class V002HarvestExitTest {

    private final V002FrozenExitRuleExamplesTest on = new V002FrozenExitRuleExamplesTest();
    private final V002FrozenExitRuleExamplesTest off = new V002FrozenExitRuleExamplesTest();

    @Test
    void overAGridOfDecisionsOnlyHarvestIsRemoved() {
        off.harvest = false;
        int harvestOnly = 0;
        int harvestWithOther = 0;
        int timeInsteadOfHarvest = 0;
        for (var side : SpreadDirection.values())
        for (boolean structured : new boolean[] {false, true})
        for (int slot : new int[] {13, 40, 54, 74, 75, 76})
        for (double spot : new double[] {5900, 5970, 5995, 6000, 6005, 6030, 6100})
        for (BarStatus bar : new BarStatus[] {BarStatus.VALID, BarStatus.MISSING})
        for (PressureEvidence.State state : PressureEvidence.State.values())
        for (double activity : new double[] {1.0, 1.6})
        for (Double vix : new Double[] {null, 14.0, 30.0})
        for (String debit : new String[] {null, "0.02", "0.20", "0.33", "5.00"})
        for (boolean late : new boolean[] {false, true}) {
            // Without an observed price or a VIX reading the state follows from the inputs, so the fixtures
            // can only express that one state; with both, any state can be supplied.
            boolean evaluable = bar == BarStatus.VALID;
            if ((!evaluable || vix == null) && state != PressureEvidence.classifyDetailed(V002Inputs.Variant.EP_F,
                    evaluable, evaluable ? PressureEvidence.Price.NONE : null, PressureEvidence.Volatility.U,
                    PressureEvidence.Add.NEUTRAL, true).state()) {
                continue;
            }
            ExitCheck a0 = on.check(side, structured, slot, spot, bar, state, activity, vix, debit, List.of(), late);
            ExitCheck a2 = off.check(side, structured, slot, spot, bar, state, activity, vix, debit, List.of(), late);

            List<ExitReason> expected = new ArrayList<>(a0.fired());
            boolean harvested = expected.remove(ExitReason.EXIT_HARVEST);
            if (!harvested) {
                assertThat(a2.fired()).isEqualTo(a0.fired());
                assertThat(a2.reason()).isEqualTo(a0.reason());
                assertThat(a2.hold()).isEqualTo(a0.hold());
                assertThat(a2.dataConservative()).isEqualTo(a0.dataConservative());
                continue;
            }
            assertThat(a2.fired()).doesNotContain(ExitReason.EXIT_HARVEST);
            if (!expected.isEmpty()) {
                harvestWithOther++;
                assertThat(a2.fired()).isEqualTo(expected);
                assertThat(a2.reason()).isEqualTo(expected.getFirst());
            } else if (slot == 75 && !a2.hold()) {
                timeInsteadOfHarvest++;
                assertThat(a2.fired()).containsExactly(ExitReason.EXIT_TIME);
            } else {
                harvestOnly++;
                assertThat(a2.fired()).isEmpty();
                assertThat(a2.reason()).isNull();
            }
        }
        assertThat(harvestOnly).isPositive();
        assertThat(harvestWithOther).isPositive();
        assertThat(timeInsteadOfHarvest).isPositive();
    }
}
