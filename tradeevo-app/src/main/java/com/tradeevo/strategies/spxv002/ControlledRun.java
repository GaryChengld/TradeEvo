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
                                List<V002Session.Receipt> collectedReceipts,String failureType,String failureMessage,
                                String applicationBoundary,Instant sessionCompletedWatermark,
                                List<Execution.Report> simulatorReports,SourceEnvelope.FailureEvidence envelopeFailure) {
        public DriverFailure {
            collectedReceipts = List.copyOf(collectedReceipts); simulatorReports=List.copyOf(simulatorReports);
        }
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
    private final FixedEntry.Port replay;
    private final V002Session session;
    private final V002Journal journal;
    private final HistoricalRunConfig config;
    private final Evidence runEvidence;
    private final List<Input> inputs;
    private int cursor;
    private long sequence;
    private Instant through;
    private DriverFailure lastDriverFailure;

    public ControlledRun(SessionContext context, V002Journal.Identity identity, Designation designation,
                         List<HistoricalObservations.AddRow> add, HistoricalObservations.SpyArchive spy,
                         Series series, HistoricalRunConfig config, List<Snapshot> modelSnapshots,
                         List<Input> inputs, V002Journal journal) {
        this(context,identity,designation,add,spy,series,config,modelSnapshots,inputs,journal,Evidence.CONTROLLED);
    }

    ControlledRun(SessionContext context, V002Journal.Identity identity, Designation designation,
                  List<HistoricalObservations.AddRow> add, HistoricalObservations.SpyArchive spy,
                  Series series, HistoricalRunConfig config, List<Snapshot> modelSnapshots,
                  List<Input> inputs, V002Journal journal, Evidence runEvidence) {
        this(context,identity,designation,add,spy,series,config,modelSnapshots,inputs,journal,runEvidence,null);
    }

    ControlledRun(SessionContext context, V002Journal.Identity identity, Designation designation,
                  List<HistoricalObservations.AddRow> add, HistoricalObservations.SpyArchive spy,
                  Series series, HistoricalRunConfig config, List<Snapshot> modelSnapshots,
                  List<Input> inputs, V002Journal journal, Evidence runEvidence, FixedEntry.Experiment experiment) {
        if (runEvidence == Evidence.OBSERVED || runEvidence == Evidence.MODELED && identity.variant().forward())
            throw new IllegalArgumentException("Simulator cannot supply observed forward execution");
        this.runEvidence = runEvidence;
        journal.requireEnvelopeIntegrity();
        // Scheduling needs a supplied availability. Preserve a malformed input before rejecting construction.
        for (Input input : List.copyOf(inputs)) {
            if (input.available()==null) {
                var envelope=SourceEnvelope.capture(V002Session.category(input.projected(),input.category()),
                        input.metadata()==null?null:input.metadata().sourceId(),null,null,input.evidence(),
                        input.metadata(),input.original());
                SourceEnvelope.reject(journal,envelope,"Controlled input has no supplied scheduling visibility");
            }
        }
        if (series==null && (runEvidence!=Evidence.MODELED || !modelSnapshots.isEmpty()))
            throw new IllegalArgumentException("A controlled simulator requires a series; historical unavailability requires no MODEL snapshots");
        simulator = series==null?null:new HistoricalAtomicSimulator(series,context.day().at(LocalTime.of(16,0)),config,modelSnapshots);
        this.config = config;
        this.journal = journal;
        if (!inputs.stream().map(Input::projected).filter(Snapshot.class::isInstance).map(Snapshot.class::cast)
                .sorted(Comparator.comparing(Snapshot::completed)).toList().equals(
                        modelSnapshots.stream().sorted(Comparator.comparing(Snapshot::completed)).toList()))
            throw new IllegalArgumentException("Strategy and simulator require the same controlled valuation snapshots");
        replay = experiment==null || experiment.entry()==null || simulator==null ? null
                : new FixedEntry.Port(experiment.entry(),simulator,experiment.entryClock());
        Execution execution=replay!=null?replay:simulator==null?new Execution() {
            @Override public void submit(Order order) { throw new IllegalStateException("Order submitted without a supplied eligible series"); }
            @Override public void cancel(Order order,Instant requested) { throw new IllegalStateException("Cancellation without a supplied eligible series"); }
        }:simulator;
        session = new V002Session(context,identity,runEvidence,designation,add,spy,execution,journal,experiment);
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
    void requireRecordedEntriesConsumed() { if (replay!=null) replay.requireConsumed(); }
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
        List<Execution.Report> simulatorReports=List.of();
        try {
            while ((time = nextTime()) != null && !time.isAfter(watermark)) {
                stage = "COLLECT_INPUTS";
                receipts = new ArrayList<>();
                simulatorReports=List.of();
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
                session.requireAdvanceable();
                stage = "SIMULATOR_ADVANCE";
                simulatorReports=replay!=null?List.copyOf(replay.advanceTo(time))
                        :simulator==null?List.of():List.copyOf(simulator.advanceTo(time));
                stage = "SIMULATOR_RECEIPTS";
                for (Execution.Report report : simulatorReports) {
                    receipts.add(SourceEnvelope.receipt(journal,
                            SourceEnvelope.capture(V002Journal.Requirement.R8,null,time,++sequence,runEvidence,null,report),
                            () -> report));
                    for (var fill : report.fills()) {
                        var fee = new V002Session.FillFee(fill.id(),config.fees().forFilledContracts(Math.abs(fill.quantity())),time,runEvidence);
                        receipts.add(SourceEnvelope.receipt(journal,
                                SourceEnvelope.capture(V002Journal.Requirement.R9,null,time,++sequence,runEvidence,null,fee),
                                () -> fee));
                    }
                }
                stage = "SESSION_ADVANCE";
                ticks.addAll(session.advanceTo(time,receipts));
                receipts=List.of();
                simulatorReports=List.of();
                time=null;
                stage = "NEXT_EVENT";
            }
            stage = "FINAL_SESSION_ADVANCE";
            time = watermark;
            receipts = List.of();
            simulatorReports=List.of();
            ticks.addAll(session.advanceTo(watermark,List.of()));
            through = watermark;
            return List.copyOf(ticks);
        } catch (RuntimeException | Error failure) {
            boolean cleanSessionRejection=session.runStatus()==V002Session.RunStatus.ACTIVE
                    && session.lastRejectedWindow()!=null
                    && java.util.Objects.equals(time,session.lastRejectedWindow().requestedWatermark());
            String boundary=switch (stage) {
                case "COLLECT_INPUTS","NEXT_EVENT" -> "CURRENT_WINDOW_BEFORE_SIMULATOR";
                case "SIMULATOR_ADVANCE" -> "SIMULATOR_APPLICATION_POSSIBLE";
                case "SIMULATOR_RECEIPTS" -> "SIMULATOR_RETURNED_BEFORE_SESSION_APPLICATION";
                case "SESSION_ADVANCE" -> cleanSessionRejection ? "SESSION_PREFLIGHT_REJECTED_AFTER_SIMULATOR"
                        : "SESSION_APPLICATION_POSSIBLE_AFTER_SIMULATOR";
                case "FINAL_SESSION_ADVANCE" -> cleanSessionRejection ? "FINAL_SESSION_PREFLIGHT_REJECTED"
                        : "FINAL_SESSION_APPLICATION_POSSIBLE";
                default -> "APPLICATION_BOUNDARY_UNKNOWN";
            };
            session.quarantine("DRIVER_"+stage,failure);
            lastDriverFailure = new DriverFailure(watermark,through,time,stage,beforeCursor,cursor,beforeSequence,sequence,
                    receipts,failure.getClass().getName(),failure.getMessage(),boundary,session.completedWatermark(),
                    simulatorReports,journal.envelopeFailureEvidence(failure));
            try {
                journal.append(V002Journal.Requirement.R2,null,null,null,null,runEvidence,lastDriverFailure);
            } catch (RuntimeException | Error recordingFailure) {
                if (recordingFailure != failure) failure.addSuppressed(recordingFailure);
            }
            throw failure;
        }
    }

    private Instant nextTime() {
        Instant next = session.nextEventTime();
        if (replay!=null) next = earlier(next,replay.nextTime());
        else if (simulator!=null) next = earlier(next,simulator.nextTime());
        if (cursor < inputs.size()) next = earlier(next,inputs.get(cursor).available());
        return next;
    }

    private static Instant earlier(Instant a, Instant b) {
        if (a == null) return b;
        return b != null && b.isBefore(a) ? b : a;
    }
}
