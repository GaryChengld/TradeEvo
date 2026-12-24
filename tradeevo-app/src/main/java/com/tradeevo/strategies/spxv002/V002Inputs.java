package com.tradeevo.strategies.spxv002;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

import com.tradeevo.strategies.spxv001.SessionInputs.CalendarDay;
import com.tradeevo.strategies.spxv001.SessionInputs;

/** Internal contracts. Receipt metadata is supplied at the intake boundary. */
public final class V002Inputs {
    private V002Inputs() {}

    public enum Evidence { OBSERVED, MODELED, CONTROLLED }
    public enum Variant {
        EP_F(true, true), E0_F(false, true), EP_H1(true, false),
        EP_H2(true, false), EP_H3(true, false), E0_H(false, false);
        private final boolean participation;
        private final boolean forward;
        Variant(boolean participation, boolean forward) {
            this.participation = participation;
            this.forward = forward;
        }
        public boolean participation() { return participation; }
        public boolean forward() { return forward; }
    }
    public enum Symbol { ADD, SPY }
    public enum Semantics { INSTANT, INTERVAL }
    public enum Origin { AUTOMATED, MANUAL }
    public enum ClockStatus { SYNCHRONIZED, UNSYNCHRONIZED, UNKNOWN }

    /** Native delivered representation, retained byte for byte. */
    public record NativeKey(byte[] bytes) implements Comparable<NativeKey> {
        public NativeKey { bytes = bytes.clone(); }
        @Override public byte[] bytes() { return bytes.clone(); }
        @Override public boolean equals(Object other) {
            return other instanceof NativeKey key && Arrays.equals(bytes, key.bytes);
        }
        @Override public int hashCode() { return Arrays.hashCode(bytes); }
        @Override public int compareTo(NativeKey other) { return Arrays.compareUnsigned(bytes, other.bytes); }
    }

    public record Identity(LocalDate session, String source, Symbol symbol, NativeKey key) {}
    public record Interval(Instant start, Instant end) {}
    public record Reading(LocalDate session, Symbol symbol, String source, NativeKey key,
                          Instant sourceTime, Semantics semantics, Interval interval,
                          String recordId, Integer revision, String supersedes,
                          Origin origin, ClockStatus clock, Instant producerReceipt,
                          Instant producerCommit, Instant available, long sequence,
                          boolean valueFieldPresent, BigDecimal value, String rawValue,
                          Evidence evidence) {
        public Identity identity() { return new Identity(session, source, symbol, key); }
        public Reading visibleAt(Instant runtimeTime, long runtimeSequence, Evidence recordEvidence) {
            return new Reading(session,symbol,source,key,sourceTime,semantics,interval,recordId,revision,supersedes,
                    origin,clock,producerReceipt,producerCommit,runtimeTime,runtimeSequence,valueFieldPresent,value,rawValue,recordEvidence);
        }
        public Instant observation() {
            return semantics == Semantics.INTERVAL ? interval == null ? null : interval.end() : sourceTime;
        }
        public String unattestedReason() {
            if (origin == Origin.MANUAL) return "MANUAL_ORIGIN";
            if (session == null || symbol == null || source == null || key == null || sourceTime == null
                    || semantics == null || recordId == null || revision == null || revision < 0
                    || origin == null || clock == null || producerReceipt == null || producerCommit == null || available == null
                    || !valueFieldPresent || evidence == null || (symbol == Symbol.ADD && value == null)
                    || (semantics == Semantics.INTERVAL && (interval == null
                    || interval.start() == null || interval.end() == null))) return "FIELD_MISSING";
            return clock == ClockStatus.SYNCHRONIZED ? null : "CLOCK_NOT_SYNCHRONIZED";
        }
    }

    public record Designation(String addSource, String spySource, Instant recordedAt, Evidence evidence) {
        public String source(Symbol symbol) { return symbol == Symbol.ADD ? addSource : spySource; }
        public void validate(CalendarDay day) {
            if ((addSource != null || spySource != null)
                    && (recordedAt == null || !recordedAt.isBefore(day.at(LocalTime.of(9,30))))) {
                throw new IllegalArgumentException("Pre-session designation required");
            }
        }
    }
    public record Provenance(Identity identity, int revision) {}
    public record Sample(BigDecimal value, Instant observed, Instant firstAvailable,
                         List<Provenance> provenance, Integer sourceSlot, String archiveIdentity) {
        public Sample { provenance = List.copyOf(provenance); }
    }
    public record Notice(String code, String detail, Identity identity, String recordId, Instant visibleAt) {}
    public record ClockNotice(Identity identity, String source, Instant visibleAt, String detail, Evidence evidence) {}

    public record SessionContext(CalendarDay day, LocalTime actualClose, PriorSession prior,
                                 String calendarProvenance) {
        public SessionContext { Objects.requireNonNull(day); }
    }
    public record PriorSession(LocalDate date, LocalTime actualClose, boolean earlyClose,
                               List<com.tradeevo.strategies.spxv001.SessionInputs.BarCheck> finalBars,
                               Evidence finality, String provenance) {
        public PriorSession { finalBars = List.copyOf(finalBars); }
    }
    public static LocalTime end(int slot) { return SessionInputs.slotEnd(slot); }
    public static Instant end(CalendarDay day, int slot) { return day.at(end(slot)); }
    public static Instant cutoff(CalendarDay day, int slot) { return end(day, slot).plus(SessionInputs.Timing.R4.evaluationDelay()); }
}
