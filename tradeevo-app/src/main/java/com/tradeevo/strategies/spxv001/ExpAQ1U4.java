package com.tradeevo.strategies.spxv001;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * Supplement C3 section 6: the two-stage U4 decision. Stage 1 is a field of the authorization record. Stage 2 is a
 * separate Coordinator record, issued after G5 and G6, that quotes the binding and the receipts of the gate
 * evidence. This software writes neither and determines nothing; a free-text acceptance is no determination.
 */
final class ExpAQ1U4 {
    static final String STAGE1 = "U4_CONDITIONALLY_ACCEPTED_FOR_HISTORICAL_VERIFICATION";
    static final String STAGE2 = "U4_HISTORICAL_CONDITIONS_ESTABLISHED";
    static final String RECORD_TYPE = "EXP_V002_A_Q1_C3_U4_STAGE2_DETERMINATION";
    private static final String DECISION = "coordinatorDecisionReference";

    private ExpAQ1U4() {}

    /** The record and the SHA-256 the Coordinator states for it in their decision. */
    record Record(Path file, String statedSha256) {}

    static void require(Record record, ExpAQ1.Binding binding, Map<ExpAQ1Plan.Stage, Path> prior) throws IOException {
        if (record == null || !Files.isRegularFile(record.file()))
            throw new IllegalStateException("G8 is closed: no U4 stage 2 determination");
        if (!ExpAReplay.sha256(record.file()).equals(record.statedSha256()))
            throw new IllegalStateException("G8 is closed: this is not the U4 record whose digest was stated by the"
                    + " Coordinator");
        var body = ExpAQ1Compare.read(record.file());
        var required = new LinkedHashMap<>(binding.fields());
        required.put("recordType", RECORD_TYPE);
        required.put("issuedBy", "COORDINATOR");
        required.put("stage1", STAGE1);
        required.put("determination", STAGE2);
        for (var stage : new ExpAQ1Plan.Stage[] {ExpAQ1Plan.Stage.G5, ExpAQ1Plan.Stage.G6A, ExpAQ1Plan.Stage.G6C})
            required.put(stage.name().toLowerCase(java.util.Locale.ROOT) + "ReceiptSha256",
                    ExpAReplay.sha256(prior.get(stage).resolve("receipt.json")));
        for (var field : required.entrySet())
            if (!field.getValue().equals(body.path(field.getKey()).textValue()))
                throw new IllegalStateException("G8 is closed: the U4 record's " + field.getKey()
                        + " is missing or differs");
        if (body.path(DECISION).asText("").isBlank())
            throw new IllegalStateException("G8 is closed: no " + DECISION);
        body.fieldNames().forEachRemaining(name -> {
            if (!required.containsKey(name) && !name.equals(DECISION))
                throw new IllegalStateException("G8 is closed: unknown field " + name);
        });
    }
}
