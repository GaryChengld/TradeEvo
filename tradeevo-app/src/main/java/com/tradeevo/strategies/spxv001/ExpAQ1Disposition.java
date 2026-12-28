package com.tradeevo.strategies.spxv001;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;

import com.fasterxml.jackson.databind.JsonNode;

/**
 * C2 section 5.3: the disposition control of G7 for arm A1. The launcher identifies and records each difference in
 * retained evidence and each authorized limitation. It judges nothing: a difference is resolved only by an entry
 * of the Coordinator's record, and G8 does not start until every one is and readiness is confirmed.
 *
 * <p>Trust boundary: the record is written by or for the Coordinator, never by this software, and the operator passes
 * the SHA-256 the Coordinator states for it in their decision. Nothing here can authenticate a person: a proposed
 * record is no acceptance unless the Coordinator has stated its digest.
 */
final class ExpAQ1Disposition {
    private static final String DIFFERENCE = "RETAINED_DIFFERENCE", UNAVAILABILITY = "AUTHORIZED_UNAVAILABILITY";
    /** The only status that accepts each case that can be accepted at all. */
    private static final Map<String, String> ACCEPTING = Map.of("A", "ACCEPTED_BY_COORDINATOR",
            "C", "RESOLVED_BY_COORDINATOR");

    private static final String RECORD_TYPE = "EXP_V002_A_Q1_G7_COORDINATOR_ACCEPTANCE";
    private static final String DECISION = "coordinatorDecisionReference", READY = "coordinatorReadinessConfirmation";

    private ExpAQ1Disposition() {}

    /** Every retained-evidence difference, unresolved, and every case B limitation of the retained units. */
    static List<Map<String, Object>> open(Path g7, List<ExpAQ1Plan.Unit> units, ExpAQ1.Evidence evidence)
            throws IOException {
        var out = new ArrayList<Map<String, Object>>();
        for (var unit : units) {
            if (!evidence.retains(unit.stage(), unit.arm())) continue;
            var paths = new TreeMap<String, Integer>();
            var file = "explanatory/" + unit.arm() + "-" + unit.date() + ".jsonl";
            for (var line : Files.readAllLines(g7.resolve(file)))
                paths.merge(ExpAQ1Compare.read(line).required("path").asText(), 1, Integer::sum);
            paths.forEach((path, count) -> out.add(item(unit.identity() + "|" + path, DIFFERENCE, unit, path, count,
                    null, "UNRESOLVED")));
            for (var limitation : new java.util.TreeSet<>(ExpAQ1A1.LIMITATIONS.keySet()))
                out.add(item(unit.identity() + "|" + limitation, UNAVAILABILITY, unit, limitation, 0, "B",
                        "NOT_ASSESSABLE"));
        }
        return out;
    }

    private static Map<String, Object> item(String id, String kind, ExpAQ1Plan.Unit unit, String path, int occurrences,
            String dispositionCase, String status) {
        var out = new LinkedHashMap<String, Object>();
        out.put("id", id);
        out.put("kind", kind);
        out.put("unit", unit.identity());
        out.put("path", path);
        out.put("occurrences", occurrences);
        out.put("case", dispositionCase);
        out.put("status", status);
        return out;
    }

    /**
     * The precondition of G8 over a G7 directory and the Coordinator's record, identified by the digest they state.
     * The record quotes the stage binding, the G7 receipt and the disposition list, names the Coordinator's decision,
     * confirms readiness and accepts a disposition for every difference.
     */
    static void require(Path g7, ExpAQ1.Binding binding, List<ExpAQ1Plan.Unit> units, ExpAQ1.Evidence evidence,
            Path record, String statedSha256) throws IOException {
        ExpAQ1.requireReceipt(g7, ExpAQ1Plan.Stage.G7, binding, units, evidence);
        var recorded = open(g7, units, evidence).stream()
                .map(item -> ExpAQ1Compare.JSON.valueToTree(item).toString()).toList();
        var listed = Files.readAllLines(g7.resolve("a1-dispositions.jsonl")).stream().map(String::strip).toList();
        if (!recorded.equals(listed))
            throw new IllegalStateException("STOP: the G7 disposition list is not that of its explanatory evidence");

        if (!Files.isRegularFile(record))
            throw new IllegalStateException("G8 is closed: no Coordinator acceptance record");
        if (!ExpAReplay.sha256(record).equals(statedSha256))
            throw new IllegalStateException("G8 is closed: this is not the record whose digest was stated by the"
                    + " Coordinator");
        var body = ExpAQ1Compare.read(record);
        var required = new LinkedHashMap<>(binding.fields());
        required.put("recordType", RECORD_TYPE);
        required.put("issuedBy", "COORDINATOR");
        required.put("g7ReceiptSha256", ExpAReplay.sha256(g7.resolve("receipt.json")));
        required.put("dispositionItemsSha256", ExpAReplay.sha256(g7.resolve("a1-dispositions.jsonl")));
        for (var field : required.entrySet())
            if (!field.getValue().equals(body.path(field.getKey()).textValue()))
                throw new IllegalStateException("G8 is closed: the Coordinator record's " + field.getKey()
                        + " is missing or differs");
        for (var field : List.of(DECISION, READY))
            if (body.path(field).asText("").isBlank())
                throw new IllegalStateException("G8 is closed: no " + field);
        var known = new LinkedHashSet<>(required.keySet());
        known.addAll(Set.of(DECISION, READY, "dispositions"));
        body.fieldNames().forEachRemaining(name -> {
            if (!known.contains(name)) throw new IllegalStateException("G8 is closed: unknown field " + name);
        });
        if (!body.path("dispositions").isArray()) throw new IllegalStateException("G8 is closed: no dispositions");

        var given = new LinkedHashMap<String, JsonNode>();
        for (var entry : body.path("dispositions"))
            if (given.put(entry.path("id").asText(), entry) != null)
                throw new IllegalStateException("G8 is closed: two dispositions of one item");
        for (var line : listed) {
            var item = ExpAQ1Compare.read(line);
            var id = item.path("id").asText();
            var entry = given.remove(id);
            // Case B alone stops nothing: a limitation needs no disposition.
            if (item.path("kind").asText().equals(UNAVAILABILITY)) {
                if (entry != null && !("B".equals(entry.path("case").asText())
                        && "NOT_ASSESSABLE".equals(entry.path("status").asText())))
                    throw new IllegalStateException("G8 is closed: an authorized limitation stays case B: " + id);
                continue;
            }
            if (entry == null) throw new IllegalStateException("G8 is closed: unresolved difference " + id);
            var dispositionCase = entry.path("case").asText();
            if (dispositionCase.equals("B"))
                throw new IllegalStateException("G8 is closed: Case B covers missing information, not an observed"
                        + " difference: " + id);
            if (dispositionCase.equals("D"))
                throw new IllegalStateException("G8 is closed: Invalid evidence cannot be disposed of: " + id);
            if (!entry.path("status").asText().equals(ACCEPTING.get(dispositionCase))
                    || entry.path("basis").asText("").isBlank())
                throw new IllegalStateException("G8 is closed: not an accepted disposition of " + id);
        }
        if (!given.isEmpty())
            throw new IllegalStateException("G8 is closed: a disposition of no recorded item: " + given.keySet());
    }
}
