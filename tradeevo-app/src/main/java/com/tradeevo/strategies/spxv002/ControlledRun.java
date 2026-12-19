package com.tradeevo.strategies.spxv002;

import java.time.Instant;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

import com.tradeevo.strategies.spxv001.Execution;
import com.tradeevo.strategies.spxv001.HistoricalAtomicSimulator;
import com.tradeevo.strategies.spxv001.HistoricalRunConfig;
import com.tradeevo.strategies.spxv001.V001Session;
import com.tradeevo.strategies.spxv001.Valuations.*;
import com.tradeevo.strategies.spxv002.V002Inputs.*;

/** Controlled orchestration of the existing simulator, using supplied fixture records only. */
public final class ControlledRun {
    public record DriverFailure(Instant requestedWatermark,Instant priorCompletedWatermark,Instant processingTime,
                                String stage,int cursorBefore,int cursorAfter,long sequenceBefore,long sequenceAfter,
                                List<V002Session.Receipt> collectedReceipts,String failureType,String failureMessage) {
        public DriverFailure { collectedReceipts = List.copyOf(collectedReceipts); }
    }
    public record Input(Instant available, long order, Object original, Object projected,
                        Evidence evidence, V002Session.SourceMetadata metadata, V002Journal.Requirement category) {
        public Input {
            original = RecordedPayload.copy(original);
            projected = RecordedPayload.copy(projected);
        }
        @Override public Object original() { return RecordedPayload.copy(original); }
        @Override public Object projected() { return RecordedPayload.copy(projected); }
        public Input(Instant available,long order,Object original,Object projected) {
            this(available,order,original,projected,Evidence.CONTROLLED,null,null);
        }
    }
    private final HistoricalAtomicSimulator simulator;
    private final V002Session session;
    private final V002Journal journal;
    private final HistoricalRunConfig config;
    private final List<Input> inputs;
    private int cursor;
    private long sequence;
    private Instant through;
    private DriverFailure lastDriverFailure;

    public ControlledRun(SessionContext context, V002Journal.Identity identity, Designation designation,
                         List<HistoricalObservations.AddRow> add, HistoricalObservations.SpyArchive spy,
                         Series series, HistoricalRunConfig config, List<Snapshot> modelSnapshots,
                         List<Input> inputs, V002Journal journal) {
        simulator = new HistoricalAtomicSimulator(series,context.day().at(LocalTime.of(16,0)),config,modelSnapshots);
        this.config = config;
        this.journal = journal;
        if (!inputs.stream().map(Input::projected).filter(Snapshot.class::isInstance).map(Snapshot.class::cast)
                .sorted(Comparator.comparing(Snapshot::completed)).toList().equals(
                        modelSnapshots.stream().sorted(Comparator.comparing(Snapshot::completed)).toList()))
            throw new IllegalArgumentException("Strategy and simulator require the same controlled valuation snapshots");
        session = new V002Session(context,identity,Evidence.CONTROLLED,designation,add,spy,simulator,journal);
        List<Input> scheduled = new ArrayList<>(inputs);
        if (!identity.variant().forward()) {
            long order = scheduled.stream().mapToLong(Input::order).max().orElse(0);
            for (var row : HistoricalObservations.archiveObservations(context.day(),add,spy)) {
                if (row.modeledVisibility() == null) continue;
                scheduled.add(new Input(row.modeledVisibility(),++order,row,row,Evidence.MODELED,null,
                        V002Journal.Requirement.R1));
            }
        }
        this.inputs = scheduled.stream().sorted(Comparator.comparing(Input::available).thenComparingLong(Input::order)).toList();
    }

    /** Convert original RADARS projection rows, without opening files or assigning native identities. */
    public static List<Input> historicalMarketInputs(HistoricalObservations.Projection projection) {
        List<Input> result = new ArrayList<>();
        for (var row : projection.modeledInputs()) {
            // ADD comes from the session's complete archived ADD list; do not assign duplicate receipts.
            if (row.symbol().equals("ADD") || row.visibleAt() == null) continue;
            var metadata = new V002Session.SourceMetadata(row.symbol(),null,null,null,null,null,row.interval(),null,
                    null,null,null,null,null,row.storedLabel(),null,null,null);
            result.add(new Input(row.visibleAt(),result.size()+1L,row.source(),row.projected(),Evidence.MODELED,metadata,
                    V002Journal.Requirement.R1));
        }
        return List.copyOf(result);
    }

