package com.tradeevo.strategies.iracs;

import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.time.LocalTime;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.tradeevo.pricing.BlackScholesParams;
import com.tradeevo.pricing.PricingModels;
import com.tradeevo.pricing.TimeParams;
import com.tradeevo.pricing.ZeroDteOptionPricer;

/** Narrow JSONL adapter for outcome-free C-S2 inputs; all prices use the existing Java option pricer. */
public final class PackageCGeometryCli {
    private static final String INPUT_SCHEMA = "IRACS-PKC-GEOMETRY-INPUT-0.1";
    private static final String OUTPUT_SCHEMA = "IRACS-CANDIDATE-GEOMETRY-0.1";
    private static final Set<String> INPUT_FIELDS = Set.of("schema", "day", "minute", "side",
            "sessionEligibility", "spot", "vix", "observationContract", "pricingConfigIdentity");
    private static final ObjectMapper JSON = new ObjectMapper();

    private PackageCGeometryCli() { }

    public static void main(String[] args) throws Exception {
        if (args.length != 5) throw new IllegalArgumentException(
                "usage: PackageCGeometryCli pricing-file pricing-sha256 pricer-identity input.jsonl output.jsonl");
        Path pricingFile = Path.of(args[0]);
        String actualHash = hex(MessageDigest.getInstance("SHA-256").digest(Files.readAllBytes(pricingFile)));
        if (!actualHash.equals(args[1])) throw new SecurityException("pricing configuration hash mismatch");
        PricingModels models = PricingModels.load(pricingFile, JSON);
        if (!PricingModels.BLACK_SCHOLES.equals(models.defaultModel())) {
            throw new SecurityException("C-S2 requires the approved existing Black-Scholes pricer");
        }
        TimeParams time = models.timeParams();
        BlackScholesParams params = models.blackScholesParams();
        ZeroDteOptionPricer pricer = new ZeroDteOptionPricer(time, params);
        Path input = Path.of(args[3]);
        Path output = Path.of(args[4]);
        try (BufferedReader reader = Files.newBufferedReader(input, StandardCharsets.UTF_8);
             BufferedWriter writer = Files.newBufferedWriter(output, StandardCharsets.UTF_8)) {
            String line;
            while ((line = reader.readLine()) != null) {
                JsonNode row = JSON.readTree(line);
                if (!row.isObject() || !fields(row).equals(INPUT_FIELDS)
                        || !INPUT_SCHEMA.equals(row.path("schema").asText())) {
                    throw new SecurityException("geometry input schema/field allowlist violation");
                }
                int minute = row.path("minute").asInt(-1);
                if (minute < 600 || minute >= 720 || minute % 5 != 0) {
                    throw new SecurityException("geometry clock outside authorized morning grid");
                }
                String side = row.path("side").asText();
                if (!Set.of("PCS", "CCS").contains(side)) throw new SecurityException("invalid side");
                String contract = row.path("observationContract").asText();
                if (!Set.of("IRACS-DATA-0.2", "IRACS-DATA-0.2-DELAY5").contains(contract)) {
                    throw new SecurityException("invalid observation contract");
                }
                if (!("sha256:" + args[1]).equals(row.path("pricingConfigIdentity").asText())) {
                    throw new SecurityException("input pricing identity differs from loaded pricer configuration");
                }
                String session = row.path("sessionEligibility").asText();
                if (!Set.of("ELIGIBLE", "INELIGIBLE_EARLY_CLOSE").contains(session)) {
                    throw new SecurityException("invalid session eligibility");
                }
                double spot = decimalOrNaN(row.get("spot"));
                double vix = decimalOrNaN(row.get("vix"));
                LocalTime clock = LocalTime.of(minute / 60, minute % 60);
                var geometry = PackageCGeometryBridge.priceAndSelect(spot, vix, clock, side, pricer,
                        "INELIGIBLE_EARLY_CLOSE".equals(session));
                writer.write(JSON.writeValueAsString(output(row, geometry, args[2])));
                writer.write('\n');
            }
        }
    }

    private static Set<String> fields(JsonNode row) {
        java.util.Set<String> names = new java.util.HashSet<>();
        row.fieldNames().forEachRemaining(names::add);
        return names;
    }

    private static double decimalOrNaN(JsonNode value) {
        if (value == null || value.isNull()) return Double.NaN;
        if (!value.isTextual()) throw new SecurityException("geometry decimals must be strings or null");
        BigDecimal parsed = new BigDecimal(value.asText());
        double result = parsed.doubleValue();
        if (!Double.isFinite(result)) throw new SecurityException("nonfinite geometry input");
        return result;
    }

    private static Map<String, Object> output(JsonNode input, PackageCGeometryBridge.Geometry g, String pricerId) {
        Map<String, Object> row = new TreeMap<>();
        row.put("ISD", text(g.isd())); row.put("boundaryNormalization", g.boundaryNormalization());
        row.put("day", input.path("day").asText()); row.put("longPremium", text(g.longPremium()));
        row.put("longStrike", text(g.longStrike())); row.put("minute", input.path("minute").asInt());
        row.put("normalizedCredit", text(g.normalizedCredit()));
        row.put("observationContract", input.path("observationContract").asText());
        row.put("pricingConfigIdentity", input.path("pricingConfigIdentity").asText());
        row.put("pricerIdentity", pricerId); row.put("rawNetCredit", text(g.rawNetCredit()));
        row.put("reason", g.reason());
        row.put("schema", OUTPUT_SCHEMA); row.put("sessionEligibility", g.sessionEligibility());
        row.put("shortPremium", text(g.shortPremium())); row.put("shortStrike", text(g.shortStrike()));
        row.put("side", g.side()); row.put("spot", input.get("spot").isNull() ? null : input.get("spot").asText());
        row.put("state", g.state()); row.put("targetDeviation", text(g.targetDeviation()));
        return row;
    }

    private static String text(BigDecimal value) { return PackageCGeometryBridge.decimalText(value); }

    private static String hex(byte[] bytes) {
        StringBuilder result = new StringBuilder(bytes.length * 2);
        for (byte value : bytes) result.append(String.format("%02x", value));
        return result.toString();
    }
}
