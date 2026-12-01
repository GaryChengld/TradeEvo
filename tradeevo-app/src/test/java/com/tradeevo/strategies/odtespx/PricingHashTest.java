package com.tradeevo.strategies.odtespx;

import static com.tradeevo.strategies.odtespx.OdteFixtures.flatDay;
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Test;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.AppTestSupport;
import com.tradeevo.core.data.DataFile;
import com.tradeevo.core.strategy.RunMode;
import com.tradeevo.core.json.CanonicalJson;
import com.tradeevo.core.strategy.StrategyConfig;

class PricingHashTest {

    private static JsonNode assumptions(String pricingJson) throws Exception {
        StrategyConfig base = OdteSpxCreditSpreadStrategyTest.example(null, false);
        ObjectNode s = (ObjectNode) base.settingsOrEmpty();
        if (pricingJson == null) {
            s.remove("pricing");
        } else {
            s.set("pricing", AppTestSupport.MAPPER.readTree(pricingJson));
        }
        StrategyConfig c = new StrategyConfig(base.id(), null, base.description(), base.strategyClass(),
                base.dataset(), s, base.rules());
        return OdteSpxCreditSpreadStrategyTest.ENGINE
                .run(c, List.of(new DataFile(null, flatDay())), RunMode.EVALUATION, null, null).manifest()
                .assumptions();
    }

    private static String hash(String pricingJson) throws Exception {
        return assumptions(pricingJson).path("pricingHash").asText();
    }

    @Test
    void pricingHashIsTheSha256OfTheResolvedPricing() throws Exception {
        JsonNode a = assumptions(null);
        assertThat(a.path("pricingHash").asText()).isNotEmpty()
                .isEqualTo(CanonicalJson.sha256(a.get("pricing")));
    }

    @Test
    void sameEffectiveConfigGivesTheSameHash() throws Exception {
        assertThat(hash("{\"model\":\"black-scholes\",\"overrides\":{\"putSkew\":0.3,\"rate\":0.01}}"))
                .isEqualTo(hash("{\"overrides\":{\"rate\":0.01,\"putSkew\":0.3},\"model\":\"black-scholes\"}"));
    }

    @Test
    void explicitDefaultEqualsOmittedDefault() throws Exception {
        assertThat(hash("{\"model\":\"black-scholes\",\"overrides\":{\"ivMultiplier\":0.42}}"))
                .isEqualTo(hash(null)).isNotEmpty();
    }

    @Test
    void differentOverrideGivesADifferentHash() throws Exception {
        assertThat(hash("{\"model\":\"black-scholes\",\"overrides\":{\"ivMultiplier\":0.5}}"))
                .isNotEqualTo(hash(null));
    }

    @Test
    void differentModelGivesADifferentHash() throws Exception {
        // the strategy only accepts black-scholes in a run, so build the assumptions directly
        var pricers = new com.tradeevo.pricing.SpreadPricers(AppTestSupport.PRICING_FILE, AppTestSupport.MAPPER);
        var settings = OdteSettings.parse(AppTestSupport.MAPPER.createObjectNode());
        String bs = ResultJson.assumptions(settings, pricers.create(AppTestSupport.MAPPER.readTree("{\"model\":\"black-scholes\"}")))
                .path("pricingHash").asText();
        String emp = ResultJson.assumptions(settings, pricers.create(AppTestSupport.MAPPER.readTree("{\"model\":\"empirical\"}")))
                .path("pricingHash").asText();
        assertThat(emp).isNotEmpty().isNotEqualTo(bs);
    }

    @Test
    void runMetadataDoesNotAffectTheHash() throws Exception {
        assertThat(hash(null)).isNotEmpty().isEqualTo(hash(null));
    }
}
