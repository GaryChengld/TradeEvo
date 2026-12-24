package com.tradeevo.strategies.spxv002;

import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

import com.tradeevo.store.RunArtifactStore;
import com.tradeevo.execution.FillLedger;
import com.tradeevo.strategies.spxv001.Execution;
import com.tradeevo.strategies.spxv001.V001Session;
import com.tradeevo.strategies.spxv001.Valuations;
import com.tradeevo.strategies.spxv001.EntryEvaluation;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.math.BigDecimal;
import com.tradeevo.strategies.spxv002.V002Inputs.Evidence;
import com.tradeevo.strategies.spxv002.V002Inputs.Variant;

/** Append-only session recording. Providers must supply their original payload and provenance. */
public final class V002Journal {
    public static final int STORAGE_SCHEMA = 2;
    public enum ReconstructionStatus { DIRECT, STRUCTURED, CAPTURE_LIMITED, INCOMPLETE, MALFORMED, INCOMPATIBLE_TYPE, UNSUPPORTED, UNKNOWN_SCHEMA, LEGACY_DECODER_AVAILABLE }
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
    public record StoredMapEntry(com.fasterxml.jackson.databind.JsonNode key,com.fasterxml.jackson.databind.JsonNode value,
                                 String keyType,String valueType) {
        public StoredMapEntry { key = copyNode(key); value = copyNode(value); }
        @Override public com.fasterxml.jackson.databind.JsonNode key() { return copyNode(key); }
        @Override public com.fasterxml.jackson.databind.JsonNode value() { return copyNode(value); }
    }
    public record StoredKeyedMap(String path,List<StoredMapEntry> entries) {
        public StoredKeyedMap { entries = List.copyOf(entries); }
    }
    private record PersistedRecord(long ordinal,Requirement requirement,Instant visibleAt,Long runtimeSequence,
                                   Instant occurred,Long providerSequence,Evidence evidence,String inputType,JsonNode input,
                                   List<StoredKeyedMap> structuredMaps, int schemaVersion,
                                   JournalTypedEvidence.Node typedEvidence) {}
    public record StoredRecord(long ordinal, Requirement requirement, Instant visibleAt,
                               Long runtimeSequence, Instant occurred, Long providerSequence,
                               Evidence evidence, String inputType, com.fasterxml.jackson.databind.JsonNode input,
                               List<StoredKeyedMap> structuredMaps, int schemaVersion, JournalTypedEvidence.Node typedEvidence) {
        public StoredRecord(long ordinal,Requirement requirement,Instant visibleAt,Long runtimeSequence,Instant occurred,
                Long providerSequence,Evidence evidence,String inputType,JsonNode input,List<StoredKeyedMap> structuredMaps,
                int schemaVersion) {
            this(ordinal,requirement,visibleAt,runtimeSequence,occurred,providerSequence,evidence,inputType,input,structuredMaps,
                    schemaVersion,null);
        }
        public StoredRecord {
            input = copyNode(input);
            structuredMaps = structuredMaps == null ? List.of() : List.copyOf(structuredMaps);
        }
        @Override public com.fasterxml.jackson.databind.JsonNode input() {
            return input == null ? null : RecordedPayload.copyJson(input);
        }
        /** The caller chooses the supported payload type; no class is loaded from recorded metadata. */
        public <T> T readInput(Class<T> type,ObjectMapper mapper) {
            if (!type.getName().equals(inputType)) throw new IllegalArgumentException("Stored payload type differs");
            if (schemaVersion == STORAGE_SCHEMA) {
                if (typedEvidence==null) throw new IllegalArgumentException("Stored reconstruction INCOMPLETE: missing typed evidence");
                var assessment=assessStored(type);
                if (!assessment.reconstructableAs(type))
                    throw new IllegalArgumentException("Stored reconstruction "+assessment.status()+": "+assessment.detail());
                return type.cast(assessment.value());
            }
            var eligibility=legacyDecoderStatus(type);
            if (eligibility!=ReconstructionStatus.LEGACY_DECODER_AVAILABLE)
                throw new IllegalArgumentException("Stored payload requires an explicit typed decoder: "+eligibility);
            return readLegacy(type,mapper);
        }

        private <T> T readLegacy(Class<T> type,ObjectMapper mapper) {
            try {
                mapper=strictLegacyMapper(mapper);
                T result;
                if (type == Valuations.Snapshot.class) result=type.cast(readSnapshot(mapper));
                else if (type == Execution.Report.class) result=type.cast(readReport(mapper));
                else if (type == V001Session.OrderAccounting.class) result=type.cast(readOrderAccounting(mapper));
                else if (type == V001Session.Closure.class) result=type.cast(readClosure(mapper));
                else result=mapper.treeToValue(input(),type);
                if (!type.isInstance(result)) throw new IllegalArgumentException("Legacy payload type differs");
                return result;
            } catch (com.fasterxml.jackson.core.JsonProcessingException | RuntimeException failure) {
                throw new IllegalArgumentException("Legacy payload reconstruction failed",failure);
            }
        }

        /** Schema 2 actually constructs and validates the captured value before reporting a successful status. */
        public ReconstructionStatus reconstructionStatus(Class<?> type) {
            if (schemaVersion < 0 || schemaVersion > STORAGE_SCHEMA) return ReconstructionStatus.UNKNOWN_SCHEMA;
            if (!type.getName().equals(inputType)) return ReconstructionStatus.INCOMPATIBLE_TYPE;
            if (schemaVersion != STORAGE_SCHEMA) return legacyDecoderStatus(type);
            if (typedEvidence == null) return ReconstructionStatus.INCOMPLETE;
            return switch (assessStored(type).status()) {
                case RECONSTRUCTABLE -> ReconstructionStatus.STRUCTURED;
                case CAPTURE_LIMITED -> ReconstructionStatus.CAPTURE_LIMITED;
                case INCOMPATIBLE_TYPE -> ReconstructionStatus.INCOMPATIBLE_TYPE;
                case MALFORMED -> ReconstructionStatus.MALFORMED;
                case UNSUPPORTED -> ReconstructionStatus.UNSUPPORTED;
            };
        }

        private JournalTypedEvidence.Assessment assessStored(Class<?> type) {
            var assessment=JournalTypedEvidence.assess(typedEvidence,type);
            // Journal inputType records a concrete received class, never a declared supertype.
            if (assessment.reconstructableAs(type) && assessment.value().getClass()!=type)
                return new JournalTypedEvidence.Assessment(JournalTypedEvidence.DecodeStatus.INCOMPATIBLE_TYPE,
                        assessment.value(),"Stored concrete payload identity differs");
            return assessment;
        }

        /** Legacy JSON lacks complete type evidence. A decoder is only a capability until it succeeds. */
        public ReconstructionStatus reconstructionStatus(Class<?> type,ObjectMapper mapper) {
            var status=reconstructionStatus(type);
            if (status!=ReconstructionStatus.LEGACY_DECODER_AVAILABLE) return status;
            try {
                readLegacy(type,mapper);
                return ReconstructionStatus.CAPTURE_LIMITED;
            } catch (RuntimeException failure) {
                return ReconstructionStatus.MALFORMED;
            }
        }

        private ReconstructionStatus legacyDecoderStatus(Class<?> type) {
            if (schemaVersion < 0 || schemaVersion >= STORAGE_SCHEMA) return ReconstructionStatus.UNKNOWN_SCHEMA;
            if (type == Valuations.Snapshot.class)
                return legacyAvailable(mapEvidenceComplete("pairValues") && mapEvidenceComplete("legValues"));
            if (type == Execution.Report.class) {
                var field=input==null ? null : input.get("finalQuantities");
                return legacyAvailable(field!=null && (field.isNull() || mapEvidenceComplete("finalQuantities")));
            }
            if (type == V001Session.OrderAccounting.class)
                return legacyAvailable(mapEvidenceComplete("filled") && mapEvidenceComplete("signed"));
            if (type == V001Session.Closure.class) return legacyAvailable(mapEvidenceComplete("settledExposure"));
            return DIRECT_DECODERS.contains(type) ? legacyAvailable(input!=null) : ReconstructionStatus.UNSUPPORTED;
        }

        private static ReconstructionStatus legacyAvailable(boolean available) {
            return available ? ReconstructionStatus.LEGACY_DECODER_AVAILABLE : ReconstructionStatus.INCOMPLETE;
        }

        /** Retrieves the captured representation even when original provider identity is unavailable. */
        public Object readCapturedEvidence() {
            if (schemaVersion != STORAGE_SCHEMA)
                throw new IllegalArgumentException("Captured evidence has no supported typed sidecar");
            return RecordedPayload.copy(JournalTypedEvidence.decode(typedEvidence,Object.class));
        }

        private static ObjectMapper strictLegacyMapper(ObjectMapper mapper) {
            return mapper.copy().disable(com.fasterxml.jackson.databind.MapperFeature.ALLOW_COERCION_OF_SCALARS)
                    .enable(com.fasterxml.jackson.databind.DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES)
                    .enable(com.fasterxml.jackson.databind.DeserializationFeature.FAIL_ON_NUMBERS_FOR_ENUMS);
        }

        private boolean mapEvidenceComplete(String field) {
            var raw = input == null ? null : input.get(field);
            if (raw == null || !raw.isObject()) return false;
            if (raw.isEmpty()) return true;
            var matches = structuredMaps.stream().filter(m -> m.path().equals("input."+field)).toList();
            return matches.size() == 1 && matches.getFirst().entries().size() == raw.size();
        }

        /** Decode a recorded structured map without interpreting JSON property names as domain keys. */
        public <K,V> Map<K,V> readKeyedMap(String path,Class<K> keyType,Class<V> valueType,
                                            com.fasterxml.jackson.databind.ObjectMapper mapper) {
            if (schemaVersion < 0 || schemaVersion > STORAGE_SCHEMA)
                throw new IllegalArgumentException("Unknown stored journal schema");
            if (!JournalMapEvidence.supportsDomainKey(keyType))
                throw new IllegalArgumentException("Unsupported domain key type");
            if (schemaVersion == STORAGE_SCHEMA)
                return JournalTypedEvidence.decodeMapAt(typedEvidence,path,keyType,valueType);
            if (!DIRECT_DECODERS.contains(valueType) && valueType != Integer.class && valueType != Long.class
                    && valueType != String.class && valueType != java.math.BigDecimal.class
                    && valueType != com.tradeevo.strategies.spxv001.Valuations.Value.class)
                throw new IllegalArgumentException("Unsupported domain map value decoder");
            mapper=strictLegacyMapper(mapper);
            var matches = structuredMaps.stream().filter(m -> m.path().equals(path)).toList();
            if (matches.size() != 1) throw new IllegalArgumentException("Missing or duplicate structured map: "+path);
            var result = new java.util.LinkedHashMap<K,V>();
            for (var entry : matches.getFirst().entries()) {
                if (schemaVersion >= 1 && (!keyType.getName().equals(entry.keyType())
                        || (entry.valueType() != null && !valueType.getName().equals(entry.valueType()))))
                    throw new IllegalArgumentException("Stored structured map component type differs: "+path);
                try {
                    K key = mapper.treeToValue(entry.key(),keyType);
                    V value = mapper.treeToValue(entry.value(),valueType);
                    if (key == null || result.containsKey(key))
                        throw new IllegalArgumentException("Null or duplicate reconstructed key: "+path);
                    result.put(key,value);
                } catch (com.fasterxml.jackson.core.JsonProcessingException failure) {
                    throw new IllegalArgumentException("Unsupported structured map component: "+path,failure);
                }
            }
            return java.util.Collections.unmodifiableMap(result);
        }

        private Execution.Report readReport(ObjectMapper mapper) throws com.fasterxml.jackson.core.JsonProcessingException {
            var node = input();
            var fills = new ArrayList<FillLedger.Fill<Valuations.Leg>>();
            var encodedFills = node.get("fills");
            if (encodedFills == null || !encodedFills.isArray()) throw new IllegalArgumentException("Missing fill array");
            for (JsonNode fill : encodedFills) {
                fills.add(new FillLedger.Fill<>(field(fill,"id",String.class,mapper),
                        field(fill,"orderId",Long.class,mapper),field(fill,"contract",Valuations.Leg.class,mapper),
                        field(fill,"quantity",Integer.class,mapper),field(fill,"price",BigDecimal.class,mapper),
                        field(fill,"occurred",Instant.class,mapper)));
            }
            return new Execution.Report(field(node,"sequence",Long.class,mapper),field(node,"orderId",Long.class,mapper),
                    field(node,"status",Execution.Status.class,mapper),field(node,"occurred",Instant.class,mapper),
                    field(node,"available",Instant.class,mapper),fills,
                    node.get("finalQuantities").isNull() ? null : readLegQuantities("finalQuantities",mapper),
                    field(node,"costs",BigDecimal.class,mapper));
        }

        private V001Session.OrderAccounting readOrderAccounting(ObjectMapper mapper)
                throws com.fasterxml.jackson.core.JsonProcessingException {
            var node = input();
            return new V001Session.OrderAccounting(field(node,"order",Execution.Order.class,mapper),
                    readLegQuantities("filled",mapper),readLegQuantities("signed",mapper),
                    field(node,"proceeds",BigDecimal.class,mapper),field(node,"costs",BigDecimal.class,mapper),
                    field(node,"finalAt",Instant.class,mapper),field(node,"cancellationAt",Instant.class,mapper),
                    field(node,"expiryFired",Boolean.class,mapper));
        }

        private V001Session.Closure readClosure(ObjectMapper mapper) throws com.fasterxml.jackson.core.JsonProcessingException {
            var node = input();
            var settlements = new ArrayList<Execution.Settlement>();
            var encoded = node.get("settlementsApplied");
            if (encoded == null || !encoded.isArray()) throw new IllegalArgumentException("Missing settlement array");
            for (JsonNode item : encoded) settlements.add(mapper.treeToValue(item,Execution.Settlement.class));
            return new V001Session.Closure(field(node,"reason",EntryEvaluation.Reason.class,mapper),
                    field(node,"originalTrigger",EntryEvaluation.Reason.class,mapper),field(node,"debit",BigDecimal.class,mapper),
                    field(node,"gross",BigDecimal.class,mapper),field(node,"net",BigDecimal.class,mapper),
                    field(node,"terminalAt",Instant.class,mapper),field(node,"settlementSpot",BigDecimal.class,mapper),
                    field(node,"settlementAvailable",Instant.class,mapper),
                    field(node,"settlementSource",Execution.SettlementSource.class,mapper),settlements,
                    readLegQuantities("settledExposure",mapper));
        }

        private Map<Valuations.Leg,Integer> readLegQuantities(String field,ObjectMapper mapper) {
            if (!mapEvidenceComplete(field)) throw new IllegalArgumentException("Incomplete quantity map: "+field);
            return input.get(field).isEmpty() ? Map.of()
                    : readKeyedMap("input."+field,Valuations.Leg.class,Integer.class,mapper);
        }

        private static <T> T field(JsonNode node,String field,Class<T> type,ObjectMapper mapper)
                throws com.fasterxml.jackson.core.JsonProcessingException {
            var value = node.get(field);
            if (value == null) throw new IllegalArgumentException("Missing recorded field: "+field);
            return value.isNull() ? null : mapper.treeToValue(value,type);
        }

        private com.tradeevo.strategies.spxv001.Valuations.Snapshot readSnapshot(
                com.fasterxml.jackson.databind.ObjectMapper mapper) throws com.fasterxml.jackson.core.JsonProcessingException {
            var node = input();
            var pairs = readSnapshotMap(node,"pairValues",com.tradeevo.strategies.spxv001.Valuations.Pair.class,mapper);
            var legs = readSnapshotMap(node,"legValues",com.tradeevo.strategies.spxv001.Valuations.Leg.class,mapper);
            return new com.tradeevo.strategies.spxv001.Valuations.Snapshot(
                    mapper.treeToValue(node.get("observed"),Instant.class),
                    mapper.treeToValue(node.get("completed"),Instant.class),
                    mapper.treeToValue(node.get("source"),com.tradeevo.strategies.spxv001.Valuations.Source.class),
                    pairs,legs,mapper.treeToValue(node.get("identity"),String.class));
        }

        private <K> Map<K,com.tradeevo.strategies.spxv001.Valuations.Value> readSnapshotMap(
                com.fasterxml.jackson.databind.JsonNode node,String field,Class<K> key,
                com.fasterxml.jackson.databind.ObjectMapper mapper) {
            var raw = node.get(field);
            if (raw == null || !raw.isObject()) throw new IllegalArgumentException("Missing valuation map: "+field);
            if (raw.isEmpty()) return Map.of();
            var result = readKeyedMap("input."+field,key,com.tradeevo.strategies.spxv001.Valuations.Value.class,mapper);
            if (result.size() != raw.size()) throw new IllegalArgumentException("Incomplete valuation map: "+field);
            return result;
        }
    }
    private static com.fasterxml.jackson.databind.JsonNode copyNode(com.fasterxml.jackson.databind.JsonNode node) {
        return node == null ? null : RecordedPayload.copyJson(node);
    }
    private static final Set<Class<?>> DIRECT_DECODERS = Set.of(
            SupplementIdentity.class,Identity.class,V002Session.RunIdentity.class,V002Session.Quarantine.class,V002Inputs.NativeKey.class,V002Inputs.Identity.class,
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
            Execution.Order.class,Execution.Settlement.class,
            V002Session.ProjectionBoundary.class,V002Session.ForwardBoundary.class,
            V002Session.EventId.class);

