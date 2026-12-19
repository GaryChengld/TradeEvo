package com.tradeevo.strategies.spxv002;

import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

import com.tradeevo.store.RunArtifactStore;
import com.tradeevo.strategies.spxv002.V002Inputs.Evidence;
import com.tradeevo.strategies.spxv002.V002Inputs.Variant;

/** Append-only session recording. Providers must supply their original payload and provenance. */
public final class V002Journal {
    public enum Requirement { R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11 }
    public record SupplementIdentity(String supplement, String specificationCommit) {}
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
                         Evidence evidence, String inputType, Object input) {
        public Record { input = RecordedPayload.copy(input); }
        @Override public Object input() { return RecordedPayload.copy(input); }
    }
    public record StoredMapEntry(com.fasterxml.jackson.databind.JsonNode key,com.fasterxml.jackson.databind.JsonNode value) {
        public StoredMapEntry { key = copyNode(key); value = copyNode(value); }
        @Override public com.fasterxml.jackson.databind.JsonNode key() { return copyNode(key); }
        @Override public com.fasterxml.jackson.databind.JsonNode value() { return copyNode(value); }
    }
    public record StoredKeyedMap(String path,List<StoredMapEntry> entries) {
        public StoredKeyedMap { entries = List.copyOf(entries); }
    }
    private record PersistedRecord(long ordinal,Requirement requirement,Instant visibleAt,Long runtimeSequence,
                                   Instant occurred,Long providerSequence,Evidence evidence,String inputType,Object input,
                                   List<JournalMapEvidence.KeyedMap> structuredMaps) {}
    public record StoredRecord(long ordinal, Requirement requirement, Instant visibleAt,
                               Long runtimeSequence, Instant occurred, Long providerSequence,
                               Evidence evidence, String inputType, com.fasterxml.jackson.databind.JsonNode input,
                               List<StoredKeyedMap> structuredMaps) {
        public StoredRecord {
            input = copyNode(input);
            structuredMaps = structuredMaps == null ? List.of() : List.copyOf(structuredMaps);
        }
        @Override public com.fasterxml.jackson.databind.JsonNode input() {
            return input == null ? null : RecordedPayload.copyJson(input);
        }
        /** The caller chooses the supported payload type; no class is loaded from recorded metadata. */
        public <T> T readInput(Class<T> type,com.fasterxml.jackson.databind.ObjectMapper mapper) {
            if (!type.getName().equals(inputType)) throw new IllegalArgumentException("Stored payload type differs");
            if (!supportsTypedRead(type)) throw new IllegalArgumentException("Stored payload requires an explicit typed decoder");
            try {
                return mapper.treeToValue(input(),type);
            } catch (com.fasterxml.jackson.core.JsonProcessingException failure) {
                throw new IllegalArgumentException("Stored payload requires its typed decoder",failure);
            }
        }
    }
    private static com.fasterxml.jackson.databind.JsonNode copyNode(com.fasterxml.jackson.databind.JsonNode node) {
        return node == null ? null : RecordedPayload.copyJson(node);
    }
    private static final Set<Class<?>> DIRECT_DECODERS = Set.of(
            SupplementIdentity.class,Identity.class,V002Inputs.NativeKey.class,V002Inputs.Identity.class,
            V002Inputs.Interval.class,V002Inputs.Reading.class,V002Inputs.Designation.class,V002Inputs.Provenance.class,
            V002Inputs.Sample.class,V002Inputs.Notice.class,V002Inputs.ClockNotice.class,
            V002Inputs.SessionContext.class,V002Inputs.PriorSession.class,PriorLevels.class,
            V002Session.SourceMetadata.class,V002Session.FillFee.class,V002Session.DecisionId.class,
            RetracementDiagnostics.Value.class,Vwap.Value.class,
            com.tradeevo.strategies.spxv001.SessionInputs.Delivery.class,
            com.tradeevo.strategies.spxv001.SessionInputs.Missing.class,
            com.tradeevo.strategies.spxv001.SessionInputs.Vix.class,
            com.tradeevo.strategies.spxv001.SessionInputs.BarCheck.class,
            com.tradeevo.strategies.spxv001.Valuations.Series.class,
            com.tradeevo.strategies.spxv001.Valuations.Pair.class,
            com.tradeevo.strategies.spxv001.Valuations.Leg.class,
            com.tradeevo.strategies.spxv001.Valuations.Listing.class,
            com.tradeevo.strategies.spxv001.Execution.Settlement.class);

    /** Closed set of record shapes with concrete, non-polymorphic JSON fields. */
    public static boolean supportsTypedRead(Class<?> type) { return DIRECT_DECODERS.contains(type); }
    public enum ProjectionStatus { PROJECTED, UNPROJECTED, REJECTED_CONTRACT }
    public record ReceiptAudit(V002Session.Receipt receipt, ProjectionStatus status, String detail) {}
    /** A rejected envelope has a journal ordinal even if its runtime identity is unusable. */
    public record EnvelopeFailure(V002Session.Receipt receipt, Instant requestedWatermark, String reason,
                                  long attemptOrdinal, int windowIndex, int windowSize, boolean individuallyRejected,
                                  String windowReason) {}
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
        long ordinal = lastOrdinal()+1;
        var payload = new Record(ordinal,receipt.category(),receipt.available(),receipt.runtimeSequence(),occurred,
                providerSequence,receipt.evidence(),audit.getClass().getName(),audit);
        var order = new Record(ordinal+1,Requirement.R2,receipt.available(),receipt.runtimeSequence(),occurred,
                providerSequence,receipt.evidence(),audit.getClass().getName(),audit);
        records.addAll(List.of(payload,order));
        lastReceiptSequence = receipt.runtimeSequence();
    }

    public void recordEnvelopeFailure(V002Session.Receipt receipt, Instant requestedWatermark, String reason) {
        recordEnvelopeFailure(receipt,requestedWatermark,reason,lastOrdinal()+1,0,1,true,reason);
    }

    public void recordEnvelopeFailure(V002Session.Receipt receipt, Instant requestedWatermark, String reason,
                                      long attemptOrdinal,int index,int size,boolean individuallyRejected,String windowReason) {
        var failure = new EnvelopeFailure(receipt,requestedWatermark,reason,attemptOrdinal,index,size,
                individuallyRejected,windowReason);
        var event = receipt.projected() instanceof com.tradeevo.strategies.spxv001.Execution.Event e ? e : null;
        append(receipt.category() == null ? Requirement.R1 : receipt.category(),receipt.available(),
                receipt.runtimeSequence(),event == null ? null : event.occurred(),event == null ? null : event.sequence(),receipt.evidence(),failure);
        append(Requirement.R2,receipt.available(),receipt.runtimeSequence(),event == null ? null : event.occurred(),
                event == null ? null : event.sequence(),receipt.evidence(),failure);
    }

    public void append(Requirement requirement, Instant at, Long runtimeSequence, Instant occurred,
                       Long providerSequence, Evidence evidence, Object input) {
        records.add(new Record(records.size() + 1L, Objects.requireNonNull(requirement), at,
                runtimeSequence, occurred, providerSequence, Objects.requireNonNull(evidence),
                Objects.requireNonNull(input).getClass().getName(),input));
    }

    public List<Record> records() {
        return List.copyOf(records);
    }

    public long lastOrdinal() { return records.size(); }
    public Long lastReceiptSequence() { return lastReceiptSequence; }

    /** Stable journal identity is the session artifact plus its append ordinal. */
    public List<Record> recordsAfter(long ordinal) {
        if (ordinal < 0 || ordinal > lastOrdinal()) throw new IllegalArgumentException("Unknown journal ordinal");
        return List.copyOf(records().subList(Math.toIntExact(ordinal),records.size()));
    }

    public <T> T inputAt(long ordinal,Class<T> type) {
        if (ordinal < 1 || ordinal > lastOrdinal()) throw new IllegalArgumentException("Unknown journal ordinal");
        return type.cast(records.get(Math.toIntExact(ordinal-1)).input());
    }

    public void save(RunArtifactStore store, String runId, String artifactId) {
        var persisted = records().stream().map(record -> new PersistedRecord(record.ordinal(),record.requirement(),
                record.visibleAt(),record.runtimeSequence(),record.occurred(),record.providerSequence(),record.evidence(),
                record.inputType(),record.input(),JournalMapEvidence.from(record.input()))).toList();
        store.save(runId, artifactId, persisted);
    }

    public static List<StoredRecord> read(RunArtifactStore store,String runId,String artifactId) {
        List<StoredRecord> records = List.of(store.read(runId,artifactId,StoredRecord[].class));
        for (int i = 0; i < records.size(); i++) {
            if (records.get(i).ordinal() != i+1L) throw new IllegalArgumentException("Stored journal ordinal sequence differs");
        }
        return records;
    }

    public static StoredRecord readAt(RunArtifactStore store,String runId,String artifactId,long ordinal) {
        return read(store,runId,artifactId).stream().filter(record -> record.ordinal() == ordinal).findFirst()
                .orElseThrow(() -> new IllegalArgumentException("Unknown stored journal ordinal"));
    }
}
