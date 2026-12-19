package com.tradeevo.strategies.spxv002;

import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;

import com.tradeevo.store.RunArtifactStore;
import com.tradeevo.strategies.spxv002.V002Inputs.Evidence;
import com.tradeevo.strategies.spxv002.V002Inputs.Variant;

/** Append-only session recording. Providers must supply their original payload and provenance. */
public final class V002Journal {
    public enum Requirement { R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11 }
    public record Identity(String version, String revision, String specificationCommit,
                           String implementation, String model, Map<String, String> modelConfiguration,
                           Variant variant, Map<String, String> parameters) {
        public Identity {
            if (!"V002".equals(version) || !"r5".equals(revision)
                    || !"ceabb539e313e7a03694e6b6f98583b9df845628".equals(specificationCommit))
                throw new IllegalArgumentException("Wrong strategy identity");
            Objects.requireNonNull(implementation);
            Objects.requireNonNull(model);
            Objects.requireNonNull(variant);
            modelConfiguration = Map.copyOf(modelConfiguration);
            parameters = Map.copyOf(parameters);
            if (!parameters.equals(effectiveParameters()))
                throw new IllegalArgumentException("Effective parameters must match frozen V002 r5");
        }
    }

    public static Map<String,String> effectiveParameters() {
        return Map.ofEntries(Map.entry("P1","10:30–13:30"), Map.entry("P2","10:00"),
                Map.entry("P3","1.00"), Map.entry("P4","1.50"), Map.entry("P5","2.5"),
                Map.entry("P6","12,1.50"), Map.entry("P7","3,1.0,2"), Map.entry("P8","6,12,1.5"),
                Map.entry("P9","theta_v*sigma5*sqrt(3)"), Map.entry("P10","12"),
                Map.entry("P11","0.05,30,35,25"), Map.entry("P12","0.25*sigma5*sqrt(6)"),
                Map.entry("P13","3"), Map.entry("P14","0.70"), Map.entry("P15","0.40"),
                Map.entry("P16","4.0"), Map.entry("P17","2"), Map.entry("P18","0.30,120"),
                Map.entry("P19","0.03"), Map.entry("P20","15:45,2.0,15:15–15:45"),
                Map.entry("P21","15:50"), Map.entry("P22","0.25"), Map.entry("P23","10,1"),
                Map.entry("P24","1,10,5,10,5"), Map.entry("P25","1.00"));
    }
    public record Record(long ordinal, Requirement requirement, Instant visibleAt,
                         Long runtimeSequence, Instant occurred, Long providerSequence,
                         Evidence evidence, Object input) {}
    public enum ProjectionStatus { PROJECTED, UNPROJECTED, REJECTED_CONTRACT }
    public record ReceiptAudit(V002Session.Receipt receipt, ProjectionStatus status, String detail) {}
    /** A rejected envelope has a journal ordinal even if its runtime identity is unusable. */
    public record EnvelopeFailure(V002Session.Receipt receipt, Instant requestedWatermark, String reason) {}
    private final List<Record> records = new ArrayList<>();
    private Long lastReceiptSequence;

    /** Record the received payload and its runtime-order index once, linked by sequence. */
    public void recordReceipt(V002Session.Receipt receipt, ProjectionStatus status, String detail) {
        if (lastReceiptSequence != null && receipt.runtimeSequence() <= lastReceiptSequence)
            throw new IllegalArgumentException("Runtime sequence is not strictly increasing");
        Objects.requireNonNull(receipt.available());
        Objects.requireNonNull(receipt.category());
        Object projected = receipt.projected();
        Instant occurred = projected instanceof com.tradeevo.strategies.spxv001.Execution.Event event
                ? event.occurred() : null;
        Long providerSequence = projected instanceof com.tradeevo.strategies.spxv001.Execution.Event event
                ? event.sequence() : null;
        var audit = new ReceiptAudit(receipt,status,detail);
        append(receipt.category(),receipt.available(),receipt.runtimeSequence(),occurred,providerSequence,receipt.evidence(),audit);
        append(Requirement.R2,receipt.available(),receipt.runtimeSequence(),occurred,providerSequence,receipt.evidence(),audit);
        lastReceiptSequence = receipt.runtimeSequence();
    }

    public void recordEnvelopeFailure(V002Session.Receipt receipt, Instant requestedWatermark, String reason) {
        var failure = new EnvelopeFailure(receipt,requestedWatermark,reason);
        append(receipt.category() == null ? Requirement.R1 : receipt.category(),receipt.available(),
                receipt.runtimeSequence(),null,null,receipt.evidence(),failure);
        append(Requirement.R2,receipt.available(),receipt.runtimeSequence(),null,null,receipt.evidence(),failure);
    }

    public void append(Requirement requirement, Instant at, Long runtimeSequence, Instant occurred,
                       Long providerSequence, Evidence evidence, Object input) {
        Object retained = input instanceof com.fasterxml.jackson.databind.JsonNode json ? json.deepCopy() : input;
        records.add(new Record(records.size() + 1L, Objects.requireNonNull(requirement), at,
                runtimeSequence, occurred, providerSequence, Objects.requireNonNull(evidence),
                Objects.requireNonNull(retained)));
    }

    public List<Record> records() {
        return records.stream().map(record -> record.input() instanceof com.fasterxml.jackson.databind.JsonNode json
                ? new Record(record.ordinal(),record.requirement(),record.visibleAt(),record.runtimeSequence(),
                    record.occurred(),record.providerSequence(),record.evidence(),json.deepCopy()) : record).toList();
    }

    public long lastOrdinal() { return records.size(); }

    /** Stable journal identity is the session artifact plus its append ordinal. */
    public List<Record> recordsAfter(long ordinal) {
        if (ordinal < 0 || ordinal > lastOrdinal()) throw new IllegalArgumentException("Unknown journal ordinal");
        return List.copyOf(records().subList(Math.toIntExact(ordinal),records.size()));
    }

    public void save(RunArtifactStore store, String runId, String artifactId) {
        store.save(runId, artifactId, records());
    }
}
