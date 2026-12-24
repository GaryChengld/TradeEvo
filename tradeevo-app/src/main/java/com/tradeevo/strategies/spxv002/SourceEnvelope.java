package com.tradeevo.strategies.spxv002;

import java.time.Instant;
import java.util.Objects;
import java.util.function.Supplier;
import com.tradeevo.strategies.spxv002.V002Inputs.Evidence;

/** Provider-neutral receipt boundary. Capture precedes parsing; this service never applies trading inputs. */
public final class SourceEnvelope {
    public record Captured(V002Journal.Requirement category, String source, Instant visibleAt,
                           Long runtimeSequence, Evidence evidence, V002Session.SourceMetadata metadata,
                           Object original, String originalType) {
        public Captured {
            Objects.requireNonNull(category);
            Objects.requireNonNull(evidence);
            try {
                original = RecordedPayload.copy(original);
            } catch (RuntimeException captureFailure) {
                original = new RecordedPayload.OpaqueCapture(originalType,null,
                        "CAPTURE_FAILED:"+captureFailure.getClass().getName());
            }
        }
        @Override public Object original() { return RecordedPayload.copy(original); }
    }

    public record Projection(long captureOrdinal, String disposition, Object projected,
                             String failureType, String failureMessage) {
        public Projection { projected = RecordedPayload.copy(projected); }
        @Override public Object projected() { return RecordedPayload.copy(projected); }
    }

    private SourceEnvelope() {}

    public static Captured capture(V002Journal.Requirement category,String source,Instant visibleAt,Long sequence,
                                   Evidence evidence,V002Session.SourceMetadata metadata,Object original) {
        return new Captured(category,source,visibleAt,sequence,evidence,metadata,original,
                original == null ? null : original.getClass().getName());
    }

    public enum FailurePhase {
        CAPTURE_APPEND_FAILED, ENVELOPE_REJECTED_RECORDED, REJECTION_APPEND_FAILED,
        PARSER_FAILED_RECORDED, PARSER_FAILURE_APPEND_FAILED, PROJECTION_RESULT_APPEND_FAILED
    }
    public record FailureEvidence(FailurePhase phase,long attemptedCaptureOrdinal,Captured envelope,
                                  Projection attemptedProjection,String failureType,String failureMessage,
                                  String recordingFailureType,String recordingFailureMessage) {}

    private static final class EnvelopeRejected extends IllegalArgumentException {
        EnvelopeRejected(String message) { super(message); }
    }

    /** A suppressed marker preserves the original exception as the outward failure. */
    static final class BoundaryFailure extends RuntimeException {
        final FailureEvidence evidence;
        BoundaryFailure(FailureEvidence evidence) {
            super(evidence.phase().name(),null,false,false);
            this.evidence=evidence;
        }
    }

    static FailureEvidence failureEvidence(Throwable failure) {
        var visited=java.util.Collections.newSetFromMap(new java.util.IdentityHashMap<Throwable,Boolean>());
        for (Throwable current=failure;current!=null && visited.add(current);current=current.getCause())
            for (Throwable item : current.getSuppressed())
                if (item instanceof BoundaryFailure boundary) return boundary.evidence;
        return null;
    }

    private static void evidence(V002Journal journal,Throwable outward,FailurePhase phase,long ordinal,Captured envelope,
                                 Projection projection,Throwable recordingFailure) {
        try {
            var detail=new FailureEvidence(phase,ordinal,envelope,projection,
                    outward.getClass().getName(),outward.getMessage(),recordingFailure==null?null:recordingFailure.getClass().getName(),
                    recordingFailure==null?null:recordingFailure.getMessage());
            journal.retainEnvelopeFailure(outward,detail);
            outward.addSuppressed(new BoundaryFailure(detail));
        } catch (RuntimeException | Error captureFailure) {
            if (captureFailure!=outward) outward.addSuppressed(captureFailure);
        }
    }

    /** Only supplied visibility and identity are recorded; missing fields stay missing. Parser must be projection-only. */
    public static <T> T project(V002Journal journal,Captured envelope,Supplier<T> parser) {
        journal.requireEnvelopeIntegrity();
        long ordinal = journal.lastOrdinal()+1;
        try {
            journal.append(envelope.category(),envelope.visibleAt(),envelope.runtimeSequence(),null,null,
                    envelope.evidence(),envelope);
        } catch (RuntimeException | Error failure) {
            journal.markEnvelopeIntegrityFailure(failure);
            evidence(journal,failure,FailurePhase.CAPTURE_APPEND_FAILED,ordinal,envelope,null,failure);
            throw failure;
        }
        T result;
        try {
            result = parser.get();
        } catch (RuntimeException | Error failure) {
            Projection rejected=null;
            boolean envelopeRejected=failure instanceof EnvelopeRejected;
            try {
                rejected=new Projection(ordinal,envelopeRejected?"ENVELOPE_REJECTED":"PROJECTION_FAILED",null,
                        failure.getClass().getName(),failure.getMessage());
                journal.append(envelope.category(),envelope.visibleAt(),envelope.runtimeSequence(),null,null,envelope.evidence(),rejected);
            } catch (RuntimeException | Error recordingFailure) {
                journal.markEnvelopeIntegrityFailure(failure);
                if (recordingFailure != failure) failure.addSuppressed(recordingFailure);
                evidence(journal,failure,envelopeRejected?FailurePhase.REJECTION_APPEND_FAILED:FailurePhase.PARSER_FAILURE_APPEND_FAILED,
                        ordinal,envelope,rejected,recordingFailure);
                throw failure;
            }
            evidence(journal,failure,envelopeRejected?FailurePhase.ENVELOPE_REJECTED_RECORDED:FailurePhase.PARSER_FAILED_RECORDED,
                    ordinal,envelope,rejected,null);
            throw failure;
        }
        Projection projected=null;
        try {
            // A parser must not conceal a nested recording-integrity failure and return a usable receipt.
            journal.requireEnvelopeIntegrity();
            boolean unprojected=result==null || result instanceof V002Session.Receipt receipt && receipt.projected()==null;
            projected=new Projection(ordinal,unprojected?"UNPROJECTED":"PROJECTED_NOT_APPLIED",result,null,null);
            journal.append(envelope.category(),envelope.visibleAt(),envelope.runtimeSequence(),null,null,envelope.evidence(),projected);
        } catch (RuntimeException | Error failure) {
            journal.markEnvelopeIntegrityFailure(failure);
            evidence(journal,failure,FailurePhase.PROJECTION_RESULT_APPEND_FAILED,ordinal,envelope,projected,failure);
            throw failure;
        }
        return result;
    }

    /** Preserve an unschedulable supplied envelope without inventing a runtime time or sequence. */
    static void reject(V002Journal journal,Captured envelope,String reason) {
        project(journal,envelope,() -> { throw new EnvelopeRejected(reason); });
    }

    /** Adapter entry point for market, valuation, listing, X1 and X2 inputs with actual supplied receipt timing. */
    public static V002Session.Receipt receipt(V002Journal journal,Captured envelope,Supplier<?> parser) {
        return project(journal,envelope,() -> {
            Object original = envelope.original();
            if (original == null || envelope.runtimeSequence() == null)
                throw new EnvelopeRejected("Receipt original and sequence required");
            Object projected = parser.get();
            return new V002Session.Receipt(envelope.visibleAt(),envelope.runtimeSequence(),envelope.evidence(),
                    original,projected,envelope.metadata(),envelope.category());
        });
    }
}
