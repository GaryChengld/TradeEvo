package com.tradeevo.strategies.spxv001;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.UUID;
import java.util.function.Consumer;
import java.util.regex.Pattern;

import com.fasterxml.jackson.databind.JsonNode;
import com.tradeevo.strategies.spxv002.ExitArm;

/**
 * Supplement C2: the one closed exception for unavailable original files of arm A1 (sections 2, 3 and 8.2). The
 * retained session and decision records stand by value for result and binding; preparation and original journal
 * are NOT_ASSESSABLE. Any other missing or different file keeps its existing failure.
 *
 * <p>The original run identifiers are read from the frozen supplement itself, verified by its Git blob, so that no
 * record of the private evidence is kept in this source.
 */
final class ExpAQ1A1 {
    static final ExitArm ARM = ExitArm.A1_NO_R2;
    static final String LABEL = "RETAINED_BY_VALUE_RECORD", REUSED = "REUSED_ORIGINAL_POLICY_RECORD",
            QUALIFIED = "PASS_WITHIN_RETAINED_RECORD_SCOPE";
    static final Map<String, String> LIMITATIONS = Map.of("A1_PREPARATION", "NOT_ASSESSABLE",
            "A1_ORIGINAL_JOURNAL", "NOT_ASSESSABLE");
    private static final String FOLDER = "treatments/A1_NO_R2/", SESSIONS = "sessions.jsonl",
            DECISIONS = "decisions.jsonl";

    /**
     * The day markers of the accepted original file, beside its session records: fixed by the Coordinator's decision
     * on how C2 section 3 counts that file, not by the frozen text.
     */
    static final int CLOSED_DAY_MARKERS = 73, MISSING_SOURCE_MARKERS = 17;

    /** The closed list of section 2.1, line for line: no other file type and no other scope. */
    private static final List<String> FILE_TYPES = List.of("| Original A1 per-run file | Sessions | Files |",
            "|---|---|---:|", "| Preparation | All 15 | 15 |", "| Binding | All 15 | 15 |",
            "| Result | All 15 | 15 |", "| Journal | The 5 affected | 5 |", "| **Total** | | **50** |");
    private static final Pattern RUN_ROW = Pattern.compile("\\| (2026-\\d\\d-\\d\\d) \\| (Unaffected|\\*\\*Affected\\*\\*)"
            + " \\| `([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})` \\|");

    /** The values C2 fixes in sections 2.2 and 3; journalDates are the sessions whose original journal is listed. */
    record Frozen(int sessionRecords, int decisionRecords, int runDecisionRecords, String sessionsSha256,
                  String decisionsSha256, Map<LocalDate, String> runs, Set<LocalDate> journalDates,
                  int closedDayMarkers, int missingSourceMarkers) {}

    /** The verified retained records of the arm. */
    record Retained(Frozen frozen, ExpAQ1Evidence.Records records, String inputPolicy, int closedDayMarkers,
                    int missingSourceMarkers) {
        /** The closed list of section 2, by inventory key. */
        Set<String> unavailable() {
            var out = new TreeSet<String>();
            frozen.runs().keySet().forEach(date -> names(frozen, date)
                    .forEach(name -> out.add("original/" + ARM + "/" + date + "/" + name)));
            return out;
        }

        /** Section 8.2, for a value taken from the record of one listed or reused session. */
        Map<String, Object> provenance(LocalDate date) { return label(date, List.of(LABEL)); }

        /** The A1 records of the combined population that are reused: every session C2 does not rerun. */
        List<Map<String, Object>> population() {
            return records.sessions().keySet().stream().filter(date -> !ExpAQ1Plan.AFFECTED.contains(date))
                    .map(date -> label(date, List.of(REUSED, LABEL))).toList();
        }

        private Map<String, Object> label(LocalDate date, List<String> labels) {
            var out = new LinkedHashMap<String, Object>();
            out.put("labels", labels);
            out.put("arm", ARM.name());
            out.put("session", date.toString());
            out.put("originalRunId", records.row(date).required("runId").asText());
            out.put("sourceFile", FOLDER + SESSIONS);
            out.put("sourceSha256", frozen.sessionsSha256());
            out.put("decisionsFile", FOLDER + DECISIONS);
            out.put("decisionsSha256", frozen.decisionsSha256());
            out.put("inputPolicy", inputPolicy);
            out.put("ORIGINAL_PER_RUN_FILE", "UNAVAILABLE");
            out.put("evidenceSupplementCommit", ExpAQ1Contract.C2_COMMIT);
            out.put("evidenceSupplementBlob", ExpAQ1Contract.C2_BLOB);
            return out;
        }

        /** What the load verified, for a receipt. */
        Map<String, Object> verification() {
            var out = new LinkedHashMap<String, Object>();
            out.put("totalJsonlRecords", records.sessions().size() + closedDayMarkers + missingSourceMarkers);
            out.put("sessionRecords", records.sessions().size());
            out.put("closedDayMarkers", closedDayMarkers);
            out.put("missingSourceMarkers", missingSourceMarkers);
            out.put("decisionRecords", records.decisions().values().stream().mapToInt(List::size).sum());
            out.put("listedRuns", frozen.runs().size());
            out.put("listedRunDecisionRecords",
                    frozen.runs().keySet().stream().mapToInt(d -> records.decisions(d).size()).sum());
            out.put("sessionsSha256", frozen.sessionsSha256());
            out.put("decisionsSha256", frozen.decisionsSha256());
            out.put("originalManifestAssociation", "VERIFIED");
            out.put("requiredFields", "VERIFIED");
            out.put("inputPolicy", inputPolicy);
            return out;
        }
    }

