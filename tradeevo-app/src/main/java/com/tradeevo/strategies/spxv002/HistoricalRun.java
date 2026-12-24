package com.tradeevo.strategies.spxv002;

import java.time.Instant;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import com.tradeevo.store.RunArtifactStore;
import com.tradeevo.strategies.spxv001.Execution;
import com.tradeevo.strategies.spxv001.HistoricalRunConfig;
import com.tradeevo.strategies.spxv001.HistoricalModelValuation;
import com.tradeevo.strategies.spxv001.V001Session;
import com.tradeevo.strategies.spxv001.Valuations.*;
import com.tradeevo.strategies.spxv002.V002Inputs.*;

/** One explicitly supplied Layer H session. Population, provenance qualification and release authorization
 * belong to the caller; this driver does not discover files, infer settlement, or choose a convention. */
public final class HistoricalRun {
    public enum Status { COMPLETED, NO_SESSION, NOT_TERMINAL_AT_HORIZON, TECHNICALLY_INCOMPLETE }
    public enum AccountingStatus { NO_TRADE, NOT_APPLICABLE, RECORDED_TERMINAL, INCOMPLETE_COSTS, UNRESOLVED, TECHNICALLY_INCOMPLETE }
    public enum ValuationMode { SUPPLIED_MODEL, SHARED_HISTORICAL_MODEL }
    public record Binding(UUID runId, V002Journal.Identity identity, SessionContext context, Series series,
                          HistoricalRunConfig configuration, Instant horizon, UUID failedRunId,ValuationMode valuationMode) {
        public Binding(UUID runId,V002Journal.Identity identity,SessionContext context,Series series,
                       HistoricalRunConfig configuration,Instant horizon) {
            this(runId,identity,context,series,configuration,horizon,null,ValuationMode.SUPPLIED_MODEL);
        }
        public Binding {
            Objects.requireNonNull(runId);
            Objects.requireNonNull(identity);
            Objects.requireNonNull(context);
            Objects.requireNonNull(configuration);
            Objects.requireNonNull(horizon);
            Objects.requireNonNull(valuationMode);
            if (runId.equals(failedRunId)) throw new IllegalArgumentException("Fresh run identity must differ from failed run");
            if (series!=null && !series.expiration().equals(context.day().date()))
                throw new IllegalArgumentException("Historical run requires the supplied same-day series");
        }
    }
    public record Result(Binding binding, V002Session.RunIdentity sessionRun, Status status,AccountingStatus accountingStatus,
                         Instant completedWatermark, V001Session.State state, V001Session.Closure closure,
                         V002Session.Quarantine quarantine, ControlledRun.DriverFailure driverFailure,
                         long journalRecords, String failureType, String failureMessage) {}

    private HistoricalRun() {}

    private record InputOrder(Instant available,long order) {}

    /** Keeps the variant's in-memory evidence reachable even if its artifact store fails. */
    static final class FamilyMember {
        private final Result result;
        private final V002Journal journal;
        FamilyMember(Result result,V002Journal journal) { this.result=result; this.journal=journal; }
        Result result() { return result; }
        List<V002Journal.Record> records() { return journal.records(); }
        Throwable failure() { return journal.historicalRunFailure(); }
    }

