package com.tradeevo.strategies.iracs;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.nio.file.Path;
import java.util.Map;

import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.tradeevo.pricing.PricingModels;
import com.tradeevo.pricing.ZeroDteOptionPricer;

/**
 * The mark adapter must return exactly what the existing pricer returned when the sealed Package C geometry was built.
 * The golden values below are the sealed C-S2 PRIMARY premiums for 2026-06-15 at 10:00 (SPX bar close 7543.45, VIX 16.34).
 */
class EconomicMarkCliTest {
    private static final ObjectMapper JSON = new ObjectMapper();
    private static ZeroDteOptionPricer pricer;

    @BeforeAll
    static void load() throws Exception {
        PricingModels models = PricingModels.load(Path.of("..", "config", "pricing-models.json"), JSON);
        pricer = new ZeroDteOptionPricer(models.timeParams(), models.blackScholesParams());
    }

    private static Map<String, Object> price(String type, String strike, int minute, String spot, String vix) throws Exception {
        JsonNode in = JSON.readTree("{\"schema\":\"IRACS-ECON-MARK-INPUT-0.1\",\"id\":\"x\",\"minute\":" + minute
                + ",\"type\":\"" + type + "\",\"strike\":\"" + strike + "\",\"spot\":\"" + spot + "\",\"vix\":\"" + vix + "\"}");
        return EconomicMarkCli.row(pricer, in);
    }

    @Test
    void reproducesTheSealedGeometryPremiums() throws Exception {
        assertThat(price("CALL", "7595", 600, "7543.45", "16.34").get("value")).isEqualTo("1.04600327225603");
        assertThat(price("CALL", "7605", 600, "7543.45", "16.34").get("value")).isEqualTo("0.5278922867148026");
        assertThat(price("PUT", "7480", 600, "7543.45", "16.34").get("value")).isEqualTo("1.0962975047632995");
        assertThat(price("PUT", "7470", 600, "7543.45", "16.34").get("value")).isEqualTo("0.6987368749078087");
    }

    @Test
    void unpriceableInputBecomesAnErrorRowNotAValue() throws Exception {
        Map<String, Object> row = price("PUT", "7480", 600, "7543.45", "0");
        assertThat(row.get("value")).isNull();
        assertThat(row.get("error")).isNotNull();
    }

    @Test
    void rejectsMinutesOutsideTheMarkGridAndUnknownFields() throws Exception {
        assertThatThrownBy(() -> price("PUT", "7480", 955, "7543.45", "16.34")).isInstanceOf(SecurityException.class);
        assertThatThrownBy(() -> price("PUT", "7480", 602, "7543.45", "16.34")).isInstanceOf(SecurityException.class);
        assertThatThrownBy(() -> price("FUT", "7480", 600, "7543.45", "16.34")).isInstanceOf(SecurityException.class);
        JsonNode extra = JSON.readTree("{\"schema\":\"IRACS-ECON-MARK-INPUT-0.1\",\"id\":\"x\",\"minute\":600,\"type\":\"PUT\","
                + "\"strike\":\"7480\",\"spot\":\"7543.45\",\"vix\":\"16.34\",\"future\":\"1\"}");
        assertThatThrownBy(() -> EconomicMarkCli.row(pricer, extra)).isInstanceOf(SecurityException.class);
    }
}