    private static List<String> names(Frozen frozen, LocalDate date) {
        var out = new ArrayList<>(List.of("v001-preparation", "v002-binding", "v002-result"));
        if (frozen.journalDates().contains(date)) out.add("v002-journal");
        return out;
    }

    // The frozen document.

    static Frozen frozen(Path supplement) throws IOException {
        byte[] bytes = Files.readAllBytes(supplement);
        if (!ExpAQ1Contract.C2_BLOB.equals(gitBlob(bytes)))
            throw new IllegalStateException("STOP: the given document is not the frozen C2 supplement");
        var out = parse(new String(bytes, StandardCharsets.UTF_8));
        if (!out.sessionsSha256().equals(ExpAQ1Evidence.ORIGINAL_SHA256.get(FOLDER + SESSIONS))
                || !out.decisionsSha256().equals(ExpAQ1Evidence.ORIGINAL_SHA256.get(FOLDER + DECISIONS)))
            throw new IllegalStateException("STOP: C2 and the bound original checksums differ");
        return out;
    }

    static Frozen parse(String text) {
        var runs = new TreeMap<LocalDate, String>();
        var affected = new TreeSet<LocalDate>();
        if (!table(text, "### 2.1", "### 2.2").equals(FILE_TYPES))
            throw new IllegalStateException("STOP: the closed list's file types and scope are not those approved");
        var rows = table(text, "### 2.2", "## 3");
        if (rows.size() < 2 || !rows.get(0).equals("| Session | Group | Original A1 run |")
                || !rows.get(1).equals("|---|---|---|"))
            throw new IllegalStateException("STOP: the closed list's run table was not found");
        for (var line : rows.subList(2, rows.size())) {
            var row = RUN_ROW.matcher(line);
            if (!row.matches()) throw new IllegalStateException("STOP: a malformed row in the closed list");
            var date = LocalDate.parse(row.group(1));
            if (runs.containsKey(date) || runs.containsValue(row.group(3)))
                throw new IllegalStateException("STOP: the closed list names a session or a run twice");
            runs.put(date, row.group(3));
            if (!row.group(2).equals("Unaffected")) affected.add(date);
        }
        var approved = new TreeSet<>(ExpAQ1Plan.VERIFICATION);
        approved.addAll(ExpAQ1Plan.AFFECTED);
        if (!runs.keySet().equals(approved) || !affected.equals(new TreeSet<>(ExpAQ1Plan.AFFECTED)))
            throw new IllegalStateException("STOP: the closed list's runs are not those of the approved sessions");
        return new Frozen(number(text, "(?m)^\\| `sessions\\.jsonl` \\| ([0-9,]+)"),
                number(text, "(?m)^\\| `decisions\\.jsonl` \\| ([0-9,]+)"),
                number(text, "runs hold ([0-9,]+) decision records"),
                one(text, "(?m)^\\| `sessions\\.jsonl` \\|[^`\\n]*`([0-9a-f]{64})`"),
                one(text, "(?m)^\\| `decisions\\.jsonl` \\|[^`\\n]*`([0-9a-f]{64})`"), runs, affected, CLOSED_DAY_MARKERS,
                MISSING_SOURCE_MARKERS);
    }

    /** The table lines between two headings. */
    private static List<String> table(String text, String from, String to) {
        var lines = text.lines().map(String::stripTrailing).toList();
        int start = 0;
        while (start < lines.size() && !lines.get(start).startsWith(from)) start++;
        int end = start + 1;
        while (end < lines.size() && !lines.get(end).startsWith(to)) end++;
        if (end >= lines.size()) throw new IllegalStateException("STOP: the closed list was not found");
        return lines.subList(start + 1, end).stream().filter(line -> line.startsWith("|")).toList();
    }