    /** Potential schema-2 supported domain type; each stored graph is checked independently. */
    public static boolean supportsTypedRead(Class<?> type) {
        return type!=null && type!=Object.class && !type.isPrimitive()
                && (type.isArray() || !type.isInterface() && !java.lang.reflect.Modifier.isAbstract(type.getModifiers()))
                && JournalTypedEvidence.supportsType(type);
    }
    public enum ProjectionStatus { PROJECTED, UNPROJECTED, REJECTED_CONTRACT }
    public record ReceiptAudit(V002Session.Receipt receipt, ProjectionStatus status, String detail) {}
    /** A rejected envelope has a journal ordinal even if its runtime identity is unusable. */
    public record EnvelopeFailure(V002Session.Receipt receipt, Instant requestedWatermark, String reason,
                                  long attemptOrdinal, int windowIndex, int windowSize, boolean individuallyRejected,
                                  String windowReason) {}
    private final List<Record> records = new ArrayList<>();
    private Long lastReceiptSequence;
    private Throwable envelopeIntegrityCause;
    private Throwable lastEnvelopeFailureCause;
    private SourceEnvelope.FailureEvidence lastEnvelopeFailure;
    private SourceEnvelope.FailureEvidence firstEnvelopeIntegrityEvidence;

    /** First failed envelope recording is retained independently of successful journal persistence. */
    void markEnvelopeIntegrityFailure(Throwable failure) {
        if (envelopeIntegrityCause==null) envelopeIntegrityCause=Objects.requireNonNull(failure);
    }
    Throwable envelopeIntegrityCause() { return envelopeIntegrityCause; }
    private Throwable historicalRunFailure;
    /** Retain the original failure independently of whether historical result artifacts can be written. */
    void retainHistoricalRunFailure(Throwable failure) {
        if (historicalRunFailure==null) historicalRunFailure=Objects.requireNonNull(failure);
        else if (historicalRunFailure!=failure) historicalRunFailure.addSuppressed(failure);
    }
    Throwable historicalRunFailure() { return historicalRunFailure; }
    void retainEnvelopeFailure(Throwable failure,SourceEnvelope.FailureEvidence detail) {
        lastEnvelopeFailureCause=failure;
        lastEnvelopeFailure=detail;
        if (envelopeIntegrityCause==failure && firstEnvelopeIntegrityEvidence==null)
            firstEnvelopeIntegrityEvidence=detail;
    }
    SourceEnvelope.FailureEvidence envelopeFailureEvidence(Throwable failure) {
        var marker=SourceEnvelope.failureEvidence(failure);
        if (marker!=null) return marker;
        var visited=java.util.Collections.newSetFromMap(new java.util.IdentityHashMap<Throwable,Boolean>());
        for (Throwable current=failure;current!=null && visited.add(current);current=current.getCause()) {
            if (current==envelopeIntegrityCause && firstEnvelopeIntegrityEvidence!=null) return firstEnvelopeIntegrityEvidence;
            if (current==lastEnvelopeFailureCause) return lastEnvelopeFailure;
        }
        return null;
    }
    void requireEnvelopeIntegrity() {
        if (envelopeIntegrityCause!=null)
            throw new IllegalStateException("Source-envelope recording integrity is incomplete",envelopeIntegrityCause);
    }
    private java.util.function.Consumer<Record> controlledAppendProbe;

