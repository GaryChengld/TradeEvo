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
import com.tradeevo.pricing.OptionType;
import com.tradeevo.pricing.PricingModels;
import com.tradeevo.pricing.ZeroDteOptionPricer;

/**
 * IR014-A research adapter: prices single options at later 5-minute marks with the existing {@link ZeroDteOptionPricer}
 * and the frozen pricing file. It adds no formula and no configuration. One JSON object per line in, one per line out.
 *
 * <p>Input fields: id, minute (575..950, multiple of 5), type (PUT or CALL), strike, spot, vix (decimal strings).
 * Output fields: id, value (decimal string, or null) and error (null, or a short reason). A row that cannot be priced
 * gets an error and no value; the Python side treats it as a PRICING_ERROR mark that is never used for a trigger.
 */
public final class EconomicMarkCli {
    static final String INPUT_SCHEMA = "IRACS-ECON-MARK-INPUT-0.1";
    private static final Set<String> INPUT_FIELDS = Set.of("schema", "id", "minute", "type", "strike", "spot", "vix");
    private static final ObjectMapper JSON = new ObjectMapper();

    private EconomicMarkCli() { }

    public static void main(String[] args) throws Exception {
        if (args.length != 4) {
            throw new IllegalArgumentException("usage: EconomicMarkCli pricing-file pricing-sha256 input.jsonl output.jsonl");
        }
        Path pricingFile = Path.of(args[0]);
        String actual = hex(MessageDigest.getInstance("SHA-256").digest(Files.readAllBytes(pricingFile)));
        if (!actual.equalsIgnoreCase(args[1])) {
            throw new SecurityException("pricing configuration hash mismatch");
        }
        PricingModels models = PricingModels.load(pricingFile, JSON);
        if (!PricingModels.BLACK_SCHOLES.equals(models.defaultModel())) {
            throw new SecurityException("IR014-A requires the existing Black-Scholes pricer");
        }
        ZeroDteOptionPricer pricer = new ZeroDteOptionPricer(models.timeParams(), models.blackScholesParams());
        try (BufferedReader reader = Files.newBufferedReader(Path.of(args[2]), StandardCharsets.UTF_8);
             BufferedWriter writer = Files.newBufferedWriter(Path.of(args[3]), StandardCharsets.UTF_8)) {
            String line;
            while ((line = reader.readLine()) != null) {
                writer.write(JSON.writeValueAsString(row(pricer, JSON.readTree(line))));
                writer.write('\n');
            }
        }
    }

    /** Prices one input row. Malformed rows fail the run; unpriceable values become an error row. */
    static Map<String, Object> row(ZeroDteOptionPricer pricer, JsonNode in) {
        java.util.HashSet<String> names = new java.util.HashSet<>();
        in.fieldNames().forEachRemaining(names::add);
        if (!in.isObject() || !names.equals(INPUT_FIELDS) || !INPUT_SCHEMA.equals(in.path("schema").asText())) {
            throw new SecurityException("mark input schema or field violation");
        }
        int minute = in.path("minute").asInt(-1);
        if (minute < 575 || minute > 950 || minute % 5 != 0) {
            throw new SecurityException("mark minute outside 09:35..15:50 on the 5-minute grid");
        }
        OptionType type = switch (in.path("type").asText()) {
            case "PUT" -> OptionType.PUT;
            case "CALL" -> OptionType.CALL;
            default -> throw new SecurityException("invalid option type");
        };
        Map<String, Object> out = new TreeMap<>();
        out.put("id", in.path("id").asText());
        try {
            double value = pricer.price(decimal(in, "spot"), decimal(in, "strike"), decimal(in, "vix"),
                    LocalTime.of(minute / 60, minute % 60), type);
            if (!Double.isFinite(value) || value < 0) {
                out.put("value", null);
                out.put("error", "NONFINITE_OR_NEGATIVE");
            } else {
                out.put("value", PackageCGeometryBridge.decimalText(BigDecimal.valueOf(value)));
                out.put("error", null);
            }
        } catch (RuntimeException failure) {
            out.put("value", null);
            out.put("error", failure.getClass().getSimpleName());
        }
        return out;
    }

    private static double decimal(JsonNode row, String field) {
        JsonNode value = row.get(field);
        if (value == null || !value.isTextual()) {
            throw new SecurityException("mark decimals must be strings");
        }
        double parsed = new BigDecimal(value.asText()).doubleValue();
        if (!Double.isFinite(parsed)) {
            throw new SecurityException("nonfinite mark input");
        }
        return parsed;
    }

    private static String hex(byte[] bytes) {
        StringBuilder result = new StringBuilder(bytes.length * 2);
        for (byte value : bytes) {
            result.append(String.format("%02x", value));
        }
        return result.toString();
    }
}
