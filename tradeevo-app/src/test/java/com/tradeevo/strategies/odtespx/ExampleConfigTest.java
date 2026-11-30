package com.tradeevo.strategies.odtespx;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

class ExampleConfigTest {

    @Test
    void exampleConfigIsValid() {
        assertThat(OdteSpxCreditSpreadStrategyTest.ENGINE.validate(OdteSpxCreditSpreadStrategyTest.example(null, true)))
                .isEmpty();
    }

    @Test
    void exampleConfigCarriesItsVersion() throws Exception {
        assertThat(com.tradeevo.AppTestSupport.MAPPER
                .readValue(OdteSpxCreditSpreadStrategyTest.CONFIG.toFile(), com.tradeevo.core.strategy.StrategyConfig.class)
                .version()).isEqualTo(2);
    }
}