    private static String one(String text, String pattern) {
        var found = Pattern.compile(pattern).matcher(text);
        if (!found.find()) throw new IllegalStateException("STOP: a value C2 fixes was not found");
        return found.group(1);
    }

    private static int number(String text, String pattern) {
        return Integer.parseInt(one(text, pattern).replace(",", ""));
    }

    /** The Git object name of these bytes as a file, which is how the frozen documents are identified. */
    static String gitBlob(byte[] bytes) {
        try {
            var digest = MessageDigest.getInstance("SHA-1");
            digest.update(("blob " + bytes.length + "\0").getBytes(StandardCharsets.US_ASCII));
            return HexFormat.of().formatHex(digest.digest(bytes));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    // The retained records.

    /** Every condition of C2 section 3.3; population is the set of sessions that must each have one record. */
    static Retained load(Path originalExperiment, Frozen frozen, Set<LocalDate> population, String originalSource)
            throws IOException {
        Path arm = originalExperiment.resolve(FOLDER);
        requireListedFilesAbsent(arm, frozen);
        require(arm, SESSIONS, frozen.sessionsSha256());
        require(arm, DECISIONS, frozen.decisionsSha256());
        requireManifest(originalExperiment, frozen);

        var sessions = new TreeMap<LocalDate, JsonNode>();
        var marked = new HashSet<LocalDate>();
        var markers = new LinkedHashMap<String, Integer>(Map.of("CALENDAR_CLOSED", 0, "MISSING_SOURCE_UNATTEMPTED", 0));
        lines(arm.resolve(SESSIONS), row -> {
            var date = date(row);
            // The run also marks closed days and days without source. Such a line names no run: not a session record.
            if (!row.has("variant") && !row.has("runId")) {
                var kind = row.path("disposition").asText();
                if (row.size() != 2 || !markers.containsKey(kind) || !marked.add(date) || population.contains(date))
                    throw new IllegalStateException("STOP: not a well-formed day marker: " + date);
                markers.merge(kind, 1, Integer::sum);
                return;
            }
            if (sessions.put(date, row) != null)
                throw new IllegalStateException("STOP: more than one record for the session " + date);
        });
        count(SESSIONS, frozen.sessionRecords(), sessions.size());
        if (markers.get("CALENDAR_CLOSED") != frozen.closedDayMarkers()
                || markers.get("MISSING_SOURCE_UNATTEMPTED") != frozen.missingSourceMarkers())
            throw new IllegalStateException("STOP: the day markers are not those of the accepted file");
        if (!sessions.keySet().equals(population))
            throw new IllegalStateException("STOP: not exactly one record for each session of the population");
        for (var run : frozen.runs().entrySet()) {
            var row = sessions.get(run.getKey());
            if (row == null)
                throw new IllegalStateException("STOP: no record of the listed session " + run.getKey());
            if (!run.getValue().equals(row.path("runId").textValue())
                    || !run.getValue().equals(row.path("result").path("binding").path("runId").textValue()))
                throw new IllegalStateException("STOP: run identifier of " + run.getKey()
                        + " differs from the listed one");
        }
        sessions.forEach((date, row) -> complete(date, row, originalSource));

        var decisions = new TreeMap<LocalDate, List<JsonNode>>();
        int decisionRecords = lines(arm.resolve(DECISIONS), row -> {
            var date = date(row);
            var session = sessions.get(date);
            if (session == null || !row.path("runId").equals(session.path("runId"))
                    || !row.path("variant").equals(session.path("variant")))
                throw new IllegalStateException("STOP: a decision record of " + date
                        + " does not have the session and run of its session record");
            schema("decision", row, date);
            decisions.computeIfAbsent(date, d -> new ArrayList<>()).add(row);
        });
        count(DECISIONS, frozen.decisionRecords(), decisionRecords);
        int listed = frozen.runs().keySet().stream().mapToInt(d -> decisions.getOrDefault(d, List.of()).size()).sum();
        count("the listed runs of " + DECISIONS, frozen.runDecisionRecords(), listed);

        return new Retained(frozen, new ExpAQ1Evidence.Records(arm, sessions, decisions, true),
                inputPolicy(originalExperiment), markers.get("CALENDAR_CLOSED"),
                markers.get("MISSING_SOURCE_UNATTEMPTED"));
    }

    /** A listed file that turns up is neither used nor ignored: the Coordinator decides (section 2.2). */
    private static void requireListedFilesAbsent(Path arm, Frozen frozen) {
        frozen.runs().forEach((date, run) -> {
            var artifacts = V002HistoricalPopulation.unitDirectory(arm, UUID.fromString(run)).resolve("artifacts");
            for (var name : names(frozen, date))
                if (Files.exists(artifacts.resolve(name + ".json")))
                    throw new IllegalStateException("STOP: the listed unavailable file " + name + " of " + date
                            + " exists; report it to the Coordinator");
        });
    }

    private static void require(Path arm, String file, String sha256) throws IOException {
        if (!Files.isRegularFile(arm.resolve(file)) || !ExpAReplay.sha256(arm.resolve(file)).equals(sha256))
            throw new IllegalStateException("STOP: checksum of " + file + " differs or the file is missing");
    }

    /** The arm is established by the checksum and by the original manifest entry: the records name no arm. */
    private static void requireManifest(Path originalExperiment, Frozen frozen) throws IOException {
        Path manifest = originalExperiment.resolve("evidence/manifest.json");
        var body = Files.isRegularFile(manifest) ? ExpAQ1Compare.read(manifest) : null;
        if (body != null && "EXP-V002-A".equals(body.path("experiment").asText())) {
            var found = new LinkedHashMap<String, List<String>>();
            body.path("inputs").fields().forEachRemaining(entry -> {
                var path = entry.getKey().replace('\\', '/');
                for (var file : List.of(SESSIONS, DECISIONS))
                    if (path.endsWith("/" + FOLDER + file))
                        found.computeIfAbsent(file, f -> new ArrayList<>()).add(entry.getValue().asText());
            });
            if (List.of(frozen.sessionsSha256()).equals(found.get(SESSIONS))
                    && List.of(frozen.decisionsSha256()).equals(found.get(DECISIONS))) return;
        }
        throw new IllegalStateException("STOP: the original manifest does not record these files as those of " + ARM);
    }

    /** Run, session and binding identity, the closed schema and so every required field. */
    private static void complete(LocalDate date, JsonNode row, String originalSource) {
        var result = row.path("result");
        var binding = result.path("binding");
        if (!result.isObject() || !binding.isObject())
            throw new IllegalStateException("STOP: no embedded result and binding in the record of " + date);
        schema("result", result, date);
        schema("binding", binding, date);
        schema("session", row, date);
        var own = new LinkedHashMap<String, JsonNode>();
        own.put("date", binding.path("context").path("day").path("date"));
        own.put("variant", binding.path("identity").path("variant"));
        own.put("runId", binding.path("runId"));
        own.put("disposition", result.path("status"));
        own.forEach((field, value) -> {
            if (!row.path(field).equals(value))
                throw new IllegalStateException("STOP: the record of " + date + " differs from its run in " + field);
        });
        if (!"E0_H".equals(row.path("variant").asText())
                || !originalSource.equals(binding.path("identity").path("implementation").asText()))
            throw new IllegalStateException("STOP: the record of " + date + " is not of the original E0_H runs");
    }

    private static void schema(String root, JsonNode node, LocalDate date) {
        var defects = ExpAQ1Schema.defects(root, node);
        if (!defects.isEmpty())
            throw new IllegalStateException("STOP: " + date + " " + defects.getFirst().path() + ": "
                    + defects.getFirst().what());
    }

    private static void count(String what, int expected, int actual) {
        if (expected != actual)
            throw new IllegalStateException("STOP: record count of " + what + " is " + actual + ", not " + expected);
    }

    private static LocalDate date(JsonNode row) {
        return LocalDate.parse(row.required("date").asText());
    }

    private static int lines(Path file, Consumer<JsonNode> sink) throws IOException {
        int count = 0;
        try (var reader = Files.newBufferedReader(file)) {
            for (String line; (line = reader.readLine()) != null; count++) sink.accept(ExpAQ1Compare.read(line));
        }
        return count;
    }

    /** As the original treatment manifest records it; a run that names none kept the ledger-only policy. */
    private static String inputPolicy(Path originalExperiment) throws IOException {
        var manifest = ExpAQ1Compare.read(originalExperiment.resolve("treatments/run-manifest.json"));
        var seen = new HashSet<JsonNode>(manifest.findValues("INPUT_QUALITY_POLICY_ID"));
        seen.addAll(manifest.findValues("inputQualityPolicy"));
        if (seen.size() > 1) throw new IllegalStateException("STOP: the original input policy is ambiguous");
        return VixInputPolicy.parse(seen.isEmpty() ? null : seen.iterator().next().textValue()).name();
    }
}
