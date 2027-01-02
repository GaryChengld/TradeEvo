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
    void e003AblationConfigsAreValid() throws Exception {
        for (String f : new String[] {"odte-spx-credit-spread-v7-3a.json", "odte-spx-credit-spread-v8-3b.json"}) {
            var config = com.tradeevo.AppTestSupport.MAPPER.readValue(
                    com.tradeevo.AppTestSupport.STRATEGIES.resolve("odte-spx-credit-spread/experiments/E003/" + f)
                            .toFile(),
                    com.tradeevo.core.strategy.StrategyConfig.class);
            assertThat(OdteSpxCreditSpreadStrategyTest.ENGINE.validate(config)).as(f).isEmpty();
        }
    }

    @Test
    void e007VixAblationConfigIsValid() throws Exception {
        var config = com.tradeevo.AppTestSupport.MAPPER.readValue(
                com.tradeevo.AppTestSupport.STRATEGIES
                        .resolve("odte-spx-credit-spread/experiments/E007/odte-spx-credit-spread-v9.json")
                        .toFile(),
                com.tradeevo.core.strategy.StrategyConfig.class);
        assertThat(OdteSpxCreditSpreadStrategyTest.ENGINE.validate(config)).isEmpty();
    }

    @Test
    void exampleConfigCarriesItsVersion() throws Exception {
        assertThat(com.tradeevo.AppTestSupport.MAPPER
                .readValue(OdteSpxCreditSpreadStrategyTest.CONFIG.toFile(), com.tradeevo.core.strategy.StrategyConfig.class)
                .version()).isZero(); // V000, formerly V3
    }
}