    public V002Session session() { return session; }
    public DriverFailure lastDriverFailure() { return lastDriverFailure; }

    /** Controlled event driver. Its use requires separate verification authority. */
    public List<V001Session.Tick> advanceTo(Instant watermark) {
        session.requireAdvanceable();
        if (through != null && watermark.isBefore(through)) throw new IllegalArgumentException("Watermark moved backward");
        List<V001Session.Tick> ticks = new ArrayList<>();
        Instant time = null;
        int beforeCursor = cursor;
        long beforeSequence = sequence;
        String stage = "NEXT_EVENT";
        List<V002Session.Receipt> receipts = new ArrayList<>();
        try {
            while ((time = nextTime()) != null && !time.isAfter(watermark)) {
                stage = "COLLECT_INPUTS";
                receipts = new ArrayList<>();
                while (cursor < inputs.size() && inputs.get(cursor).available().equals(time)) {
                    Input input = inputs.get(cursor++);
                    long stamp = ++sequence;
                    Instant visibleAt = time;
                    Object suppliedProjection = input.projected();
                    var envelope = SourceEnvelope.capture(V002Session.category(suppliedProjection,input.category()),
                            input.metadata()==null ? null : input.metadata().sourceId(),visibleAt,stamp,input.evidence(),
                            input.metadata(),input.original());
                    receipts.add(SourceEnvelope.receipt(journal,envelope,() -> suppliedProjection instanceof Reading r
                            ? r.visibleAt(visibleAt,stamp,input.evidence()) : suppliedProjection));
                }
                stage = "SIMULATOR_ADVANCE";
                for (Execution.Report report : simulator.advanceTo(time)) {
                    receipts.add(SourceEnvelope.receipt(journal,
                            SourceEnvelope.capture(V002Journal.Requirement.R8,null,time,++sequence,Evidence.CONTROLLED,null,report),
                            () -> report));
                    for (var fill : report.fills()) {
                        var fee = new V002Session.FillFee(fill.id(),config.fees().forFilledContracts(Math.abs(fill.quantity())),time,Evidence.CONTROLLED);
                        receipts.add(SourceEnvelope.receipt(journal,
                                SourceEnvelope.capture(V002Journal.Requirement.R9,null,time,++sequence,Evidence.CONTROLLED,null,fee),
                                () -> fee));
                    }
                }
                stage = "SESSION_ADVANCE";
                ticks.addAll(session.advanceTo(time,receipts));
                stage = "NEXT_EVENT";
            }
            stage = "FINAL_SESSION_ADVANCE";
            time = watermark;
            receipts = List.of();
            ticks.addAll(session.advanceTo(watermark,List.of()));
            through = watermark;
            return List.copyOf(ticks);
        } catch (RuntimeException | Error failure) {
            session.quarantine("DRIVER_"+stage,failure);
            lastDriverFailure = new DriverFailure(watermark,through,time,stage,beforeCursor,cursor,beforeSequence,sequence,
                    receipts,failure.getClass().getName(),failure.getMessage());
            try {
                journal.append(V002Journal.Requirement.R2,null,null,null,null,Evidence.CONTROLLED,lastDriverFailure);
            } catch (RuntimeException | Error recordingFailure) {
                if (recordingFailure != failure) failure.addSuppressed(recordingFailure);
            }
            throw failure;
        }
    }

    private Instant nextTime() {
        Instant next = session.nextEventTime();
        next = earlier(next,simulator.nextTime());
        if (cursor < inputs.size()) next = earlier(next,inputs.get(cursor).available());
        return next;
    }

    private static Instant earlier(Instant a, Instant b) {
        if (a == null) return b;
        return b != null && b.isBefore(a) ? b : a;
    }
}
