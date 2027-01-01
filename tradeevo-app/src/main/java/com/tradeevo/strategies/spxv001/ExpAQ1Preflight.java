package com.tradeevo.strategies.spxv001;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.Instant;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.tradeevo.core.engine.EngineVersion;
import com.tradeevo.strategies.spxv002.LifecycleCoverage;
import com.tradeevo.strategies.spxv002.V002Inputs.SessionContext;

/**
 * G3, the full-population lifecycle preflight (LC-1 to LC-4 and LC-6). It qualifies inputs and prepares MODEL
 * snapshots; it starts no session, evaluates no rule and produces no order, fill or outcome. LC-5 is a
 * capability shown by controlled fixtures.
 */
final class ExpAQ1Preflight {
    /** The population the protocol fixes, or the synthetic one of a controlled test. */
    record Expected(int present, int traded, int noTrade, Set<LocalDate> affected, Set<LocalDate> replayed) {
        static final Expected PROTOCOL = new Expected(148, 143, 5, Set.copyOf(ExpAQ1Plan.AFFECTED),
                Set.copyOf(java.util.stream.Stream.concat(ExpAQ1Plan.AFFECTED.stream(), ExpAQ1Plan.VERIFICATION.stream())
                        .toList()));
    }

    private record LedgerOnly(String history, List<String> gaps, int rejected) {}

    private ExpAQ1Preflight() {}

    static void run(V002HistoricalPopulation.Population population, Path archive, Path reference, Path originalExperiment,
            Path output) throws IOException {
        ExpAQ1Evidence.requireReference(reference, ExpAQ1Evidence.REFERENCE_SHA256, ExpAQ1Evidence.REFERENCE_RUN_ID,
                ExpAQ1Evidence.REFERENCE_SOURCE);
        ExpAQ1Evidence.requireChecksums(originalExperiment, ExpAQ1Evidence.ORIGINAL_SHA256);
        ExpAQ1.requireConfiguration(population, reference);
        var original = ExpAQ1Compare.JSON.readTree(
                Files.readString(originalExperiment.resolve("control/lifecycle-preflight.json")));
        run(population, archive, reference, original, Expected.PROTOCOL, output);
    }

