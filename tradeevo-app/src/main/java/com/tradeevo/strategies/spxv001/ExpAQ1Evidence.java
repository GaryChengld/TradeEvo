package com.tradeevo.strategies.spxv001;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;

/** Verified, read-only loading of the corrected control reference and of the original treatment records. */
final class ExpAQ1Evidence {
    static final String REFERENCE_RUN_ID = "v002-r5-vix-q1-exploratory-001";
    static final String REFERENCE_SOURCE = "65296e20c07904f2c25bff600dd4f6dbe1fb84ce";
    static final String ORIGINAL_SOURCE = "c409e8a30bff57ce95137f6af53722394e29f946";
    /** As recorded for the corrected run when it was accepted. */
    static final Map<String, String> REFERENCE_SHA256 = Map.of(
            "run-manifest.json", "5ea30b72d92649ceeb902a39b585f36aeab0ab9994a0ec6b9e790c1c9a00ef09",
            "sessions.jsonl", "46250890c010bad62ac4ab7f8d99ef5cbaac3c996fbfafc94ed629b309a266fb",
            "decisions.jsonl", "ce155184b3be67dfee8cef00e1d2b78a667f1d7449fd2ae8e2455a1e3120b94e");
    /** Original EXP-V002-A records, relative to its run directory, as in its accepted evidence package. */
    static final Map<String, String> ORIGINAL_SHA256 = Map.of(
            "treatments/A1_NO_R2/sessions.jsonl", "6312c2e178a0cc8d2a5e33435dbe1eca0dc756f313eee2d2beaec364fbd82f07",
            "treatments/A1_NO_R2/decisions.jsonl", "27c7d300e68ea0043493d25f9404db0bb2b0268c01e906f11a62630597044ab7",
            "treatments/A2_NO_HARVEST/sessions.jsonl", "49e36f916575336d797a439599d969184ca6b2b46060c30dd7da3627b2d0ca24",
            "treatments/A2_NO_HARVEST/decisions.jsonl", "359f9a8c380a97007a94a7d04cc272a52d39576f1527f9340860558a62f27fcd",
            "treatments/A3_HOLD/sessions.jsonl", "81c2da120622488e404c258ff0baceaa35e3f5b41065328ba1352df89e13db02",
            "treatments/A3_HOLD/decisions.jsonl", "b3e5b065642c705fa4ce603e2897b535f8be152df940e1120781b71a5232c731",
            "control/lifecycle-preflight.json", "5c1ddad6073618bdb460471fce908a75abdfb5fc983526f387c2dd6f53155344");

    /**
     * Session rows and decision rows of one E-0/H run, keyed by date. retained marks the A1 records that C2 lets
     * stand by value for their unavailable per-run files; no artifact of theirs is ever read.
     */
    record Records(Path root, Map<LocalDate, JsonNode> sessions, Map<LocalDate, List<JsonNode>> decisions,
                   boolean retained) {
        Records(Path root, Map<LocalDate, JsonNode> sessions, Map<LocalDate, List<JsonNode>> decisions) {
            this(root, sessions, decisions, false);
        }

        /** The preparation, binding or result document of one session; null where C2 makes it NOT_ASSESSABLE. */
        JsonNode document(LocalDate date, String documentRoot) throws IOException {
            if (!retained) return ExpAQ1Compare.read(artifact(date, ARTIFACT_NAMES.get(documentRoot)));
            return switch (documentRoot) {
                case "preparation" -> null;
                case "binding" -> row(date).required("result").required("binding");
                case "result" -> row(date).required("result");
                default -> throw new IllegalArgumentException("No document " + documentRoot);
            };
        }

        Path artifact(LocalDate date, String name) {
            if (retained) throw new IllegalStateException("STOP: C2 gives no original per-run file of " + date);
            return V002HistoricalPopulation.unitDirectory(root,
                    java.util.UUID.fromString(row(date).required("runId").asText())).resolve("artifacts").resolve(name + ".json");
        }

        JsonNode row(LocalDate date) {
            var row = sessions.get(date);
            if (row == null) throw new IllegalStateException("No recorded session for " + date + " in " + root.getFileName());
            return row;
        }

        List<JsonNode> decisions(LocalDate date) { return decisions.getOrDefault(date, List.of()); }

        /** The three identifiers a comparison may map. All must be present and well formed. */
        ExpAQ1Compare.Identity identity(LocalDate date) {
            var row = row(date);
            return new ExpAQ1Compare.Identity(identifier(row.path("runId"), UUID, date),
                    identifier(row.path("result").path("sessionRun").path("id"), UUID, date),
                    identifier(row.path("result").path("binding").path("identity").path("implementation"), COMMIT, date));
        }

        private static String identifier(JsonNode node, java.util.regex.Pattern form, LocalDate date) {
            if (!node.isTextual() || !form.matcher(node.textValue()).matches())
                throw new IllegalStateException("STOP: missing or malformed run identifier in the record of " + date);
            return node.textValue();
        }
    }

