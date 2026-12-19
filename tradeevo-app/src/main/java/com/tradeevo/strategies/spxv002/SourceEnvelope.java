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

    /** Only supplied visibility and identity are recorded; missing fields stay missing. */
    public static <T> T project(V002Journal journal,Captured envelope,Supplier<T> parser) {
        long ordinal = journal.lastOrdinal()+1;
        journal.append(envelope.category(),envelope.visibleAt(),envelope.runtimeSequence(),null,null,
                envelope.evidence(),envelope);
        T result;
        try {
            result = parser.get();
        } catch (RuntimeException | Error failure) {
            try {
                journal.append(envelope.category(),envelope.visibleAt(),envelope.runtimeSequence(),null,null,
                        envelope.evidence(),new Projection(ordinal,"PROJECTION_FAILED",null,
                        failure.getClass().getName(),failure.getMessage()));
            } catch (RuntimeException | Error recordingFailure) {
                if (recordingFailure != failure) failure.addSuppressed(recordingFailure);
            }
            throw failure;
        }
        journal.append(envelope.category(),envelope.visibleAt(),envelope.runtimeSequence(),null,null,
                envelope.evidence(),new Projection(ordinal,result == null ? "UNPROJECTED" : "PROJECTED_NOT_APPLIED",
                result,null,null));
        return result;
    }

    /** Adapter entry point for market, valuation, listing, X1 and X2 inputs with actual supplied receipt timing. */
    public static V002Session.Receipt receipt(V002Journal journal,Captured envelope,Supplier<?> parser) {
        return project(journal,envelope,() -> {
            Object original = envelope.original();
            if (original == null || envelope.runtimeSequence() == null)
                throw new IllegalArgumentException("Receipt original and sequence required");
            Object projected = parser.get();
            return new V002Session.Receipt(envelope.visibleAt(),envelope.runtimeSequence(),envelope.evidence(),
                    original,projected,envelope.metadata(),envelope.category());
        });
    }
}
