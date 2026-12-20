package com.tradeevo.strategies.spxv002;

import java.time.Instant;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.strategies.spxv001.Execution;
import com.tradeevo.strategies.spxv001.V001Session;
import com.tradeevo.strategies.spxv001.Valuations.*;
import com.tradeevo.strategies.spxv002.V002Inputs.*;
import com.tradeevo.strategies.spxv002.V002Session.*;
import static com.tradeevo.strategies.spxv002.LifecycleReplay.*;
import static com.tradeevo.strategies.spxv002.V002Session.FIRST_ENTRY;
import static com.tradeevo.strategies.spxv002.V002Session.LAST_ENTRY;

/** Snapshot rule evaluation and independent decision-input reconstruction have separate entry points. */
public final class DecisionReplay {
    private DecisionReplay() {}

    public static Result verify(ReplayPrerequisites.Mode mode,List<V002Journal.StoredRecord> stored,
                                Set<V002Journal.Requirement> complete,boolean priorFinalityEstablished) {
        if (mode==ReplayPrerequisites.Mode.B2) throw new IllegalArgumentException("Use lifecycle replay for B2");
        var assessment=ReplayPrerequisites.assess(mode,complete,priorFinalityEstablished);
        if (!assessment.notEstablished().isEmpty()) return incomplete("Recording completeness not established: "+assessment.notEstablished());
        try {
            if (stored.stream().anyMatch(r->Quarantine.class.getName().equals(r.inputType())))
                return incomplete("Original session has recorded quarantine evidence");
            var records=decode(stored,assessment.required());
            var identity=only(records,V002Journal.Identity.class);
            var supplement=only(records,V002Journal.SupplementIdentity.class);
            if (!RetracementDiagnostics.SOURCE_COMMIT.equals(supplement.specificationCommit())
                    || !RetracementDiagnostics.SUPPLEMENT.equals(supplement.supplement())) return incomplete("Supplement identity differs");
            if (!values(records,Quarantine.class).isEmpty()) return incomplete("Original session is quarantined");
            return mode==ReplayPrerequisites.Mode.A ? snapshotRules(records,identity) : inputReplay(records,identity);
        } catch (RuntimeException failure) {
            return incomplete("Decision replay failed: "+failure.getClass().getSimpleName()+": "+failure.getMessage());
        }
    }