    static final Map<String, String> ARTIFACT_NAMES = Map.of("preparation", "v001-preparation",
            "binding", "v002-binding", "result", "v002-result");

    private static final java.util.regex.Pattern UUID = java.util.regex.Pattern.compile(
            "[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}"), COMMIT = java.util.regex.Pattern.compile("[0-9a-f]{40}");

    private ExpAQ1Evidence() {}

    static void requireChecksums(Path root, Map<String, String> pins) throws IOException {
        for (var pin : pins.entrySet()) {
            Path file = root.resolve(pin.getKey());
            if (!Files.isRegularFile(file) || !ExpAReplay.sha256(file).equals(pin.getValue()))
                throw new IllegalStateException("STOP: evidence checksum mismatch or missing file: " + pin.getKey());
        }
    }

    /** The reference must be the accepted corrected run under VIX-Q1, byte for byte. */
    static void requireReference(Path root, Map<String, String> pins, String runId, String sourceCommit) throws IOException {
        requireChecksums(root, pins);
        var manifest = ExpAQ1Compare.JSON.readTree(Files.readString(root.resolve("run-manifest.json")));
        if (!runId.equals(manifest.path("runId").asText()) || !VixQ1.ID.equals(manifest.path("INPUT_QUALITY_POLICY_ID").asText())
                || !sourceCommit.equals(manifest.path("sourceCommit").asText()))
            throw new IllegalStateException("STOP: the reference is not the accepted corrected control run");
    }

    /**
     * The retained artifacts a comparison reads, by path relative to the evidence root, against their pinned
     * SHA-256. A file that is absent, different or not pinned refuses the comparison. An empty pin set is only for
     * controlled fixtures.
     */
    static void requireArtifacts(Records records, Set<LocalDate> dates, Set<LocalDate> withJournal,
                                 Map<String, String> pins, String prefix) throws IOException {
        for (var date : new java.util.TreeSet<>(dates)) {
            var names = new ArrayList<>(List.of("v001-preparation", "v002-binding", "v002-result"));
            if (withJournal.contains(date)) names.add("v002-journal");
            for (var name : names) {
                Path file = records.artifact(date, name);
                if (!Files.isRegularFile(file))
                    throw new IllegalStateException("STOP: missing retained artifact " + name + " of " + date);
                if (pins.isEmpty()) continue;
                String key = prefix + date + "/" + name;
                if (!ExpAReplay.sha256(file).equals(pins.get(key)))
                    throw new IllegalStateException("STOP: retained artifact differs from its pin: " + key);
            }
        }
    }

    /** The pins of the reference and original artifacts, measured 2026-12-24 and kept with the source. */
    static Map<String, String> artifactPins() throws IOException {
        var out = new TreeMap<String, String>();
        try (var stream = ExpAQ1Evidence.class.getResourceAsStream("/spxv001/exp-aq1-artifact-pins.sha256")) {
            if (stream == null) throw new IllegalStateException("STOP: the artifact pins are not packaged");
            for (var line : new String(stream.readAllBytes(), java.nio.charset.StandardCharsets.UTF_8).split("\\R")) {
                if (line.isBlank() || line.startsWith("#")) continue;
                var parts = line.strip().split("\\s+");
                if (parts.length != 2 || out.put(parts[1], parts[0]) != null)
                    throw new IllegalStateException("STOP: malformed artifact pin: " + line);
            }
        }
        if (out.isEmpty()) throw new IllegalStateException("STOP: the packaged artifact pins are empty");
        return out;
    }

    static final String ORIGINAL_INTEGRITY = "ORIGINAL_RUN_ARTIFACT_INTEGRITY",
            CURRENT_IDENTITY = "CURRENT_ARTIFACT_IDENTITY", POST_PIN = "POST_PIN_MODIFICATION_DETECTION";

    /**
     * What the pins do and do not establish, as every stage records it. They were measured after the runs, so they
     * never establish that an artifact is what its run wrote. verified says whether this stage checked artifacts
     * against them.
     */
    static Map<String, Object> integrity(Map<String, String> pins, boolean verified) throws IOException {
        return integrity(pins, verified, false);
    }

    /** retained says that C2 makes the A1 per-run files unavailable, so that their pins verify nothing. */
    static Map<String, Object> integrity(Map<String, String> pins, boolean verified, boolean retained)
            throws IOException {
        var out = new LinkedHashMap<String, Object>();
        out.put(ORIGINAL_INTEGRITY, "NOT_ESTABLISHED");
        out.put(CURRENT_IDENTITY, verified ? "VERIFIED" : "NOT_VERIFIED");
        out.put(POST_PIN, verified ? "ENABLED" : "NOT_ENFORCED");
        // The evidence behind the packaged pins, by count; it describes no other set.
        if (verified && pins.equals(artifactPins())) {
            var basis = new LinkedHashMap<String, Object>();
            basis.put("pinnedArtifacts", pins.size());
            if (retained) basis.put("unavailableUnderC2", 50);
            basis.put("referenceArtifactsWithEarlierMatchingRecord", 60);
            basis.put("originalJournalsWithEarlierMatchingRecord", retained ? 10 : 15);
            basis.put("artifactsWithCurrentChecksumOnly", retained ? 90 : 135);
            out.put("evidenceBasis", basis);
        }
        return out;
    }