    static void run(V002HistoricalPopulation.Population population, Path archive, Path referenceRoot,
            JsonNode originalPreflight, Expected expected, Path output) throws IOException {
        var dates = new TreeSet<>(population.calendar().sessions().keySet());
        var reference = ExpAQ1Evidence.records(referenceRoot, dates);
        var entries = ExpAReplay.read(referenceRoot, Map.of());
        Files.createDirectory(output);

        Map<LocalDate, LedgerOnly> before = new TreeMap<>();
        ExpAReplay.sessions(population, archive, VixInputPolicy.LEDGER_ONLY, (date, raw, prepared, context) -> {
            int rejected = (int) VixQ1.qualify(prepared.history().vix()).stream().filter(r -> r.status().rejected()).count();
            before.put(date, new LedgerOnly(digest(prepared), gaps(entries, date, prepared, population), rejected));
        });

        Map<LocalDate, String> originalSettlements = new TreeMap<>();
        for (var row : originalPreflight.path("sessions"))
            originalSettlements.put(LocalDate.parse(row.path("date").asText()), row.path("settlementSpot").asText());
        Map<LocalDate, List<String>> originalGaps = new TreeMap<>();
        for (var row : originalPreflight.path("categoryAGaps"))
            originalGaps.computeIfAbsent(LocalDate.parse(row.path("date").asText()), d -> new ArrayList<>())
                    .add(gapText(row.path("slot").asInt(), row.path("nominal").asText(), row.path("missing")));

        List<Map<String, Object>> rows = new ArrayList<>(), blocking = new ArrayList<>();
        List<String> gapMismatches = new ArrayList<>(), inputMismatches = new ArrayList<>(),
                preparationMismatches = new ArrayList<>(), contextMismatches = new ArrayList<>(),
                settlementMismatches = new ArrayList<>(), unexpectedRejections = new ArrayList<>();
        int[] counts = new int[4]; // present, traded, no-trade, traded and not replayed
        ExpAReplay.sessions(population, archive, VixInputPolicy.VIX_Q1, (date, raw, prepared, context) -> {
            counts[0]++;
            var old = before.get(date);
            var session = reference.sessions().get(date);
            boolean affected = expected.affected().contains(date);
            var row = new LinkedHashMap<String, Object>();
            row.put("date", date);
            row.put("affected", affected);
            row.put("rejectedVixRows", old.rejected());
            if ((old.rejected() > 0) != affected) unexpectedRejections.add(date.toString());
            if (session == null) {
                blocking.add(issue(date, "NO_REFERENCE_SESSION"));
                rows.add(row);
                return;
            }
            boolean sameInputs = digest(prepared).equals(old.history());
            row.put("inputsEqualLedgerOnly", sameInputs);
            if (!affected && !sameInputs) inputMismatches.add(date.toString());
            var preparation = preparationDifferences(reference, date, prepared);
            row.put("preparationEqualsReference", preparation.isEmpty());
            if (!preparation.isEmpty()) preparationMismatches.add(date + " " + preparation.getFirst().path());
            boolean sameContext = contextEquals(reference, date, context);
            row.put("priorContextEqualsReference", sameContext);
            if (!sameContext) contextMismatches.add(date.toString());

            var entry = entries.entry(date);
            var filled = entry.orders().values().stream().filter(o -> !o.fills().isEmpty()).toList();
            var position = session.path("position");
            if (!position.isObject()) {
                if (!filled.isEmpty()) blocking.add(issue(date, "FILL_WITHOUT_POSITION"));
                counts[2]++;
                row.put("traded", false);
                rows.add(row);
                return;
            }
            counts[1]++;
            row.put("traded", true);
            if (!expected.replayed().contains(date)) counts[3]++;
            var order = filled.size() == 1 ? filled.getFirst().order() : null;
            var check = order == null ? null : entry.checks().get(order.nominal());
            if (check == null || check.selected() == null || !check.selected().pair().equals(order.pair())) {
                blocking.add(issue(date, "RECORDED_ENTRY_NOT_LOADABLE"));
                rows.add(row);
                return;
            }
            var pair = order.pair();
            var settlement = prepared.settlement();
            if (settlement == null || !pair.series().equals(settlement.series()) || !pair.series().equals(prepared.series()))
                blocking.add(issue(date, "SETTLEMENT_OR_SERIES_UNAVAILABLE"));
            else {
                var mapped = population.settlements().required("dates").required(date.toString()).required("value");
                boolean same = settlement.spot().compareTo(new java.math.BigDecimal(mapped.asText())) == 0
                        && (!originalSettlements.containsKey(date) || settlement.spot()
                        .compareTo(new java.math.BigDecimal(originalSettlements.get(date))) == 0);
                row.put("settlementConfirmed", same);
                if (!same) settlementMismatches.add(date.toString());
            }
            var gaps = gaps(entries, date, prepared, population);
            row.put("entryDecision", order.nominal());
            row.put("gaps", gaps);
            row.put("originalGaps", originalGaps.getOrDefault(date, List.of()));
            if (affected) {
                var added = new ArrayList<>(gaps);
                added.removeAll(old.gaps());
                var removed = new ArrayList<>(old.gaps());
                removed.removeAll(gaps);
                row.put("gapsAddedByPolicy", added);
                row.put("gapsRemovedByPolicy", removed);
            } else if (!gaps.equals(originalGaps.getOrDefault(date, List.of()))) gapMismatches.add(date.toString());
            rows.add(row);
        });

        try (var writer = Files.newBufferedWriter(output.resolve("lc-sessions.jsonl"), StandardOpenOption.CREATE_NEW)) {
            for (var row : rows) V002HistoricalPopulation.line(writer, row);
        }
        boolean complete = counts[0] == expected.present() && counts[1] == expected.traded()
                && counts[2] == expected.noTrade();
        var matrix = new LinkedHashMap<String, Object>();
        matrix.put("LC1", item(complete && blocking.isEmpty() && preparationMismatches.isEmpty(),
                "traded sessions checked from the recorded entry to settlement", counts[1], blocking));
        matrix.put("LC2", item(complete && gapMismatches.isEmpty() && blocking.isEmpty(),
                "unaffected gap lists equal the original ones; affected lists recorded", counts[1], gapMismatches));
        matrix.put("LC3", item(complete && inputMismatches.isEmpty() && preparationMismatches.isEmpty(),
                "whole-session qualified VIX, bars, listings and MODEL snapshots equal; traded sessions not replayed",
                counts[3], concat(inputMismatches, preparationMismatches)));
        matrix.put("LC4", item(complete && settlementMismatches.isEmpty() && blocking.isEmpty(),
                "official settlement values equal the pinned mapping and the original preflight", counts[1],
                settlementMismatches));
        matrix.put("LC5", Map.of("status", "CONTROLLED_FIXTURES", "evidence", "capability tests, not this preflight"));
        matrix.put("LC6", item(complete && contextMismatches.isEmpty(),
                "prior-session context equals the recorded binding", counts[0], contextMismatches));
        boolean passed = complete && unexpectedRejections.isEmpty() && matrix.entrySet().stream()
                .filter(e -> !e.getKey().equals("LC5"))
                .allMatch(e -> "PASS".equals(((Map<?, ?>) e.getValue()).get("status")));
        var result = new LinkedHashMap<String, Object>();
        result.put("experiment", ExpAQ1Plan.EXPERIMENT);
        result.putAll(ExpAQ1Contract.identity());
        result.put("comparisonRegisterSha256", ExpAQ1Compare.registerSha256());
        result.put("status", passed ? "PASS" : "BLOCKED");
        result.put("strategySessionsRun", 0);
        result.put("engine", EngineVersion.current());
        result.put("present", counts[0]);
        result.put("traded", counts[1]);
        result.put("noTrade", counts[2]);
        result.put("rejectionsOutsideAffectedSessions", unexpectedRejections);
        result.put("matrix", matrix);
        result.put("finishedAt", Instant.now());
        V002HistoricalPopulation.writeNew(output.resolve("lc-matrix.json"), result);
    }

