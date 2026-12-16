package com.tradeevo.research;

import java.io.IOException;
import java.time.Instant;
import java.time.format.DateTimeParseException;

import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

/** Exact-binding check for a local research approval record. It does not authenticate the Owner. */
public final class LocalBacktestAuthorization {
    public static final String FORMAT = "LOCAL_HISTORICAL_BACKTEST_AUTHORIZATION_V1";
    private static final ObjectMapper JSON = new ObjectMapper()
            .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS, DeserializationFeature.FAIL_ON_READING_DUP_TREE_KEY);
    private static final String DENIED = "Historical strategy execution is not authorized";

    private LocalBacktestAuthorization() {}

    public static void verify(byte[] bytes, JsonNode expectedBinding, Instant now) {
        final JsonNode record;
        try {
            record = JSON.readTree(bytes);
        } catch (IOException e) {
            throw new IllegalStateException(DENIED + ": invalid local JSON record", e);
        }
        if (record == null || !FORMAT.equals(record.path("format").asText())
                || !"OWNER_APPROVED".equals(record.path("decision").asText())
                || !record.path("approvalSource").isTextual() || record.path("approvalSource").asText().isBlank()
                || !record.path("approvedAt").isTextual()) {
            throw new IllegalStateException(DENIED + ": explicit Owner approval record required");
        }
        try {
            if (Instant.parse(record.path("approvedAt").asText()).isAfter(now)) {
                throw new IllegalStateException(DENIED + ": Owner approval timestamp is in the future");
            }
        } catch (DateTimeParseException e) {
            throw new IllegalStateException(DENIED + ": invalid Owner approval timestamp", e);
        }
        if (!expectedBinding.equals(record.path("binding"))) {
            throw new IllegalStateException(DENIED + ": local Owner approval does not match this historical run");
        }
    }
}