    /**
     * G2 under C2: every pinned artifact is present and matches, except the closed list of unavailable A1 files,
     * which must be absent and is recorded as UNAVAILABLE.
     */
    static List<Map<String, Object>> inventory(Path reference, Path originalTreatments, Map<String, String> pins,
            ExpAQ1A1.Retained a1) throws IOException {
        var unavailable = a1 == null ? Set.<String>of() : a1.unavailable();
        if (!pins.keySet().containsAll(unavailable))
            throw new IllegalStateException("STOP: the unavailable list names an artifact that is not inventoried");
        var dates = pins.keySet().stream().map(k -> k.split("/")).map(p -> LocalDate.parse(p[p.length - 2]))
                .collect(java.util.stream.Collectors.toSet());
        var roots = new java.util.HashMap<Path, Records>();
        var out = new ArrayList<Map<String, Object>>();
        for (var pin : new TreeMap<>(pins).entrySet()) {
            var parts = pin.getKey().split("/");
            var row = new LinkedHashMap<String, Object>();
            row.put("artifact", pin.getKey());
            if (unavailable.contains(pin.getKey())) {
                row.put("status", "UNAVAILABLE");
            } else {
                Path root = parts[0].equals("reference") ? reference : originalTreatments.resolve(parts[1]);
                var records = roots.get(root);
                if (records == null) roots.put(root, records = records(root, dates));
                var date = LocalDate.parse(parts[parts.length - 2]);
                Path file = records.sessions().containsKey(date)
                        ? records.artifact(date, parts[parts.length - 1]) : null;
                if (file == null || !Files.isRegularFile(file) || !ExpAReplay.sha256(file).equals(pin.getValue()))
                    throw new IllegalStateException("STOP: required artifact missing or different: " + pin.getKey());
                row.put("status", "VERIFIED");
            }
            out.add(row);
        }
        return out;
    }

    /** E-0/H rows of the given dates; a run directory of one arm has only that variant. */
    static Records records(Path root, Set<LocalDate> dates) throws IOException {
        Map<LocalDate, JsonNode> sessions = new TreeMap<>();
        Map<LocalDate, List<JsonNode>> decisions = new TreeMap<>();
        read(root.resolve("sessions.jsonl"), dates, (date, row) -> {
            if (sessions.put(date, row) != null) throw new IllegalStateException("Duplicate recorded session " + date);
        });
        read(root.resolve("decisions.jsonl"), dates,
                (date, row) -> decisions.computeIfAbsent(date, d -> new ArrayList<>()).add(row));
        return new Records(root, sessions, decisions);
    }

    private interface Row { void accept(LocalDate date, JsonNode row); }

    private static void read(Path file, Set<LocalDate> dates, Row sink) throws IOException {
        try (var reader = Files.newBufferedReader(file)) {
            for (String line; (line = reader.readLine()) != null;) {
                var row = ExpAQ1Compare.read(line);
                if (!"E0_H".equals(row.path("variant").asText())) continue;
                var date = LocalDate.parse(row.required("date").asText());
                if (dates.contains(date)) sink.accept(date, row);
            }
        }
    }

    /**
     * Fixed-entry invariance (protocol section 3, parent section 5): position, entry orders, entry fills and the
     * stored entry record must equal the source exactly. Entry counts are not enough.
     */
    static List<ExpAQ1Compare.Difference> entryDifferences(JsonNode source, ExpAQ1Compare.Identity sourceIdentity,
            JsonNode replayed, ExpAQ1Compare.Identity replayIdentity) {
        var compare = new ExpAQ1Compare(ExpAQ1Register.Comparison.C, sourceIdentity, replayIdentity);
        compare.record("entry", "entry", entryView(source), entryView(replayed));
        return compare.differences();
    }

    private static ObjectNode entryView(JsonNode session) {
        var view = ExpAQ1Compare.JSON.createObjectNode();
        // A field absent on one side stays absent: it is not the same as an explicit null.
        if (session.has("position")) view.set("position", session.get("position"));
        var accounting = session.path("finalAccounting");
        if (!accounting.isObject()) throw new IllegalStateException("STOP: a session record without final accounting");
        if (accounting.has("entry")) view.set("storedEntry", accounting.get("entry"));
        var orders = view.putArray("entryOrders");
        Map<Long, JsonNode> ids = new LinkedHashMap<>();
        for (var order : accounting.path("orders"))
            if ("SELL_LIMIT".equals(order.path("order").path("action").asText())) {
                orders.add(order);
                ids.put(order.path("order").path("id").asLong(), order);
            }
        var fills = view.putObject("entryFills");
        accounting.path("fills").fields().forEachRemaining(fill -> {
            if (ids.containsKey(fill.getValue().path("orderId").asLong())) fills.set(fill.getKey(), fill.getValue());
        });
        return view;
    }
}