    /** Evaluate the predeclared H1/H2/H3 family on a single supplied session. Results stay variant-specific.
     * The comparator has its own binding and can be driven independently. */
    static List<FamilyMember> runFamily(List<Binding> bindings,JsonNode archive,HistoricalObservations.SpyArchive spy,
                                  List<ControlledRun.Input> providerInputs,RunArtifactStore artifacts) {
        var ordered=bindings.stream().sorted(java.util.Comparator.comparing(b->b.identity().variant())).toList();
        if (!ordered.stream().map(b->b.identity().variant()).toList().equals(List.of(Variant.EP_H1,Variant.EP_H2,Variant.EP_H3)))
            throw new IllegalArgumentException("A historical participation family requires H1, H2 and H3 exactly once");
        Binding first=ordered.getFirst();
        if (ordered.stream().map(Binding::runId).distinct().count()!=3 || ordered.stream().anyMatch(b ->
                !b.context().equals(first.context()) || !Objects.equals(b.series(),first.series())
                        || !b.configuration().equals(first.configuration()) || !b.horizon().equals(first.horizon())
                        || b.valuationMode()!=first.valuationMode() || !b.identity().implementation().equals(first.identity().implementation())
                        || !b.identity().model().equals(first.identity().model())
                        || !b.identity().modelConfiguration().equals(first.identity().modelConfiguration())))
            throw new IllegalArgumentException("Historical family bindings must share supplied inputs/configuration and use distinct run identities");
        List<FamilyMember> results=new ArrayList<>();
        for (var binding:ordered) {
            var journal=new V002Journal();
            try {
                results.add(new FamilyMember(run(binding,archive,spy,providerInputs,journal,artifacts),journal));
            } catch (RuntimeException failure) {
                // This variant could not produce its authoritative result artifact. Its session is never reused.
                // Other predeclared variants have distinct run identities and independent initialization.
                if (journal.historicalRunFailure()==null) journal.retainHistoricalRunFailure(failure);
                results.add(new FamilyMember(result(binding,null,Status.TECHNICALLY_INCOMPLETE,journal,failure),journal));
            }
        }
        return List.copyOf(results);
    }

    /** Supplied modeled provider records must include their own visibility and original evidence.
     * The synthetic X1 simulator is the sole execution report producer in this driver. */
    static Result run(Binding binding, JsonNode archive, HistoricalObservations.SpyArchive spy,
                             List<ControlledRun.Input> providerInputs, V002Journal journal,
                             RunArtifactStore artifacts) {
        return run(binding,archive,spy,providerInputs,journal,artifacts,null,null);
    }

    /** Production historical integration: identical inherited market/listing/MODEL/settlement inputs. */
    public static Result runPrepared(Binding binding, JsonNode archive, HistoricalObservations.SpyArchive spy,
                                     V001Session.History prepared, Execution.Settlement settlement,
                                     V002Journal journal, RunArtifactStore artifacts) {
        return runPrepared(binding,archive,spy,prepared,settlement,journal,artifacts,null);
    }

    /** Research-only EXP-V002-A entry point. A null experiment is the ordinary historical path. */
    public static Result runPrepared(Binding binding, JsonNode archive, HistoricalObservations.SpyArchive spy,
                                     V001Session.History prepared, Execution.Settlement settlement,
                                     V002Journal journal, RunArtifactStore artifacts,
                                     FixedEntry.Experiment experiment) {
        Objects.requireNonNull(prepared);
        if (binding.valuationMode()!=ValuationMode.SUPPLIED_MODEL)
            throw new IllegalArgumentException("Prepared MODEL records must not be regenerated");
        List<ControlledRun.Input> inputs=new ArrayList<>();
        for (var listing:prepared.listings())
            inputs.add(new ControlledRun.Input(listing.available(),inputs.size()+1L,listing,listing,Evidence.MODELED,null,V002Journal.Requirement.R7));
        for (var mark:prepared.snapshots())
            inputs.add(new ControlledRun.Input(mark.completed(),inputs.size()+1L,mark,mark,Evidence.MODELED,null,V002Journal.Requirement.R7));
        if (settlement!=null) inputs.add(new ControlledRun.Input(settlement.available(),inputs.size()+1L,settlement,settlement,Evidence.MODELED,null,V002Journal.Requirement.R10));
        return run(binding,archive,spy,inputs,journal,artifacts,prepared,experiment);
    }