    private static Result snapshotRules(List<V002Journal.Record> records,V002Journal.Identity identity) {
        var context=only(records,SessionContext.class);
        List<Difference> differences=new ArrayList<>();
        List<Receipt> receipts=receipts(records,V002Journal.Requirement.R7);
        List<DecisionSnapshot> snapshots=values(records,DecisionSnapshot.class);
        Map<SpreadDirection,PressureEvidence.SideView> previous=null;
        for (int i=0;i<snapshots.size();i++) {
            var s=snapshots.get(i);
            int slot=s.bars().size();
            var valuations=values(records,ValuationAssessment.class).stream().filter(v -> v.decision().cutoff().equals(s.cutoff())).toList();
            if (valuations.size()>1) return incomplete("Multiple selected valuation assessments for "+s.cutoff());
            Snapshot valuation=valuations.isEmpty()?null:valuations.getFirst().selected();
            String reason=null;
            if (slot==6) reason=s.origin()==null?"NO_TRADE_DATA_GAP":s.rulerVix()==null?"NO_TRADE_NO_RULER":"PRE_WINDOW";
            for (var side:s.sides().values()) {
                boolean holding=s.lifecycleState()==V001Session.State.IN_POSITION && s.storedEntry()!=null
                        && s.storedEntry().pair().side()==side.side();
                var actual=PressureEvidence.classifyDetailed(identity.variant(),side.evaluable(),side.price(),side.volatility().state(),
                        side.add()==null?null:side.add().outcome(),holding);
                if (!Objects.equals(side.classification(),actual)) differences.add(new Difference("snapshot classification "+side.side(),i,"Recorded classification differs"));
            }
            if (s.lifecycleState()==V001Session.State.SEEK && s.ruler()!=null && !s.nominal().isBefore(FIRST_ENTRY)
                    && !s.nominal().isAfter(LAST_ENTRY)) {
                var listings=receipts.stream().filter(r -> !r.available().isAfter(s.cutoff())).map(Receipt::projected)
                        .filter(Listing.class::isInstance).map(Listing.class::cast).toList();
                var actual=TradingDecisions.enter(identity.variant(),context.day().date(),s.origin(),slot,s.cutoff(),s.bars(),
                        s.currentVix(),s.activity(),s.sides(),previous,listings,() -> {
                            if (valuations.isEmpty()) throw new IllegalArgumentException("Missing recorded entry valuation assessment");
                            return valuation;
                        },s.vwap(),s.prior());
                reason=actual.reason();
                if (!Objects.equals(s.entry(),actual) || !Objects.equals(s.reason(),actual.reason()))
                    differences.add(new Difference("snapshot entry",i,"Recorded entry or reason differs"));
            } else if (s.entry()!=null) differences.add(new Difference("snapshot entry",i,"Unexpected entry evaluation"));
            else if (s.lifecycleState()==V001Session.State.SEEK && s.ruler()!=null && s.nominal().isBefore(FIRST_ENTRY)) reason="PRE_WINDOW";
            else if (s.lifecycleState()==V001Session.State.ENTRY_PENDING) reason="WAIT_ENTRY_PENDING";
            boolean exit=s.lifecycleState()==V001Session.State.IN_POSITION && slot<=75
                    || s.lifecycleState()==V001Session.State.LATE_HOLD && slot==76;
            if (exit) {
                if (s.positionDiagnostics()==null || s.storedEntry()==null || s.exit()==null || s.exit().inputs()==null || valuations.isEmpty())
                    return incomplete("Missing recorded exit input at "+s.cutoff());
                // The actual ordered warning evidence is recorded on the decision context record.
                var contexts=values(records,DecisionContextEvidence.class).stream().filter(c -> c.decision().cutoff().equals(s.cutoff())).toList();
                if (contexts.size()!=1) return incomplete("Missing unique decision context at "+s.cutoff());
                var warnings=contexts.getFirst().lateWarningInputs().stream().map(LateWarningEvidence::state).toList();
                var actual=TradingDecisions.exit(slot,s.storedEntry(),s.positionDiagnostics().openingCredit(),s.bars(),
                        s.sides().get(s.storedEntry().pair().side()),s.activity(),warnings,valuation,s.lifecycleState()==V001Session.State.LATE_HOLD);
                reason=actual.reason()!=null?actual.reason().name():actual.hold()?"HOLD_LATE":actual.markUnavailable()
                        ? slot==76?"LATE_CHECK_UNAVAILABLE(R1)":"EXIT_CHECK_UNAVAILABLE" : null;
                if (!Objects.equals(s.exit(),actual)) differences.add(new Difference("snapshot exit",i,"Recorded exit differs"));
            } else if (s.exit()!=null) differences.add(new Difference("snapshot exit",i,"Unexpected exit evaluation"));
            if (!Objects.equals(s.reason(),reason)) differences.add(new Difference("snapshot decision reason",i,"Recorded reason differs"));
            if (!s.sides().isEmpty()) previous=s.sides();
        }
        return result(differences,List.of("Recorded market/attempt inputs, valuation choices and lifecycle state are inputs to A; their construction is not verified",
                "Snapshot classification, entry/exit evaluations and decision reason compared; lifecycle transitions are independent B2 obligations"),0,snapshots.size());
    }

