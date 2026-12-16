package com.tradeevo.market;

import java.time.LocalTime;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.List;

import com.fasterxml.jackson.databind.JsonNode;

/** Read-only projection of the existing RADARS daily market data fields used by structure strategies. */
public record RadarsHistory(List<Candle> candles, List<IndexPoint> indexPoints) {
    public record Candle(LocalTime label, double open, double high, double low, double close) {}
    public record IndexPoint(LocalTime label, double vix) {}

    public RadarsHistory {
        candles = List.copyOf(candles);
        indexPoints = List.copyOf(indexPoints);
    }

    public static RadarsHistory read(JsonNode root) {
        JsonNode market = root.path("market_data");
        JsonNode spx = market.path("spx").path("candles_5m");
        JsonNode indexHistory = market.path("other_indexes_history");
        if (!spx.isArray() || (!indexHistory.isMissingNode() && !indexHistory.isArray())) {
            throw new IllegalArgumentException("RADARS market data arrays are unavailable or malformed");
        }
        var candles = new ArrayList<Candle>();
        for (JsonNode row : spx) {
            candles.add(new Candle(time(row.path("t")), number(row, "o"), number(row, "h"),
                    number(row, "l"), number(row, "c")));
        }
        var points = new ArrayList<IndexPoint>();
        for (JsonNode row : indexHistory) {
            points.add(new IndexPoint(time(row.path("time")), number(row, "vix")));
        }
        return new RadarsHistory(candles, points);
    }

    private static double number(JsonNode row, String key) {
        JsonNode node = row.path(key);
        return node.isNumber() ? node.doubleValue() : Double.NaN;
    }

    private static LocalTime time(JsonNode node) {
        try {
            if (node.isTextual()) {
                String value = node.textValue().trim().replace('\uFF1A', ':');
                return LocalTime.parse(value.length() > 1 && value.charAt(1) == ':' ? "0" + value : value);
            }
        } catch (DateTimeParseException ignored) {
            // The label must be auditable. Do not guess which slot a malformed row represents.
        }
        throw new IllegalArgumentException("Invalid RADARS time label");
    }
}