    private static List<String> concat(List<String> a, List<String> b) {
        var out = new ArrayList<>(a);
        out.addAll(b);
        return out;
    }

    private static Map<String, Object> issue(LocalDate date, String issue) {
        return Map.of("date", date, "issue", issue);
    }

    private static Map<String, Object> item(boolean passed, String evidence, int sessions, List<?> failures) {
        var out = new LinkedHashMap<String, Object>();
        out.put("status", passed ? "PASS" : "BLOCKED");
        out.put("evidence", evidence);
        out.put("sessions", sessions);
        out.put("failures", failures);
        return out;
    }

    private static String gapText(int slot, String nominal, JsonNode missing) {
        var names = new ArrayList<String>();
        missing.forEach(m -> names.add(m.asText()));
        return slot + " " + java.time.LocalTime.parse(nominal) + " " + String.join(",", names);
    }

    private static List<String> gaps(ExpAReplay.Original entries, LocalDate date, V001HistoricalInputs.Prepared prepared,
            V002HistoricalPopulation.Population population) throws IOException {
        var entry = entries.entry(date);
        if (entry == null) return List.of();
        var filled = entry.orders().values().stream().filter(o -> !o.fills().isEmpty()).toList();
        if (filled.size() != 1) return List.of();
        var order = filled.getFirst().order();
        return LifecycleCoverage.gaps(prepared.day(), prepared.history(), order.pair(), order.nominal(),
                        population.configuration()).stream()
                .map(g -> gapText((Integer) g.get("slot"), (String) g.get("nominal"),
                        ExpAQ1Compare.JSON.valueToTree(g.get("missing"))))
                .toList();
    }

    /** Everything a session can consume from the historical preparation; listing strikes are a set. */
    private static String digest(V001HistoricalInputs.Prepared prepared) {
        var json = ExpAQ1Compare.JSON_WRITER;
        var history = prepared.history();
        var tree = json.createObjectNode();
        tree.set("bars", json.valueToTree(history.bars()));
        tree.set("vix", json.valueToTree(history.vix()));
        tree.set("snapshots", json.valueToTree(history.snapshots()));
        ArrayNode listings = tree.putArray("listings");
        for (var listing : history.listings()) {
            var node = listings.addObject();
            node.put("series", listing.series().toString());
            node.put("type", listing.type().name());
            node.put("available", listing.available().toString());
            node.put("strikes", new TreeSet<>(listing.strikes()).toString());
        }
        return new ExpAQ1Compare(ExpAQ1Register.Comparison.C, NONE, NONE).digest("history", tree, NONE);
    }

    private static final ExpAQ1Compare.Identity NONE = new ExpAQ1Compare.Identity(null, null, null);

    private static List<ExpAQ1Compare.Difference> preparationDifferences(ExpAQ1Evidence.Records reference, LocalDate date,
            V001HistoricalInputs.Prepared prepared) throws IOException {
        var current = ExpAQ1Compare.JSON_WRITER.valueToTree(Map.of("provenance", prepared.provenance(),
                "coverageIssues", prepared.issues(), "pricingEvidence", prepared.pricingEvidence()));
        var recorded = ExpAQ1Compare.JSON.readTree(reference.artifact(date, "v001-preparation").toFile());
        var compare = new ExpAQ1Compare(ExpAQ1Register.Comparison.C, NONE, NONE);
        compare.document(date.toString(), "preparation", recorded, (JsonNode) current);
        return compare.differences();
    }

    private static boolean contextEquals(ExpAQ1Evidence.Records reference, LocalDate date, SessionContext context)
            throws IOException {
        var recorded = ExpAQ1Compare.JSON.readTree(reference.artifact(date, "v002-binding").toFile()).path("context");
        var compare = new ExpAQ1Compare(ExpAQ1Register.Comparison.C, NONE, NONE);
        compare.record(date.toString(), "context", recorded, ExpAQ1Compare.JSON_WRITER.valueToTree(context));
        return compare.matches();
    }
}