    private static Result inputReplay(List<V002Journal.Record> records,V002Journal.Identity identity) {
        var context=only(records,SessionContext.class);
        var designation=optional(records,Designation.class);
        var spy=optional(records,HistoricalObservations.SpyArchive.class);
        var add=values(records,HistoricalObservations.ArchiveObservation.class).stream().filter(r -> r.symbol().equals("ADD")
                && r.row() instanceof HistoricalObservations.AddRow).map(r -> (HistoricalObservations.AddRow)r.row()).toList();
        Execution impossible=new Execution() {
            @Override public void submit(Execution.Order order) { throw new IllegalStateException("B1 cannot submit orders"); }
            @Override public void cancel(Execution.Order order,Instant requested) { throw new IllegalStateException("B1 cannot cancel orders"); }
        };
        Evidence evidence=records.stream().filter(r -> r.input() instanceof V002Journal.Identity).findFirst().orElseThrow().evidence();
        var reconstructedJournal=new V002Journal();
        var session=new V002Session(context,identity,evidence,designation,add,spy,impossible,reconstructedJournal);
        var reconstruction=session.new DecisionReconstruction();
        List<Receipt> receipts=receipts(records,V002Journal.Requirement.R2).stream().sorted(Comparator.comparing(Receipt::available).thenComparingLong(Receipt::runtimeSequence)).toList();
        List<DecisionSnapshot> reconstructed=new ArrayList<>();
        List<DecisionSnapshot> original=values(records,DecisionSnapshot.class);
        int cursor=0;
        V001Session.Position position=null;
        V001Session.State state=V001Session.State.OBSERVE;
        boolean blocked=false;
        for (var record:records) {
            if (record.input() instanceof AccountingChange accounting) {
                position=accounting.position();
                state=accounting.after();
            }
            if (record.input() instanceof ReconciliationRecord reconciliation) blocked=reconciliation.boundary().executionBlocked();
            if (!(record.input() instanceof Timer timer) || !"GRID_CUTOFF".equals(timer.name())) continue;
            Instant cutoff=Objects.requireNonNull(record.visibleAt(),"Missing timer cutoff");
            LocalTime nominal=cutoff.atZone(com.tradeevo.strategies.spxv001.SessionInputs.EXCHANGE).toLocalTime()
                    .minus(com.tradeevo.strategies.spxv001.SessionInputs.Timing.R4.evaluationDelay());
            List<Receipt> visible=new ArrayList<>();
            while (cursor<receipts.size() && !receipts.get(cursor).available().isAfter(cutoff)) visible.add(receipts.get(cursor++));
            boolean evaluated=context.day().day()==com.tradeevo.strategies.spxv001.SessionInputs.Day.NORMAL && !blocked;
            var snapshot=reconstruction.check(nominal,cutoff,state,position,visible,evaluated);
            if (snapshot!=null) reconstructed.add(snapshot);
        }
        List<Difference> differences=new ArrayList<>();
        compare("independently reconstructed decision snapshots",original,reconstructed,differences);
        compareDecisionEvidence(records,reconstructedJournal.records(),differences);
        List<String> limitations=new ArrayList<>();
        limitations.add("Recorded R9 position/state and R3 schedule are inputs; lifecycle, accounting and provider wire parsing are outside B1");
        limitations.add("Recorded R11 context used; independent prior-session event reconstruction is outside this entry point");
        return result(differences,limitations,0,reconstructed.size());
    }

    private static List<Receipt> receipts(List<V002Journal.Record> records,V002Journal.Requirement category) {
        List<Receipt> result=new ArrayList<>();
        Long previous=null;
        for(var record:records) if(record.requirement()==category && record.input() instanceof V002Journal.ReceiptAudit audit) {
            validateAcceptedReceipt(record,audit);
            var receipt=audit.receipt();
            if(previous!=null && receipt.runtimeSequence()<=previous) throw new IllegalArgumentException("Receipt sequence is not strictly increasing");
            result.add(receipt);
            previous=receipt.runtimeSequence();
        }
        return List.copyOf(result);
    }
    private static Result result(List<Difference> differences,List<String> limitations,int windows,int decisions) {
        return new Result(differences.isEmpty()?Status.MATCH:Status.DIFFERENT,
                differences,limitations,windows,decisions);
    }
    private static Result incomplete(String reason) { return new Result(Status.INCOMPLETE,List.of(),List.of(reason),0,0); }
}