    private static Result run(Binding binding, JsonNode archive, HistoricalObservations.SpyArchive spy,
                             List<ControlledRun.Input> providerInputs, V002Journal journal,
                             RunArtifactStore artifacts,V001Session.History sharedHistory,
                             FixedEntry.Experiment experiment) {
        Objects.requireNonNull(binding);
        Objects.requireNonNull(binding.runId());
        Objects.requireNonNull(artifacts);
        Objects.requireNonNull(journal);
        if (journal.lastOrdinal()!=0 || binding.identity().variant().forward())
            throw new IllegalArgumentException("Layer H requires a new journal and an explicit historical variant");
        if (binding.context().day().day()==com.tradeevo.strategies.spxv001.SessionInputs.Day.NORMAL
                && binding.horizon().isBefore(binding.context().day().at(LocalTime.of(16,10))))
            throw new IllegalArgumentException("Historical reporting requires the final market horizon");
        String runId = binding.runId().toString();
        // Reserve this run identity before any application. An existing binding cannot be reused.
        artifacts.save(runId,"v002-binding",binding);
        ControlledRun driver = null;
        Result result;
        try {
            journal.append(V002Journal.Requirement.R6,null,null,null,null,Evidence.MODELED,binding);
            HistoricalObservations.Projection projection;
            if (archive!=null && binding.context().day().day()==com.tradeevo.strategies.spxv001.SessionInputs.Day.NORMAL) {
                projection=HistoricalObservations.project(archive,binding.context().day(),journal,Evidence.MODELED,sharedHistory);
            } else {
                // Preserve missing input, or a supplied non-normal-day archive, without inventing normal-grid bars.
                SourceEnvelope.project(journal,SourceEnvelope.capture(V002Journal.Requirement.R1,"RADARS_ARCHIVE",null,null,
                        Evidence.MODELED,null,archive),()->null);
                projection=new HistoricalObservations.Projection(new V001Session.History(List.of(),List.of(),List.of(),List.of()),List.of(),List.of());
            }
            List<ControlledRun.Input> inputs = new ArrayList<>(ControlledRun.historicalMarketInputs(projection));
            long ordinal = inputs.size();
            // Preserve submitted provider input contracts, including rejected ones, before validation.
            // Availability and sequence on this submission record are intentionally unassigned.
            for (var input : List.copyOf(providerInputs)) {
                journal.append(V002Session.category(input.projected(),input.category()),null,null,null,null,
                        Evidence.MODELED,input);
            }
            var inputOrders=new java.util.HashSet<InputOrder>();
            for (var input : providerInputs.stream().sorted(java.util.Comparator.comparingLong(ControlledRun.Input::order)).toList()) {
                Object value = input.projected();
                if (input.evidence()!=Evidence.MODELED || !(value instanceof Listing || value instanceof Snapshot
                        || value instanceof Execution.Settlement))
                    throw new IllegalArgumentException("Historical provider input must be modeled listing, MODEL valuation or settlement");
                if (value instanceof Snapshot snapshot && snapshot.source()!=Source.MODEL)
                    throw new IllegalArgumentException("Historical execution requires MODEL valuations");
                if (binding.series()==null) throw new IllegalArgumentException("Listing, valuation and settlement require a supplied eligible series");
                if (value instanceof Listing listing && !binding.series().equals(listing.series())
                        || value instanceof Execution.Settlement settlement && !binding.series().equals(settlement.series()))
                    throw new IllegalArgumentException("Historical listing or settlement series differs from the supplied eligible series");
                if (input.available()==null || input.available().isAfter(binding.horizon()))
                    throw new IllegalArgumentException("Provider input visibility lies outside the supplied run horizon");
                if (!inputOrders.add(new InputOrder(input.available(),input.order())))
                    throw new IllegalArgumentException("Historical provider input order is ambiguous at equal availability");
                inputs.add(new ControlledRun.Input(input.available(),++ordinal,input.original(),value,input.evidence(),
                        input.metadata(),input.category()));
            }
            if (binding.valuationMode()==ValuationMode.SHARED_HISTORICAL_MODEL && binding.series()!=null) {
                if (inputs.stream().anyMatch(i->i.projected() instanceof Snapshot))
                    throw new IllegalArgumentException("Generated and supplied MODEL snapshots cannot be mixed");
                var listings=inputs.stream().map(ControlledRun.Input::projected).filter(Listing.class::isInstance).map(Listing.class::cast).toList();
                for (var generation:HistoricalModelValuation.generate(binding.context().day(),binding.series(),binding.configuration(),projection.history(),listings)) {
                    journal.append(V002Journal.Requirement.R7,null,null,null,null,Evidence.MODELED,generation);
                    if (generation.snapshot()!=null && !generation.available().isAfter(binding.horizon()))
                        inputs.add(new ControlledRun.Input(generation.available(),++ordinal,generation,generation.snapshot(),Evidence.MODELED,null,V002Journal.Requirement.R7));
                }
            }
            var snapshots = inputs.stream().map(ControlledRun.Input::projected).filter(Snapshot.class::isInstance)
                    .map(Snapshot.class::cast).toList();
            driver = new ControlledRun(binding.context(),binding.identity(),null,projection.addRows(),spy,
                    binding.series(),binding.configuration(),snapshots,inputs,journal,Evidence.MODELED,experiment);
            driver.advanceTo(binding.horizon());
            driver.requireRecordedEntriesConsumed();
            var session = driver.session();
            Status status = binding.context().day().day()==com.tradeevo.strategies.spxv001.SessionInputs.Day.CLOSED?Status.NO_SESSION
                    : session.state()==V001Session.State.CLOSED || session.state()==V001Session.State.DONE_NO_TRADE
                    ? Status.COMPLETED : Status.NOT_TERMINAL_AT_HORIZON;
            result = result(binding,driver,status,journal,null);
        } catch (RuntimeException | Error failure) {
            journal.retainHistoricalRunFailure(failure);
            if (driver!=null) driver.session().quarantine("HISTORICAL_RUN",failure);
            result = result(binding,driver,Status.TECHNICALLY_INCOMPLETE,journal,failure);
        }
        // Create-only artifacts. A persistence exception propagates; it cannot produce a completed return.
        try {
            journal.save(artifacts,runId,"v002-journal");
            artifacts.save(runId,"v002-result",result);
        } catch (RuntimeException | Error failure) {
            journal.retainHistoricalRunFailure(failure);
            if (driver!=null) driver.session().quarantine("HISTORICAL_ARTIFACT_PERSISTENCE",failure);
            try {
                artifacts.save(runId,"v002-persistence-failure",result(binding,driver,Status.TECHNICALLY_INCOMPLETE,journal,failure));
            } catch (RuntimeException | Error captureFailure) {
                if (captureFailure!=failure) failure.addSuppressed(captureFailure);
            }
            throw failure;
        }
        return result;
    }

    private static Result result(Binding binding, ControlledRun driver, Status status,V002Journal journal,Throwable failure) {
        V002Session session = driver==null ? null : driver.session();
        V001Session.Closure closure=session==null?null:session.closure();
        AccountingStatus accounting=status==Status.TECHNICALLY_INCOMPLETE?AccountingStatus.TECHNICALLY_INCOMPLETE
                : status==Status.NOT_TERMINAL_AT_HORIZON?AccountingStatus.UNRESOLVED
                : status==Status.NO_SESSION?AccountingStatus.NOT_APPLICABLE
                : closure==null?AccountingStatus.NO_TRADE:closure.net()==null?AccountingStatus.INCOMPLETE_COSTS:AccountingStatus.RECORDED_TERMINAL;
        return new Result(binding,session==null ? null : session.runIdentity(),status,accounting,
                session==null ? null : session.completedWatermark(),session==null ? null : session.state(),
                session==null ? null : session.closure(),session==null ? null : session.quarantine(),
                driver==null ? null : driver.lastDriverFailure(),journal.lastOrdinal(),
                failure==null ? null : failure.getClass().getName(),failure==null ? null : failure.getMessage());
    }
}
