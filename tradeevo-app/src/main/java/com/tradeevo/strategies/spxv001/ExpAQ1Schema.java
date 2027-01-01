package com.tradeevo.strategies.spxv001;

import java.io.IOException;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;

import com.fasterxml.jackson.databind.JsonNode;

/**
 * Checks one evidence document, on its own, against the closed schema of exp-aq1-document-schema.txt. It reads the
 * document as stored and normalizes nothing. It says nothing about whether a valid value is the expected one.
 */
final class ExpAQ1Schema {
    static final String RESOURCE = "/spxv001/exp-aq1-document-schema.txt";

    /** path is dotted under the document's root name, with [] for an array element. */
    record Defect(String path, String what) {}

    record Field(String name, String spec, boolean nullable) {}

    private static final Pattern UUID_FORM = Pattern.compile("[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}"),
            INTEGER_KEY = Pattern.compile("0|[1-9][0-9]*"),
            LEG_KEY = Pattern.compile("Leg\\[series=Series\\[id=[^\\],]+, expiration=[0-9]{4}-[0-9]{2}-[0-9]{2}\\], "
                    + "type=(CALL|PUT), strike=[0-9]+(\\.[0-9]+)?(E\\+[0-9]+)?\\]");
    private static final Set<String> NOT_FINITE = Set.of("NaN", "Infinity", "-Infinity");

    private static final Text TEXT = load();

    private record Text(String version, String sha256, Map<String, String> roots, Map<String, List<Field>> types,
                        Map<String, Set<String>> enums, Map<String, List<String>> unions) {}

    private ExpAQ1Schema() {}

    static String version() { return TEXT.version(); }
    /** SHA-256 of the schema as packaged. */
    static String sha256() { return TEXT.sha256(); }
    static Set<String> documents() { return TEXT.roots().keySet(); }
    static Map<String, List<Field>> types() { return TEXT.types(); }
    static Map<String, Set<String>> enums() { return TEXT.enums(); }

    /** Every defect of the document; root is session, decision, preparation, binding or result. */
    static List<Defect> defects(String root, JsonNode document) {
        var type = TEXT.roots().get(root);
        if (type == null) throw new IllegalArgumentException("No schema for a " + root + " document");
        var out = new ArrayList<Defect>();
        check(type, root, document, out);
        return out;
    }

    private static void check(String spec, String path, JsonNode node, List<Defect> out) {
        if (spec.startsWith("list<") || spec.startsWith("set<")) {
            elements(spec, path, node, out);
        } else if (spec.startsWith("map<")) {
            entries(spec, path, node, out);
        } else if (TEXT.types().containsKey(spec)) {
            object(spec, path, node, out);
        } else if (TEXT.unions().containsKey(spec)) {
            // The member with the document's own field names, else the one it is closest to.
            String best = null;
            int shared = -1;
            for (var member : TEXT.unions().get(spec)) {
                int count = 0;
                for (var field : TEXT.types().get(member)) if (node.has(field.name())) count++;
                if (count > shared) {
                    shared = count;
                    best = member;
                }
            }
            object(best, path, node, out);
        } else if (!value(spec, node)) {
            out.add(new Defect(path, (spec.startsWith("=") ? "not the value " + spec.substring(1)
                    : "not of the type " + spec) + ": " + shown(node)));
        }
    }

    private static void object(String type, String path, JsonNode node, List<Defect> out) {
        if (!node.isObject()) {
            out.add(new Defect(path, "not of the type " + type + ": " + shown(node)));
            return;
        }
        var fields = TEXT.types().get(type);
        var known = new java.util.HashSet<String>();
        for (var field : fields) {
            known.add(field.name());
            var value = node.get(field.name());
            String at = path + "." + field.name();
            if (value == null) out.add(new Defect(at, "required field is missing"));
            else if (value.isNull()) {
                if (!field.nullable() && !field.spec().equals("null"))
                    out.add(new Defect(at, "null where a value is required"));
            } else check(field.spec(), at, value, out);
        }
        node.fieldNames().forEachRemaining(name -> {
            if (!known.contains(name)) out.add(new Defect(path + "." + name, "unknown field"));
        });
    }

    private static void elements(String spec, String path, JsonNode node, List<Defect> out) {
        if (!node.isArray()) {
            out.add(new Defect(path, "not of the type " + spec + ": " + shown(node)));
            return;
        }
        String element = spec.substring(spec.indexOf('<') + 1, spec.length() - 1);
        var members = spec.startsWith("set<") ? new java.util.TreeSet<BigDecimal>() : null;
        for (var item : node) {
            check(element, path + "[]", item, out);
            if (members != null && item.isNumber() && !members.add(item.decimalValue()))
                out.add(new Defect(path + "[]", "a repeated member"));
        }
    }

