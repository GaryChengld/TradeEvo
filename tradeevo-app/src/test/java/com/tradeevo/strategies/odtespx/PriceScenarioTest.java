package com.tradeevo.strategies.odtespx;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.within;

import org.junit.jupiter.api.Test;

class PriceScenarioTest {

    @Test
    void entryCreditScalesAndCapsAtTheWidth() {
        assertThat(new PriceScenario(0.6, 1).entryCredit(0.5, 10)).isCloseTo(0.3, within(1e-12));
        assertThat(new PriceScenario(1.2, 1).entryCredit(9.0, 10)).isEqualTo(10.0);
    }

    @Test
    void markIsIdentityAtOne() {
        PriceScenario p = new PriceScenario(0.6, 1.0);
        assertThat(p.mark(8, 10, 10)).isEqualTo(8.0);
        assertThat(p.mark(3.81, 10, 10)).isEqualTo(3.81);
    }

    @Test
    void outOfTheMoneyMarkScalesWhole() {
        assertThat(new PriceScenario(1, 0.6).mark(0.5, 0, 10)).isCloseTo(0.3, within(1e-12));
    }

    @Test
    void inTheMoneyMarkScalesTimeValueOnly() {
        PriceScenario p = new PriceScenario(1, 0.6);
        assertThat(p.mark(8, 10, 10)).isCloseTo(8.8, within(1e-12));
        assertThat(p.mark(6, 4, 10)).isCloseTo(5.2, within(1e-12));
    }

    @Test
    void markIsBoundedToZeroAndWidth() {
        PriceScenario p = new PriceScenario(1, 1.2);
        assertThat(p.mark(9.5, 6, 10)).isEqualTo(10.0);
        assertThat(p.mark(8.0, 10, 10)).isCloseTo(7.6, within(1e-12));
    }
}
