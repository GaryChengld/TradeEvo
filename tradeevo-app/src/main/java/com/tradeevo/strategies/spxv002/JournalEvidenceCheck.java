package com.tradeevo.strategies.spxv002;

import java.io.IOException;
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;

/**
 * Read-only checks of stored evidence against the schemas that wrote it: the closed journal codec for journal
 * records, and the production records for the entry-selection block. Each check returns null for valid evidence
 * and otherwise says what is wrong. Nothing is evaluated or traded.
 */
public final class JournalEvidenceCheck {
    private static final ObjectMapper JSON = FixedEntry.mapper()
            .disable(com.fasterxml.jackson.databind.SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);

    private JournalEvidenceCheck() {}

    /**
     * A journal record: the input is exactly what the typed copy displays, a typed record is of the record's own
     * type, and it reconstructs. A capture the codec declares unsupported or limited is left as recorded.
     */
    public static String recordDefect(String inputType, JsonNode input, JsonNode typed) {
        try {
            var node = JSON.treeToValue(typed, JournalTypedEvidence.Node.class);
            if (node == null) return "no typed copy";
            if (!same(input, JournalTypedEvidence.display(node), false)) return "the input differs from its typed copy";
            if ("RECORD".equals(node.kind()) && node.type() != null) {
                if (!node.type().equals(inputType)) return "the typed copy is of another type";
                var assessment = JournalTypedEvidence.assess(node, Object.class);
                if (assessment.status() == JournalTypedEvidence.DecodeStatus.MALFORMED
                        || assessment.status() == JournalTypedEvidence.DecodeStatus.INCOMPATIBLE_TYPE)
                    return "the typed copy does not reconstruct: " + assessment.detail();
            }
            return null;
        } catch (IOException | RuntimeException failure) {
            return "unreadable typed copy: " + failure.getClass().getSimpleName();
        }
    }

    /**
     * Supplement C3 section 4.4: an added clock record's typed copy must reconstruct the production record
     * completely, every component present and typed, and the input must be exactly its display.
     */
    public static String clockRecordDefect(String inputType, JsonNode input, JsonNode typed) {
        Class<?> expected = V002Session.WindowAttempt.class.getName().equals(inputType) ? V002Session.WindowAttempt.class
                : V002Session.AdvanceEvidence.class.getName().equals(inputType) ? V002Session.AdvanceEvidence.class
                : null;
        if (expected == null) return "not a clock record type";
        try {
            var node = JSON.treeToValue(typed, JournalTypedEvidence.Node.class);
            if (node == null) return "no typed copy";
            if (!inputType.equals(node.type())) return "the typed copy is of another type";
            var assessment = JournalTypedEvidence.assess(node, expected);
            if (assessment.status() != JournalTypedEvidence.DecodeStatus.RECONSTRUCTABLE)
                return "the typed copy does not reconstruct (" + assessment.status() + "): " + assessment.detail();
            return same(input, JournalTypedEvidence.display(node), false) ? null
                    : "the input differs from its typed copy";
        } catch (IOException | RuntimeException failure) {
            return "unreadable typed copy: " + failure.getClass().getSimpleName();
        }
    }

    /**
     * The entry-selection block of a journal record, validated whole and recursively: the typed copy must
     * reconstruct the production Entry completely, with every component present, typed and accepted by its
     * constructor, and the input must be exactly its display.
     */
    public static String journalEntryDefect(JsonNode input, JsonNode typed) {
        try {
            var node = JSON.treeToValue(typed, JournalTypedEvidence.Node.class);
            var assessment = JournalTypedEvidence.assess(node, TradingDecisions.Entry.class);
            if (assessment.status() != JournalTypedEvidence.DecodeStatus.RECONSTRUCTABLE)
                return "the typed entry block does not reconstruct (" + assessment.status() + "): "
                        + assessment.detail();
            return same(input, JournalTypedEvidence.display(node), false) ? null
                    : "the entry block differs from its typed copy";
        } catch (IOException | RuntimeException failure) {
            return "unreadable typed entry block: " + failure.getClass().getSimpleName();
        }
    }

    /**
     * The entry-selection block of a decision row. It must read back as the production Entry and be written again
     * as it stands, so that no field is unknown, absent, wrongly typed or, where derived, contradictory.
     */
    public static String rowEntryDefect(JsonNode block) {
        if (block == null || !block.isObject()) return "not an entry block";
        try {
            ObjectNode components = block.deepCopy();
            components.remove("sideSteps");
            for (var side : components.path("sides"))
                if (side instanceof ObjectNode object) object.remove(List.of("steps", "candidateAssessments"));
            var entry = JSON.treeToValue(components, TradingDecisions.Entry.class);
            var written = JSON.readTree(JSON.writeValueAsString(entry));
            return same(block, written, true) ? null : "not the written form of an entry selection";
        } catch (IOException | RuntimeException failure) {
            return "not an entry selection: " + failure.getClass().getSimpleName();
        }
    }

    /** Numbers by value, missing and null distinct, arrays in order except, where asked, the strike sets. */
    private static boolean same(JsonNode a, JsonNode b, boolean strikeSets) {
        if (a == null || b == null) return a == b;
        if (a.isNumber() || b.isNumber()) {
            BigDecimal x = number(a), y = number(b);
            // A value that is not finite has no number; it is stored as its text.
            if (x == null || y == null) return a.asText().equals(b.asText());
            return a.isNumber() && b.isNumber() && x.compareTo(y) == 0;
        }
        if (a.isObject() && b.isObject()) {
            if (a.size() != b.size()) return false;
            for (var names = a.fieldNames(); names.hasNext();) {
                var name = names.next();
                if (!b.has(name)) return false;
                JsonNode x = a.get(name), y = b.get(name);
                if (strikeSets && name.equals("strikes") && x.isArray() && y.isArray()) {
                    x = sorted(x);
                    y = sorted(y);
                }
                if (!same(x, y, strikeSets)) return false;
            }
            return true;
        }
        if (a.isArray() && b.isArray()) {
            if (a.size() != b.size()) return false;
            for (int i = 0; i < a.size(); i++) if (!same(a.get(i), b.get(i), strikeSets)) return false;
            return true;
        }
        return a.equals(b);
    }

    private static BigDecimal number(JsonNode node) {
        try {
            return new BigDecimal(node.asText());
        } catch (NumberFormatException notFinite) {
            return null;
        }
    }

    private static JsonNode sorted(JsonNode array) {
        var out = new ArrayList<JsonNode>();
        array.forEach(out::add);
        out.sort(Comparator.comparing((JsonNode n) -> n.isNumber() ? n.decimalValue() : BigDecimal.ZERO));
        var copy = JSON.createArrayNode();
        out.forEach(copy::add);
        return copy;
    }
}