    private static void entries(String spec, String path, JsonNode node, List<Defect> out) {
        if (!node.isObject()) {
            out.add(new Defect(path, "not of the type " + spec + ": " + shown(node)));
            return;
        }
        int comma = spec.indexOf(',');
        String key = spec.substring(4, comma), value = spec.substring(comma + 1, spec.length() - 1);
        node.fields().forEachRemaining(entry -> {
            var name = entry.getKey();
            boolean keyed = switch (key) {
                case "string" -> !name.isBlank();
                case "int" -> INTEGER_KEY.matcher(name).matches();
                case "Valuations.Leg" -> LEG_KEY.matcher(name).matches();
                default -> TEXT.enums().get(key).contains(name);
            };
            if (!keyed) out.add(new Defect(path, "not of the type " + spec + ": the key " + name));
            else if (entry.getValue().isNull()) out.add(new Defect(path + "." + name, "null where a value is required"));
            else check(value, path + "." + name, entry.getValue(), out);
        });
    }

    private static boolean value(String spec, JsonNode node) {
        if (spec.startsWith("=")) return node.isTextual() && node.textValue().equals(spec.substring(1));
        var allowed = TEXT.enums().get(spec);
        if (allowed != null) return node.isTextual() && allowed.contains(node.textValue());
        return switch (spec) {
            case "bool" -> node.isBoolean();
            case "int" -> node.isIntegralNumber();
            case "nonzero" -> node.isIntegralNumber() && node.decimalValue().signum() != 0;
            case "decimal" -> finite(node);
            case "amount", "duration" -> finite(node) && node.decimalValue().signum() >= 0;
            case "double" -> node.isNumber() || node.isTextual() && NOT_FINITE.contains(node.textValue());
            case "string" -> node.isTextual();
            case "text" -> node.isTextual() && !node.textValue().isBlank();
            case "uuid" -> node.isTextual() && UUID_FORM.matcher(node.textValue()).matches();
            case "instant", "date", "time" -> node.isTextual() && parses(spec, node.textValue());
            // Holds nothing: the field is written, and only as null.
            case "null" -> false;
            default -> throw new IllegalStateException("Unknown schema type " + spec);
        };
    }

    private static boolean finite(JsonNode node) {
        return node.isNumber() && !((node.isDouble() || node.isFloat()) && !Double.isFinite(node.doubleValue()));
    }

    private static boolean parses(String spec, String text) {
        try {
            switch (spec) {
                case "instant" -> Instant.parse(text);
                case "date" -> LocalDate.parse(text);
                default -> LocalTime.parse(text);
            }
            return true;
        } catch (DateTimeParseException e) {
            return false;
        }
    }

    private static String shown(JsonNode node) {
        var text = node.toString();
        return text.length() > 80 ? text.substring(0, 80) + "..." : text;
    }

    private static Text load() {
        byte[] bytes;
        try (var stream = ExpAQ1Schema.class.getResourceAsStream(RESOURCE)) {
            if (stream == null) throw new IllegalStateException("STOP: the document schema is not packaged");
            bytes = stream.readAllBytes();
        } catch (IOException e) {
            throw new java.io.UncheckedIOException(e);
        }
        String version = null;
        var roots = new LinkedHashMap<String, String>();
        var types = new LinkedHashMap<String, List<Field>>();
        var enums = new LinkedHashMap<String, Set<String>>();
        var unions = new LinkedHashMap<String, List<String>>();
        List<Field> fields = null;
        // Line endings are a property of the checkout, not of the schema.
        var lines = new String(bytes, StandardCharsets.UTF_8).replace("\r\n", "\n");
        for (var line : lines.split("\n")) {
            if (line.isBlank() || line.startsWith("#")) continue;
            var parts = line.strip().split(" ");
            if (line.startsWith("  ")) {
                boolean nullable = parts[1].endsWith("?");
                fields.add(new Field(parts[0], nullable ? parts[1].substring(0, parts[1].length() - 1) : parts[1],
                        nullable));
                continue;
            }
            switch (parts[0]) {
                case "schema" -> version = parts[1] + " " + parts[2];
                case "root" -> roots.put(parts[1], parts[2]);
                case "type" -> types.put(parts[1], fields = new ArrayList<>());
                case "enum" -> enums.put(parts[1], Set.of(java.util.Arrays.copyOfRange(parts, 3, parts.length)));
                case "union" -> unions.put(parts[1], List.of(java.util.Arrays.copyOfRange(parts, 3, parts.length)));
                default -> throw new IllegalStateException("Unknown schema line: " + line);
            }
        }
        try {
            var digest = MessageDigest.getInstance("SHA-256").digest(lines.getBytes(StandardCharsets.UTF_8));
            return new Text(version, HexFormat.of().formatHex(digest), java.util.Collections.unmodifiableMap(roots),
                    types, enums, unions);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }
}
