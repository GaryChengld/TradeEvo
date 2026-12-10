package com.tradeevo.pricing;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.LocalTime;
import java.math.BigDecimal;
import java.util.List;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.nio.charset.StandardCharsets;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import org.junit.jupiter.api.Test;

import com.tradeevo.strategies.iracs.PackageCGeometryBridge;
import com.tradeevo.strategies.iracs.PackageCGeometryCli;

class PackageCGeometryBridgeTest {

    @Test
    void geometryJsonlCliEnforcesTheFrozenInputAndOutputFieldProtocol() throws Exception {
        Path root = Path.of("").toAbsolutePath();
        while (root != null && !Files.exists(root.resolve("config/pricing-models.json"))) root = root.getParent();
        assertThat(root).isNotNull();
        Path pricing = root.resolve("config/pricing-models.json");
        byte[] pricingBytes = Files.readAllBytes(pricing);
        String configHash = java.util.HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(pricingBytes));
        Path temp = Files.createTempDirectory("iracs-pkc-geometry-cli-");
        Path input = temp.resolve("input.jsonl");
        Path output = temp.resolve("output.jsonl");
        String request = "{\"day\":\"2026-04-01\",\"minute\":600,\"observationContract\":\"IRACS-DATA-0.2\","
                + "\"pricingConfigIdentity\":\"sha256:" + configHash + "\","
                + "\"schema\":\"IRACS-PKC-GEOMETRY-INPUT-0.1\",\"sessionEligibility\":\"ELIGIBLE\","
                + "\"side\":\"PCS\",\"spot\":\"5000\",\"vix\":\"15\"}\n";
        Files.writeString(input, request, StandardCharsets.UTF_8);
        PackageCGeometryCli.main(new String[] {pricing.toString(), configHash, "sha256:synthetic-pricer",
                input.toString(), output.toString()});
        JsonNode row = new ObjectMapper().readTree(Files.readAllLines(output).get(0));
        assertThat(row.path("schema").asText()).isEqualTo("IRACS-CANDIDATE-GEOMETRY-0.1");
        java.util.Set<String> outputFields = new java.util.HashSet<>();
        row.fieldNames().forEachRemaining(outputFields::add);
        assertThat(outputFields).containsExactlyInAnyOrder("schema", "day", "minute", "side", "sessionEligibility",
                "state", "reason", "spot", "shortStrike", "longStrike", "shortPremium", "longPremium",
                "rawNetCredit", "normalizedCredit", "boundaryNormalization", "ISD", "targetDeviation",
                "observationContract", "pricingConfigIdentity", "pricerIdentity");
        assertThat(row.path("observationContract").asText()).isEqualTo("IRACS-DATA-0.2");
        assertThat(row.path("pricingConfigIdentity").asText()).isEqualTo("sha256:" + configHash);
        assertThat(row.path("pricerIdentity").asText()).isEqualTo("sha256:synthetic-pricer");
        assertThat(row.has("MAE")).isFalse();
        assertThat(row.has("NSLR")).isFalse();
        Files.writeString(input, request.replace("\"spot\"", "\"futureMAE\":\"1\",\"spot\""), StandardCharsets.UTF_8);
        org.assertj.core.api.Assertions.assertThatThrownBy(() -> PackageCGeometryCli.main(new String[] {
                pricing.toString(), configHash, "sha256:synthetic-pricer", input.toString(), output.toString()}))
                .isInstanceOf(SecurityException.class);
    }

    @Test
    void matchesSharedPythonGeometryProtocolGoldenFixture() throws Exception {
        Path root = Path.of("").toAbsolutePath();
        Path fixture = null;
        while (root != null && !Files.exists(fixture = root.resolve(
                "strategies/iracs/fixtures/synthetic/package-c-geometry-protocol.json"))) {
            root = root.getParent();
        }
        assertThat(root).as("repository root containing shared geometry fixture").isNotNull();
        JsonNode document = new ObjectMapper().readTree(fixture.toFile());
        assertThat(document.path("schema").asText()).isEqualTo("IRACS-GEOMETRY-SELECTOR-FIXTURE-0.1");
        for (JsonNode item : document.path("cases")) {
            List<PackageCGeometryBridge.Leg> legs = new java.util.ArrayList<>();
            for (JsonNode leg : item.path("legs")) {
                legs.add(new PackageCGeometryBridge.Leg(new BigDecimal(leg.path("strike").asText()),
                        new BigDecimal(leg.path("price").asText())));
            }
            var actual = PackageCGeometryBridge.select(new BigDecimal(document.path("spot").asText()).doubleValue(),
                    item.path("side").asText(), legs);
            JsonNode expected = item.path("expected");
            assertThat(actual.state()).as(item.path("side").asText() + ": " + actual.reason()).
                    isEqualTo(expected.path("state").asText());
            assertThat(actual.side()).isEqualTo(expected.path("side").asText());
            assertThat(PackageCGeometryBridge.decimalText(actual.shortStrike())).isEqualTo(expected.path("shortStrike").asText());
            assertThat(PackageCGeometryBridge.decimalText(actual.longStrike())).isEqualTo(expected.path("longStrike").asText());
            assertThat(PackageCGeometryBridge.decimalText(actual.shortPremium())).isEqualTo(expected.path("shortPremium").asText());
            assertThat(PackageCGeometryBridge.decimalText(actual.longPremium())).isEqualTo(expected.path("longPremium").asText());
            assertThat(PackageCGeometryBridge.decimalText(actual.rawNetCredit())).isEqualTo(expected.path("rawNetCredit").asText());
            assertThat(PackageCGeometryBridge.decimalText(actual.normalizedCredit())).isEqualTo(expected.path("normalizedCredit").asText());
            assertThat(actual.boundaryNormalization()).isEqualTo(expected.path("boundaryNormalization").asText());
            assertThat(PackageCGeometryBridge.decimalText(actual.isd())).isEqualTo(expected.path("ISD").asText());
            assertThat(PackageCGeometryBridge.decimalText(actual.targetDeviation())).isEqualTo(expected.path("targetDeviation").asText());
        }
    }

    @Test
    void usesExistingPricerForSyntheticPutAndCallGeometry() {
        var put = PackageCGeometryBridge.priceAndSelect(PricingFixtures.SPX, 20,
                LocalTime.of(10, 0), "PCS", PricingFixtures.OPTIONS, false);
        var call = PackageCGeometryBridge.priceAndSelect(PricingFixtures.SPX, 20,
                LocalTime.of(10, 0), "CCS", PricingFixtures.OPTIONS, false);

        assertThat(put.state()).isEqualTo("VALID");
        assertThat(call.state()).isEqualTo("VALID");
        assertThat(put.isd()).isPositive();
        assertThat(call.isd()).isPositive();
        assertThat(put.longStrike()).isEqualByComparingTo(put.shortStrike().subtract(new java.math.BigDecimal("10")));
        assertThat(call.longStrike()).isEqualByComparingTo(call.shortStrike().add(new java.math.BigDecimal("10")));
        assertThat(put.shortPremium().subtract(new java.math.BigDecimal("1.10")).abs())
                .isLessThanOrEqualTo(new java.math.BigDecimal("1.10"));
        assertThat(call.shortPremium().subtract(new java.math.BigDecimal("1.10")).abs())
                .isLessThanOrEqualTo(new java.math.BigDecimal("1.10"));
        assertThat(put.normalizedCredit()).isPositive();
        assertThat(call.normalizedCredit()).isPositive();
    }

    @Test
    void rejectsUnknownSideAndDoesNotInventAValidGeometry() {
        var geometry = PackageCGeometryBridge.priceAndSelect(PricingFixtures.SPX, 20,
                LocalTime.of(10, 0), "STRADDLE", PricingFixtures.OPTIONS, false);
        assertThat(geometry.state()).isEqualTo("INVALID");
        assertThat(geometry.reason()).isEqualTo("BAD_REQUEST");
    }

    @Test
    void missingInputsAndEarlyCloseStayNonvalidWithoutCallingPricing() {
        var missing = PackageCGeometryBridge.priceAndSelect(PricingFixtures.SPX, Double.NaN,
                LocalTime.of(10, 0), "PCS", PricingFixtures.OPTIONS, false);
        var early = PackageCGeometryBridge.priceAndSelect(PricingFixtures.SPX, 20,
                LocalTime.of(10, 0), "PCS", PricingFixtures.OPTIONS, true);
        assertThat(missing.state()).isEqualTo("UNKNOWN");
        assertThat(missing.reason()).isEqualTo("NO_VIX");
        assertThat(early.state()).isNull();
        assertThat(early.sessionEligibility()).isEqualTo("INELIGIBLE_EARLY_CLOSE");
    }

    @Test
    void selectorUsesSameSyntheticLegContractAsPythonAndBreaksPremiumTiesFartherOut() {
        var legs = List.of(new PackageCGeometryBridge.Leg(new BigDecimal("4995"), new BigDecimal("1.00")),
                new PackageCGeometryBridge.Leg(new BigDecimal("4990"), new BigDecimal("1.20")),
                new PackageCGeometryBridge.Leg(new BigDecimal("4985"), new BigDecimal("1.20")),
                new PackageCGeometryBridge.Leg(new BigDecimal("4980"), new BigDecimal("0.80")),
                new PackageCGeometryBridge.Leg(new BigDecimal("4975"), new BigDecimal("0.20")));
        var geometry = PackageCGeometryBridge.select(5000, "PCS", legs);
        assertThat(geometry.state()).isEqualTo("VALID");
        assertThat(geometry.shortStrike()).isEqualByComparingTo("4985");
        assertThat(geometry.longStrike()).isEqualByComparingTo("4975");
        assertThat(geometry.isd()).isEqualByComparingTo("15");
        assertThat(geometry.rawNetCredit()).isEqualByComparingTo("1.00");
        assertThat(geometry.normalizedCredit()).isEqualByComparingTo("1.00");
        assertThat(geometry.boundaryNormalization()).isEqualTo("NONE");
    }

    @Test
    void appliesIr003BoundaryNormalizationWithoutPromotingZeroCredit() {
        var almost = List.of(new PackageCGeometryBridge.Leg(new BigDecimal("4990"), new BigDecimal("1.10")),
                new PackageCGeometryBridge.Leg(new BigDecimal("4985"), new BigDecimal("0.90")),
                new PackageCGeometryBridge.Leg(new BigDecimal("4980"), new BigDecimal("1.1000000000005")));
        var normalized = PackageCGeometryBridge.select(5000, "PCS", almost);
        assertThat(normalized.state()).isEqualTo("INVALID");
        assertThat(normalized.boundaryNormalization()).isEqualTo("TO_ZERO");
    }
}