    /** Fixture-only fault injection prior to an append. Non-controlled records are never probed. */
    void controlledAppendProbe(java.util.function.Consumer<Record> probe) { controlledAppendProbe = probe; }
    private void probe(Record record) {
        if (controlledAppendProbe != null && record.evidence() == Evidence.CONTROLLED)
            controlledAppendProbe.accept(record);
    }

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
        probe(payload);
        probe(order);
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
        var record = new Record(records.size() + 1L, Objects.requireNonNull(requirement), at,
                runtimeSequence, occurred, providerSequence, Objects.requireNonNull(evidence),
                Objects.requireNonNull(input).getClass().getName(),input);
        probe(record);
        records.add(record);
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
        // Materialize one persisted row at a time; the full-session MODEL evidence can be large.
        // Jackson writes the same ordered JSON array through the existing create-only store.
        var snapshot=records();
        Iterable<PersistedRecord> persisted = () -> snapshot.stream().map(record -> {
            Object captured=record.input();
            var typed=JournalTypedEvidence.encode(captured);
            var maps=JournalMapEvidence.from(captured).stream().map(map -> new StoredKeyedMap(map.path(),
                    map.entries().stream().map(entry -> new StoredMapEntry(
                            JournalTypedEvidence.display(JournalTypedEvidence.encode(entry.key())),
                            JournalTypedEvidence.display(JournalTypedEvidence.encode(entry.value())),
                            entry.keyType(),entry.valueType())).toList())).toList();
            return new PersistedRecord(record.ordinal(),record.requirement(),record.visibleAt(),record.runtimeSequence(),
                    record.occurred(),record.providerSequence(),record.evidence(),record.inputType(),
                    JournalTypedEvidence.display(typed),maps,STORAGE_SCHEMA,typed);
        }).iterator();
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
